<template>
  <div class="page mcp-page">
    <div class="page-head">
      <div>
        <div class="page-head-label">模型上下文协议</div>
        <div class="page-head-title">MCP 协议服务</div>
        <div class="page-head-sub">
          同一批 10 个只读道路运维工具，通过标准协议被任意 MCP 客户端发现、调用与复用；
          按当前账号角色过滤，下方每一条都可现场验证。
        </div>
      </div>
      <div class="page-head-actions">
        <el-button :icon="Refresh" @click="loadAll">刷新</el-button>
        <el-button type="primary" :icon="Connection" :loading="invoking" @click="runInvoke">
          完整握手演示
        </el-button>
      </div>
    </div>

    <!-- 能力概览 -->
    <el-card shadow="never" class="status-card">
      <template #header>
        <div class="card-head">
          <span class="card-title">服务端能力</span>
          <span class="muted">{{ status.server?.name }} v{{ status.server?.version }} · 协议 {{ status.protocol_version }}</span>
        </div>
      </template>
      <div class="stat-row">
        <div class="stat-box"><b>{{ status.tools ?? 0 }}</b><span>工具</span></div>
        <div class="stat-box"><b>{{ status.resources ?? 0 }}</b><span>资源</span></div>
        <div class="stat-box"><b>{{ status.resource_templates ?? 0 }}</b><span>资源模板</span></div>
        <div class="stat-box"><b>{{ status.prompts ?? 0 }}</b><span>提示词</span></div>
        <div class="stat-box"><b>{{ sessions.length }}</b><span>活跃会话</span></div>
      </div>
      <div class="cap-row">
        <el-tag v-for="c in capabilityNames" :key="c" size="small" effect="plain">
          {{ capabilityLabel(c) }}
        </el-tag>
        <el-tag v-for="t in status.transports || []" :key="t" size="small" type="success" effect="plain">
          {{ transportLabel(t) }}
        </el-tag>
        <span class="muted endpoint">
          端点 <code>POST {{ status.endpoint || '/api/v1/mcp' }}</code> ·
          工具与业务主链路同源 · 按角色过滤
        </span>
      </div>
    </el-card>

    <el-card shadow="never" class="main-card">
      <el-tabs v-model="activeTab">
        <!-- ============ 工具 ============ -->
        <el-tab-pane label="工具" name="tools">
          <div class="pane-intro">
            <code>tools/list</code> 运行时按当前角色发现的 {{ meta.tools?.length || 0 }} 个工具，
            参数结构由业务工具层统一生成；
            点左侧任意工具即按其参数定义自动填入示例参数（含必填项与常用可选项，已用中文标注），
            也可点「填入示例」重新填充，再执行调用，右侧显示完整协议握手过程。
          </div>
          <div class="tool-layout">
            <div class="tool-list">
              <div v-for="t in meta.tools" :key="t.name" class="tool-item" :class="{ active: invokeTool === t.name }"
                   @click="selectTool(t)">
                <div class="tool-name">{{ t.title || t.name }}</div>
                <div class="tool-name-en muted">{{ t.name }}</div>
                <div class="tool-desc">{{ t.description }}</div>
                <div class="tool-roles muted">可见角色：{{ (t.roles || []).join(' / ') || '全部' }}</div>
                <el-tag size="small" effect="plain" type="info">只读</el-tag>
              </div>
            </div>
            <div class="tool-play">
              <div class="conf-label args-label">
                <span>调用参数（JSON）</span>
                <el-button link type="primary" size="small" @click="fillToolArgs">填入示例</el-button>
              </div>
              <el-input v-model="invokeArgs" type="textarea" :rows="4" spellcheck="false" />
              <div class="conf-label">参数说明（中文）</div>
              <div class="param-legend">
                <div v-for="p in toolParams" :key="p.key" class="param-row">
                  <code class="param-key">{{ p.key }}</code>
                  <el-tag size="small" :type="p.required ? 'danger' : 'info'" effect="plain">{{ p.required ? '必填' : '可选' }}</el-tag>
                  <span class="param-desc">{{ p.desc }}</span>
                  <span v-if="p.enum" class="param-enum">枚举：{{ p.enum.join(' / ') }}</span>
                </div>
                <div v-if="!toolParams.length" class="muted">该工具无参数。</div>
              </div>
              <div class="conf-label">传输方式</div>
              <el-select v-model="invokeTransport" size="small" class="transport-select">
                <el-option label="进程内" value="inprocess" />
                <el-option label="流式 HTTP" value="http" />
                <el-option label="独立进程" value="stdio" />
              </el-select>
              <div class="conf-tip">
                HTTP 走真实 POST 协议端点；独立进程由客户端拉起子进程通信，带读超时保护不会挂起。
              </div>
              <el-button type="primary" :icon="Promotion" :loading="invoking" @click="runInvoke">
                调用 {{ invokeTool }}
              </el-button>

              <div v-if="invokeResult" class="result-box" :class="{ 'is-error': invokeResult.result?.isError }">
                <div class="result-head">
                  <el-tag size="small" :type="invokeResult.result?.isError ? 'danger' : 'success'" effect="dark">
                    {{ invokeResult.result?.isError ? '执行失败' : '执行成功' }}
                  </el-tag>
                  <span class="muted">{{ invokeResult.transport }} · {{ invokeResult.elapsed_ms }} ms · 发现 {{ invokeResult.discovered_tools?.length }} 个工具</span>
                </div>
                <pre class="pre-box">{{ invokeResult.result?.content?.[0]?.text }}</pre>
                <el-collapse>
                  <el-collapse-item title="查看完整协议握手过程">
                    <div v-for="(f, i) in invokeResult.handshake?.frames || []" :key="i" class="frame-row">
                      <span class="frame-dir" :class="'dir-' + f.direction">{{ directionLabel(f.direction) }}</span>
                      <code>{{ f.method }}</code>
                      <span class="muted">{{ brief(f.message) }}</span>
                    </div>
                  </el-collapse-item>
                </el-collapse>
              </div>
            </div>
          </div>
        </el-tab-pane>

        <!-- ============ 资源 ============ -->
        <el-tab-pane label="资源" name="resources">
          <div class="pane-intro">
            <code>resources/list</code> 暴露只读的道路运维结构与口径（路线台账、巡查记录、工单、
            规范条文、PCI 指标等，不含真实业务数据与敏感字段）；
            <code>resources/templates/list</code> 支持按 URI 模板取具体内容。
          </div>
          <div class="two-col">
            <div>
              <div class="conf-label">静态资源</div>
              <div v-for="r in meta.resources" :key="r.uri" class="res-item" @click="readRes(r.uri)">
                <div><strong>{{ r.name }}</strong> <code>{{ r.uri }}</code></div>
                <div class="muted">{{ r.description }}</div>
              </div>
              <div class="conf-label">资源模板</div>
              <div v-for="t in meta.templates" :key="t.uriTemplate" class="res-item">
                <div><strong>{{ t.name }}</strong> <code>{{ t.uriTemplate }}</code></div>
                <div class="muted">{{ t.description }}</div>
                <el-input v-model="templateUris[t.uriTemplate]" size="small"
                          :placeholder="`填入具体 URI，如 ${t.example || t.uriTemplate}`"
                          @keyup.enter="readRes(templateUris[t.uriTemplate])" />
              </div>
            </div>
            <div>
              <div class="conf-label">resources/read 返回</div>
              <pre class="pre-box tall">{{ resourceText || '点击左侧资源读取…' }}</pre>
            </div>
          </div>
        </el-tab-pane>

        <!-- ============ 提示词 ============ -->
        <el-tab-pane label="提示词" name="prompts">
          <div class="pane-intro">
            <code>prompts/get</code> 把道路养护场景的研判套路做成可复用提示词模板，任意 MCP 客户端都能直接取用；
            点上方模板会自动铺好示例参数，改完再点「获取」即可。
          </div>
          <div class="two-col">
            <div>
              <div v-for="p in meta.prompts" :key="p.name" class="res-item" :class="{ active: promptName === p.name }"
                   @click="selectPrompt(p)">
                <div><strong>{{ p.name }}</strong> · {{ p.description }}</div>
                <div class="muted">参数：{{ (p.arguments || []).map(a => a.name + (a.required ? '*' : '')).join(', ') }}</div>
              </div>
              <div class="conf-label args-label">
                <span>参数（JSON，带 * 为必填）</span>
                <el-button link type="primary" size="small" @click="resetPromptArgs">恢复示例</el-button>
              </div>
              <el-input v-model="promptArgs" type="textarea" :rows="6" spellcheck="false" />
              <el-button type="primary" :icon="Promotion" :loading="promptLoading" @click="runPrompt">
                获取 {{ promptName }}
              </el-button>
            </div>
            <div>
              <div class="conf-label">prompts/get 返回的消息</div>
              <pre class="pre-box tall">{{ promptText || '点击「获取」查看生成的提示词…' }}</pre>
            </div>
          </div>
        </el-tab-pane>

        <!-- ============ Agent 经 MCP 问答 ============ -->
        <el-tab-pane label="智能体问答" name="agent">
          <div class="pane-intro">
            这是 MCP 真正被用起来的地方：本模块自带轻量流式问答链路，先完成协议握手与
            <code>tools/list</code>（按角色），把工具清单交给大模型自主选择调用，
            每次执行都走 <code>tools/call</code>（业务工具层）；下方逐帧展示过程。
          </div>
          <el-input v-model="question" maxlength="200" placeholder="输入一个需要查业务数据的问题，如 X101 路况如何？">
            <template #append>
              <el-button type="primary" class="agent-start-btn" :icon="Promotion" :loading="agentRunning" @click="runAgent">开始</el-button>
            </template>
          </el-input>
          <div class="agent-log">
            <div v-for="(l, i) in agentLog" :key="i" class="agent-line" :class="'kind-' + l.kind">
              <span class="agent-kind">{{ logKindLabel(l.kind) }}</span> {{ l.text }}
            </div>
            <div v-if="!agentLog.length" class="muted">尚未运行。输入一个路况/规范/工单相关问题后点「开始」。</div>
          </div>
          <div v-if="agentAnswer" class="conf-label">最终回答</div>
          <pre v-if="agentAnswer" class="pre-box tall">{{ agentAnswer }}</pre>
        </el-tab-pane>

        <!-- ============ 协议追踪 ============ -->
        <el-tab-pane label="协议追踪" name="trace">
          <div class="pane-intro">
            服务端真实记录每一帧协议报文（初始化 / 通知 / 工具调用…），
            <code>GET /mcp/trace</code> 可查；用于现场证明「不是贴了个 MCP 名字」。
          </div>
          <div class="trace-head">
            <el-button size="small" :icon="Refresh" @click="loadTrace">刷新帧</el-button>
            <span class="muted">共 {{ trace.length }} 帧 · {{ sessions.length }} 个会话</span>
          </div>
          <div class="trace-list">
            <div v-for="(f, i) in trace.slice().reverse()" :key="i" class="trace-item">
              <span class="frame-dir" :class="'dir-' + f.direction">{{ directionLabel(f.direction) }}</span>
              <code class="trace-method">{{ f.method }}</code>
              <el-tag size="small" effect="plain">{{ transportLabel(f.transport) || f.transport }}</el-tag>
              <span class="muted">{{ formatTs(f.ts) }}</span>
              <div class="trace-payload">{{ f.payload }}</div>
            </div>
          </div>
        </el-tab-pane>
      </el-tabs>
    </el-card>

    <el-card shadow="never" class="foot-card">
      <template #header><span class="card-title">外部客户端怎么接</span></template>
      <div class="foot-grid">
        <div>
          <div class="conf-label">stdio（Claude Desktop / 其他 MCP 客户端）</div>
          <pre class="pre-box">stdio 独立进程入口已就绪：
