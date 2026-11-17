<template>
  <div class="chat-page">
    <!-- 左侧：对话区 -->
    <div class="card chat-card">
      <div ref="msgBox" class="msg-box" @scroll.passive="onMsgScroll">
        <div v-if="!messages.length" class="welcome">
          <div class="welcome-mark"><el-icon :size="22"><MagicStick /></el-icon></div>
          <div class="welcome-title">你好，我是甘谷云路智能助手</div>
          <div class="welcome-sub">结合养护规范条文与实时路况数据作答，每条结论可追溯到原始依据</div>
          <div class="example-label">试着这样问</div>
          <div class="example-row">
            <span v-for="q in samples" :key="q" class="chip" @click="send(q)">{{ q }}</span>
          </div>
        </div>

        <div
          v-for="(m, i) in messages"
          :key="i"
          class="msg-row"
          :class="m.role === 'user' ? 'msg-user' : 'msg-bot'"
        >
          <el-avatar :size="32" class="msg-avatar" :class="m.role === 'user' ? 'avatar-user' : 'avatar-bot'">
            <template v-if="m.role === 'user'">你</template>
            <el-icon v-else><MagicStick /></el-icon>
          </el-avatar>
          <div class="msg-main">
            <div v-if="m.role !== 'user'" class="bot-name"><span class="bot-mark">✳</span> 甘谷云路助手</div>
            <!-- 深度思考面板：流式期间展示步骤与推理，完成后默认收起 -->
            <div
              v-if="m.role !== 'user' && (m.thought?.length || m.reasoning || (m.streaming && !m.text))"
              class="think-panel"
              :class="{ open: m.thinkOpen, live: m.streaming }"
            >
              <div class="think-head" @click="m.thinkOpen = !m.thinkOpen">
                <span class="think-mark">{{ m.streaming && !m.text ? '深度思考中…' : '已深度思考' }}</span>
                <el-icon :size="12" class="think-arrow"><ArrowDown /></el-icon>
              </div>
              <div v-if="m.thinkOpen" class="think-body">
                <div v-for="s in m.thought" :key="s.step_index" class="think-line">
                  <span class="think-idx">{{ s.step_index }}</span>
                  <span class="think-tool">{{ s.tool_name }}</span>
                  <span class="think-args muted">{{ s.summary }}</span>
                  <span class="muted">{{ s.latency_ms ?? 0 }} ms</span>
                </div>
                <div v-if="m.reasoning" class="think-reason">{{ m.reasoning }}</div>
              </div>
            </div>
            <div class="bubble" :class="{ refused: m.run?.refused }">
              <!-- 实时执行过程：工具调用状态、当前推理、边界提示（对齐智矿云 run-progress） -->
              <div v-if="m.role !== 'user' && (m.streaming || m.progress?.length)" class="run-progress">
                <div class="rp-head">
                  <span class="rp-dot" :class="{ live: m.streaming }"></span>
                  <span>{{ m.streaming ? '正在执行' : '执行完成' }} · 已调用 {{ m.tools?.length || 0 }} 次工具</span>
                </div>
                <div v-if="m.streaming && m.notice" class="rp-hint">{{ m.notice }}</div>
                <div v-for="(p, pi) in m.progress" :key="pi" class="rp-line" :class="p.state">
                  <span class="rp-state">{{ p.state === 'running' ? '⋯' : p.state === 'done' ? '✓' : '✗' }}</span>
                  <span>{{ p.text }}</span>
                </div>
              </div>
              <!-- 工具调用步骤：点击展开参数与结果 -->
              <div v-if="m.run?.steps?.length" class="tool-steps">
                <div
                  v-for="step in m.run.steps"
                  :key="step.step_index"
                  class="tool-step"
                  :class="{ failed: step.status !== 0, open: expandedSteps[`${m.run.run_no}-${step.step_index}`] }"
                  @click="toggleStep(m.run.run_no, step.step_index)"
                >
                  <div class="tool-step-head">
                    <span class="tool-tag">
                      <el-icon class="tool-ico"><SetUp /></el-icon>
                      {{ step.step_index }}. {{ step.tool_name }}
                    </span>
                    <el-tag
                      :type="step.status === 0 ? 'success' : step.status === 2 ? 'warning' : 'danger'"
                      size="small"
                      effect="plain"
                    >
                      {{ step.status === 0 ? '成功' : step.status === 2 ? '被拒绝' : '失败' }}
                    </el-tag>
                    <span class="muted tool-args">{{ stepArgsText(step) }}</span>
                    <span class="muted tool-cost">{{ step.latency_ms ?? 0 }} ms</span>
                  </div>
                  <div
                    v-if="expandedSteps[`${m.run.run_no}-${step.step_index}`]"
                    class="tool-detail"
                    @click.stop
                  >
                    <div v-if="step.error_message" class="step-error">{{ step.error_message }}</div>
                    <div class="detail-label">工具参数</div>
                    <pre class="json">{{ pretty(step.tool_input) }}</pre>
                    <div class="detail-label">工具结果</div>
                    <pre class="json">{{ pretty(step.tool_output) }}</pre>
                  </div>
                </div>
              </div>

              <div class="bubble-text">{{ m.text }}<span v-if="m.streaming && m.text" class="stream-caret"></span></div>
              <div v-if="m.role !== 'user' && m.run?.error_message" class="step-error">{{ m.run.error_message }}</div>

              <!-- 引用来源 -->
              <div v-if="m.run?.citations?.length" class="citations">
                <div class="citations-title"><el-icon><Reading /></el-icon><span>引用来源</span></div>
                <div class="cite-links">
                  <el-link
                    v-for="(c, idx) in m.run.citations"
                    :key="idx"
                    type="primary"
                    class="cite-link"
                    :underline="false"
                    @click="openCite(c, idx)"
                  >
                    [{{ idx + 1 }}] {{ c.source || c.source_name }}<template v-if="c.clause_no"> 第 {{ c.clause_no }} 条</template>
                  </el-link>
                </div>
              </div>
            </div>
            <div v-if="m.role !== 'user' && m.run" class="msg-cost">
              <span>回答耗时 {{ formatMs(m.run.duration_ms) }}</span>
              <span v-if="m.run.tool_calls">· 工具调用 {{ m.run.tool_calls }} 次 · {{ m.run.tool_rounds || 0 }} 轮</span>
              <span v-if="m.run.confidence">· 匹配度 {{ Math.round(m.run.confidence * 100) }}%</span>
              <span v-if="m.run.mode === 'thinking'">· 思考模式</span>
              <span v-if="m.run.tool_source === 'mcp'">· MCP 工具源</span>
              <span v-if="m.run.plan_source === 'local' || m.run.planner === 'local'">· 本地检索兜底</span>
              <button class="msg-del" type="button" title="删除这条消息" @click="deleteMessage(i)">删除</button>
            </div>
          </div>
        </div>

        <!-- 等待中 -->
        <div v-if="running && !hasPendingBot" class="msg-row msg-bot">
          <el-avatar :size="32" class="msg-avatar avatar-bot"><el-icon><MagicStick /></el-icon></el-avatar>
          <div class="msg-main">
            <div class="bot-name"><span class="bot-mark">✳</span> 甘谷云路助手</div>
            <div class="bubble typing"><span></span><span></span><span></span></div>
            <div class="msg-cost muted">正在检索知识并调用工具…</div>
          </div>
        </div>
      </div>

      <!-- 上滑看历史时不再被强行拽回底部 -->
      <el-button v-if="!autoScroll" class="back-bottom" size="small" round :icon="ArrowDown" @click="backToBottom">
        回到最新
      </el-button>

      <!-- 输入区 -->
      <div class="composer">
        <el-input
          v-model="form.query"
          type="textarea"
          :rows="2"
          resize="none"
          maxlength="1000"
          class="composer-input"
          placeholder="向你的知识库提问…（Enter 发送，Shift+Enter 换行）"
          @keydown.enter="onEnter"
        />
        <div class="composer-foot">
          <div class="rag-pill think-pill" :class="{ on: mode === 'thinking' }" @click="toggleMode" title="切换思考模式 / 快速回答">
            <span class="rag-pill-ico"><el-icon :size="13"><MagicStick /></el-icon></span>
            <span>{{ mode === 'thinking' ? '思考模式' : '快速回答' }}</span>
            <span class="rag-pill-state">{{ mode === 'thinking' ? '已开启' : '已关闭' }}</span>
          </div>
          <el-select v-model="toolSource" size="small" class="tool-source" title="工具来源">
            <el-option label="本地工具层" value="local" />
            <el-option label="MCP 工具源" value="mcp" />
          </el-select>
          <div class="composer-btns">
            <el-button v-if="running" size="small" class="stop-btn" @click="stopGenerate">停止生成</el-button>
            <button class="send-btn" :disabled="running" title="发送" @click="send()">
              <el-icon :size="18"><Promotion /></el-icon>
            </button>
          </div>
        </div>
      </div>
      <div class="composer-below">
        <span class="muted">回答的内容需结合原始资料核对。</span>
        <el-button text :icon="Plus" class="newchat-link" @click="newChat">新对话</el-button>
      </div>
    </div>

    <!-- 右侧：会话历史 + 知识库概览 -->
    <div class="side-panel">
      <div class="card hist-card">
        <div class="side-card-head">
          <span class="side-card-title"><el-icon><Clock /></el-icon> 会话历史</span>
        </div>
        <div class="hist-sub muted">随时回看，接着上次继续聊；最多保留最近 20 个会话，更早的自动清理</div>
        <div class="new-chat-wrap">
          <el-button class="new-chat-btn" plain :icon="Plus" @click="newChat">新建对话</el-button>
        </div>
        <div class="hist-list">
          <el-empty v-if="!sessions.length" description="暂无会话记录，提问后自动保存" :image-size="56" />
          <div
            v-for="s in sessions"
            :key="s.session_no"
            class="hist-item"
            :class="{ current: s.session_no === currentSession }"
            @click="openSession(s)"
          >
            <el-icon class="hist-ico"><ChatDotRound /></el-icon>
            <div class="hist-meta">
              <div class="history-q">{{ s.title }}</div>
              <div class="history-time muted">
                <span>{{ formatTime(s.last_active) }}</span>
                <span>{{ s.rounds }} 轮对话</span>
              </div>
            </div>
            <button
              class="hist-del"
              type="button"
              title="删除会话"
              @click.stop="removeSession(s)"
            >
              <el-icon><Delete /></el-icon>
            </button>
          </div>
        </div>
        <div class="pager-mini">
          <el-pagination
            v-model:current-page="page"
            :page-size="pageSize"
            :total="total"
            layout="prev, next"
            small
            @current-change="loadHistory"
          />
        </div>
      </div>

      <div class="card kb-card">
        <div class="side-card-head">
          <span class="side-card-title"><el-icon><Collection /></el-icon> 知识库概览</span>
          <el-link v-if="canManageKnowledge" type="primary" :underline="false" @click="router.push('/knowledge')">管理 →</el-link>
        </div>
        <div class="kb-body">
          <div class="kb-stat">
            <el-icon class="kb-stat-ico"><Document /></el-icon>
            <div>
              <div class="kb-stat-main">共收录 {{ kbStats.clauses }} 条规范条文</div>
              <div class="kb-stat-sub muted">
                另有 {{ kbStats.files }} 份上传资料，回答基于内置规范与已上传资料
              </div>
            </div>
          </div>
        </div>
      </div>

      <div class="side-foot muted">* 会话仅对当前账号可见</div>
    </div>

    <!-- 引用条文弹窗 -->
    <el-dialog v-model="citeDialog" title="引用原文" width="620px">
      <div v-if="citeDetail" class="cite-detail-body">
        <div class="cite-detail-head">
          <b>{{ citeDetail.title }}</b>
          <el-tag v-if="citeDetail.score" size="small" effect="plain">score {{ citeDetail.score }}</el-tag>
        </div>
        <div class="cite-detail-quote">{{ citeDetail.quote }}</div>
        <div v-if="citeDetail.content && citeDetail.content.length > (citeDetail.quote || '').length" class="cite-detail-content">
          {{ citeDetail.content }}
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  ArrowDown, ChatDotRound, Clock, Collection, Delete, Document,
  MagicStick, Plus, Promotion, Reading, SetUp
} from '@element-plus/icons-vue'
import { useRouter } from 'vue-router'
import { agentApi, knowledgeApi } from '../api'
import { useAuthStore } from '../stores/auth'
import { canVisit } from '../router/nav'

