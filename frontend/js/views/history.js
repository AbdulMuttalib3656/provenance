import { api } from '../api.js';

export class HistoryView {
  constructor(container, showToast, openModal) {
    this.container = container;
    this.showToast = showToast;
    this.openModal = openModal;
    this.runs = [];
    this.selectedProject = '';
  }

  async render() {
    this.container.innerHTML = `
      <!-- Header -->
      <div class="page-top-bar">
        <div class="page-title-group">
          <h1 class="page-heading">VERIFICATION HISTORY</h1>
          <span class="page-subheading">Audit trail of real persisted verification runs, execution times, and detected invariant violations</span>
        </div>
      </div>

      <!-- Controls Bar -->
      <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 16px; flex-wrap: wrap; gap: 10px;">
        <div style="display: flex; align-items: center; gap: 8px;">
          <select id="hist-project-filter" class="select-compact" style="font-weight: 600;">
            <option value="">All Projects</option>
            <option value="order-service">Order & Payment Service</option>
            <option value="access-control">Access Control Service</option>
            <option value="clean-reference">Clean Reference Service</option>
          </select>
          <span id="hist-total-badge" class="badge badge-neutral">Loading...</span>
        </div>

        <div class="page-actions-group">
          <button id="hist-compare-diff-btn" class="btn btn-secondary">Compare V1 vs V2 Diff</button>
          <button id="hist-refresh-btn" class="btn btn-secondary">Refresh</button>
        </div>
      </div>

      <!-- History Table Card -->
      <div class="table-card">
        <table class="data-table">
          <thead>
            <tr>
              <th style="width: 14%;">RUN ID</th>
              <th style="width: 18%;">PROJECT</th>
              <th style="width: 8%;">VERSION</th>
              <th style="width: 16%;">METHODS</th>
              <th style="width: 16%;">STATUS & RESULT</th>
              <th style="width: 9%;">RUNTIME</th>
              <th style="width: 12%;">RECORDED</th>
              <th style="width: 7%; text-align: right;">ACTIONS</th>
            </tr>
          </thead>
          <tbody id="hist-table-body">
            <tr>
              <td colspan="8" style="text-align: center; padding: 24px;">Loading persisted verification runs...</td>
            </tr>
          </tbody>
        </table>
      </div>
    `;

    this.bindEvents();
    await this.loadRuns();
  }

  bindEvents() {
    const filterSelect = this.container.querySelector('#hist-project-filter');
    const refreshBtn = this.container.querySelector('#hist-refresh-btn');
    const compareBtn = this.container.querySelector('#hist-compare-diff-btn');

    filterSelect.addEventListener('change', async (e) => {
      this.selectedProject = e.target.value;
      await this.loadRuns();
    });

    refreshBtn.addEventListener('click', async () => {
      await this.loadRuns();
      this.showToast('Verification history refreshed.', 'info');
    });

    compareBtn.addEventListener('click', async () => {
      try {
        const diffData = await api.getRepairDiff('order-service');
        this.openModal('Unified Diff: V1 (Candidate Faulty) &rarr; V2 (Corrected)', `<pre class="diff-code-panel">${escapeHtml(diffData.diff)}</pre>`);
      } catch (err) {
        this.showToast(`Unable to load diff: ${err.message}`, 'error');
      }
    });
  }

  async loadRuns() {
    try {
      // Dynamically populate project filter if projects list is available
      try {
        const allProjects = await api.getProjects();
        const filterSelect = this.container.querySelector('#hist-project-filter');
        if (filterSelect && allProjects && allProjects.length > 0 && filterSelect.options.length <= 4) {
          const currentVal = filterSelect.value;
          filterSelect.innerHTML = '<option value="">All Projects</option>' +
            allProjects.map(p => `<option value="${p.project_id}">${p.name || p.project_id}</option>`).join('');
          filterSelect.value = currentVal;
        }
      } catch (e) {
        // Fallback to static options
      }
      this.runs = await api.getRuns(this.selectedProject || null);
      const totalBadge = this.container.querySelector('#hist-total-badge');
      totalBadge.textContent = `${this.runs.length} runs recorded`;

      const tbody = this.container.querySelector('#hist-table-body');
      if (this.runs.length === 0) {
        tbody.innerHTML = `
          <tr>
            <td colspan="8" style="text-align: center; padding: 24px; color: var(--text-secondary);">
              No verification runs recorded.
            </td>
          </tr>
        `;
        return;
      }

      tbody.innerHTML = this.runs.map(r => this.renderRunRow(r)).join('');

      tbody.querySelectorAll('.inspect-evidence-btn').forEach(btn => {
        btn.addEventListener('click', (e) => {
          const runId = e.currentTarget.dataset.runId;
          const run = this.runs.find(x => x.run_id === runId);
          if (run) {
            this.openModal(`Verification Run: ${run.run_id}`, `<pre class="diff-code-panel">${escapeHtml(JSON.stringify(run, null, 2))}</pre>`);
          }
        });
      });

      tbody.querySelectorAll('.go-workspace-btn').forEach(btn => {
        btn.addEventListener('click', () => {
          window.location.hash = '#workstation';
        });
      });
    } catch (err) {
      this.showToast(`Error reading history: ${err.message}`, 'error');
    }
  }

