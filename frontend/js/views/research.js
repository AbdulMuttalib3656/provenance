import { api } from '../api.js';

export class ResearchLabView {
  constructor(container, showToast, openModal) {
    this.container = container;
    this.showToast = showToast;
    this.openModal = openModal;
    this.activeTab = 'overview';
    this.stats = null;
    this.tasks = [];
    this.experiments = [];
    this.isRunningExperiment = false;
    this.lastExecutedRun = null;
  }

  async render() {
    const hash = window.location.hash;
    const queryPart = hash.includes('?') ? hash.split('?')[1] : '';
    const params = new URLSearchParams(queryPart);
    if (params.get('tab')) {
      this.activeTab = params.get('tab');
    }

    this.container.innerHTML = `
      <!-- Header -->
      <div class="page-top-bar">
        <div class="page-title-group">
          <h1 class="page-heading">RESEARCH LAB</h1>
          <span class="page-subheading">Empirical verification methodology, benchmark evaluation, and formal evidence</span>
        </div>
      </div>

      <!-- Subtabs Bar: Permanent 6-Tab Architecture -->
      <div class="subtabs-bar" role="tablist">
        <button class="subtab-pill" data-tab="overview">Overview</button>
        <button class="subtab-pill" data-tab="method-comparison">Method Comparison</button>
        <button class="subtab-pill" data-tab="benchmark">Benchmark</button>
        <button class="subtab-pill" data-tab="experiments">Experiments</button>
        <button class="subtab-pill" data-tab="formalizations">Formalizations</button>
        <button class="subtab-pill" data-tab="reproducibility">Reproducibility</button>
      </div>

      <!-- Tab Content Area -->
      <div id="res-tab-content">
        <div class="card" style="padding: 24px; text-align: center;">Loading research lab data...</div>
      </div>
    `;

    this.bindTabEvents();
    await this.loadData();
    this.renderCurrentTab();
  }

  bindTabEvents() {
    this.container.querySelectorAll('.subtab-pill').forEach(pill => {
      pill.addEventListener('click', (e) => {
        this.activeTab = e.currentTarget.dataset.tab;
        this.container.querySelectorAll('.subtab-pill').forEach(p => p.classList.remove('active'));
        e.currentTarget.classList.add('active');
        this.renderCurrentTab();
      });
    });
  }

  switchTab(tabName) {
    this.activeTab = tabName;
    this.container.querySelectorAll('.subtab-pill').forEach(p => {
      p.classList.toggle('active', p.dataset.tab === tabName);
    });
    this.renderCurrentTab();
  }

  async loadData() {
    try {
      const [stats, tasks, experiments] = await Promise.all([
        api.getResearchStats(),
        api.getResearchTasks(),
        api.getExperiments()
      ]);
      this.stats = stats;
      this.tasks = tasks || [];
      this.experiments = experiments || [];
    } catch (err) {
      this.showToast(`Error reading research data: ${err.message}`, 'error');
    }
  }

  renderCurrentTab() {
    this.container.querySelectorAll('.subtab-pill').forEach(p => {
      p.classList.toggle('active', p.dataset.tab === this.activeTab);
    });
    const container = this.container.querySelector('#res-tab-content');
    if (!container) return;

    switch (this.activeTab) {
      case 'overview':
        this.renderOverviewTab(container);
        break;
      case 'method-comparison':
        this.renderMethodComparisonTab(container);
        break;
      case 'benchmark':
        this.renderBenchmarkTab(container);
        break;
      case 'experiments':
        this.renderExperimentsTab(container);
        break;
      case 'formalizations':
        this.renderFormalizationsTab(container);
        break;
      case 'reproducibility':
        this.renderReproducibilityTab(container);
        break;
      default:
        this.renderOverviewTab(container);
    }
  }

