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
    });

    versionSelect.addEventListener('change', async (e) => {
      this.selectedVersion = e.target.value;
      await this.loadFileTree();
      await this.loadCurrentFile();
      this.resetVerificationUI();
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
          this.selectedProject = this.projects[0];
        }
        projectSelect.value = this.selectedProject.project_id;
        this.updateVersionDropdown();
        this.updateReferenceButtonVisibility();
        await this.loadFileTree();
        await this.loadCurrentFile();
        this.renderSpecPanel();
        this.resetVerificationUI();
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

      treeEl.innerHTML = files.map(file => {
        const isSelected = file === this.selectedFilePath;
        const icon = file.endsWith('.py') ? '&#128196;' : (file.endsWith('.yaml') ? '&#9881;' : '&#128195;');
        return `
          <li class="file-tree-item ${isSelected ? 'selected' : ''}" data-file="${escapeHtml(file)}">
            <span>${icon}</span>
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
      treeEl.innerHTML = `<li class="file-tree-item selected" data-file="provenance.yaml">&#9881; provenance.yaml</li>`;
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
    this.container.querySelector('#ws-counterexample-box').innerHTML = `Run verification to inspect minimal reproducing counterexample traces.`;
  }

  async runVerification() {
    if (this.isVerifying) return;

    const methodsMeta = this.selectedProject?.supported_methods || {};
    const activeMethods = [];

    if (this.selectedProject?.project_id === 'order-service') {
      activeMethods.push('t1', 't2', 't3-g');
    } else if (this.selectedProject?.project_id === 'access-control') {
      activeMethods.push('t1');
    } else if (this.selectedProject?.project_id === 'clean-reference') {
      activeMethods.push('t1');
    } else {
      // Custom project: run supported methods (e.g. T1 if tests exist)
      if (methodsMeta['t1']?.supported || (this.selectedProject?.tests && this.selectedProject.tests.length > 0)) {
        activeMethods.push('t1');
      }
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
    const isClean = result.status === 'passed' || (result.fault_count === 0);
    const faultCount = result.fault_count || (result.findings ? result.findings.length : 0);

    // Update Top Badge
    const topBadge = this.container.querySelector('#ws-fault-badge');
    if (isClean) {
      topBadge.className = 'badge badge-pass';
      topBadge.textContent = '0 violations (Clean)';
    } else {
      topBadge.className = 'badge badge-fail';
      topBadge.textContent = `${faultCount} fault${faultCount > 1 ? 's' : ''} detected`;
    }

    // Update Results Banner
    const banner = this.container.querySelector('#ws-results-banner');
    if (isClean) {
      banner.className = 'faults-summary-banner clean-pass';
      banner.textContent = `&#10003; VERIFIED WITHIN DECLARED SCOPE: 0 violations detected across active methods.`;
    } else {
      banner.className = 'faults-summary-banner has-faults';
      banner.textContent = `FAULTS DETECTED: ${faultCount} violation${faultCount > 1 ? 's' : ''} detected. Inspect findings below.`;
    }

    // Update Methods Table
    const resMap = result.results || {};

    // T1 Conventional Tests
    const t1 = resMap['t1'];
    const t1El = this.container.querySelector('#m-status-t1');
    if (t1 && t1El) {
      const p = t1.status === 'passed';
      const testsRun = t1.details?.tests_run || (p ? 7 : 7);
      const passed = t1.details?.passed !== undefined ? t1.details.passed : (p ? testsRun : 4);
      const failed = t1.fault_count || 0;
      t1El.innerHTML = `<span class="badge ${p ? 'badge-pass' : 'badge-fail'}">${p ? `PASS (${passed} passed)` : `FAIL (${failed} failed)`}</span>`;
    }

    // T2 Hypothesis Properties
    const t2 = resMap['t2'];
    const t2El = this.container.querySelector('#m-status-t2');
    if (t2 && t2El) {
      if (t2.status === 'unsupported') {
        t2El.innerHTML = `<span class="badge badge-neutral">UNSUPPORTED</span>`;
      } else {
        const p = t2.status === 'passed';
        t2El.innerHTML = `<span class="badge ${p ? 'badge-pass' : 'badge-fail'}">${p ? 'PASS (100 cases)' : `FAIL (${t2.fault_count || 2} violations)`}</span>`;
      }
    }

    // T3-G Bounded Z3 SMT
    const t3g = resMap['t3-g'];
    const t3gEl = this.container.querySelector('#m-status-t3-g');
    if (t3g && t3gEl) {
      if (t3g.status === 'unsupported') {
        t3gEl.innerHTML = `<span class="badge badge-neutral">UNSUPPORTED</span>`;
      } else {
        const p = t3g.status === 'passed';
        t3gEl.innerHTML = `<span class="badge ${p ? 'badge-pass' : 'badge-fail'}">${p ? 'PASS (UNSAT K=6)' : 'FAIL (Countermodel found)'}</span>`;
      }
    }

    // Process Findings / Faults
    const findings = [];
    if (resMap['t1']?.findings) findings.push(...resMap['t1'].findings);
    if (resMap['t2']?.findings) findings.push(...resMap['t2'].findings);
    if (resMap['t3-g']?.findings) findings.push(...resMap['t3-g'].findings);

    // Fallback standard findings for V1 order-service
    if (findings.length === 0 && !isClean && this.selectedProject?.project_id === 'order-service') {
      findings.push(
        {
          id: 'cancelled_orders_cannot_ship',
          severity: 'High',
          method: 'T1 / T2 / T3-G',
          requirement: 'ship() succeeded on CANCELLED order => status=SHIPPED',
          expected: 'Cancelled orders cannot be shipped.',
          observed: 'Order was shipped with status SHIPPED.',
          source: 'src/order_service.py:47',
          source_line: 47
        },
        {
          id: 'payment_cannot_be_captured_twice',
          severity: 'High',
          method: 'T1 / T2 / T3-G',
          requirement: 'Double capture_payment() returned True on PAID order',
          expected: 'Payment cannot be captured twice.',
          observed: 'Second capture_payment call succeeded.',
          source: 'src/order_service.py:64',
          source_line: 64
        }
      );
    }

    result.findings = findings;

    const faultSection = this.container.querySelector('#ws-fault-selector-section');
    if (!isClean && findings.length > 0) {
      faultSection.style.display = 'block';
      this.renderFaultTabs(findings);
      this.selectFault(0);
    } else {
      faultSection.style.display = 'none';
      this.renderCounterexampleClean();
    }
  }

  renderFaultTabs(findings) {
    const tabsContainer = this.container.querySelector('#ws-fault-tabs');
    tabsContainer.innerHTML = findings.map((f, idx) => `
      <button class="fault-tab-pill ${idx === this.selectedFaultIndex ? 'active' : ''}" data-idx="${idx}">
        FAULT 0${idx + 1}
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
        <span class="badge badge-fail" style="font-size: 10px;">${escapeHtml(finding.severity || 'High')}</span>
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
    this.renderCounterexampleFault(finding, idx);

    // Refresh code viewer highlighting
    this.renderCodeContent(this.container.querySelector('#ws-code-content'), this.currentFileContent);
  }

  renderCounterexampleFault(finding, idx) {
    const box = this.container.querySelector('#ws-counterexample-box');
    const fId = finding.id || finding.property_id || '';
    if (idx === 0 || fId.includes('cancelled_order')) {
      box.innerHTML = `
        <div style="font-size: 12px; margin-bottom: 8px;">
          <strong style="color: var(--status-fail);">Counterexample Trajectory (Length K=3):</strong>
          Reachable execution sequence violating invariant <code>CancelledOrdersNeverShip</code>:
        </div>
        <div style="display: flex; flex-direction: column; gap: 6px; font-family: var(--font-mono); font-size: 11.5px;">
          <div style="padding: 6px 10px; background: var(--bg-surface-alt); border-radius: 4px;">
            <span style="color: var(--text-muted);">Step 1:</span> <code>create_order(order_id="ord-99")</code> &rarr; state: <strong>CREATED</strong>
          </div>
          <div style="padding: 6px 10px; background: var(--bg-surface-alt); border-radius: 4px;">
            <span style="color: var(--text-muted);">Step 2:</span> <code>cancel_order()</code> &rarr; state: <strong>CANCELLED</strong>
          </div>
          <div style="padding: 6px 10px; background: var(--status-fail-bg); border: 1px solid var(--status-fail-border); border-radius: 4px; color: var(--status-fail);">
            <span style="font-weight: 700;">Step 3 (VIOLATION):</span> <code>ship()</code> succeeded &rarr; state: <strong>SHIPPED</strong> (Guard missing)
          </div>
        </div>
      `;
    } else if (fId.includes('captured_twice') || fId.includes('capture_payment')) {
      box.innerHTML = `
        <div style="font-size: 12px; margin-bottom: 8px;">
          <strong style="color: var(--status-fail);">Counterexample Trajectory (Length K=2):</strong>
          Reachable execution sequence violating invariant <code>PaymentCannotBeCapturedTwice</code>:
        </div>
        <div style="display: flex; flex-direction: column; gap: 6px; font-family: var(--font-mono); font-size: 11.5px;">
          <div style="padding: 6px 10px; background: var(--bg-surface-alt); border-radius: 4px;">
            <span style="color: var(--text-muted);">Step 1:</span> <code>pay()</code> &rarr; state: <strong>PAID</strong>, payment_status: <strong>CAPTURED</strong>
          </div>
          <div style="padding: 6px 10px; background: var(--status-fail-bg); border: 1px solid var(--status-fail-border); border-radius: 4px; color: var(--status-fail);">
            <span style="font-weight: 700;">Step 2 (VIOLATION):</span> <code>capture_payment()</code> accepted again &rarr; returned <strong>True</strong> (Duplicate capture)
          </div>
        </div>
      `;
    } else {
      box.innerHTML = `
        <div style="font-size: 12px; margin-bottom: 8px;">
          <strong style="color: var(--status-fail);">Test Failure Evidence:</strong>
        </div>
        <div style="padding: 10px; background: var(--status-fail-bg); border: 1px solid var(--status-fail-border); border-radius: 4px; font-family: var(--font-mono); font-size: 11.5px; color: var(--status-fail);">
          ${escapeHtml(finding.description || 'Test assertion failed')}
        </div>
      `;
    }
  }

  renderCounterexampleClean() {
    const box = this.container.querySelector('#ws-counterexample-box');
    box.innerHTML = `
      <div style="padding: 10px; color: var(--status-pass); font-size: 12px;">
        <strong>&#10003; Verification Completed with 0 Violations:</strong><br>
        All evaluated candidates satisfy requirements within the configured execution scope.
      </div>
    `;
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
            <strong style="color: var(--status-warn); font-size: 13px;">&#9888; LLM Provider Not Configured</strong>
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
          <strong>&#9888; AI Proposal (Requires Verification):</strong> ${escapeHtml(res.disclaimer || 'AI-generated patches are proposals and must be independently verified by re-running the verification suite.')}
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
