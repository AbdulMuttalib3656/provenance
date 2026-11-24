import { api } from '../api.js';

export class WorkstationView {
  constructor(container, showToast, openModal) {
    this.container = container;
    this.showToast = showToast;
    this.openModal = openModal;
    this.projects = [];
    this.selectedProject = null;
    this.selectedVersion = '1';
    this.currentFileContent = '';
    this.selectedFilePath = '';
    this.lastVerificationResult = null;
    this.selectedFaultIndex = 0;
    this.isVerifying = false;
  }

  async render() {
    this.container.innerHTML = `
      <!-- Top Action Bar -->
      <div class="workstation-top-controls">
        <div class="ws-breadcrumb">
          <span class="ws-breadcrumb-crumb">Projects</span>
          <span style="color: var(--text-muted); margin: 0 4px;">&rsaquo;</span>
          <select id="ws-project-select" class="select-compact" style="font-weight: 700;">
            <option value="">Loading projects...</option>
          </select>
          <span style="margin-left: 12px; font-size: 12px; color: var(--text-secondary); font-weight: 500;">Version:</span>
          <select id="ws-version-select" class="select-compact">
            <option value="1">V1 (Candidate)</option>
          </select>
          <span id="ws-fault-badge" class="badge badge-neutral" style="margin-left: 8px;">Not Run</span>
        </div>

        <div class="page-actions-group">
          <button id="ws-run-verify-btn" class="btn btn-primary">
            <span>Run Verification</span>
          </button>
          <button id="ws-manual-edit-btn" class="btn btn-secondary">
            <span>Edit Code</span>
          </button>
          <button id="ws-compare-diff-btn" class="btn btn-secondary" style="display: none;">
            <span>Benchmark Reference V2</span>
          </button>
        </div>
      </div>

      <!-- Verification Readiness & Preparation Bar -->
      <div class="readiness-summary-bar" id="ws-readiness-bar" style="background: var(--bg-surface); border: 1px solid var(--border-light); border-radius: 6px; padding: 10px 16px; margin-bottom: 14px; display: flex; align-items: center; justify-content: space-between; font-size: 12px;">
        <div style="display: flex; align-items: center; gap: 14px;">
          <span style="font-weight: 700; color: var(--text-primary); text-transform: uppercase; letter-spacing: 0.5px; font-size: 11px;">Verification Readiness:</span>
          <div id="readiness-badges-container" style="display: flex; gap: 8px; align-items: center;">
            <span class="badge badge-neutral">Loading readiness...</span>
          </div>
        </div>
        <div id="readiness-actions-container" style="display: flex; gap: 8px; align-items: center;">
          <button id="ws-open-prep-btn" class="btn btn-secondary" style="font-size: 11px; padding: 4px 10px;">
            <span>Preparation Workspace</span>
          </button>
        </div>
      </div>

      <!-- Main Layout Body: Dual-Tier Integrated Engineering Dashboard -->
      <div class="workstation-dashboard-wrapper">
        <!-- Upper Tier: Three-Column Grid -->
        <div class="workstation-layout-grid" id="ws-layout-main">
          <!-- Column 1: Project Files Tree -->
          <div class="panel-files-tree">
            <div class="panel-header-label" style="display: flex; justify-content: space-between;">
              <span>PROJECT FILES</span>
              <span id="ws-file-count-badge" style="font-size: 10px; color: var(--text-muted);"></span>
            </div>
            <ul class="file-tree-list" id="ws-file-tree">
              <li class="file-tree-item">Loading files...</li>
            </ul>
          </div>

          <!-- Column 2: Code Viewer -->
          <div class="panel-code-viewer">
            <div class="code-header-bar">
              <span id="ws-code-filename" style="font-weight: 600; font-family: var(--font-mono); font-size: 11.5px;">src/order_service.py</span>
              <div style="display: flex; gap: 8px; align-items: center;">
                <span id="ws-code-meta" style="color: var(--text-muted); font-size: 11px;">python</span>
                <button class="btn btn-secondary" id="ws-code-quick-edit" style="padding: 2px 8px; font-size: 10.5px;">Edit</button>
              </div>
            </div>
            <div class="code-body" id="ws-code-content">Loading source code...</div>
          </div>

          <!-- Column 3: Results & Diagnostic Inspector -->
          <div class="panel-results">
            <!-- Faults Banner -->
            <div class="faults-summary-banner" id="ws-results-banner">
              Verification suite not yet executed. Click "Run Verification".
            </div>

            <!-- Methods Breakdown Table -->
            <table class="methods-table-compact">
              <tbody>
                <tr>
                  <td>
                    <strong>T1 Conventional Tests</strong>
                    <div id="m-desc-t1" style="font-size: 10px; color: var(--text-muted);">Deterministic unit and boundary tests</div>
                  </td>
                  <td id="m-status-t1" style="text-align: right;"><span class="badge badge-neutral">NOT RUN</span></td>
                </tr>
                <tr>
                  <td>
                    <strong>T2 Hypothesis Properties</strong>
                    <div id="m-desc-t2" style="font-size: 10px; color: var(--text-muted);">Property-based fuzzing and shrinking</div>
                  </td>
                  <td id="m-status-t2" style="text-align: right;"><span class="badge badge-neutral">NOT RUN</span></td>
                </tr>
                <tr>
                  <td>
                    <strong>T3-G Bounded Z3 SMT</strong>
                    <div id="m-desc-t3-g" style="font-size: 10px; color: var(--text-muted);">Discrete state model verification (K=6)</div>
                  </td>
                  <td id="m-status-t3-g" style="text-align: right;"><span class="badge badge-neutral">NOT RUN</span></td>
                </tr>
                <tr>
                  <td>
                    <strong>T3-L AI Formalization</strong>
                    <div id="m-desc-t3-l" style="font-size: 10px; color: var(--text-muted);">Exploratory natural-language invariant proposals</div>
                  </td>
                  <td id="m-status-t3-l" style="text-align: right;"><span class="badge badge-neutral">OFFLINE</span></td>
                </tr>
              </tbody>
            </table>

            <!-- Fault Selector Tabs -->
            <div id="ws-fault-selector-section" style="display: none; margin-top: 10px;">
              <div class="panel-header-label" style="margin-bottom: 6px;">SELECT FAULT TO INSPECT</div>
              <div class="fault-tabs-selector" id="ws-fault-tabs"></div>

              <!-- Diagnostic Card -->
              <div class="diagnostic-card" id="ws-diagnostic-card" style="margin-top: 8px;"></div>
            </div>
          </div>
        </div>

        <!-- Lower Tier: Invariant Spec & Counterexample Trace -->
        <div class="workstation-bottom-grid" id="ws-bottom-section">
          <div class="card" style="padding: 12px;">
            <div class="panel-header-label" style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
              <span>FORMAL SPECIFICATION (PROVENANCE.YAML)</span>
              <button class="btn btn-secondary" id="ws-view-spec-btn" style="padding: 2px 8px; font-size: 10px;">View Full Specification</button>
            </div>
            <div id="ws-spec-content" style="font-size: 11.5px; color: var(--text-secondary); max-height: 140px; overflow-y: auto;">
              Loading specification invariants...
            </div>
          </div>

          <div class="card" style="padding: 12px;">
            <div class="panel-header-label" style="margin-bottom: 8px;">COUNTEREXAMPLE & EXECUTION TRACE</div>
            <div class="trace-box" id="ws-counterexample-box">
              Run verification to inspect minimal reproducing counterexample traces.
            </div>
          </div>
        </div>
      </div>
    `;

    this.bindEvents();
    await this.loadInitialData();
  }

