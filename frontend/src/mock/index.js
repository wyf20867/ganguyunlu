/**
 * 纯静态演示用 API mock。
 * 仅当 VITE_DEMO=1 时由 main.js 安装，拦截 window.fetch 下所有 /api/v1/* 请求。
 * 种子来自真实数据库导出（src/mock/seed.json），写操作真正修改内存并增量持久化到 localStorage。
 */
import seed from './seed.json'

const VERSION = 1
const STORAGE_KEY = 'gangu_demo_state_v1'
const API_PREFIX = '/api/v1'
const USE_STORAGE = typeof window !== 'undefined' && !!window.localStorage

const DISTRESS_TYPES = ['裂缝类', '坑槽', '车辙', '松散', '沉陷', '泛油', '修补不良', '其他']
const LEVEL_COLOR = { 优: '#52C41A', 良: '#95DE64', 中: '#FAAD14', 次: '#FF7A45', 差: '#FF4D4F', unknown: '#BFBFBF' }
const LEVELS = ['优', '良', '中', '次', '差']

const PASSWORDS = {
  admin: 'admin12345',
  tech01: 'demo1234',
  tech02: 'demo1234',
  approver01: 'demo1234',
  approver02: 'demo1234',
  viewer01: 'demo1234'
}

const ACTION_LABELS = {
  login: '用户登录', agent_run: '智能问答', delete_session: '删除问答会话',
  create_inspection: '新增巡查记录', extract: '智能抽取', upload_track: '上传轨迹文件',
  upload_photos: '上传现场照片', attach: '挂接路段单元', confirm: '确认入库',
  reject: '退回记录', delete_inspection: '删除巡查记录', suggest: '生成养护建议',
  review_plan: '复核养护计划', approve: '审核通过', reject_plan: '退回建议',
  force_manual: '强制人工复核', create_work_order: '新建工单', work_order_status: '更新工单状态',
  export: '导出报表', create_user: '新增用户', update_user: '编辑用户', delete_user: '删除用户',
  upload_knowledge: '上传知识文档', delete_knowledge: '删除知识文档', reindex_knowledge: '重建索引'
}
const BIZ_LABELS = {
  operation: '系统操作', plan: '养护计划', record: '巡查记录', inspection: '巡查记录',
  work_order: '工单', user: '用户管理', knowledge: '知识库'
}

const AGENT_TOOLS = [
  { name: 'search_knowledge', description: '检索内置规范条文与上传资料', parameters: { query: '检索关键词', top_k: '返回条数' }, roles: ['admin', 'technician', 'approver', 'viewer'] },
  { name: 'search_knowledge_rag', description: '融合 BM25 与向量召回的增强检索', parameters: { query: '检索关键词', top_k: '返回条数' }, roles: ['admin', 'technician', 'approver', 'viewer'] },
  { name: 'query_route_health', description: '查询路线 PCI 均值、极值与等级分布', parameters: { route_code: '路线编码' }, roles: ['admin', 'technician', 'approver', 'viewer'] },
  { name: 'get_element_detail', description: '查询单个路段单元的病害与历史', parameters: { element_id: '单元编码' }, roles: ['admin', 'technician', 'approver', 'viewer'] },
  { name: 'query_weather', description: '查询指定地区逐日天气', parameters: { city: '城市', days: '天数' }, roles: ['admin', 'technician', 'approver', 'viewer'] },
  { name: 'query_weather_alert', description: '查询生效中的气象灾害预警', parameters: { city: '城市' }, roles: ['admin', 'technician', 'approver', 'viewer'] },
  { name: 'query_rain_nowcast', description: '查询未来两小时分钟级降水', parameters: { city: '城市' }, roles: ['admin', 'technician', 'approver', 'viewer'] },
  { name: 'web_search', description: '联网检索公开资料', parameters: { query: '检索词', max_results: '最大结果数' }, roles: ['admin', 'technician', 'approver', 'viewer'] },
  { name: 'query_inspections', description: '按路线与状态查询巡查记录', parameters: { route_code: '路线编码', status: '状态', limit: '条数' }, roles: ['admin', 'technician', 'approver'] },
  { name: 'calculate_metrics', description: '计算工单闭环率与贯通时延', parameters: { window_days: '统计窗口天数' }, roles: ['admin', 'approver'] }
]

const FLOW_TOOLS = [
  { value: 'search_knowledge', label: '规范检索' },
  { value: 'query_route_health', label: '路况健康' },
  { value: 'query_inspections', label: '巡查记录' },
  { value: 'calculate_metrics', label: '闭环指标' },
  { value: 'get_element_detail', label: '路段单元' },
  { value: 'query_weather', label: '逐日天气' },
  { value: 'query_weather_alert', label: '气象预警' },
  { value: 'query_rain_nowcast', label: '短临降水' },
  { value: 'web_search', label: '联网搜索' }
]

// ---------------- 数据工具 ----------------
function clone(value) {
  return JSON.parse(JSON.stringify(value))
}

function parseJsonField(value, fallback) {
  if (value == null || value === '') return fallback
  if (typeof value === 'object') return value
  try { return JSON.parse(value) } catch (e) { return fallback }
}

function round1(n) {
  return n == null || Number.isNaN(Number(n)) ? null : Math.round(Number(n) * 10) / 10
}
function round2(n) {
  return n == null || Number.isNaN(Number(n)) ? null : Math.round(Number(n) * 100) / 100
}
function mean(list) {
  const nums = list.map(Number).filter((n) => !Number.isNaN(n))
  return nums.length ? nums.reduce((a, b) => a + b, 0) / nums.length : null
}
function median(list) {
  const nums = list.map(Number).filter((n) => !Number.isNaN(n)).sort((a, b) => a - b)
  if (!nums.length) return null
  const mid = Math.floor(nums.length / 2)
  return nums.length % 2 ? nums[mid] : (nums[mid - 1] + nums[mid]) / 2
}
function pad(n) { return String(n).padStart(2, '0') }
function nowIso() {
  const d = new Date()
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`
}
function nowSpace() { return nowIso().replace('T', ' ') }
function fmtIso(value) {
  if (value == null || value === '') return null
  return String(value).replace(' ', 'T').slice(0, 19)
}
function fmtSpace(value) {
  if (value == null || value === '') return null
  return String(value).replace('T', ' ').slice(0, 19)
}
function toTs(value) {
  if (!value) return 0
  const text = String(value).replace(' ', 'T').replace(/(\.\d{3})\d+/, '$1')
  const ts = new Date(text).getTime()
  return Number.isNaN(ts) ? 0 : ts
}
function monthOf(value) {
  return value ? String(value).replace(' ', 'T').slice(0, 7) : ''
}
function addMonths(month, offset) {
  const [y, m] = String(month).split('-').map(Number)
  const d = new Date(y, (m - 1) + offset, 1)
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}`
}
function nextId(list) {
  return list.reduce((max, row) => Math.max(max, Number(row.id) || 0), 0) + 1
}
function pciLevel(value) {
  if (value == null || Number.isNaN(Number(value))) return 'unknown'
  const n = Number(value)
  if (n >= 90) return '优'
  if (n >= 80) return '良'
  if (n >= 70) return '中'
  if (n >= 60) return '次'
  return '差'
}
function stkRange(el) {
  return `${el.start_stk || ''}-${el.end_stk || ''}`
}

// ---------------- 种子 → 内存态 ----------------
const state = {
  users: clone(seed.t_user),
  routes: clone(seed.t_route),
  elements: seed.t_route_element.map((row) => ({ ...row, geometry: parseJsonField(row.geometry, null) })),
  records: clone(seed.t_inspection_record),
  items: seed.t_inspection_item.map((row) => ({
    ...row,
    quantity: parseJsonField(row.quantity, null),
    spec_ref: parseJsonField(row.spec_ref, null)
  })),
  plans: seed.t_maintenance_plan.map((row) => ({ ...row, spec_ref: parseJsonField(row.spec_ref, null) })),
  orders: clone(seed.t_work_order),
  knowledgeFiles: clone(seed.t_knowledge_file),
  clauses: clone(seed.t_knowledge_doc),
  chunks: clone(seed.t_knowledge_chunk),
  agentRuns: seed.t_agent_run.map((row) => ({ ...row, citations: parseJsonField(row.citations, []) })),
  agentSteps: seed.t_agent_step.map((row) => ({
    ...row,
    tool_input: parseJsonField(row.tool_input, null),
    tool_output: parseJsonField(row.tool_output, null)
  })),
  evalCases: clone(seed.t_eval_case),
  evalRuns: seed.t_eval_run.map((row) => ({ ...row, detail: parseJsonField(row.detail, []) })),
  flows: seed.t_agent_flow.map((row) => ({
    ...row,
    nodes: parseJsonField(row.nodes_json, []),
    edges: parseJsonField(row.edges_json, [])
  })),
  providers: clone(seed.t_model_provider),
  orchestration: {
    ...seed.t_orchestration_config[0],
    graph: parseJsonField(seed.t_orchestration_config[0].graph_json, null)
  },
  multiRuns: seed.t_multi_agent_run.map((row) => ({
    ...row,
    plan: parseJsonField(row.plan, null),
    blackboard: parseJsonField(row.blackboard, {}),
    citations: parseJsonField(row.citations, [])
  })),
  multiSteps: seed.t_multi_agent_step.map((row) => ({
    ...row,
    tool_trace: parseJsonField(row.tool_trace, []),
    citations: parseJsonField(row.citations, []),
    result_brief_obj: parseJsonField(row.result_brief, null),
    depends_on_list: (() => {
      const parsed = parseJsonField(row.depends_on, null)
      if (Array.isArray(parsed)) return parsed
      return String(row.depends_on || '').split(',').map((s) => s.trim()).filter(Boolean)
    })()
  })),
  reviewLogs: clone(seed.t_review_log),
  operationLogs: clone(seed.t_operation_log),
  extras: {
    extractions: {},
    attaches: {},
    heavyFirst: {},
    simulateFail: {},
    auditExtra: [],
    mcpFrames: [],
    evalJobs: {}
  },
  dirty: {},
  deleted: {}
}

const TABLE_META = {
  users: { arr: 'users', key: 'id' },
  records: { arr: 'records', key: 'record_id' },
  items: { arr: 'items', key: 'item_id' },
  plans: { arr: 'plans', key: 'id' },
  orders: { arr: 'orders', key: 'order_no' },
  knowledgeFiles: { arr: 'knowledgeFiles', key: 'file_no' },
  chunks: { arr: 'chunks', key: 'chunk_no' },
  evalCases: { arr: 'evalCases', key: 'id' },
  evalRuns: { arr: 'evalRuns', key: 'run_no' },
  agentRuns: { arr: 'agentRuns', key: 'run_no' },
  agentSteps: { arr: 'agentSteps', key: 'id' },
  multiRuns: { arr: 'multiRuns', key: 'id' },
  multiSteps: { arr: 'multiSteps', key: 'id' },
  providers: { arr: 'providers', key: 'id' },
  flows: { arr: 'flows', key: 'id' },
  reviewLogs: { arr: 'reviewLogs', key: 'id' }
}

function upsert(table, row) {
  const meta = TABLE_META[table]
  if (!meta) return
  const arr = state[meta.arr]
  const key = String(row[meta.key])
  const idx = arr.findIndex((item) => String(item[meta.key]) === key)
  if (idx >= 0) arr[idx] = row
  else arr.push(row)
}

function markDirty(table, row) {
  const meta = TABLE_META[table]
  if (!meta) return
  if (!state.dirty[table]) state.dirty[table] = {}
  state.dirty[table][String(row[meta.key])] = row
}

function markDeleted(table, key) {
  if (!TABLE_META[table]) return
  if (!state.deleted[table]) state.deleted[table] = []
  if (!state.deleted[table].includes(String(key))) state.deleted[table].push(String(key))
}

function persist() {
  if (!USE_STORAGE) return
  const payload = {
    v: VERSION,
    rows: state.dirty,
    deleted: state.deleted,
    extras: {
      extractions: state.extras.extractions,
      attaches: state.extras.attaches,
      heavyFirst: state.extras.heavyFirst,
      simulateFail: state.extras.simulateFail,
      auditExtra: state.extras.auditExtra,
      mcpFrames: state.extras.mcpFrames.slice(-80),
      photos: state.extras.photos || {}
    },
    orchestration: state.orchestration
  }
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(payload))
  } catch (e) {
    // 极端情况下配额不足：丢弃体积较大的运行时审计与帧记录再试一次
    try {
      payload.extras.auditExtra = []
      payload.extras.mcpFrames = []
      localStorage.setItem(STORAGE_KEY, JSON.stringify(payload))
    } catch (e2) { /* 演示模式允许降级为纯内存 */ }
  }
}

function restore() {
  if (!USE_STORAGE) return
  let saved = null
  try { saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || 'null') } catch (e) { saved = null }
  if (!saved || saved.v !== VERSION) {
    if (saved) localStorage.removeItem(STORAGE_KEY)
    return
  }
  for (const table of Object.keys(saved.rows || {})) {
    for (const row of Object.values(saved.rows[table])) upsert(table, row)
  }
  for (const table of Object.keys(saved.deleted || {})) {
    const meta = TABLE_META[table]
    if (!meta) continue
    const removed = new Set((saved.deleted[table] || []).map(String))
    state[meta.arr] = state[meta.arr].filter((row) => !removed.has(String(row[meta.key])))
  }
  if (saved.extras) {
    Object.assign(state.extras, saved.extras)
    state.extras.evalJobs = {}
  }
  if (saved.orchestration) state.orchestration = saved.orchestration
}
restore()

// ---------------- 查询辅助 ----------------
function activeUserFromToken(token) {
  const match = /^demo-(.+)-(\d+)$/.exec(String(token || ''))
  if (!match) return null
  return state.users.find((u) => u.username === match[1] && !u.is_deleted) || null
}

function currentUser(headers) {
  const auth = headers && (headers.get ? headers.get('authorization') : headers.Authorization)
  let token = ''
  if (auth) token = String(auth).replace(/^Bearer\s+/i, '')
  if (!token && USE_STORAGE) token = localStorage.getItem('gangu_token') || ''
  let user = activeUserFromToken(token)
  if (!user && USE_STORAGE) {
    try { user = JSON.parse(localStorage.getItem('gangu_user') || 'null') } catch (e) { user = null }
    if (user) user = state.users.find((u) => u.id === user.id) || null
  }
  return user || state.users.find((u) => u.username === 'admin') || state.users[0]
}

function userOut(user) {
  if (!user) return null
  return {
    id: user.id,
    username: user.username,
    real_name: user.real_name,
    role: user.role,
    station_code: user.station_code,
    phone: user.phone,
    status: user.status,
    created_at: fmtIso(user.created_at)
  }
}

function aliveRecords() {
  return state.records.filter((r) => !r.is_deleted)
}

function recordOut(row) {
  return {
    id: row.id,
    record_id: row.record_id,
    route_code: row.route_code || '',
    raw_text: row.raw_text,
    stk_raw: row.stk_raw,
    inspector: row.inspector,
    inspect_time: fmtIso(row.inspect_time),
    photo_count: row.photo_count || 0,
    track_file: row.track_file,
    status: row.status,
    confidence: row.confidence,
    need_manual: row.need_manual || 0,
    created_at: fmtIso(row.created_at),
    updated_at: fmtIso(row.updated_at)
  }
}

function elementOut(el) {
  return {
    element_id: el.element_id,
    route_code: el.route_code,
    start_stk: el.start_stk,
    end_stk: el.end_stk,
    component_type: el.component_type,
    seq: el.seq,
    lrs_start: el.lrs_start,
    lrs_end: el.lrs_end,
    geom_type: el.geom_type,
    geometry: el.geometry,
    pci_value: el.pci_value,
    created_at: fmtIso(el.created_at),
    pci_level: pciLevel(el.pci_value),
    risk_color: LEVEL_COLOR[pciLevel(el.pci_value)] || LEVEL_COLOR.unknown
  }
}

function elementById(id) {
  return state.elements.find((el) => el.element_id === id) || null
}

function routeByCode(code) {
  return state.routes.find((r) => r.route_code === code) || null
}

function elementsOfRoute(code, type) {
  return state.elements.filter((el) => el.route_code === code && (!type || el.component_type === type))
}

function routeOut(route) {
  return {
    route_code: route.route_code,
    route_name: route.route_name,
    start_stk: route.start_stk,
    end_stk: route.end_stk,
    length_km: route.length_km,
    pavement_type: route.pavement_type,
    admin_unit: route.admin_unit,
    status: route.status
  }
}

function distributionOf(elements) {
  const dist = {}
  for (const el of elements) {
    if (el.pci_value == null) continue
    const level = pciLevel(el.pci_value)
    dist[level] = (dist[level] || 0) + 1
  }
  return dist
}

function routeOverview(route) {
  const pavement = elementsOfRoute(route.route_code, 'PAVEMENT')
  const pcis = pavement.map((el) => el.pci_value).filter((v) => v != null)
  return {
    route: route.route_name,
    route_code: route.route_code,
    pavement_units: pavement.length,
    pci_avg: round1(mean(pcis)),
    pci_min: pcis.length ? Math.min(...pcis) : null,
    pci_max: pcis.length ? Math.max(...pcis) : null,
    distribution: distributionOf(pavement)
  }
}

function itemOut(item) {
  return {
    item_id: item.item_id,
    record_id: item.record_id,
    element_id: item.element_id,
    attach_method: item.attach_method,
    attach_confidence: item.attach_confidence,
    stk: item.stk,
    distress_type: item.distress_type,
    severity: item.severity,
    quantity: item.quantity,
    spec_ref: item.spec_ref,
    confirmed_by: item.confirmed_by,
    confirmed_at: fmtIso(item.confirmed_at)
  }
}

function itemsOfRecord(recordId) {
  return state.items.filter((item) => item.record_id === recordId)
}

function confirmedItems() {
  const confirmedIds = new Set(aliveRecords().filter((r) => r.status === 2).map((r) => r.record_id))
  return state.items.filter((item) => confirmedIds.has(item.record_id))
}

function topDistressOf(elementIds) {
  const ids = elementIds ? new Set(elementIds) : null
  const counts = {}
  let total = 0
  for (const item of confirmedItems()) {
    if (ids && !ids.has(item.element_id)) continue
    counts[item.distress_type] = (counts[item.distress_type] || 0) + 1
    total += 1
  }
  return Object.entries(counts)
    .map(([type, count]) => ({ type, count, ratio: total ? round2(count / total) : 0 }))
    .sort((a, b) => b.count - a.count)
    .slice(0, 3)
}

function latestRecordDay() {
  const times = aliveRecords().map((r) => r.inspect_time).filter(Boolean).sort()
  return times.length ? String(times[times.length - 1]).replace(' ', 'T').slice(0, 10) : nowIso().slice(0, 10)
}