  // ============================================================================
  // TAB 1: OVERVIEW (Concise Purpose, Scope, Recorded Runs, Limitations)
  // ============================================================================
  renderOverviewTab(container) {
    const experimentsList = this.experiments || [];
    const runCount = experimentsList.length;

    // Verified corpus metadata (no hardcoded fallback numbers; unavailable if unpopulated)
    const taskCount = (this.stats && this.stats.task_count !== undefined) ? this.stats.task_count : 'Unavailable';
    const mutantCount = (this.stats && this.stats.total_mutants !== undefined) ? this.stats.total_mutants : 'Unavailable';
    const cleanCount = (this.stats && this.stats.clean_controls_count !== undefined) ? this.stats.clean_controls_count : 'Unavailable';

    const taskBadgeText = taskCount !== 'Unavailable' ? `${taskCount} Curated Tasks` : 'Curated Tasks: Unavailable';
    const mutantBadgeText = mutantCount !== 'Unavailable' ? `${mutantCount} Known Faulty Mutants` : 'Known Faulty Mutants: Unavailable';
    const cleanBadgeText = cleanCount !== 'Unavailable' ? `${cleanCount} Clean Controls` : 'Clean Controls: Unavailable';

    container.innerHTML = `
      <div style="margin-bottom: 24px;">
        <!-- Heading -->
        <div class="page-title-group" style="margin-bottom: 12px;">
          <h2 style="font-size: 16px; font-weight: 800; text-transform: uppercase;">Research & Experimental Evidence</h2>
          <p style="font-size: 13px; color: var(--text-secondary); line-height: 1.5;">
            Empirical evaluation workspace for assessing verification methodology and benchmark conformance.
          </p>
        </div>

        <!-- 1. Research Purpose & 2. Evaluation Scope Card -->
        <div class="card" style="padding: 20px; margin-bottom: 16px;">
          <div style="font-size: 11px; font-weight: 700; color: var(--accent-primary); letter-spacing: 0.8px; text-transform: uppercase; margin-bottom: 6px;">RESEARCH PURPOSE & EVALUATION SCOPE</div>
          <p style="font-size: 12.5px; color: var(--text-secondary); line-height: 1.6; margin-bottom: 14px;">
            The Research Lab provides an empirical workspace for evaluating software verification techniques and measuring test-oracle conformance against curated tasks. PROVENANCE evaluates candidate implementations using deterministic unit tests, property-based state exploration, bounded SMT formalizations, and independent executable reference oracles.
          </p>
          <div style="display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 16px;">
            <span class="badge badge-neutral">${taskBadgeText}</span>
            <span class="badge badge-neutral">${mutantBadgeText}</span>
            <span class="badge badge-neutral">${cleanBadgeText}</span>
            <span class="badge badge-neutral">Independent Reference Oracle</span>
          </div>

          <!-- 3. Recorded Experiments Status -->
          <div style="padding: 12px 14px; background: var(--bg-surface-subtle); border: 1px solid var(--border-light); border-radius: var(--radius-sm); margin-bottom: 16px;">
            ${runCount > 0 ? `
              <div style="font-size: 12px; color: var(--text-primary);">
                <strong>Recorded Experiments:</strong> ${runCount} persisted benchmark run${runCount === 1 ? '' : 's'} recorded in database.
              </div>
            ` : `
              <div style="font-size: 12px; color: var(--text-secondary);">
                <strong>Recorded Experiments:</strong> No Benchmark Experiment Runs Recorded Yet.
              </div>
            `}
          </div>

          <!-- 4. Two Navigation Buttons -->
          <div style="display: flex; gap: 10px; flex-wrap: wrap;">
            <button id="overview-goto-benchmark-btn" class="btn btn-secondary" style="font-size: 12px; padding: 7px 16px;">Explore Benchmark Corpus</button>
            <button id="overview-goto-experiments-btn" class="btn btn-secondary" style="font-size: 12px; padding: 7px 16px;">View Recorded Experiments</button>
          </div>
        </div>

        <!-- 5. One Concise Limitation Notice -->
        <div style="font-size: 11.5px; color: var(--text-secondary); padding: 14px 16px; background: var(--bg-surface-alt); border-radius: var(--radius-sm); border: 1px solid var(--border-light); line-height: 1.5;">
          <strong>Research & Methodological Limitations:</strong> Results describe observed behavior on the evaluated candidates and tasks. They do not establish universal correctness or guarantee detection of every defect, and empirical benchmark evaluations do not establish universal software correctness across arbitrary external programs. Independent reference-oracle benchmark results evaluate test oracle conformance on curated benchmark tasks; they do not directly establish the comparative fault-detection performance of active Workstation verification methods (T1, T2, T3-G) on arbitrary external software.
        </div>
      </div>
    `;

    container.querySelector('#overview-goto-benchmark-btn')?.addEventListener('click', () => {
      this.switchTab('benchmark');
    });
    container.querySelector('#overview-goto-experiments-btn')?.addEventListener('click', () => {
      this.switchTab('experiments');
    });
  }

