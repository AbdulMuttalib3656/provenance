import { api } from '../api.js';

export class ProjectsView {
  constructor(container, showToast, openModal, navigateTo) {
    this.container = container;
    this.showToast = showToast;
    this.openModal = openModal;
    this.navigateTo = navigateTo;
    this.projects = [];
  }

  async render() {
    this.container.innerHTML = `
      <!-- Header -->
      <div class="page-top-bar">
        <div class="page-title-group">
          <h1 class="page-heading">PROJECTS</h1>
          <span class="page-subheading">Verify software against explicit behavioral requirements</span>
        </div>
        <div class="page-actions-group">
          <button class="btn btn-primary" id="add-project-btn">+ ADD PROJECT</button>
          <button class="btn btn-secondary" id="open-flagship-btn">Open Flagship Demo</button>
        </div>
      </div>

      <p style="font-size: 13px; color: var(--text-secondary); margin-bottom: 22px;">
        Verify your own software with PROVENANCE. Bring your source code, contract/specification, and tests into an isolated verification workspace.
      </p>

      <!-- Section 1: User Projects -->
      <div class="table-card">
        <div class="table-heading-bar" style="display: flex; justify-content: space-between;">
          <span>YOUR PROJECTS</span>
          <span style="font-size: 10px; color: var(--accent-primary); cursor: pointer;" id="add-project-link">+ Add Project</span>
        </div>
        <table class="data-table">
          <thead>
            <tr>
              <th style="width: 30%;">PROJECT</th>
              <th style="width: 15%;">TYPE</th>
              <th style="width: 20%;">FILES & VERSION</th>
              <th style="width: 20%;">VERIFICATION STATE</th>
              <th style="width: 15%; text-align: right;">ACTIONS</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td colspan="5" style="padding: 24px 14px; color: var(--text-secondary); text-align: left;">
                No user-created projects yet. Click "+ Add Project" to bring your software into an isolated verification workspace.
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Section 2: Demonstration Services -->
      <div class="table-card">
        <div class="table-heading-bar">DEMONSTRATION SERVICES</div>
        <table class="data-table">
          <thead>
            <tr>
              <th style="width: 30%;">PROJECT</th>
              <th style="width: 15%;">TYPE</th>
              <th style="width: 20%;">FILES & VERSION</th>
              <th style="width: 20%;">VERIFICATION STATE</th>
              <th style="width: 15%; text-align: right;">ACTIONS</th>
            </tr>
          </thead>
          <tbody id="demo-projects-table-body">
            <tr>
              <td colspan="5" style="text-align: center; padding: 24px;">Loading registered demonstration projects...</td>
            </tr>
          </tbody>
        </table>
      </div>
    `;

    this.bindEvents();
    await this.loadProjects();
  }

  bindEvents() {
    this.container.querySelector('#add-project-btn')?.addEventListener('click', () => {
      this.openModal('Add Custom Project', '<p>To verify a custom project, create a project directory in <code>projects/&lt;your-project&gt;</code> containing <code>provenance.yaml</code> and source code. Subprocess isolation ensures secure sandbox execution.</p>');
    });

    this.container.querySelector('#open-flagship-btn')?.addEventListener('click', () => {
      window.location.hash = '#workstation';
    });

    this.container.querySelector('#add-project-link')?.addEventListener('click', () => {
      this.openModal('Add Project', '<p>Custom project onboarding is governed by the project contract specification schema in <code>docs/architecture/API_CONTRACTS.md</code>.</p>');
    });
  }

  async loadProjects() {
    try {
      this.projects = await api.getProjects();
      const tbody = this.container.querySelector('#demo-projects-table-body');

      const projectStateMeta = {
        'order-service': {
          badgeClass: 'badge-fail',
          badgeText: 'V1 ? 7 faults',
          type: 'DEMONSTRATION'
        },
        'access-control': {
          badgeClass: 'badge-fail',
          badgeText: 'Privilege Escalation Detected',
          type: 'DEMONSTRATION'
        },
        'clean-reference': {
          badgeClass: 'badge-pass',
          badgeText: '0 Violations (Clean)',
          type: 'DEMONSTRATION'
        }
      };

      tbody.innerHTML = this.projects.map(p => {
        const meta = projectStateMeta[p.project_id] || {
          badgeClass: 'badge-neutral',
          badgeText: 'Registered',
          type: 'CUSTOM'
        };
        const fileCount = p.files?.length || 5;
        const invCount = p.contract?.invariants?.length || 0;

        return `
          <tr>
            <td>
              <strong>${escapeHtml(p.name)}</strong>
              <div style="font-size: 11px; color: var(--text-secondary); margin-top: 2px;">
                ${escapeHtml(p.description)} ? ${fileCount} files, ${invCount} invariants
              </div>
            </td>
            <td>
              <span class="badge badge-neutral" style="font-size: 10px;">${meta.type}</span>
            </td>
            <td style="color: var(--text-secondary);">
              ${fileCount} files ? V1
            </td>
            <td>
              <span class="badge ${meta.badgeClass}">${meta.badgeText}</span>
            </td>
            <td style="text-align: right;">
              <button class="btn btn-secondary open-workspace-btn" data-project-id="${escapeHtml(p.project_id)}" style="padding: 4px 10px; font-size: 11px;">
                Open Workspace
              </button>
            </td>
          </tr>
        `;
      }).join('');

      tbody.querySelectorAll('.open-workspace-btn').forEach(btn => {
        btn.addEventListener('click', (e) => {
          const pid = e.currentTarget.dataset.projectId;
          window.location.hash = '#workstation';
        });
      });
    } catch (err) {
      this.showToast(`Error loading projects: ${err.message}`, 'error');
    }
  }
}

function escapeHtml(str) {
  if (typeof str !== 'string') return String(str);
  return str
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}
