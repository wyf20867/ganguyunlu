import axios from 'axios'
import { ElMessage } from 'element-plus'

const http = axios.create({ baseURL: '/api/v1', timeout: 60000 })

function idempotencyKey() {
  if (window.crypto && window.crypto.randomUUID) return window.crypto.randomUUID()
  return `idem-${Date.now()}-${Math.random().toString(16).slice(2)}`
}

http.interceptors.request.use((config) => {
  const token = localStorage.getItem('gangu_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  const method = (config.method || 'get').toLowerCase()
  if (['post', 'put', 'delete', 'patch'].includes(method) && !config.headers['Idempotency-Key']) {
    config.headers['Idempotency-Key'] = idempotencyKey()
  }
  return config
})

http.interceptors.response.use(
  (response) => {
    const body = response.data
    if (body && typeof body === 'object' && 'code' in body) {
      if (body.code !== 0) {
        const err = new Error(body.message || '请求失败')
        err.code = body.code
        err.data = body.data
        err.traceId = body.trace_id
        if (!response.config.silent) ElMessage.error(body.message || '请求失败')
        return Promise.reject(err)
      }
      return body.data
    }
    return body
  },
  (error) => {
    const body = error.response?.data
    // 413 由反代层直接返回，body 通常没有业务 message，
    // 原始文案是英文的 "Request failed with status code 413"，这里补成可读提示。
    const message = error.response?.status === 413
      ? '文件超过服务器上传上限（单文件 20MB），请压缩后重试'
      : (body?.message || error.message || '网络异常')
    if (error.response?.status === 401) {
      localStorage.removeItem('gangu_token')
      localStorage.removeItem('gangu_user')
      if (!window.location.hash.startsWith('#/login')) {
        window.location.hash = '#/login'
        ElMessage.warning('登录已过期，请重新登录')
      }
    } else if (!error.config?.silent) {
      ElMessage.error(message)
    }
    const err = new Error(message)
    err.code = body?.code
    err.data = body?.data
    err.status = error.response?.status
    return Promise.reject(err)
  }
)

export default http