backend/scripts/mcp_stdio_server.py
按 NDJSON 逐行收发 JSON-RPC，stdin/stdout 为协议通道。

mcp.json 配置示例：
{
  "mcpServers": {
    "ganguyunlu": {
      "command": "python",
      "args": ["backend/scripts/mcp_stdio_server.py"],
      "env": { "MCP_ACTOR_ROLE": "admin" }
    }
  }
}

工具按 MCP_ACTOR_ROLE 角色过滤，与页面同口径。</pre>
          <div class="muted">也可在本页「调用工具」处选 stdio 传输直接验证；身份经环境变量注入，无需 JWT。</div>
        </div>
        <div>
          <div class="conf-label">Streamable HTTP</div>
          <pre class="pre-box">POST {{ status.endpoint || '/api/v1/mcp' }}
Authorization: Bearer &lt;access_token&gt;
Mcp-Session-Id: &lt;initialize 返回&gt;
Accept: application/json, text/event-stream
Content-Type: application/json

{"jsonrpc":"2.0","id":1,"method":"tools/list"}</pre>
          <div class="muted">支持单条 / 批量请求、通知 202、SSE 响应、GET 通知通道与 DELETE 结束会话；工具按当前账号角色过滤。</div>
        </div>
      </div>
      <div class="foot-note">
        MCP 的价值是<strong>运行时工具发现、跨进程复用、模型与工具解耦</strong>：工具清单来自
        <code>app.services.agent.TOOLS</code>，调用统一走 <code>execute_tool</code>，
        与「智能问答」主链路共用同一套角色权限与数据来源，不会出现两套口径。
        会话与协议追踪放在内存，不新增数据库表；默认链路仍是本地工具源，既有业务页面完全不受影响。
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh, Connection, Promotion } from '@element-plus/icons-vue'
import http from '../api/http'