  bindEvents() {
    const projectSelect = this.container.querySelector('#ws-project-select');
    const versionSelect = this.container.querySelector('#ws-version-select');
    const verifyBtn = this.container.querySelector('#ws-run-verify-btn');
    const compareDiffBtn = this.container.querySelector('#ws-compare-diff-btn');
    const manualEditBtn = this.container.querySelector('#ws-manual-edit-btn');
    const quickEditBtn = this.container.querySelector('#ws-code-quick-edit');
    const viewSpecBtn = this.container.querySelector('#ws-view-spec-btn');

    projectSelect.addEventListener('change', async (e) => {
      this.selectedProject = this.projects.find(p => p.project_id === e.target.value);
      this.updateVersionDropdown();
      this.updateReferenceButtonVisibility();
      await this.loadFileTree();
      await this.loadCurrentFile();
      this.renderSpecPanel();
      this.resetVerificationUI();
        await this.loadReadiness();
    });

    versionSelect.addEventListener('change', async (e) => {
      this.selectedVersion = e.target.value;
      await this.loadFileTree();
      await this.loadCurrentFile();
      this.resetVerificationUI();
        await this.loadReadiness();
    });

    verifyBtn.addEventListener('click', async () => {
      await this.runVerification();
    });

    compareDiffBtn.addEventListener('click', async () => {
      await this.openReferenceDiffModal();
    });

    manualEditBtn.addEventListener('click', () => {
      this.openManualEditModal();
    });

    quickEditBtn.addEventListener('click', () => {
      this.openManualEditModal();
    });

    viewSpecBtn.addEventListener('click', () => {
      this.openSpecModal();
    });

    const openPrepBtn = this.container.querySelector('#ws-open-prep-btn');
    if (openPrepBtn) {
      openPrepBtn.addEventListener('click', () => {
        this.openPreparationWorkspace();
      });
    }
  }

  async loadInitialData() {
    try {
      const hash = window.location.hash;
      const queryPart = hash.includes('?') ? hash.split('?')[1] : '';
      const params = new URLSearchParams(queryPart);
      const initialProjectId = params.get('project');

      this.projects = await api.getProjects();
      const projectSelect = this.container.querySelector('#ws-project-select');
      projectSelect.innerHTML = this.projects.map(p =>
        `<option value="${p.project_id}">${escapeHtml(p.name || p.project_id)}</option>`
      ).join('');

      if (this.projects.length > 0) {
        if (initialProjectId && this.projects.find(p => p.project_id === initialProjectId)) {
          this.selectedProject = this.projects.find(p => p.project_id === initialProjectId);
        } else {
          this.selectedProject = this.projects.find(p => p.project_id === 'order-service') || this.projects[0];
        }
        projectSelect.value = this.selectedProject.project_id;
        this.updateVersionDropdown();
        this.updateReferenceButtonVisibility();
        await this.loadFileTree();
        await this.loadCurrentFile();
        this.renderSpecPanel();
        this.resetVerificationUI();
        await this.loadReadiness();
      }
    } catch (err) {
      this.showToast(`Failed loading projects: ${err.message}`, 'error');
    }
  }

  updateReferenceButtonVisibility() {
    const compareDiffBtn = this.container.querySelector('#ws-compare-diff-btn');
    if (!compareDiffBtn) return;
    if (this.selectedProject?.project_id === 'order-service') {
      compareDiffBtn.style.display = 'inline-block';
    } else {
      compareDiffBtn.style.display = 'none';
    }
  }

  updateVersionDropdown() {
    const versionSelect = this.container.querySelector('#ws-version-select');
    if (!this.selectedProject || !this.selectedProject.versions) {
      versionSelect.innerHTML = `<option value="1">V1 (Candidate)</option>`;
      this.selectedVersion = '1';
      return;
    }

    versionSelect.innerHTML = this.selectedProject.versions.map(v => {
      let label = `Candidate V${v}`;
      if (this.selectedProject.project_id === 'order-service') {
        label = v === '1' ? 'V1 (Faulty Candidate)' : (v === '2' ? 'V2 (Reference Baseline)' : `Candidate V${v}`);
      }
      return `<option value="${v}">${label}</option>`;
    }).join('');

    this.selectedVersion = this.selectedProject.versions.includes(this.selectedVersion)
      ? this.selectedVersion
      : this.selectedProject.versions[0];
    versionSelect.value = this.selectedVersion;
  }

  async loadFileTree() {
    const treeEl = this.container.querySelector('#ws-file-tree');
    const badgeEl = this.container.querySelector('#ws-file-count-badge');
    if (!this.selectedProject) return;

    try {
      const projDetail = await api.getProject(this.selectedProject.project_id);
      this.selectedProject = projDetail;
      const files = projDetail.files || [];
      if (badgeEl) badgeEl.textContent = `${files.length} files`;

      // Select file matching current candidate version
      if (this.selectedVersion === '2' && files.some(f => f.includes('_v2.py'))) {
        this.selectedFilePath = files.find(f => f.includes('_v2.py'));
      } else if (this.selectedVersion === '3' && files.some(f => f.includes('_v3.py'))) {
        this.selectedFilePath = files.find(f => f.includes('_v3.py'));
      } else {
        this.selectedFilePath = projDetail.default_file || files.find(f => f.endsWith('.py')) || files[0] || 'provenance.yaml';
      }

      const pyIcon = `<svg viewBox="0 0 24 24" width="13" height="13" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round" style="vertical-align: -2px;" aria-hidden="true"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path><polyline points="14 2 14 8 20 8"></polyline><polyline points="10 13 8 15 10 17"></polyline><polyline points="14 13 16 15 14 17"></polyline></svg>`;
      const yamlIcon = `<svg viewBox="0 0 24 24" width="13" height="13" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round" style="vertical-align: -2px;" aria-hidden="true"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path><polyline points="14 2 14 8 20 8"></polyline><line x1="9" y1="13" x2="15" y2="13"></line><line x1="9" y1="17" x2="13" y2="17"></line></svg>`;
      const fileIcon = `<svg viewBox="0 0 24 24" width="13" height="13" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round" style="vertical-align: -2px;" aria-hidden="true"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path><polyline points="14 2 14 8 20 8"></polyline></svg>`;

      treeEl.innerHTML = files.map(file => {
        const isSelected = file === this.selectedFilePath;
        const icon = file.endsWith('.py') ? pyIcon : ((file.endsWith('.yaml') || file.endsWith('.yml')) ? yamlIcon : fileIcon);
        return `
          <li class="file-tree-item ${isSelected ? 'selected' : ''}" data-file="${escapeHtml(file)}">
            <span style="display: inline-flex; align-items: center; color: var(--text-muted);">${icon}</span>
            <span style="margin-left: 6px;">${escapeHtml(file)}</span>
          </li>
        `;
      }).join('');

      treeEl.querySelectorAll('.file-tree-item').forEach(item => {
        item.addEventListener('click', async (e) => {
          treeEl.querySelectorAll('.file-tree-item').forEach(i => i.classList.remove('selected'));
          e.currentTarget.classList.add('selected');
          this.selectedFilePath = e.currentTarget.dataset.file;
          await this.loadCurrentFile();
        });
      });
    } catch (_) {
      treeEl.innerHTML = `<li class="file-tree-item selected" data-file="provenance.yaml"><svg viewBox="0 0 24 24" width="13" height="13" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round" style="vertical-align: -2px; margin-right: 6px;" aria-hidden="true"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path><polyline points="14 2 14 8 20 8"></polyline></svg>provenance.yaml</li>`;
      this.selectedFilePath = 'provenance.yaml';
    }
  }

