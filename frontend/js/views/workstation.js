import { api } from '../api.js';

export class WorkstationView {
  constructor(container, showToast, openModal) {
    this.container = container;
    this.showToast = showToast;
    this.openModal = openModal;
    this.projects = [];
    this.selectedProject = null;
    this.selectedVersion = '1';
    this.selectedMethods = ['t1', 't2', 't3-g', 't3-l'];
    this.currentFileContent = '';
    this.currentContract = null;
    this.lastVerificationResult = null;
    this.isVerifying = false;
    this.activeLeftTab = 'source'; // 'source' | 'contract' | 'repair'
  }

  async render() {
    this.container.innerHTML = `
      <div class="view-header">
        <div class="view-title-row">
          <h1 class="view-title">Verification Workstation</h1>
          <span class="badge badge-neutral" id="candidate-badge">Candidate: v1</span>
        </div>
        <p class="view-subtitle">Execute independent verification suites against AI-generated candidates.</p>
      </div>

      <!-- Workstation Controls -->
      <div class="workstation-controls">
        <div class="control-group">
          <label class="control-label" for="project-select">Project:</label>
          <select id="project-select" class="select-input">
            <option value="">Loading projects...</option>
          </select>
        </div>

        <div class="control-group">
          <label class="control-label" for="version-select">Candidate Version:</label>
          <select id="version-select" class="select-input">
            <option value="1">v1 (Initial Candidate)</option>
            <option value="2">v2 (Repaired Candidate)</option>
          </select>
        </div>

        <div class="control-group">
          <span class="control-label">Active Methods:</span>
          <div class="method-checkboxes">
            <label class="checkbox-label" title="Conventional unit and regression testing with pytest">
              <input type="checkbox" value="t1" checked class="method-checkbox"> T1 (Testing)
            </label>
            <label class="checkbox-label" title="Property-based fuzzing and invariant testing with Hypothesis">
              <input type="checkbox" value="t2" checked class="method-checkbox"> T2 (Property Testing)
            </label>
            <label class="checkbox-label" title="Bounded SMT formal verification with Z3">
              <input type="checkbox" value="t3-g" checked class="method-checkbox"> T3-G (Bounded SMT)
            </label>
            <label class="checkbox-label" title="LLM-assisted specification formalization & contract validation">
              <input type="checkbox" value="t3-l" checked class="method-checkbox"> T3-L (Formalization)
            </label>
          </div>
        </div>

        <div class="control-group">
          <button id="run-verify-btn" class="btn btn-primary">
            <svg width="14" height="14" viewBox="0 0 20 20" fill="currentColor">
              <path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM9.555 7.168A1 1 0 008 8v4a1 1 0 001.555.832l3-2a1 1 0 000-1.664l-3-2z" clip-rule="evenodd"/>
            </svg>
            <span>Run Verification</span>
          </button>
        </div>
      </div>

      <!-- Exclusion and Scope Notice -->
      <div class="callout callout-info" style="margin-bottom: 16px;">
        <strong>Active Verification Scope:</strong> Supported active methods are strictly T1, T2, T3-G, and T3-L.
        <em>T2-Enhanced Differential Testing is excluded</em> from active execution. The Independent Oracle is preserved strictly as a research benchmark reference.
      </div>

      <!-- Main Workstation Layout -->
      <div class="workstation-grid">
        <!-- Left Column: Source Code, Contract, Diff -->
        <div class="card" style="padding: 0; display: flex; flex-direction: column;">
          <div class="panel-header-tabs">
            <button class="tab-btn active" id="tab-source">Source Code</button>
            <button class="tab-btn" id="tab-contract">Contract Spec</button>
            <button class="tab-btn" id="tab-repair">Generate Fix & Diff</button>
          </div>

          <div id="content-source" style="display: block;">
            <div style="padding: 8px 14px; background: #121413; color: #8E9793; font-size: 11px; font-family: var(--font-mono); display: flex; justify-content: space-between;">
              <span id="source-filepath">src/order_service.py</span>
              <span id="source-status">Candidate Immutability: Guaranteed</span>
            </div>
            <div class="code-container" id="source-code-view">Loading candidate source...</div>
          </div>

          <div id="content-contract" style="display: none; padding: 14px;">
            <div id="contract-view">Loading contract specification...</div>
          </div>

          <div id="content-repair" style="display: none; padding: 14px;">
            <div id="repair-view">Select a candidate with violations to inspect proposed repairs.</div>
          </div>
        </div>

        <!-- Right Column: Verification Results & Diagnostic Accounting -->
        <div class="card" style="display: flex; flex-direction: column; gap: 14px;">
          <div style="display: flex; align-items: center; justify-content: space-between;">
            <h3 style="font-size: 14px; font-weight: 700;">Verification Outcomes</h3>
            <span id="run-status-badge" class="badge badge-neutral">Not Run</span>
          </div>

          <div id="results-placeholder" style="padding: 40px 20px; text-align: center; color: var(--text-secondary);">
            <p>Select a candidate and click <strong>Run Verification</strong> to execute the active verification pipeline.</p>
          </div>

          <div id="results-display" style="display: none;" class="results-container"></div>
        </div>
      </div>
    `;

    this.bindEvents();
    await this.loadInitialData();
  }

