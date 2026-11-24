export class DocsView {
  constructor(container) {
    this.container = container;
    this.selectedDoc = 'system-architecture';
  }

  async render() {
    this.container.innerHTML = `
      <div class="page-top-bar">
        <div class="page-title-group">
          <h1 class="page-heading">DOCUMENTATION</h1>
          <span class="page-subheading">Technical specifications, verification methodology, and platform architecture</span>
        </div>
      </div>

      <div style="display: grid; grid-template-columns: 240px 1fr; gap: 20px; align-items: start;">
        <!-- Left Nav -->
        <div class="card" style="padding: 12px;">
          <div style="font-size: 11px; font-weight: 700; text-transform: uppercase; color: var(--text-secondary); margin-bottom: 8px; padding-left: 8px;">Documentation Sections</div>
          <ul style="list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 4px;">
            <li><button class="nav-link active doc-nav-btn" data-doc="system-architecture" style="width: 100%; border: none; background: transparent; text-align: left; cursor: pointer;">System Architecture</button></li>
            <li><button class="nav-link doc-nav-btn" data-doc="verification-methods" style="width: 100%; border: none; background: transparent; text-align: left; cursor: pointer;">Verification Methods</button></li>
            <li><button class="nav-link doc-nav-btn" data-doc="research-semantics" style="width: 100%; border: none; background: transparent; text-align: left; cursor: pointer;">Research & Metric Semantics</button></li>
            <li><button class="nav-link doc-nav-btn" data-doc="security-sandbox" style="width: 100%; border: none; background: transparent; text-align: left; cursor: pointer;">Security & Process Isolation</button></li>
            <li><button class="nav-link doc-nav-btn" data-doc="versioning-governance" style="width: 100%; border: none; background: transparent; text-align: left; cursor: pointer;">Candidate Versioning & Fixes</button></li>
            <li><button class="nav-link doc-nav-btn" data-doc="api-contracts" style="width: 100%; border: none; background: transparent; text-align: left; cursor: pointer;">REST API Contracts</button></li>
          </ul>
        </div>

        <!-- Right Content Area -->
        <div class="card" id="doc-viewer" style="padding: 24px;">
          <!-- Dynamically filled -->
        </div>
      </div>
    `;

    this.bindEvents();
    this.renderDoc();
  }

  bindEvents() {
    this.container.querySelectorAll('.doc-nav-btn').forEach(btn => {
      btn.addEventListener('click', (e) => {
        this.selectedDoc = e.currentTarget.dataset.doc;
        this.container.querySelectorAll('.doc-nav-btn').forEach(b => b.classList.remove('active'));
        e.currentTarget.classList.add('active');
        this.renderDoc();
      });
    });
  }

  renderDoc() {
    const viewer = this.container.querySelector('#doc-viewer');
    if (!viewer) return;

    const docs = {
      'system-architecture': `
        <h2 style="font-size: 16px; font-weight: 800; text-transform: uppercase; margin-bottom: 8px;">System Architecture & Verification Guarantees</h2>
        <div style="padding: 10px 14px; background: var(--bg-surface-alt); border-radius: var(--radius-sm); border: 1px solid var(--border-light); margin-bottom: 14px; font-size: 12.5px;">
          <strong>Core Principle:</strong> "AI may help formulate what software should do. Independent verification determines whether the implementation satisfies those requirements within the declared verification scope."
        </div>
        <p style="font-size: 12.5px; color: var(--text-secondary); margin-bottom: 12px; line-height: 1.6;">
          PROVENANCE is structured around clear architectural boundaries:
        </p>
        <ul style="margin-left: 20px; font-size: 12.5px; line-height: 1.6;">
          <li><strong>API Gateway (FastAPI):</strong> Single point of entry exposing product, verification, and research endpoints.</li>
          <li><strong>Security Sandbox:</strong> Execution isolation engine ensuring candidate execution is bound to dedicated temporary directories with strict timeouts and path traversal guards.</li>
          <li><strong>Verification Dispatcher:</strong> Orchestrates genuine test runners across the active methods.</li>
          <li><strong>SQLite Storage:</strong> Immutable, append-only history of verification runs and benchmark experiments.</li>
        </ul>
      `,
      'verification-methods': `
        <h2 style="font-size: 16px; font-weight: 800; text-transform: uppercase; margin-bottom: 8px;">Active Verification Methods</h2>
        <p style="font-size: 12.5px; color: var(--text-secondary); margin-bottom: 14px;">
          PROVENANCE recognizes four active verification methods in the Workstation:
        </p>
        <div style="display: flex; flex-direction: column; gap: 10px;">
          <div style="padding: 10px 12px; background: var(--bg-surface-alt); border-radius: var(--radius-sm); border: 1px solid var(--border-light); font-size: 12px;">
            <strong style="color: var(--accent-primary);">T1 — Conventional Testing:</strong> Runs concrete unit and regression test suites using isolated pytest execution.
          </div>
          <div style="padding: 10px 12px; background: var(--bg-surface-alt); border-radius: var(--radius-sm); border: 1px solid var(--border-light); font-size: 12px;">
            <strong style="color: var(--accent-primary);">T2 — Property-Based Testing:</strong> Executes Hypothesis harnesses across randomized input spaces, shrinking counterexamples to minimal reproducing inputs.
          </div>
          <div style="padding: 10px 12px; background: var(--bg-surface-alt); border-radius: var(--radius-sm); border: 1px solid var(--border-light); font-size: 12px;">
            <strong style="color: var(--accent-primary);">T3-G — Bounded SMT Verification:</strong> Encodes candidate transition relations into Z3 SMT formulas, proving invariant satisfaction up to bound $K=6$.
          </div>
          <div style="padding: 10px 12px; background: var(--bg-surface-alt); border-radius: var(--radius-sm); border: 1px solid var(--border-light); font-size: 12px;">
            <strong style="color: var(--accent-primary);">T3-L — LLM-Assisted Formalization:</strong> Validates contract invariant syntax offline and proposes formal specifications when live LLM provider is available.
          </div>
        </div>
      `,
      'research-semantics': `
        <h2 style="font-size: 16px; font-weight: 800; text-transform: uppercase; margin-bottom: 8px;">Research Metric Semantics & Dual-Track Separation</h2>
        <div style="padding: 10px 14px; background: var(--bg-surface-alt); border-radius: var(--radius-sm); border: 1px solid var(--border-light); margin-bottom: 14px; font-size: 12.5px;">
          <strong>Metric Separation:</strong> Benchmark results produced by the Independent Reference Oracle are segregated from active Workstation verification methods.
        </div>
        <p style="font-size: 12.5px; color: var(--text-secondary); margin-bottom: 12px; line-height: 1.6;">
          Key metric definitions and interpretation:
        </p>
        <ul style="margin-left: 20px; font-size: 12.5px; line-height: 1.6;">
          <li><strong>Oracle Mutant Detection:</strong> Measures whether the executable reference oracle detects seeded semantic faults across the 20 benchmark tasks in that run (with explicit numerator and denominator, e.g., 80 of 80 detected in a specific benchmark run).</li>
          <li><strong>Clean-Control Conformance:</strong> Evaluates clean-control false-alarm rate against the 20 curated reference implementations in a benchmark run. A zero false-alarm observation on this sample does not establish zero risk on arbitrary external code.</li>
          <li><strong>Wilson 95% Confidence Interval:</strong> Quantifies binomial sampling uncertainty for that specific finite sample; it does not correct for benchmark representativeness or extrapolate to uncurated external software.</li>
        </ul>
      `,
      'security-sandbox': `
        <h2 style="font-size: 16px; font-weight: 800; text-transform: uppercase; margin-bottom: 8px;">Security Sandbox & Process Isolation</h2>
        <p style="font-size: 12.5px; color: var(--text-secondary); margin-bottom: 12px; line-height: 1.6;">
          Code verification executes in an isolated environment designed to prevent state corruption:
        </p>
        <ul style="margin-left: 20px; font-size: 12.5px; line-height: 1.6;">
          <li><strong>Dedicated Subprocess:</strong> Each execution runs in a distinct Python subprocess.</li>
          <li><strong>Execution Timeout:</strong> Hard timeout cap (60 seconds) prevents denial of service from infinite loops.</li>
          <li><strong>Environment Sanitization:</strong> Environment variables are cleansed to remove sensitive API tokens from subprocess child environments.</li>
          <li><strong>Path Traversal Guards:</strong> All file reads are strictly validated against project root boundaries.</li>
        </ul>
      `,
      'versioning-governance': `
        <h2 style="font-size: 16px; font-weight: 800; text-transform: uppercase; margin-bottom: 8px;">Candidate Versioning & Fix Governance</h2>
        <div style="padding: 10px 14px; background: var(--bg-surface-alt); border-radius: var(--radius-sm); border: 1px solid var(--border-light); margin-bottom: 14px; font-size: 12.5px;">
          <strong>Candidate Immutability:</strong> Original candidate source files are strictly immutable. Verification runs never overwrite existing code.
        </div>
        <p style="font-size: 12.5px; color: var(--text-secondary); margin-bottom: 12px; line-height: 1.6;">
          The Generate Fix workflow requires:
        </p>
        <ol style="margin-left: 20px; font-size: 12.5px; line-height: 1.6;">
          <li>Proposed candidate patches are presented as an inspectable unified diff.</li>
          <li>Patches are explicitly labeled <code>NOT YET VERIFIED</code>.</li>
          <li>Accepting a patch creates Candidate V2.</li>
          <li>Candidate V2 must undergo the full verification pipeline before being reported as clean.</li>
        </ol>
      `,
      'api-contracts': `
        <h2 style="font-size: 16px; font-weight: 800; text-transform: uppercase; margin-bottom: 8px;">REST API Contracts</h2>
        <pre class="diff-code-panel" style="max-height: 380px;">GET  /api/health                     - Health check and platform version
GET  /api/config                     - Active methods, env, and provider status
GET  /api/product/projects           - List all registered demo/custom projects
GET  /api/product/projects/{id}      - Retrieve project details and contracts
GET  /api/product/projects/{id}/files/{path} - Read project source safely
GET  /api/product/projects/{id}/repair       - Generate unified diff for proposed repair
POST /api/verify                     - Dispatch active verification suite
GET  /api/runs                       - Retrieve persisted verification history
GET  /api/runs/{id}                  - Retrieve individual run results
GET  /api/research/stats             - Benchmark corpus statistics
GET  /api/research/tasks             - List all 20 benchmark tasks
POST /api/research/evaluate          - Evaluate candidate against Oracle
POST /api/research/experiments/run   - Run full 80-mutant benchmark experiment
GET  /api/research/experiments       - List historical benchmark experiments</pre>
      `
    };

    viewer.innerHTML = docs[this.selectedDoc] || '<p>Document not found.</p>';
  }
}

export { DocsView as DocumentationView };
