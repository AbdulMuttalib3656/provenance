import { api } from '../api.js';

export class SettingsView {
  constructor(container, showToast) {
    this.container = container;
    this.showToast = showToast;
    this.config = null;
  }

  async render() {
    this.container.innerHTML = `
      <!-- Header -->
      <div class="page-top-bar">
        <div class="page-title-group">
          <h1 class="page-heading">SETTINGS</h1>
          <span class="page-subheading">Runtime configuration, active verification method registry, and security boundaries</span>
        </div>
      </div>

      <div style="display: flex; flex-direction: column; gap: 16px;" id="settings-content">
        <div class="card" style="padding: 24px;">Loading configuration...</div>
      </div>
    `;

    await this.loadConfig();
  }

  async loadConfig() {
    try {
      this.config = await api.getConfig();
      const content = this.container.querySelector('#settings-content');

      content.innerHTML = `
        <!-- Active Verification Method Registry -->
        <div class="card">
          <div class="panel-header-label">ACTIVE VERIFICATION METHODS REGISTRY</div>
          <p style="font-size: 12px; color: var(--text-secondary); margin-bottom: 12px;">
            Authorized verification engines callable by the verification dispatcher:
          </p>

          <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 10px;">
            ${(this.config.active_methods || []).map(m => `
              <div style="padding: 8px 12px; background: var(--bg-surface-alt); border-radius: var(--radius-sm); border: 1px solid var(--border-light); display: flex; align-items: center; justify-content: space-between;">
                <span style="font-family: var(--font-mono); font-weight: 600; font-size: 12px;">${escapeHtml(m)}</span>
                <span class="badge badge-pass">ACTIVE</span>
              </div>
            `).join('')}
          </div>
        </div>

        <!-- Security Sandbox Configuration -->
        <div class="card">
          <div class="panel-header-label">SECURITY SANDBOX & PROCESS ISOLATION</div>
          <p style="font-size: 12px; color: var(--text-secondary); margin-bottom: 12px;">
            Execution controls governing candidate execution in the subprocess sandbox:
          </p>

          <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 12px; font-size: 12px; margin-bottom: 12px;">
            <div style="padding: 10px; background: var(--bg-surface-alt); border-radius: var(--radius-sm); border: 1px solid var(--border-light);">
              <div style="color: var(--text-secondary); font-weight: 600;">Subprocess Execution Timeout</div>
              <div style="font-size: 15px; font-weight: 700; margin-top: 2px;">60 seconds (Hard Cap)</div>
              <div style="font-size: 11px; color: var(--text-muted); margin-top: 2px;">Prevents infinite loop lockups</div>
            </div>

            <div style="padding: 10px; background: var(--bg-surface-alt); border-radius: var(--radius-sm); border: 1px solid var(--border-light);">
              <div style="color: var(--text-secondary); font-weight: 600;">Path Traversal Prevention</div>
              <div style="font-size: 15px; font-weight: 700; margin-top: 2px;">Active (Project Root Boundary)</div>
              <div style="font-size: 11px; color: var(--text-muted); margin-top: 2px;">Blocks <code>../</code> and null bytes</div>
            </div>
          </div>

          <div style="padding: 8px 12px; background: var(--bg-surface-alt); border-radius: var(--radius-sm); font-size: 11.5px; color: var(--text-secondary); line-height: 1.45;">
            <strong>Subprocess Execution Boundary & Limitations:</strong> Candidate tests execute in dedicated subprocesses with execution timeouts and sanitized environment variables. On Windows host environments, subprocess execution does not provide kernel-level containerization or a hostile-code sandbox. Uploaded code must be trusted.
          </div>
        </div>

        <!-- LLM Provider Configuration -->
        <div class="card">
          <div class="panel-header-label">EXTERNAL LLM PROVIDER STATUS</div>
          <p style="font-size: 12px; color: var(--text-secondary); margin-bottom: 12px;">
            Provider status for T3-L exploratory property formalization:
          </p>

          <div style="padding: 10px 14px; background: var(--bg-surface-alt); border-radius: var(--radius-sm); border: 1px solid var(--border-light); display: flex; align-items: center; justify-content: space-between;">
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
