import { api } from '../api.js';

export class SettingsView {
  constructor(container, showToast) {
    this.container = container;
    this.showToast = showToast;
    this.config = null;
  }

  async render() {
    this.container.innerHTML = `
      <div class="view-header">
        <div class="view-title-row">
          <h1 class="view-title">Platform Settings & Security Boundaries</h1>
          <span class="badge badge-neutral" id="settings-env-badge">Loading...</span>
        </div>
        <p class="view-subtitle">Runtime configuration, active verification method registry, and security parameters.</p>
      </div>

      <div style="display: flex; flex-direction: column; gap: 20px;" id="settings-content">
        <div class="card" style="padding: 24px;">Loading configuration...</div>
      </div>
    `;

    await this.loadConfig();
  }

  async loadConfig() {
    try {
      this.config = await api.getConfig();
      const envBadge = this.container.querySelector('#settings-env-badge');
      envBadge.textContent = `Env: ${this.config.env || 'development'}`;

      const content = this.container.querySelector('#settings-content');
      content.innerHTML = `
        <!-- Active Verification Method Registry -->
        <div class="card">
          <h3 style="font-size: 14px; font-weight: 700; margin-bottom: 8px;">Active Verification Methods Registry</h3>
          <p style="font-size: 12px; color: var(--text-secondary); margin-bottom: 12px;">
            Methods authorized for dispatch in the Workstation. Only allowlisted methods can be executed.
          </p>

          <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 10px; margin-bottom: 14px;">
            ${(this.config.active_methods || []).map(m => `
              <div style="padding: 10px; background: var(--bg-surface-alt); border-radius: var(--radius-sm); border: 1px solid var(--border-light); display: flex; align-items: center; justify-content: space-between;">
                <span style="font-family: var(--font-mono); font-weight: 600;">${escapeHtml(m)}</span>
                <span class="badge badge-pass">ACTIVE</span>
              </div>
            `).join('')}
          </div>

          <div style="padding: 10px; background: var(--bg-surface-alt); border-radius: var(--radius-sm); border: 1px solid var(--border-light); display: flex; align-items: center; justify-content: space-between;">
            <div>
              <span style="font-family: var(--font-mono); font-weight: 600;">t2-enhanced (Differential Testing)</span>
              <div style="font-size: 11px; color: var(--text-muted); margin-top: 2px;">Permanently excluded from active product registry</div>
            </div>
            <span class="badge badge-fail">EXCLUDED</span>
          </div>
        </div>

        <!-- Security Sandbox Configuration -->
        <div class="card">
          <h3 style="font-size: 14px; font-weight: 700; margin-bottom: 8px;">Security Sandbox & Process Isolation</h3>
          <p style="font-size: 12px; color: var(--text-secondary); margin-bottom: 12px;">
            Execution controls governing candidate execution in the subprocess sandbox.
          </p>

          <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 12px; font-size: 12px; margin-bottom: 14px;">
            <div style="padding: 10px; background: var(--bg-surface-alt); border-radius: var(--radius-sm); border: 1px solid var(--border-light);">
              <div style="color: var(--text-secondary); font-weight: 600;">Subprocess Execution Timeout</div>
              <div style="font-size: 16px; font-weight: 700; margin-top: 2px;">60 seconds (Hard Cap)</div>
              <div style="font-size: 11px; color: var(--text-muted); margin-top: 2px;">Prevents infinite loop lockups</div>
            </div>

            <div style="padding: 10px; background: var(--bg-surface-alt); border-radius: var(--radius-sm); border: 1px solid var(--border-light);">
              <div style="color: var(--text-secondary); font-weight: 600;">Path Traversal Prevention</div>
              <div style="font-size: 16px; font-weight: 700; margin-top: 2px;">Active (Project Root Boundary)</div>
              <div style="font-size: 11px; color: var(--text-muted); margin-top: 2px;">Blocks <code>../</code> and null bytes</div>
            </div>
          </div>

          <div class="callout callout-info">
            <strong>Subprocess Isolation Architecture:</strong> Candidate tests execute in dedicated subprocesses with isolated temporary working directories and scrubbed environment variables to prevent accidental credential leakage.
          </div>
        </div>

        <!-- LLM Provider Configuration -->
        <div class="card">
          <h3 style="font-size: 14px; font-weight: 700; margin-bottom: 8px;">External LLM Provider Status</h3>
          <p style="font-size: 12px; color: var(--text-secondary); margin-bottom: 12px;">
            Provider status for T3-L exploratory property formalization.
          </p>

          <div style="padding: 12px; background: var(--bg-surface-alt); border-radius: var(--radius-sm); border: 1px solid var(--border-light); display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px;">
            <div>
              <strong>Groq Cloud API Key:</strong>
              <span style="margin-left: 8px; font-size: 12px; color: var(--text-secondary);">
                ${this.config.llm_provider_configured ? 'Configured in server environment' : 'Not configured'}
              </span>
              <div style="font-size: 11px; color: var(--text-muted); margin-top: 2px;">
                Credentials are never exposed in browser, logs, or API payloads.
              </div>
            </div>
            <span class="badge ${this.config.llm_provider_configured ? 'badge-pass' : 'badge-warn'}">
              ${this.config.llm_provider_configured ? 'READY' : 'UNCONFIGURED'}
            </span>
          </div>

          <div class="callout callout-info" style="margin-bottom: 0;">
            <strong>Offline Core Capability:</strong> T1, T2, T3-G, and Independent Oracle verification are 100% offline capable and do not require internet access or external LLM API credentials.
          </div>
        </div>
      `;
    } catch (err) {
      this.showToast(`Error loading settings: ${err.message}`, 'error');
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
