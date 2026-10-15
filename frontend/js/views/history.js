import { api } from '../api.js';

export class HistoryView {
  constructor(container, showToast, openModal) {
    this.container = container;
    this.showToast = showToast;
    this.openModal = openModal;
    this.runs = [];
    this.filterProject = '';
  }

  async render() {
    this.container.innerHTML = `
      <div class="view-header">
        <div class="view-title-row">
          <h1 class="view-title">Verification History</h1>
          <span class="badge badge-neutral" id="runs-count-badge">Loading...</span>
        </div>
        <p class="view-subtitle">Immutable audit trail of all executed candidate verification runs and diagnostic findings.</p>
      </div>

      <div class="card" style="margin-bottom: 16px; padding: 12px 16px; display: flex; align-items: center; justify-content: space-between;">
        <div class="control-group">
          <label class="control-label" for="history-filter-project">Filter by Project:</label>
          <select id="history-filter-project" class="select-input">
            <option value="">All Projects</option>
            <option value="order-service">Order Service</option>
            <option value="access-control">Access Control</option>
            <option value="clean-reference">Clean Reference</option>
          </select>
        </div>
        <button id="refresh-history-btn" class="btn btn-secondary">Refresh History</button>
      </div>

      <div class="table-responsive">
        <table class="data-table">
          <thead>
            <tr>
              <th>Run ID</th>
              <th>Timestamp</th>
              <th>Project</th>
              <th>Candidate</th>
              <th>Methods</th>
              <th>Status</th>
              <th>Faults</th>
              <th>Duration</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody id="runs-table-body">
            <tr>
              <td colspan="9" style="text-align: center; padding: 30px;">Loading verification history...</td>
            </tr>
          </tbody>
        </table>
      </div>
    `;

    this.bindEvents();
    await this.loadRuns();
  }

  bindEvents() {
    const filterSelect = this.container.querySelector('#history-filter-project');
    const refreshBtn = this.container.querySelector('#refresh-history-btn');

    filterSelect.addEventListener('change', async (e) => {
      this.filterProject = e.target.value;
      await this.loadRuns();
    });

    refreshBtn.addEventListener('click', async () => {
      await this.loadRuns();
      this.showToast('Verification history refreshed.', 'info');
    });
  }

  async loadRuns() {
    try {
      this.runs = await api.getRuns(this.filterProject || null);
      const countBadge = this.container.querySelector('#runs-count-badge');
      countBadge.textContent = `${this.runs.length} Runs Recorded`;

      const tbody = this.container.querySelector('#runs-table-body');
      if (this.runs.length === 0) {
        tbody.innerHTML = `
          <tr>
            <td colspan="9" style="text-align: center; padding: 30px; color: var(--text-secondary);">
              No verification runs recorded for this selection.
            </td>
          </tr>
        `;
        return;
      }

      tbody.innerHTML = this.runs.map(r => this.renderRunRow(r)).join('');

      tbody.querySelectorAll('.view-run-btn').forEach(btn => {
        btn.addEventListener('click', (e) => {
          const runId = e.currentTarget.dataset.runId;
          const runData = this.runs.find(x => x.run_id === runId);
          if (runData) this.showRunDetails(runData);
        });
      });
    } catch (err) {
      this.showToast(`Error loading history: ${err.message}`, 'error');
    }
  }

  renderRunRow(run) {
    const isPass = run.status === 'passed';
    const stBadge = isPass ? 'badge-pass' : 'badge-fail';
    const methods = run.methods_evaluated || (run.methods ? Object.keys(run.methods) : []);

    return `
      <tr>
        <td><code>${escapeHtml(run.run_id.substring(0, 16))}...</code></td>
        <td style="color: var(--text-secondary);">${escapeHtml(run.timestamp ? run.timestamp.replace('T', ' ').substring(0, 19) : '?')}</td>
        <td><strong>${escapeHtml(run.project_id)}</strong></td>
        <td><span class="badge badge-neutral">v${escapeHtml(run.candidate_version || run.version || '1')}</span></td>
        <td>${methods.map(m => `<code style="margin-right: 4px;">${escapeHtml(m)}</code>`).join('')}</td>
        <td><span class="badge ${stBadge}">${escapeHtml(run.status.toUpperCase())}</span></td>
        <td><strong>${run.total_faults || 0}</strong></td>
        <td style="color: var(--text-secondary);">${run.total_duration_s ? run.total_duration_s.toFixed(2) + 's' : '?'}</td>
        <td>
          <button class="btn btn-secondary view-run-btn" data-run-id="${escapeHtml(run.run_id)}" style="padding: 3px 8px; font-size: 11px;">
            View
          </button>
        </td>
      </tr>
    `;
  }

  showRunDetails(run) {
    const content = `
      <div style="display: flex; flex-direction: column; gap: 12px;">
        <div style="display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid var(--border-light); padding-bottom: 8px;">
          <div>
            <strong>Run ID:</strong> <code>${escapeHtml(run.run_id)}</code>
          </div>
          <span class="badge ${run.status === 'passed' ? 'badge-pass' : 'badge-fail'}">${escapeHtml(run.status.toUpperCase())}</span>
        </div>

        <div style="font-size: 12px; display: grid; grid-template-columns: 1fr 1fr; gap: 8px;">
          <div><strong>Project:</strong> ${escapeHtml(run.project_id)}</div>
          <div><strong>Candidate:</strong> v${escapeHtml(run.candidate_version || run.version || '1')}</div>
          <div><strong>Timestamp:</strong> ${escapeHtml(run.timestamp)}</div>
          <div><strong>Duration:</strong> ${run.total_duration_s ? run.total_duration_s.toFixed(2) + 's' : '?'}</div>
        </div>

        <h4 style="font-size: 12px; font-weight: 700; margin-top: 6px; text-transform: uppercase;">Recorded Result Payload</h4>
        <pre class="code-container" style="max-height: 300px;">${escapeHtml(JSON.stringify(run, null, 2))}</pre>
      </div>
    `;

    this.openModal(`Verification Run: ${run.run_id}`, content);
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
