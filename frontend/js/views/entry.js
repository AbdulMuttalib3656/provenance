import { api } from '../api.js';

export class ProjectEntryView {
  constructor(container, showToast, openModal, navigateTo) {
    this.container = container;
    this.showToast = showToast;
    this.openModal = openModal;
    this.navigateTo = navigateTo;
    this.selectedFile = null;
    this.isUploading = false;
  }

  render() {
    this.container.innerHTML = `
      <div class="page-top-bar">
        <div class="page-title-group">
          <div class="ws-breadcrumb" style="margin-bottom: 4px;">
            <a href="#home" style="color: var(--text-secondary); text-decoration: none;">Home</a>
            <span style="color: var(--text-muted); margin: 0 4px;">&rsaquo;</span>
            <span style="font-weight: 700; color: var(--text-primary);">Start Verifying</span>
          </div>
          <h1 class="page-heading">PROJECT INGESTION & SETUP</h1>
          <span class="page-subheading">Choose a project source to inspect source code and configure behavioral verification.</span>
        </div>
      </div>

      <div class="entry-grid">
        <!-- Option A: Upload Project ZIP -->
        <div class="card" style="padding: 24px; display: flex; flex-direction: column;">
          <div style="display: flex; align-items: center; gap: 10px; margin-bottom: 12px;">
            <div style="width: 32px; height: 32px; border-radius: 6px; background: var(--accent-soft); color: var(--accent-primary); display: flex; align-items: center; justify-content: center; font-weight: 800; font-size: 14px;">
              A
            </div>
            <div>
              <h2 style="font-size: 16px; font-weight: 700; color: var(--text-primary);">Upload Project ZIP</h2>
              <span style="font-size: 11.5px; color: var(--text-secondary);">Bring custom AI-generated code and contracts into an isolated workspace.</span>
            </div>
          </div>

          <p style="font-size: 12px; color: var(--text-secondary); line-height: 1.5; margin-bottom: 16px;">
            Upload an archive containing your candidate source files (<code>.py</code>) and optional specification contract (<code>provenance.yaml</code>).
          </p>

          <!-- Drop Area / File Input -->
          <div id="zip-drop-area" style="border: 2px dashed var(--border-light); border-radius: var(--radius-md); padding: 24px; text-align: center; background: var(--bg-surface-subtle); margin-bottom: 16px; cursor: pointer;">
            <div style="display: flex; justify-content: center; margin-bottom: 10px; color: var(--accent-primary);"><svg viewBox="0 0 24 24" width="32" height="32" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path><polyline points="17 8 12 3 7 8"></polyline><line x1="12" y1="3" x2="12" y2="15"></line></svg></div>
            <div style="font-size: 13px; font-weight: 600; color: var(--text-primary); margin-bottom: 4px;">
              Choose a ZIP archive or drag & drop here
            </div>
            <div style="font-size: 11px; color: var(--text-muted);">
              Max archive size: 10 MB &bull; Max extracted size: 50 MB &bull; Max 150 files
            </div>
            <input type="file" id="zip-file-input" accept=".zip" style="display: none;" />
            <div id="zip-file-name" style="margin-top: 10px; font-size: 12px; font-weight: 600; color: var(--accent-primary); display: none;"></div>
          </div>

          <div style="margin-bottom: 16px;">
            <label style="display: block; font-size: 11.5px; font-weight: 600; color: var(--text-secondary); margin-bottom: 4px;">
              Project Name (Optional)
            </label>
            <input type="text" id="zip-project-name" class="input-text" placeholder="e.g., payment-service" style="width: 100%; padding: 8px 10px; font-size: 12px; border: 1px solid var(--border-light); border-radius: var(--radius-sm);" />
          </div>

          <!-- Policy & Security Notice -->
          <div style="background: var(--bg-surface-alt); border: 1px solid var(--border-light); border-radius: var(--radius-sm); padding: 10px 12px; font-size: 11px; color: var(--text-secondary); margin-bottom: 20px; line-height: 1.45;">
            <strong>Safety & Ingestion Policy:</strong>
            <ul style="margin: 4px 0 0 16px; padding: 0;">
              <li>Path traversal sequences (<code>..</code>), absolute paths, and symbolic links are strictly rejected.</li>
              <li>Executable binaries (<code>.exe, .dll, .so, .sh, .bat</code>) are prohibited.</li>
              <li>Archive is extracted exclusively into an isolated workspace directory.</li>
              <li><em>Notice:</em> Uploaded custom projects support source and contract inspection. Automated solver harness generation for custom projects is in development.</li>
            </ul>
          </div>

          <!-- Action Button -->
          <button id="zip-upload-btn" class="btn btn-primary" style="align-self: flex-start; padding: 8px 20px; font-size: 13px;" disabled>
            Upload & Inspect Package
          </button>

          <!-- Result Feedback Box -->
          <div id="zip-result-box" style="margin-top: 16px; display: none;"></div>
        </div>

        <!-- Option B: Open Demonstration Project -->
        <div class="card" style="padding: 24px; display: flex; flex-direction: column;">
          <div style="display: flex; align-items: center; gap: 10px; margin-bottom: 12px;">
            <div style="width: 32px; height: 32px; border-radius: 6px; background: var(--bg-surface-alt); color: var(--accent-primary); display: flex; align-items: center; justify-content: center; font-weight: 800; font-size: 14px; border: 1px solid var(--border-light);">
              B
            </div>
            <div>
              <h2 style="font-size: 16px; font-weight: 700; color: var(--text-primary);">Open Demonstration Project</h2>
              <span style="font-size: 11.5px; color: var(--text-secondary);">Explore pre-configured verification pipelines and candidates.</span>
            </div>
          </div>

          <p style="font-size: 12px; color: var(--text-secondary); line-height: 1.5; margin-bottom: 16px;">
            Launch one of PROVENANCE's fully-implemented verification services equipped with formal invariant contracts, candidate versions, and test suites.
          </p>

          <div style="display: flex; flex-direction: column; gap: 12px; flex: 1;">
            <!-- Demo 1: Order Service -->
            <div style="border: 1px solid var(--border-light); border-radius: var(--radius-sm); padding: 14px; background: var(--bg-surface); display: flex; justify-content: space-between; align-items: center;">
              <div>
                <div style="font-size: 13px; font-weight: 700; color: var(--text-primary);">Order & Payment Service (Flagship)</div>
                <div style="font-size: 11px; color: var(--text-secondary); margin-top: 2px;">
                  State machine lifecycle, payment verification, and candidate repair workflow.
                </div>
                <div style="margin-top: 6px; display: flex; gap: 6px; align-items: center;">
                  <span class="badge badge-neutral" style="font-size: 10px;">Candidates: V1, V2</span>
                  <span class="badge badge-neutral" style="font-size: 10px;">Awaiting Verification</span>
                </div>
              </div>
              <button class="btn btn-primary" id="btn-demo-order" style="padding: 6px 14px; font-size: 11.5px;">
                Launch in Workstation
              </button>
            </div>

            <!-- Demo 2: Access Control Service -->
            <div style="border: 1px solid var(--border-light); border-radius: var(--radius-sm); padding: 14px; background: var(--bg-surface); display: flex; justify-content: space-between; align-items: center;">
              <div>
                <div style="font-size: 13px; font-weight: 700; color: var(--text-primary);">Access Control Service</div>
                <div style="font-size: 11px; color: var(--text-secondary); margin-top: 2px;">
                  Role-based privilege escalation invariants and permission inheritance contracts.
                </div>
                <div style="margin-top: 6px; display: flex; gap: 6px; align-items: center;">
                  <span class="badge badge-neutral" style="font-size: 10px;">Candidate: V1</span>
                  <span class="badge badge-neutral" style="font-size: 10px;">Awaiting Verification</span>
                </div>
              </div>
              <button class="btn btn-secondary" id="btn-demo-access" style="padding: 6px 14px; font-size: 11.5px;">
                Launch in Workstation
              </button>
            </div>

            <!-- Demo 3: Clean Reference Service -->
            <div style="border: 1px solid var(--border-light); border-radius: var(--radius-sm); padding: 14px; background: var(--bg-surface); display: flex; justify-content: space-between; align-items: center;">
              <div>
                <div style="font-size: 13px; font-weight: 700; color: var(--text-primary);">Clean Reference Service</div>
                <div style="font-size: 11px; color: var(--text-secondary); margin-top: 2px;">
                  Reference session management candidate implementation with explicit invariants.
                </div>
                <div style="margin-top: 6px; display: flex; gap: 6px; align-items: center;">
                  <span class="badge badge-neutral" style="font-size: 10px;">Candidate: V1</span>
                  <span class="badge badge-neutral" style="font-size: 10px;">Awaiting Verification</span>
                </div>
              </div>
              <button class="btn btn-secondary" id="btn-demo-clean" style="padding: 6px 14px; font-size: 11.5px;">
                Launch in Workstation
              </button>
            </div>
          </div>
        </div>
      </div>
    `;

    this.bindEvents();
  }