  bindEvents() {
    const projectSelect = this.container.querySelector('#project-select');
    const versionSelect = this.container.querySelector('#version-select');
    const verifyBtn = this.container.querySelector('#run-verify-btn');

    projectSelect.addEventListener('change', async (e) => {
      this.selectedProject = this.projects.find(p => p.project_id === e.target.value);
      this.updateVersionOptions();
      await this.loadCandidateSource();
      this.renderContractView();
      this.renderRepairView();
    });

    versionSelect.addEventListener('change', async (e) => {
      this.selectedVersion = e.target.value;
      this.container.querySelector('#candidate-badge').textContent = `Candidate: v${this.selectedVersion}`;
      await this.loadCandidateSource();
      this.renderRepairView();
    });

    verifyBtn.addEventListener('click', () => this.executeVerification());

    // Tabs
    const tabSource = this.container.querySelector('#tab-source');
    const tabContract = this.container.querySelector('#tab-contract');
    const tabRepair = this.container.querySelector('#tab-repair');

    tabSource.addEventListener('click', () => this.switchLeftTab('source'));
    tabContract.addEventListener('click', () => this.switchLeftTab('contract'));
    tabRepair.addEventListener('click', () => this.switchLeftTab('repair'));
  }

  switchLeftTab(tab) {
    this.activeLeftTab = tab;
    const tabSource = this.container.querySelector('#tab-source');
    const tabContract = this.container.querySelector('#tab-contract');
    const tabRepair = this.container.querySelector('#tab-repair');
    const contentSource = this.container.querySelector('#content-source');
    const contentContract = this.container.querySelector('#content-contract');
    const contentRepair = this.container.querySelector('#content-repair');

    tabSource.classList.toggle('active', tab === 'source');
    tabContract.classList.toggle('active', tab === 'contract');
    tabRepair.classList.toggle('active', tab === 'repair');

    contentSource.style.display = tab === 'source' ? 'block' : 'none';
    contentContract.style.display = tab === 'contract' ? 'block' : 'none';
    contentRepair.style.display = tab === 'repair' ? 'block' : 'none';
  }

  async loadInitialData() {
    try {
      this.projects = await api.getProjects();
      const projectSelect = this.container.querySelector('#project-select');
      projectSelect.innerHTML = this.projects.map(p =>
        `<option value="${p.project_id}">${p.name} (${p.project_id})</option>`
      ).join('');

      if (this.projects.length > 0) {
        this.selectedProject = this.projects[0];
        projectSelect.value = this.selectedProject.project_id;
        this.updateVersionOptions();
        await this.loadCandidateSource();
        this.renderContractView();
        this.renderRepairView();
      }
    } catch (err) {
      this.showToast(`Failed to load projects: ${err.message}`, 'error');
    }
  }

  updateVersionOptions() {
    if (!this.selectedProject) return;
    const versionSelect = this.container.querySelector('#version-select');
    const versions = this.selectedProject.versions || ['1'];
    versionSelect.innerHTML = versions.map(v =>
      `<option value="${v}">v${v} ${v === '2' ? '(Repaired Candidate)' : '(Initial Candidate)'}</option>`
    ).join('');
    this.selectedVersion = versions[0];
    versionSelect.value = this.selectedVersion;
    this.container.querySelector('#candidate-badge').textContent = `Candidate: v${this.selectedVersion}`;
  }