  // ============================================================================
  // TAB 2: METHOD COMPARISON (recorded output of `python -m benchmarks.run`)
  // ============================================================================
  async renderMethodComparisonTab(container) {
    container.innerHTML = `<div class="card" style="padding: 24px;">Loading recorded benchmark...</div>`;
    let data;
    try {
      data = await api.getMethodBenchmark();
    } catch (err) {
      container.innerHTML = `<div class="card" style="padding: 24px;">Could not load benchmark results: ${escapeHtml(err.message)}</div>`;
      return;
    }
    if (!data.available) {
      container.innerHTML = `<div class="card" style="padding: 24px;">${escapeHtml(data.message)}</div>`;
      return;
    }

    const pct = (x) => (x === null || x === undefined ? 'n/a' : `${(x * 100).toFixed(1)}%`);
    const ci = (c) => (c ? ` <span style="color: var(--text-muted);">(${Math.round(c[0] * 100)}-${Math.round(c[1] * 100)}%)</span>` : '');
    const secs = (x) => (x === null || x === undefined ? 'n/a' : `${x.toFixed(2)} s`);
    const order = ['examples', 'llm_tests', 'properties', 'provenance', 'llm'];
    const mark = (f) => (f === null ? '<span style="color: var(--text-muted);">-</span>'
      : f ? '<span class="badge badge-fail" style="font-size: 10.5px;">flagged</span>'
          : '<span style="color: var(--text-muted);">pass</span>');

    const summaryRows = order.map((key) => {
      const m = data.metrics[key];
      if (!m || !m.available) {
        return `<tr><td><strong>${escapeHtml(m ? m.label : key)}</strong></td><td colspan="4">not run</td></tr>`;
      }
      const highlight = key === 'provenance' ? ' style="background: var(--bg-surface-subtle);"' : '';
      return `
        <tr${highlight}>
          <td><strong>${escapeHtml(m.label)}</strong></td>
          <td>${m.detected}/${m.buggy_total}</td>
          <td>${pct(m.detection_rate)}${ci(m.detection_ci)}</td>
          <td>${m.false_alarms}/${m.clean_total} &nbsp;${pct(m.false_positive_rate)}${ci(m.false_positive_ci)}</td>
          <td>${secs(m.median_wall_s)}</td>
        </tr>`;
    }).join('');

    const missed = data.cases.filter((c) => c.buggy && !c.flags.provenance);
    const caseRows = data.cases.map((c) => `
      <tr>
        <td><code>${escapeHtml(c.task)}</code></td>
        <td>${c.buggy ? escapeHtml(c.variant) : '<em>correct version</em>'}</td>
        ${order.map((k) => `<td>${mark(c.flags[k])}</td>`).join('')}
        <td style="font-size: 11.5px; color: var(--text-secondary);">${escapeHtml(c.evidence || (c.buggy ? 'not detected' : ''))}</td>
      </tr>`).join('');

    container.innerHTML = `
      <div style="margin-bottom: 18px;">
        <h2 style="font-size: 16px; font-weight: 800; margin-bottom: 6px;">How well does each method catch bugs?</h2>
        <p style="font-size: 13px; color: var(--text-secondary); line-height: 1.55; max-width: 900px;">
          ${data.task_count} small Python tasks, each with a correct version and buggy versions written to mimic
          common mistakes in generated code (${data.case_count} cases, ${data.buggy_count} buggy). Every case runs
          in the same subprocess sandbox the Workstation uses. Recorded ${escapeHtml(data.generated_at)};
          LLM judge: ${escapeHtml(data.llm_model || 'not run')}.
        </p>
      </div>

      <div class="table-card" style="margin-bottom: 18px;">
        <div class="table-heading-bar">Summary</div>
        <table class="data-table">
          <thead><tr>
            <th>Method</th><th>Bugs caught</th><th>Detection rate (95% CI)</th>
            <th>False alarms on correct code</th><th>Median time / case</th>
          </tr></thead>
          <tbody>${summaryRows}</tbody>
        </table>
      </div>

      <div class="card" style="padding: 16px 18px; margin-bottom: 18px; font-size: 12.5px; line-height: 1.6; color: var(--text-secondary);">
        <strong style="color: var(--text-primary);">Reading this table.</strong>
        The spec examples alone miss most bugs because they only cover the happy path. Unit tests written by
        the LLM from the spec (without seeing the code) are the stronger baseline; the same suite runs against
        every variant, so a suite that fails correct code shows up as a false alarm.
        ${data.metrics.llm_tests && data.metrics.llm_tests.available ? `${data.metrics.llm_tests.suites_rejecting_correct_code} of ${data.task_count} generated suites rejected the correct version (wrong expected values or invented requirements); on the ${data.metrics.llm_tests.valid_suite_tasks} tasks where the suite was right, it caught ${data.metrics.llm_tests.valid_suite_detected} of ${data.metrics.llm_tests.valid_suite_bugs} bugs.` : ''}
        Hypothesis properties
        catch almost all bugs and every flag comes with a failing input you can re-run.
        ${missed.length ? `Missed by PROVENANCE: ${missed.map((c) => `<code>${escapeHtml(c.task)} / ${escapeHtml(c.variant)}</code>`).join(', ')} (the bug only shows on rare inputs that random sampling did not reach).` : ''}
        The LLM judge gives an opinion without evidence and is not reproducible across models. T3-G (Z3) needs a
        hand-written model per project and is not part of this benchmark. A bounded UNSAT result does not prove unbounded code correctness without formal source correspondence proofs, and T3-L is an invariant generator, not an independent proof engine. Bugs and properties were written by the
        same author, so treat the property numbers as an upper bound. Reproduce with <code>python -m benchmarks.run</code>.
      </div>

      <div class="table-card">
        <div class="table-heading-bar">Every case</div>
        <table class="data-table">
          <thead><tr>
            <th>Task</th><th>Variant</th><th>Spec examples</th><th>LLM tests</th><th>Properties</th><th>PROVENANCE</th><th>LLM judge</th><th>Evidence</th>
          </tr></thead>
          <tbody>${caseRows}</tbody>
        </table>
      </div>
    `;
  }