  async loadCurrentFile() {
    const codeEl = this.container.querySelector('#ws-code-content');
    const filenameEl = this.container.querySelector('#ws-code-filename');
    const metaEl = this.container.querySelector('#ws-code-meta');

    if (!this.selectedProject || !this.selectedFilePath) return;

    filenameEl.textContent = this.selectedFilePath;
    metaEl.textContent = this.selectedFilePath.endsWith('.py') ? 'python' : (this.selectedFilePath.endsWith('.yaml') ? 'yaml' : 'text');

    try {
      const res = await api.getProjectFile(this.selectedProject.project_id, this.selectedFilePath);
      this.currentFileContent = res.content || '';
      this.renderCodeContent(codeEl, this.currentFileContent);
    } catch (err) {
      codeEl.innerHTML = `<div style="padding: 14px; color: var(--status-fail);">Failed to load file: ${escapeHtml(err.message)}</div>`;
    }
  }

  renderCodeContent(container, content) {
    const lines = content.split('\n');
    const totalLines = lines.length;
    this.container.querySelector('#ws-code-meta').textContent = `${this.selectedFilePath.split('.').pop()}, ${totalLines} lines`;

    // Highlight fault lines if any
    const highlightLines = [];
    if (this.lastVerificationResult && this.lastVerificationResult.findings) {
      const finding = this.lastVerificationResult.findings[this.selectedFaultIndex];
      if (finding && finding.source_line) {
        highlightLines.push(parseInt(finding.source_line, 10));
      }
    }

    container.innerHTML = lines.map((line, idx) => {
      const lineNum = idx + 1;
      const isHighlighted = highlightLines.includes(lineNum);
      return '<div class="code-line ' + (isHighlighted ? 'fault-highlight' : '') + '" id="code-line-' + lineNum + '"><span class="code-line-num">' + lineNum + '</span><span class="code-line-text">' + escapeHtml(line) + '</span></div>';
    }).join('');
  }

  renderSpecPanel() {
    const specBox = this.container.querySelector('#ws-spec-content');
    if (this.selectedProject?.contract?.invariants?.length) {
      const invs = this.selectedProject.contract.invariants;
      specBox.innerHTML = `
        <div style="font-family: var(--font-mono); font-size: 11px; line-height: 1.5; color: var(--text-primary);">
          <strong>Contract ${escapeHtml(this.selectedProject.name)}</strong> {<br>
          ${invs.map(inv => `
            &nbsp;&nbsp;<strong>invariant ${escapeHtml(inv.id || 'unnamed')}:</strong><br>
            &nbsp;&nbsp;&nbsp;&nbsp;${escapeHtml(inv.description || inv.formula || 'declared requirement')}<br>
          `).join('<br>')}
          }
        </div>
      `;
    } else {
      specBox.textContent = 'Behavioral invariant specification loaded from provenance.yaml.';
    }
  }

  resetVerificationUI() {
    this.lastVerificationResult = null;
    const badge = this.container.querySelector('#ws-fault-badge');
    badge.className = 'badge badge-neutral';
    badge.textContent = 'Not Run';

    const banner = this.container.querySelector('#ws-results-banner');
    banner.className = 'faults-summary-banner';

    const methods = this.selectedProject?.supported_methods || {};
    const t1Supported = methods['t1']?.supported ?? true;
    const t2Supported = methods['t2']?.supported ?? false;
    const t3gSupported = methods['t3-g']?.supported ?? false;
    const t3lSupported = methods['t3-l']?.supported ?? false;

    if (this.selectedProject?.type === 'imported') {
      const testCount = this.selectedProject.tests?.length || 0;
      if (testCount > 0) {
        banner.textContent = `Imported workspace: ${testCount} test file(s) discovered. T1 Conventional Testing is ready for execution.`;
      } else {
        banner.textContent = `Imported workspace: No test suite (tests/test_*.py) detected. Add test files to run verification.`;
      }
    } else {
      banner.textContent = 'Verification suite not yet executed. Click "Run Verification".';
    }

    const mStatuses = {
      't1': t1Supported ? '<span class="badge badge-neutral">READY (Not Run)</span>' : '<span class="badge badge-neutral">UNSUPPORTED (No tests)</span>',
      't2': t2Supported ? '<span class="badge badge-neutral">READY (Not Run)</span>' : '<span class="badge badge-neutral">UNSUPPORTED (No harness)</span>',
      't3-g': t3gSupported ? '<span class="badge badge-neutral">READY (Not Run)</span>' : '<span class="badge badge-neutral">UNSUPPORTED (No SMT model)</span>',
      't3-l': t3lSupported ? '<span class="badge badge-neutral">PROVIDER READY</span>' : '<span class="badge badge-warn">OFFLINE (Key required)</span>',
    };

    Object.keys(mStatuses).forEach(m => {
      const el = this.container.querySelector(`#m-status-${m}`);
      if (el) el.innerHTML = mStatuses[m];
    });

    this.container.querySelector('#ws-fault-selector-section').style.display = 'none';
    const diagCard = this.container.querySelector('#ws-diagnostic-card');
    if (diagCard) diagCard.innerHTML = '';
    const faultTabs = this.container.querySelector('#ws-fault-tabs');
    if (faultTabs) faultTabs.innerHTML = '';
    this.selectedFaultIndex = 0;
    this.container.querySelector('#ws-counterexample-box').innerHTML = `Run verification to inspect minimal reproducing counterexample traces.`;
  }

