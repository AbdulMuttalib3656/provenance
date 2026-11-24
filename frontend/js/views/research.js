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
  // TAB 2: METHOD COMPARISON (Rigorous Epistemic Framing, No Hardcoded Stats)
  // ============================================================================
  renderMethodComparisonTab(container) {
    container.innerHTML = `
      <div style="margin-bottom: 24px;">
        <div class="page-title-group" style="margin-bottom: 8px;">
          <h2 style="font-size: 16px; font-weight: 800; text-transform: uppercase;">Active Verification Method Comparison</h2>
          <p style="font-size: 13px; color: var(--text-secondary); line-height: 1.5;">
            Verification Method Breakdown: Theoretical foundations, evaluation criteria, and comparative empirical status across verification methods.
          </p>
        </div>

        <!-- Epistemic Grounding & Population Integrity Notice -->
        <div style="font-size: 12px; color: var(--text-secondary); padding: 14px 16px; background: var(--bg-surface-alt); border-radius: var(--radius-sm); border: 1px solid var(--border-light); line-height: 1.6; margin-bottom: 18px;">
          <strong style="color: var(--text-primary);">Fault-Detection Rate Definition:</strong><br>
          <code>Fault-Detection Rate = Correctly Detected Eligible Faulty Candidates / Eligible Faulty Candidates Evaluated</code><br>
          <span style="display: block; margin-top: 6px;">
            Methods can only be meaningfully compared when evaluated across the same eligible candidate population under controlled conditions. Conflating disparate populations or demo runs into composite percentages produces misleading claims. Where systematic comparative benchmark data is absent, PROVENANCE reports <em>Insufficient comparable evaluation data</em>.
          </span>
        </div>

        <!-- Method Cards Grid (Zero Hardcoded Statistics) -->
        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 14px; margin-bottom: 20px;">
          <!-- T1 -->
          <div class="card" style="padding: 18px;">
            <div style="font-size: 11px; font-weight: 800; color: var(--accent-primary); letter-spacing: 0.8px;">T1 &bull; CONVENTIONAL TESTING</div>
            <div style="font-size: 14px; font-weight: 700; color: var(--text-primary); margin: 4px 0 8px 0;">Deterministic Unit & Boundary Execution</div>
            <p style="font-size: 12px; color: var(--text-secondary); line-height: 1.5; margin-bottom: 12px;">
              Directly executes candidate test suites via subprocess pytest runner. Detects deterministic invariant regressions and assertion violations within configured fixtures.
            </p>
            <div style="font-size: 11.5px; background: var(--bg-surface-subtle); padding: 10px 12px; border-radius: var(--radius-sm); border: 1px solid var(--border-light); margin-bottom: 10px;">
              <div style="font-weight: 700; color: var(--text-secondary); margin-bottom: 4px;">Comparative Benchmark Status:</div>
              <span class="badge badge-neutral" style="font-size: 11px;">Insufficient comparable evaluation data</span>
              <div style="font-size: 11px; color: var(--text-muted); margin-top: 6px; line-height: 1.4;">
                A standardized batch evaluation of T1 across the 80 benchmark mutants has not been recorded. T1 results are recorded for individual Workstation demonstration fixtures, which do not constitute a cross-corpus comparative benchmark.
              </div>
            </div>
            <div style="font-size: 11px; color: var(--text-muted); line-height: 1.4;">
              <strong>Limitations:</strong> Evaluates only explicitly coded test assertions within declared fixtures; unasserted execution paths remain unverified.
            </div>
          </div>

          <!-- T2 -->
          <div class="card" style="padding: 18px;">
            <div style="font-size: 11px; font-weight: 800; color: var(--accent-primary); letter-spacing: 0.8px;">T2 &bull; PROPERTY-BASED TESTING</div>
            <div style="font-size: 14px; font-weight: 700; color: var(--text-primary); margin: 4px 0 8px 0;">Hypothesis State-Machine Exploration</div>
            <p style="font-size: 12px; color: var(--text-secondary); line-height: 1.5; margin-bottom: 12px;">
              Executes property-based search across randomized command sequences with automated shrinking, isolating minimal reproducing counterexamples.
            </p>
            <div style="font-size: 11.5px; background: var(--bg-surface-subtle); padding: 10px 12px; border-radius: var(--radius-sm); border: 1px solid var(--border-light); margin-bottom: 10px;">
              <div style="font-weight: 700; color: var(--text-secondary); margin-bottom: 4px;">Comparative Benchmark Status:</div>
              <span class="badge badge-neutral" style="font-size: 11px;">Insufficient comparable evaluation data</span>
              <div style="font-size: 11px; color: var(--text-muted); margin-top: 6px; line-height: 1.4;">
                Systematic Hypothesis exploration has not been batch-executed across the benchmark mutant suite with recorded iteration budgets and state-space coverage logs.
              </div>
            </div>
            <div style="font-size: 11px; color: var(--text-muted); line-height: 1.4;">
              <strong>Limitations:</strong> Stochastic sequence search bounded by iteration budget (default 100 sequences). Finite fuzzing does not guarantee absence of rare edge-case defects.
            </div>
          </div>

          <!-- T3-G -->
          <div class="card" style="padding: 18px;">
            <div style="font-size: 11px; font-weight: 800; color: var(--accent-primary); letter-spacing: 0.8px;">T3-G &bull; SMT BOUNDED PROOF</div>
            <div style="font-size: 14px; font-weight: 700; color: var(--text-primary); margin: 4px 0 8px 0;">Z3 Discrete Transition Model Checking</div>
            <p style="font-size: 12px; color: var(--text-secondary); line-height: 1.5; margin-bottom: 12px;">
              Encodes system transitions into symbolic logic and invokes Z3 solver over discrete horizon K=6. Proves absence of invariant violations within the bounded step horizon.
            </p>
            <div style="font-size: 11.5px; background: var(--bg-surface-subtle); padding: 10px 12px; border-radius: var(--radius-sm); border: 1px solid var(--border-light); margin-bottom: 10px;">
              <div style="font-weight: 700; color: var(--text-secondary); margin-bottom: 4px;">Solver Semantics & Declared Bounds:</div>
              <div style="font-size: 11px; color: var(--text-primary); margin-bottom: 4px;">
                <strong>SAT:</strong> Countermodel isolated &bull; <strong>UNSAT:</strong> Safe within modeled K=6 horizon
              </div>
              <div style="font-size: 11px; color: var(--text-muted); line-height: 1.4;">
                Comparative evaluation across all 20 benchmark tasks is not recorded. Bounded UNSAT proves absence of violations only for the modeled transition relation; it does not prove unbounded code correctness without formal source correspondence proofs.
              </div>
            </div>
            <div style="font-size: 11px; color: var(--text-muted); line-height: 1.4;">
              <strong>Epistemic Boundary:</strong> UNSAT model proof is strictly bounded by K=6 horizon and modeled abstractions.
            </div>
          </div>

          <!-- T3-L -->
          <div class="card" style="padding: 18px;">
            <div style="font-size: 11px; font-weight: 800; color: var(--accent-primary); letter-spacing: 0.8px;">T3-L &bull; LLM FORMALIZATION</div>
            <div style="font-size: 14px; font-weight: 700; color: var(--text-primary); margin: 4px 0 8px 0;">LLM-Assisted Contract Synthesis</div>
            <p style="font-size: 12px; color: var(--text-secondary); line-height: 1.5; margin-bottom: 12px;">
              Synthesizes formal candidate invariants and specification repair suggestions using language models. Marked as heuristic and configuration-dependent.
            </p>
            <div style="font-size: 11.5px; background: var(--bg-surface-subtle); padding: 10px 12px; border-radius: var(--radius-sm); border: 1px solid var(--border-light); margin-bottom: 10px;">
              <div style="font-weight: 700; color: var(--text-secondary); margin-bottom: 4px;">Workflow Status:</div>
              <span class="badge badge-warn" style="font-size: 11px;">Heuristic Specification Synthesis</span>
              <div style="font-size: 11px; color: var(--text-muted); margin-top: 6px; line-height: 1.4;">
                T3-L is an invariant generator, NOT an independent proof engine. Generated specifications require automated Z3 solver verification or human review before adoption.
              </div>
            </div>
            <div style="font-size: 11px; color: var(--text-muted); line-height: 1.4;">
              <strong>Limitations:</strong> Unverified proposals can hallucinate constraints; no independent statistical proof claim exists.
            </div>
          </div>
        </div>

        <!-- Comparative Method Matrix (Zero Hardcoded Statistics) -->
        <div class="table-card" style="margin-bottom: 20px;">
          <div class="table-heading-bar">Empirical Method Comparison Matrix</div>
          <table class="data-table">
            <thead>
              <tr>
                <th style="width: 12%;">METHOD</th>
                <th style="width: 20%;">THEORETICAL FOUNDATION</th>
                <th style="width: 22%;">COMPARATIVE BENCHMARK STATUS</th>
                <th style="width: 22%;">EVALUATION SCOPE & SOLVER SEMANTICS</th>
                <th style="width: 24%;">MISSING COMPARATIVE EVIDENCE</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td><strong>T1</strong></td>
                <td>Subprocess Pytest Runner</td>
                <td><span class="badge badge-neutral">Insufficient comparable evaluation data</span></td>
                <td>Deterministic boundary assertions within fixed fixtures.</td>
                <td>Requires standardized batch execution of test suites across the 80 benchmark mutants.</td>
              </tr>
              <tr>
                <td><strong>T2</strong></td>
                <td>Hypothesis State Exploration</td>
                <td><span class="badge badge-neutral">Insufficient comparable evaluation data</span></td>
                <td>Stochastic sequence exploration bounded by iteration budget.</td>
                <td>Requires systematic property-based search across all benchmark mutant suites.</td>
              </tr>
              <tr>
                <td><strong>T3-G</strong></td>
                <td>Z3 SMT Solver (Bounded)</td>
                <td><span class="badge badge-neutral">Insufficient comparable evaluation data</span></td>
                <td>Exhaustive within K=6 horizon; SAT isolates countermodel, UNSAT proves bounded model safety.</td>
                <td>Requires formal state-transition encodings for all benchmark tasks with source-level correspondence proofs.</td>
              </tr>
              <tr>
                <td><strong>T3-L</strong></td>
                <td>External LLM Provider</td>
                <td><span class="badge badge-warn">Heuristic Specification Synthesis</span></td>
                <td>Synthesizes candidate specifications; requires solver or human validation.</td>
                <td>Generative synthesis engine; not an independent verification oracle.</td>
              </tr>
            </tbody>
          </table>
        </div>

        <!-- Workstation Demonstration Note -->
        <div style="font-size: 11.5px; color: var(--text-secondary); padding: 14px 16px; background: var(--bg-surface-alt); border-radius: var(--radius-sm); border: 1px solid var(--border-light); line-height: 1.5;">
          <strong>Note on Workstation Demonstrations:</strong> Individual project verification runs in the Workstation (such as Order Service V1 with 7 detected faults across T1/T2/T3-G and V2 scope-verified) demonstrate engine functionality on specific project fixtures. They do not constitute an empirical cross-method benchmark across an eligible mutant corpus.
        </div>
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