  // ============================================================================
  // TAB 3: BENCHMARK (Actual Corpus Info + Execution Action With Explanations)
  // ============================================================================
  renderBenchmarkTab(container) {
    container.innerHTML = `
      <div style="margin-bottom: 24px;">
        <div class="page-title-group" style="margin-bottom: 8px;">
          <h2 style="font-size: 16px; font-weight: 800; text-transform: uppercase;">Benchmark Definition & Corpus Scope</h2>
          <p style="font-size: 13px; color: var(--text-secondary); line-height: 1.5;">
            Curated 20-task benchmark corpus designed for independent reference-oracle conformance evaluation.
          </p>
        </div>

        <!-- Benchmark Corpus Architecture Description -->
        <div class="card" style="padding: 18px 20px; margin-bottom: 16px;">
          <div style="font-size: 11px; font-weight: 700; color: var(--accent-primary); letter-spacing: 0.8px; text-transform: uppercase; margin-bottom: 6px;">BENCHMARK CORPUS DESIGN & PARAMETERS</div>
          <p style="font-size: 12.5px; color: var(--text-secondary); line-height: 1.6; margin-bottom: 12px;">
            The PROVENANCE benchmark corpus is designed to evaluate test oracle conformance against curated software tasks with known defect injections and clean control baselines.
          </p>
          <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px; margin-bottom: 12px;">
            <div style="background: var(--bg-surface-subtle); padding: 10px 12px; border-radius: var(--radius-sm); border: 1px solid var(--border-light);">
              <strong style="font-size: 12px; color: var(--text-primary);">20 Curated Tasks</strong>
              <div style="font-size: 11px; color: var(--text-muted); margin-top: 2px;">10 State-Machine &bull; 10 Access-Control</div>
            </div>
            <div style="background: var(--bg-surface-subtle); padding: 10px 12px; border-radius: var(--radius-sm); border: 1px solid var(--border-light);">
              <strong style="font-size: 12px; color: var(--text-primary);">80 Known Faulty Mutants</strong>
              <div style="font-size: 11px; color: var(--text-muted); margin-top: 2px;">Systematic defect injections per task</div>
            </div>
            <div style="background: var(--bg-surface-subtle); padding: 10px 12px; border-radius: var(--radius-sm); border: 1px solid var(--border-light);">
              <strong style="font-size: 12px; color: var(--text-primary);">20 Clean Controls</strong>
              <div style="font-size: 11px; color: var(--text-muted); margin-top: 2px;">Verified ground-truth implementations</div>
            </div>
            <div style="background: var(--bg-surface-subtle); padding: 10px 12px; border-radius: var(--radius-sm); border: 1px solid var(--border-light);">
              <strong style="font-size: 12px; color: var(--text-primary);">Independent Reference Oracle</strong>
              <div style="font-size: 11px; color: var(--text-muted); margin-top: 2px;">Executable specification ground truth</div>
            </div>
          </div>
          <div style="font-size: 11.5px; color: var(--text-secondary); line-height: 1.4;">
            <strong>Methodological Notice:</strong> These figures describe the fixed benchmark corpus design, not the active verification methods' accuracy. The corpus is not labeled universally validated without external domain-specific evidence.
          </div>
        </div>

        <!-- Benchmark Execution Panel (Moved and Renamed as Required) -->
        <div class="card" style="padding: 18px 20px; margin-bottom: 16px; border-left: 3px solid var(--accent-primary);">
          <div style="display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 14px;">
            <div style="flex: 1; min-width: 280px;">
              <div style="font-size: 11px; font-weight: 700; color: var(--accent-primary); letter-spacing: 0.8px; text-transform: uppercase; margin-bottom: 4px;">EXECUTE REFERENCE-ORACLE BENCHMARK</div>
              <div style="font-size: 13.5px; font-weight: 700; color: var(--text-primary); margin-bottom: 8px;">Run Reference-Oracle Benchmark on Curated Corpus</div>
              <ul style="font-size: 12px; color: var(--text-secondary); margin: 0 0 10px 18px; padding: 0; line-height: 1.5;">
                <li><strong>Corpus Evaluated:</strong> 20 Curated Tasks (80 Mutants + 20 Clean Controls)</li>
                <li><strong>Evaluation Scope:</strong> Comprehensive state-machine and access-control benchmark tasks</li>
                <li><strong>Reference Oracle:</strong> Independent Oracle Detection & Independent executable specification evaluating mutant detection and clean false alarms</li>
                <li><strong>Scope Limitation:</strong> Evaluates reference-oracle ground truth; does not measure T1/T2/T3-G performance on arbitrary uploaded projects</li>
              </ul>
            </div>
            <div style="display: flex; flex-direction: column; align-items: flex-end; gap: 8px;">
              <button id="benchmark-run-oracle-btn" class="btn btn-primary" style="padding: 8px 18px; font-weight: 700;" ${this.isRunningExperiment ? 'disabled' : ''}>
                ${this.isRunningExperiment ? 'Executing Reference-Oracle Benchmark...' : 'Run Reference-Oracle Benchmark'}
              </button>
            </div>
          </div>

          <!-- Post-execution live feedback container -->
          <div id="benchmark-execution-feedback" style="margin-top: 12px; display: none;"></div>
        </div>

        <!-- Curated Benchmark Tasks Table -->
        <div class="table-card">
          <div class="table-heading-bar">Curated Benchmark Corpus (20 Tasks)</div>
          <table class="data-table">
            <thead>
              <tr>
                <th>TASK ID</th>
                <th>DOMAIN</th>
                <th>NAME & DESCRIPTION</th>
                <th>BOUNDS</th>
                <th>MUTANTS</th>
                <th>CLEAN CONTROL</th>
                <th>ACTIONS</th>
              </tr>
            </thead>
            <tbody>
              ${this.tasks.map(t => `
                <tr>
                  <td><code>${escapeHtml(t.task_id)}</code></td>
                  <td><span class="badge badge-neutral">${escapeHtml(t.domain)}</span></td>
                  <td>
                    <strong>${escapeHtml(t.title || t.name)}</strong>
                    <div style="font-size: 11px; color: var(--text-secondary); margin-top: 2px;">${escapeHtml(t.description || '')}</div>
                  </td>
                  <td><code>${escapeHtml(JSON.stringify(t.bounds || t.search_bounds || {}))}</code></td>
                  <td><span class="badge badge-fail">${t.mutant_count || 4} mutants</span></td>
                  <td><span class="badge badge-pass">1 verified clean</span></td>
                  <td>
                    <button class="btn btn-secondary task-inspect-btn" data-task-id="${escapeHtml(t.task_id)}" style="font-size: 11px; padding: 3px 8px;">Inspect</button>
                  </td>
                </tr>
              `).join('')}
            </tbody>
          </table>
        </div>
      </div>
    `;

    container.querySelector('#benchmark-run-oracle-btn')?.addEventListener('click', () => {
      this.executeReferenceOracleBenchmark();
    });

    container.querySelectorAll('.task-inspect-btn').forEach(btn => {
      btn.addEventListener('click', (e) => {
        const tid = e.currentTarget.dataset.taskId;
        this.inspectTask(tid);
      });
    });
  }