  renderRunRow(run) {
    const rawTime = run.created_at || run.timestamp;
    let formattedTime = 'Unavailable';
    if (rawTime) {
      try {
        formattedTime = new Date(rawTime).toLocaleString();
      } catch (_) {
        formattedTime = String(rawTime).replace('T', ' ').substring(0, 19);
      }
    }

    // Determine status badge
    let statusBadge = '';
    const st = String(run.status).toLowerCase();
    const faults = typeof run.fault_count === 'number' ? run.fault_count : (run.summary?.total_faults_detected || 0);

    if (st === 'passed') {
      statusBadge = '<span class="badge badge-pass">verified within bounds</span>';
    } else if (st === 'failed' && faults > 0) {
      statusBadge = `<span class="badge badge-fail">${faults} fault(s) detected</span>`;
    } else if (st === 'failed') {
      statusBadge = '<span class="badge badge-fail">execution failed</span>';
    } else if (st === 'completed_with_notices') {
      statusBadge = '<span class="badge badge-warn">completed with notices</span>';
    } else if (st === 'error') {
      statusBadge = '<span class="badge badge-fail">error</span>';
    } else if (st === 'timeout') {
      statusBadge = '<span class="badge badge-fail">timeout</span>';
    } else {
      statusBadge = `<span class="badge badge-neutral">${escapeHtml(st)}</span>`;
    }

    // Methods parsing
    let methodsArray = [];
    if (Array.isArray(run.methods)) {
      methodsArray = run.methods;
    } else if (run.methods && typeof run.methods === 'object') {
      methodsArray = Object.keys(run.methods);
    }
    const methodsDisplay = methodsArray.length > 0 ? methodsArray.join(', ') : 'none';

    // Duration formatting
    const durationVal = run.duration_s !== undefined ? run.duration_s : (run.summary?.pipeline_duration_s || 0.0);
    const durationText = typeof durationVal === 'number' ? `${durationVal.toFixed(3)}s` : 'Unavailable';

    const shortId = run.run_id ? run.run_id.substring(0, 18) : 'Unavailable';
    const projectName = {
      'order-service': 'Order & Payment Service',
      'access-control': 'Access Control Service',
      'clean-reference': 'Clean Reference Service'
    }[run.project_id] || run.project_id || 'Unknown';

    const versionText = `V${run.version || run.candidate_version || '1'}`;

    return `
      <tr>
        <td><code title="${escapeHtml(run.run_id)}">${escapeHtml(shortId)}</code></td>
        <td><strong>${escapeHtml(projectName)}</strong></td>
        <td><span class="badge badge-neutral" style="font-size: 10px;">${versionText}</span></td>
        <td><code style="font-size: 11px;">${escapeHtml(methodsDisplay)}</code></td>
        <td>${statusBadge}</td>
        <td style="color: var(--text-secondary);">${escapeHtml(durationText)}</td>
        <td style="color: var(--text-secondary); font-size: 11px;">${escapeHtml(formattedTime)}</td>
        <td style="text-align: right; white-space: nowrap;">
          <button class="btn btn-secondary inspect-evidence-btn" data-run-id="${escapeHtml(run.run_id)}" style="padding: 2px 6px; font-size: 10px; margin-right: 4px;">
            Inspect
          </button>
          <button class="btn btn-secondary go-workspace-btn" style="padding: 2px 6px; font-size: 10px;">
            Workspace
          </button>
        </td>
      </tr>
    `;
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