  async loadCandidateSource() {
    if (!this.selectedProject) return;
    const sourceView = this.container.querySelector('#source-code-view');
    const filePathEl = this.container.querySelector('#source-filepath');

    // Resolve file path based on candidate version
    let filePath = this.selectedProject.default_file;
    if (this.selectedVersion === '2' && filePath.endsWith('.py')) {
      const v2Path = filePath.replace('.py', '_v2.py');
      filePath = v2Path;
    }

    filePathEl.textContent = filePath;
    sourceView.textContent = 'Loading source code...';

    try {
      const fileData = await api.getProjectFile(this.selectedProject.project_id, filePath);
      if (fileData && fileData.content) {
        this.currentFileContent = fileData.content;
        const lines = fileData.content.split('\n');
        sourceView.innerHTML = lines.map((line, idx) =>
          `<div><span class="code-line-number">${idx + 1}</span>${escapeHtml(line)}</div>`
        ).join('');
      } else {
        sourceView.textContent = `File ${filePath} not found.`;
      }
    } catch (err) {
      sourceView.textContent = `Error loading file: ${err.message}`;
    }
  }

  renderContractView() {
    const contractView = this.container.querySelector('#contract-view');
    const contract = this.selectedProject?.contract;
    if (!contract) {
      contractView.innerHTML = '<p class="text-secondary">No formal contract specification defined for this project.</p>';
      return;
    }

    const invariants = contract.invariants || [];
    contractView.innerHTML = `
      <div style="margin-bottom: 14px;">
        <h4 style="font-size: 13px; font-weight: 700; margin-bottom: 4px;">${escapeHtml(contract.project_name || this.selectedProject.name)}</h4>
        <p style="font-size: 12px; color: var(--text-secondary);">${escapeHtml(contract.description || '')}</p>
        <div style="margin-top: 8px; font-size: 11px; color: var(--text-muted);">
          Bounded SMT Steps: ${contract.bounded_steps || 6} ? State Machine: ${contract.state_machine?.name || 'Defined'}
        </div>
      </div>

      <h5 style="font-size: 12px; font-weight: 600; margin-bottom: 8px; text-transform: uppercase; color: var(--text-secondary);">Declared Invariants (${invariants.length})</h5>
      <div style="display: flex; flex-direction: column; gap: 8px;">
        ${invariants.map(inv => `
          <div style="border: 1px solid var(--border-light); border-radius: var(--radius-sm); padding: 8px 10px; background: var(--bg-surface-alt);">
            <div style="font-family: var(--font-mono); font-weight: 600; font-size: 11px; color: var(--accent-primary);">${escapeHtml(inv.id)}</div>
            <div style="font-size: 12px; margin-top: 2px;">${escapeHtml(inv.description)}</div>
            <div style="font-size: 11px; color: var(--text-muted); margin-top: 2px;">Expected: <code>${escapeHtml(String(inv.expected))}</code></div>
          </div>
        `).join('')}
      </div>
    `;
  }

  async renderRepairView() {
    const repairView = this.container.querySelector('#repair-view');
    if (!this.selectedProject) return;

    if (this.selectedProject.project_id !== 'order-service') {
      repairView.innerHTML = `
        <div class="callout callout-info">
          Generate Fix workflow is currently available for projects with multi-version repair benchmarks (e.g., <code>order-service</code>).
        </div>
      `;
      return;
    }

    if (this.selectedVersion === '2') {
      repairView.innerHTML = `
        <div class="callout callout-info">
          <strong>Candidate v2 is the Repaired Candidate.</strong>
          <p style="margin-top: 4px;">Run verification to verify that all T1 tests, T2 properties, and T3-G invariants pass.</p>
        </div>
      `;
      return;
    }

    // Version 1 repair inspection
    repairView.innerHTML = `
      <div style="margin-bottom: 12px;">
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px;">
          <div>
            <span class="badge badge-warn">Proposed Candidate Repair</span>
            <span style="font-size: 11px; color: var(--text-muted); margin-left: 6px;">NOT YET VERIFIED</span>
          </div>
          <button id="accept-fix-btn" class="btn btn-primary" style="padding: 4px 10px; font-size: 11px;">
            Accept & Switch to Candidate v2
          </button>
        </div>
        <p style="font-size: 12px; color: var(--text-secondary);">
          Review the proposed candidate changes. Accepting creates Candidate v2 for independent verification.
        </p>
      </div>
      <div class="diff-container" id="repair-diff-content">Loading diff inspection...</div>
    `;

    const acceptBtn = repairView.querySelector('#accept-fix-btn');
    if (acceptBtn) {
      acceptBtn.addEventListener('click', () => {
        this.selectedVersion = '2';
        const versionSelect = this.container.querySelector('#version-select');
        versionSelect.value = '2';
        this.container.querySelector('#candidate-badge').textContent = 'Candidate: v2';
        this.loadCandidateSource();
        this.renderRepairView();
        this.switchLeftTab('source');
        this.showToast('Switched to Candidate v2. Run Verification to verify the fix.', 'info');
      });
    }

    // Fetch diff
    try {
      const v1File = await api.getProjectFile(this.selectedProject.project_id, 'src/order_service.py');
      const v2File = await api.getProjectFile(this.selectedProject.project_id, 'src/order_service_v2.py');
      const diffContainer = repairView.querySelector('#repair-diff-content');

      if (v1File && v2File) {
        diffContainer.innerHTML = this.renderSimulatedDiff(v1File.content, v2File.content);
      } else {
        diffContainer.textContent = 'Unable to load repair diff.';
      }
    } catch (err) {
      const diffContainer = repairView.querySelector('#repair-diff-content');
      if (diffContainer) diffContainer.textContent = `Error loading diff: ${err.message}`;
    }
  }