const router = useRouter()
const auth = useAuthStore()
// 知识库管理是受限页面：无权限时隐藏入口，避免点进去被守卫弹回
const canManageKnowledge = computed(() => canVisit('knowledge', auth.role))

const form = reactive({ query: '' })
const ragOn = ref(true)
const samples = [
  'X103 的路况怎么样？请给出病害处置依据',
  '统计近 30 天闭环率和贯通时延',
  '沥青路面坑槽修补有哪些规范要求？'
]
const running = ref(false)
const messages = ref([])
const currentSession = ref('')
const expandedSteps = ref({})
const autoScroll = ref(true)
const msgBox = ref(null)

const sessions = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = 10
// 对齐智矿云：思考模式 / 快速回答 + 本地工具层 / MCP 工具源 + 停止生成
const mode = ref(localStorage.getItem('gangu_agent_mode') === 'quick' ? 'quick' : 'thinking')
const toolSource = ref('local')
const abortCtrl = ref(null)

// 逐字打字机：16ms 队列 + 自适应提速（与智矿云 Agent.vue 同款节奏）
let typeQueue = []
let typeTimer = null
function startTypeWriter() {
  if (typeTimer) return
  typeTimer = setInterval(() => {
    const item = typeQueue[0]
    if (!item) {
      clearInterval(typeTimer)
      typeTimer = null
      return
    }
    const boost = Math.min(12, Math.max(1, Math.ceil(item.pending.length / 80)))
    item.live.text += item.pending.splice(0, boost).join('')
    if (!item.pending.length) typeQueue = typeQueue.filter((x) => x !== item)
    scrollToBottom()
  }, 16)
}
function enqueueType(live, text) {
  let item = typeQueue.find((x) => x.live === live)
  if (!item) {
    item = { live, pending: [] }
    typeQueue.push(item)
  }
  item.pending.push(...Array.from(text || ''))
  startTypeWriter()
}
function flushType(live) {
  const item = typeQueue.find((x) => x.live === live)
  if (item) live.text += item.pending.join('')
  typeQueue = typeQueue.filter((x) => x.live !== live)
}
function resetType(live) {
  typeQueue = typeQueue.filter((x) => x.live !== live)
  live.text = ''
}

