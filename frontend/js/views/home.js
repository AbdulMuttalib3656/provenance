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
          <div class="hero-badge-tag">Independent AI Software Assurance</div>
          <h1 class="hero-headline" id="hero-title">
            Verify what AI builds. Trust what you ship.
          </h1>
          <p class="hero-subheading">
            PROVENANCE proves that AI-generated software strictly satisfies formal behavioral contracts and security invariants before deployment. Multi-engine verification combines deterministic testing, property fuzzing, and bounded SMT proofs into an integrated, reproducible assurance pipeline.
          </p>
          <div class="hero-cta-group">
            <a href="#workstation" class="btn btn-primary hero-btn-main" id="home-hero-start-btn">Open Workstation</a>
            <a href="#research-lab" class="btn btn-secondary hero-btn-sub" id="home-hero-research-btn">Explore Methodology</a>
          </div>
          <div class="hero-secondary-links" style="margin-top: 18px; font-size: 12px; color: var(--text-muted); display: flex; justify-content: center; gap: 16px;">
            <span><a href="#start-verifying" style="color: var(--accent-primary); text-decoration: none; font-weight: 600;">&rarr; Direct Ingestion Workspace</a></span>
            <span>&bull;</span>
            <span><a href="#docs" style="color: var(--text-secondary); text-decoration: none;">View Architecture Specifications</a></span>
          </div>
        </section>

        <!-- 3. Core Capabilities Grid (Full-Width Responsive 4-Column Grid) -->
        <section class="landing-features" aria-label="Core Verification Capabilities">
          <div class="feature-card">
            <div class="feature-icon-badge">01</div>
            <h3 class="feature-title">Multi-Engine Verification</h3>
            <p class="feature-desc">
              Orchestrates deterministic boundary unit tests (T1), property-based fuzzing (T2), and bounded Z3 SMT formal proofs (T3-G) in an integrated, multi-method pipeline.
            </p>
            <div class="feature-meta">T1 &bull; T2 &bull; T3-G Active Tiers</div>
          </div>

          <div class="feature-card">
            <div class="feature-icon-badge">02</div>
            <h3 class="feature-title">Independent Ground Truth</h3>
            <p class="feature-desc">
              Evaluates candidates against formal system contracts and an independent reference oracle, eliminating self-confirming LLM hallucinations and missed boundary regressions.
            </p>
            <div class="feature-meta">Strict Separation from LLMs</div>
          </div>

          <div class="feature-card">
            <div class="feature-icon-badge">03</div>
            <h3 class="feature-title">Counterexample & Repair</h3>
            <p class="feature-desc">
              Isolates minimal state transition trajectories that violate contracts, generating targeted repair diffs validated by immediate backend re-verification.
            </p>
            <div class="feature-meta">Bounded Proof & Trace Replay</div>
          </div>

          <a href="#research-lab" class="feature-card feature-card-link" style="text-decoration: none; color: inherit; display: block; cursor: pointer;">
            <div class="feature-icon-badge">04</div>
            <h3 class="feature-title">Empirical Research Lab</h3>
            <p class="feature-desc">
              Empirical benchmark evaluating verification methods across defined mutation suites and clean controls, reporting observed detection rates with explicit confidence intervals.
            </p>
            <div class="feature-meta" style="color: var(--accent-primary); font-weight: 600;">Explore Empirical Evidence &rarr;</div>
          </a>
        </section>

        <!-- 4. Verification Architecture & Workflow Section -->
        <section class="landing-architecture card" aria-labelledby="architecture-heading">
          <div class="landing-section-header">
            <div class="landing-section-intro">
              <div class="section-tag">VERIFICATION ARCHITECTURE & WORKFLOW</div>
              <h2 class="section-title" id="architecture-heading">
                Rigorous candidate assurance through independent formal contracts
              </h2>
              <p class="section-desc">
                PROVENANCE evaluates AI-generated software against explicit behavioral contracts rather than self-evaluating LLM prompts. By combining deterministic tests, property-based fuzzing, and SMT bounded solver proofs, defects are intercepted prior to production deployment.
              </p>
            </div>
            <div class="landing-section-actions">
              <a href="#workstation" class="btn btn-primary" style="font-size: 12.5px; padding: 8px 18px;">Open Workstation</a>
              <a href="#projects" class="btn btn-secondary" style="font-size: 12.5px; padding: 8px 18px;">Browse Projects</a>
              <a href="#history" class="btn btn-secondary" style="font-size: 12.5px; padding: 8px 18px;">Audit History</a>
            </div>
          </div>

          <!-- 3-Pillar Verification Flow -->
          <div class="workflow-pillars-grid">
            <div class="workflow-pillar-card">
              <div class="pillar-tag">01 &bull; CONTRACT SPECIFICATION</div>
              <div class="pillar-title">Independent Ground Truth</div>
              <p class="pillar-desc">
                Specification contracts (provenance.yaml) define state machine invariants, monotonic properties, and boundary ranges completely separate from candidate implementation code.
              </p>
              <div class="pillar-footer">Isolated Specification Boundary</div>
            </div>

            <div class="workflow-pillar-card">
              <div class="pillar-tag">02 &bull; MULTI-METHOD DISPATCH</div>
              <div class="pillar-title">Triple-Engine Analysis</div>
              <p class="pillar-desc">
                Subprocess workers execute pytest boundary suites (T1), Hypothesis property exploration with shrinking (T2), and Z3 discrete bounded proofs (T3-G) with strict process isolation.
              </p>
              <div class="pillar-footer">Out-of-Process Worker Isolation</div>
            </div>

            <div class="workflow-pillar-card">
              <div class="pillar-tag">03 &bull; AUDIT & RE-VERIFICATION</div>
              <div class="pillar-title">Full Traceability</div>
              <p class="pillar-desc">
                Counterexample trajectories are persisted in SQLite. Repaired candidates (Version 2) undergo immediate re-verification across all tiers to confirm regression-free resolution.
              </p>
              <div class="pillar-footer">Immutable Execution Records</div>
            </div>
          </div>
        </section>

        <!-- 5. Bottom Call to Action Section -->
        <section class="landing-cta-banner card" aria-label="Get Started">
          <div class="cta-banner-content">
            <div class="section-tag" style="color: var(--accent-primary);">READY FOR CONTINUOUS VERIFICATION</div>
            <h2 style="font-size: 22px; font-weight: 800; color: var(--text-primary); margin: 6px 0 10px 0;">
              Verify candidate software against mathematical contracts
            </h2>
            <p style="font-size: 13.5px; color: var(--text-secondary); max-width: 640px; margin: 0 auto 20px auto; line-height: 1.6;">
              Inspect real candidate code, execute deterministic unit tests, explore Hypothesis properties, and prove bounded SMT theorems directly in the interactive Workstation.
            </p>
            <div style="display: flex; gap: 12px; justify-content: center; flex-wrap: wrap;">
              <a href="#workstation" class="btn btn-primary" style="padding: 10px 24px; font-weight: 700; font-size: 13.5px;">Launch Workstation</a>
              <a href="#start-verifying" class="btn btn-secondary" style="padding: 10px 20px; font-weight: 600; font-size: 13.5px;">Ingest Project Archive</a>
            </div>
          </div>
        </section>

        <!-- 6. Public Footer -->
        <footer class="landing-footer" role="contentinfo">
          <div class="landing-footer-inner">
            <div class="footer-left">
              <strong>PROVENANCE Verification Platform</strong> &bull; Independent Software Assurance & Empirical Verification
            </div>
            <div class="footer-right">
              <a href="#workstation">Workstation</a>
              <a href="#projects">Projects</a>
              <a href="#start-verifying">Ingestion</a>
              <a href="#research-lab">Research Lab</a>
              <a href="#history">Audit History</a>
              <a href="#docs">Documentation</a>
            </div>
          </div>
        </footer>
      </div>
    `;

    this.bindEvents();
  }

  bindEvents() {
    this.container.querySelector('#home-hero-start-btn')?.addEventListener('click', (e) => {
      e.preventDefault();
      window.location.hash = '#workstation';
    });
    this.container.querySelector('#home-hero-research-btn')?.addEventListener('click', (e) => {
      e.preventDefault();
      window.location.hash = '#research-lab';
    });
  }
}