  async runVerification() {
    if (this.isVerifying) return;

    if (!this.currentReadiness) {
      await this.loadReadiness();
    }

    const methodsMeta = this.selectedProject?.supported_methods || {};
    const activeMethods = [];

    // Dynamically query authoritative readiness state
    if (this.currentReadiness?.methods) {
      for (const m of ['t1', 't2', 't3-g']) {
        if (this.currentReadiness.methods[m]?.state === 'READY') {
          activeMethods.push(m);
        }
      }
    }

    // Fallback baseline for flagship demo if readiness not loaded yet
    if (activeMethods.length === 0 && this.selectedProject?.project_id === 'order-service') {
      activeMethods.push('t1', 't2', 't3-g');
    } else if (activeMethods.length === 0 && (methodsMeta['t1']?.supported || (this.selectedProject?.tests && this.selectedProject.tests.length > 0))) {
      activeMethods.push('t1');
    }

    if (activeMethods.length === 0) {
      this.showToast('No executable verification methods are configured for this project. Add test files to run T1.', 'error');
      const banner = this.container.querySelector('#ws-results-banner');
      banner.className = 'faults-summary-banner has-faults';
      banner.textContent = 'Cannot execute: No test suite (tests/test_*.py) or SMT transition model detected in workspace.';
      return;
    }

    this.isVerifying = true;
    const verifyBtn = this.container.querySelector('#ws-run-verify-btn');
    verifyBtn.classList.add('loading');
    verifyBtn.querySelector('span').textContent = 'Verifying...';

    const banner = this.container.querySelector('#ws-results-banner');
    banner.className = 'faults-summary-banner';
    banner.textContent = `Orchestrating active verification methods against Candidate V${this.selectedVersion}...`;

    try {
      const result = await api.verify(
        this.selectedProject.project_id,
        this.selectedVersion,
        activeMethods
      );

      this.lastVerificationResult = result;
      this.displayVerificationResult(result);
      this.showToast(
        result.status === 'passed'
          ? `Verification passed: 0 invariant violations detected.`
          : `Verification detected ${result.fault_count || 0} violation(s).`,
        result.status === 'passed' ? 'success' : 'error'
      );
    } catch (err) {
      this.showToast(`Verification execution error: ${err.message}`, 'error');
      banner.className = 'faults-summary-banner has-faults';
      banner.textContent = `Execution Error: ${err.message}`;
    } finally {
      this.isVerifying = false;
      verifyBtn.classList.remove('loading');
      verifyBtn.querySelector('span').textContent = 'Run Verification';
    }
  }

  displayVerificationResult(result) {
    const resMap = result.results || {};
    const executedMethods = Object.keys(resMap);
    const executedCount = executedMethods.length;
    const faultCount = result.fault_count || 0;
    const distinct = result.summary?.unique_defects_count ?? null;
    const status = result.status || 'unknown';

    // Top badge: always derived from the overall run status
    const topBadge = this.container.querySelector('#ws-fault-badge');
    if (executedCount === 0) {
      topBadge.className = 'badge badge-neutral';
      topBadge.textContent = 'Not run';
    } else if (faultCount > 0) {
      topBadge.className = 'badge badge-fail';
      topBadge.textContent = distinct !== null
        ? `${distinct} defect${distinct === 1 ? '' : 's'} (${faultCount} finding${faultCount === 1 ? '' : 's'})`
        : `${faultCount} finding${faultCount === 1 ? '' : 's'}`;
    } else if (status === 'passed') {
      topBadge.className = 'badge badge-pass';
      topBadge.textContent = `Passed (${executedCount} method${executedCount === 1 ? '' : 's'})`;
    } else {
      topBadge.className = 'badge badge-neutral';
      topBadge.textContent = status.replace(/_/g, ' ');
    }

    // Banner
    const banner = this.container.querySelector('#ws-results-banner');
    const names = executedMethods.map((m) => m.toUpperCase()).join(', ');
    if (faultCount > 0) {
      banner.className = 'faults-summary-banner has-faults';
      banner.textContent = `${faultCount} finding${faultCount === 1 ? '' : 's'}`
        + (distinct !== null ? `, ${distinct} distinct defect${distinct === 1 ? '' : 's'}` : '')
        + ` from ${names}. Select a finding below to see its counterexample.`;
    } else if (status === 'passed') {
      banner.className = 'faults-summary-banner clean-pass';
      banner.textContent = `Passed: ${names} found no violations. This covers only the methods that ran and their declared bounds.`;
    } else {
      banner.className = 'faults-summary-banner not-verified';
      const notes = executedMethods
        .filter((m) => resMap[m].status !== 'passed')
        .map((m) => `${m.toUpperCase()}: ${resMap[m].status}${resMap[m].error_message ? ` (${resMap[m].error_message})` : ''}`);
      banner.textContent = `Not verified (${status.replace(/_/g, ' ')}). ${notes.join('; ')}`;
    }

    // One badge per method, built only from what the runner reported
    const badgeFor = (m, r) => {
      if (!r) return '<span class="badge badge-neutral">NOT RUN</span>';
      const d = r.details || {};
      switch (r.status) {
        case 'passed': {
          let extra = '';
          if (m === 't1' && d.passed !== undefined) extra = ` (${d.passed} test${d.passed === 1 ? '' : 's'})`;
          if (m === 't2' && d.budget_examples) extra = ` (${d.budget_examples} cases)`;
          if (m === 't3-g') extra = ` (UNSAT, K=${d.bounds?.max_sequence_length ?? 6})`;
          return `<span class="badge badge-pass">PASS${extra}</span>`;
        }
        case 'failed': {
          const n = r.fault_count || (r.findings || []).length;
          const noun = m === 't1' ? 'failed' : m === 't3-g' ? 'countermodel' : 'violation';
          return `<span class="badge badge-fail">FAIL (${n} ${noun}${n === 1 || noun === 'failed' ? '' : 's'})</span>`;
        }
        case 'inconclusive':
          return '<span class="badge badge-warn">INCONCLUSIVE</span>';
        case 'timeout':
          return '<span class="badge badge-warn">TIMEOUT</span>';
        case 'error':
          return `<span class="badge badge-fail" title="${escapeHtml(r.error_message || '')}">ERROR</span>`;
        case 'provider_unavailable':
          return '<span class="badge badge-neutral">NO PROVIDER</span>';
        default:
          return `<span class="badge badge-neutral">${escapeHtml(String(r.status).toUpperCase())}</span>`;
      }
    };
    for (const m of ['t1', 't2', 't3-g', 't3-l']) {
      const el = this.container.querySelector(`#m-status-${m}`);
      if (el) el.innerHTML = badgeFor(m, resMap[m]);
    }

    // Findings, tagged with the method that produced them
    const findings = [];
    for (const m of ['t1', 't2', 't3-g']) {
      for (const f of resMap[m]?.findings || []) findings.push({ ...f, method: m });
    }
    result.findings = findings;

    const faultSection = this.container.querySelector('#ws-fault-selector-section');
    if (findings.length > 0) {
      faultSection.style.display = 'block';
      this.renderFaultTabs(findings);
      this.selectFault(0);
    } else {
      faultSection.style.display = 'none';
      this.renderCounterexampleClean(status);
    }
  }