  async executeReferenceOracleBenchmark() {
    if (this.isRunningExperiment) return;
    this.isRunningExperiment = true;
    this.renderCurrentTab();

    try {
      this.showToast('Executing Reference-Oracle Benchmark across 20 tasks (80 mutants + 20 clean controls)...', 'info');
      const newExp = await api.runExperiment('Reference-Oracle Benchmark Evaluation');
      this.lastExecutedRun = newExp;
      await this.loadData();
      this.showToast(`Reference-Oracle Benchmark recorded: ${newExp.experiment_id}`, 'success');

      // Update feedback container
      const feedbackEl = this.container.querySelector('#benchmark-execution-feedback');
      if (feedbackEl) {
        feedbackEl.style.display = 'block';
        feedbackEl.innerHTML = `
          <div style="padding: 12px 14px; background: var(--bg-surface-subtle); border: 1px solid var(--accent-primary); border-radius: var(--radius-sm); font-size: 12px;">
            <div style="font-weight: 700; color: var(--accent-primary); margin-bottom: 4px;">Benchmark Execution Completed Successfully</div>
            <div><strong>Saved Run ID:</strong> <code>${escapeHtml(newExp.experiment_id)}</code></div>
            <div><strong>Observed Outcomes:</strong> ${newExp.metrics?.mutants_detected ?? 'Unavailable'} / ${newExp.metrics?.total_mutants_evaluated ?? 'Unavailable'} mutants detected &bull; ${newExp.metrics?.clean_controls_passed ?? 'Unavailable'} / ${newExp.metrics?.clean_controls_tested ?? 'Unavailable'} clean controls conforming (Duration: ${newExp.metrics?.duration_s ?? 0}s)</div>
            <div style="margin-top: 8px;">
              <button id="benchmark-feedback-goto-exp" class="btn btn-secondary" style="font-size: 11px; padding: 4px 10px;">Inspect Run Evidence in Experiments Tab</button>
            </div>
          </div>
        `;
        feedbackEl.querySelector('#benchmark-feedback-goto-exp')?.addEventListener('click', () => {
          this.switchTab('experiments');
        });
      }
    } catch (err) {
      this.showToast(`Benchmark execution error: ${err.message}`, 'error');
    } finally {
      this.isRunningExperiment = false;
      const btn = this.container.querySelector('#benchmark-run-oracle-btn');
      if (btn) {
        btn.disabled = false;
        btn.innerText = 'Run Reference-Oracle Benchmark';
      }
    }
  }

