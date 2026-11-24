import { api } from '../api.js';

export class HomeView {
  constructor(container, navigateTo) {
    this.container = container;
    this.navigateTo = navigateTo;
  }

  render() {
    this.container.innerHTML = `
      <div class="landing-page" id="landing-page-root">
        <!-- 1. Top Horizontal Navigation Header -->
        <header class="landing-header" role="banner">
          <div class="landing-brand">
            <a href="#home" style="display: flex; align-items: center; text-decoration: none;" aria-label="PROVENANCE Home">
              <img src="assets/branding/logo_lockup.svg" alt="PROVENANCE Verification Platform" style="height: 32px; width: auto; max-width: 240px; display: block;" />
            </a>
          </div>
          <nav class="landing-nav" aria-label="Primary Navigation">
            <a href="#workstation" class="landing-nav-link">Workstation</a>
            <a href="#projects" class="landing-nav-link">Projects</a>
            <a href="#research-lab" class="landing-nav-link">Research Lab</a>
            <a href="#docs" class="landing-nav-link">Documentation</a>
            <a href="#history" class="landing-nav-link">History</a>
          </nav>
          <div class="landing-header-actions">
            <a href="#start-verifying" class="btn btn-secondary" style="font-size: 12.5px; padding: 7px 14px;">Import Project</a>
            <a href="#workstation" class="btn btn-primary" style="font-size: 12.5px; padding: 7px 16px;">Open Workstation</a>
          </div>
        </header>

        <!-- 2. Hero Section -->
        <section class="landing-hero" aria-labelledby="hero-title">
          <div class="hero-badge-tag">Evidence, not opinions</div>
          <h1 class="hero-headline" id="hero-title">
            Verify what AI builds. Trust what you ship.
          </h1>
          <p class="hero-subheading">
            PROVENANCE checks AI-written Python against a written spec. It runs the project's tests, searches for
            failing inputs with Hypothesis, and model-checks state machines with Z3 up to a fixed depth. When something
            is wrong you get the input that breaks it. When a check cannot run, it says so instead of passing.
          </p>
          <div class="hero-cta-group">
            <a href="#workstation" class="btn btn-primary hero-btn-main" id="home-hero-start-btn">Open Workstation</a>
            <a href="#research-lab?tab=method-comparison" class="btn btn-secondary hero-btn-sub" id="home-hero-research-btn">See the benchmark</a>
          </div>
          <div class="hero-secondary-links" style="margin-top: 18px; font-size: 12px; color: var(--text-muted); display: flex; justify-content: center; gap: 16px;">
            <span><a href="#start-verifying" style="color: var(--accent-primary); text-decoration: none; font-weight: 600;">&rarr; Upload a project (.zip)</a></span>
            <span>&bull;</span>
            <span><a href="#docs" style="color: var(--text-secondary); text-decoration: none;">How it works</a></span>
          </div>
        </section>

        <!-- 3. Measured results (filled from /api/research/method-benchmark) -->
        <section class="landing-features" aria-label="Benchmark results" id="home-stats">
          <div class="feature-card"><div class="feature-desc">Loading benchmark results...</div></div>
        </section>

        <!-- 4. How it works -->
        <section class="landing-architecture card" aria-labelledby="architecture-heading">
          <div class="landing-section-header">
            <div class="landing-section-intro">
              <div class="section-tag">HOW IT WORKS</div>
              <h2 class="section-title" id="architecture-heading">
                Three independent checks, one honest verdict
              </h2>
              <p class="section-desc">
                The spec lives in <code>provenance.yaml</code>, separate from the code under test. Each method runs in its
                own subprocess with a timeout and a scrubbed environment. A run only passes when every requested method
                passes; inconclusive or unsupported results are reported as such.
              </p>
            </div>
            <div class="landing-section-actions">
              <a href="#workstation" class="btn btn-primary" style="font-size: 12.5px; padding: 8px 18px;">Open Workstation</a>
              <a href="#projects" class="btn btn-secondary" style="font-size: 12.5px; padding: 8px 18px;">Browse Projects</a>
              <a href="#history" class="btn btn-secondary" style="font-size: 12.5px; padding: 8px 18px;">Run History</a>
            </div>
          </div>

          <div class="workflow-pillars-grid">
            <div class="workflow-pillar-card">
              <div class="pillar-tag">T1 &bull; UNIT TESTS</div>
              <div class="pillar-title">Your tests, run in isolation</div>
              <p class="pillar-desc">
                Runs the project's pytest suite against the chosen candidate version and reports each failing test.
                A crash or a suite with no tests is never counted as a pass.
              </p>
              <div class="pillar-footer">Covers only the cases someone wrote down</div>
            </div>

            <div class="workflow-pillar-card">
              <div class="pillar-tag">T2 &bull; PROPERTY TESTING</div>
              <div class="pillar-title">Hypothesis searches for a failing input</div>
              <p class="pillar-desc">
                Properties from the spec are checked on hundreds of generated inputs. A failure is shrunk to the
                smallest input that still breaks the code, so you can paste it straight into a test.
              </p>
              <div class="pillar-footer">Random search can miss rare inputs</div>
            </div>

            <div class="workflow-pillar-card">
              <div class="pillar-tag">T3-G &bull; BOUNDED Z3</div>
              <div class="pillar-title">Model checking for state machines</div>
              <p class="pillar-desc">
                A hand-written transition model is checked with Z3 for every event sequence up to 6 steps. SAT gives a
                concrete trace; UNSAT is a proof for that model and depth only.
              </p>
              <div class="pillar-footer">Needs a model per project, not the source itself</div>
            </div>
          </div>
        </section>

        <!-- 5. Bottom Call to Action Section -->
        <section class="landing-cta-banner card" aria-label="Get Started">
          <div class="cta-banner-content">
            <div class="section-tag" style="color: var(--accent-primary);">TRY IT</div>
            <h2 style="font-size: 22px; font-weight: 800; color: var(--text-primary); margin: 6px 0 10px 0;">
              Run the order-service demo in under a minute
            </h2>
            <p style="font-size: 13.5px; color: var(--text-secondary); max-width: 640px; margin: 0 auto 20px auto; line-height: 1.6;">
              Version 1 ships cancelled orders and captures payments twice. Run all three methods, read the
              counterexamples, then verify the corrected Version 2.
            </p>
            <div style="display: flex; gap: 12px; justify-content: center; flex-wrap: wrap;">
              <a href="#workstation" class="btn btn-primary" style="padding: 10px 24px; font-weight: 700; font-size: 13.5px;">Open the demo</a>
              <a href="#start-verifying" class="btn btn-secondary" style="padding: 10px 20px; font-weight: 600; font-size: 13.5px;">Upload your own project</a>
            </div>
          </div>
        </section>

        <!-- 6. Public Footer -->
        <footer class="landing-footer" role="contentinfo">
          <div class="landing-footer-inner">
            <div class="footer-left">
              <strong>PROVENANCE</strong> &bull; Evidence-based verification for AI-written Python
            </div>
            <div class="footer-right">
              <a href="#workstation">Workstation</a>
              <a href="#projects">Projects</a>
              <a href="#start-verifying">Upload</a>
              <a href="#research-lab">Research Lab</a>
              <a href="#history">History</a>
              <a href="#docs">Documentation</a>
            </div>
          </div>
        </footer>
      </div>
    `;

    this.bindEvents();
    this.loadStats();
  }