  renderFaultTabs(findings) {
    const tabsContainer = this.container.querySelector('#ws-fault-tabs');
    tabsContainer.innerHTML = findings.map((f, idx) => `
      <button class="fault-tab-pill ${idx === this.selectedFaultIndex ? 'active' : ''}" data-idx="${idx}">
        ${escapeHtml((f.method || '').toUpperCase())} #${idx + 1}
      </button>
    `).join('');

    tabsContainer.querySelectorAll('.fault-tab-pill').forEach(btn => {
      btn.addEventListener('click', (e) => {
        tabsContainer.querySelectorAll('.fault-tab-pill').forEach(b => b.classList.remove('active'));
        e.currentTarget.classList.add('active');
        this.selectFault(parseInt(e.currentTarget.dataset.idx, 10));
      });
    });
  }

  selectFault(idx) {
    this.selectedFaultIndex = idx;
    const finding = this.lastVerificationResult?.findings[idx];
    if (!finding) return;

    const card = this.container.querySelector('#ws-diagnostic-card');
    card.innerHTML = `
      <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px;">
        <span class="diagnostic-title" style="color: var(--status-fail); font-weight: 700; font-family: var(--font-mono); font-size: 11.5px;">
          ${escapeHtml(finding.id || finding.property_id || `FAULT-0${idx + 1}`)}
        </span>
        <span class="badge badge-fail" style="font-size: 10px;">${escapeHtml((finding.method || '').toUpperCase())} ${escapeHtml(finding.severity || 'violation')}</span>
      </div>

      <div class="diagnostic-row">
        <span class="diagnostic-label">Requirement:</span>
        <span class="diagnostic-val">${escapeHtml(finding.requirement || finding.description || 'Invariant assertion')}</span>
      </div>

      <div class="diagnostic-row">
        <span class="diagnostic-label">Expected:</span>
        <span class="diagnostic-val">${escapeHtml(finding.expected || 'Safe transition according to contract')}</span>
      </div>

      <div class="diagnostic-row">
        <span class="diagnostic-label">Observed:</span>
        <span class="diagnostic-val" style="color: var(--status-fail); font-weight: 600;">${escapeHtml(finding.observed || finding.description || 'Contract violation detected')}</span>
      </div>

      <div class="diagnostic-row">
        <span class="diagnostic-label">Source:</span>
        <span class="diagnostic-val" style="font-family: var(--font-mono);">${escapeHtml(finding.source || this.selectedFilePath || 'Candidate code')}</span>
      </div>

      <div style="display: flex; gap: 8px; margin-top: 10px; flex-wrap: wrap;">
        <button class="btn btn-secondary" id="ws-btn-inspect-evidence" style="padding: 4px 10px; font-size: 11px;">
          Inspect Evidence
        </button>
        <button class="btn btn-primary" id="ws-btn-ai-repair" style="padding: 4px 10px; font-size: 11px;">
          Correct Code using AI
        </button>
        <button class="btn btn-secondary" id="ws-btn-manual-edit-diag" style="padding: 4px 10px; font-size: 11px;">
          Manual Edit
        </button>
      </div>
    `;

    card.querySelector('#ws-btn-inspect-evidence').addEventListener('click', () => {
      const box = this.container.querySelector('#ws-counterexample-box');
      box.scrollIntoView({ behavior: 'smooth', block: 'center' });
      box.style.border = '1px solid var(--accent-primary)';
      setTimeout(() => { box.style.border = '1px solid var(--border-light)'; }, 2000);
    });

    card.querySelector('#ws-btn-ai-repair').addEventListener('click', async () => {
      await this.openAIRepairModal(finding);
    });

    card.querySelector('#ws-btn-manual-edit-diag').addEventListener('click', () => {
      this.openManualEditModal();
    });

    // Render Counterexample Trace for this fault
    this.renderCounterexampleFault(finding);

    // Refresh code viewer highlighting
    this.renderCodeContent(this.container.querySelector('#ws-code-content'), this.currentFileContent);
  }

  renderCounterexampleFault(finding) {
    const box = this.container.querySelector('#ws-counterexample-box');
    const method = (finding.method || '').toUpperCase();
    const cex = finding.counterexample;
    const label = {
      T1: 'Failing test',
      T2: 'Shrunk counterexample found by Hypothesis',
      'T3-G': 'Countermodel found by Z3',
    }[method] || 'Evidence';

    // Event sequences come back as a list, or as {sequence: [...], ...} from the Z3 runner.
    const steps = Array.isArray(cex) ? cex : (cex && Array.isArray(cex.sequence) ? cex.sequence : null);
    const extra = cex && !Array.isArray(cex) && typeof cex === 'object'
      ? Object.fromEntries(Object.entries(cex).filter(([k]) => k !== 'sequence'))
      : null;

    let body;
    if (steps && steps.length) {
      body = `
        <div style="display: flex; flex-direction: column; gap: 6px; font-family: var(--font-mono); font-size: 11.5px;">
          ${steps.map((s, i) => {
            const last = i === steps.length - 1;
            const style = last
              ? 'background: var(--status-fail-bg); border: 1px solid var(--status-fail-border); color: var(--status-fail);'
              : 'background: var(--bg-surface-alt); color: var(--text-primary);';
            return `<div style="padding: 6px 10px; border-radius: 4px; ${style}">
              <span style="font-weight: 700;">Step ${i + 1}${last ? ' (violation)' : ''}:</span>
              <code>${escapeHtml(typeof s === 'string' ? s : JSON.stringify(s))}</code>
            </div>`;
          }).join('')}
        </div>`;
    } else if (cex !== null && cex !== undefined && cex !== '') {
      body = `<pre style="margin: 0; padding: 10px; background: var(--bg-surface-alt); color: var(--text-primary); border-radius: 4px; font-size: 11.5px; white-space: pre-wrap;">${escapeHtml(typeof cex === 'string' ? cex : JSON.stringify(cex, null, 2))}</pre>`;
    } else {
      body = `<div style="padding: 10px; background: var(--status-fail-bg); border: 1px solid var(--status-fail-border); border-radius: 4px; font-family: var(--font-mono); font-size: 11.5px; color: var(--status-fail);">
        ${escapeHtml(finding.description || 'Assertion failed')}
      </div>`;
    }

    box.innerHTML = `
      <div style="font-size: 12px; margin-bottom: 8px; color: #e7e3da;">
        <strong style="color: #f08a6c;">${escapeHtml(method)} &middot; ${escapeHtml(label)}</strong>
        for <code>${escapeHtml(finding.property_id || finding.id || 'property')}</code>
      </div>
      ${body}
      ${extra && Object.keys(extra).length ? `<pre style="margin: 8px 0 0 0; padding: 8px 10px; background: var(--bg-surface-alt); color: var(--text-secondary); border-radius: 4px; font-size: 11px; white-space: pre-wrap;">${escapeHtml(JSON.stringify(extra, null, 2))}</pre>` : ''}
    `;
  }