function latestDataTime() {
  // 以工单活动时间作为闭环统计基准，避免新增巡查记录把窗口推到“今天”导致历史工单全部落空
  let max = 0
  for (const o of state.orders) max = Math.max(max, toTs(o.dispatched_at), toTs(o.finished_at), toTs(o.created_at))
  if (!max) {
    for (const r of aliveRecords()) max = Math.max(max, toTs(r.inspect_time))
  }
  return max || Date.now()
}

function leadTimeOf(order) {
  if (!order) return null
  const record = state.records.find((r) => r.record_id === order.record_id)
  if (!record || !order.created_at) return null
  const diff = toTs(order.created_at) - toTs(record.inspect_time)
  return diff > 0 ? round1(diff / 3600000) : null
}

function orderOut(order) {
  const element = elementById(order.element_id)
  return {
    id: order.id,
    order_no: order.order_no,
    record_id: order.record_id,
    element_id: order.element_id,
    route_code: element ? element.route_code : null,
    plan_id: order.plan_id,
    distress_type: order.distress_type,
    severity: order.severity,
    assignee: order.assignee,
    status: order.status,
    dispatched_at: fmtSpace(order.dispatched_at),
    finished_at: fmtSpace(order.finished_at),
    receipt_no: order.receipt_no,
    cost_yuan: order.cost_yuan,
    created_at: fmtSpace(order.created_at),
    lead_time_hours: leadTimeOf(order)
  }
}

function planOut(plan) {
  return {
    id: plan.id,
    plan_no: plan.plan_no,
    route_code: plan.route_code,
    element_id: plan.element_id,
    plan_month: plan.plan_month,
    pci_value: plan.pci_value,
    top_distress: plan.top_distress,
    suggestion: plan.suggestion,
    spec_ref: plan.spec_ref,
    priority: plan.priority,
    status: plan.status,
    reviewer_id: plan.reviewer_id,
    review_comment: plan.review_comment,
    published_at: fmtSpace(plan.published_at),
    created_at: fmtSpace(plan.created_at)
  }
}

function llmInfo() {
  const provider = state.providers.find((p) => p.is_default && p.enabled && !p.is_deleted)
    || state.providers.find((p) => p.enabled && !p.is_deleted)
    || state.providers[0]
  return {
    enabled: true,
    provider: provider ? provider.vendor : null,
    model: provider ? provider.model : null,
    provider_name: provider ? provider.name : null
  }
}

function knowledgeStats() {
  const chunks = state.chunks.filter((c) => !c.is_deleted)
  const clause = chunks.filter((c) => c.doc_id != null).length
  const files = state.knowledgeFiles.filter((f) => !f.is_deleted)
  const docs = new Set(state.clauses.filter((c) => !c.is_deleted).map((c) => c.doc_code))
  return {
    files: files.length,
    chunks: { total: chunks.length, clause, uploaded: chunks.length - clause },
    docs: docs.size,
    clauses: state.clauses.filter((c) => !c.is_deleted).length,
    embedding: 'local-hash',
    dim: 512,
    llm_enabled: llmInfo().enabled,
    llm_model: llmInfo().model,
    llm_provider: llmInfo().provider
  }
}

function loopMetrics(windowDays) {
  const days = Number(windowDays) > 0 ? Number(windowDays) : 30
  const anchor = latestDataTime()
  const from = anchor - days * 86400000
  const eligible = state.orders.filter((o) => {
    if (o.status === 2) return false
    if (!['中', '重'].includes(o.severity)) return false
    return toTs(o.dispatched_at || o.created_at) >= from
  })
  const finished = eligible.filter((o) => o.status === 1 && o.receipt_no)
  const finishedAll = state.orders.filter((o) => o.status === 1)
  const leads = finishedAll.map(leadTimeOf).filter((v) => v != null)
  const rate = eligible.length ? finished.length / eligible.length : 0
  return {
    loop_rate: round2(rate),
    loop_rate_percent: round1(rate * 100),
    eligible_count: eligible.length,
    finished_count: finished.length,
    lead_time_hours: round1(median(leads)),
    window_days: days,
    finished_all: finishedAll.length,
    lead_time_samples: leads.length
  }
}

// ---------------- HTTP 响应 ----------------
function traceId() {
  let out = ''
  const chars = 'abcdef0123456789'
  for (let i = 0; i < 16; i += 1) out += chars[Math.floor(Math.random() * chars.length)]
  return out
}

function jsonResponse(payload, status = 200, extraHeaders) {
  return new Response(JSON.stringify(payload), {
    status,
    headers: {
      'Content-Type': 'application/json; charset=utf-8',
      'X-Trace-Id': traceId(),
      ...(extraHeaders || {})
    }
  })
}

function ok(data, status = 200) {
  return jsonResponse({ code: 0, message: 'ok', data }, status)
}

function fail(httpStatus, code, message, data = null) {
  return jsonResponse({ code, message, data, trace_id: traceId() }, httpStatus)
}

function notFound() {
  return fail(404, 4004, '接口不存在', null)
}

function paginate(list, query, defaultSize = 20, maxSize = 100) {
  const page = Math.max(1, Number(query.get('page') || 1) || 1)
  const rawSize = Number(query.get('page_size') || defaultSize) || defaultSize
  const pageSize = Math.max(1, Math.min(maxSize, rawSize))
  const start = (page - 1) * pageSize
  return { total: list.length, page, page_size: pageSize, list: list.slice(start, start + pageSize) }
}

// ---------------- 文本抽取 / 检索 ----------------
function clauseForDistress(type) {
  return state.clauses.find((c) => !c.is_deleted && String(c.distress_types || '').split(',').includes(type))
    || state.clauses.find((c) => !c.is_deleted && String(c.content || '').includes(type))
    || null
}

function specRefOf(clause) {
  if (!clause) return null
  return { code: clause.doc_code, clause: clause.clause_no, version: clause.version }
}

function parseRawText(text) {
  const raw = String(text || '')
  const routeMatch = raw.match(/\b([XGZSxgsz]\d{3})\b/)
  const stkMatch = raw.match(/K\d+\+\d+/i)
  let distress = ''
  if (raw.includes('裂缝')) distress = '裂缝类'
  else {
    distress = DISTRESS_TYPES.find((t) => raw.includes(t)) || ''
  }
  let severity = '中'
  if (/严重|重度|较重/.test(raw)) severity = '重'
  else if (/轻微|轻度/.test(raw)) severity = '轻'
  else if (/中等|一般/.test(raw)) severity = '中'

  const num = (re) => {
    const m = raw.match(re)
    return m ? Number(m[1]) : null
  }
  const quantity = {
    length_m: num(/长\s*(?:约)?\s*([\d.]+)\s*(?:米|m)/),
    width_mm: num(/宽\s*(?:约)?\s*([\d.]+)\s*(?:毫米|mm)/),
    area_m2: num(/面积\s*(?:约)?\s*([\d.]+)\s*(?:平方米|平米|㎡|m2)/),
    depth_mm: num(/(?:深度|深)\s*(?:约)?\s*([\d.]+)\s*(?:毫米|mm)/)
  }
  const clause = clauseForDistress(distress)
  return {
    route_code: routeMatch ? routeMatch[1].toUpperCase() : '',
    stk: stkMatch ? stkMatch[0].toUpperCase() : '',
    distress_type: distress || '其他',
    severity,
    quantity,
    spec_ref: specRefOf(clause),
    suggestion: clause
      ? `依据 ${clause.doc_code} 第 ${clause.clause_no} 条处置，${String(clause.content || '').slice(0, 60)}`
      : null
  }
}

function buildExtraction(record) {
  const cached = state.extras.extractions[record.record_id]
  if (cached) return cached
  const items = itemsOfRecord(record.record_id)
  if (items.length) {
    const item = items[items.length - 1]
    const fields = {
      route_code: record.route_code || '',
      stk: item.stk,
      distress_type: item.distress_type,
      severity: item.severity,
      quantity: item.quantity || { length_m: null, width_mm: null, area_m2: null, depth_mm: null },
      spec_ref: item.spec_ref,
      suggestion: null
    }
    return {
      record_id: record.record_id,
      fields,
      confidence: record.confidence == null ? 0.93 : record.confidence,
      need_manual: Boolean(record.need_manual),
      manual_reasons: record.need_manual ? ['severity_heavy'] : [],
      clause_matched: Boolean(item.spec_ref),
      engine: 'rule'
    }
  }
  if (record.status === 0) return null
  const parsed = parseRawText(record.raw_text)
  if (!parsed.stk) return null
  return {
    record_id: record.record_id,
    fields: parsed,
    confidence: record.confidence == null ? 0.86 : record.confidence,
    need_manual: Boolean(record.need_manual),
    manual_reasons: record.need_manual ? ['confidence_lt_0.75'] : [],
    clause_matched: Boolean(parsed.spec_ref),
    engine: 'rule'
  }
}

