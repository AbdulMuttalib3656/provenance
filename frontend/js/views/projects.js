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
          <h1 class="page-heading">PROJECTS DIRECTORY</h1>
          <span class="page-subheading">Distinguish user-imported archives from pre-configured demonstration services.</span>
        </div>
        <div class="page-actions-group">
          <button class="btn btn-primary" id="add-project-btn">+ UPLOAD ARCHIVE</button>
          <button class="btn btn-secondary" id="open-flagship-btn">Open Flagship Demo</button>
        </div>
      </div>

      <p style="font-size: 13px; color: var(--text-secondary); margin-bottom: 22px;">
        Inspect imported candidate source code, formal contracts, and verification results across isolated workspaces.
      </p>

      <!-- Section 1: User Projects -->
      <div class="table-card" style="margin-bottom: 24px;">
        <div class="table-heading-bar" style="display: flex; justify-content: space-between; align-items: center;">
          <span>USER-IMPORTED PROJECTS</span>
          <span style="font-size: 11px; color: var(--accent-primary); cursor: pointer; font-weight: 600;" id="add-project-link">+ Upload Archive</span>
        </div>
        <table class="data-table">
          <thead>
            <tr>
              <th style="width: 32%;">PROJECT & DESCRIPTION</th>
              <th style="width: 14%;">TYPE</th>
              <th style="width: 20%;">FILES & VERSIONS</th>
              <th style="width: 20%;">VERIFICATION STATUS</th>
              <th style="width: 14%; text-align: right;">ACTION</th>
            </tr>
          </thead>
          <tbody id="user-projects-table-body">
            <tr>
              <td colspan="5" style="text-align: center; padding: 24px;">Loading user projects...</td>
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
              <th style="width: 32%;">SERVICE & SPECIFICATION</th>
              <th style="width: 14%;">TYPE</th>
              <th style="width: 20%;">FILES & CANDIDATES</th>
              <th style="width: 20%;">INITIAL STATUS</th>
              <th style="width: 14%; text-align: right;">ACTION</th>
            </tr>
          </thead>
          <tbody id="demo-projects-table-body">
            <tr>
              <td colspan="5" style="text-align: center; padding: 24px;">Loading registered demonstration services...</td>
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
      window.location.hash = '#start-verifying';
    });

    this.container.querySelector('#open-flagship-btn')?.addEventListener('click', () => {
      window.location.hash = '#workstation?project=order-service';
    });

    this.container.querySelector('#add-project-link')?.addEventListener('click', () => {
      window.location.hash = '#start-verifying';
    });
  }

  async loadProjects() {
    try {
      this.projects = await api.getProjects();
      const userTbody = this.container.querySelector('#user-projects-table-body');
      const demoTbody = this.container.querySelector('#demo-projects-table-body');

      const userProjects = this.projects.filter(p => p.type === 'imported' || p.tags?.includes('imported') || p.tags?.includes('custom'));
      const demoProjects = this.projects.filter(p => p.type === 'demo' || (!p.tags?.includes('imported') && !p.tags?.includes('custom')));

      // Render User Projects
      if (userProjects.length === 0) {
        userTbody.innerHTML = `
          <tr>
            <td colspan="5" style="padding: 24px 14px; color: var(--text-secondary); text-align: left;">
              No user-created projects yet. Click "+ Upload Archive" to ingest your candidate code into an isolated workspace.
            </td>
          </tr>
        `;
      } else {
        userTbody.innerHTML = userProjects.map(p => {
          const fileCount = p.files?.length || 0;
          const invCount = p.contract?.invariants?.length || 0;
          const testCount = p.tests?.length || 0;
          const statusText = testCount > 0 ? `Awaiting Verification (${testCount} tests)` : (p.verification_supported ? 'Awaiting Verification' : 'Inspection Only');
          const statusBadge = 'badge-neutral';

          return `
            <tr>
              <td>
                <strong>${escapeHtml(p.name)}</strong>
                <div style="font-size: 11px; color: var(--text-secondary); margin-top: 2px;">
                  ${escapeHtml(p.description || 'Custom user-uploaded project archive.')} ? ${fileCount} files, ${invCount} invariant(s)
                </div>
              </td>
              <td>
                <span class="badge badge-neutral" style="font-size: 10px;">IMPORTED</span>
              </td>
              <td style="color: var(--text-secondary);">
                ${fileCount} file(s) &bull; Candidate V1
              </td>
              <td>
                <span class="badge ${statusBadge}">${statusText}</span>
              </td>
              <td style="text-align: right;">
                <button class="btn btn-secondary open-workspace-btn" data-project-id="${escapeHtml(p.project_id)}" style="padding: 4px 10px; font-size: 11px;">
                  Open Workspace
                </button>
              </td>
            </tr>
          `;
        }).join('');
      }

      // Render Demonstration Projects - strictly neutral initial status before execution
      demoTbody.innerHTML = demoProjects.map(p => {
        const fileCount = p.files?.length || 0;
        const invCount = p.contract?.invariants?.length || 0;
        const versionsLabel = p.versions && p.versions.length > 1
          ? p.versions.map(v => 'V' + v).join(', ')
          : 'V1';

        return `
          <tr>
            <td>
              <strong>${escapeHtml(p.name)}</strong>
              <div style="font-size: 11px; color: var(--text-secondary); margin-top: 2px;">
                ${escapeHtml(p.description)} ? ${fileCount} files, ${invCount} invariant(s)
              </div>
            </td>
            <td>
              <span class="badge badge-neutral" style="font-size: 10px;">DEMONSTRATION</span>
            </td>
            <td style="color: var(--text-secondary);">
              ${fileCount} files &bull; Candidates: ${escapeHtml(versionsLabel)}
            </td>
            <td>
              <span class="badge badge-neutral">Awaiting Verification</span>
            </td>
            <td style="text-align: right;">
              <button class="btn btn-secondary open-workspace-btn" data-project-id="${escapeHtml(p.project_id)}" style="padding: 4px 10px; font-size: 11px;">
                Open Workspace
              </button>
            </td>
          </tr>
        `;
      }).join('');

      // Bind all workspace open buttons
      this.container.querySelectorAll('.open-workspace-btn').forEach(btn => {
        btn.addEventListener('click', (e) => {
          const pid = e.currentTarget.dataset.projectId;
          window.location.hash = '#workstation?project=' + encodeURIComponent(pid);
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