  renderCounterexampleClean(status = 'passed') {
    const box = this.container.querySelector('#ws-counterexample-box');
    box.innerHTML = status === 'passed'
      ? `<div style="padding: 10px; color: var(--status-pass); font-size: 12px;">
          <strong>No counterexample:</strong> every method that ran passed within its declared bounds.
        </div>`
      : `<div style="padding: 10px; color: var(--text-secondary); font-size: 12px;">
          <strong>No counterexample available:</strong> the run ended as <em>${escapeHtml(status.replace(/_/g, ' '))}</em>, so nothing was verified.
        </div>`;
  }

  async openAIRepairModal(finding) {
    if (!this.selectedProject) return;

    this.showToast('Requesting AI repair proposal...', 'info');

    try {
      const res = await api.proposeRepair(
        this.selectedProject.project_id,
        this.selectedVersion,
        finding.id || finding.property_id,
        this.selectedFilePath
      );

      if (!res.provider_configured) {
        // Honest disclosure: provider is not configured!
        const title = 'AI Code Correction — Provider Required';
        const bodyHtml = `
          <div style="padding: 12px 14px; background: var(--status-warn-bg); border: 1px solid var(--status-warn-border); border-radius: var(--radius-sm); margin-bottom: 14px;">
            <strong style="color: var(--status-warn); font-size: 13px;">LLM Provider Not Configured</strong>
            <p style="font-size: 12px; color: var(--text-secondary); margin-top: 6px; line-height: 1.5;">
              AI-assisted code correction requires a configured LLM provider (Groq Cloud API).
              No provider API key has been configured on the backend, and <strong>no AI patch has been generated</strong>.
            </p>
          </div>
          <p style="font-size: 12px; color: var(--text-secondary); line-height: 1.5; margin-bottom: 14px;">
            You can configure your provider key in <a href="#settings" style="color: var(--accent-primary); font-weight: 600;">Settings</a>, or use the <strong>Manual Code Editor</strong> below to inspect and correct the candidate code directly.
          </p>
          <div style="padding: 10px 12px; background: var(--bg-surface-alt); border-radius: var(--radius-sm); border: 1px solid var(--border-light); font-size: 11.5px;">
            <strong>Target Finding:</strong> <code>${escapeHtml(finding.id || finding.property_id || 'Invariant Violation')}</code><br>
            <span style="color: var(--text-muted); font-size: 11px;">Source File: ${escapeHtml(this.selectedFilePath)}</span>
          </div>
        `;
        const footerHtml = `
          <button class="btn btn-primary" id="modal-open-settings-btn">Configure in Settings</button>
          <button class="btn btn-secondary" id="modal-open-manual-edit-btn">Open Manual Code Editor</button>
          <button class="btn btn-secondary" id="modal-close-repair-btn">Close</button>
        `;
        this.openModal(title, bodyHtml, footerHtml);

        document.getElementById('modal-open-settings-btn')?.addEventListener('click', () => {
          this.closeModal();
          window.location.hash = '#settings';
        });
        document.getElementById('modal-open-manual-edit-btn')?.addEventListener('click', () => {
          this.closeModal();
          this.openManualEditModal();
        });
        document.getElementById('modal-close-repair-btn')?.addEventListener('click', () => {
          this.closeModal();
        });
        return;
      }

      if (res.error) {
        this.showToast(`AI repair error: ${res.error}`, 'error');
        return;
      }

      // Real AI Proposal generated
      const nextVer = String(parseInt(this.selectedVersion, 10) + 1);
      const title = `AI-Proposed Patch — Candidate V${nextVer} (Not Yet Verified)`;
      const bodyHtml = `
        <div style="padding: 8px 12px; background: var(--status-warn-bg); border: 1px solid var(--status-warn-border); border-radius: var(--radius-sm); margin-bottom: 12px; font-size: 11.5px; color: var(--status-warn);">
          <strong>AI Proposal (Requires Verification):</strong> ${escapeHtml(res.disclaimer || 'AI-generated patches are proposals and must be independently verified by re-running the verification suite.')}
        </div>
        <p style="font-size: 12px; color: var(--text-primary); margin-bottom: 8px;">
          <strong>Explanation:</strong> ${escapeHtml(res.explanation || 'Targeted fix for invariant violation.')}
        </p>
        <pre class="diff-code-panel" style="max-height: 280px;">${escapeHtml(res.diff || 'No diff available.')}</pre>
      `;

      const footerHtml = `
        <button class="btn btn-primary" id="modal-accept-ai-patch-btn">
          Accept Patch as Candidate V${nextVer}
        </button>
        <button class="btn btn-secondary" id="modal-reject-ai-patch-btn">Reject</button>
      `;

      this.openModal(title, bodyHtml, footerHtml);

      document.getElementById('modal-accept-ai-patch-btn')?.addEventListener('click', async () => {
        this.closeModal();
        await this.applyPatchContent(res.patched_content, 'ai');
      });

      document.getElementById('modal-reject-ai-patch-btn')?.addEventListener('click', () => {
        this.closeModal();
      });

    } catch (err) {
      this.showToast(`AI repair request failed: ${err.message}`, 'error');
    }
  }

  openManualEditModal() {
    if (!this.selectedProject || !this.selectedFilePath) return;

    const currentVer = this.selectedVersion;
    const nextVer = String(parseInt(currentVer, 10) + 1);
    const title = `Manual Code Editor — Candidate V${nextVer}`;

    const bodyHtml = `
      <p style="font-size: 12px; color: var(--text-secondary); margin-bottom: 10px;">
        Modify the candidate source code below. Saving will create <strong>Candidate Version ${nextVer}</strong>, preserving Candidate Version ${currentVer} untouched.
      </p>
      <div style="font-size: 11px; color: var(--text-muted); margin-bottom: 6px; font-family: var(--font-mono);">
        Editing: ${escapeHtml(this.selectedFilePath)}
      </div>
      <textarea id="manual-code-textarea" style="width: 100%; height: 320px; font-family: var(--font-mono); font-size: 11.5px; padding: 10px; border: 1px solid var(--border-light); border-radius: var(--radius-sm); background: var(--bg-surface); line-height: 1.45; resize: vertical;">${escapeHtml(this.currentFileContent)}</textarea>
    `;

    const footerHtml = `
      <button class="btn btn-primary" id="modal-save-manual-code-btn">Save as Candidate V${nextVer}</button>
      <button class="btn btn-secondary" id="modal-cancel-manual-code-btn">Cancel</button>
    `;

    this.openModal(title, bodyHtml, footerHtml);

    document.getElementById('modal-save-manual-code-btn')?.addEventListener('click', async () => {
      const textarea = document.getElementById('manual-code-textarea');
      const editedContent = textarea ? textarea.value : this.currentFileContent;
      this.closeModal();
      await this.applyPatchContent(editedContent, 'manual');
    });

    document.getElementById('modal-cancel-manual-code-btn')?.addEventListener('click', () => {
      this.closeModal();
    });
  }