const TOOL_NAMES = {
  search_knowledge: '知识库检索', search_knowledge_rag: '增强检索',
  query_route_health: '路况查询', query_inspections: '巡查记录',
  get_element_detail: '路段单元', calculate_metrics: '指标统计',
  query_weather: '天气查询', query_weather_alert: '气象预警',
  query_rain_nowcast: '短时降水', web_search: '联网搜索'
}
function toolName(name) { return TOOL_NAMES[name] || name || '工具' }
function toolArgsText(args) {
  try { return JSON.stringify(args || {}).slice(0, 60) } catch { return '' }
}
function toggleMode() {
  mode.value = mode.value === 'thinking' ? 'quick' : 'thinking'
  localStorage.setItem('gangu_agent_mode', mode.value)
}
function stopGenerate() {
  if (abortCtrl.value) abortCtrl.value.abort()
}
function deleteMessage(i) {
  messages.value.splice(i, 1)
}
// 多轮上下文：把当前画布最近 20 条消息回灌给后端（与智矿云 history[-20:] 一致）
function buildHistory() {
  return messages.value
    .filter((m) => (m.role === 'user' && m.text) || (m.role === 'bot' && (m.run?.answer || m.text)))
    .slice(-20)
    .map((m) => ({
      role: m.role === 'user' ? 'user' : 'assistant',
      content: m.role === 'user' ? m.text : (m.run?.answer || m.text)
    }))
}

