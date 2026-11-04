<template>
  <div class="page">
    <PageHead title="智能助手 · Agent" sub="工具调用 + 多步编排：先查路况再按病害检索规范，每一步的工具参数与结果均落库可追溯。">
      <el-button :icon="Connection" :loading="checking" @click="checkModel">模型自检</el-button>
      <el-button :icon="Refresh" @click="loadHistory">刷新记录</el-button>
    </PageHead>

    <div v-if="health" class="health" :class="health.active?.startsWith('llm:') ? 'ok' : 'warn'">
      <el-tag :type="health.active?.startsWith('llm:') ? 'success' : 'warning'" size="small" effect="dark">
        {{ health.active?.startsWith('llm:') ? 'Agent 可用' : 'Agent 降级' }}
      </el-tag>
      <el-tag size="small" effect="plain">Agent: {{ health.primary?.model || '未配置' }}</el-tag>
      <span class="health-text">
        主链路：{{ health.primary?.message }}
        <br />
        兜底 {{ health.fallback?.model || '已关闭' }}：{{ health.fallback?.message }}
      </span>
      <span v-if="health.probe_ms" class="muted mono">{{ health.probe_ms }} ms</span>
    </div>

    <div class="grid grid-4">
      <div class="card kpi success">
        <div class="accent"></div>
        <div class="label">规划器</div>
        <div class="value" style="font-size: 22px; margin-top: 12px">{{ meta.planner === 'llm' ? '模型规划' : '规则规划' }}</div>
        <div class="hint">
          Agent: {{ meta.llm_model || '未配置' }}
          <span v-if="meta.fallback_llm?.enabled"> · 兜底 {{ meta.fallback_llm.model }}</span>
        </div>
      </div>
      <div class="card kpi">
        <div class="accent"></div>
        <div class="label">可用工具</div>
        <div class="value">{{ meta.tools?.length ?? 0 }}<span class="unit">个</span></div>
        <div class="hint">按角色权限过滤</div>
      </div>
      <div class="card kpi warning">
        <div class="accent"></div>
        <div class="label">最大步数</div>
        <div class="value">{{ meta.max_steps ?? 5 }}<span class="unit">步</span></div>
        <div class="hint">整体超时 {{ meta.total_timeout_seconds ?? 30 }}s</div>
      </div>
      <div class="card kpi">
        <div class="accent"></div>
        <div class="label">单工具超时</div>
        <div class="value">{{ meta.tool_timeout_seconds ?? 10 }}<span class="unit">s</span></div>
        <div class="hint">超时步骤标记失败，不中断整体</div>
      </div>
    </div>

    <div class="grid grid-2" style="margin-top: 16px; align-items: start">
      <div class="card card-pad">
        <div class="section-title">任务输入 <small>复合任务会自动拆解为依赖多步</small></div>
        <el-input v-model="form.query" type="textarea" :rows="4" maxlength="500" show-word-limit
          placeholder="例如：X103 的路况怎么样？请给出病害处置依据" />
        <div class="toolbar" style="margin: 12px 0 0">
          <el-input-number v-model="form.max_steps" :min="1" :max="5" controls-position="right" style="width: 130px" />
          <el-switch v-model="form.force_local" active-text="强制规则规划器（对比）" />
          <el-button type="primary" :icon="MagicStick" :loading="running" @click="run">执行任务</el-button>
        </div>
        <div class="example-row">
          <span class="muted">示例：</span>
          <span v-for="q in samples" :key="q" class="chip" @click="form.query = q">{{ q }}</span>
        </div>

        <div class="tool-list">
          <div v-for="tool in meta.tools" :key="tool.name" class="tool" :class="{ disabled: !tool.allowed }">
            <div class="tool-head">
              <b class="mono">{{ tool.name }}</b>
              <el-tag :type="tool.allowed ? 'success' : 'info'" size="small" effect="plain">
                {{ tool.allowed ? '可用' : '当前角色不可用' }}
              </el-tag>
            </div>
            <p>{{ tool.description }}</p>
            <div class="tool-params">
              <span v-for="(desc, key) in tool.parameters" :key="key" class="param">
                <span class="mono">{{ key }}</span>{{ desc }}
              </span>
            </div>
          </div>
        </div>
      </div>

      <div class="card card-pad">
        <div class="section-title">执行结果 <small v-if="result">耗时 {{ result.duration_ms }} ms</small></div>
        <div v-if="!result" class="empty">尚未执行任务。点击示例可直接体验多步调用。</div>
        <template v-else>
          <div class="run-head">
            <span class="mono">{{ result.run_no }}</span>
            <el-tag :type="statusType(result.status)" size="small">{{ statusLabel(result.status) }}</el-tag>
            <el-tag :type="planType(result.plan_source)" size="small" effect="plain">{{ planLabel(result.plan_source) }}</el-tag>
            <span class="muted">{{ result.steps_count }} 步</span>
            <span v-if="result.stop_reason" class="muted">结束原因：{{ result.stop_reason }}</span>
            <span v-if="result.plan_meta?.model" class="muted mono">{{ result.plan_meta.model }}</span>
          </div>
          <div v-if="result.error_message" class="alert-strip danger">{{ result.error_message }}</div>
          <div class="answer-text">{{ result.answer }}</div>

          <template v-if="result.citations?.length">
            <div class="citation-title">引用（{{ result.citations.length }}）</div>
            <div v-for="(cite, idx) in result.citations" :key="idx" class="citation">
              <div class="cite-head">
                <b>[{{ idx + 1 }}] {{ cite.source }}</b>
                <span v-if="cite.clause_no" class="mono">第 {{ cite.clause_no }} 条</span>
                <el-tag size="small" effect="plain">{{ cite.score }}</el-tag>
              </div>
              <div class="muted">{{ cite.quote }}</div>
              <el-button
                v-if="cite.content && cite.quote && cite.content.length > cite.quote.length"
                link
                type="primary"
                size="small"
                @click="toggleCite(idx)"
              >
                {{ expandedCites[idx] ? '收起原文' : '展开原文' }}
              </el-button>
              <div v-if="expandedCites[idx]" class="cite-full">{{ cite.content }}</div>
            </div>
          </template>

          <div class="citation-title">执行步骤</div>
          <el-timeline>
            <el-timeline-item
              v-for="step in result.steps"
              :key="step.step_index"
              :type="step.status === 0 ? 'success' : step.status === 2 ? 'warning' : 'danger'"
              :timestamp="`${step.latency_ms ?? 0} ms`"
            >
              <div class="step-head">
                <b class="mono">{{ step.step_index }}. {{ step.tool_name }}</b>
                <el-tag :type="step.status === 0 ? 'success' : 'danger'" size="small" effect="plain">
                  {{ step.status === 0 ? '成功' : step.status === 2 ? '被拒绝' : '失败' }}
                </el-tag>
              </div>
              <div v-if="step.error_message" class="step-error">{{ step.error_message }}</div>
              <el-collapse>
                <el-collapse-item title="工具参数" :name="`in-${step.step_index}`">
                  <pre class="json">{{ pretty(step.tool_input) }}</pre>
                </el-collapse-item>
                <el-collapse-item title="工具结果" :name="`out-${step.step_index}`">
                  <pre class="json">{{ pretty(step.tool_output) }}</pre>
                </el-collapse-item>
              </el-collapse>
            </el-timeline-item>
          </el-timeline>
        </template>
      </div>
    </div>

    <div class="card card-pad" style="margin-top: 16px">
      <div class="section-title">历史运行记录 <small>全部工具调用可回溯</small></div>
      <el-table :data="runs" size="small" @row-click="openRun">
        <el-table-column prop="run_no" label="运行编号" width="200">
          <template #default="{ row }"><span class="mono">{{ row.run_no }}</span></template>
        </el-table-column>
        <el-table-column prop="query" label="任务" min-width="300" show-overflow-tooltip />
        <el-table-column label="规划来源" width="110">
          <template #default="{ row }">
            <el-tag :type="planType(row.plan_source)" size="small" effect="plain">{{ planLabel(row.plan_source) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)" size="small">{{ statusLabel(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="steps_count" label="步数" width="70" />
        <el-table-column prop="duration_ms" label="耗时(ms)" width="100" />
        <el-table-column prop="stop_reason" label="结束原因" width="180" show-overflow-tooltip>
          <template #default="{ row }">{{ row.stop_reason || '—' }}</template>
        </el-table-column>
        <el-table-column prop="started_at" label="开始时间" width="180" />
        <el-table-column label="操作" width="90" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click.stop="openRun(row)">详情</el-button>
          </template>
        </el-table-column>
      </el-table>
      <div class="pager">
        <el-pagination v-model:current-page="page" :page-size="pageSize" :total="total" layout="total, prev, pager, next" small @current-change="loadHistory" />
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Connection, MagicStick, Refresh } from '@element-plus/icons-vue'
import PageHead from '../components/PageHead.vue'
import { agentApi } from '../api'

