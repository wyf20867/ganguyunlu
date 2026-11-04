import http from './http'

export const authApi = {
  login: (payload) => http.post('/auth/login', payload, { silent: true }),
  me: () => http.get('/auth/me'),
  refresh: () => http.post('/auth/refresh')
}

export const routeApi = {
  list: () => http.get('/routes'),
  elements: (routeCode, params = {}) => http.get(`/routes/${routeCode}/elements`, { params }),
  detail: (elementId) => http.get(`/elements/${elementId}`),
  history: (elementId) => http.get(`/elements/${elementId}/history`)
}

export const analyticsApi = {
  pci: (params = {}) => http.get('/analytics/pci', { params })
}

export const inspectionApi = {
  list: (params = {}) => http.get('/inspections', { params }),
  pendingAttach: (params = {}) => http.get('/inspections/pending-attach', { params }),
  detail: (recordId) => http.get(`/inspections/${recordId}`),
  create: (payload) => http.post('/inspections', payload),
  extract: (recordId, params = {}) => http.post(`/inspections/${recordId}/extract`, null, { params }),
  attach: (recordId, params = {}) => http.post(`/inspections/${recordId}/attach`, null, { params }),
  confirm: (recordId, payload) => http.put(`/inspections/${recordId}/confirm`, payload),
  reject: (recordId, payload) => http.put(`/inspections/${recordId}/reject`, payload),
  history: (recordId) => http.get(`/inspections/${recordId}/history`)
}

export const planApi = {
  list: (params = {}) => http.get('/plans', { params }),
  suggest: (payload) => http.post('/plans/suggest', payload),
  review: (planId, payload) => http.put(`/plans/${planId}/review`, payload)
}

export const orderApi = {
  list: (params = {}) => http.get('/work-orders', { params }),
  detail: (orderNo) => http.get(`/work-orders/${orderNo}`),
  create: (payload) => http.post('/work-orders', payload),
  updateStatus: (orderNo, payload) => http.put(`/work-orders/${orderNo}/status`, payload)
}

export const dashboardApi = {
  overview: (params = {}) => http.get('/dashboard/overview', { params })
}

export const knowledgeApi = {
  stats: () => http.get('/knowledge/stats'),
  modelHealth: (deep = true) => http.get('/knowledge/model-health', { params: { deep } }),
  search: (payload) => http.post('/knowledge/search', payload),
  ask: (payload) => http.post('/knowledge/ask', payload),
  files: (params = {}) => http.get('/knowledge/files', { params }),
  upload: (formData) => http.post('/knowledge/files', formData),
  update: (fileNo, formData) => http.put(`/knowledge/files/${fileNo}`, formData),
  chunks: (fileNo, params = {}) => http.get(`/knowledge/files/${fileNo}/chunks`, { params }),
  reindex: (fileNo) => http.post(`/knowledge/files/${fileNo}/reindex`),
  remove: (fileNo) => http.delete(`/knowledge/files/${fileNo}`),
  clauses: (params = {}) => http.get('/knowledge/clauses', { params }),
  evalReport: () => http.get('/knowledge/eval')
}

export const agentApi = {
  tools: () => http.get('/agent/tools'),
  modelHealth: (deep = true) => http.get('/agent/model-health', { params: { deep } }),
  run: (payload) => http.post('/agent/run', payload, { timeout: 150000 }),
  runs: (params = {}) => http.get('/agent/runs', { params }),
  detail: (runNo) => http.get(`/agent/runs/${runNo}`)
}

export const systemApi = {
  users: (params = {}) => http.get('/system/users', { params }),
  createUser: (payload) => http.post('/system/users', payload),
  updateUser: (userId, payload) => http.put(`/system/users/${userId}`, payload),
  removeUser: (userId) => http.delete(`/system/users/${userId}`),
  auditLogs: (params = {}) => http.get('/system/audit-logs', { params })
}

export const exportApi = {
  monthlyReport: (payload) => http.post('/exports/monthly-report', payload),
  download: (filename) => http.get(`/exports/download/${encodeURIComponent(filename)}`, { responseType: 'blob' })
}