  bindEvents() {
    const dropArea = this.container.querySelector('#zip-drop-area');
    const fileInput = this.container.querySelector('#zip-file-input');
    const fileNameEl = this.container.querySelector('#zip-file-name');
    const uploadBtn = this.container.querySelector('#zip-upload-btn');
    const projectNameInput = this.container.querySelector('#zip-project-name');
    const resultBox = this.container.querySelector('#zip-result-box');

    dropArea.addEventListener('click', () => fileInput.click());

    dropArea.addEventListener('dragover', (e) => {
      e.preventDefault();
      dropArea.style.borderColor = 'var(--accent-primary)';
      dropArea.style.background = 'var(--accent-soft)';
    });

    dropArea.addEventListener('dragleave', () => {
      dropArea.style.borderColor = 'var(--border-light)';
      dropArea.style.background = 'var(--bg-surface-subtle)';
    });

    dropArea.addEventListener('drop', (e) => {
      e.preventDefault();
      dropArea.style.borderColor = 'var(--border-light)';
      dropArea.style.background = 'var(--bg-surface-subtle)';
      if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
        this.handleFileSelected(e.dataTransfer.files[0], fileNameEl, uploadBtn, projectNameInput);
      }
    });

    fileInput.addEventListener('change', (e) => {
      if (e.target.files && e.target.files.length > 0) {
        this.handleFileSelected(e.target.files[0], fileNameEl, uploadBtn, projectNameInput);
      }
    });

