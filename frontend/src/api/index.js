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
  history: (recordId) => http.get(`/inspections/${recordId}/history`),
  uploadTrack: (formData) => http.post('/inspections/upload-track', formData),
  uploadPhotos: (formData) => http.post('/inspections/upload-photos', formData),
  photoUrl: (name) => {
    const token = localStorage.getItem('gangu_token') || ''
    return `${http.defaults.baseURL}/inspections/photos/${encodeURIComponent(name)}?token=${encodeURIComponent(token)}`
  }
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
  sessions: (params = {}) => http.get('/agent/sessions', { params }),
  deleteSession: (sessionNo) => http.delete(`/agent/sessions/${sessionNo}`),
  sessionDetail: (sessionNo) => http.get(`/agent/sessions/${encodeURIComponent(sessionNo)}`),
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

export const platformApi = {
  // 模型服务管理
  providerPresets: () => http.get('/models/presets'),
  providers: () => http.get('/models/providers'),
  createProvider: (payload) => http.post('/models/providers', payload),
  updateProvider: (id, payload) => http.put(`/models/providers/${id}`, payload),
  removeProvider: (id) => http.delete(`/models/providers/${id}`),
  setDefaultProvider: (id) => http.post(`/models/providers/${id}/default`),
  testProvider: (id) => http.post(`/models/providers/${id}/test`),
  // 智能体编排（表单配置）
  getOrchestration: () => http.get('/orchestration'),
  saveOrchestration: (payload) => http.put('/orchestration', payload),
  // 问答评估
  evalCases: () => http.get('/rag-eval/cases'),
  createCase: (payload) => http.post('/rag-eval/cases', payload),
  updateCase: (id, payload) => http.put(`/rag-eval/cases/${id}`, payload),
  removeCase: (id) => http.delete(`/rag-eval/cases/${id}`),
  seedCases: () => http.post('/rag-eval/seed'),
  runEval: (payload) => http.post('/rag-eval/run', payload, { timeout: 300000 }),
  startEvalJob: (payload) => http.post('/rag-eval/run/jobs', payload),
  evalJob: (jobId) => http.get(`/rag-eval/run/jobs/${jobId}`),
  evalRuns: (params = {}) => http.get('/rag-eval/runs', { params }),
  evalRun: (runNo) => http.get(`/rag-eval/runs/${runNo}`),
  evalReview: (runNo, review) => http.put(`/rag-eval/runs/${runNo}/review`, { review })
}

// 智能体可视化编排（画布方案 / 可执行 DAG）
export const flowApi = {
  getFlow: (flowId) => http.get('/flow', { params: flowId ? { flow_id: flowId } : {} }),
  listFlows: () => http.get('/flow/list'),
  tools: () => http.get('/flow/tools'),
  saveFlow: (payload) => http.put('/flow', payload),
  activateFlow: (id) => http.post('/flow/activate', { id }),
  deleteFlow: (flowId) => http.delete(`/flow/${flowId}`),
  validateFlow: (payload) => http.post('/flow/validate', payload),
  runFlow: (payload) => http.post('/flow/run', payload, { timeout: 150000 })
}