const kbStats = reactive({ files: 0, clauses: 0 })

const citeDialog = ref(false)
const citeDetail = ref(null)

const hasPendingBot = computed(() => messages.value.some((m) => m.role === 'bot' && !m.run))

function newSessionNo() {
  return `S${Date.now().toString(36)}${Math.random().toString(36).slice(2, 8)}`
}

function pretty(value) {
  if (value == null) return '—'
  try {
    return JSON.stringify(value, null, 2)
  } catch {
    return String(value)
  }
}

function stepArgsText(step) {
  const input = step.tool_input
  if (input == null) return ''
  try {
    const obj = typeof input === 'string' ? JSON.parse(input) : input
    const parts = Object.entries(obj || {})
      .filter(([, v]) => v !== null && v !== '')
      .slice(0, 3)
      .map(([k, v]) => `${k}=${String(v).slice(0, 24)}`)
    return parts.join(' · ') || JSON.stringify(input).slice(0, 60)
  } catch {
    return String(input).slice(0, 60)
  }
}

function formatMs(ms) {
  if (ms == null) return '—'
  if (ms < 1000) return `${ms} ms`
  return `${(ms / 1000).toFixed(1)} s`
}

function formatTime(value) {
  if (!value) return ''
  return String(value).replace('T', ' ').slice(0, 19)
}

function toggleStep(runNo, stepIndex) {
  const key = `${runNo}-${stepIndex}`
  expandedSteps.value = { ...expandedSteps.value, [key]: !expandedSteps.value[key] }
}

function openCite(c, idx) {
  citeDetail.value = {
    title: `${c.source || c.source_name || '引用来源'}${c.clause_no ? ` 第 ${c.clause_no} 条` : ''}`,
    score: c.score,
    quote: c.quote || '',
    content: c.content || ''
  }
  citeDialog.value = true
}

function scrollToBottom(force = false) {
  if (!force && !autoScroll.value) return
  nextTick(() => {
    if (msgBox.value) msgBox.value.scrollTop = msgBox.value.scrollHeight
  })
}

function onMsgScroll() {
  if (!msgBox.value) return
  const { scrollTop, scrollHeight, clientHeight } = msgBox.value
  autoScroll.value = scrollHeight - scrollTop - clientHeight < 60
}

function backToBottom() {
  autoScroll.value = true
  scrollToBottom(true)
}

function onEnter(e) {
  if (e.shiftKey) return
  e.preventDefault()
  send()
}

async function send(presetQuery) {
  const query = (presetQuery ?? form.query).trim()
  if (!query) return ElMessage.warning('请输入问题')
  if (running.value) return
  const history = buildHistory()
  form.query = ''
  if (!currentSession.value) currentSession.value = newSessionNo()
  running.value = true
  messages.value.push({ role: 'user', text: query })
  scrollToBottom(true)
  try {
    // streamAsk 内部维护同一条 bot 消息（不再额外 push，避免重复气泡）
    const live = await streamAsk(query, history)
    const run = live.run || {}
    currentSession.value = run.session_no || currentSession.value
    if (run.status === 9 && run.error_message === '已停止生成') {
      ElMessage.info('已停止生成，已保留当前内容')
    } else if (run.status !== 0 && run.error_message) {
      ElMessage.warning(`执行结束：${run.error_message || run.stop_reason || '未按计划完成'}`)
    }
    await loadHistory()
  } finally {
    running.value = false
    scrollToBottom()
  }
}