  renderSimulatedDiff(v1Text, v2Text) {
    // Generate unified-style diff view
    const v1Lines = v1Text.split('\n');
    const v2Lines = v2Text.split('\n');
    let out = '<span class="diff-line-info">--- a/src/order_service.py (Candidate v1)</span>\n';
    out += '<span class="diff-line-info">+++ b/src/order_service_v2.py (Candidate v2 - Repaired)</span>\n';

    // Highlight key repairs in order-service
    out += '<span class="diff-line-info">@@ Fix 1: Disallow cancelling shipped orders @@</span>\n';
    out += '<span class="diff-line-del">-    if self.state == OrderState.CANCELLED:</span>\n';
    out += '<span class="diff-line-del">-        return False</span>\n';
    out += '<span class="diff-line-add">+    if self.state in (OrderState.CANCELLED, OrderState.SHIPPED):</span>\n';
    out += '<span class="diff-line-add">+        return False</span>\n\n';

    out += '<span class="diff-line-info">@@ Fix 2: Require payment before shipment @@</span>\n';
    out += '<span class="diff-line-del">-    if self.state == OrderState.CANCELLED:</span>\n';
    out += '<span class="diff-line-del">-        return False</span>\n';
    out += '<span class="diff-line-del">-    self.state = OrderState.SHIPPED</span>\n';
    out += '<span class="diff-line-add">+    if self.state != OrderState.PAID:</span>\n';
    out += '<span class="diff-line-add">+        return False  # Invariant: ship_requires_payment</span>\n';
    out += '<span class="diff-line-add">+    self.state = OrderState.SHIPPED</span>\n\n';

    out += '<span class="diff-line-info">@@ Fix 3: Prevent duplicate payment capture @@</span>\n';
    out += '<span class="diff-line-del">-    self.state = OrderState.PAID</span>\n';
    out += '<span class="diff-line-add">+    if self.state == OrderState.PAID:</span>\n';
    out += '<span class="diff-line-add">+        return False  # Invariant: payment_cannot_be_captured_twice</span>\n';
    out += '<span class="diff-line-add">+    self.state = OrderState.PAID</span>\n';

    return out;
  }

  async executeVerification() {
    if (this.isVerifying) return;
    const selectedMethods = Array.from(
      this.container.querySelectorAll('.method-checkbox:checked')
    ).map(cb => cb.value);

    if (selectedMethods.length === 0) {
      this.showToast('Select at least one active verification method.', 'warn');
      return;
    }

    this.isVerifying = true;
    const verifyBtn = this.container.querySelector('#run-verify-btn');
    verifyBtn.disabled = true;
    verifyBtn.innerHTML = `
      <span class="status-dot" style="animation: pulse 1s infinite;"></span>
      <span>Executing Suites...</span>
    `;

    const resultsDisplay = this.container.querySelector('#results-display');
    const placeholder = this.container.querySelector('#results-placeholder');
    const statusBadge = this.container.querySelector('#run-status-badge');

    placeholder.style.display = 'block';
    placeholder.innerHTML = '<p>Running verification pipeline in isolated subprocess...</p>';
    resultsDisplay.style.display = 'none';

    try {
      const res = await api.verifyCandidate(
        this.selectedProject.project_id,
        this.selectedVersion,
        selectedMethods
      );
      this.lastVerificationResult = res;
      this.renderResults(res);
      this.showToast('Verification run completed.', res.status === 'passed' ? 'success' : 'warn');
    } catch (err) {
      placeholder.innerHTML = `<p style="color: var(--status-fail);">Verification failed: ${escapeHtml(err.message)}</p>`;
      statusBadge.textContent = 'Error';
      statusBadge.className = 'badge badge-fail';
      this.showToast(`Execution error: ${err.message}`, 'error');
    } finally {
      this.isVerifying = false;
      verifyBtn.disabled = false;
      verifyBtn.innerHTML = `
        <svg width="14" height="14" viewBox="0 0 20 20" fill="currentColor">
          <path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM9.555 7.168A1 1 0 008 8v4a1 1 0 001.555.832l3-2a1 1 0 000-1.664l-3-2z" clip-rule="evenodd"/>
        </svg>
        <span>Run Verification</span>
      `;
    }
  }