  async applyPatchContent(newContent, patchType = 'manual') {
    try {
      this.showToast(`Creating new candidate version...`, 'info');
      const res = await api.applyRepair(
        this.selectedProject.project_id,
        this.selectedVersion,
        this.selectedFilePath,
        newContent,
        patchType
      );

      this.showToast(res.message || `Candidate V${res.new_version} created. Click 'Run Verification' to evaluate.`, 'success');

      // Refresh project metadata and select the new version
      this.selectedProject = await api.getProject(this.selectedProject.project_id);
      this.selectedVersion = res.new_version;
      this.updateVersionDropdown();
      await this.loadFileTree();
      await this.loadCurrentFile();

      // Reset verification UI: Do NOT automatically mark verified!
      this.resetVerificationUI();
        await this.loadReadiness();
      const banner = this.container.querySelector('#ws-results-banner');
      banner.className = 'faults-summary-banner';
      banner.textContent = `Candidate V${this.selectedVersion} loaded. Click "Run Verification" to evaluate repaired code.`;

    } catch (err) {
      this.showToast(`Failed saving candidate: ${err.message}`, 'error');
    }
  }

  async openReferenceDiffModal() {
    if (!this.selectedProject) return;

    try {
      const ref = await api.getReferenceDiff(this.selectedProject.project_id);
      const title = `Reference Benchmark Baseline: Candidate V1 vs Reference V2`;
      const bodyHtml = `
        <div style="padding: 8px 12px; background: var(--bg-surface-alt); border: 1px solid var(--border-light); border-radius: var(--radius-sm); margin-bottom: 12px; font-size: 11.5px; color: var(--text-secondary); line-height: 1.45;">
          <strong>Pre-authored Benchmark Baseline:</strong> ${escapeHtml(ref.description || 'Pre-authored reference control candidate provided for baseline comparison. Not generated by AI in this session.')}
        </div>
        <pre class="diff-code-panel" style="max-height: 280px;">${escapeHtml(ref.diff || 'No diff available.')}</pre>
      `;

      const footerHtml = `
        <button class="btn btn-primary" id="modal-load-ref-v2-btn">
          Select Reference Candidate V2
        </button>
        <button class="btn btn-secondary" id="modal-close-ref-btn">Close</button>
      `;

      this.openModal(title, bodyHtml, footerHtml);

      document.getElementById('modal-load-ref-v2-btn')?.addEventListener('click', async () => {
        this.closeModal();
        this.selectedVersion = '2';
        this.container.querySelector('#ws-version-select').value = '2';
        await this.loadFileTree();
        await this.loadCurrentFile();
        this.resetVerificationUI();
        await this.loadReadiness();
        this.showToast('Reference Candidate V2 selected. Click "Run Verification" to verify.', 'info');
      });

      document.getElementById('modal-close-ref-btn')?.addEventListener('click', () => {
        this.closeModal();
      });
    } catch (err) {
      this.showToast(`Failed loading reference diff: ${err.message}`, 'error');
    }
  }

  openSpecModal() {
    const title = `Formal Specification: ${this.selectedProject?.name || 'Specification'}`;
    const spec = this.selectedProject?.contract;
    const bodyHtml = `
      <p style="font-size: 12px; color: var(--text-secondary); margin-bottom: 12px;">
        Formal contracts and discrete transition models verified by PROVENANCE:
      </p>
      <pre class="diff-code-panel" style="max-height: 380px;"># provenance.yaml
version: "${spec?.version || '1.0'}"
service: "${this.selectedProject?.project_id || 'service'}"
invariants:
${(spec?.invariants || []).map(inv => `  - id: "${inv.id}"\n    description: "${inv.description || ''}"\n    formula: "${inv.formula || ''}"`).join('\n')}
      </pre>
    `;
    this.openModal(title, bodyHtml, '<button class="btn btn-secondary" id="modal-close-spec">Close</button>');
    document.getElementById('modal-close-spec')?.addEventListener('click', () => this.closeModal());
  }

  closeModal() {
    const backdrop = document.getElementById('modal-backdrop');
    if (backdrop) backdrop.style.display = 'none';
  }


  async loadReadiness() {
    if (!this.selectedProject) return;
    const container = this.container.querySelector('#readiness-badges-container');
    if (!container) return;
    try {
      const r = await api.getProjectReadiness(this.selectedProject.project_id, this.selectedVersion || '1');
      this.currentReadiness = r;
      const methods = r.methods || {};
      
      let badgesHtml = '';
      const methodLabels = {
        't1': 'T1 Tests',
        't2': 'T2 Hypothesis',
        't3-g': 'T3-G SMT',
        't3-l': 'T3-L Formalization'
      };

      for (const [m, info] of Object.entries(methods)) {
        let badgeClass = 'badge-neutral';
        if (info.state === 'READY') badgeClass = 'badge-success';
        else if (info.state === 'REQUIRES_PREPARATION') badgeClass = 'badge-warning';
        else if (info.state === 'REQUIRES_USER_INPUT') badgeClass = 'badge-warning';
        else if (info.state === 'UNSUPPORTED') badgeClass = 'badge-neutral';

        badgesHtml += `
          <div class="readiness-chip" style="display: inline-flex; align-items: center; gap: 4px; background: var(--bg-surface-alt); padding: 2px 6px; border-radius: 4px; border: 1px solid var(--border-subtle); cursor: pointer;" title="${escapeHtml(info.reason || '')}" data-method="${m}">
            <span style="font-weight: 600; font-size: 11px;">${methodLabels[m] || m}:</span>
            <span class="badge ${badgeClass}" style="font-size: 9.5px; padding: 1px 5px;">${info.state}</span>
          </div>
        `;
      }
      container.innerHTML = badgesHtml;

      // Synchronize lower method cards with authoritative readiness if verification has not run yet
      if (!this.lastVerificationResult) {
        for (const [m, info] of Object.entries(methods)) {
          const cardEl = this.container.querySelector(`#m-status-${m}`);
          if (cardEl) {
            let badgeClass = 'badge-neutral';
            if (info.state === 'READY') badgeClass = 'badge-pass';
            else if (info.state === 'REQUIRES_PREPARATION' || info.state === 'REQUIRES_USER_INPUT') badgeClass = 'badge-warn';
            else if (info.state === 'BLOCKED') badgeClass = 'badge-fail';
            cardEl.innerHTML = `<span class="badge ${badgeClass}">${escapeHtml(info.state)}</span>`;
          }
        }
      }

      // Allow clicking chips to open preparation workspace
      container.querySelectorAll('.readiness-chip').forEach(chip => {
        chip.addEventListener('click', (e) => {
          const m = e.currentTarget.getAttribute('data-method');
          this.openPreparationWorkspace(m);
        });
      });
    } catch (err) {
      container.innerHTML = `<span style="font-size: 11px; color: var(--text-muted);">Readiness check skipped</span>`;
    }
  }