// 说明：目标项目 http 拦截器的成功响应直接返回 body.data，
// 因此下面每个请求拿到的就是 ok(data) 里的 data 本身，不需要再取 res.data。
const activeTab = ref('tools')
const status = ref({})
const meta = ref({ tools: [], resources: [], templates: [], prompts: [] })
const trace = ref([])
const sessions = ref([])

const invoking = ref(false)
const invokeTool = ref('query_route_health')
const invokeArgs = ref('{}')
const invokeTransport = ref('inprocess')
const invokeResult = ref(null)

const resourceText = ref('')
const templateUris = reactive({})  // 每个资源模板独立绑定，避免改一个全部联动

const promptName = ref('distress-disposal')
const promptArgs = ref('{}')
const promptText = ref('')
const promptLoading = ref(false)
let promptArgsReady = false
let invokeArgsReady = false

// 切换模板时按 prompts/list 声明的参数名铺好示例值，用户只改内容、不用记字段名
const PROMPT_ARG_EXAMPLES = {
  distress_type: '裂缝类',
  route_code: 'X101',
  stk: 'K12+000',
  date: () => todayStr(),
  question: 'X101 路段 PCI 与主要病害？请给出规范依据。',
  answer: '依据《公路沥青路面养护技术规范》，X101 路段 PCI 为 72，主要病害为裂缝类，建议灌缝处治。',
}
function todayStr() {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}
function buildPromptArgs(p) {
  const args = {}
  for (const a of p?.arguments || []) {
    const sample = PROMPT_ARG_EXAMPLES[a.name]
    args[a.name] = typeof sample === 'function' ? sample() : (sample ?? '')
  }
  return JSON.stringify(args, null, 2)
}
function currentPrompt() {
  return (meta.value.prompts || []).find(p => p.name === promptName.value)
}
function selectPrompt(p) {
  promptName.value = p.name
  promptArgs.value = buildPromptArgs(p)
  promptText.value = ''
}
function resetPromptArgs() {
  const p = currentPrompt()
  if (!p) return
  promptArgs.value = buildPromptArgs(p)
  ElMessage.success(`已恢复 ${p.name} 的示例参数`)
}