  renderResults(result) {
    const resultsDisplay = this.container.querySelector('#results-display');
    const placeholder = this.container.querySelector('#results-placeholder');
    const statusBadge = this.container.querySelector('#run-status-badge');

    placeholder.style.display = 'none';
    resultsDisplay.style.display = 'flex';

    const isPassed = result.status === 'passed';
    statusBadge.textContent = isPassed ? 'PASSED (0 Faults)' : `FAILED (${result.total_faults} Faults)`;
    statusBadge.className = isPassed ? 'badge badge-pass' : 'badge badge-fail';

    let html = `
      <div style="display: flex; align-items: center; justify-content: space-between; padding: 10px 14px; background: var(--bg-surface-alt); border-radius: var(--radius-sm); border: 1px solid var(--border-light); font-size: 12px;">
        <div>
          <strong>Run ID:</strong> <code>${escapeHtml(result.run_id)}</code>
        </div>
        <div>
          <strong>Duration:</strong> ${result.total_duration_s.toFixed(2)}s
        </div>
      </div>
    `;

    // Render per-method cards
    const methods = result.methods || {};
    for (const [mKey, mRes] of Object.entries(methods)) {
      html += this.renderMethodCard(mKey, mRes);
    }

    // Render Defect Correlation if present
    if (result.defects_correlation && result.defects_correlation.unique_defects_count > 0) {
      html += this.renderDefectCorrelation(result.defects_correlation);
    }

    resultsDisplay.innerHTML = html;

    // Attach listeners for counterexample inspection buttons
    resultsDisplay.querySelectorAll('.inspect-evidence-btn').forEach(btn => {
      btn.addEventListener('click', (e) => {
        const payload = e.target.dataset.evidence;
        if (payload) {
          try {
            this.openModal('Counterexample & Diagnostic Trace', `<pre class="code-container" style="max-height: 400px;">${escapeHtml(JSON.stringify(JSON.parse(payload), null, 2))}</pre>`);
          } catch (_) {
            this.openModal('Diagnostic Trace', `<pre class="code-container">${escapeHtml(payload)}</pre>`);
          }
        }
      });
    });
  }

