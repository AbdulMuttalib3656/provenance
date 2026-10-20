export class HomeView {
  constructor(container, navigateTo) {
    this.container = container;
    this.navigateTo = navigateTo;
  }

  render() {
    this.container.innerHTML = `
      <div class="landing-page">
        <!-- Top Public Navigation Header -->
        <header class="landing-header">
          <div class="landing-brand" role="banner" style="display: flex; align-items: center; gap: 10px;">
            <img src="assets/branding/logo_mark.svg" alt="PROVENANCE Mark" style="width: 28px; height: 28px;">
            <span class="landing-brand-title" style="font-weight: 800; font-size: 18px; letter-spacing: 1px; color: var(--text-primary);">PROVEN<span style="color: var(--accent-primary);">A</span>NCE</span>
          </div>

          <nav class="landing-nav" role="navigation" aria-label="Public Navigation">
            <a href="#workstation" class="landing-nav-link" id="home-nav-product">Product</a>
            <a href="#projects" class="landing-nav-link" id="home-nav-projects">Projects</a>
            <a href="#research-lab" class="landing-nav-link" id="home-nav-research">Research</a>
            <a href="#history" class="landing-nav-link" id="home-nav-history">History</a>
            <a href="#docs" class="landing-nav-link" id="home-nav-docs">Documentation</a>
            <a href="#settings" class="landing-nav-link" id="home-nav-settings">Settings</a>
          </nav>

          <div class="landing-header-actions">
            <a href="#start-verifying" class="btn btn-primary" id="home-btn-header-verify" style="font-size: 12.5px; padding: 7px 16px;">Start Verifying</a>
          </div>
        </header>

        <!-- Hero Section -->
        <section class="landing-hero" aria-labelledby="hero-headline">
          <div class="hero-badge-tag">INDEPENDENT SOFTWARE VERIFICATION</div>
          <h1 class="hero-headline" id="hero-headline">Verify what AI builds. Trust what you ship.</h1>
          <p class="hero-subheading">
            PROVENANCE proves that AI-generated software strictly satisfies formal behavioral contracts and security invariants before deployment. Multi-engine verification combines deterministic testing, property fuzzing, and bounded SMT proofs into an integrated, reproducible assurance pipeline.
          </p>

          <div class="hero-cta-group">
            <a href="#start-verifying" class="btn btn-primary hero-btn-main" id="home-hero-start-btn">Start Verifying</a>
            <a href="#research-lab" class="btn btn-secondary hero-btn-sub" id="home-hero-research-btn">Explore Methodology</a>
          </div>
        </section>

        <!-- Four Core Feature Summaries -->
        <section class="landing-features" aria-label="Core Capabilities">
          <div class="feature-card">
            <div class="feature-icon-badge">01</div>
            <h3 class="feature-title">Multi-Engine Verification</h3>
            <p class="feature-desc">
              Orchestrates deterministic boundary unit tests (T1), property-based fuzzing (T2), and bounded Z3 SMT formal proofs (T3-G) in an integrated, multi-method pipeline.
            </p>
            <div class="feature-meta">T1 ? T2 ? T3-G</div>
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

          <div class="feature-card">
            <div class="feature-icon-badge">04</div>
            <h3 class="feature-title">Empirical Research Lab</h3>
            <p class="feature-desc">
              Standardized 80-mutant, 20-clean-control benchmark evaluating empirical fault detection rates (FDR) and false alarms with rigorous Wilson 95% confidence intervals.
            </p>
            <div class="feature-meta">100 Labeled Candidates</div>
          </div>
        </section>

        <!-- Platform Overview & Architecture -->
        <section class="landing-architecture card" style="margin-top: 36px; padding: 24px;">
          <div style="font-size: 11px; font-weight: 700; color: var(--accent-primary); letter-spacing: 1px; text-transform: uppercase; margin-bottom: 6px;">
            VERIFICATION ARCHITECTURE
          </div>
          <h2 style="font-size: 18px; font-weight: 800; color: var(--text-primary); margin-bottom: 12px;">
            Rigorous candidate assurance through independent contracts
          </h2>
          <p style="font-size: 13px; color: var(--text-secondary); line-height: 1.6; max-width: 800px; margin-bottom: 20px;">
            PROVENANCE treats AI code as unverified candidates. Every candidate is checked against executable formal contracts across state transitions, payment invariants, and role-based access control. Results and counterexample trajectories are permanently persisted in SQLite for complete auditability.
          </p>

          <div style="display: flex; gap: 12px; flex-wrap: wrap;">
            <a href="#workstation" class="btn btn-primary" style="font-size: 12px;">Open Flagship Workstation</a>
            <a href="#projects" class="btn btn-secondary" style="font-size: 12px;">Browse Demonstration Services</a>
            <a href="#history" class="btn btn-secondary" style="font-size: 12px;">View Audit History</a>
          </div>
        </section>

        <!-- Public Footer -->
        <footer class="landing-footer">
          <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 16px;">
            <div style="font-size: 12px; color: var(--text-muted);">
              PROVENANCE Verification Platform ? Independent Software Assurance & Research
            </div>
            <div style="font-size: 11.5px; color: var(--text-secondary); display: flex; gap: 16px;">
              <a href="#workstation" style="color: var(--text-secondary); text-decoration: none;">Workstation</a>
              <a href="#projects" style="color: var(--text-secondary); text-decoration: none;">Projects</a>
              <a href="#research-lab" style="color: var(--text-secondary); text-decoration: none;">Research</a>
              <a href="#docs" style="color: var(--text-secondary); text-decoration: none;">Documentation</a>
            </div>
          </div>
        </footer>
      </div>
    `;
  }
}