  bindEvents() {
    this.container.querySelector('#home-hero-start-btn')?.addEventListener('click', (e) => {
      e.preventDefault();
      window.location.hash = '#workstation';
    });
    this.container.querySelector('#home-hero-research-btn')?.addEventListener('click', (e) => {
      e.preventDefault();
      window.location.hash = '#research-lab?tab=method-comparison';
    });
  }

  async loadStats() {
    const target = this.container.querySelector('#home-stats');
    if (!target) return;
    let data;
    try {
      data = await api.getMethodBenchmark();
    } catch {
      target.remove();
      return;
    }
    if (!data.available) {
      target.remove();
      return;
    }
    const m = data.metrics;
    const card = (value, title, desc) => `
      <a href="#research-lab?tab=method-comparison" class="feature-card feature-card-link" style="text-decoration: none; color: inherit; display: block;">
        <div style="font-size: 30px; font-weight: 800; color: var(--accent-primary); line-height: 1.1;">${value}</div>
        <h3 class="feature-title" style="margin-top: 8px;">${title}</h3>
        <p class="feature-desc">${desc}</p>
      </a>`;
    const llmAlarms = m.llm && m.llm.available ? `${m.llm.false_alarms}/${m.llm.clean_total}` : 'n/a';
    const genAlarms = m.llm_tests && m.llm_tests.available ? `${m.llm_tests.false_alarms}/${m.llm_tests.clean_total}` : 'n/a';
    target.innerHTML = [
      card(`${m.provenance.detected}/${m.provenance.buggy_total}`, 'Bugs caught by T1 + T2',
        `Seeded bugs across ${data.task_count} tasks, each flagged with the input that breaks it.`),
      card(`${m.provenance.false_alarms}/${m.provenance.clean_total}`, 'False alarms on correct code',
        `Unit tests written by an LLM from the spec raised ${genAlarms}; an LLM judging the code raised ${llmAlarms}.`),
      card(`${m.examples.detected}/${m.examples.buggy_total}`, 'Caught by spec examples alone',
        'What plain example-based unit tests found on the same cases.'),
      card(`${m.provenance.median_wall_s.toFixed(1)} s`, 'Median time per case',
        'Both checks in the sandbox, including Python start-up.'),
    ].join('');
  }
}