  async openPreparationWorkspace(method = 't1') {
    if (!this.selectedProject) return;
    const projectId = this.selectedProject.project_id;
    
    let readiness = null;
    let analysis = null;
    try {
      [readiness, analysis] = await Promise.all([
        api.getProjectReadiness(projectId),
        api.getProjectAnalysis(projectId)
      ]);
    } catch (err) {
      this.showToast(`Failed loading project data: ${err.message}`, 'error');
      return;
    }

    const currentMethod = method || 't1';
    const methodInfo = readiness.methods[currentMethod] || {};

    const title = `Verification Readiness & Preparation Workspace`;
    const bodyHtml = `
      <div style="font-size: 12.5px; line-height: 1.5;">
        <div style="display: flex; gap: 8px; border-bottom: 1px solid var(--border-light); padding-bottom: 10px; margin-bottom: 14px;">
          ${['t1', 't2', 't3-g', 't3-l'].map(m => {
            const isSel = m === currentMethod;
            const state = readiness.methods[m]?.state || 'UNKNOWN';
            const stateColor = state === 'READY' ? '#2D7A4F' : (state === 'REQUIRES_PREPARATION' ? '#B85E32' : '#68716D');
            return `<button class="btn ${isSel ? 'btn-primary' : 'btn-secondary'} prep-tab-btn" data-method="${m}" style="font-size: 11.5px; padding: 4px 10px;">
              ${m.toUpperCase()} <span style="font-size: 9px; opacity: 0.9; margin-left: 4px; color: ${isSel ? '#FFF' : stateColor};">(${state})</span>
            </button>`;
          }).join('')}
        </div>

        <div style="background: var(--bg-surface-alt); border-radius: 6px; padding: 12px; margin-bottom: 14px;">
          <div style="display: flex; justify-content: space-between; margin-bottom: 6px;">
            <span style="font-weight: 700;">Status: <span class="badge ${methodInfo.state === 'READY' ? 'badge-success' : 'badge-warning'}">${methodInfo.state}</span></span>
            <span style="color: var(--text-muted); font-size: 11px;">Lifecycle: <strong>${methodInfo.lifecycle || 'NOT_STARTED'}</strong></span>
          </div>
          <div style="margin-bottom: 6px; color: var(--text-secondary);">${escapeHtml(methodInfo.reason || '')}</div>
          <div style="font-size: 11px; color: var(--text-muted);">
            <strong>Next Action:</strong> ${escapeHtml(methodInfo.next_action || '')}<br>
            <strong>Scope & Limitations:</strong> ${escapeHtml(methodInfo.limitations || '')}
          </div>
        </div>

        ${analysis.ambiguities && analysis.ambiguities.length > 0 ? `
          <div style="background: #FEF8EC; border: 1px solid #FBE1AD; border-radius: 6px; padding: 10px; margin-bottom: 14px;">
            <strong style="color: #B27B18;">Ambiguous Requirement Detected:</strong>
            <p style="margin: 4px 0 8px 0; font-size: 11.5px;">${escapeHtml(analysis.ambiguities[0].snippet)}</p>
            <div style="font-weight: 600; font-size: 11.5px; margin-bottom: 4px;">${escapeHtml(analysis.ambiguities[0].question)}</div>
            <div style="display: flex; flex-direction: column; gap: 4px;">
              ${analysis.ambiguities[0].options.map((opt, idx) => `
                <label style="font-size: 11px; cursor: pointer; display: flex; align-items: center; gap: 6px;">
                  <input type="radio" name="ambiguity-option" value="${escapeHtml(opt)}" ${idx === 0 ? 'checked' : ''}>
                  ${escapeHtml(opt)}
                </label>
              `).join('')}
            </div>
          </div>
        ` : ''}

        <div id="prep-artifact-container" style="display: none; margin-bottom: 12px;">
          <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px;">
            <span style="font-weight: 600; font-size: 11px;">Synthesized Verification Artifact Preview:</span>
            <span id="prep-syntax-badge" class="badge badge-success" style="font-size: 9.5px;">Syntax: VALID</span>
          </div>
          <textarea id="prep-code-editor" style="width: 100%; height: 180px; font-family: var(--font-mono); font-size: 11px; padding: 8px; border: 1px solid var(--border-light); border-radius: 4px; background: var(--bg-code); color: var(--text-code); resize: vertical;"></textarea>
        </div>
      </div>
    `;

    const footerHtml = `
      <button class="btn btn-primary" id="prep-synthesize-btn">Synthesize Artifact</button>
      <button class="btn btn-success" id="prep-approve-btn" style="display: none;">Approve & Mark Ready</button>
      <button class="btn btn-secondary" id="prep-close-btn">Close</button>
    `;

    this.openModal(title, bodyHtml, footerHtml);

    document.querySelectorAll('.prep-tab-btn').forEach(btn => {
      btn.addEventListener('click', (e) => {
        const m = e.currentTarget.getAttribute('data-method');
        this.closeModal();
        this.openPreparationWorkspace(m);
      });
    });

    document.getElementById('prep-close-btn')?.addEventListener('click', () => this.closeModal());

    const synthBtn = document.getElementById('prep-synthesize-btn');
    const approveBtn = document.getElementById('prep-approve-btn');
    const containerEl = document.getElementById('prep-artifact-container');
    const editorEl = document.getElementById('prep-code-editor');

    synthBtn?.addEventListener('click', async () => {
      try {
        synthBtn.disabled = true;
        synthBtn.textContent = 'Synthesizing...';
        
        let clarificationChoice = null;
        const selectedRadio = document.querySelector('input[name="ambiguity-option"]:checked');
        if (selectedRadio) clarificationChoice = selectedRadio.value;

        const res = await api.prepareArtifact(projectId, currentMethod, { clarification_choice: clarificationChoice });
        
        if (res.requires_clarification) {
          this.showToast('Please select a clarification option for the ambiguous requirement.', 'warning');
          synthBtn.disabled = false;
          synthBtn.textContent = 'Synthesize Artifact';
          return;
        }

        containerEl.style.display = 'block';
        editorEl.value = res.code || '';
        approveBtn.style.display = 'inline-block';
        synthBtn.textContent = 'Re-synthesize';
        synthBtn.disabled = false;
        this.showToast(`${currentMethod.toUpperCase()} artifact synthesized and structurally validated.`, 'info');
      } catch (err) {
        this.showToast(`Synthesis failed: ${err.message}`, 'error');
        synthBtn.disabled = false;
        synthBtn.textContent = 'Synthesize Artifact';
      }
    });

    approveBtn?.addEventListener('click', async () => {
      try {
        approveBtn.disabled = true;
        approveBtn.textContent = 'Approving...';
        const code = editorEl ? editorEl.value : null;
        await api.approveArtifact(projectId, currentMethod, code);
        this.showToast(`Artifact approved! ${currentMethod.toUpperCase()} is now READY for execution.`, 'success');
        this.closeModal();
        await this.loadReadiness();
        await this.loadFileTree();
      } catch (err) {
        this.showToast(`Approval failed: ${err.message}`, 'error');
        approveBtn.disabled = false;
        approveBtn.textContent = 'Approve & Mark Ready';
      }
    });
  }

  selectProjectById(projectId) {
    const sel = this.container.querySelector('#ws-project-select');
    if (sel && sel.value !== projectId) {
      sel.value = projectId;
      sel.dispatchEvent(new Event('change'));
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
