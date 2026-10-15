import { api } from './api.js';
import { WorkstationView } from './views/workstation.js';
import { ProjectsView } from './views/projects.js';
import { ResearchLabView } from './views/research.js';
import { HistoryView } from './views/history.js';
import { DocsView } from './views/docs.js';
import { SettingsView } from './views/settings.js';

class App {
  constructor() {
    this.currentView = null;
    this.views = {};
    this.initModal();
    this.initViews();
    this.initRouter();
    this.checkHealth();
  }

  showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    if (!container) return;

    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.textContent = message;

    container.appendChild(toast);
    setTimeout(() => {
      toast.style.opacity = '0';
      toast.style.transform = 'translateY(10px)';
      toast.style.transition = 'all 0.2s ease-out';
      setTimeout(() => toast.remove(), 250);
    }, 3500);
  }

  initModal() {
    this.modalBackdrop = document.getElementById('modal-backdrop');
    this.modalTitle = document.getElementById('modal-title');
    this.modalBody = document.getElementById('modal-body');
    this.modalFooter = document.getElementById('modal-footer');
    const closeBtn = document.getElementById('modal-close-btn');

    if (closeBtn) {
      closeBtn.addEventListener('click', () => this.closeModal());
    }

    if (this.modalBackdrop) {
      this.modalBackdrop.addEventListener('click', (e) => {
        if (e.target === this.modalBackdrop) {
          this.closeModal();
        }
      });
    }

    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && this.modalBackdrop?.style.display !== 'none') {
        this.closeModal();
      }
    });
  }

  openModal(title, bodyHtml, footerHtml = '') {
    if (!this.modalBackdrop) return;
    this.modalTitle.textContent = title;
    this.modalBody.innerHTML = bodyHtml;
    this.modalFooter.innerHTML = footerHtml || '<button class="btn btn-secondary" id="modal-default-close">Close</button>';

    const defClose = this.modalFooter.querySelector('#modal-default-close');
    if (defClose) {
      defClose.addEventListener('click', () => this.closeModal());
    }

    this.modalBackdrop.style.display = 'flex';
  }

  closeModal() {
    if (this.modalBackdrop) {
      this.modalBackdrop.style.display = 'none';
      this.modalBody.innerHTML = '';
      this.modalFooter.innerHTML = '';
    }
  }

  initViews() {
    const showToast = this.showToast.bind(this);
    const openModal = this.openModal.bind(this);
    const navigateTo = (viewName) => {
      window.location.hash = `#${viewName}`;
    };

    this.views = {
      'workstation': new WorkstationView(document.getElementById('view-workstation'), showToast, openModal),
      'projects': new ProjectsView(document.getElementById('view-projects'), showToast, openModal, navigateTo),
      'research-lab': new ResearchLabView(document.getElementById('view-research-lab'), showToast, openModal),
      'history': new HistoryView(document.getElementById('view-history'), showToast, openModal),
      'docs': new DocsView(document.getElementById('view-docs')),
      'settings': new SettingsView(document.getElementById('view-settings'), showToast)
    };
  }

  initRouter() {
    const handleRoute = () => {
      const hash = window.location.hash.replace('#', '') || 'workstation';
      const targetView = this.views[hash] ? hash : 'workstation';
      this.switchView(targetView);
    };

    window.addEventListener('hashchange', handleRoute);
    handleRoute();
  }

  switchView(viewName) {
    this.currentView = viewName;

    // Update navigation sidebar active state
    document.querySelectorAll('.nav-item').forEach(el => {
      const isTarget = el.getAttribute('data-view') === viewName;
      el.classList.toggle('active', isTarget);
    });

    // Toggle view containers
    document.querySelectorAll('.view-panel').forEach(panel => {
      panel.style.display = 'none';
    });

    const targetPanel = document.getElementById(`view-${viewName}`);
    if (targetPanel) {
      targetPanel.style.display = 'block';
      if (this.views[viewName] && typeof this.views[viewName].render === 'function') {
        this.views[viewName].render();
      }
    }
  }

  async checkHealth() {
    const healthEl = document.getElementById('header-health');
    const labelEl = document.getElementById('header-health-label');
    try {
      const health = await api.getHealth();
      if (health.status === 'healthy') {
        healthEl.className = 'status-indicator live';
        labelEl.textContent = 'Engine Online';
      } else {
        healthEl.className = 'status-indicator neutral';
        labelEl.textContent = 'Degraded';
      }
    } catch (_) {
      healthEl.className = 'status-indicator neutral';
      labelEl.textContent = 'Disconnected';
    }
  }
}

// Bootstrap Application on DOM Ready
document.addEventListener('DOMContentLoaded', () => {
  window.provenanceApp = new App();
});