function tokenizeQuery(query) {
  const terms = String(query || '').toLowerCase()
    .split(/[\s,，。.？?、；;：:!！()（）【】\[\]"'“”]+/)
    .map((t) => t.trim())
    .filter((t) => t.length >= 2)
  return [...new Set(terms)].slice(0, 12)
}

function searchChunks(query, topK = 5, distressType) {
  const limit = Math.max(1, Math.min(20, Number(topK) || 5))
  const terms = tokenizeQuery(query)
  if (String(query || '').trim()) terms.push(String(query).toLowerCase())
  const scored = []
  for (const chunk of state.chunks) {
    if (chunk.is_deleted) continue
    const text = String(chunk.content || '').toLowerCase()
    let score = 0
    for (const term of terms) {
      if (term && text.includes(term)) score += term.length >= 3 ? 0.16 : 0.11
    }
    if (distressType && text.includes(String(distressType))) score += 0.14
    if (chunk.doc_id != null) score += 0.04
    if (score > 0.08) scored.push({ chunk, score })
  }
  scored.sort((a, b) => b.score - a.score || String(a.chunk.chunk_no).localeCompare(String(b.chunk.chunk_no)))
  const picked = scored.slice(0, limit)
  if (picked.length < Math.min(limit, 3)) {
    for (const chunk of state.chunks) {
      if (picked.length >= Math.min(limit, 3)) break
      if (chunk.is_deleted || chunk.doc_id == null) continue
      if (picked.some((p) => p.chunk.chunk_no === chunk.chunk_no)) continue
      picked.push({ chunk, score: 0.22 })
    }
  }
  return picked.map((entry, index) => {
    const chunk = entry.chunk
    const score = round2(Math.min(0.95, 0.34 + entry.score - index * 0.03))
    return {
      chunk_no: chunk.chunk_no,
      content: String(chunk.content || '').slice(0, 900),
      source_name: chunk.source_name,
      doc_code: chunk.doc_code,
      clause_no: chunk.clause_no,
      page_no: chunk.page_no,
      score,
      bm25_score: round2(score * 0.62),
      vector_score: round2(score * 0.48),
      effective_date: chunk.effective_date,
      source_type: chunk.doc_id != null ? 'clause' : 'upload'
    }
  })
}

function answerFromHits(question, hits) {
  if (!hits.length) {
    return '现有资料不足以回答该问题。建议补充上传相关养护技术资料或规范条文后再试。'
  }
  const lines = [`围绕“${question}”，知识库检索到以下依据：`]
  hits.forEach((hit, index) => {
    const source = [hit.source_name, hit.clause_no ? `第 ${hit.clause_no} 条` : ''].filter(Boolean).join(' ')
    const text = String(hit.content || '').replace(/\s+/g, ' ').trim()
    lines.push(`${index + 1}. 《${source}》：${text.slice(0, 110)}`)
  })
  lines.push('处置时应结合病害范围、交通组织与作业安全要求复核，并按规定留存巡查与施工记录。')
  return lines.join('\n')
}

function citationsFromHits(hits) {
  return hits.map((hit) => ({
    source: hit.source_name,
    doc_code: hit.doc_code,
    clause_no: hit.clause_no,
    score: hit.score,
    chunk_no: hit.chunk_no,
    quote: String(hit.content || '').slice(0, 120),
    content: hit.content
  }))
}

// ---------------- 看板聚合 ----------------
function dashboardOverview(windowDays) {
  const records = aliveRecords()
  const refDay = latestRecordDay()
  const refMonth = refDay.slice(0, 7)
  const todayRecords = records.filter((r) => String(r.inspect_time || '').slice(0, 10) === refDay).length
  const monthRecords = records.filter((r) => monthOf(r.inspect_time) === refMonth).length
  const confirmed = records.filter((r) => r.status === 2).length
  const routeRisk = state.routes.map((route) => {
    const overview = routeOverview(route)
    return {
      route_code: route.route_code,
      route_name: route.route_name,
      length_km: route.length_km,
      pci_avg: overview.pci_avg,
      pci_min: overview.pci_min,
      pavement_units: overview.pavement_units,
      distribution: overview.distribution
    }
  })
  const lowPci = state.elements
    .filter((el) => el.component_type === 'PAVEMENT' && el.pci_value != null && el.pci_value < 70)
    .sort((a, b) => a.pci_value - b.pci_value)
    .slice(0, 8)
    .map((el) => ({ element_id: el.element_id, route_code: el.route_code, pci: el.pci_value, stk_range: stkRange(el) }))
  const monthly = []
  for (let i = 11; i >= 0; i -= 1) {
    const month = addMonths(refMonth, -i)
    monthly.push({ month, records: records.filter((r) => monthOf(r.inspect_time) === month).length })
  }
  const recentRecords = [...records]
    .sort((a, b) => String(b.inspect_time || '').localeCompare(String(a.inspect_time || '')))
    .slice(0, 6)
    .map((r) => ({
      record_id: r.record_id, route_code: r.route_code, stk: r.stk_raw,
      status: r.status, need_manual: r.need_manual, inspect_time: fmtIso(r.inspect_time)
    }))
  const recentOrders = [...state.orders]
    .sort((a, b) => String(b.dispatched_at || b.created_at || '').localeCompare(String(a.dispatched_at || a.created_at || '')))
    .slice(0, 6)
    .map((o) => ({ order_no: o.order_no, element_id: o.element_id, status: o.status, severity: o.severity, finished_at: fmtSpace(o.finished_at) }))
  const llm = llmInfo()
  return {
    generated_at: nowSpace(),
    loop: loopMetrics(windowDays),
    counts: {
      records: records.length,
      today_records: todayRecords,
      month_records: monthRecords,
      pending_records: records.filter((r) => [0, 1].includes(r.status)).length,
      manual_records: records.filter((r) => r.need_manual && [0, 1].includes(r.status)).length,
      confirmed_records: confirmed,
      pending_plans: state.plans.filter((p) => p.status === 0).length,
      open_orders: state.orders.filter((o) => o.status === 0).length,
      attach_rate_percent: records.length ? round1((confirmed / records.length) * 100) : 0
    },
    monthly_records: monthly,
    route_risk: routeRisk,
    low_pci_elements: lowPci,
    recent_records: recentRecords,
    recent_orders: recentOrders,
    knowledge: {
      chunks: state.chunks.filter((c) => !c.is_deleted).length,
      agent_runs: state.agentRuns.length,
      llm_enabled: llm.enabled,
      llm_provider: llm.provider,
      llm_model: llm.model
    }
  }
}

// ---------------- 路由注册框架 ----------------
const apiRoutes = []
function def(method, pattern, handler, roles) {
  const keys = []
  const src = pattern.split('/').map((seg) => {
    if (seg.startsWith(':')) { keys.push(seg.slice(1)); return '([^/]+)' }
    return seg.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  }).join('/')
  apiRoutes.push({ method, re: new RegExp(`^${src}$`), keys, handler, roles })
}

function matchRoute(method, path) {
  for (const route of apiRoutes) {
    if (route.method !== method) continue
    const m = route.re.exec(path)
    if (!m) continue
    const params = {}
    route.keys.forEach((key, i) => { params[key] = decodeURIComponent(m[i + 1]) })
    return { route, params }
  }
  return null
}

// ---------------- 认证 ----------------
def('POST', '/auth/login', async ({ body }) => {
  const username = String(body?.username || '').trim()
  const password = String(body?.password || '')
  const user = state.users.find((u) => u.username === username && !u.is_deleted)
  if (!user) return fail(401, 4010, '账号或密码错误')
  if (user.status !== 1) return fail(401, 4010, '账号已禁用，请联系管理员')
  const expected = PASSWORDS[username]
  if (expected ? expected !== password : password.length < 6) return fail(401, 4010, '账号或密码错误')
  const token = `demo-${username}-${Date.now()}`
  if (USE_STORAGE) {
    localStorage.setItem('gangu_token', token)
    localStorage.setItem('gangu_user', JSON.stringify(userOut(user)))
  }
  addAudit('login', 'user', username, `账号：${username}｜角色：${user.role}`, user.id)
  return ok({ token, expires_in: 28800, user: userOut(user) })
})

def('POST', '/auth/refresh', async ({ user }) => {
  return ok({ token: `demo-${user.username}-${Date.now()}`, expires_in: 28800 })
})

def('GET', '/auth/me', async ({ user }) => ok(userOut(user)))

def('GET', '/healthz', async () => ok({ status: 'ok' }))

// ---------------- 路段底座 ----------------
def('GET', '/routes', async () => {
  return ok(state.routes.filter((r) => !r.is_deleted).map((route) => {
    const overview = routeOverview(route)
    return {
      ...routeOut(route),
      element_count: elementsOfRoute(route.route_code).length,
      pci_avg: overview.pci_avg
    }
  }))
})

def('GET', '/routes/:code/elements', async ({ params, query }) => {
  const route = routeByCode(params.code)
  if (!route) return fail(404, 4004, '路线不存在')
  const type = query.get('component_type')
  const list = elementsOfRoute(route.route_code, type || undefined)
  const paged = paginate(list, query, 500, 500)
  return ok({
    route: routeOut(route),
    summary: routeOverview(route),
    total: paged.total,
    page: paged.page,
    page_size: paged.page_size,
    list: paged.list.map(elementOut)
  })
})

function elementDetail(elementId) {
  const element = elementById(elementId)
  if (!element) return null
  const items = confirmedItems()
    .filter((item) => item.element_id === elementId)
    .sort((a, b) => String(b.confirmed_at || '').localeCompare(String(a.confirmed_at || '')))
  return {
    element: elementOut(element),
    pci_level: pciLevel(element.pci_value),
    top_distress: topDistressOf([elementId]),
    latest_items: items.slice(0, 5).map((item) => ({
      record_id: item.record_id,
      distress_type: item.distress_type,
      severity: item.severity,
      stk: item.stk,
      confirmed_at: fmtIso(item.confirmed_at)
    }))
  }
}

def('GET', '/elements/:id', async ({ params }) => {
  const detail = elementDetail(params.id)
  if (!detail) return fail(404, 4004, '路段单元不存在')
  return ok(detail)
})

def('GET', '/elements/:id/history', async ({ params }) => {
  const element = elementById(params.id)
  if (!element) return fail(404, 4004, '路段单元不存在')
  const items = state.items
    .filter((item) => item.element_id === params.id)
    .sort((a, b) => String(b.confirmed_at || '').localeCompare(String(a.confirmed_at || '')))
    .map((item) => ({
      record_id: item.record_id,
      distress_type: item.distress_type,
      severity: item.severity,
      stk: item.stk,
      quantity: item.quantity,
      spec_ref: item.spec_ref,
      confirmed_at: fmtIso(item.confirmed_at)
    }))
  const orders = state.orders
    .filter((order) => order.element_id === params.id)
    .sort((a, b) => String(b.dispatched_at || '').localeCompare(String(a.dispatched_at || '')))
    .map((order) => ({
      order_no: order.order_no, status: order.status, severity: order.severity,
      receipt_no: order.receipt_no, dispatched_at: fmtSpace(order.dispatched_at), finished_at: fmtSpace(order.finished_at)
    }))
  const plans = state.plans
    .filter((plan) => plan.element_id === params.id)
    .sort((a, b) => Number(b.id) - Number(a.id))
    .map((plan) => ({
      plan_no: plan.plan_no, plan_month: plan.plan_month, status: plan.status,
      suggestion: plan.suggestion, spec_ref: plan.spec_ref
    }))
  return ok({ element_id: params.id, items, work_orders: orders, plans })
})

// ---------------- 路段分析 ----------------
def('GET', '/analytics/pci', async ({ query }) => {
  let routeCode = query.get('route_code')
  const elementId = query.get('element_id')
  const element = elementId ? elementById(elementId) : null
  if (element) routeCode = element.route_code
  if (!routeCode) routeCode = state.routes[0]?.route_code
  const route = routeByCode(routeCode)
  if (!route) return fail(404, 4004, '路线不存在')

  let scopeElements = elementsOfRoute(route.route_code)
  if (element) scopeElements = [element]
  const pavement = scopeElements.filter((el) => el.component_type === 'PAVEMENT')
  const baseValues = (element ? [element] : pavement).map((el) => el.pci_value).filter((v) => v != null)
  const current = round1(mean(baseValues))
  const lastMonth = monthOf(latestRecordDay())
  const offsets = [2.6, 2.1, 1.5, 1.0, 0.5, 0]
  const trend = offsets.map((offset, index) => {
    const month = addMonths(lastMonth, index - 5)
    const pci = current == null ? null : Math.min(99, Math.max(45, round1(current + offset)))
    return { date: `${month}-01`, pci, samples: element ? 1 : Math.max(1, pavement.length) }
  })
  const elements = scopeElements
    .filter((el) => el.pci_value != null || element)
    .map((el) => ({
      element_id: el.element_id,
      route_code: el.route_code,
      component_type: el.component_type,
      stk_range: stkRange(el),
      pci: el.pci_value,
      pci_level: pciLevel(el.pci_value),
      lrs_start: el.lrs_start,
      lrs_end: el.lrs_end
    }))
  return ok({
    scope: element
      ? { type: 'element', element_id: element.element_id, stk_range: stkRange(element) }
      : { type: 'route', route_code: route.route_code },
    current_pci: current,
    pci_trend: trend,
    top_distress: topDistressOf(scopeElements.map((el) => el.element_id)),
    route_overviews: state.routes.map((item) => {
      const overview = routeOverview(item)
      return { ...overview, route_code: item.route_code }
    }),
    elements,
    notes: [
      `统计范围：${element ? `单元 ${element.element_id}` : `${route.route_code} ${route.route_name}`}`,
      'PCI 等级按 JTG 5210-2018 划分：≥90 优、80–90 良、70–80 中、60–70 次、<60 差。',
      '趋势为 6 期检测样例，基于当前路况推算，用于演示。'
    ]
  })
})

// ---------------- 运营看板 ----------------
def('GET', '/dashboard/overview', async ({ query }) => {
  const days = Number(query.get('window_days') || 30) || 30
  return ok(dashboardOverview(days))
})

// ---------------- 巡查 ----------------
function addAudit(action, bizType, target, detail, operatorId) {
  const row = {
    id: nextId(state.extras.auditExtra),
    action,
    biz_type: bizType,
    target,
    operator_id: operatorId || null,
    detail,
    created_at: nowSpace()
  }
  state.extras.auditExtra.push(row)
  return row
}

function recordsWithItems(predicate) {
  const ids = new Set()
  for (const item of state.items) {
    if (predicate(item)) ids.add(item.record_id)
  }
  return ids
}

function photosOf(record) {
  const stored = state.extras.photos && state.extras.photos[record.record_id]
  if (stored && stored.length) return stored
  const count = Number(record.photo_count || 0)
  return Array.from({ length: count }, (_, i) => `${record.record_id}_${i + 1}.jpg`)
}

def('GET', '/inspections/pending-attach', async ({ query }) => {
  const ids = recordsWithItems((item) => !item.element_id)
  const list = aliveRecords()
    .filter((r) => ids.has(r.record_id))
    .sort((a, b) => String(b.inspect_time || '').localeCompare(String(a.inspect_time || '')))
  const paged = paginate(list, query, 20, 100)
  return ok({ total: paged.total, page: paged.page, page_size: paged.page_size, list: paged.list.map(recordOut) })
})

def('GET', '/inspections', async ({ query }) => {
  let list = [...aliveRecords()]
  const routeCode = query.get('route_code')
  if (routeCode) list = list.filter((r) => r.route_code === routeCode)
  const status = query.get('status')
  if (status !== null && status !== '') {
    const wanted = new Set(String(status).split(',').map((s) => Number(s.trim())))
    list = list.filter((r) => wanted.has(Number(r.status)))
  }
  const manual = query.get('need_manual')
  if (manual !== null && manual !== '') list = list.filter((r) => Number(r.need_manual) === Number(manual))
  const dateFrom = query.get('date_from')
  const dateTo = query.get('date_to')
  if (dateFrom) list = list.filter((r) => String(r.inspect_time || '').slice(0, 10) >= dateFrom)
  if (dateTo) list = list.filter((r) => String(r.inspect_time || '').slice(0, 10) <= dateTo)
  const attach = query.get('attach_status')
  if (attach === 'attached') {
    const ids = recordsWithItems((item) => Boolean(item.element_id))
    list = list.filter((r) => ids.has(r.record_id))
  } else if (attach === 'unattached') {
    const ids = recordsWithItems((item) => !item.element_id)
    list = list.filter((r) => ids.has(r.record_id))
  }
  const keyword = query.get('keyword')
  if (keyword) {
    const kw = keyword.toLowerCase()
    list = list.filter((r) => `${r.record_id} ${r.raw_text || ''} ${r.stk_raw || ''} ${r.inspector || ''}`.toLowerCase().includes(kw))
  }
  list.sort((a, b) => String(b.inspect_time || '').localeCompare(String(a.inspect_time || '')))
  const paged = paginate(list, query, 20, 100)
  return ok({ total: paged.total, page: paged.page, page_size: paged.page_size, list: paged.list.map(recordOut) })
})

def('POST', '/inspections/upload-track', async ({ body }) => {
  const file = body?.file || {}
  const name = file.name || 'track.gpx'
  return ok({ track_file: `track_${Date.now().toString(36)}_${name}` })
}, ['technician', 'admin'])

def('POST', '/inspections/upload-photos', async ({ body }) => {
  const raw = body?.files
  const files = Array.isArray(raw) ? raw : (raw ? [raw] : [])
  const names = files.slice(0, 9).map((file, index) => `tmp_${Date.now().toString(36)}_${index + 1}_${file.name || 'photo.jpg'}`)
  return ok({ photo_files: names, photo_count: names.length })
}, ['technician', 'admin'])

def('GET', '/inspections/photos/:name', async ({ params }) => {
  const label = String(params.name || 'photo').replace(/[<>&"']/g, '')
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="360" height="240"><rect width="360" height="240" fill="#e8edf3"/><rect x="12" y="12" width="336" height="180" fill="#d5dde7"/><text x="180" y="118" font-family="sans-serif" font-size="15" fill="#7a8ca3" text-anchor="middle">现场照片</text><text x="180" y="148" font-family="sans-serif" font-size="11" fill="#93a4b8" text-anchor="middle">${label}</text><text x="180" y="218" font-family="sans-serif" font-size="11" fill="#93a4b8" text-anchor="middle">演示占位图</text></svg>`
  return new Response(svg, { status: 200, headers: { 'Content-Type': 'image/svg+xml; charset=utf-8' } })
})

def('POST', '/inspections', async ({ body, user }) => {
  const rawText = String(body?.raw_text || '').trim()
  if (rawText.length < 5) return fail(422, 4220, '现场记录至少 5 个字', { errors: [{ field: 'raw_text', message: '至少 5 个字' }] })
  const parsed = parseRawText(rawText)
  const routeCode = body?.route_code != null && body.route_code !== '' ? String(body.route_code) : parsed.route_code
  const inspectTime = body?.inspect_time ? String(body.inspect_time).replace('T', ' ') : nowSpace()
  const day = inspectTime.slice(0, 10).replace(/-/g, '')
  const prefix = `XJ-${day.slice(0, 4)}-${day.slice(4)}-`
  const seqs = aliveRecords()
    .filter((r) => r.record_id.startsWith(prefix))
    .map((r) => Number(r.record_id.slice(prefix.length)) || 0)
  const seq = (seqs.length ? Math.max(...seqs) : 0) + 1
  const record = {
    id: nextId(state.records),
    record_id: `${prefix}${String(seq).padStart(3, '0')}`,
    route_code: routeCode || '',
    raw_text: rawText,
    stk_raw: body?.stk_raw || parsed.stk || null,
    inspector: body?.inspector || user.real_name || user.username,
    inspect_time: inspectTime,
    photo_count: Number(body?.photo_count || 0),
    track_file: body?.track_file || null,
    status: 0,
    confidence: null,
    need_manual: 0,
    created_by: user.id,
    is_deleted: 0,
    created_at: nowSpace(),
    updated_at: nowSpace()
  }
  state.records.push(record)
  markDirty('records', record)
  if (Array.isArray(body?.photo_files) && body.photo_files.length) {
    if (!state.extras.photos) state.extras.photos = {}
    state.extras.photos[record.record_id] = body.photo_files.slice()
    record.photo_count = body.photo_files.length
    markDirty('records', record)
  }
  addAudit('create_inspection', 'record', record.record_id, `路线：${record.route_code || '未识别'}｜桩号：${record.stk_raw || '—'}`, user.id)
  persist()
  return ok(recordOut(record))
}, ['technician', 'admin'])

def('GET', '/inspections/:id', async ({ params }) => {
  const record = state.records.find((r) => r.record_id === params.id && !r.is_deleted)
  if (!record) return fail(404, 4004, '巡查记录不存在')
  const items = itemsOfRecord(record.record_id)
  const elementId = items.map((item) => item.element_id).filter(Boolean)[0]
    || (state.extras.attaches[record.record_id] && state.extras.attaches[record.record_id].element_id)
    || null
  const element = elementId ? elementById(elementId) : null
  const reviews = state.reviewLogs
    .filter((row) => row.biz_id === record.record_id)
    .sort((a, b) => String(a.created_at || '').localeCompare(String(b.created_at || '')))
    .map((row) => ({
      action: row.action,
      from_status: Number(row.from_status),
      to_status: Number(row.to_status),
      operator_id: row.operator_id,
      comment: row.comment,
      created_at: fmtSpace(row.created_at)
    }))
  return ok({
    record: recordOut(record),
    extraction: buildExtraction(record),
    photos: photosOf(record),
    items: items.map(itemOut),
    reviews,
    element: element ? { element_id: element.element_id, stk_range: stkRange(element), pci: element.pci_value, geometry: element.geometry } : null,
    track_file: record.track_file
  })
})

def('POST', '/inspections/:id/extract', async ({ params, query, user }) => {
  const record = state.records.find((r) => r.record_id === params.id && !r.is_deleted)
  if (!record) return fail(404, 4004, '巡查记录不存在')
  if (record.status === 2) return fail(409, 4090, '该记录已确认入库，不能重复抽取')

  if (String(query.get('simulate_failure') || '') === 'true') {
    const count = (state.extras.simulateFail[record.record_id] || 0) + 1
    state.extras.simulateFail[record.record_id] = count
    if (count === 1) {
      persist()
      return jsonResponse({ code: 5001, message: '模型返回内容不是合法 JSON，正在重试', data: { record_id: record.record_id, retry_count: 1, need_manual: false, manual_reasons: [] }, trace_id: traceId() }, 200)
    }
    record.need_manual = 1
    record.updated_at = nowSpace()
    markDirty('records', record)
    addAudit('force_manual', 'record', record.record_id, '连续两次解析失败，转人工复核', user.id)
    persist()
    return jsonResponse({ code: 4003, message: '连续两次 JSON 解析失败，已转人工复核', data: { record_id: record.record_id, retry_count: 2, need_manual: true, manual_reasons: ['json_parse_failed_twice'] }, trace_id: traceId() }, 200)
  }

  const parsed = parseRawText(record.raw_text)
  const hasStk = Boolean(parsed.stk || record.stk_raw)
  const confidence = hasStk ? (record.need_manual ? 0.72 : 0.91) : 0.42
  const reasons = []
  if (!hasStk) reasons.push('stk_missing')
  if (confidence < 0.75) reasons.push('confidence_lt_0.75')
  if (parsed.severity === '重') reasons.push('severity_heavy')
  if (!parsed.spec_ref) reasons.push('no_clause')
  const fields = hasStk ? {
    route_code: record.route_code || parsed.route_code,
    stk: parsed.stk || record.stk_raw,
    distress_type: parsed.distress_type,
    severity: parsed.severity,
    quantity: parsed.quantity,
    spec_ref: parsed.spec_ref,
    suggestion: parsed.suggestion
  } : null
  const extraction = {
    record_id: record.record_id,
    fields,
    confidence,
    need_manual: reasons.length > 0,
    manual_reasons: reasons,
    clause_matched: Boolean(parsed.spec_ref),
    engine: 'rule'
  }
  state.extras.extractions[record.record_id] = extraction
  record.status = 1
  record.confidence = confidence
  record.need_manual = reasons.length > 0 ? 1 : 0
  if (!record.route_code && parsed.route_code) record.route_code = parsed.route_code
  if (!record.stk_raw && parsed.stk) record.stk_raw = parsed.stk
  record.updated_at = nowSpace()
  markDirty('records', record)
  addAudit('extract', 'record', record.record_id, `置信度：${confidence}｜引擎：rule`, user.id)
  persist()
  return ok(extraction)
}, ['technician', 'admin'])

function stkToMeters(stk) {
  const m = String(stk || '').match(/K(\d+)\+(\d+)/i)
  return m ? Number(m[1]) * 1000 + Number(m[2]) : null
}

def('POST', '/inspections/:id/attach', async ({ params, query, user }) => {
  const record = state.records.find((r) => r.record_id === params.id && !r.is_deleted)
  if (!record) return fail(404, 4004, '巡查记录不存在')
  if (record.status === 2) return fail(409, 4090, '该记录已确认入库，不能重复挂接')
  const explicitId = query.get('element_id')
  const routeCode = record.route_code || parseRawText(record.raw_text).route_code
  const stk = record.stk_raw || parseRawText(record.raw_text).stk
  let element = explicitId ? elementById(explicitId) : null
  let method = explicitId ? 'manual' : 'stk_interval'
  let confidence = explicitId ? 0.98 : 0.9
  let offset = 0
  if (!element) {
    const meters = stkToMeters(stk)
    const candidates = elementsOfRoute(routeCode, 'PAVEMENT')
    if (meters != null && candidates.length) {
      element = candidates.find((el) => meters >= el.lrs_start && meters < el.lrs_end) || null
      if (!element) {
        element = candidates.reduce((best, el) => {
          const dist = Math.min(Math.abs(meters - el.lrs_start), Math.abs(meters - el.lrs_end))
          return !best || dist < best.dist ? { el, dist } : best
        }, null)?.el || null
        method = 'manual_est'
        confidence = 0.55
      }
      if (element && meters != null) offset = Math.round(meters - element.lrs_start)
    }
  }
  const result = {
    record_id: record.record_id,
    element_id: element ? element.element_id : null,
    attach_method: element ? method : 'manual_est',
    attach_confidence: element ? confidence : 0.2,
    offset_m: offset,
    route_code: routeCode,
    stk: stk || null,
    component_type: element ? element.component_type : null,
    geometry: element ? element.geometry : null,
    queue: element ? 'attached' : 'pending_attach'
  }
  state.extras.attaches[record.record_id] = result
  record.updated_at = nowSpace()
  markDirty('records', record)
  addAudit('attach', 'record', record.record_id, `单元：${result.element_id || '未匹配'}｜方式：${result.attach_method}`, user.id)
  persist()
  return ok(result)
}, ['technician', 'admin'])

def('PUT', '/inspections/:id/confirm', async ({ params, body, user }) => {
  const record = state.records.find((r) => r.record_id === params.id && !r.is_deleted)
  if (!record) return fail(404, 4004, '巡查记录不存在')
  if (record.status === 2) return fail(409, 4090, '该记录已确认入库，不能重复确认')
  if (record.status === 3) return fail(409, 4090, '该记录已退回，请重新抽取后再确认')
  const severity = body?.severity || '中'
  if (severity === '重' && !state.extras.heavyFirst[record.record_id]) {
    state.extras.heavyFirst[record.record_id] = true
    addReview(record.record_id, 'confirm', record.status, record.status, user.id, '严重病害首次确认留痕（R2 双人复核）')
    persist()
    return fail(400, 4002, '严重病害需双人复核，请换一名股长/管理员再次提交确认', { double_review: true, stage: 'first_confirmed' })
  }
  const attach = state.extras.attaches[record.record_id]
  let elementId = body?.element_id || (attach && attach.element_id) || null
  if (!elementId) {
    const meters = stkToMeters(body?.stk)
    const candidates = elementsOfRoute(body?.route_code || record.route_code, 'PAVEMENT')
    elementId = (meters != null ? candidates.find((el) => meters >= el.lrs_start && meters < el.lrs_end) : null)?.element_id
      || candidates[0]?.element_id || null
  }
  const existing = itemsOfRecord(record.record_id)
  const item = {
    id: nextId(state.items),
    item_id: `IT-${record.record_id}-${String(existing.length + 1).padStart(2, '0')}`,
    record_id: record.record_id,
    element_id: elementId,
    attach_method: body?.attach_method || (attach && attach.attach_method) || (elementId ? 'manual' : null),
    attach_confidence: body?.attach_confidence != null ? body.attach_confidence : (attach ? attach.attach_confidence : null),
    stk: body?.stk || record.stk_raw || '',
    distress_type: body?.distress_type || '其他',
    severity,
    quantity: body?.quantity || { length_m: null, width_mm: null, area_m2: null, depth_mm: null },
    spec_ref: body?.spec_ref || null,
    confirmed_by: user.id,
    confirmed_at: nowSpace(),
    created_at: nowSpace()
  }
  state.items.push(item)
  markDirty('items', item)
  record.status = 2
  record.need_manual = 0
  record.route_code = body?.route_code || record.route_code
  record.stk_raw = body?.stk || record.stk_raw
  record.updated_at = nowSpace()
  markDirty('records', record)
  addReview(record.record_id, 'confirm', 1, 2, user.id, body?.comment || '人工确认')
  persist()
  return ok({ record_id: record.record_id, status: 2, item: itemOut(item), element_id: elementId, need_manual: false })
}, ['approver', 'admin'])

function addReview(recordId, action, fromStatus, toStatus, operatorId, comment) {
  const row = {
    id: nextId(state.reviewLogs),
    biz_type: 'record',
    biz_id: recordId,
    action,
    from_status: String(fromStatus),
    to_status: String(toStatus),
    operator_id: operatorId,
    comment: comment || null,
    created_at: nowSpace()
  }
  state.reviewLogs.push(row)
  markDirty('reviewLogs', row)
  return row
}

def('PUT', '/inspections/:id/reject', async ({ params, body, user }) => {
  const record = state.records.find((r) => r.record_id === params.id && !r.is_deleted)
  if (!record) return fail(404, 4004, '巡查记录不存在')
  if (record.status === 2) return fail(409, 4090, '已确认入库的记录不能退回')
  const reason = String(body?.reason || '').trim()
  if (reason.length < 2) return fail(422, 4220, '请填写退回原因')
  const from = record.status
  record.status = 3
  record.need_manual = 1
  record.updated_at = nowSpace()
  markDirty('records', record)
  addReview(record.record_id, 'reject', from, 3, user.id, reason)
  persist()
  return ok({ record_id: record.record_id, status: 3 })
}, ['approver', 'admin'])

def('GET', '/inspections/:id/history', async ({ params }) => {
  const orders = state.orders
    .filter((o) => o.record_id === params.id)
    .map((o) => ({
      order_no: o.order_no, element_id: o.element_id, status: o.status,
      receipt_no: o.receipt_no, finished_at: fmtSpace(o.finished_at)
    }))
  return ok(orders)
})

def('DELETE', '/inspections/:id', async ({ params, user }) => {
  const record = state.records.find((r) => r.record_id === params.id && !r.is_deleted)
  if (!record) return fail(404, 4004, '巡查记录不存在')
  record.is_deleted = 1
  record.updated_at = nowSpace()
  markDirty('records', record)
  addAudit('delete_inspection', 'record', record.record_id, '软删除巡查记录', user.id)
  persist()
  return ok({ record_id: params.id, deleted: true })
}, ['technician', 'admin'])

// ---------------- 养护建议 ----------------
def('GET', '/plans', async ({ query }) => {
  let list = [...state.plans]
  const status = query.get('status')
  if (status !== null && status !== '') list = list.filter((p) => Number(p.status) === Number(status))
  const month = query.get('month')
  if (month) list = list.filter((p) => p.plan_month === month)
  const routeCode = query.get('route_code')
  if (routeCode) list = list.filter((p) => p.route_code === routeCode)
  list.sort((a, b) => Number(b.id) - Number(a.id))
  const paged = paginate(list, query, 20, 100)
  return ok({ total: paged.total, page: paged.page, page_size: paged.page_size, list: paged.list.map(planOut) })
})

def('POST', '/plans/suggest', async ({ body, user }) => {
  const routeCode = String(body?.route_code || '')
  const planMonth = String(body?.plan_month || '')
  const route = routeByCode(routeCode)
  if (!route) return fail(400, 4000, '路线不存在')
  if (!/^\d{4}-\d{2}$/.test(planMonth)) return fail(400, 4000, '月份格式应为 YYYY-MM')
  const elementFilter = Array.isArray(body?.element_ids) && body.element_ids.length ? new Set(body.element_ids) : null

  const records = aliveRecords().filter((r) => r.status === 2 && r.route_code === routeCode && monthOf(r.inspect_time) === planMonth)
  const items = state.items.filter((item) => records.some((r) => r.record_id === item.record_id) && (!elementFilter || elementFilter.has(item.element_id)))
  if (!items.length) return fail(400, 4000, '该路线本月暂无已确认病害记录，无法生成建议')

  const grouped = new Map()
  for (const item of items) {
    if (!item.element_id) continue
    if (!grouped.has(item.element_id)) grouped.set(item.element_id, [])
    grouped.get(item.element_id).push(item)
  }
  const candidates = [...grouped.entries()].map(([elementId, list]) => {
    const element = elementById(elementId)
    const counts = {}
    for (const item of list) counts[item.distress_type] = (counts[item.distress_type] || 0) + 1
    const top = Object.entries(counts).sort((a, b) => b[1] - a[1])[0][0]
    const ranked = list.slice().sort((a, b) => ({ 重: 3, 中: 2, 轻: 1 }[b.severity] || 0) - ({ 重: 3, 中: 2, 轻: 1 }[a.severity] || 0))
    return { elementId, element, top, priority: ranked[0].severity, spec: ranked.find((i) => i.spec_ref)?.spec_ref || null }
  }).sort((a, b) => (a.element?.pci_value ?? 100) - (b.element?.pci_value ?? 100)).slice(0, 3)

  const created = []
  const manual = []
  const skipped = []
  for (const candidate of candidates) {
    const existing = state.plans.find((p) => p.element_id === candidate.elementId && p.plan_month === planMonth)
    if (existing) {
      skipped.push({ element_id: candidate.elementId, reason: `已存在建议 ${existing.plan_no}` })
      continue
    }
    if (!candidate.spec) {
      manual.push({ element_id: candidate.elementId, top_distress: candidate.top, reason: 'no_clause', note: '未匹配到适用条文，需人工手写处置意见' })
      continue
    }
    const clause = state.clauses.find((c) => c.doc_code === candidate.spec.code && c.clause_no === candidate.spec.clause)
    const monthDigits = planMonth.replace('-', '')
    const seq = state.plans.filter((p) => p.plan_no.startsWith(`PL${monthDigits}`)).length + 1
    const plan = {
      id: nextId(state.plans),
      plan_no: `PL${monthDigits}${String(seq).padStart(3, '0')}`,
      route_code: routeCode,
      element_id: candidate.elementId,
      plan_month: planMonth,
      pci_value: candidate.element ? candidate.element.pci_value : null,
      top_distress: candidate.top,
      suggestion: clause
        ? `针对${candidate.top}病害，依据 ${candidate.spec.code} 第 ${candidate.spec.clause} 条处置：${String(clause.content || '').slice(0, 80)}`
        : `针对${candidate.top}病害安排专项处置`,
      spec_ref: candidate.spec,
      priority: candidate.priority,
      status: 0,
      reviewer_id: null,
      review_comment: null,
      published_at: null,
      created_at: nowSpace()
    }
    state.plans.push(plan)
    markDirty('plans', plan)
    created.push({
      plan_id: plan.id, plan_no: plan.plan_no, element_id: plan.element_id,
      pci: plan.pci_value, top_distress: plan.top_distress, severity: plan.priority,
      suggestion: plan.suggestion, spec_ref: plan.spec_ref, priority: plan.priority, status: 0
    })
  }
  if (!created.length && !manual.length && skipped.length) {
    return fail(409, 4090, '本月该路线建议均已存在', { skipped })
  }
  addAudit('suggest', 'plan', routeCode, `月份：${planMonth}｜生成：${created.length} 条`, user.id)
  persist()
  return ok({
    route_code: routeCode,
    plan_month: planMonth,
    count: created.length,
    items: created,
    manual_required: manual,
    skipped,
    status: 0,
    note: '建议为草稿，需股长审核通过后才能生成工单'
  })
}, ['technician', 'admin'])

def('PUT', '/plans/:id/review', async ({ params, body, user }) => {
  const plan = state.plans.find((p) => String(p.id) === String(params.id))
  if (!plan) return fail(404, 4004, '养护建议不存在')
  if (plan.status !== 0) return fail(409, 4090, '该建议已审核，不能重复操作')
  const action = String(body?.action || '')
  if (!['approve', 'reject'].includes(action)) return fail(400, 4000, '审核动作不合法')
  plan.status = action === 'approve' ? 1 : 2
  plan.reviewer_id = user.id
  plan.review_comment = body?.comment || null
  plan.published_at = action === 'approve' ? nowSpace() : null
  markDirty('plans', plan)
  const row = {
    id: nextId(state.reviewLogs), biz_type: 'plan', biz_id: plan.plan_no, action,
    from_status: '0', to_status: String(plan.status), operator_id: user.id,
    comment: body?.comment || null, created_at: nowSpace()
  }
  state.reviewLogs.push(row)
  markDirty('reviewLogs', row)
  persist()
  return ok(planOut(plan))
}, ['approver', 'admin'])

// ---------------- 工单 ----------------
function orderDetail(order) {
  const plan = order.plan_id ? state.plans.find((p) => Number(p.id) === Number(order.plan_id)) : null
  return {
    ...orderOut(order),
    plan: plan ? { plan_no: plan.plan_no, suggestion: plan.suggestion, spec_ref: plan.spec_ref, status: plan.status } : null
  }
}

def('GET', '/work-orders', async ({ query }) => {
  let list = [...state.orders]
  const status = query.get('status')
  if (status !== null && status !== '') list = list.filter((o) => Number(o.status) === Number(status))
  const routeCode = query.get('route_code')
  if (routeCode) list = list.filter((o) => (elementById(o.element_id)?.route_code || '') === routeCode)
  const severity = query.get('severity')
  if (severity) list = list.filter((o) => o.severity === severity)
  const assignee = query.get('assignee')
  if (assignee) list = list.filter((o) => String(o.assignee || '').includes(assignee))
  const keyword = query.get('keyword')
  if (keyword) list = list.filter((o) => String(o.order_no).toLowerCase().includes(keyword.toLowerCase()))
  list.sort((a, b) => String(b.dispatched_at || b.created_at || '').localeCompare(String(a.dispatched_at || a.created_at || '')))
  const paged = paginate(list, query, 20, 100)
  return ok({
    total: paged.total, page: paged.page, page_size: paged.page_size,
    list: paged.list.map(orderOut),
    metrics: loopMetrics(query.get('window_days') || 30)
  })
})

def('GET', '/work-orders/:no', async ({ params }) => {
  const order = state.orders.find((o) => o.order_no === params.no)
  if (!order) return fail(404, 4004, '工单不存在')
  return ok(orderDetail(order))
})

def('POST', '/work-orders', async ({ body, user }) => {
  const planId = body?.plan_id
  let recordId = body?.record_id
  let elementId = body?.element_id
  let distress = null
  let severity = null
  let plan = null
  let routeCode = null
  if (planId != null) {
    plan = state.plans.find((p) => Number(p.id) === Number(planId))
    if (!plan) return fail(404, 4004, '养护建议不存在')
    if (plan.status !== 1) return fail(400, 4000, '建议尚未审核通过，不能派工')
    recordId = recordId || (state.items.find((i) => i.element_id === plan.element_id)?.record_id || null)
    elementId = elementId || plan.element_id
    distress = plan.top_distress
    severity = plan.priority
    routeCode = plan.route_code
  } else if (recordId) {
    const record = state.records.find((r) => r.record_id === recordId && !r.is_deleted)
    if (!record) return fail(404, 4004, '巡查记录不存在')
    if (record.status !== 2) return fail(400, 4000, '巡查记录尚未确认入库，不能派工')
    const item = itemsOfRecord(record.record_id).slice(-1)[0]
    if (!item) return fail(400, 4000, '该记录没有已确认病害明细')
    elementId = elementId || item.element_id
    distress = item.distress_type
    severity = item.severity
    routeCode = record.route_code
  } else {
    return fail(422, 4220, 'plan_id 与 record_id 至少提供一个')
  }
  if (!elementId) return fail(400, 4000, '无法确定路段单元')
  const day = nowSpace().slice(0, 10).replace(/-/g, '')
  const seq = state.orders.filter((o) => o.order_no.startsWith(`WO${day}`)).length + 1
  const order = {
    id: nextId(state.orders),
    order_no: `WO${day}${String(seq).padStart(3, '0')}`,
    record_id: recordId,
    element_id: elementId,
    plan_id: plan ? plan.id : null,
    distress_type: distress || '其他',
    severity: severity || '中',
    assignee: body?.assignee || '甘谷县公路养护工程队',
    status: 0,
    dispatched_at: nowSpace(),
    finished_at: null,
    receipt_no: null,
    cost_yuan: body?.cost_yuan != null ? body.cost_yuan : null,
    created_at: nowSpace(),
    updated_at: nowSpace()
  }
  state.orders.push(order)
  markDirty('orders', order)
  addAudit('create_work_order', 'work_order', order.order_no, `单元：${order.element_id}｜责任单位：${order.assignee}`, user.id)
  persist()
  return ok(orderOut(order))
}, ['technician', 'admin'])

def('PUT', '/work-orders/:no/status', async ({ params, body, user }) => {
  const order = state.orders.find((o) => o.order_no === params.no)
  if (!order) return fail(404, 4004, '工单不存在')
  if (order.status !== 0) return fail(400, 4000, '该工单已完工或已作废，不能重复变更')
  const action = String(body?.action || '')
  if (action === 'finish') {
    const receipt = String(body?.receipt_no || '').trim()
    if (!receipt) return fail(400, 4001, '完工必须填写回执号')
    order.status = 1
    order.receipt_no = receipt
    order.finished_at = body?.finished_at ? String(body.finished_at).replace('T', ' ') : nowSpace()
    if (body?.cost_yuan != null) order.cost_yuan = body.cost_yuan
  } else if (action === 'cancel') {
    order.status = 2
  } else {
    return fail(400, 4000, '不支持的状态动作')
  }
  order.updated_at = nowSpace()
  markDirty('orders', order)
  const metrics = loopMetrics(30)
  addAudit('work_order_status', 'work_order', order.order_no, `动作：${action}｜回执：${order.receipt_no || '—'}`, user.id)
  persist()
  return ok({
    order_no: order.order_no,
    status: order.status,
    finished_at: fmtSpace(order.finished_at),
    receipt_no: order.receipt_no,
    loop_rate: metrics.loop_rate,
    loop_rate_percent: metrics.loop_rate_percent,
    lead_time_hours: leadTimeOf(order),
    eligible_count: metrics.eligible_count,
    finished_count: metrics.finished_count
  })
}, ['technician', 'admin'])

// ---------------- 知识库 ----------------
function knowledgeFileOut(file) {
  return {
    id: file.id,
    file_no: file.file_no,
    filename: file.filename,
    file_type: file.file_type,
    size_bytes: file.size_bytes,
    chunk_count: file.chunk_count,
    char_count: file.char_count,
    doc_code: file.doc_code,
    effective_date: file.effective_date,
    status: file.status,
    uploaded_by: file.uploaded_by,
    created_at: fmtIso(file.created_at)
  }
}

function chunksOfFile(file) {
  return state.chunks.filter((c) => !c.is_deleted && (
    String(c.chunk_no || '').startsWith(`${file.file_no}-C`) ||
    c.source_name === file.filename ||
    c.source_name === file.file_no
  ))
}

function chunkOut(chunk) {
  return {
    chunk_no: chunk.chunk_no,
    chunk_index: chunk.chunk_index,
    content: chunk.content,
    source_name: chunk.source_name,
    doc_code: chunk.doc_code,
    clause_no: chunk.clause_no,
    page_no: chunk.page_no,
    char_start: chunk.char_start,
    char_end: chunk.char_end,
    embedding_dim: 512,
    tokens_count: Math.max(1, Math.floor(String(chunk.content || '').length / 2))
  }
}

function makeChunksForFile(file, text) {
  const size = 400
  const chunks = []
  const content = String(text || `《${file.filename}》已入库，可用于智能问答检索。`)
  const total = Math.max(1, Math.ceil(content.length / size))
  for (let i = 0; i < total; i += 1) {
    const part = content.slice(i * size, (i + 1) * size)
    const chunk = {
      id: nextId(state.chunks),
      chunk_no: `${file.file_no}-C${String(i + 1).padStart(3, '0')}`,
      file_id: file.id,
      doc_id: null,
      source_name: file.filename,
      doc_code: file.doc_code || null,
      clause_no: null,
      chunk_index: i,
      content: part,
      char_start: i * size,
      char_end: Math.min(content.length, (i + 1) * size),
      page_no: null,
      effective_date: file.effective_date,
      expire_date: null,
      embedding_model: 'local-hash',
      is_deleted: 0,
      created_at: nowSpace()
    }
    chunks.push(chunk)
    state.chunks.push(chunk)
    markDirty('chunks', chunk)
  }
  file.chunk_count = chunks.length
  file.char_count = content.length
  return chunks
}

def('GET', '/knowledge/stats', async () => ok(knowledgeStats()))

def('GET', '/knowledge/model-health', async () => {
  const llm = llmInfo()
  return ok({
    ok: true,
    status: 'ok',
    latency_ms: 36,
    label: 'rag',
    source: 'env',
    provider_name: llm.provider_name,
    model: llm.model,
    message: '模型服务可用'
  })
})

def('POST', '/knowledge/search', async ({ body }) => {
  const query = String(body?.query || '')
  const topK = body?.top_k != null ? body.top_k : 5
  const hits = searchChunks(query, topK, body?.distress_type)
  return ok({
    query,
    top_k: topK,
    count: hits.length,
    min_score: hits.length ? Math.min(...hits.map((h) => h.score)) : 0,
    hits,
    weights: { bm25: body?.bm25_weight != null ? body.bm25_weight : 0.5, vector: body?.bm25_weight != null ? 1 - body.bm25_weight : 0.5 },
    retrieval: {
      method: 'hybrid', embedding: 'local-hash', dim: 512,
      min_score: 0.35, query_expansion: query
    }
  })
})

def('POST', '/knowledge/ask', async ({ body }) => {
  const question = String(body?.question || '')
  const hits = searchChunks(question, Math.min(10, body?.top_k || 3))
  const llm = llmInfo()
  return ok({
    question,
    answer: answerFromHits(question, hits),
    citations: hits.map((hit, index) => ({
      index: index + 1,
      chunk_no: hit.chunk_no,
      source: hit.source_name,
      doc_code: hit.doc_code,
      clause_no: hit.clause_no,
      page_no: hit.page_no,
      score: hit.score,
      quote: String(hit.content || '').slice(0, 160),
      content: hit.content
    })),
    mode: hits.length ? 'extractive' : 'no_retrieval',
    refused: !hits.length,
    planner_note: hits.length ? '使用本地混合检索，按条文原文摘录作答' : '未检索到可用依据，已如实拒答',
    llm_enabled: llm.enabled,
    llm_provider: llm.provider,
    llm_model: llm.model
  })
})

def('GET', '/knowledge/files', async ({ query }) => {
  const list = state.knowledgeFiles
    .filter((f) => !f.is_deleted)
    .sort((a, b) => Number(b.id) - Number(a.id))
  const paged = paginate(list, query, 20, 100)
  return ok({
    total: paged.total, page: paged.page, page_size: paged.page_size,
    list: paged.list.map(knowledgeFileOut),
    supported_types: ['.docx', '.md', '.markdown', '.pdf', '.txt'],
    max_mb: 20,
    chunk_size: 400,
    chunk_overlap: 80
  })
})

def('POST', '/knowledge/files', async ({ body, user }) => {
  const fileInfo = body?.file || {}
  const filename = fileInfo.name || '未命名文档.md'
  const ext = (filename.split('.').pop() || 'md').toLowerCase()
  const duplicate = state.knowledgeFiles.find((f) => !f.is_deleted && f.filename === filename)
  if (duplicate) return fail(409, 4090, '同一文件已存在，请勿重复上传')
  const day = nowSpace().slice(0, 10).replace(/-/g, '')
  const seq = state.knowledgeFiles.filter((f) => f.file_no.startsWith(`KF${day}`)).length + 1
  const file = {
    id: nextId(state.knowledgeFiles),
    file_no: `KF${day}${String(seq).padStart(3, '0')}`,
    filename,
    file_type: ext,
    size_bytes: Number(fileInfo.size || 0),
    checksum: null,
    storage_path: null,
    status: 1,
    chunk_count: 0,
    char_count: 0,
    doc_code: body?.doc_code || null,
    effective_date: nowSpace().slice(0, 10),
    uploaded_by: user.id,
    is_deleted: 0,
    created_at: nowSpace(),
    updated_at: nowSpace()
  }
  state.knowledgeFiles.push(file)
  markDirty('knowledgeFiles', file)
  const chunks = makeChunksForFile(file, `《${filename}》已上传至演示知识库。本片段为演示用占位文本，实际环境中由后端按 400 字窗口切分并写入向量索引。`)
  markDirty('knowledgeFiles', file)
  addAudit('upload_knowledge', 'knowledge', file.file_no, `文件：${filename}｜分块：${chunks.length}`, user.id)
  persist()
  return ok({
    file: knowledgeFileOut(file),
    chunk_preview: chunks.slice(0, 3).map((chunk) => ({
      chunk_no: chunk.chunk_no, chunk_index: chunk.chunk_index,
      content: String(chunk.content || '').slice(0, 200), page_no: chunk.page_no, embedding_dim: 512
    }))
  })
}, ['admin'])

def('PUT', '/knowledge/files/:no', async ({ params, body, user }) => {
  const file = state.knowledgeFiles.find((f) => f.file_no === params.no && !f.is_deleted)
  if (!file) return fail(404, 4004, '文档不存在')
  const oldChunks = chunksOfFile(file)
  for (const chunk of oldChunks) {
    chunk.is_deleted = 1
    markDirty('chunks', chunk)
    markDeleted('chunks', chunk.chunk_no)
  }
  state.chunks = state.chunks.filter((c) => !oldChunks.includes(c))
  const fileInfo = body?.file || {}
  if (fileInfo.name) {
    file.filename = fileInfo.name
    file.file_type = (fileInfo.name.split('.').pop() || file.file_type).toLowerCase()
  }
  if (fileInfo.size) file.size_bytes = Number(fileInfo.size)
  if (body?.doc_code !== undefined) file.doc_code = body.doc_code || null
  file.updated_at = nowSpace()
  const chunks = makeChunksForFile(file, `《${file.filename}》已更新。本片段为演示用占位文本。`)
  markDirty('knowledgeFiles', file)
  persist()
  return ok({ file: knowledgeFileOut(file), old_chunks: oldChunks.length, new_chunks: chunks.length })
}, ['admin'])

def('GET', '/knowledge/files/:no/chunks', async ({ params, query }) => {
  const file = state.knowledgeFiles.find((f) => f.file_no === params.no && !f.is_deleted)
  if (!file) return fail(404, 4004, '文档不存在')
  const list = chunksOfFile(file).sort((a, b) => Number(a.chunk_index) - Number(b.chunk_index))
  const paged = paginate(list, query, 10, 100)
  return ok({
    file: knowledgeFileOut(file),
    total: paged.total, page: paged.page, page_size: paged.page_size,
    list: paged.list.map(chunkOut)
  })
})

def('POST', '/knowledge/files/:no/reindex', async ({ params, user }) => {
  const file = state.knowledgeFiles.find((f) => f.file_no === params.no && !f.is_deleted)
  if (!file) return fail(404, 4004, '文档不存在')
  file.chunk_count = Math.max(1, chunksOfFile(file).length)
  file.updated_at = nowSpace()
  markDirty('knowledgeFiles', file)
  addAudit('reindex_knowledge', 'knowledge', file.file_no, `文件：${file.filename}｜分块：${file.chunk_count}`, user.id)
  persist()
  return ok(knowledgeFileOut(file))
}, ['admin'])

def('DELETE', '/knowledge/files/:no', async ({ params, user }) => {
  const file = state.knowledgeFiles.find((f) => f.file_no === params.no && !f.is_deleted)
  if (!file) return fail(404, 4004, '文档不存在')
  file.is_deleted = 1
  file.updated_at = nowSpace()
  markDirty('knowledgeFiles', file)
  markDeleted('knowledgeFiles', file.file_no)
  const chunks = chunksOfFile(file)
  for (const chunk of chunks) {
    chunk.is_deleted = 1
    markDirty('chunks', chunk)
    markDeleted('chunks', chunk.chunk_no)
  }
  state.chunks = state.chunks.filter((c) => !chunks.includes(c))
  addAudit('delete_knowledge', 'knowledge', file.file_no, `文件：${file.filename}｜清理分块：${chunks.length}`, user.id)
  persist()
  return ok({ file_no: file.file_no, deleted_chunks: true })
}, ['admin'])

def('GET', '/knowledge/clauses', async ({ query }) => {
  const distress = query.get('distress_type')
  let list = state.clauses.filter((c) => !c.is_deleted)
  if (distress) list = list.filter((c) => String(c.distress_types || '').includes(distress))
  return ok(list.map((c) => ({
    id: c.id, doc_code: c.doc_code, clause_no: c.clause_no, title: c.title,
    content: c.content, distress_types: c.distress_types,
    effective_date: c.effective_date, version: c.version
  })))
})

def('GET', '/knowledge/eval', async () => ok({ available: false, note: '演示环境未挂载离线评估报告文件' }))

// ---------------- 系统管理 ----------------
function auditRows() {
  const users = new Map(state.users.map((u) => [u.id, u.real_name || u.username]))
  const reviews = state.reviewLogs.map((row) => ({
    source: 'review',
    time: fmtSpace(row.created_at),
    action: row.action,
    action_label: ACTION_LABELS[row.action] || row.action,
    biz_type: row.biz_type,
    biz_type_label: BIZ_LABELS[row.biz_type] || row.biz_type,
    target: row.biz_id,
    operator_id: row.operator_id,
    operator_name: users.get(row.operator_id) || '系统',
    detail: `状态：${row.from_status} → ${row.to_status}${row.comment ? `｜备注：${row.comment}` : ''}`
  }))
  const operations = state.operationLogs.map((row) => ({
    source: 'operation',
    time: fmtSpace(row.created_at),
    action: row.action,
    action_label: ACTION_LABELS[row.action] || row.action,
    biz_type: 'operation',
    biz_type_label: BIZ_LABELS.operation,
    target: row.target,
    operator_id: row.actor_id,
    operator_name: users.get(row.actor_id) || '系统',
    detail: `追踪号：${row.trace_id || '—'}｜结果：${row.result === 0 ? '成功' : '失败'}${row.latency_ms != null ? `｜耗时：${row.latency_ms} 毫秒` : ''}`
  }))
  const extra = state.extras.auditExtra.map((row) => ({
    source: 'operation',
    time: fmtSpace(row.created_at),
    action: row.action,
    action_label: ACTION_LABELS[row.action] || row.action,
    biz_type: row.biz_type,
    biz_type_label: BIZ_LABELS[row.biz_type] || row.biz_type,
    target: row.target,
    operator_id: row.operator_id,
    operator_name: users.get(row.operator_id) || '系统',
    detail: row.detail
  }))
  return [...extra, ...reviews, ...operations]
    .sort((a, b) => String(b.time || '').localeCompare(String(a.time || '')))
}

def('GET', '/system/users', async ({ query }) => {
  let list = state.users.filter((u) => !u.is_deleted)
  const role = query.get('role')
  if (role) list = list.filter((u) => u.role === role)
  const keyword = query.get('keyword')
  if (keyword) {
    const kw = keyword.toLowerCase()
    list = list.filter((u) => `${u.username} ${u.real_name || ''}`.toLowerCase().includes(kw))
  }
  const paged = paginate(list, query, 20, 100)
  return ok({ total: paged.total, page: paged.page, page_size: paged.page_size, list: paged.list.map(userOut) })
})

def('POST', '/system/users', async ({ body, user }) => {
  const username = String(body?.username || '').trim()
  const password = String(body?.password || '')
  if (!/^[A-Za-z0-9_]{3,50}$/.test(username)) return fail(422, 4220, '用户名需为 3-50 位字母、数字或下划线')
  if (password.length < 6) return fail(422, 4220, '密码至少 6 位')
  if (state.users.some((u) => u.username === username && !u.is_deleted)) return fail(409, 4090, '用户名已存在')
  const row = {
    id: nextId(state.users),
    username,
    real_name: body?.real_name || null,
    role: body?.role || 'viewer',
    station_code: body?.station_code || '甘谷县公路养护管理站',
    phone: body?.phone || null,
    status: body?.status != null ? Number(body.status) : 1,
    is_deleted: 0,
    created_at: nowSpace(),
    updated_at: nowSpace()
  }
  state.users.push(row)
  markDirty('users', row)
  PASSWORDS[username] = password
  addAudit('create_user', 'user', username, `角色：${row.role}`, user.id)
  persist()
  return ok(userOut(row))
}, ['admin'])

def('PUT', '/system/users/:id', async ({ params, body, user }) => {
  const row = state.users.find((u) => String(u.id) === String(params.id) && !u.is_deleted)
  if (!row) return fail(404, 4004, '用户不存在')
  if (body?.real_name !== undefined) row.real_name = body.real_name
  if (body?.role !== undefined) row.role = body.role
  if (body?.station_code !== undefined) row.station_code = body.station_code
  if (body?.phone !== undefined) row.phone = body.phone
  if (body?.status !== undefined) row.status = Number(body.status)
  if (body?.password) PASSWORDS[row.username] = String(body.password)
  row.updated_at = nowSpace()
  markDirty('users', row)
  addAudit('update_user', 'user', row.username, `角色：${row.role}｜状态：${row.status}`, user.id)
  persist()
  return ok(userOut(row))
}, ['admin'])

def('DELETE', '/system/users/:id', async ({ params, user }) => {
  const row = state.users.find((u) => String(u.id) === String(params.id) && !u.is_deleted)
  if (!row) return fail(404, 4004, '用户不存在')
  row.is_deleted = 1
  row.status = 0
  row.updated_at = nowSpace()
  markDirty('users', row)
  markDeleted('users', row.id)
  addAudit('delete_user', 'user', row.username, '软删除并禁用登录', user.id)
  persist()
  return ok({ user_id: row.id, deleted: true })
}, ['admin'])

def('GET', '/system/audit-logs', async ({ query }) => {
  let list = auditRows()
  const action = query.get('action')
  if (action) list = list.filter((row) => row.action === action)
  const bizType = query.get('biz_type')
  if (bizType) list = list.filter((row) => row.biz_type === bizType)
  const actor = query.get('actor_id')
  if (actor) list = list.filter((row) => String(row.operator_id) === String(actor))
  const paged = paginate(list, query, 20, 100)
  return ok({ total: paged.total, page: paged.page, page_size: paged.page_size, list: paged.list })
}, ['approver', 'admin'])

// ---------------- 导出 ----------------
def('POST', '/exports/monthly-report', async ({ body, user }) => {
  const month = String(body?.month || nowSpace().slice(0, 7))
  const records = aliveRecords().filter((r) => monthOf(r.inspect_time) === month)
  const confirmed = records.filter((r) => r.status === 2)
  const plans = state.plans.filter((p) => p.plan_month === month)
  const orders = state.orders.filter((o) => monthOf(o.dispatched_at || o.created_at) === month)
  const finished = orders.filter((o) => o.status === 1)
  const metrics = loopMetrics(30)
  const filename = `月报_${month}.docx`
  addAudit('export', 'operation', filename, `月份：${month}`, user.id)
  persist()
  return ok({
    month,
    filename,
    download_url: `/api/v1/exports/download/${encodeURIComponent(filename)}`,
    size_bytes: 24576,
    summary: {
      records: records.length,
      confirmed: confirmed.length,
      plans: plans.length,
      published: plans.filter((p) => p.status === 1).length,
      orders: orders.length,
      finished: finished.length,
      loop_rate_percent: metrics.loop_rate_percent,
      lead_time_hours: metrics.lead_time_hours
    }
  })
}, ['approver', 'admin'])

def('GET', '/exports/download/:filename', async ({ params }) => {
  const filename = params.filename
  const text = [
    '甘谷云路 · 农村公路养护月报（演示导出）',
    `文件名：${filename}`,
    `生成时间：${nowSpace()}`,
    '',
    '本文件由纯静态演示环境生成，用于验证下载链路。',
    '正式环境将由后端按月度统计生成 docx 报表。',
    '',
    `巡查记录：${aliveRecords().length} 条`,
    `已确认入库：${aliveRecords().filter((r) => r.status === 2).length} 条`,
    `养护建议：${state.plans.length} 条`,
    `工单：${state.orders.length} 单`
  ].join('\n')
  const blob = new Blob([text], { type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' })
  return new Response(blob, {
    status: 200,
    headers: {
      'Content-Type': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
      'Content-Disposition': `attachment; filename*=UTF-8''${encodeURIComponent(filename)}`
    }
  })
})

// ---------------- Agent ----------------
function detectRouteCode(query) {
  const text = String(query || '')
  const hit = state.routes.find((route) => text.includes(route.route_code))
  return hit ? hit.route_code : (state.routes[0]?.route_code || 'X101')
}

function routeHealthPayload(routeCode) {
  const route = routeByCode(routeCode) || state.routes[0]
  const overview = routeOverview(route)
  return {
    route_code: route.route_code,
    route_name: route.route_name,
    length_km: route.length_km,
    pci_avg: overview.pci_avg,
    pci_min: overview.pci_min,
    pavement_units: overview.pavement_units,
    distribution: overview.distribution
  }
}

function makeAgentRun(query, user, opts = {}) {
  const maxSteps = Number(opts.max_steps || 5)
  const mode = opts.mode === 'quick' ? 'quick' : 'thinking'
  const toolSource = opts.tool_source === 'mcp' ? 'mcp' : 'local'
  const thinking = Boolean(opts.thinking)
  const sessionNo = opts.session_no || `S${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`
  const hits = searchChunks(query, 3)
  const routeCode = detectRouteCode(query)
  const health = routeHealthPayload(routeCode)
  const answer = [
    answerFromHits(query, hits),
    '',
    `补充路况参考：${health.route_code} ${health.route_name} 当前 PCI 均值 ${health.pci_avg}，最低 ${health.pci_min}，共 ${health.pavement_units} 个路段单元。`
  ].join('\n')
  const runNo = `AR${nowIso().replace(/[-:T]/g, '').slice(0, 14)}${String(state.agentRuns.length + 1).padStart(2, '0').slice(-2)}`
  const runId = nextId(state.agentRuns)
  const steps = [
    {
      step_index: 1,
      tool_name: 'search_knowledge_rag',
      tool_input: { query, top_k: 3 },
      tool_output: { count: hits.length, hits: hits.map((h) => ({ chunk_no: h.chunk_no, source: h.source_name, score: h.score })) },
      status: 0,
      error_message: null,
      latency_ms: 186
    },
    {
      step_index: 2,
      tool_name: 'query_route_health',
      tool_input: { route_code: routeCode },
      tool_output: health,
      status: 0,
      error_message: null,
      latency_ms: 74
    }
  ]
  const started = nowIso()
  const run = {
    id: runId,
    run_no: runNo,
    query,
    session_no: sessionNo,
    planner: 'local',
    plan_source: 'local',
    plan_meta: {
      model: llmInfo().model || 'local-rule',
      provider: llmInfo().provider || 'local',
      label: 'local',
      model_calls: 0,
      model_ms: 0,
      nudges: 0,
      auto_retrievals: 1,
      stop_reason: 'final_answer',
      budget_seconds: 30,
      total_ms: 864
    },
    thinking,
    reasoning: thinking ? `已识别问题涉及路线 ${routeCode}，先检索规范条文，再补充路况指标，最后组织处置建议。` : '',
    mode,
    tool_source: toolSource,
    used_vector: true,
    confidence: 0.86,
    tool_rounds: 1,
    tool_calls: steps.length,
    termination_reason: 'final_answer',
    llm_enabled: true,
    llm_provider: llmInfo().provider,
    llm_model: llmInfo().model,
    status: 0,
    answer,
    citations: citationsFromHits(hits),
    steps_count: steps.length,
    max_steps: maxSteps,
    duration_ms: 864,
    started_at: started,
    finished_at: nowIso(),
    error_message: null,
    stop_reason: null,
    actor_id: user.id,
    created_at: nowSpace()
  }
  state.agentRuns.push(run)
  markDirty('agentRuns', run)
  steps.forEach((step) => {
    const row = { ...step, id: nextId(state.agentSteps), run_id: runId }
    state.agentSteps.push(row)
    markDirty('agentSteps', row)
  })
  persist()
  return run
}

function runSummary(run) {
  return {
    run_no: run.run_no,
    actor_id: run.actor_id,
    query: run.query,
    session_no: run.session_no,
    planner: run.planner,
    plan_source: run.plan_source,
    llm_model: run.llm_model,
    llm_provider: run.llm_provider,
    model: run.llm_model,
    status: run.status,
    answer: run.answer,
    citations: run.citations || [],
    steps_count: run.steps_count,
    max_steps: run.max_steps,
    duration_ms: run.duration_ms,
    started_at: fmtIso(run.started_at),
    finished_at: fmtIso(run.finished_at),
    error_message: run.error_message,
    stop_reason: run.stop_reason
  }
}

function stepsOfRun(run) {
  const direct = state.agentSteps.filter((step) => Number(step.run_id) === Number(run.id))
  const list = direct.length ? direct : state.agentSteps.filter((step) => String(step.run_no || '') === run.run_no)
  return list
    .sort((a, b) => Number(a.step_index) - Number(b.step_index))
    .map((step) => ({
      step_index: step.step_index,
      tool_name: step.tool_name,
      tool_input: step.tool_input,
      tool_output: step.tool_output,
      status: step.status,
      error_message: step.error_message,
      latency_ms: step.latency_ms
    }))
}

function sessionKey(run) {
  return run.session_no || run.run_no
}

function sessionRows() {
  const map = new Map()
  for (const run of state.agentRuns) {
    const key = sessionKey(run)
    if (!map.has(key)) map.set(key, [])
    map.get(key).push(run)
  }
  return [...map.entries()].map(([sessionNo, runs]) => {
    runs.sort((a, b) => toTs(a.started_at || a.created_at) - toTs(b.started_at || b.created_at))
    const last = runs[runs.length - 1]
    return {
      session_no: sessionNo,
      title: String(runs[0].query || '未命名会话').slice(0, 40),
      rounds: runs.length,
      last_active: fmtSpace(last.started_at || last.created_at),
      last_run_no: last.run_no
    }
  }).sort((a, b) => String(b.last_active || '').localeCompare(String(a.last_active || '')))
}

def('GET', '/agent/tools', async ({ user }) => {
  const llm = llmInfo()
  return ok({
    planner: 'local',
    llm_enabled: true,
    llm_provider: llm.provider,
    llm_model: llm.model,
    llm_source: 'env',
    llm_provider_name: llm.provider_name,
    llm_api_key_set: true,
    fallback_llm: { enabled: false, provider: null, model: null },
    max_steps: 5,
    tool_timeout_seconds: 10,
    total_timeout_seconds: 30,
    llm_total_timeout_seconds: 90,
    tools: AGENT_TOOLS.map((tool) => ({
      name: tool.name,
      description: tool.description,
      parameters: tool.parameters,
      roles: tool.roles,
      allowed: tool.roles.includes(user.role)
    }))
  })
})

def('GET', '/agent/model-health', async () => {
  const llm = llmInfo()
  const health = {
    configured: true, provider: llm.provider || 'local', base_url: 'https://api.deepseek.com/v1',
    model: llm.model || 'deepseek-chat', api_key_set: true, api_key_tail: '****',
    status: 'ok', message: '模型服务可用', probe_ms: 42, reply: 'pong'
  }
  return ok({
    ...health,
    label: 'agent',
    source: 'env',
    provider_name: llm.provider_name,
    enabled: true,
    primary: health,
    fallback: { configured: false, status: 'disabled', message: '未配置备用模型' },
    active: `llm:${health.model}`,
    degraded: false
  })
})

def('POST', '/agent/run', async ({ body, user }) => {
  const query = String(body?.query || '').trim()
  if (query.length < 2) return fail(422, 4220, '问题至少 2 个字')
  const run = makeAgentRun(query, user, body || {})
  return ok({ ...run, steps: stepsOfRun(run) })
})

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

function sseResponse(signal, emitter) {
  const encoder = new TextEncoder()
  return new Response(new ReadableStream({
    async start(controller) {
      let closed = false
      const send = (event, data) => {
        if (signal && signal.aborted) throw new DOMException('Aborted', 'AbortError')
        if (closed) return
        const body = typeof data === 'string' ? data : JSON.stringify(data)
        controller.enqueue(encoder.encode(`${event ? `event: ${event}\n` : ''}data: ${body}\n\n`))
      }
      try {
        await emitter(send)
      } catch (err) {
        if (err && err.name === 'AbortError') {
          try { controller.error(err) } catch (e) { /* ignore */ }
          closed = true
          return
        }
        try { send('error', { message: String(err && err.message ? err.message : err) }) } catch (e) { /* ignore */ }
      } finally {
        if (!closed) {
          closed = true
          try { controller.close() } catch (e) { /* ignore */ }
        }
      }
    }
  }), {
    status: 200,
    headers: { 'Content-Type': 'text/event-stream; charset=utf-8', 'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no' }
  })
}

function splitText(text, size = 22) {
  const chars = Array.from(String(text || ''))
  const parts = []
  for (let i = 0; i < chars.length; i += size) parts.push(chars.slice(i, i + size).join(''))
  return parts
}

def('POST', '/agent/run/stream', async ({ body, user, signal }) => {
  const query = String(body?.query || '').trim()
  const run = makeAgentRun(query, user, body || {})
  return sseResponse(signal, async (send) => {
    send('start', { query, session_no: run.session_no, mode: run.mode, tool_source: run.tool_source })
    await sleep(40)
    send('round', { round: 1, text: '第 1 轮：规划知识检索与路况数据工具' })
    send('tool', { name: 'search_knowledge_rag', args: { query, top_k: 3 }, source: 'local', state: 'running' })
    await sleep(80)
    send('tool_result', { name: 'search_knowledge_rag', ok: true, content: `命中 ${run.citations.length} 条知识片段`, latency_ms: 186 })
    send('progress', { name: 'search_knowledge_rag', state: 'done', text: '知识检索完成' })
    send('tool', { name: 'query_route_health', args: { route_code: detectRouteCode(query) }, source: 'local', state: 'running' })
    await sleep(70)
    send('tool_result', { name: 'query_route_health', ok: true, content: '路况指标已获取', latency_ms: 74 })
    send('progress', { name: 'query_route_health', state: 'done', text: '路况查询完成' })
    if (run.thinking) {
      for (const part of splitText(run.reasoning, 26)) {
        send('thinking', { delta: part })
        await sleep(12)
      }
    }
    send('thought', {
      steps: run.steps_count ? [
        { step_index: 1, tool_name: 'search_knowledge_rag', summary: '检索规范条文', status: 0, latency_ms: 186 },
        { step_index: 2, tool_name: 'query_route_health', summary: '查询路线 PCI 指标', status: 0, latency_ms: 74 }
      ] : [],
      plan_source: 'local'
    })
    for (const part of splitText(run.answer, 26)) {
      send('answer_delta', { delta: part })
      await sleep(14)
    }
    send('done', { run: { ...run, steps: stepsOfRun(run) } })
  })
})

def('GET', '/agent/runs', async ({ query, user }) => {
  const scope = user.role === 'admin' ? 'all' : 'self'
  let list = state.agentRuns.filter((run) => scope === 'all' || Number(run.actor_id) === Number(user.id))
  list = list.sort((a, b) => toTs(b.started_at || b.created_at) - toTs(a.started_at || a.created_at))
  const paged = paginate(list, query, 10, 100)
  return ok({ total: paged.total, page: paged.page, page_size: paged.page_size, scope, list: paged.list.map(runSummary) })
})

def('GET', '/agent/runs/:no', async ({ params, user }) => {
  const run = state.agentRuns.find((item) => item.run_no === params.no)
  if (!run) return fail(404, 4004, '运行记录不存在')
  if (user.role !== 'admin' && Number(run.actor_id) !== Number(user.id)) return fail(403, 4030, '无权查看他人的问答记录')
  return ok({ ...runSummary(run), steps: stepsOfRun(run) })
})

def('GET', '/agent/sessions', async ({ query, user }) => {
  const scope = user.role === 'admin' ? 'all' : 'self'
  let rows = sessionRows()
  if (scope === 'self') {
    const mine = new Set(state.agentRuns.filter((r) => Number(r.actor_id) === Number(user.id)).map(sessionKey))
    rows = rows.filter((row) => mine.has(row.session_no))
  }
  const paged = paginate(rows, query, 10, 100)
  return ok({ total: paged.total, page: paged.page, page_size: paged.page_size, scope, list: paged.list })
})

def('GET', '/agent/sessions/:no', async ({ params }) => {
  const runs = state.agentRuns.filter((run) => sessionKey(run) === params.no)
  if (!runs.length) return fail(404, 4004, '会话不存在')
  runs.sort((a, b) => toTs(a.started_at || a.created_at) - toTs(b.started_at || b.created_at))
  return ok({
    session_no: params.no,
    rounds: runs.length,
    runs: runs.map((run) => ({ ...runSummary(run), reasoning: run.reasoning || '', thinking: run.thinking, steps: stepsOfRun(run) }))
  })
})

def('DELETE', '/agent/sessions/:no', async ({ params }) => {
  const runs = state.agentRuns.filter((run) => sessionKey(run) === params.no)
  if (!runs.length) return fail(404, 4004, '会话不存在')
  const ids = new Set(runs.map((r) => Number(r.id)))
  state.agentRuns = state.agentRuns.filter((run) => !ids.has(Number(run.id)))
  const steps = state.agentSteps.filter((step) => ids.has(Number(step.run_id)))
  state.agentSteps = state.agentSteps.filter((step) => !ids.has(Number(step.run_id)))
  runs.forEach((run) => markDeleted('agentRuns', run.run_no))
  steps.forEach((step) => markDeleted('agentSteps', step.id))
  persist()
  return ok({ session_no: params.no, runs: runs.length, steps: steps.length })
})

// ---------------- 多智能体协同 ----------------
const MULTI_ROLE_META = [
  { role: 'coordinator', name: '协调 Agent' },
  { role: 'data_agent', name: '路况数据员', tools: ['query_route_health', 'query_inspections'] },
  { role: 'weather_agent', name: '外部气象员', tools: ['query_weather', 'query_weather_alert'] },
  { role: 'policy_agent', name: '规程检索员', tools: ['search_knowledge_rag'] },
  { role: 'reviewer', name: '审核汇总 Agent' }
]

function multiAnswer(question) {
  const routeCode = detectRouteCode(question)
  const health = routeHealthPayload(routeCode)
  const hits = searchChunks(question, 3)
  return [
    '① 结论',
    `建议对 ${routeCode} 近期发现的病害安排养护，优先处置坑槽与裂缝，并在降雨窗口外实施灌缝与摊铺作业。`,
    '',
    '② 依据',
    `1. 路况数据员：${routeCode} PCI 均值 ${health.pci_avg}，最低 ${health.pci_min}，路段单元 ${health.pavement_units} 个。`,
    `2. 外部气象员：近三日以多云为主，无明显降水，适宜安排路面作业。`,
    `3. 规程检索员：${hits[0] ? `《${hits[0].source_name}》指出 ${String(hits[0].content || '').slice(0, 70)}` : '规范条文待补充'}。`,
    '',
    '③ 建议动作',
    '- 先处置影响行车安全的坑槽，再安排裂缝灌缝与封水。',
    '- 施工前复核作业区交通组织，按《公路养护安全作业规程》布设标志。',
    '- 完工后回传回执号，纳入闭环率统计。'
  ].join('\n')
}

function makeMultiRun(question, user) {
  const scenario = `评估${detectRouteCode(question)}路况与气象条件并给出养护建议`
  const plan = {
    scenario,
    assignments: [
      { role: 'data_agent', name: '路况数据员', task: '查询路线 PCI、病害分布与巡查记录', depends_on: [], tools: ['query_route_health', 'query_inspections'] },
      { role: 'weather_agent', name: '外部气象员', task: '查询近期天气与生效预警，评估施工窗口', depends_on: [], tools: ['query_weather', 'query_weather_alert'] },
      { role: 'policy_agent', name: '规程检索员', task: '检索降雨后路面养护处置条款', depends_on: ['data_agent'], tools: ['search_knowledge_rag'] }
    ]
  }
  const answer = multiAnswer(question)
  const runId = nextId(state.multiRuns)
  const run = {
    id: runId,
    user_id: user.id,
    question,
    scenario,
    plan,
    plan_source: 'model',
    blackboard: {
      data_agent: { role: 'data_agent', name: '路况数据员', summary: `${detectRouteCode(question)} 路况指标已获取`, ok: true, derived_from: [] },
      weather_agent: { role: 'weather_agent', name: '外部气象员', summary: '近三日无明显降水，适宜施工', ok: true, derived_from: [] },
      policy_agent: { role: 'policy_agent', name: '规程检索员', summary: '已检索到裂缝与坑槽处置条款', ok: true, derived_from: ['data_agent'] }
    },
    final_answer: answer,
    citations: searchChunks(question, 2).map((hit) => ({ source: hit.source_name, clause_no: hit.clause_no, score: hit.score, chunk_no: hit.chunk_no })),
    status: 'success',
    termination_reason: 'review_done',
    error_message: null,
    agent_count: 5,
    tool_calls: 4,
    elapsed_ms: 2680,
    created_at: nowSpace()
  }
  state.multiRuns.push(run)
  markDirty('multiRuns', run)
  const planStep = {
    id: nextId(state.multiSteps),
    run_id: runId,
    parent_step_id: null,
    seq: 0,
    agent_role: 'coordinator',
    agent_name: '协调 Agent',
    phase: 'plan',
    task: question,
    depends_on_list: [],
    status: 'success',
    tool_trace: [],
    result_brief_obj: plan,
    citations: [],
    error: null,
    elapsed_ms: 420,
    created_at: nowSpace()
  }
  state.multiSteps.push(planStep)
  markDirty('multiSteps', planStep)
  MULTI_ROLE_META.slice(1).forEach((meta, index) => {
    const step = {
      id: nextId(state.multiSteps),
      run_id: runId,
      parent_step_id: planStep.id,
      seq: index + 1,
      agent_role: meta.role,
      agent_name: meta.name,
      phase: meta.role === 'reviewer' ? 'review' : 'work',
      task: plan.assignments.find((a) => a.role === meta.role)?.task || '汇总并校验结论',
      depends_on_list: plan.assignments.find((a) => a.role === meta.role)?.depends_on || [],
      status: 'success',
      tool_trace: (meta.tools || []).map((tool) => ({ name: tool, args: {}, ok: true, brief: '完成' })),
      result_brief_obj: null,
      citations: [],
      error: null,
      elapsed_ms: 520 + index * 160,
      created_at: nowSpace()
    }
    state.multiSteps.push(step)
    markDirty('multiSteps', step)
  })
  persist()
  return run
}

def('POST', '/agent/multi/ask', async ({ body, user, signal }) => {
  const question = String(body?.question || '').trim()
  if (!question) return fail(422, 4220, '请输入研判问题')
  const run = makeMultiRun(question, user)
  const assignments = run.plan.assignments
  return sseResponse(signal, async (send) => {
    send('stage', { type: 'stage', phase: 'start', label: '协调 Agent 已接收问题，正在拆解任务' })
    await sleep(40)
    send('plan', { type: 'plan', scenario: run.scenario, source: 'model', assignments })
    assignments.forEach((item) => send('agent_start', { type: 'agent_start', role: item.role, name: item.name, task: item.task, tools: item.tools, depends_on: item.depends_on }))
    await sleep(60)
    for (const item of assignments) {
      if (item.tools && item.tools.length) {
        send('agent_tool', { type: 'agent_tool', role: item.role, name: item.tools[0], args: {}, ok: true, brief: '完成' })
        await sleep(30)
      }
      send('agent_delta', { type: 'agent_delta', role: item.role, kind: 'reasoning', text: `${item.name} 正在核对数据与规范依据…` })
      await sleep(30)
      send('agent_done', {
        type: 'agent_done', role: item.role, name: item.name, ok: true,
        summary: run.blackboard[item.role]?.summary || '已完成分内研判',
        elapsed_ms: 620, tool_calls: item.tools ? item.tools.length : 0, citations: []
      })
    }
    send('blackboard', {
      type: 'blackboard',
      entries: Object.values(run.blackboard).map((entry) => ({
        role: entry.role, name: entry.name, summary: entry.summary, ok: entry.ok, derived_from: entry.derived_from
      }))
    })
    send('stage', { type: 'stage', phase: 'review', label: '审核汇总 Agent 正在校验引用与结论' })
    await sleep(50)
    send('agent_done', { type: 'agent_done', role: 'reviewer', name: '审核汇总 Agent', ok: true, summary: '引用校验通过，已生成最终研判', elapsed_ms: 780, tool_calls: 0, citations: [] })
    send('stage', { type: 'stage', phase: 'answer', label: '正在输出结论' })
    for (const part of splitText(run.final_answer, 30)) {
      send('answer', { type: 'answer', content: part })
      await sleep(16)
    }
    send('citations', { type: 'citations', citations: run.citations })
    send('done', {
      type: 'done', run_id: run.id, status: 'success', termination_reason: 'review_done',
      elapsed_ms: run.elapsed_ms, agent_count: run.agent_count, tool_calls: run.tool_calls,
      plan_source: 'model', draft: false
    })
    send(null, '[DONE]')
  })
})

function multiStepOut(step) {
  return {
    id: step.id,
    parent_step_id: step.parent_step_id,
    seq: step.seq,
    role: step.agent_role,
    name: step.agent_name,
    phase: step.phase,
    task: step.task,
    depends_on: step.depends_on_list || [],
    status: step.status,
    tool_trace: step.tool_trace || [],
    result_brief: step.result_brief_obj,
    summary: step.result_brief_obj ? String(step.result_brief_obj).slice(0, 180) : null,
    citations: step.citations || [],
    error: step.error,
    elapsed_ms: step.elapsed_ms
  }
}

def('GET', '/agent/multi/runs', async ({ query }) => {
  const limit = Math.max(1, Number(query.get('limit') || 20))
  const list = [...state.multiRuns]
    .sort((a, b) => toTs(b.created_at) - toTs(a.created_at))
    .slice(0, limit)
    .map((run) => ({
      id: run.id, question: run.question, scenario: run.scenario, plan: run.plan,
      plan_source: run.plan_source, blackboard: run.blackboard, final_answer: run.final_answer,
      status: run.status, termination_reason: run.termination_reason, error_message: run.error_message,
      agent_count: run.agent_count, tool_calls: run.tool_calls, elapsed_ms: run.elapsed_ms,
      created_at: fmtSpace(run.created_at)
    }))
  return ok({ total: list.length, list })
})

def('GET', '/agent/multi/runs/:id', async ({ params }) => {
  const run = state.multiRuns.find((item) => String(item.id) === String(params.id))
  if (!run) return fail(404, 4004, '运行记录不存在')
  const steps = state.multiSteps
    .filter((step) => Number(step.run_id) === Number(run.id))
    .sort((a, b) => Number(a.seq) - Number(b.seq))
    .map(multiStepOut)
  return ok({
    id: run.id, question: run.question, scenario: run.scenario, plan: run.plan,
    plan_source: run.plan_source, blackboard: run.blackboard, final_answer: run.final_answer,
    status: run.status, termination_reason: run.termination_reason, error_message: run.error_message,
    agent_count: run.agent_count, tool_calls: run.tool_calls, elapsed_ms: run.elapsed_ms,
    created_at: fmtSpace(run.created_at), steps
  })
})

// ---------------- MCP ----------------
const MCP_RESOURCES = [
  { uri: 'gl://routes/ledger', name: '路线台账', description: '三条县道基础信息与 PCI 概况', mimeType: 'application/json' },
  { uri: 'gl://inspections/recent', name: '近期巡查', description: '最近巡查记录', mimeType: 'application/json' },
  { uri: 'gl://workorders/board', name: '工单看板', description: '工单状态与闭环指标', mimeType: 'application/json' },
  { uri: 'gl://knowledge/clauses', name: '规范条文', description: '内置规范条文库', mimeType: 'application/json' },
  { uri: 'gl://pci/indicators', name: 'PCI 指标', description: '路线 PCI 均值与等级分布', mimeType: 'application/json' },
  { uri: 'gl://schema/tables', name: '数据表结构', description: '演示数据表清单', mimeType: 'application/json' },
  { uri: 'gl://agent/latest-run', name: '最近问答', description: '最近一次智能体运行摘要', mimeType: 'application/json' },
  { uri: 'gl://mcp/capabilities', name: 'MCP 能力', description: '协议能力清单', mimeType: 'application/json' }
]
const MCP_TEMPLATES = [
  { uriTemplate: 'gl://tools/{tool_name}', name: '工具详情', description: '按工具名读取描述', example: 'gl://tools/search_knowledge', mimeType: 'application/json' },
  { uriTemplate: 'gl://routes/{route_code}', name: '路线详情', description: '按路线编码读取台账', example: 'gl://routes/X101', mimeType: 'application/json' },
  { uriTemplate: 'gl://knowledge/clauses/{doc_code}', name: '规范条文', description: '按规范编号读取条文', example: 'gl://knowledge/clauses/JTG 5142-2019', mimeType: 'application/json' }
]
const MCP_PROMPTS = [
  { name: 'distress-disposal', description: '生成病害处置建议', arguments: [{ name: 'distress_type', description: '病害类型', required: true }, { name: 'route_code', description: '路线编码', required: false }, { name: 'stk', description: '桩号', required: false }] },
  { name: 'inspection-handover', description: '生成巡查交接摘要', arguments: [{ name: 'route_code', description: '路线编码', required: true }, { name: 'date', description: '日期', required: false }] },
  { name: 'citation-audit', description: '审核回答引用是否充分', arguments: [{ name: 'question', description: '问题', required: true }, { name: 'answer', description: '回答', required: true }] },
  { name: 'tool-plan', description: '为问题规划工具调用', arguments: [{ name: 'question', description: '问题', required: true }] }
]

function mcpHandshake() {
  return {
    transport: 'streamable-http',
    session_id: `mcp-${Date.now().toString(36)}`,
    protocol_version: '2025-06-18',
    server: { name: 'ganguyunlu-mcp', version: '1.0.0' },
    capabilities: { tools: { listChanged: false }, resources: { subscribe: true, listChanged: false }, prompts: { listChanged: false }, logging: {} },
    frames: 12
  }
}

function mcpToolSchema(tool) {
  const properties = {}
  Object.entries(tool.parameters || {}).forEach(([key, desc]) => {
    properties[key] = { type: 'string', description: desc }
  })
  return { type: 'object', properties, required: Object.keys(tool.parameters || {}).slice(0, 1) }
}

function mcpToolResult(name, args) {
  let payload
  if (name === 'query_route_health') payload = routeHealthPayload(args.route_code || 'X101')
  else if (name === 'query_inspections') {
    payload = {
      total: aliveRecords().length,
      list: aliveRecords().slice(0, Number(args.limit || 5)).map((r) => ({
        record_id: r.record_id, route_code: r.route_code, stk: r.stk_raw, status: r.status, inspect_time: fmtIso(r.inspect_time)
      }))
    }
  } else if (name === 'get_element_detail') payload = elementDetail(args.element_id) || { error: 'not_found' }
  else if (name === 'calculate_metrics') payload = loopMetrics(args.window_days || 30)
  else if (name === 'query_weather') {
    payload = { city: args.city || '甘谷县', days: Array.from({ length: Number(args.days || 3) }, (_, i) => ({ date: addMonths(nowSpace().slice(0, 7), 0) + `-${pad(Math.min(28, new Date().getDate() + i))}`, weather: '多云', temp: '8~19℃', rain_mm: 0 })) }
  } else if (name === 'query_weather_alert') payload = { city: args.city || '甘谷县', alerts: [] }
  else if (name === 'query_rain_nowcast') payload = { city: args.city || '甘谷县', minutes: Array.from({ length: 6 }, (_, i) => ({ offset: i * 20, rain_mm: 0 })) }
  else if (name === 'web_search') payload = { query: args.query || '', results: [] }
  else if (name === 'search_knowledge' || name === 'search_knowledge_rag') payload = { query: args.query || '', hits: searchChunks(args.query || '', args.top_k || 3) }
  else payload = { ok: true }
  return { content: [{ type: 'text', text: JSON.stringify(payload, null, 2) }] }
}

function mcpResourceText(uri) {
  if (uri === 'gl://routes/ledger') {
    return JSON.stringify(state.routes.map((route) => ({ ...routeOut(route), ...routeOverview(route) })), null, 2)
  }
  if (uri === 'gl://inspections/recent') {
    return JSON.stringify(aliveRecords().slice(0, 10).map(recordOut), null, 2)
  }
  if (uri === 'gl://workorders/board') {
    return JSON.stringify({ metrics: loopMetrics(30), list: state.orders.slice(0, 10).map(orderOut) }, null, 2)
  }
  if (uri === 'gl://knowledge/clauses') {
    return JSON.stringify(state.clauses.filter((c) => !c.is_deleted), null, 2)
  }
  if (uri === 'gl://pci/indicators') {
    return JSON.stringify(state.routes.map((route) => routeHealthPayload(route.route_code)), null, 2)
  }
  if (uri === 'gl://schema/tables') {
    return JSON.stringify({ tables: Object.keys(TABLE_META), rows: Object.fromEntries(Object.entries(TABLE_META).map(([key, meta]) => [key, state[meta.arr].length])) }, null, 2)
  }
  if (uri === 'gl://agent/latest-run') {
    const latest = [...state.agentRuns].sort((a, b) => toTs(b.started_at) - toTs(a.started_at))[0]
    return JSON.stringify(latest ? runSummary(latest) : {}, null, 2)
  }
  if (uri === 'gl://mcp/capabilities') {
    return JSON.stringify({ tools: AGENT_TOOLS.map((t) => t.name), resources: MCP_RESOURCES.map((r) => r.uri), prompts: MCP_PROMPTS.map((p) => p.name) }, null, 2)
  }
  if (uri.startsWith('gl://routes/')) {
    const code = uri.split('/').pop()
    return JSON.stringify(routeHealthPayload(code), null, 2)
  }
  if (uri.startsWith('gl://tools/')) {
    const name = uri.split('/').pop()
    const tool = AGENT_TOOLS.find((t) => t.name === name)
    return JSON.stringify(tool || {}, null, 2)
  }
  if (uri.startsWith('gl://knowledge/clauses/')) {
    const code = decodeURIComponent(uri.split('/').pop())
    return JSON.stringify(state.clauses.filter((c) => c.doc_code === code), null, 2)
  }
  return JSON.stringify({ error: 'resource_not_found', uri })
}

function mcpTraceFrame(direction, method, payload) {
  const frame = {
    direction,
    method,
    transport: 'streamable-http',
    ts: Math.floor(Date.now() / 1000),
    payload: typeof payload === 'string' ? payload : JSON.stringify(payload)
  }
  state.extras.mcpFrames.push(frame)
  return frame
}

def('GET', '/mcp/status', async () => {
  const sessions = Array.from({ length: 2 }, (_, i) => ({
    session_id: `mcp-session-${i + 1}`,
    protocol_version: '2025-06-18',
    transport: 'streamable-http',
    frames: 12 - i * 3
  }))
  return ok({
    server: { name: 'ganguyunlu-mcp', version: '1.0.0' },
    protocol_version: '2025-06-18',
    supported_versions: ['2025-06-18', '2025-03-26', '2024-11-05'],
    capabilities: {
      tools: { listChanged: false }, resources: { subscribe: true, listChanged: false },
      prompts: { listChanged: false }, logging: {}, completion: {}
    },
    instructions: '甘谷云路 MCP 服务：按当前账号角色过滤工具、资源与提示词。',
    methods: ['initialize', 'notifications/initialized', 'tools/list', 'tools/call', 'resources/list', 'resources/read', 'prompts/list', 'prompts/get', 'ping'],
    transports: ['streamable-http', 'stdio', 'inprocess'],
    current_transport: 'streamable-http',
    stdio_available: true,
    stdio_note: 'stdio 入口位于 backend/scripts/mcp_stdio_server.py',
    tools: AGENT_TOOLS.length,
    resources: MCP_RESOURCES.length,
    resource_templates: MCP_TEMPLATES.length,
    prompts: MCP_PROMPTS.length,
    sessions,
    trace_frames: state.extras.mcpFrames.length || 24,
    endpoint: '/api/v1/mcp',
    stdio_entry: 'backend/scripts/mcp_stdio_server.py',
    tool_source: 'local',
    role_filtered: true,
    session_store: 'memory'
  })
})

def('GET', '/mcp/meta', async ({ user }) => {
  const tools = AGENT_TOOLS.filter((tool) => tool.roles.includes(user.role)).map((tool) => ({
    name: tool.name, title: tool.description, description: tool.description,
    roles: tool.roles, inputSchema: mcpToolSchema(tool)
  }))
  return ok({
    tools,
    resources: MCP_RESOURCES,
    templates: MCP_TEMPLATES,
    prompts: MCP_PROMPTS,
    capabilities: { tools: {}, resources: {}, prompts: {} },
    server: { name: 'ganguyunlu-mcp', version: '1.0.0' },
    versions: ['2025-06-18', '2025-03-26', '2024-11-05'],
    roles: ['admin', 'technician', 'approver', 'viewer'],
    endpoint: '/api/v1/mcp'
  })
})

def('GET', '/mcp/tools', async ({ user }) => {
  const tools = AGENT_TOOLS.filter((tool) => tool.roles.includes(user.role)).map((tool) => ({
    name: tool.name, description: tool.description, inputSchema: mcpToolSchema(tool), roles: tool.roles
  }))
  return ok({ tools, handshake: mcpHandshake() })
})

def('GET', '/mcp/resources', async () => ok({ resources: MCP_RESOURCES, templates: MCP_TEMPLATES, handshake: mcpHandshake() }))
def('GET', '/mcp/prompts', async () => ok({ prompts: MCP_PROMPTS, handshake: mcpHandshake() }))

def('POST', '/mcp/invoke', async ({ body, user }) => {
  const tool = String(body?.tool || 'search_knowledge')
  const def = AGENT_TOOLS.find((t) => t.name === tool)
  if (!def) return fail(404, 4004, '工具不存在')
  if (!def.roles.includes(user.role)) return fail(403, 4030, '当前角色无权调用该工具')
  mcpTraceFrame('request', 'tools/call', { tool, arguments: body?.arguments || {} })
  const result = mcpToolResult(tool, body?.arguments || {})
  mcpTraceFrame('response', 'tools/call', { tool, ok: true })
  persist()
  return ok({
    transport: body?.transport || 'inprocess',
    elapsed_ms: 46,
    initialized: true,
    discovered_tools: AGENT_TOOLS.map((t) => t.name),
    result,
    handshake: mcpHandshake()
  })
})

def('POST', '/mcp/resources/read', async ({ body }) => {
  const uri = String(body?.uri || '')
  mcpTraceFrame('request', 'resources/read', { uri })
  const text = mcpResourceText(uri)
  mcpTraceFrame('response', 'resources/read', { uri, bytes: text.length })
  persist()
  return ok({ uri, result: { contents: [{ uri, mimeType: 'application/json', text }] }, handshake: mcpHandshake() })
})

def('POST', '/mcp/prompts/get', async ({ body }) => {
  const name = String(body?.name || '')
  const args = body?.arguments || {}
  const prompt = MCP_PROMPTS.find((p) => p.name === name)
  if (!prompt) return fail(404, 4004, '提示词不存在')
  mcpTraceFrame('request', 'prompts/get', { name })
  const text = `【${prompt.description}】\n参数：${JSON.stringify(args, null, 2)}\n请依据甘谷云路知识库与路况数据生成结构化建议，并标注引用出处。`
  mcpTraceFrame('response', 'prompts/get', { name })
  persist()
  return ok({ name, result: { messages: [{ role: 'user', content: { type: 'text', text } }] }, handshake: mcpHandshake() })
})

def('GET', '/mcp/trace', async ({ query }) => {
  const limit = Math.max(1, Number(query.get('limit') || 60))
  return ok({
    frames: state.extras.mcpFrames.slice(-limit),
    sessions: (await Promise.resolve([{ session_id: 'mcp-session-1', protocol_version: '2025-06-18' }]))
  })
})

def('POST', '/mcp/ask', async ({ body, signal }) => {
  const question = String(body?.question || '').trim()
  const hits = searchChunks(question, 3)
  const answer = answerFromHits(question, hits)
  return sseResponse(signal, async (send) => {
    send(null, { type: 'mcp', protocol_version: '2025-06-18', transport: 'streamable-http', tools: AGENT_TOOLS.map((t) => t.name), session_id: `mcp-${Date.now().toString(36)}` })
    await sleep(40)
    send(null, { type: 'tool', round: 1, name: 'search_knowledge_rag', source: 'mcp' })
    await sleep(50)
    for (const part of splitText(answer, 30)) {
      send(null, { type: 'answer', content: part })
      await sleep(12)
    }
    send(null, { type: 'done', status: 'ok', termination_reason: 'final_answer', tool_calls: 1, tool_source: 'mcp' })
    send(null, '[DONE]')
  })
})

def('DELETE', '/mcp', async () => ok({ closed: true, session_id: 'mcp-session-1' }))

def('POST', '/mcp', async ({ body }) => {
  const message = Array.isArray(body) ? body[0] : body
  const id = message?.id != null ? message.id : null
  const method = message?.method
  if (method === 'initialize') {
    return jsonResponse({
      jsonrpc: '2.0', id,
      result: { protocolVersion: '2025-06-18', capabilities: { tools: {}, resources: {}, prompts: {} }, serverInfo: { name: 'ganguyunlu-mcp', version: '1.0.0' } }
    }, 200)
  }
  if (method === 'tools/list') {
    return jsonResponse({ jsonrpc: '2.0', id, result: { tools: AGENT_TOOLS.map((tool) => ({ name: tool.name, description: tool.description, inputSchema: mcpToolSchema(tool) })) } }, 200)
  }
  if (method === 'tools/call') {
    return jsonResponse({ jsonrpc: '2.0', id, result: mcpToolResult(message?.params?.name, message?.params?.arguments || {}) }, 200)
  }
  return jsonResponse({ jsonrpc: '2.0', id, result: { ok: true } }, 200)
})

// ---------------- 模型服务 ----------------
function providerOut(provider) {
  return {
    id: provider.id,
    name: provider.name,
    vendor: provider.vendor,
    model: provider.model,
    base_url: provider.base_url,
    key_saved: Boolean(provider.api_key),
    is_default: Boolean(provider.is_default),
    enabled: Boolean(provider.enabled),
    remark: provider.remark,
    created_at: fmtIso(provider.created_at)
  }
}

def('GET', '/models/presets', async () => ok({
  list: {
    deepseek: { name: 'DeepSeek', base_url: 'https://api.deepseek.com/v1', model: 'deepseek-chat' },
    dashscope: { name: '通义千问', base_url: 'https://dashscope.aliyuncs.com/compatible-mode/v1', model: 'qwen-plus' },
    custom: { name: '', base_url: '', model: '' }
  }
}))

def('GET', '/models/providers', async () => {
  const providers = state.providers.filter((p) => !p.is_deleted)
  const def = providers.find((p) => p.is_default && p.enabled) || providers.find((p) => p.enabled) || providers[0]
  return ok({
    list: providers.map(providerOut),
    default_model: def ? `${def.name} · ${def.model}` : null,
    max_mb: 20
  })
})

def('POST', '/models/providers', async ({ body }) => {
  if (!body?.name || !body?.model || !body?.base_url) return fail(422, 4220, '名称、模型与接口地址必填')
  if (!body?.api_key) return fail(422, 4220, '新增服务商必须填写 API Key')
  const provider = {
    id: nextId(state.providers),
    name: body.name, vendor: body.vendor || 'custom', model: body.model, base_url: body.base_url,
    api_key: String(body.api_key), is_default: body.is_default ? 1 : 0, enabled: body.enabled === false ? 0 : 1,
    remark: body.remark || null, is_deleted: 0, created_at: nowSpace(), updated_at: nowSpace()
  }
  if (provider.is_default) state.providers.forEach((p) => { p.is_default = 0 })
  state.providers.push(provider)
  markDirty('providers', provider)
  persist()
  return ok(providerOut(provider))
}, ['admin'])

def('PUT', '/models/providers/:id', async ({ params, body }) => {
  const provider = state.providers.find((p) => String(p.id) === String(params.id) && !p.is_deleted)
  if (!provider) return fail(404, 4004, '服务商不存在')
  if (body?.name !== undefined) provider.name = body.name
  if (body?.vendor !== undefined) provider.vendor = body.vendor
  if (body?.model !== undefined) provider.model = body.model
  if (body?.base_url !== undefined) provider.base_url = body.base_url
  if (body?.remark !== undefined) provider.remark = body.remark
  if (body?.enabled !== undefined) provider.enabled = body.enabled ? 1 : 0
  if (body?.is_default) {
    state.providers.forEach((p) => { p.is_default = 0 })
    provider.is_default = 1
  }
  if (body?.api_key) provider.api_key = String(body.api_key)
  provider.updated_at = nowSpace()
  markDirty('providers', provider)
  state.providers.forEach((p) => { if (Number(p.id) !== Number(provider.id)) markDirty('providers', p) })
  persist()
  return ok(providerOut(provider))
}, ['admin'])

def('DELETE', '/models/providers/:id', async ({ params }) => {
  const provider = state.providers.find((p) => String(p.id) === String(params.id) && !p.is_deleted)
  if (!provider) return fail(404, 4004, '服务商不存在')
  provider.is_deleted = 1
  markDirty('providers', provider)
  markDeleted('providers', provider.id)
  persist()
  return ok({ id: provider.id })
}, ['admin'])

def('POST', '/models/providers/:id/default', async ({ params }) => {
  const provider = state.providers.find((p) => String(p.id) === String(params.id) && !p.is_deleted)
  if (!provider) return fail(404, 4004, '服务商不存在')
  state.providers.forEach((p) => { p.is_default = Number(p.id) === Number(provider.id) ? 1 : 0; markDirty('providers', p) })
  persist()
  return ok(providerOut(provider))
})

def('POST', '/models/providers/:id/test', async ({ params }) => {
  const provider = state.providers.find((p) => String(p.id) === String(params.id) && !p.is_deleted)
  if (!provider) return fail(404, 4004, '服务商不存在')
  return ok({
    configured: true, provider: provider.vendor, base_url: provider.base_url, model: provider.model,
    api_key_set: true, api_key_tail: '****', status: 'ok', message: `连接成功：${provider.name} · ${provider.model}`,
    probe_ms: 38, reply: 'pong'
  })
})

// ---------------- 编排 ----------------
def('GET', '/orchestration', async () => {
  const cfg = state.orchestration
  return ok({
    agent_name: cfg.agent_name,
    system_prompt: cfg.system_prompt,
    temperature: Number(cfg.temperature),
    retrieval_enabled: Boolean(cfg.retrieval_enabled),
    top_k: Number(cfg.top_k),
    graph: cfg.graph,
    updated_at: fmtSpace(cfg.updated_at)
  })
})

def('PUT', '/orchestration', async ({ body }) => {
  const cfg = state.orchestration
  if (body?.agent_name !== undefined) cfg.agent_name = body.agent_name
  if (body?.system_prompt !== undefined) cfg.system_prompt = body.system_prompt
  if (body?.temperature !== undefined) cfg.temperature = Number(body.temperature)
  if (body?.retrieval_enabled !== undefined) cfg.retrieval_enabled = body.retrieval_enabled ? 1 : 0
  if (body?.top_k !== undefined) cfg.top_k = Number(body.top_k)
  if (body?.graph) cfg.graph = body.graph
  cfg.updated_at = nowSpace()
  persist()
  return ok({ updated_at: fmtSpace(cfg.updated_at) })
}, ['admin'])

// ---------------- 问答评估 ----------------
const RULE_META = {
  1: { label: '检索命中', default: true }, 2: { label: '关键词覆盖', default: true },
  3: { label: '最少来源数', default: true }, 4: { label: 'Top1 相关', default: true },
  5: { label: '无空引用', default: true }, 6: { label: '引用编号连续', default: true },
  7: { label: '引用正文一致', default: false }, 8: { label: '资料外诚实拒答', default: false },
  9: { label: '答案非空', default: false }, 10: { label: '概览类不深检索', default: false, na: true },
  11: { label: '格式规范', default: false }
}

function makeEvalRun(cases, opts = {}) {
  const rows = cases.map((item) => {
    const hits = searchChunks(item.question, opts.k || 5)
    const rules = {}
    for (let i = 1; i <= 11; i += 1) rules[i] = { pass: i === 10 ? false : true, na: i === 10 }
    return {
      case_no: item.case_no,
      question: item.question,
      expect_keywords: String(item.expect_keywords || '').split(',').map((s) => s.trim()).filter(Boolean),
      hit: true,
      rules,
      top1: hits[0] ? hits[0].source_name : null,
      top_scores: hits.slice(0, 3).map((hit) => ({ source: hit.source_name, score: hit.score })),
      top1_score: hits[0] ? hits[0].score : null,
      oos_ok: null,
      refused: false,
      n_cites: hits.length,
      grounded: true,
      passed: true,
      latency_ms: 90 + (item.id % 7) * 11,
      answer: answerFromHits(item.question, hits),
      citations: hits.map((hit) => hit.source_name),
      citation_count: hits.length,
      mode: opts.mode || 'hybrid'
    }
  })
  const rulesSummary = {}
  for (let i = 1; i <= 11; i += 1) {
    const pass = rows.filter((row) => row.rules[i] && row.rules[i].pass).length
    const na = rows.filter((row) => row.rules[i] && row.rules[i].na).length
    rulesSummary[i] = { pass, fail: rows.length - pass - na, na }
  }
  const runNo = `ER${nowIso().replace(/[-:T]/g, '').slice(0, 14)}${String(state.evalRuns.length + 1).padStart(2, '0')}`
  const run = {
    id: nextId(state.evalRuns),
    run_no: runNo,
    run_name: opts.run_name || null,
    k: opts.k || 5,
    with_answer: opts.with_answer ? 1 : 0,
    mode: opts.mode || 'hybrid',
    review: 0,
    total: rows.length,
    passed: rows.length,
    hit_count: rows.filter((row) => row.hit).length,
    grounded_count: rows.filter((row) => row.grounded).length,
    status: 0,
    duration_ms: 420 + rows.length * 37,
    created_at: nowIso(),
    detail: rows
  }
  state.evalRuns.push(run)
  markDirty('evalRuns', run)
  persist()
  return {
    run_no: run.run_no, id: run.id, total: run.total, passed: run.passed,
    hit_count: run.hit_count, grounded_count: run.grounded_count, duration_ms: run.duration_ms,
    mode: run.mode, k: run.k, with_answer: Boolean(run.with_answer), run_name: run.run_name,
    created_at: run.created_at,
    summary: {
      total: run.total, passed: run.passed, hit_count: run.hit_count, grounded_count: run.grounded_count,
      rules_summary: rulesSummary, machine_pass_rate: 1, mode: run.mode, k: run.k,
      with_answer: Boolean(run.with_answer), run_name: run.run_name, duration_ms: run.duration_ms
    },
    rows,
    rule_meta: RULE_META
  }
}

function selectedEvalCases(body) {
  const enabled = state.evalCases.filter((c) => !c.is_deleted && Number(c.enabled) === 1)
  if (Array.isArray(body?.case_ids) && body.case_ids.length) {
    const ids = new Set(body.case_ids.map(String))
    return enabled.filter((c) => ids.has(String(c.id)))
  }
  return enabled
}

def('GET', '/rag-eval/cases', async () => ok({ list: state.evalCases.filter((c) => !c.is_deleted) }))

def('POST', '/rag-eval/cases', async ({ body }) => {
  const row = {
    id: nextId(state.evalCases),
    case_no: `EC${nowIso().replace(/[-:T]/g, '').slice(0, 14)}`,
    question: String(body?.question || ''),
    expect_keywords: String(body?.expect_keywords || ''),
    min_sources: Number(body?.min_sources || 1),
    enabled: body?.enabled === false ? 0 : 1,
    remark: body?.remark || null,
    is_deleted: 0,
    created_at: nowSpace(),
    updated_at: nowSpace()
  }
  state.evalCases.push(row)
  markDirty('evalCases', row)
  persist()
  return ok(row)
})

def('PUT', '/rag-eval/cases/:id', async ({ params, body }) => {
  const row = state.evalCases.find((c) => String(c.id) === String(params.id) && !c.is_deleted)
  if (!row) return fail(404, 4004, '用例不存在')
  ;['question', 'expect_keywords', 'remark'].forEach((key) => { if (body?.[key] !== undefined) row[key] = body[key] })
  if (body?.min_sources !== undefined) row.min_sources = Number(body.min_sources)
  if (body?.enabled !== undefined) row.enabled = body.enabled ? 1 : 0
  row.updated_at = nowSpace()
  markDirty('evalCases', row)
  persist()
  return ok(row)
})

def('DELETE', '/rag-eval/cases/:id', async ({ params }) => {
  const row = state.evalCases.find((c) => String(c.id) === String(params.id) && !c.is_deleted)
  if (!row) return fail(404, 4004, '用例不存在')
  row.is_deleted = 1
  markDirty('evalCases', row)
  markDeleted('evalCases', row.id)
  persist()
  return ok({ id: row.id })
})

def('POST', '/rag-eval/seed', async () => {
  const existing = new Set(state.evalCases.filter((c) => !c.is_deleted).map((c) => c.question))
  const samples = [
    ['沥青路面坑槽修补有哪些要求？', '坑槽'],
    ['路面裂缝如何评定与处理？', '裂缝'],
    ['PCI 指标如何计算与分级？', 'PCI'],
    ['桥涵养护检查频率有什么规定？', '桥涵'],
    ['农村公路日常养护包括哪些内容？', '日常养护']
  ]
  let count = 0
  for (const [question, keyword] of samples) {
    if (existing.has(question)) continue
    const row = {
      id: nextId(state.evalCases),
      case_no: `EC${nowSpace().replace(/[-: ]/g, '').slice(0, 14)}${count}`,
      question, expect_keywords: keyword, min_sources: 1, enabled: 1, remark: null,
      is_deleted: 0, created_at: nowSpace(), updated_at: nowSpace()
    }
    state.evalCases.push(row)
    markDirty('evalCases', row)
    count += 1
  }
  persist()
  return ok({ count })
})

def('POST', '/rag-eval/run', async ({ body }) => {
  const cases = selectedEvalCases(body)
  if (!cases.length) return fail(400, 4000, '没有可运行的评估用例')
  return ok(makeEvalRun(cases, body || {}))
})

function evalJobPayload(job) {
  if (job.result) {
    return {
      job_id: job.job_id, status: 'done', done: job.total, total: job.total,
      question: '评估完成', passed_count: job.result.passed, elapsed_ms: job.result.duration_ms,
      result: job.result, error: null, started_at: job.started_at
    }
  }
  return {
    job_id: job.job_id, status: 'running', done: 0, total: job.total,
    question: '正在准备评估用例…', passed_count: 0, elapsed_ms: 0,
    result: null, error: null, started_at: job.started_at
  }
}

def('POST', '/rag-eval/run/jobs', async ({ body }) => {
  const cases = selectedEvalCases(body)
  if (!cases.length) return fail(400, 4000, '没有可运行的评估用例')
  const jobId = `JOB${Date.now().toString(36)}`
  const job = {
    job_id: jobId,
    total: cases.length,
    body: body || {},
    result: null,
    started_at: Math.floor(Date.now() / 1000)
  }
  state.extras.evalJobs[jobId] = job
  return ok(evalJobPayload(job))
})

def('GET', '/rag-eval/run/jobs/:id', async ({ params }) => {
  const job = state.extras.evalJobs[params.id]
  if (!job) return fail(404, 4004, '评估任务不存在')
  if (!job.result) {
    const cases = selectedEvalCases(job.body)
    job.result = makeEvalRun(cases, job.body)
  }
  return ok(evalJobPayload(job))
})

def('GET', '/rag-eval/runs', async ({ query }) => {
  const list = [...state.evalRuns]
    .sort((a, b) => Number(b.id) - Number(a.id))
    .map((run) => ({
      id: run.id, run_no: run.run_no, run_name: run.run_name, k: run.k,
      with_answer: Boolean(run.with_answer), mode: run.mode, review: run.review,
      total: run.total, passed: run.passed, hit_count: run.hit_count, grounded_count: run.grounded_count,
      status: run.status, duration_ms: run.duration_ms, created_at: fmtIso(run.created_at)
    }))
  const paged = paginate(list, query, 20, 100)
  return ok({ total: paged.total, page: paged.page, page_size: paged.page_size, list: paged.list })
})

def('GET', '/rag-eval/runs/:no', async ({ params }) => {
  const run = state.evalRuns.find((item) => item.run_no === params.no)
  if (!run) return fail(404, 4004, '运行记录不存在')
  return ok({
    id: run.id, run_no: run.run_no, run_name: run.run_name, k: run.k,
    with_answer: Boolean(run.with_answer), mode: run.mode, review: run.review,
    total: run.total, passed: run.passed, hit_count: run.hit_count, grounded_count: run.grounded_count,
    status: run.status, duration_ms: run.duration_ms, created_at: fmtIso(run.created_at),
    detail: run.detail || []
  })
})

def('PUT', '/rag-eval/runs/:no/review', async ({ params, body }) => {
  const run = state.evalRuns.find((item) => item.run_no === params.no)
  if (!run) return fail(404, 4004, '运行记录不存在')
  run.review = Number(body?.review || 0)
  markDirty('evalRuns', run)
  persist()
  return ok({ run_no: run.run_no, review: run.review })
})

// ---------------- 可视化编排 ----------------
function flowSummary(flow) {
  return { id: flow.id, name: flow.name, is_active: Boolean(flow.is_active), node_count: (flow.nodes || []).length, edge_count: (flow.edges || []).length, updated_at: fmtSpace(flow.updated_at) }
}

function activeFlow() {
  return state.flows.find((f) => Number(f.is_active) === 1) || state.flows[0]
}

function validateFlowGraph(nodes, edges) {
  const errors = []
  if (!Array.isArray(nodes) || !nodes.length) errors.push('至少需要一个节点')
  if (!Array.isArray(nodes) || !nodes.some((n) => n.type === 'start')) errors.push('至少需要一个「开始」节点')
  if (!Array.isArray(nodes) || !nodes.some((n) => n.type === 'end')) errors.push('至少需要一个「结束」节点')
  const ids = new Set((nodes || []).map((n) => n.id))
  ;(edges || []).forEach((edge) => {
    if (!ids.has(edge.source)) errors.push(`连线 ${edge.id} 的起点不存在`)
    if (!ids.has(edge.target)) errors.push(`连线 ${edge.id} 的终点不存在`)
  })
  return errors
}

def('GET', '/flow/tools', async () => ok({ tools: FLOW_TOOLS }))

def('GET', '/flow/list', async () => ok({ list: state.flows.map(flowSummary) }))

def('GET', '/flow', async ({ query }) => {
  const id = query.get('flow_id')
  const flow = id ? state.flows.find((f) => String(f.id) === String(id)) : activeFlow()
  if (!flow) return fail(404, 4004, '编排方案不存在')
  return ok({
    id: flow.id, name: flow.name, nodes: flow.nodes || [], edges: flow.edges || [],
    is_active: Boolean(flow.is_active), updated_at: fmtSpace(flow.updated_at)
  })
})

def('PUT', '/flow', async ({ body }) => {
  const nodes = body?.nodes || []
  const edges = body?.edges || []
  const errors = validateFlowGraph(nodes, edges)
  if (errors.length) return jsonResponse({ detail: errors.join('；') }, 400)
  let flow = body?.id ? state.flows.find((f) => String(f.id) === String(body.id)) : null
  if (!flow) {
    flow = { id: nextId(state.flows), is_active: 0 }
    state.flows.push(flow)
  }
  flow.name = body?.name || flow.name || '未命名方案'
  flow.nodes = nodes
  flow.edges = edges
  flow.updated_at = nowSpace()
  if (body?.activate) state.flows.forEach((f) => { f.is_active = Number(f.id) === Number(flow.id) ? 1 : 0 })
  markDirty('flows', flow)
  persist()
  return ok({ id: flow.id, is_active: Boolean(flow.is_active), node_count: nodes.length, edge_count: edges.length })
}, ['admin'])

def('POST', '/flow/activate', async ({ body }) => {
  const flow = state.flows.find((f) => String(f.id) === String(body?.id))
  if (!flow) return fail(404, 404, '编排方案不存在')
  state.flows.forEach((f) => { f.is_active = Number(f.id) === Number(flow.id) ? 1 : 0; markDirty('flows', f) })
  persist()
  return ok({ id: flow.id })
})

def('DELETE', '/flow/:id', async ({ params }) => {
  if (state.flows.length <= 1) return jsonResponse({ detail: '至少保留一个编排方案，不能删除最后一个' }, 400)
  const flow = state.flows.find((f) => String(f.id) === String(params.id))
  if (!flow) return fail(404, 404, '编排方案不存在')
  state.flows = state.flows.filter((f) => f !== flow)
  markDeleted('flows', flow.id)
  if (Number(flow.is_active) === 1 && state.flows[0]) {
    state.flows[0].is_active = 1
    markDirty('flows', state.flows[0])
  }
  persist()
  return ok({ id: flow.id })
}, ['admin'])

def('POST', '/flow/validate', async ({ body }) => {
  const errors = validateFlowGraph(body?.nodes || [], body?.edges || [])
  if (errors.length) return jsonResponse({ code: 1, message: '流程图校验未通过', data: { errors } }, 200)
  return ok({ errors: [] })
})

def('POST', '/flow/run', async ({ body }) => {
  const flow = body?.flow_id ? state.flows.find((f) => String(f.id) === String(body.flow_id)) : activeFlow()
  if (!flow) return fail(404, 4004, '编排方案不存在')
  const question = String(body?.question || '')
  const hits = searchChunks(question, 3)
  const nodes = flow.nodes || []
  const steps = nodes.map((node, index) => ({
    node_id: node.id,
    type: node.type || node.kind || 'tool',
    label: (node.config && node.config.label) || node.label || node.type || node.id,
    status: 'ok',
    detail: index === 1 ? `检索命中 ${hits.length} 条片段` : '执行完成',
    elapsed_ms: 80 + index * 36
  }))
  return ok({
    answer: answerFromHits(question, hits),
    citations: [],
    steps,
    active_path: nodes.map((node) => node.id),
    elapsed_ms: steps.reduce((sum, step) => sum + step.elapsed_ms, 0)
  })
})

// ---------------- fetch 拦截 ----------------
function formDataToObject(form) {
  const out = {}
  const push = (key, value) => {
    if (out[key] === undefined) out[key] = value
    else if (Array.isArray(out[key])) out[key].push(value)
    else out[key] = [out[key], value]
  }
  for (const [key, value] of form.entries()) {
    if (typeof value === 'string') push(key, value)
    else push(key, { name: value.name, size: value.size, type: value.type })
  }
  return out
}

async function readBody(init, input) {
  let body = init && init.body
  // axios 的 fetch adapter 在浏览器里传入 Request 对象，body 已被封装进 Request
  if (body == null && typeof Request !== 'undefined' && input instanceof Request) {
    try {
      const clone = input.clone()
      const contentType = clone.headers.get('content-type') || ''
      if (/multipart\/form-data/i.test(contentType)) {
        body = await clone.formData()
      } else {
        const text = await clone.text()
        if (!text) return null
        try { return JSON.parse(text) } catch (e) { return text }
      }
    } catch (e) {
      return null
    }
  }
  if (body == null) return null
  if (typeof body === 'string') {
    try { return JSON.parse(body) } catch (e) { return body }
  }
  if (typeof FormData !== 'undefined' && body instanceof FormData) {
    return formDataToObject(body)
  }
  if (typeof URLSearchParams !== 'undefined' && body instanceof URLSearchParams) {
    return Object.fromEntries(body.entries())
  }
  return body
}

async function handleMock(url, input, init) {
  const method = String((init && init.method) || (input && input.method) || 'GET').toUpperCase()
  let path = url.pathname
  if (path.startsWith(API_PREFIX)) path = path.slice(API_PREFIX.length) || '/'
  if (!path.startsWith('/')) path = `/${path}`
  const headers = new Headers((init && init.headers) || (input && input.headers) || {})
  const user = currentUser(headers)
  const matched = matchRoute(method, path)
  if (!matched) return notFound()
  if (matched.route.roles && !matched.route.roles.includes(user.role)) {
    return fail(403, 4030, '当前角色无权限执行该操作')
  }
  const body = await readBody(init, input)
  return matched.route.handler({
    method,
    path,
    params: matched.params,
    query: url.searchParams,
    body,
    headers,
    user,
    role: user.role,
    signal: (init && init.signal) || (input && input.signal) || null
  })
}

export function installMockApi() {
  if (typeof window === 'undefined' || window.__ganguMockInstalled) return
  const originalFetch = window.fetch.bind(window)
  window.fetch = async function mockFetch(input, init = {}) {
    let url = null
    try {
      const raw = typeof input === 'string' ? input : (input && input.url)
      url = new URL(raw, window.location.href)
    } catch (e) {
      url = null
    }
    if (!url || !url.pathname.startsWith(`${API_PREFIX}/`) && url.pathname !== API_PREFIX) {
      return originalFetch(input, init)
    }
    return handleMock(url, input, init)
  }
  window.__ganguMockInstalled = true
}






