const ENV_API_HOST = (import.meta.env.VITE_API_URL || '').replace(/\/+$/, '');

export function getApiHost() {
  const custom = (localStorage.getItem('fashion3d_api_url') || '').trim().replace(/\/+$/, '');
  return custom || ENV_API_HOST;
}

export function setApiHost(url) {
  const cleaned = (url || '').trim().replace(/\/+$/, '');
  if (cleaned) {
    localStorage.setItem('fashion3d_api_url', cleaned);
  } else {
    localStorage.removeItem('fashion3d_api_url');
  }
}

export function resolveAssetUrl(url) {
  if (!url) return '';
  if (url.startsWith('http://') || url.startsWith('https://') || url.startsWith('blob:') || url.startsWith('data:')) {
    return url;
  }
  return `${getApiHost()}${url.startsWith('/') ? '' : '/'}${url}`;
}

export function getAuthToken() {
  return localStorage.getItem('fashion3d_token') || '';
}

export function setAuthToken(token) {
  if (token) {
    localStorage.setItem('fashion3d_token', token);
  } else {
    localStorage.removeItem('fashion3d_token');
  }
}

async function apiRequest(path, options = {}) {
  const token = getAuthToken();
  const headers = { ...(options.headers || {}) };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  if (!(options.body instanceof FormData) && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }

  const apiBase = `${getApiHost()}/api`;
  const res = await fetch(`${apiBase}${path}`, {
    ...options,
    headers,
  });

  if (res.status === 401) {
    setAuthToken('');
    window.dispatchEvent(new CustomEvent('fashion3d:unauthorized'));
  }

  const contentType = res.headers.get('content-type') || '';
  const data = contentType.includes('application/json') ? await res.json().catch(() => ({})) : {};
  if (!res.ok) {
    if (res.status === 404 && !getApiHost() && window.location.hostname !== 'localhost' && window.location.hostname !== '127.0.0.1') {
      throw new Error(
        'Backend AI server is not connected (404). Click "Backend Connection" below to connect http://127.0.0.1:8000 (after running start_studio.bat) or your hosted FastAPI URL.'
      );
    }
    const msg = data.detail || data.message || `Request failed (${res.status})`;
    throw new Error(typeof msg === 'string' ? msg : JSON.stringify(msg));
  }
  return data;
}

export const api = {
  health: () => apiRequest('/health'),
  capabilities: () => apiRequest('/capabilities'),

  // Auth
  register: (payload) => apiRequest('/auth/register', { method: 'POST', body: JSON.stringify(payload) }),
  login: (payload) => apiRequest('/auth/login', { method: 'POST', body: JSON.stringify(payload) }),
  demoLogin: () => apiRequest('/auth/demo', { method: 'POST' }),
  me: () => apiRequest('/auth/me'),

  // Upload (supports progress callback via XMLHttpRequest)
  uploadImage: (file, referenceFiles = [], projectName = '', projectId = '', onProgress = null) => {
    const formData = new FormData();
    formData.append('file', file);
    referenceFiles.forEach((rf) => formData.append('reference_files', rf));
    if (projectName) formData.append('project_name', projectName);
    if (projectId) formData.append('project_id', projectId);

    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open('POST', `${getApiHost()}/api/upload-image`);
      const token = getAuthToken();
      if (token) xhr.setRequestHeader('Authorization', `Bearer ${token}`);

      xhr.upload.onprogress = (evt) => {
        if (evt.lengthComputable && onProgress) {
          onProgress(Math.round((evt.loaded / evt.total) * 100));
        }
      };

      xhr.onload = () => {
        try {
          const parsed = JSON.parse(xhr.responseText || '{}');
          if (xhr.status >= 200 && xhr.status < 300) {
            resolve(parsed);
          } else {
            reject(new Error(parsed.detail || `Upload failed (${xhr.status})`));
          }
        } catch {
          reject(new Error(`Upload failed (${xhr.status})`));
        }
      };

      xhr.onerror = () => reject(new Error('Network error while uploading image.'));
      xhr.send(formData);
    });
  },

  // Analysis
  analyzeImage: (payload) => apiRequest('/analyze-image', { method: 'POST', body: JSON.stringify(payload) }),
  getAnalysis: (jobId) => apiRequest(`/analysis/${jobId}`),
  updateAnalysisReport: (analysisId, payload) =>
    apiRequest(`/analysis/report/${analysisId}`, { method: 'PATCH', body: JSON.stringify(payload) }),

  // 3D Generation & Avatar
  generateAvatar: (payload) => apiRequest('/generate-avatar', { method: 'POST', body: JSON.stringify(payload) }),
  reconstructGarment: (payload) => apiRequest('/reconstruct-garment', { method: 'POST', body: JSON.stringify(payload) }),
  generateFashionModel: (payload) => apiRequest('/generate-fashion-model', { method: 'POST', body: JSON.stringify(payload) }),
  getGenerationStatus: (jobId) => apiRequest(`/generation-status/${jobId}`),
  cancelGeneration: (jobId) => apiRequest(`/generation-status/${jobId}/cancel`, { method: 'POST' }),
  retryGeneration: (jobId) => apiRequest(`/generation-status/${jobId}/retry`, { method: 'POST' }),
  getModel: (modelId) => apiRequest(`/model/${modelId}`),

  // Customization & Export
  customizeModel: (payload) => apiRequest('/customize-model', { method: 'POST', body: JSON.stringify(payload) }),
  exportModel: (payload) => apiRequest('/export-model', { method: 'POST', body: JSON.stringify(payload) }),

  // Projects & History
  getProjects: () => apiRequest('/projects'),
  createProject: (payload) => apiRequest('/projects', { method: 'POST', body: JSON.stringify(payload) }),
  getProject: (id) => apiRequest(`/projects/${id}`),
  renameProject: (id, projectName) =>
    apiRequest(`/projects/${id}`, { method: 'PATCH', body: JSON.stringify({ project_name: projectName }) }),
  duplicateProject: (id) => apiRequest(`/projects/${id}/duplicate`, { method: 'POST' }),
  deleteProject: (id) => apiRequest(`/projects/${id}`, { method: 'DELETE' }),
  getJobs: () => apiRequest('/jobs'),
};