// 工具 Tab：按 tools/list 的 inputSchema 只填 required 字段，生成最小合法参数
const TOOL_ARG_EXAMPLES = {
  query: 'X101 裂缝类病害的养护处置规范',
  route_code: 'X101',
  element_id: 'X101-K12+000-K12+500-PV-025',
  distress_type: '裂缝类',
  city: '甘谷县',
  days: 3,
  top_k: 3,
  limit: 5,
  status: 1,
  window_days: 30,
  max_results: 3,
}
function sampleToolArg(name, spec) {
  if (spec?.enum?.length) return spec.enum[0]
  if (TOOL_ARG_EXAMPLES[name] !== undefined) return TOOL_ARG_EXAMPLES[name]
  switch (spec?.type) {
    case 'integer':
    case 'number': return 1
    case 'boolean': return true
    case 'array': return []
    case 'object': return {}
    default: return ''
  }
}
function buildToolArgs(name) {
  const t = (meta.value.tools || []).find(x => x.name === name)
  const schema = t?.inputSchema || {}
  const props = schema.properties || {}
  const args = {}
  // 自动填充该工具的全部参数（必填 + 常用可选），点开即可直接调用或微调
  for (const key of Object.keys(props)) args[key] = sampleToolArg(key, props[key])
  return JSON.stringify(args, null, 2)
}
function selectTool(t) {
  invokeTool.value = t.name
  invokeArgs.value = buildToolArgs(t.name)
  invokeResult.value = null
}
function fillToolArgs() {
  invokeArgs.value = buildToolArgs(invokeTool.value)
  ElMessage.success(`已填入 ${invokeTool.value} 的最小合法参数`)
}

