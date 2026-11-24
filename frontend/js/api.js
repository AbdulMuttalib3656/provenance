/**
 * PROVENANCE API Client
 * Single source of truth for all backend communications.
 */

const BASE_URL = '';

async function request(path, options = {}) {
  const url = `${BASE_URL}${path}`;
  const headers = {
    'Accept': 'application/json',
    ...(options.headers || {})
  };

  if (options.body && typeof options.body === 'object' && !(options.body instanceof FormData)) {
    headers['Content-Type'] = 'application/json';
    options.body = JSON.stringify(options.body);
  }

  try {
    const res = await fetch(url, { ...options, headers });
    if (!res.ok) {
      let errorDetail = `HTTP ${res.status}: ${res.statusText}`;
      try {
        const errorJson = await res.json();
        if (errorJson.detail) {
          errorDetail = typeof errorJson.detail === 'string' ? errorJson.detail : JSON.stringify(errorJson.detail);
        }
      } catch (_) {
        // Fall back to status text
      }
      const err = new Error(errorDetail);
      err.status = res.status;
      throw err;
    }
    return await res.json();
  } catch (err) {
    console.error(`API Error on ${options.method || 'GET'} ${url}:`, err);
    throw err;
  }
}

export const api = {
  // Health & Config
  getHealth: () => request('/api/health'),
  getConfig: () => request('/api/config'),
  setLLMProvider: (apiKey, model = 'llama-3.3-70b-versatile') =>
    request('/api/config/llm-provider', {
      method: 'POST',
      body: { api_key: apiKey, model }
    }),
  testLLMProvider: () =>
    request('/api/config/llm-provider/test', {
      method: 'POST'
    }),

  // Product & Projects
  getProjects: () => request('/api/product/projects'),
  getProject: (projectId) => request(`/api/product/projects/${encodeURIComponent(projectId)}`),
  getProjectFile: (projectId, filePath) =>
    request(`/api/product/projects/${encodeURIComponent(projectId)}/files/${filePath}`),

  importProjectZip: async (file, projectName = null) => {
    const formData = new FormData();
    formData.append('file', file);
    if (projectName) {
      formData.append('project_name', projectName);
    }
    return request('/api/product/projects/import-zip', {
      method: 'POST',
      body: formData
    });
  },


  // Project Analysis & Readiness Layer
  getProjectAnalysis: (projectId) =>
    request(`/api/product/projects/${encodeURIComponent(projectId)}/analysis`),

  getProjectReadiness: (projectId, candidateVersion = '1') =>
    request(`/api/product/projects/${encodeURIComponent(projectId)}/readiness?candidate_version=${encodeURIComponent(candidateVersion)}`),

  prepareArtifact: (projectId, method, options = {}) =>
    request(`/api/product/projects/${encodeURIComponent(projectId)}/prepare`, {
      method: 'POST',
      body: { method, options }
    }),

  approveArtifact: (projectId, method, approvedCode = null) =>
    request(`/api/product/projects/${encodeURIComponent(projectId)}/approve-artifact`, {
      method: 'POST',
      body: { method, approved_code: approvedCode }
    }),

  // Verification Engine
  verify: (projectId, version, methods) =>
    request('/api/verify', {
      method: 'POST',
      body: { project_id: projectId, version: String(version), candidate_version: String(version), methods }
    }),

  verifyCandidate: (projectId, version, methods) =>
    request('/api/verify', {
      method: 'POST',
      body: { project_id: projectId, version: String(version), methods }
    }),

  // Verification History
  getRuns: (projectId = null) => {
    const query = projectId ? `?project_id=${encodeURIComponent(projectId)}` : '';
    return request(`/api/runs${query}`);
  },
  getRun: (runId) => request(`/api/runs/${encodeURIComponent(runId)}`),

  // Code Correction & Patch Management
  proposeRepair: (projectId, version = '1', findingId = null, filePath = null) =>
    request('/api/repair/propose', {
      method: 'POST',
      body: { project_id: projectId, version: String(version), finding_id: findingId, file_path: filePath }
    }),

  applyRepair: (projectId, baseVersion, filePath, newContent, patchType = 'ai') =>
    request('/api/repair/apply', {
      method: 'POST',
      body: {
        project_id: projectId,
        base_version: String(baseVersion),
        file_path: filePath,
        new_content: newContent,
        patch_type: patchType
      }
    }),

  getReferenceDiff: (projectId) =>
    request(`/api/product/projects/${encodeURIComponent(projectId)}/reference-diff`),

  getRepairDiff: (projectId) =>
    request(`/api/product/projects/${encodeURIComponent(projectId)}/repair`),

  // Research Lab & Benchmark Corpus
  getResearchStats: () => request('/api/research/stats'),
  getMethodBenchmark: () => request('/api/research/method-benchmark'),
  getResearchTasks: () => request('/api/research/tasks'),
  getResearchTask: (taskId) => request(`/api/research/tasks/${encodeURIComponent(taskId)}`),
  getTaskMutants: (taskId) => request(`/api/research/tasks/${encodeURIComponent(taskId)}/mutants`),
  evaluateOracle: (payload) =>
    request('/api/research/evaluate', {
      method: 'POST',
      body: payload
    }),
  getExperiments: () => request('/api/research/experiments'),
  getExperiment: (id) => request(`/api/research/experiments/${encodeURIComponent(id)}`),
  runExperiment: (name = 'Reproducible Benchmark Experiment', taskIds = null) =>
    request('/api/research/experiments/run', {
      method: 'POST',
      body: { name, task_ids: taskIds }
    }),
};