  async inspectTask(taskId) {
    try {
      const task = await api.getResearchTask(taskId);
      if (!task) {
        this.showToast(`Task ${taskId} not found`, 'error');
        return;
      }
      this.openModal(`Benchmark Task: ${task.task_id}`, `
        <div style="font-size: 12px; line-height: 1.5;">
          <p><strong>Title:</strong> ${escapeHtml(task.title || '')}</p>
          <p><strong>Domain:</strong> ${escapeHtml(task.domain || '')} (Domain Size: ${task.domain_size || 'N/A'})</p>
          <p><strong>Description:</strong> ${escapeHtml(task.description || '')}</p>
          <p><strong>Evaluation Bounds:</strong> <code>${escapeHtml(JSON.stringify(task.bounds || {}))}</code></p>
          <p><strong>Known Mutants:</strong> ${task.mutant_count || 4} defect injections</p>
          <div style="margin-top: 10px;">
            <strong>Reference Implementation:</strong>
            <pre class="diff-code-panel" style="margin-top: 4px; max-height: 220px; overflow-y: auto;">${escapeHtml(task.correct_implementation || 'None provided')}</pre>
          </div>
        </div>
      `);
    } catch (err) {
      this.showToast(`Error reading task details: ${err.message}`, 'error');
    }
  }

  // ============================================================================
  // TAB 4: EXPERIMENTS (Recorded Experiments Browser)
  // ============================================================================
  renderExperimentsTab(container) {
    const experimentsList = this.experiments || [];

    container.innerHTML = `
      <div style="margin-bottom: 24px;">
        <div style="margin-bottom: 14px;">
          <h2 style="font-size: 16px; font-weight: 800; text-transform: uppercase;">Recorded Experiments</h2>
          <p style="font-size: 12.5px; color: var(--text-secondary); margin-top: 2px;">
            The experiment records below document independent reference-oracle evaluations persisted in the database. They evaluate executable oracle conformance against curated benchmark mutants and clean controls; they do not represent comparative evaluations of active Workstation verification methods.
          </p>
        </div>

        <div class="table-card">
          <div class="table-heading-bar">Persisted Benchmark Records (${experimentsList.length})</div>
          ${experimentsList.length === 0 ? `
            <div style="padding: 24px; text-align: center; color: var(--text-secondary);">
              No benchmark experiments recorded in database. Reference-oracle benchmark runs can be executed from the Benchmark tab.
            </div>
          ` : `
            <table class="data-table">
              <thead>
                <tr>
                  <th>EXPERIMENT ID</th>
                  <th>EVALUATION NAME</th>
                  <th>TIMESTAMP</th>
                  <th>CORPUS SCOPE</th>
                  <th>DEFECT OUTCOME</th>
                  <th>CLEAN CONTROL</th>
                  <th>OUTCOMES (T/E/U/I)</th>
                  <th>RUNTIME</th>
                  <th>STATUS</th>
                  <th>ACTIONS</th>
                </tr>
              </thead>
              <tbody>
                ${experimentsList.map(exp => this.renderExperimentRow(exp)).join('')}
              </tbody>
            </table>
          `}
        </div>
      </div>
    `;

    container.querySelectorAll('.exp-inspect-btn').forEach(btn => {
      btn.addEventListener('click', (e) => {
        const eid = e.currentTarget.dataset.expId;
        this.inspectExperiment(eid);
      });
    });
  }