const question = ref('X101 路段 PCI 怎么样？主要病害有哪些？')
const agentLog = ref([])
const agentAnswer = ref('')
const agentRunning = ref(false)

const capabilityNames = computed(() => Object.keys(status.value.capabilities || {}))

// 协议能力名 / 传输名 → 中文展示（协议标识保留在 title 供 tooltip 查阅）
const CAPABILITY_ZH = {
  tools: '工具发现', resources: '资源', prompts: '提示词',
  logging: '日志', completion: '自动补全', sampling: '采样',
}
const TRANSPORT_ZH = {
  'streamable-http': '流式 HTTP', stdio: '独立进程', inprocess: '进程内',
}
function capabilityLabel(c) { return CAPABILITY_ZH[c] || c }
function transportLabel(t) { return TRANSPORT_ZH[t] || t }
const DIRECTION_ZH = { request: '请求', response: '响应', notification: '通知', notice: '通知', inbound: '接收', outbound: '发送' }
function directionLabel(d) { return DIRECTION_ZH[d] || d }
const LOG_KIND_ZH = { mcp: '握手', tool: '工具', answer: '回答', done: '完成', error: '错误', notice: '提示', thinking: '思考' }
function logKindLabel(k) { return LOG_KIND_ZH[k] || k }

// 当前选中工具的 inputSchema：用于渲染中文参数说明（字段含义 / 必填 / 枚举）
const currentTool = computed(() =>
  (meta.value.tools || []).find(t => t.name === invokeTool.value) || null
)
const toolParams = computed(() => {
  const schema = currentTool.value?.inputSchema || {}
  const props = schema.properties || {}
  const required = new Set(schema.required || [])
  return Object.entries(props).map(([key, spec]) => ({
    key,
    desc: spec?.description || '',
    type: spec?.type || 'string',
    required: required.has(key),
    enum: spec?.enum || null,
  }))
})

function brief(message) {
  try {
    return JSON.stringify(message).slice(0, 110) + '…'
  } catch {
    return String(message).slice(0, 110)
  }
}

function parseJson(text, fallback = {}) {
  try {
    const v = JSON.parse(text || '{}')
    if (v && typeof v === 'object' && !Array.isArray(v)) return v
    throw new Error('必须是 JSON 对象')
  } catch (e) {
    ElMessage.error(`参数不是合法 JSON 对象：${e.message}`)
    return fallback
  }
}

