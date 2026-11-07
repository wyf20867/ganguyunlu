<template>
  <div class="chat-page">
    <!-- 左侧：对话区 -->
    <div class="card chat-card">
      <div ref="msgBox" class="msg-box" @scroll.passive="onMsgScroll">
        <div v-if="!messages.length" class="welcome">
          <div class="welcome-title">你好，我是甘谷云路智能助手</div>
          <div class="muted welcome-sub">
            单链路智能体：RAG 知识检索 + 业务工具一起编排——可查县道路况、巡查记录、月度指标，并检索规范条文给出处置依据；每一步调用均落库可追溯。
          </div>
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
            <div class="bubble" :class="{ refused: m.run?.refused }">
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

              <div class="bubble-text">{{ m.role === 'user' ? m.text : m.run?.answer }}</div>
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
            <div v-if="m.role !== 'user' && m.run" class="msg-cost">回答耗时 {{ formatMs(m.run.duration_ms) }}</div>
          </div>
        </div>

        <!-- 等待中 -->
        <div v-if="running && !hasPendingBot" class="msg-row msg-bot">
          <el-avatar :size="32" class="msg-avatar avatar-bot"><el-icon><MagicStick /></el-icon></el-avatar>
          <div class="msg-main">
            <div class="bot-name"><span class="bot-mark">✳</span> 甘谷云路助手</div>
            <div class="bubble typing"><span></span><span></span><span></span></div>
            <div class="msg-cost muted">正在{{ ragOn ? '检索知识并调用工具' : '规划并执行工具调用' }}…</div>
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
          <div class="rag-pill" :class="{ on: ragOn }" @click="ragOn = !ragOn">
            <span class="rag-pill-ico"><el-icon :size="13"><Lightning /></el-icon></span>
            <span>RAG 知识检索 + 业务工具</span>
            <span class="rag-pill-state">{{ ragOn ? '已开启' : '已关闭' }}</span>
          </div>
          <div class="composer-btns">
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
        <div class="hist-sub muted">随时回看，接着上次继续聊</div>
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
          <el-link type="primary" :underline="false" @click="router.push('/knowledge')">管理 →</el-link>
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
import { ElMessage } from 'element-plus'
import {
  ArrowDown, ChatDotRound, Clock, Collection, Document,
  Lightning, MagicStick, Plus, Promotion, Reading, SetUp
} from '@element-plus/icons-vue'
import { useRouter } from 'vue-router'
import { agentApi, knowledgeApi } from '../api'

const router = useRouter()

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
  if (presetQuery) form.query = ''
  if (!currentSession.value) currentSession.value = newSessionNo()
  running.value = true
  messages.value.push({ role: 'user', text: query })
  scrollToBottom(true)
  try {
    const run = await agentApi.run({
      query,
      max_steps: 5,
      rag_mode: ragOn.value ? null : 'no_rag',
      session_no: currentSession.value
    })
    messages.value.push({ role: 'bot', run })
    currentSession.value = run.session_no || currentSession.value
    if (run.status !== 0 && run.error_message) {
      ElMessage.warning(`执行结束：${run.error_message || run.stop_reason || '未按计划完成'}`)
    }
    await loadHistory()
  } finally {
    running.value = false
    scrollToBottom()
  }
}

function newChat() {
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

async function openSession(s) {
  try {
    const detail = await agentApi.sessionDetail(s.session_no)
    currentSession.value = detail.session_no
    const next = []
    for (const run of detail.runs || []) {
      next.push({ role: 'user', text: run.query })
      next.push({ role: 'bot', run })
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
.chat-page { display: flex; gap: 16px; align-items: stretch; height: calc(100vh - 96px); min-height: 520px; }
/* 左侧对话卡 */
.chat-card { flex: 1; min-width: 0; position: relative; display: flex; flex-direction: column; padding: 14px 16px 10px; }
/* 欢迎区 */
.welcome { padding: 48px 24px 24px; text-align: center; }
.welcome-title { font-size: 20px; font-weight: 650; color: var(--navy); margin-bottom: 10px; }
.welcome-sub { max-width: 560px; margin: 0 auto 18px; font-size: 13px; line-height: 1.7; }
.welcome .example-row { justify-content: center; }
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
.composer:focus-within { border-color: var(--brand); box-shadow: 0 0 0 3px rgba(22, 119, 255, 0.08); }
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
.new-chat-btn { width: 100%; border-radius: 10px; border-color: #c9dcec; color: #27587f; }
.hist-list { flex: 1; min-height: 140px; overflow-y: auto; overscroll-behavior: contain; padding: 4px 8px; }
.hist-list :deep(.el-empty) { flex: 1; display: flex; flex-direction: column; justify-content: center; padding: 0; }
.hist-list::-webkit-scrollbar { width: 6px; }
.hist-list::-webkit-scrollbar-thumb { background: #d8dce3; border-radius: 3px; }
.hist-item { display: flex; align-items: flex-start; gap: 8px; padding: 9px 8px; border-radius: 10px; cursor: pointer; transition: background 0.15s; }
.hist-item:hover { background: #f5f7fa; }
.hist-item.current { background: #e9f1f8; box-shadow: inset 0 0 0 1px #c9dcec; }
.hist-item.current .history-q { color: var(--navy); font-weight: 600; }
.hist-ico { color: #b0b4bb; margin-top: 3px; flex: none; }
.hist-meta { flex: 1; min-width: 0; }
.history-q { font-size: 13px; color: var(--text); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.hist-item:hover .history-q { color: var(--brand); }
.history-time { font-size: 11px; margin-top: 2px; display: flex; align-items: center; gap: 10px; }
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
/* 响应式 */
@media (max-width: 1100px) {
  .chat-page { flex-direction: column; height: auto; }
  .side-panel { width: 100%; min-height: 0; }
  .hist-card { flex: 0 0 auto; }
  .hist-list { max-height: 260px; }
  .msg-box { height: 420px; }
}
</style>