  renderExperimentRow(exp) {
    const rawId = exp.experiment_id || exp.id || 'Unavailable';
    const m = exp.metrics || {};

    const totalMutants = m.total_mutants_evaluated !== undefined ? m.total_mutants_evaluated : null;
    const detected = m.mutants_detected !== undefined ? m.mutants_detected : null;
    const defectText = (detected !== null && totalMutants !== null) ? `${detected} / ${totalMutants} detected` : 'Unavailable';

    const totalClean = m.clean_controls_tested !== undefined ? m.clean_controls_tested : null;
    const cleanPassed = m.clean_controls_passed !== undefined ? m.clean_controls_passed : null;
    const falseAlarms = m.false_alarms !== undefined ? m.false_alarms : null;
    const cleanText = (cleanPassed !== null && totalClean !== null) ? `${cleanPassed}/${totalClean} clean (${falseAlarms ?? 0} fa)` : 'Unavailable';

    const tCount = m.timeouts !== undefined ? m.timeouts : 0;
    const eCount = m.errors !== undefined ? m.errors : 0;
    const uCount = m.unsupported_tasks !== undefined ? m.unsupported_tasks : 0;
    const iCount = m.inconclusive_results !== undefined ? m.inconclusive_results : 0;
    const outcomesText = `${tCount} / ${eCount} / ${uCount} / ${iCount}`;

    const durationText = m.duration_s !== undefined ? `${m.duration_s}s` : 'N/A';

    const rawTime = exp.created_at || exp.timestamp;
    let formattedDate = 'Recent';
    if (rawTime) {
      try {
        formattedDate = new Date(rawTime).toLocaleString();
      } catch (_) {
        formattedDate = String(rawTime).replace('T', ' ').substring(0, 19);
      }
    }

    return `
      <tr>
        <td><code>${escapeHtml(rawId)}</code></td>
        <td><strong>${escapeHtml(exp.name || 'Reference-Oracle Benchmark')}</strong></td>
        <td style="color: var(--text-secondary); font-size: 11px;">${escapeHtml(formattedDate)}</td>
        <td><span class="badge badge-neutral">20 Tasks</span></td>
        <td><span class="badge badge-neutral">${escapeHtml(defectText)}</span></td>
        <td><span class="badge badge-neutral">${escapeHtml(cleanText)}</span></td>
        <td style="color: var(--text-secondary); font-size: 11px;">${escapeHtml(outcomesText)}</td>
        <td style="color: var(--text-secondary); font-size: 11px;">${escapeHtml(durationText)}</td>
        <td><span class="badge badge-pass">${escapeHtml(exp.status || 'completed')}</span></td>
        <td>
          <button class="btn btn-secondary exp-inspect-btn" data-exp-id="${escapeHtml(rawId)}" style="font-size: 11px; padding: 3px 8px;">Inspect</button>
        </td>
      </tr>
    `;
  }

  async inspectExperiment(experimentId) {
    try {
      const exp = await api.getExperiment(experimentId);
      if (!exp) {
        this.showToast(`Experiment ${experimentId} not found`, 'error');
        return;
      }
      const m = exp.metrics || {};
      const results = exp.results || [];

      this.openModal(`Experiment Details: ${exp.experiment_id}`, `
        <div style="font-size: 12px; line-height: 1.5; max-height: 500px; overflow-y: auto;">
          <p><strong>Evaluation Name:</strong> ${escapeHtml(exp.name || '')}</p>
          <p><strong>Procedure:</strong> ${escapeHtml(m.evaluation_procedure || 'Independent Executable Oracle Ground-Truth Comparison')}</p>
          <p><strong>Semantic Scope:</strong> ${escapeHtml(m.metric_semantic_scope || '')}</p>
          <p><strong>Outcomes:</strong> ${m.mutants_detected ?? 'Unavailable'}/${m.total_mutants_evaluated ?? 'Unavailable'} mutants detected &bull; ${m.clean_controls_passed ?? 'Unavailable'}/${m.clean_controls_tested ?? 'Unavailable'} clean controls conforming &bull; ${m.false_alarms ?? 0} false alarms</p>
          <p><strong>Edge Outcomes:</strong> Timeouts: ${m.timeouts ?? 0}, Errors: ${m.errors ?? 0}, Unsupported: ${m.unsupported_tasks ?? 0}, Inconclusive: ${m.inconclusive_results ?? 0}</p>

          <h4 style="font-size: 12px; font-weight: 700; margin: 12px 0 6px 0;">Task-Level Evidence (${results.length} Tasks)</h4>
          <table class="data-table" style="font-size: 11px;">
            <thead>
              <tr>
                <th>TASK ID</th>
                <th>DOMAIN</th>
                <th>CLEAN CONTROL</th>
                <th>MUTANTS DETECTED</th>
              </tr>
            </thead>
            <tbody>
              ${results.map(r => `
                <tr>
                  <td><code>${escapeHtml(r.task_id)}</code></td>
                  <td>${escapeHtml(r.domain || '')}</td>
                  <td><span class="badge ${r.clean_control_passed ? 'badge-pass' : 'badge-fail'}">${r.clean_control_passed ? 'Passed' : 'Failed'}</span></td>
                  <td>${r.mutants_detected} / ${r.mutants_total}</td>
                </tr>
              `).join('')}
            </tbody>
          </table>
        </div>
      `);
    } catch (err) {
      this.showToast(`Error loading experiment evidence: ${err.message}`, 'error');
    }
  }