async function loadTrace() {
  try {
    const res = await http.get('/mcp/trace', { params: { limit: 60 } })
    trace.value = res?.frames || []
    sessions.value = res?.sessions || []
  } catch { /* 错误提示由拦截器统一处理，静默降级 */ }
}

async function loadAll() {
  try {
    const [s, m] = await Promise.all([http.get('/mcp/status'), http.get('/mcp/meta')])
    status.value = s || {}
    meta.value = m || meta.value
    // 每个资源模板按后端 example 各铺一个默认 URI；已手改过的保留用户输入
    for (const t of meta.value.templates || []) {
      if (!(t.uriTemplate in templateUris)) {
        templateUris[t.uriTemplate] = t.example || ''
      }
    }
    // 首屏按 prompts/list 与 tools/list 各铺一次示例参数；之后点「刷新」不覆盖用户手改的内容
    if (!promptArgsReady && (meta.value.prompts || []).length) {
      const p = currentPrompt() || meta.value.prompts[0]
      promptName.value = p.name
      promptArgs.value = buildPromptArgs(p)
      promptArgsReady = true
    }
    if (!invokeArgsReady && (meta.value.tools || []).length) {
      invokeArgs.value = buildToolArgs(invokeTool.value)
      invokeArgsReady = true
    }
    sessions.value = status.value.sessions || []
  } catch { /* 错误提示由拦截器统一处理 */ }
  loadTrace()
}

async function runInvoke() {
  const args = parseJson(invokeArgs.value, null)
  if (!args) return
  invoking.value = true
  try {
    const res = await http.post('/mcp/invoke', {
      tool: invokeTool.value,
      arguments: args,
      transport: invokeTransport.value,
    })
    invokeResult.value = res
    ElMessage.success(`MCP 握手 + tools/call 完成（${res?.elapsed_ms} ms）`)
    loadTrace()
  } finally {
    invoking.value = false
  }
}

async function readRes(uri) {
  if (!uri) return
  try {
    const res = await http.post('/mcp/resources/read', { uri })
    resourceText.value = res?.result?.contents?.[0]?.text || '（无内容）'
    loadTrace()
  } catch { /* 错误提示由拦截器统一处理 */ }
}

async function runPrompt() {
  const args = parseJson(promptArgs.value, null)
  if (!args) return
  promptLoading.value = true
  try {
    const res = await http.post('/mcp/prompts/get', { name: promptName.value, arguments: args })
    promptText.value = res?.result?.messages?.[0]?.content?.text || '（无内容）'
    loadTrace()
  } finally {
    promptLoading.value = false
  }
}

async function runAgent() {
  if (!question.value.trim() || agentRunning.value) return
  agentRunning.value = true
  agentLog.value = []
  agentAnswer.value = ''
  // SSE 用原生 fetch：axios 实例不方便读流；JWT 从 localStorage 取（与 http.js 同源 key）
  const token = localStorage.getItem('gangu_token') || ''
  const base = http.defaults.baseURL || '/api/v1'
  try {
    const res = await fetch(`${base}/mcp/ask`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
      body: JSON.stringify({ question: question.value.trim(), max_steps: 5 }),
    })
    if (!res.ok || !res.body) throw new Error(`HTTP ${res.status}`)
    const reader = res.body.getReader()
    const decoder = new TextDecoder('utf-8')
    let buffer = ''
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const parts = buffer.split('\n\n')
      buffer = parts.pop() || ''
      for (const part of parts) {
        const line = part.trim()
        if (!line.startsWith('data:')) continue
        const payload = line.slice(5).trim()
        if (payload === '[DONE]') continue
        let evt
        try { evt = JSON.parse(payload) } catch { continue }
        if (evt.type === 'mcp') {
          agentLog.value.push({ kind: 'mcp', text: `握手完成 ${evt.protocol_version} / ${evt.transport} / tools/list 发现 ${evt.tools?.length} 个工具（session ${evt.session_id}）` })
        } else if (evt.type === 'tool') {
          agentLog.value.push({ kind: 'tools/call', text: `第 ${evt.round} 轮调用 ${evt.name}（source=${evt.source}）` })
        } else if (evt.type === 'answer') {
          agentAnswer.value += evt.content || ''
        } else if (evt.type === 'done') {
          agentLog.value.push({ kind: 'done', text: `${evt.status} / ${evt.termination_reason} · ${evt.tool_calls} 次工具 · tool_source=${evt.tool_source}` })
        } else if (evt.type === 'error') {
          agentLog.value.push({ kind: 'error', text: evt.message })
        }
      }
    }
  } catch (e) {
    agentLog.value.push({ kind: 'error', text: String(e) })
  } finally {
    agentRunning.value = false
  }
}