const meta = reactive({})
const form = reactive({ query: 'X103 的路况怎么样？请给出病害处置依据', max_steps: 5, force_local: false })
const samples = [
  'X103 的路况怎么样？请给出病害处置依据',
  '统计近 30 天闭环率和贯通时延',
  '查一下 X102 待确认的巡查记录',
  '沥青路面坑槽修补有哪些规范要求？'
]
const running = ref(false)
const checking = ref(false)
const result = ref(null)
const expandedCites = ref({})
const health = ref(null)

function toggleCite(index) {
  expandedCites.value = { ...expandedCites.value, [index]: !expandedCites.value[index] }
}

const runs = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = 10

const statusMap = {
  0: { label: '成功', type: 'success' },
  1: { label: '失败', type: 'danger' },
  2: { label: '部分成功', type: 'warning' },
  9: { label: '运行中', type: 'info' }
}
const statusLabel = (s) => statusMap[s]?.label || `状态 ${s}`
const statusType = (s) => statusMap[s]?.type || 'info'

const planMap = {
  local: { label: '规则规划', type: 'info' }
}
const planLabel = (s) => {
  if (!s) return '规则规划'
  if (s.startsWith('llm:')) return `模型规划 · ${s.slice(4)}`
  return planMap[s]?.label || s
}
const planType = (s) => (s?.startsWith('llm:') ? 'success' : planMap[s]?.type || 'info')