// SSE 真流式：实时工具步骤 / 进度 / 思考 / 逐 token 回答；失败回退普通接口
async function streamAsk(query, history) {
  const live = reactive({
    role: 'bot', streaming: true, thought: [], reasoning: '', text: '', run: null,
    thinkOpen: true, progress: [], tools: [], notice: '', startedAt: Date.now()
  })
  messages.value.push(live)
  scrollToBottom(true)
  const ctrl = new AbortController()
  abortCtrl.value = ctrl
  try {
    const resp = await fetch('/api/v1/agent/run/stream', {
      method: 'POST',
      signal: ctrl.signal,
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${localStorage.getItem('gangu_token') || ''}` },
      body: JSON.stringify({
        query, max_steps: 5, session_no: currentSession.value,
        mode: mode.value, tool_source: toolSource.value,
        thinking: mode.value === 'thinking', history
      })
    })
    if (!resp.ok || !resp.body) throw new Error(`HTTP ${resp.status}`)
    const reader = resp.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    let failed = null
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      let idx
      while ((idx = buffer.indexOf('\n\n')) >= 0) {
        const block = buffer.slice(0, idx)
        buffer = buffer.slice(idx + 2)
        const dataLine = block.split('\n').find((l) => l.startsWith('data: '))
        if (!dataLine) continue
        const evt = (block.split('\n').find((l) => l.startsWith('event: ')) || '').replace('event: ', '').trim()
        let payload
        try { payload = JSON.parse(dataLine.slice(6)) } catch { continue }
        if (evt === 'round') {
          live.notice = payload.text || '模型正在思考…'
        } else if (evt === 'tool') {
          live.tools.push({ name: payload.name, args: payload.args, source: payload.source, ok: null })
          live.progress.push({
            text: `调用 ${toolName(payload.name)}${payload.source === 'mcp' ? '（MCP）' : ''} ${toolArgsText(payload.args)}`,
            state: 'running'
          })
          live.notice = `正在执行 ${toolName(payload.name)}…`
          scrollToBottom(true)
        } else if (evt === 'tool_result') {
          const last = [...live.progress].reverse().find((p) => p.state === 'running')
          if (last) {
            last.state = payload.ok ? 'done' : 'fail'
            last.text += ` → ${payload.ok ? '完成' : '失败'}（${payload.latency_ms ?? 0} ms）`
          }
          const tool = [...live.tools].reverse().find((t) => t.name === payload.name && t.ok === null)
          if (tool) tool.ok = payload.ok
          scrollToBottom()
        } else if (evt === 'progress' || evt === 'notice') {
          if (evt === 'notice') live.notice = payload.message || ''
          else if (!live.progress.some((p) => p.state === 'running')) live.notice = payload.text || live.notice
        } else if (evt === 'thinking') {
          live.reasoning += payload.delta || ''
        } else if (evt === 'reasoning_delta') {
          live.reasoning += payload.delta || ''
          scrollToBottom()
        } else if (evt === 'answer_delta') {
          enqueueType(live, payload.delta || '')
        } else if (evt === 'answer_reset') {
          resetType(live)
        } else if (evt === 'thought') {
          payload.steps.forEach((s) => {
            if (!live.thought.some((x) => x.step_index === s.step_index)) live.thought.push(s)
          })
          scrollToBottom(true)
        } else if (evt === 'done') {
          flushType(live)
          live.run = payload.run
          live.streaming = false
          live.thinkOpen = false
          live.notice = ''
          if (!live.text) live.text = payload.run?.answer || ''
        } else if (evt === 'error') {
          failed = payload.message || '执行失败'
        }
      }
    }
    if (failed) throw new Error(failed)
    if (!live.run) throw new Error('连接中断')
    return live
  } catch (err) {
    if (ctrl.signal.aborted) {
      // 停止生成：保留已生成内容，标记部分完成
      flushType(live)
      live.streaming = false
      live.thinkOpen = false
      live.notice = ''
      live.run = {
        ...(live.run || {}), answer: live.text, status: 9,
        error_message: '已停止生成', duration_ms: Date.now() - live.startedAt,
        steps: [], citations: []
      }
      return live
    }
    const pos = messages.value.indexOf(live)
    if (pos >= 0) messages.value.splice(pos, 1)
    ElMessage.warning(`流式输出不可用（${err.message || '网络异常'}），已改用普通模式`)
    const run = await agentApi.run({
      query, max_steps: 5, session_no: currentSession.value,
      mode: mode.value, tool_source: toolSource.value,
      thinking: mode.value === 'thinking', history
    })
    return reactive({ role: 'bot', streaming: false, text: run.answer || '', run, progress: [], tools: [] })
  } finally {
    abortCtrl.value = null
  }
}

function newChat() {
  if (abortCtrl.value) abortCtrl.value.abort()
  typeQueue = []
  messages.value = []
  currentSession.value = ''
  form.query = ''
  autoScroll.value = true
}

async function loadHistory() {
  try {
    const data = await agentApi.sessions({ page: page.value, page_size: pageSize })
    sessions.value = data.list || []
    total.value = data.total || 0
  } catch {
    sessions.value = []
  }
}

async function removeSession(s) {
  try {
    await ElMessageBox.confirm(
      `删除会话「${s.title.slice(0, 30)}${s.title.length > 30 ? '…' : ''}」？删除后该会话的全部对话记录无法恢复。`,
      '删除会话',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' }
    )
  } catch {
    return
  }
  try {
    const data = await agentApi.deleteSession(s.session_no)
    ElMessage.success(`已删除会话（${data.runs} 轮对话）`)
    if (s.session_no === currentSession.value) newChat()
    await loadHistory()
  } catch (err) {
    if (err.code !== 4004) return
    ElMessage.warning(err.message)
    await loadHistory()
  }
}

async function openSession(s) {
  try {
    const detail = await agentApi.sessionDetail(s.session_no)
    currentSession.value = detail.session_no
    const next = []
    for (const run of detail.runs || []) {
      next.push({ role: 'user', text: run.query })
      next.push({
        role: 'bot', run, text: run.answer || '',
        streaming: false, progress: [], tools: [], thought: [], reasoning: run.reasoning || ''
      })
    }
    messages.value = next
    autoScroll.value = true
    scrollToBottom(true)
  } catch {
    ElMessage.error('加载会话详情失败')
  }
}

onMounted(async () => {
  await loadHistory()
  try {
    const stats = await knowledgeApi.stats()
    kbStats.files = stats.files ?? 0
    kbStats.clauses = stats.clauses ?? 0
  } catch {
    kbStats.files = 0
    kbStats.clauses = 0
  }
})
</script>

<style scoped>
.chat-page { display: flex; gap: 16px; align-items: stretch; height: calc(100vh - 108px); min-height: 520px; }
/* 左侧对话卡 */
.chat-card { flex: 1; min-width: 0; position: relative; display: flex; flex-direction: column; padding: 14px 16px 10px; }
/* 欢迎区 */
.welcome {
  height: 100%;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 24px;
  text-align: center;
}
.welcome-mark {
  width: 52px;
  height: 52px;
  border-radius: 16px;
  display: grid;
  place-items: center;
  color: #fff;
  background: linear-gradient(140deg, #4a83b0 0%, #2f6b9d 55%, #27587f 100%);
  box-shadow: 0 12px 26px -14px rgba(47, 107, 157, 0.75), inset 0 1px 0 rgba(255, 255, 255, 0.25);
  margin-bottom: 18px;
}
.welcome-title { font-size: 21px; font-weight: 650; color: var(--text); margin-bottom: 9px; letter-spacing: 0.2px; }
.welcome-sub { font-size: 13px; color: var(--muted); margin-bottom: 28px; max-width: 520px; line-height: 1.7; }
.example-label { font-size: 11.5px; color: #9aa7b8; letter-spacing: 1.2px; margin-bottom: 12px; }
.welcome .example-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  justify-content: center;
  max-width: 700px;
}
.welcome .example-row .chip {
  padding: 7px 14px;
  font-size: 12.5px;
  background: #fff;
  border-color: var(--line-strong);
}
/* 消息区 */
.msg-box { flex: 1; min-height: 320px; overflow-y: auto; padding: 4px 4px 8px; }
.msg-box::-webkit-scrollbar { width: 6px; }
.msg-box::-webkit-scrollbar-thumb { background: #d8dce3; border-radius: 3px; }
.msg-row { display: flex; gap: 10px; margin-bottom: 20px; }
.msg-user { flex-direction: row-reverse; }
.msg-main { max-width: 80%; }
.msg-user .msg-main { display: flex; flex-direction: column; align-items: flex-end; }
.msg-avatar { flex: none; }
.avatar-user { background: var(--navy-soft); color: #fff; }
.avatar-bot { background: #e9f1f8; color: var(--brand); }
.bot-name { font-size: 12px; color: var(--muted); margin-bottom: 4px; display: inline-flex; align-items: center; gap: 4px; }
.bot-mark { color: var(--brand); }
.bubble { background: #fff; border: 1px solid var(--line); border-radius: 12px; padding: 12px 14px; color: var(--text); line-height: 1.75; font-size: 14px; box-shadow: 0 1px 3px rgba(17, 24, 39, 0.04); }
.bubble.refused { background: #fffbeb; border-color: #fde68a; }
.msg-user .bubble { background: #e9f1f8; border-color: #d7e6f4; }
.bubble-text { white-space: pre-wrap; word-break: break-word; }
/* 工具调用步骤 */
.tool-steps { display: flex; flex-direction: column; gap: 6px; margin-bottom: 10px; }
.tool-step { background: #f2f7fb; border-left: 3px solid #9dc0de; border-radius: 6px; padding: 7px 10px; cursor: pointer; }
.tool-step:hover { background: #e4eef8; }
.tool-step.failed { border-left-color: #f59e0b; }
.tool-step.open { background: #e4eef8; }
.tool-step-head { display: flex; align-items: center; gap: 8px; min-width: 0; }
.tool-tag { display: inline-flex; align-items: center; gap: 4px; flex-shrink: 0; padding: 1px 8px; border: 1px solid #c9dcec; border-radius: 4px; background: #fff; color: #27587f; font-size: 12px; line-height: 20px; font-family: ui-monospace, Consolas, monospace; }
.tool-ico { font-size: 12px; }
.tool-args { font-size: 12px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; flex: 1; min-width: 0; }
.tool-cost { font-size: 11px; flex: none; }
.tool-detail { margin-top: 8px; }
.detail-label { font-size: 11px; color: var(--muted); margin: 6px 0 4px; }
.json { margin: 0; background: var(--navy); color: #dbeafe; border-radius: 8px; padding: 10px 12px; font-size: 11px; line-height: 1.6; max-height: 220px; overflow: auto; white-space: pre-wrap; }
.step-error { color: var(--danger); font-size: 12px; margin-top: 6px; }
/* 消息元信息 */
.msg-cost { font-size: 12px; color: var(--muted); margin-top: 6px; }
/* 引用 */
.citations { margin-top: 12px; border-top: 1px dashed #dcdfe6; padding-top: 10px; }
.citations-title { display: flex; align-items: center; gap: 6px; font-size: 13px; font-weight: 600; color: var(--muted); margin-bottom: 8px; }
.cite-links { display: flex; flex-wrap: wrap; gap: 4px 14px; }
.cite-link { font-size: 13px; line-height: 1.8; }
/* 等待动画 */
.typing { display: inline-flex; gap: 5px; align-items: center; }
.typing span { width: 7px; height: 7px; border-radius: 50%; background: #9dc0de; animation: typing-blink 1.2s infinite; }
.typing span:nth-child(2) { animation-delay: 0.2s; }
.typing span:nth-child(3) { animation-delay: 0.4s; }
@keyframes typing-blink { 0%, 60%, 100% { opacity: 0.25; transform: translateY(0); } 30% { opacity: 1; transform: translateY(-3px); } }
/* 回到最新 */
.back-bottom { position: absolute; right: 20px; bottom: 132px; z-index: 6; background: #fff; box-shadow: 0 2px 10px rgba(0, 0, 0, 0.14); }
/* 输入区 */
.composer { flex: none; border: 1px solid var(--line); border-radius: 14px; padding: 10px 12px 8px; background: #fff; transition: border-color 0.2s, box-shadow 0.2s; }
.composer:focus-within { border-color: var(--brand); box-shadow: 0 0 0 3px rgba(47, 107, 157, 0.08); }
.composer :deep(.el-textarea__inner) { border: none; box-shadow: none; padding: 4px 2px; background: transparent; }
.composer-foot { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-top: 6px; }
/* RAG 开关胶囊 */
.rag-pill {
  display: inline-flex; align-items: center; gap: 6px;
  padding: 4px 12px; border-radius: 999px;
  border: 1px solid var(--line); background: #f5f7fa;
  font-size: 12px; color: var(--muted); cursor: pointer; user-select: none;
  transition: all 0.2s;
}
.rag-pill:hover { border-color: #c9dcec; }
.rag-pill.on { background: #e9f1f8; border-color: #b9d5ef; color: #27587f; }
.rag-pill-ico { display: inline-flex; }
.rag-pill-state { font-size: 11px; opacity: 0.75; }
.composer-btns { display: flex; align-items: center; gap: 8px; }
.send-btn { width: 36px; height: 36px; border: none; border-radius: 50%; background: var(--brand); color: #fff; cursor: pointer; display: inline-flex; align-items: center; justify-content: center; transition: background 0.2s, opacity 0.2s; }
.send-btn:hover { background: var(--brand-dark); }
.send-btn:disabled { opacity: 0.5; cursor: not-allowed; }
.composer-below { flex: none; display: flex; justify-content: space-between; align-items: center; padding: 8px 4px 2px; font-size: 12px; }
.newchat-link { font-size: 12px; }
/* 右侧栏 */
.side-panel { width: 320px; flex-shrink: 0; display: flex; flex-direction: column; gap: 12px; min-height: 0; }
.hist-card { flex: 1; min-height: 0; display: flex; flex-direction: column; }
.side-card-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 14px 16px 6px; }
.side-card-title { display: inline-flex; align-items: center; gap: 6px; font-size: 15px; font-weight: 600; color: var(--navy); }
.hist-sub { font-size: 12px; padding: 0 16px; }
.new-chat-wrap { padding: 10px 16px 4px; }
.new-chat-btn { width: 100%; border-radius: 10px; border-color: var(--brand-200); color: var(--brand-700); }
.hist-list { flex: 1; min-height: 140px; overflow-y: auto; overscroll-behavior: contain; padding: 4px 8px; }
.hist-list :deep(.el-empty) { flex: 1; display: flex; flex-direction: column; justify-content: center; padding: 0; }
.hist-list::-webkit-scrollbar { width: 6px; }
.hist-list::-webkit-scrollbar-thumb { background: #d8dce3; border-radius: 3px; }
.hist-item {
  position: relative;
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 9px 10px;
  margin-bottom: 2px;
  border-radius: 10px;
  cursor: pointer;
  transition: background-color var(--dur) var(--ease);
}
.hist-item:hover { background: #f5f8fc; }
.hist-item.current { background: var(--brand-100); }
.hist-item.current::before {
  content: "";
  position: absolute;
  left: 0;
  top: 9px;
  bottom: 9px;
  width: 2.5px;
  border-radius: 0 3px 3px 0;
  background: var(--brand-600);
}
.hist-item.current .history-q { color: var(--brand-800); font-weight: 600; }
.hist-ico { color: #b0b4bb; margin-top: 3px; flex: none; }
.hist-meta { flex: 1; min-width: 0; }
.history-q { font-size: 13px; color: var(--text); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.hist-item:hover .history-q { color: var(--brand); }
.history-time { font-size: 11px; margin-top: 2px; display: flex; align-items: center; gap: 10px; }
/* 深度思考面板 */
.think-panel {
  margin-bottom: 8px;
  border: 1px solid #e3ecf4;
  border-radius: 10px;
  background: #f7fafd;
  overflow: hidden;
}
.think-panel.live { border-color: #cfe3f3; }
.think-head {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 10px;
  font-size: 12px;
  color: #5b7fa6;
  cursor: pointer;
  user-select: none;
}
.think-head:hover { background: #eef5fc; }
.think-mark { font-weight: 600; }
.think-panel.live .think-mark { animation: think-pulse 1.4s ease-in-out infinite; }
@keyframes think-pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.45; } }
.think-arrow { transition: transform 0.15s; }
.think-panel:not(.open) .think-arrow { transform: rotate(-90deg); }
.think-body { padding: 2px 10px 8px; font-size: 12px; }
.think-line {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 3px 0;
  color: #54616e;
  animation: think-in 0.25s ease both;
}
@keyframes think-in { from { opacity: 0; transform: translateY(3px); } to { opacity: 1; transform: none; } }
.think-idx {
  flex: none;
  width: 16px;
  height: 16px;
  border-radius: 50%;
  background: #dbe9f6;
  color: #33658f;
  font-size: 11px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}
.think-tool { color: #2f6b9d; font-weight: 600; }
.think-args { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.think-reason {
  margin-top: 6px;
  padding-top: 6px;
  border-top: 1px dashed #d9e4ee;
  color: #6b7a89;
  line-height: 1.7;
  white-space: pre-wrap;
}
.stream-caret {
  display: inline-block;
  width: 2px;
  height: 14px;
  margin-left: 2px;
  background: #2f6b9d;
  vertical-align: -2px;
  animation: caret-blink 0.9s steps(1) infinite;
}
@keyframes caret-blink { 50% { opacity: 0; } }
/* 悬停会话条目时显示删除按钮 */
.hist-del {
  flex: none;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  margin-left: 2px;
  padding: 0;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: #c0c4cc;
  cursor: pointer;
  opacity: 0;
  transition: opacity 0.15s, background 0.15s, color 0.15s;
}
.hist-item:hover .hist-del { opacity: 1; }
.hist-del:hover { background: #fdecec; color: #e34d4d; }
.hist-del:focus-visible { opacity: 1; outline: 2px solid #e34d4d; outline-offset: 1px; }
.pager-mini { flex: none; display: flex; justify-content: center; padding: 6px 0 10px; }
/* 知识库概览 */
.kb-card { flex: 0 0 auto; }
.kb-card .side-card-head { padding-bottom: 10px; }
.kb-body { padding: 0 16px 14px; }
.kb-stat { display: flex; gap: 10px; align-items: flex-start; background: #f8fafc; border: 1px solid var(--line); border-radius: 10px; padding: 12px; }
.kb-stat-ico { color: var(--brand); margin-top: 2px; }
.kb-stat-main { font-size: 14px; font-weight: 650; color: var(--navy); }
.kb-stat-sub { font-size: 12px; margin-top: 4px; line-height: 1.6; }
.side-foot { flex: 0 0 auto; font-size: 11.5px; padding: 0 4px; }
/* 引用弹窗 */
.cite-detail-body { margin-top: 4px; font-size: 13px; color: var(--text); line-height: 1.8; }
.cite-detail-head { display: flex; align-items: center; gap: 10px; margin-bottom: 10px; }
.cite-detail-quote { background: #f8fafc; border-left: 3px solid var(--brand); border-radius: 6px; padding: 10px 12px; white-space: pre-wrap; }
.cite-detail-content { margin-top: 10px; max-height: 45vh; overflow-y: auto; white-space: pre-wrap; color: #334155; }
/* 实时执行过程：工具调用状态、当前推理、边界提示 */
.run-progress { margin-bottom: 10px; border: 1px solid #e8edf3; border-radius: 8px; background: #f8fafc; padding: 8px 10px; font-size: 12px; }
.rp-head { display: flex; align-items: center; gap: 6px; font-weight: 600; color: #334155; }
.rp-dot { width: 7px; height: 7px; border-radius: 50%; background: #22c55e; flex: none; }
.rp-dot.live { animation: rp-pulse 1.1s ease-in-out infinite; }
@keyframes rp-pulse { 0%, 100% { opacity: .4; transform: scale(.8); } 50% { opacity: 1; transform: scale(1.2); } }
.rp-hint { color: #64748b; margin-top: 5px; }
.rp-line { display: flex; gap: 6px; margin-top: 4px; color: #475569; line-height: 1.5; word-break: break-all; }
.rp-line.running { color: #2563eb; }
.rp-line.done { color: #12805a; }
.rp-line.fail, .rp-line.warn { color: #c0392b; }
.rp-state { flex: none; font-weight: 700; }
.tool-source { width: 130px; }
.stop-btn { margin-right: 8px; }
.msg-del { margin-left: 10px; border: 0; background: none; color: #94a3b8; font-size: 11px; cursor: pointer; padding: 0; }
.msg-del:hover { color: #e34d4d; }
/* 响应式 */
@media (max-width: 1100px) {
  .chat-page { flex-direction: column; height: auto; }
  .side-panel { width: 100%; min-height: 0; }
  .hist-card { flex: 0 0 auto; }
  .hist-list { max-height: 260px; }
  .msg-box { height: 420px; }
}
</style>