function formatTs(ts) {
  if (!ts) return ''
  const d = new Date(ts * 1000)
  return Number.isNaN(d.getTime()) ? '' : d.toLocaleTimeString('zh-CN')
}

onMounted(loadAll)
</script>

<style scoped>
.mcp-page { max-width: 1280px; margin: 0 auto; }
.page-head-actions { display: flex; gap: 8px; align-items: center; }
.card-head { display: flex; align-items: center; justify-content: space-between; }
.card-title { font-size: 15px; font-weight: 600; }
.status-card, .main-card, .foot-card { margin-bottom: 14px; }
.stat-row { display: flex; gap: 12px; flex-wrap: wrap; }
.stat-box {
  min-width: 116px; padding: 10px 14px; border-radius: 10px;
  background: #f6f8fc; border: 1px solid var(--zk-border);
  display: flex; flex-direction: column; gap: 2px;
}
.stat-box b { font-size: 22px; color: #27587f; }
.stat-box span { font-size: 11.5px; color: var(--zk-text-3); }
.cap-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-top: 14px; }
.endpoint { margin-left: auto; font-size: 11.5px; }
code { font-family: ui-monospace, Consolas, monospace; font-size: 11.5px; background: #f2f5f9; padding: 1px 5px; border-radius: 4px; color: #27587f; }
.pane-intro { font-size: 12.5px; line-height: 1.8; color: var(--zk-text-2); margin-bottom: 14px; }
.tool-layout { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
.two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
@media (max-width: 1000px) { .tool-layout, .two-col { grid-template-columns: 1fr; } }
.tool-list { max-height: 520px; overflow: auto; padding-right: 4px; }
.tool-item, .res-item {
  border: 1px solid var(--zk-border); border-radius: 8px; padding: 10px 12px;
  margin-bottom: 10px; cursor: pointer; background: #fff; transition: border-color .15s;
}
.tool-item:hover, .res-item:hover { border-color: #85b7eb; }
.tool-item.active, .res-item.active { border-color: #2f6b9d; background: #f7fbfe; }
.tool-name { font-size: 13px; font-weight: 600; color: #27587f; }
.tool-name-en { font-size: 10.5px; font-family: ui-monospace, Consolas, monospace; margin-top: -2px; color: #9aa6b2; }
.tool-desc { font-size: 11.5px; color: var(--zk-text-2); line-height: 1.6; margin: 4px 0 6px; }
.tool-roles { font-size: 11px; line-height: 1.5; margin-bottom: 6px; }
.conf-label { font-size: 13px; font-weight: 600; margin: 12px 0 6px; }
.args-label { display: flex; align-items: center; justify-content: space-between; }
.param-legend { border: 1px solid var(--zk-border); border-radius: 8px; padding: 8px 10px; background: #fafbfd; margin-bottom: 4px; }
.param-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; padding: 5px 0; border-bottom: 1px dashed #eef1f5; font-size: 11.5px; line-height: 1.5; }
.param-row:last-child { border-bottom: 0; }
.param-key { background: #eef5fa; color: #27587f; padding: 1px 6px; border-radius: 4px; font-size: 11px; }
.param-desc { color: var(--zk-text-2); }
.param-enum { color: var(--zk-text-3); font-size: 10.5px; width: 100%; padding-left: 2px; }
.conf-tip { font-size: 11.5px; color: var(--zk-text-3); margin: 6px 0 10px; }
.transport-select { width: 100%; margin-bottom: 4px; }
.result-box { margin-top: 14px; border: 1px solid #d9e6ff; background: #f7fbfe; border-radius: 8px; padding: 12px; }
.result-box.is-error { border-color: #f0c2c2; background: #fff8f8; }
.result-head { display: flex; align-items: center; gap: 10px; margin-bottom: 8px; }
.pre-box {
  font-family: ui-monospace, Consolas, monospace; font-size: 11.5px; line-height: 1.65;
  background: #f7f8fa; border: 1px solid var(--zk-border); border-radius: 6px;
  padding: 10px; white-space: pre-wrap; word-break: break-all; margin: 0;
  max-height: 260px; overflow: auto; color: #303133;
}
.pre-box.tall { max-height: 420px; }
.frame-row { display: flex; gap: 8px; align-items: center; font-size: 11.5px; padding: 3px 0; }
.frame-dir { font-size: 10px; padding: 1px 6px; border-radius: 8px; flex: none; }
.dir-request { background: #eef5fa; color: #2f6b9d; }
.dir-response { background: #e8f8ef; color: #12805a; }
.dir-notification, .dir-notice { background: #faeeda; color: #854f0b; }
/* append 插槽默认给按钮套灰底，这里显式覆盖为高对比主色，让「开始」足够醒目 */
:deep(.el-input-group__append) { padding: 0; }
:deep(.el-input-group__append .el-button.agent-start-btn) {
  align-self: stretch;
  min-width: 96px;
  margin: 0;
  border: 0;
  border-radius: 0 4px 4px 0;
  background: linear-gradient(135deg, #2f6b9d, #2f6b9d) !important;
  color: #fff !important;
  font-weight: 600;
  letter-spacing: .5px;
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, .18), 0 2px 8px rgba(47, 111, 208, .28);
}
:deep(.el-input-group__append .el-button.agent-start-btn:hover),
:deep(.el-input-group__append .el-button.agent-start-btn:focus) {
  background: linear-gradient(135deg, #245a8f, #3f6ce8) !important;
  color: #fff !important;
}
:deep(.el-input-group__append .el-button.agent-start-btn.is-loading) { opacity: .85; }
.agent-log {
  margin-top: 14px; border: 1px solid var(--zk-border); border-radius: 8px;
  padding: 10px 12px; max-height: 260px; overflow: auto; background: #fafbfd;
}
.agent-line { font-size: 12px; line-height: 1.9; }
.agent-kind { display: inline-block; min-width: 84px; font-size: 10.5px; color: #2f6b9d; }
.kind-error .agent-kind { color: #c0392b; }
.kind-done .agent-kind { color: #12805a; }
.trace-head { display: flex; align-items: center; gap: 12px; margin-bottom: 10px; }
.trace-list { max-height: 460px; overflow: auto; }
.trace-item { border-bottom: 1px dashed var(--zk-border); padding: 8px 4px; display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.trace-method { min-width: 170px; }
.trace-payload {
  flex-basis: 100%; font-family: ui-monospace, Consolas, monospace; font-size: 11px;
  color: var(--zk-text-2); background: #f7f8fa; border-radius: 4px; padding: 6px 8px;
  word-break: break-all; white-space: pre-wrap; max-height: 90px; overflow: auto;
}
.foot-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
@media (max-width: 1000px) { .foot-grid { grid-template-columns: 1fr; } }
.foot-note { margin-top: 14px; padding: 10px 12px; background: #fafafa; border: 1px dashed var(--zk-border); border-radius: 8px; font-size: 12px; line-height: 1.8; color: var(--zk-text-2); }
.muted { color: var(--zk-text-3); font-size: 12px; }
</style>
