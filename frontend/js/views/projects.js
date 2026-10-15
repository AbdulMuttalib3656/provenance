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
      <div class="view-header">
        <div class="view-title-row">
          <h1 class="view-title">Projects Directory</h1>
          <span class="badge badge-neutral" id="project-count-badge">Loading...</span>
        </div>
        <p class="view-subtitle">Registered verification targets with candidate implementations and formal contract specifications.</p>
      </div>

      <div id="projects-grid" style="display: grid; grid-template-columns: repeat(auto-fill, minmax(360px, 1fr)); gap: 16px;">
        <div class="card" style="padding: 24px; text-align: center; color: var(--text-secondary);">Loading registered projects...</div>
      </div>
    `;

    await this.loadProjects();
  }

  async loadProjects() {
    try {
      this.projects = await api.getProjects();
      const countBadge = this.container.querySelector('#project-count-badge');
      countBadge.textContent = `${this.projects.length} Projects`;

      const grid = this.container.querySelector('#projects-grid');
      if (this.projects.length === 0) {
        grid.innerHTML = '<div class="card" style="padding: 24px;">No projects registered.</div>';
        return;
      }

      grid.innerHTML = this.projects.map(p => this.renderProjectCard(p)).join('');

      // Bind actions
      grid.querySelectorAll('.open-workstation-btn').forEach(btn => {
        btn.addEventListener('click', (e) => {
          const pid = e.currentTarget.dataset.projectId;
          if (this.navigateTo) {
            window.location.hash = '#workstation';
          }
        });
      });

      grid.querySelectorAll('.view-project-details-btn').forEach(btn => {
        btn.addEventListener('click', (e) => {
          const pid = e.currentTarget.dataset.projectId;
          const proj = this.projects.find(x => x.project_id === pid);
          if (proj) this.showProjectDetails(proj);
        });
      });
    } catch (err) {
      this.showToast(`Error loading projects: ${err.message}`, 'error');
    }
  }

  renderProjectCard(project) {
    const contract = project.contract;
    const invCount = contract?.invariants?.length || 0;
    const versions = project.versions || ['1'];

    return `
      <div class="card" style="display: flex; flex-direction: column; justify-content: space-between;">
        <div>
          <div style="display: flex; align-items: flex-start; justify-content: space-between; margin-bottom: 8px;">
            <h3 style="font-size: 15px; font-weight: 700; color: var(--text-primary);">${escapeHtml(project.name)}</h3>
            <span class="badge badge-neutral"><code>${escapeHtml(project.project_id)}</code></span>
          </div>

          <p style="font-size: 12px; color: var(--text-secondary); margin-bottom: 12px; line-height: 1.5;">
            ${escapeHtml(project.description)}
          </p>

          <div style="display: flex; flex-wrap: wrap; gap: 4px; margin-bottom: 12px;">
            ${(project.tags || []).map(t => `
              <span style="font-size: 10px; padding: 2px 6px; background: var(--bg-surface-alt); border: 1px solid var(--border-light); border-radius: var(--radius-sm); color: var(--text-secondary);">
                ${escapeHtml(t)}
              </span>
            `).join('')}
          </div>

          <div style="border-top: 1px solid var(--border-light); padding-top: 10px; margin-bottom: 14px; font-size: 11px; color: var(--text-secondary); display: flex; flex-direction: column; gap: 4px;">
            <div><strong>Candidate Versions:</strong> ${versions.map(v => `v${v}`).join(', ')}</div>
            <div><strong>Default Source:</strong> <code>${escapeHtml(project.default_file)}</code></div>
            <div><strong>Contract Invariants:</strong> ${invCount > 0 ? `${invCount} declared` : 'None defined'}</div>
          </div>
        </div>

        <div style="display: flex; gap: 8px; border-top: 1px solid var(--border-light); padding-top: 12px;">
          <button class="btn btn-primary open-workstation-btn" data-project-id="${escapeHtml(project.project_id)}" style="flex: 1;">
            Open in Workstation
          </button>
          <button class="btn btn-secondary view-project-details-btn" data-project-id="${escapeHtml(project.project_id)}">
            Details
          </button>
        </div>
      </div>
    `;
  }

  showProjectDetails(project) {
    const contract = project.contract;
    const invariants = contract?.invariants || [];

    const content = `
      <div style="display: flex; flex-direction: column; gap: 14px;">
        <div>
          <h4 style="font-size: 14px; font-weight: 700;">${escapeHtml(project.name)} (<code>${escapeHtml(project.project_id)}</code>)</h4>
          <p style="font-size: 12px; color: var(--text-secondary); margin-top: 4px;">${escapeHtml(project.description)}</p>
        </div>

        <div class="callout callout-info">
          <strong>Immutability & Safety Policy:</strong>
          Candidate source files are immutable during verification execution. Subprocesses run in isolated working directories with read-only source binds and execution timeouts.
        </div>

        <div>
          <h5 style="font-size: 12px; font-weight: 600; margin-bottom: 6px; text-transform: uppercase; color: var(--text-secondary);">
            Contract Specification (${invariants.length} Invariants)
          </h5>
          ${invariants.length > 0 ? `
            <div style="display: flex; flex-direction: column; gap: 6px; max-height: 240px; overflow-y: auto;">
              ${invariants.map(inv => `
                <div style="padding: 8px; background: var(--bg-surface-alt); border: 1px solid var(--border-light); border-radius: var(--radius-sm); font-size: 11px;">
                  <strong style="font-family: var(--font-mono); color: var(--accent-primary);">${escapeHtml(inv.id)}</strong>
                  <div style="color: var(--text-primary); margin-top: 2px;">${escapeHtml(inv.description)}</div>
                  <div style="color: var(--text-muted); margin-top: 2px;">Expected: <code>${escapeHtml(String(inv.expected))}</code></div>
                </div>
              `).join('')}
            </div>
          ` : '<p style="font-size: 12px; color: var(--text-secondary);">No formal invariants defined.</p>'}
        </div>
      </div>
    `;

    this.openModal(`Project Specification: ${project.name}`, content);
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