    uploadBtn.addEventListener('click', async () => {
      if (!this.selectedFile || this.isUploading) return;
      this.isUploading = true;
      uploadBtn.disabled = true;
      uploadBtn.textContent = 'Validating & Extracting...';
      resultBox.style.display = 'none';

      try {
        const projectName = projectNameInput.value.trim() || null;
        const res = await api.importProjectZip(this.selectedFile, projectName);

        resultBox.style.display = 'block';
        resultBox.style.background = 'var(--status-pass-bg)';
        resultBox.style.border = '1px solid var(--status-pass-border)';
        resultBox.style.color = 'var(--status-pass)';
        resultBox.style.padding = '12px 14px';
        resultBox.style.borderRadius = 'var(--radius-sm)';
        resultBox.style.fontSize = '12px';
        resultBox.innerHTML = `
          <strong>Project Archive Ingested Successfully</strong>
          <div style="margin-top: 4px; color: var(--text-secondary);">
            Workspace <code>${escapeHtml(res.project_id)}</code> registered (${res.file_count || 0} files extracted).
          </div>
          <div style="margin-top: 10px;">
            <button class="btn btn-primary" id="open-imported-workspace-btn" style="padding: 4px 12px; font-size: 11.5px;">
              Open in Workstation
            </button>
            <button class="btn btn-secondary" id="view-in-projects-btn" style="padding: 4px 12px; font-size: 11.5px; margin-left: 8px;">
              View in Directory
            </button>
          </div>
        `;

        this.container.querySelector('#open-imported-workspace-btn')?.addEventListener('click', () => {
          window.location.hash = '#workstation?project=' + encodeURIComponent(res.project_id);
        });

        this.container.querySelector('#view-in-projects-btn')?.addEventListener('click', () => {
          window.location.hash = '#projects';
        });

        this.showToast('Project ZIP archive extracted and registered in isolated workspace.', 'success');
      } catch (err) {
        resultBox.style.display = 'block';
        resultBox.style.background = 'var(--status-fail-bg)';
        resultBox.style.border = '1px solid var(--status-fail-border)';
        resultBox.style.color = 'var(--status-fail)';
        resultBox.style.padding = '12px 14px';
        resultBox.style.borderRadius = 'var(--radius-sm)';
        resultBox.style.fontSize = '12px';
        resultBox.innerHTML = `
          <strong>Ingestion Rejected</strong>
          <div style="margin-top: 4px; line-height: 1.4;">
            ${escapeHtml(err.message)}
          </div>
        `;
        this.showToast(`Import rejected: ${err.message}`, 'error');
      } finally {
        this.isUploading = false;
        uploadBtn.disabled = false;
        uploadBtn.textContent = 'Upload & Inspect Package';
      }
    });

    // Demo Launch Buttons
    this.container.querySelector('#btn-demo-order')?.addEventListener('click', () => {
      window.location.hash = '#workstation?project=order-service';
    });

    this.container.querySelector('#btn-demo-access')?.addEventListener('click', () => {
      window.location.hash = '#workstation?project=access-control';
    });

    this.container.querySelector('#btn-demo-clean')?.addEventListener('click', () => {
      window.location.hash = '#workstation?project=clean-reference';
    });
  }

  handleFileSelected(file, nameEl, btnEl, projectNameInput) {
    if (!file.name.toLowerCase().endsWith('.zip')) {
      this.showToast('Please select a valid .zip archive file.', 'error');
      return;
    }
    this.selectedFile = file;
    nameEl.textContent = `Selected: ${file.name} (${(file.size / 1024).toFixed(1)} KB)`;
    nameEl.style.display = 'block';
    btnEl.disabled = false;

    if (!projectNameInput.value.trim()) {
      projectNameInput.value = file.name.replace(/\.zip$/i, '').replace(/[^a-zA-Z0-9_-]/g, '-').toLowerCase();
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
    .replace(/\'/g, '&#039;');
}