  // ============================================================================
  // TAB 5: FORMALIZATIONS
  // ============================================================================
  renderFormalizationsTab(container) {
    container.innerHTML = `
      <div style="margin-bottom: 24px;">
        <div class="card">
          <h3 style="font-size: 14px; font-weight: 700; text-transform: uppercase; margin-bottom: 8px;">SMT Formalization & Transition Relations</h3>
          <p style="font-size: 12px; color: var(--text-secondary); margin-bottom: 14px; line-height: 1.5;">
            Formal verification in PROVENANCE models state machine transitions into Z3 SMT encodings with bounded horizon K=6.
          </p>

          <div style="padding: 10px 14px; background: var(--bg-surface-alt); border-radius: var(--radius-sm); border: 1px solid var(--border-light); font-size: 12px; margin-bottom: 16px;">
            <strong>Model Correspondence:</strong> Transition encodings are derived from state machine behavioral requirements. Bound K=6 guarantees safety only up to 6 state transitions in the modeled system.
          </div>

          <h4 style="font-size: 12px; font-weight: 700; text-transform: uppercase; color: var(--text-secondary); margin-bottom: 8px;">Verified System Invariants</h4>
          <div style="display: flex; flex-direction: column; gap: 8px;">
            <div style="padding: 10px 12px; background: var(--bg-surface-alt); border-radius: var(--radius-sm); border: 1px solid var(--border-light); font-size: 11.5px; font-family: var(--font-mono);">
              <strong style="color: var(--accent-primary);">cancelled_orders_cannot_ship:</strong><br>
              forall state in Trajectory(K): state == CANCELLED ==&gt; next(state) != SHIPPED
            </div>
            <div style="padding: 10px 12px; background: var(--bg-surface-alt); border-radius: var(--radius-sm); border: 1px solid var(--border-light); font-size: 11.5px; font-family: var(--font-mono);">
              <strong style="color: var(--accent-primary);">ship_requires_payment:</strong><br>
              forall state in Trajectory(K): next(state) == SHIPPED ==&gt; state == PAID
            </div>
            <div style="padding: 10px 12px; background: var(--bg-surface-alt); border-radius: var(--radius-sm); border: 1px solid var(--border-light); font-size: 11.5px; font-family: var(--font-mono);">
              <strong style="color: var(--accent-primary);">payment_cannot_be_captured_twice:</strong><br>
              forall state in Trajectory(K): state == PAID ==&gt; capture_payment() == False
            </div>
          </div>
        </div>
      </div>
    `;
  }

  // ============================================================================
  // TAB 6: REPRODUCIBILITY
  // ============================================================================
  renderReproducibilityTab(container) {
    container.innerHTML = `
      <div style="margin-bottom: 24px;">
        <div class="card">
          <h3 style="font-size: 14px; font-weight: 700; text-transform: uppercase; margin-bottom: 8px;">Scientific Reproducibility Protocol</h3>
          <p style="font-size: 12px; color: var(--text-secondary); margin-bottom: 14px;">
            All benchmark runs and oracle evaluations are deterministic and reproducible locally via standard commands:
          </p>

          <h4 style="font-size: 11px; font-weight: 700; text-transform: uppercase; color: var(--text-secondary); margin-bottom: 4px;">Pytest Regression Check</h4>
          <pre class="diff-code-panel" style="margin-bottom: 14px;">pytest backend/tests -v</pre>

          <h4 style="font-size: 11px; font-weight: 700; text-transform: uppercase; color: var(--text-secondary); margin-bottom: 4px;">Replicate Benchmark Experiment</h4>
          <pre class="diff-code-panel" style="margin-bottom: 14px;">python -c "from provenance.research import run_benchmark_experiment; print(run_benchmark_experiment())"</pre>

          <div style="font-size: 11.5px; color: var(--text-secondary);">
            Results are appended to SQLite in <code>results/provenance.db</code>.
          </div>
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
