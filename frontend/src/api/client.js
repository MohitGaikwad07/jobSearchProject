const API_BASE = import.meta.env.VITE_API_BASE_URL || '';

async function request(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  const token = localStorage.getItem('jobpilot_token');
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  let body = options.body;
  if (body && !(body instanceof FormData) && typeof body === 'object') {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(body);
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    body,
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const errData = await res.json();
      message = errData.detail || errData.message || message;
    } catch {
      const text = await res.text().catch(() => '');
      if (text) message = text.slice(0, 200);
    }
    const err = new Error(message);
    err.status = res.status;
    throw err;
  }

  if (res.status === 204) return null;
  return res.json();
}

export const api = {
  // Status & Health
  getHealth: () => request('/api/health'),
  getConfigStatus: () => request('/api/config/status'),

  // Dashboard
  getDashboardStats: () => request('/api/dashboard/stats'),

  // Profile
  getProfile: () => request('/api/profile'),
  updateProfile: (data) => request('/api/profile', { method: 'PUT', body: data }),

  // Gmail OAuth
  getGmailStatus: () => request('/api/gmail/status'),
  getGmailAccounts: () => request('/api/gmail/accounts'),
  getGmailOAuthUrl: () => request('/api/gmail/oauth/url'),
  setDefaultGmail: (id) => request(`/api/gmail/accounts/${id}/default`, { method: 'POST' }),
  disconnectGmail: (id) => request(`/api/gmail/accounts/${id}`, { method: 'DELETE' }),

  // Resumes
  getResumes: () => request('/api/resumes'),
  uploadResume: (resumeType, file) => {
    const fd = new FormData();
    fd.append('resume_type', resumeType);
    fd.append('file', file);
    return request('/api/resumes/upload', { method: 'POST', body: fd });
  },
  deleteResume: (id) => request(`/api/resumes/${id}`, { method: 'DELETE' }),
  getResumeDownloadUrl: (id) => `${API_BASE}/api/resumes/${id}/download`,

  // Applications
  analyzeApplication: ({ pastedText, urlsText, screenshots }) => {
    const fd = new FormData();
    fd.append('pasted_text', pastedText || '');
    fd.append('urls_text', urlsText || '');
    (screenshots || []).forEach((file) => fd.append('screenshots', file));
    return request('/api/applications/analyze', { method: 'POST', body: fd });
  },
  listApplications: ({ search, roleCategory, status } = {}) => {
    const params = new URLSearchParams();
    if (search) params.set('search', search);
    if (roleCategory && roleCategory !== 'all') params.set('role_category', roleCategory);
    if (status && status !== 'all') params.set('status', status);
    const qs = params.toString();
    return request(`/api/applications${qs ? `?${qs}` : ''}`);
  },
  getApplication: (id) => request(`/api/applications/${id}`),
  updateApplication: (id, data) => request(`/api/applications/${id}`, { method: 'PATCH', body: data }),
  deleteApplication: (id) => request(`/api/applications/${id}`, { method: 'DELETE' }),
  suggestFollowUp: (id) => request(`/api/applications/${id}/follow-up/draft`, { method: 'POST' }),

  // Drafts, Switching, Approval & Send
  updateDraft: (id, data) => request(`/api/applications/${id}/draft`, { method: 'PUT', body: data }),
  switchResume: (id, resumeId, regenerateDraft = true) =>
    request(`/api/applications/${id}/switch-resume`, {
      method: 'POST',
      body: { resume_id: resumeId, regenerate_draft: regenerateDraft },
    }),
  regenerateEmail: (id) => request(`/api/applications/${id}/regenerate`, { method: 'POST' }),
  cancelApplication: (id) => request(`/api/applications/${id}/cancel`, { method: 'POST' }),
  approveAndSend: (id, payload) =>
    request(`/api/applications/${id}/approve-send`, { method: 'POST', body: payload }),
};