function pretty(value) {
  if (value == null) return '—'
  try {
    return JSON.stringify(value, null, 2)
  } catch {
    return String(value)
  }
}

async function run() {
  if (!form.query.trim()) return ElMessage.warning('请输入任务描述')
  running.value = true
  expandedCites.value = {}
  try {
    result.value = await agentApi.run({
      query: form.query.trim(),
      max_steps: form.max_steps,
      force_local: form.force_local
    })
    if (result.value.status === 0) {
      ElMessage.success(`执行完成：${result.value.steps_count} 步，耗时 ${result.value.duration_ms} ms`)
    } else {
      ElMessage.warning(
        `执行结束（${statusLabel(result.value.status)}）：${result.value.error_message || result.value.stop_reason || '未按计划完成'}`
      )
    }
    await loadHistory()
  } finally {
    running.value = false
  }
}

async function checkModel() {
  checking.value = true
  try {
    health.value = await agentApi.modelHealth(true)
  } finally {
    checking.value = false
  }
}

async function loadHistory() {
  const data = await agentApi.runs({ page: page.value, page_size: pageSize })
  runs.value = data.list || []
  total.value = data.total || 0
}

async function openRun(row) {
  result.value = await agentApi.detail(row.run_no)
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

onMounted(async () => {
  Object.assign(meta, await agentApi.tools())
  await loadHistory()
})
</script>

<style scoped>
.health { display: flex; align-items: center; gap: 10px; margin-bottom: 14px; padding: 10px 14px; border-radius: 10px; border: 1px solid var(--line); font-size: 12px; }
.health.ok { background: #f0fdf4; border-color: #bbf7d0; }
.health.warn { background: #fffbeb; border-color: #fde68a; }
.health-text { flex: 1; color: #475467; }
.example-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin: 12px 0 0; }
.tool-list { margin-top: 18px; border-top: 1px dashed var(--line); padding-top: 14px; }
.tool { border: 1px solid var(--line); border-radius: 10px; padding: 10px 12px; margin-bottom: 10px; }
.tool.disabled { opacity: 0.6; }
.tool-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.tool p { margin: 6px 0 8px; font-size: 12px; color: #475467; line-height: 1.6; }
.tool-params { display: flex; flex-direction: column; gap: 3px; }
.param { font-size: 11px; color: var(--muted); }
.param .mono { color: var(--brand); margin-right: 6px; }
.run-head { display: flex; align-items: center; gap: 10px; margin-bottom: 12px; flex-wrap: wrap; }
.answer-text { white-space: pre-wrap; font-size: 13px; line-height: 1.8; background: #f8fafc; border: 1px solid var(--line); border-radius: 10px; padding: 12px 14px; }
.citation-title { margin: 16px 0 8px; font-size: 12px; font-weight: 600; color: #64748b; border-left: 3px solid var(--brand); padding-left: 8px; }
.cite-full { margin-top: 6px; padding: 10px 12px; background: #f8fafc; border-left: 3px solid var(--brand); border-radius: 6px; font-size: 13px; line-height: 1.8; color: #334155; white-space: pre-wrap; }
.citation { background: #fff; border: 1px solid var(--line); border-radius: 8px; padding: 10px 12px; margin-bottom: 8px; }
.cite-head { display: flex; align-items: center; gap: 10px; margin-bottom: 6px; font-size: 12px; }
.step-head { display: flex; align-items: center; gap: 10px; margin-bottom: 6px; }
.step-error { color: var(--danger); font-size: 12px; margin-bottom: 6px; }
.json { margin: 0; background: #0f2744; color: #dbeafe; border-radius: 8px; padding: 10px 12px; font-size: 11px; line-height: 1.6; max-height: 240px; overflow: auto; white-space: pre-wrap; }
.pager { display: flex; justify-content: flex-end; padding-top: 12px; }
</style>
