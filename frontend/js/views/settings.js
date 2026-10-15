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
          <h1 class="page-heading">SETTINGS & CONFIGURATION</h1>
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
            ${(this.config.active_methods || ['t1', 't2', 't3-g', 't3-l']).map(m => `
              <div style="padding: 8px 12px; background: var(--bg-surface-alt); border-radius: var(--radius-sm); border: 1px solid var(--border-light); display: flex; align-items: center; justify-content: space-between;">
                <span style="font-family: var(--font-mono); font-weight: 600; font-size: 12px;">${escapeHtml(m)}</span>
                <span class="badge badge-pass">ACTIVE</span>
              </div>
            `).join('')}
          </div>
        </div>

        <!-- External LLM Provider Configuration -->
        <div class="card">
          <div class="panel-header-label" style="display: flex; justify-content: space-between; align-items: center;">
            <span>EXTERNAL LLM PROVIDER (GROQ CLOUD API)</span>
            <span id="settings-provider-badge" class="badge ${this.config.llm_provider_configured ? 'badge-pass' : 'badge-warn'}">
              ${this.config.llm_provider_configured ? 'READY' : 'UNCONFIGURED'}
            </span>
          </div>

          <p style="font-size: 12px; color: var(--text-secondary); margin-bottom: 14px; line-height: 1.5;">
            Required for <strong>AI-Assisted Code Correction</strong> and <strong>T3-L Exploratory Formalization</strong>.
            Credentials remain strictly server-side in the backend environment and are never transmitted to browser code or client logs.
          </p>

          <div style="background: var(--bg-surface-alt); border: 1px solid var(--border-light); border-radius: var(--radius-sm); padding: 16px; margin-bottom: 12px;">
            <div style="margin-bottom: 12px;">
              <label style="display: block; font-size: 11.5px; font-weight: 600; color: var(--text-primary); margin-bottom: 4px;">
                Groq Cloud API Key
              </label>
              <input type="password" id="input-groq-key" class="input-text" placeholder="gsk_..." style="width: 100%; max-width: 460px; padding: 7px 10px; font-size: 12px; font-family: var(--font-mono); border: 1px solid var(--border-light); border-radius: var(--radius-sm);" />
              <div style="font-size: 11px; color: var(--text-muted); margin-top: 4px;">
                Current status: <strong>${this.config.llm_provider_configured ? 'Key configured on server' : 'No key set'}</strong>
              </div>
            </div>

            <div style="margin-bottom: 14px;">
              <label style="display: block; font-size: 11.5px; font-weight: 600; color: var(--text-primary); margin-bottom: 4px;">
                Provider Model
              </label>
              <select id="select-groq-model" class="select-compact" style="font-size: 12px; max-width: 460px;">
                <option value="llama-3.3-70b-versatile" selected>llama-3.3-70b-versatile (Recommended)</option>
                <option value="llama-3.1-8b-instant">llama-3.1-8b-instant (Fast / Low Latency)</option>
              </select>
            </div>

            <div style="display: flex; gap: 10px; align-items: center; flex-wrap: wrap;">
              <button class="btn btn-primary" id="btn-save-key" style="padding: 6px 16px; font-size: 12px;">
                Save Provider Key
              </button>
              <button class="btn btn-secondary" id="btn-test-key" style="padding: 6px 16px; font-size: 12px;">
                Test Provider Connection
              </button>
            </div>

            <div id="provider-feedback-box" style="margin-top: 12px; font-size: 11.5px; display: none;"></div>
          </div>

          <div style="padding: 8px 12px; background: var(--bg-surface-subtle); border-radius: var(--radius-sm); font-size: 11px; color: var(--text-muted); line-height: 1.45;">
            <em>Notice:</em> Core deterministic methods (T1 Conventional Tests, T2 Property Testing, and T3-G Bounded SMT) operate completely offline and never require an external LLM key.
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
      `;

      this.bindActions();
    } catch (err) {
      this.showToast(`Error loading settings: ${err.message}`, 'error');
    }
  }

  bindActions() {
    const saveBtn = this.container.querySelector('#btn-save-key');
    const testBtn = this.container.querySelector('#btn-test-key');
    const keyInput = this.container.querySelector('#input-groq-key');
    const modelSelect = this.container.querySelector('#select-groq-model');
    const feedbackBox = this.container.querySelector('#provider-feedback-box');
    const badgeEl = this.container.querySelector('#settings-provider-badge');

    saveBtn?.addEventListener('click', async () => {
      const keyVal = keyInput.value.trim();
      if (!keyVal) {
        this.showToast('Please enter a valid API key string.', 'error');
        return;
      }
      saveBtn.disabled = true;
      saveBtn.textContent = 'Saving...';

      try {
        const res = await api.setLLMProvider(keyVal, modelSelect.value);
        keyInput.value = '';
        this.showToast('API key successfully saved in server environment.', 'success');
        badgeEl.className = 'badge badge-pass';
        badgeEl.textContent = 'READY';

        feedbackBox.style.display = 'block';
        feedbackBox.style.color = 'var(--status-pass)';
        feedbackBox.innerHTML = `&#10003; ${escapeHtml(res.message)} Model configured: <code>${escapeHtml(res.model)}</code>`;
      } catch (err) {
        this.showToast(`Failed saving API key: ${err.message}`, 'error');
      } finally {
        saveBtn.disabled = false;
        saveBtn.textContent = 'Save Provider Key';
      }
    });

    testBtn?.addEventListener('click', async () => {
      testBtn.disabled = true;
      testBtn.textContent = 'Testing connection...';
      feedbackBox.style.display = 'block';
      feedbackBox.style.color = 'var(--text-secondary)';
      feedbackBox.textContent = 'Contacting Groq Cloud API endpoint...';

      try {
        const res = await api.testLLMProvider();
        if (res.success) {
          feedbackBox.style.color = 'var(--status-pass)';
          feedbackBox.innerHTML = `&#10003; <strong>Success:</strong> ${escapeHtml(res.message)}`;
          this.showToast('Provider connection validated successfully.', 'success');
        } else {
          feedbackBox.style.color = 'var(--status-fail)';
          feedbackBox.innerHTML = `&#10007; <strong>Error:</strong> ${escapeHtml(res.error)}`;
          this.showToast(`Provider test failed: ${res.error}`, 'error');
        }
      } catch (err) {
        feedbackBox.style.color = 'var(--status-fail)';
        feedbackBox.innerHTML = `&#10007; <strong>Error:</strong> ${escapeHtml(err.message)}`;
        this.showToast(`Connection test failed: ${err.message}`, 'error');
      } finally {
        testBtn.disabled = false;
        testBtn.textContent = 'Test Provider Connection';
      }
    });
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