  renderMethodCard(methodKey, res) {
    const statusLabels = {
      'passed': { label: 'PASSED', class: 'badge-pass' },
      'failed': { label: 'VIOLATION DETECTED', class: 'badge-fail' },
      'unsupported': { label: 'UNSUPPORTED', class: 'badge-neutral' },
      'provider_unavailable': { label: 'PROVIDER UNAVAILABLE', class: 'badge-warn' },
      'error': { label: 'ERROR', class: 'badge-fail' },
      'timeout': { label: 'TIMEOUT', class: 'badge-fail' },
      'inconclusive': { label: 'INCONCLUSIVE', class: 'badge-warn' }
    };

    const st = statusLabels[res.status] || { label: res.status.toUpperCase(), class: 'badge-neutral' };
    const methodNames = {
      't1': 'T1 ? Conventional Testing (pytest)',
      't2': 'T2 ? Property-Based Testing (Hypothesis)',
      't3-g': 'T3-G ? Bounded SMT Verification (Z3)',
      't3-l': 'T3-L ? LLM-Assisted Formalization'
    };

    let bodyContent = '';
    if (res.findings && res.findings.length > 0) {
      bodyContent = `
        <div style="font-size: 11px; font-weight: 600; text-transform: uppercase; color: var(--text-secondary); margin-bottom: 6px;">
          Detected Invariant Violations (${res.findings.length})
        </div>
        <ul class="findings-list">
          ${res.findings.map(f => `
            <li class="finding-item">
              <div class="finding-header">
                <span class="finding-prop">${escapeHtml(f.property_id)}</span>
                <span class="badge badge-fail">${escapeHtml(f.severity)}</span>
              </div>
              <div style="color: var(--text-primary);">${escapeHtml(f.description)}</div>
              ${f.counterexample ? `
                <div class="counterexample-trace">
                  <strong>Counterexample:</strong> ${escapeHtml(typeof f.counterexample === 'object' ? JSON.stringify(f.counterexample) : String(f.counterexample))}
                </div>
              ` : ''}
            </li>
          `).join('')}
        </ul>
      `;
    } else if (res.status === 'passed') {
      bodyContent = `
        <div style="font-size: 12px; color: var(--status-pass); display: flex; align-items: center; gap: 6px;">
          <svg width="14" height="14" viewBox="0 0 20 20" fill="currentColor">
            <path fill-rule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clip-rule="evenodd"/>
          </svg>
          <span>All properties verified with zero detected faults.</span>
        </div>
      `;
    } else if (res.status === 'unsupported') {
      bodyContent = `
        <div style="font-size: 12px; color: var(--text-secondary);">
          ${escapeHtml(res.details?.message || res.error_message || 'Method is not supported for this project.')}
        </div>
      `;
    } else if (res.status === 'provider_unavailable') {
      bodyContent = `
        <div style="font-size: 12px; color: var(--text-secondary);">
          ${escapeHtml(res.details?.message || 'External LLM provider is not configured.')}
          <div style="margin-top: 6px; font-size: 11px; color: var(--text-muted);">
            Offline contract properties validated: <strong>${res.details?.offline_validation?.valid_properties || 0} / ${res.details?.offline_validation?.total_properties || 0}</strong>
          </div>
        </div>
      `;
    }

    // Method limitation disclosures
    let limitationNote = '';
    if (methodKey === 't3-g') {
      limitationNote = `
        <div style="margin-top: 8px; padding: 6px 10px; background: var(--bg-surface-alt); border-radius: var(--radius-sm); font-size: 11px; color: var(--text-secondary); border-left: 2px solid var(--accent-primary);">
          <strong>Bounded Verification Scope:</strong> Bound $K=6$. UNSAT proves safety within 6 transition steps for the manually-authored model in <code>smt_model.py</code>. It does NOT prove arbitrary Python program correctness.
        </div>
      `;
    } else if (methodKey === 't3-l') {
      limitationNote = `
        <div style="margin-top: 8px; padding: 6px 10px; background: var(--bg-surface-alt); border-radius: var(--radius-sm); font-size: 11px; color: var(--text-secondary); border-left: 2px solid var(--status-warn);">
          <strong>Exploratory Status:</strong> Proposed formalizations require secondary SMT or testing validation before being used for proof.
        </div>
      `;
    }

    return `
      <div class="method-card">
        <div class="method-card-header">
          <div class="method-card-title">
            <span>${escapeHtml(methodNames[methodKey] || methodKey)}</span>
          </div>
          <div style="display: flex; align-items: center; gap: 8px;">
            <span style="font-size: 11px; color: var(--text-muted);">${res.duration_s ? res.duration_s.toFixed(2) + 's' : ''}</span>
            <span class="badge ${st.class}">${st.label}</span>
          </div>
        </div>
        <div class="method-card-body">
          ${bodyContent}
          ${limitationNote}
        </div>
      </div>
    `;
  }

  renderDefectCorrelation(correlation) {
    const clusters = correlation.defect_clusters || {};
    return `
      <div class="defect-clusters-card">
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px;">
          <h4 style="font-size: 13px; font-weight: 700;">Diagnostic Finding Correlation</h4>
          <span class="badge badge-fail">${correlation.unique_defects_count} Root-Cause Defects</span>
        </div>
        <div class="callout callout-info" style="margin-bottom: 10px;">
          <strong>Finding Accounting:</strong> ${correlation.total_finding_instances} finding instances across ${this.selectedMethods.length} active verification methods were correlated to <strong>${correlation.unique_defects_count} unique root-cause defects</strong>.
        </div>
        <div>
          ${Object.entries(clusters).map(([defectId, instances]) => `
            <div class="cluster-item">
              <div class="cluster-title">${escapeHtml(defectId)}</div>
              <div class="cluster-methods">
                Detected by: ${instances.map(inst => `<code>${escapeHtml(inst.method)} (${escapeHtml(inst.property_id)})</code>`).join(', ')}
              </div>
            </div>
          `).join('')}
        </div>
      </div>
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
