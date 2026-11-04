<template>
  <div class="page" v-loading="loading">
    <PageHead title="知识库 · RAG" sub="规范条文与养护资料统一分块入库，BM25 + 向量混合检索；问答强制给出引用，资料不足时拒答。">
      <el-button :icon="Connection" :loading="checkingModel" @click="checkRagModel">模型自检</el-button>
      <el-button :icon="Refresh" @click="loadAll">刷新</el-button>
    </PageHead>

    <div v-if="ragHealth" class="health" :class="ragHealth.status === 'ok' ? 'ok' : 'warn'">
      <el-tag :type="ragHealth.status === 'ok' ? 'success' : 'warning'" size="small" effect="dark">
        {{ ragHealth.status }}
      </el-tag>
      <el-tag size="small" effect="plain">RAG: {{ ragHealth.provider }} {{ ragHealth.model }}</el-tag>
      <span class="health-text">{{ ragHealth.message }}</span>
      <span v-if="ragHealth.probe_ms" class="muted mono">{{ ragHealth.probe_ms }} ms</span>
    </div>

    <div class="grid grid-4">
      <div class="card kpi">
        <div class="accent"></div>
        <div class="label">已入库资料</div>
        <div class="value">{{ stats.files ?? 0 }}<span class="unit">份</span></div>
        <div class="hint">支持 txt / md / pdf / docx</div>
      </div>
      <div class="card kpi">
        <div class="accent"></div>
        <div class="label">知识分块</div>
        <div class="value">{{ stats.chunks?.total ?? 0 }}<span class="unit">块</span></div>
        <div class="hint">条文 {{ stats.chunks?.clause ?? 0 }} · 上传 {{ stats.chunks?.uploaded ?? 0 }}</div>
      </div>
      <div class="card kpi success">
        <div class="accent"></div>
        <div class="label">规范条文</div>
        <div class="value">{{ stats.clauses ?? 0 }}<span class="unit">条</span></div>
        <div class="hint">内置 JTG 系列，可被检索引用</div>
      </div>
      <div class="card kpi warning">
        <div class="accent"></div>
        <div class="label">向量 / 模型</div>
        <div class="value" style="font-size: 20px; margin-top: 14px">{{ stats.embedding || '—' }}</div>
        <div class="hint">
          {{ stats.dim || 0 }} 维 · RAG 模型 {{ stats.llm_enabled ? `${stats.llm_provider} ${stats.llm_model}` : '未配置（抽取式降级）' }}
        </div>
      </div>
    </div>

    <el-tabs v-model="tab" class="kb-tabs" type="border-card">
      <el-tab-pane label="检索测试" name="search">
        <div class="toolbar">
          <el-input v-model="searchForm.query" placeholder="例如：沥青路面裂缝如何评定？" style="width: 420px" clearable @keyup.enter="doSearch" />
          <el-select v-model="searchForm.distress_type" placeholder="病害类型（可选）" clearable style="width: 150px">
            <el-option v-for="t in distressTypes" :key="t" :label="t" :value="t" />
          </el-select>
          <el-input-number v-model="searchForm.top_k" :min="1" :max="10" controls-position="right" style="width: 120px" />
          <span class="muted">关键词权重</span>
          <el-input-number v-model="searchForm.bm25_weight" :min="0" :max="1" :step="0.05" :precision="2" controls-position="right" style="width: 120px" />
          <el-button type="primary" :icon="Search" :loading="searching" @click="doSearch">检索</el-button>
        </div>
        <div class="example-row">
          <span class="muted">示例：</span>
          <span v-for="q in sampleQueries" :key="q" class="chip" @click="applyQuery(q)">{{ q }}</span>
        </div>

        <div v-if="searchResult" class="search-meta">
          <span>命中 <b>{{ searchResult.count }}</b> 块</span>
          <span>门槛 score ≥ <b>{{ searchResult.min_score }}</b></span>
          <span>{{ searchResult.retrieval?.method }} · {{ searchResult.retrieval?.embedding }} {{ searchResult.retrieval?.dim }} 维</span>
          <span v-if="searchResult.retrieval?.query_expansion && searchResult.retrieval.query_expansion !== searchResult.query">
            同义扩展：<b>{{ searchResult.retrieval.query_expansion }}</b>
          </span>
        </div>

        <div v-if="searchResult?.hits?.length" class="hit-list">
          <div v-for="hit in searchResult.hits" :key="hit.chunk_no" class="hit">
            <div class="hit-head">
              <div>
                <b>{{ hit.source_name || hit.doc_code }}</b>
                <span v-if="hit.clause_no" class="clause mono">第 {{ hit.clause_no }} 条</span>
                <span v-if="hit.page_no" class="muted page-no">P{{ hit.page_no }}</span>
                <span v-if="hit.source_type" class="muted page-no">{{ hit.source_type === 'clause' ? '规范条文' : '上传资料' }}</span>
              </div>
              <div class="score-box">
                <el-tag :type="scoreType(hit.score)" size="small" effect="dark">{{ hit.score }}</el-tag>
                <div class="score-sub muted">bm25 {{ hit.bm25_score }} / vec {{ hit.vector_score }}</div>
              </div>
            </div>
            <div class="hit-content">{{ hit.content }}</div>
          </div>
        </div>
        <div v-else-if="searchResult" class="empty">没有达到分数门槛的分块，可降低门槛或调整提问措辞。</div>
      </el-tab-pane>

      <el-tab-pane label="RAG 问答" name="ask">
        <div class="ask-wrap">
          <el-input
            v-model="askForm.question"
            type="textarea"
            :rows="3"
            maxlength="500"
            show-word-limit
            placeholder="向知识库提问，回答将附带引用；资料不足时明确拒答"
          />
          <div class="toolbar" style="margin: 12px 0 0">
            <el-button type="primary" :icon="MagicStick" :loading="asking" @click="doAsk">提问</el-button>
            <span class="muted">资料外问题会被拒答，避免编造条文。</span>
          </div>
          <div class="example-row">
            <span class="muted">示例：</span>
            <span v-for="q in sampleQueries" :key="q" class="chip" @click="askForm.question = q">{{ q }}</span>
            <span class="chip" @click="askForm.question = '如何办理不动产登记抵押手续？'">资料外问题（应拒答）</span>
          </div>

          <div v-if="askResult" class="answer-card" :class="{ refused: askResult.refused }">
            <div class="answer-head">
              <span class="answer-title">{{ askResult.refused ? '资料不足，已拒答' : '知识库回答' }}</span>
              <el-tag v-if="askResult.refused" type="warning" size="small">refused</el-tag>
              <el-tag v-else type="success" size="small">有依据</el-tag>
              <el-tag size="small" effect="plain">{{ askResult.mode }}</el-tag>
            </div>
            <p class="answer-text">{{ askResult.answer }}</p>
            <div v-if="askResult.planner_note" class="planner-note">规划说明：{{ askResult.planner_note }}</div>

            <template v-if="askResult.citations?.length">
              <div class="citation-title">引用（{{ askResult.citations.length }}）</div>
              <div v-for="(cite, idx) in askResult.citations" :key="idx" class="citation">
                <div class="cite-head">
                  <b>[{{ idx + 1 }}] {{ cite.source || cite.source_name }}</b>
                  <span v-if="cite.clause_no" class="mono">第 {{ cite.clause_no }} 条</span>
                  <el-tag size="small" effect="plain">{{ cite.score }}</el-tag>
                </div>
                <div class="hit-content">{{ cite.quote || cite.content }}</div>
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
          </div>
          <div v-else class="empty">输入问题后点击提问，查看带引用的回答。</div>
        </div>
      </el-tab-pane>

      <el-tab-pane label="资料库" name="files">
        <div class="toolbar">
          <el-upload
            :auto-upload="false"
            :show-file-list="false"
            :limit="1"
            :on-change="onFileChange"
            accept=".txt,.md,.pdf,.docx"
          >
            <el-button type="primary" :icon="Upload">选择文件</el-button>
          </el-upload>
          <el-input v-model="uploadForm.doc_code" placeholder="文档编号（可选，如 JTG 5142-2019）" style="width: 280px" />
          <el-button :disabled="!uploadForm.file" :loading="uploading" @click="submitUpload">上传并入库</el-button>
          <span class="muted">
            单文件 ≤ {{ fileMeta.max_mb }}MB · 分块 {{ fileMeta.chunk_size }} 字 / 重叠 {{ fileMeta.chunk_overlap }} 字
          </span>
        </div>
        <div class="alert-strip" v-if="!['technician','approver','admin'].includes(auth.role)">
          当前角色 viewer 仅可查看与检索，上传 / 重建 / 删除按钮不可用。
        </div>

        <el-table :data="files" size="small">
          <el-table-column prop="file_no" label="资料编号" width="150">
            <template #default="{ row }"><span class="mono">{{ row.file_no }}</span></template>
          </el-table-column>
          <el-table-column prop="filename" label="文件名" min-width="200" show-overflow-tooltip />
          <el-table-column prop="file_type" label="类型" width="70" />
          <el-table-column label="大小" width="90">
            <template #default="{ row }">{{ formatSize(row.size_bytes) }}</template>
          </el-table-column>
          <el-table-column prop="chunk_count" label="分块" width="70" />
          <el-table-column prop="doc_code" label="文档编号" width="150" show-overflow-tooltip />
          <el-table-column prop="uploaded_by" label="上传人" width="90" />
          <el-table-column prop="created_at" label="上传时间" width="150" />
          <el-table-column label="操作" width="200" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" @click="openChunks(row)">分块</el-button>
              <template v-if="canWrite">
                <el-upload
                  action="#"
                  class="inline-upload"
                  :auto-upload="false"
                  :show-file-list="false"
                  :limit="1"
                  accept=".txt,.md,.pdf,.docx"
                  :on-change="(f) => updateFileRow(row, f)"
                >
                  <el-button link type="warning">更新</el-button>
                </el-upload>
                <el-button link type="success" @click="reindex(row)">重建</el-button>
                <el-button link type="danger" @click="remove(row)">删除</el-button>
              </template>
            </template>
          </el-table-column>
        </el-table>
        <div class="pager">
          <el-pagination v-model:current-page="filePage" :page-size="filePageSize" :total="fileTotal" layout="total, prev, pager, next" small @current-change="loadFiles" />
        </div>
      </el-tab-pane>

      <el-tab-pane label="条文库" name="clauses">
        <div class="toolbar">
          <el-input v-model="clauseFilter" placeholder="按条文编号 / 标题 / 内容筛选" style="width: 340px" clearable />
          <el-select v-model="clauseDistress" placeholder="病害类型" clearable style="width: 150px" @change="loadClauses">
            <el-option v-for="t in distressTypes" :key="t" :label="t" :value="t" />
          </el-select>
          <span class="muted">共 {{ filteredClauses.length }} 条</span>
        </div>
        <el-table :data="filteredClauses" size="small">
          <el-table-column prop="doc_code" label="规范" width="150" />
          <el-table-column prop="clause_no" label="条文号" width="100" />
          <el-table-column prop="title" label="标题" width="180" show-overflow-tooltip />
          <el-table-column prop="content" label="内容" min-width="320" show-overflow-tooltip />
          <el-table-column prop="distress_types" label="适用病害" width="160" show-overflow-tooltip />
          <el-table-column prop="effective_date" label="生效日期" width="110" />
        </el-table>
      </el-tab-pane>

      <el-tab-pane label="评估报告" name="eval">
        <div v-if="evalReport?.available === false" class="empty">
          {{ evalReport.note || '尚未生成评估报告，请运行 scripts/rag_eval.py' }}
        </div>
        <template v-else-if="evalReport">
          <div class="eval-meta muted">
            生成时间 {{ evalReport.generated_at }} · top_k={{ evalReport.top_k }}
          </div>
          <div class="grid grid-4" style="margin: 12px 0 18px">
            <div class="card kpi success">
              <div class="accent"></div>
              <div class="label">检索命中率</div>
              <div class="value">{{ pct(evalReport.metrics?.hit_rate) }}<span class="unit">%</span></div>
              <div class="hint">有答案问题命中目标条文</div>
            </div>
            <div class="card kpi">
              <div class="accent"></div>
              <div class="label">有依据回答率</div>
              <div class="value">{{ pct(evalReport.metrics?.supported_rate) }}<span class="unit">%</span></div>
              <div class="hint">回答含有效引用</div>
            </div>
            <div class="card kpi warning">
              <div class="accent"></div>
              <div class="label">资料外拒答率</div>
              <div class="value">{{ pct(evalReport.metrics?.refuse_rate) }}<span class="unit">%</span></div>
              <div class="hint">超纲问题正确拒答</div>
            </div>
            <div class="card kpi">
              <div class="accent"></div>
              <div class="label">题量</div>
              <div class="value">{{ evalReport.metrics?.total ?? 0 }}<span class="unit">题</span></div>
              <div class="hint">可直接回答 {{ evalReport.metrics?.answerable ?? 0 }} · 超纲 {{ evalReport.metrics?.out_of_scope ?? 0 }}</div>
            </div>
          </div>
          <el-table :data="evalReport.rows" size="small">
            <el-table-column prop="question" label="问题" min-width="240" show-overflow-tooltip />
            <el-table-column prop="type" label="类型" width="110" />
            <el-table-column prop="expected" label="期望依据" width="150" show-overflow-tooltip />
            <el-table-column prop="top1" label="Top1" width="200" show-overflow-tooltip />
            <el-table-column label="命中@K" width="82">
              <template #default="{ row }">
                <StatusDot v-if="row.hit_at_k != null" :ok="row.hit_at_k" />
                <span v-else class="muted">—</span>
              </template>
            </el-table-column>
            <el-table-column label="处理" width="110">
              <template #default="{ row }">
                <el-tag v-if="row.type === 'out_of_scope'" :type="row.ok ? 'success' : 'danger'" size="small">
                  {{ row.ok ? '正确拒答' : '误答' }}
                </el-tag>
                <span v-else class="muted">{{ row.mode }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="citations" label="引用" min-width="160" show-overflow-tooltip />
            <el-table-column label="判定" width="80">
              <template #default="{ row }"><StatusDot :ok="row.ok" /></template>
            </el-table-column>
          </el-table>
        </template>
        <div v-else class="empty">评估报告加载中或暂不可用。</div>
      </el-tab-pane>
    </el-tabs>

    <el-drawer v-model="chunkDrawer" size="640px" :title="chunkFile?.filename || '分块详情'">
      <div v-if="chunkFile" class="chunk-meta">
        <div><label>资料编号</label><b class="mono">{{ chunkFile.file_no }}</b></div>
        <div><label>文档编号</label><b>{{ chunkFile.doc_code || '—' }}</b></div>
        <div><label>分块数</label><b>{{ chunkData.total }}</b></div>
        <div><label>字符数</label><b>{{ chunkFile.char_count }}</b></div>
      </div>
      <div v-for="chunk in chunkData.list" :key="chunk.chunk_no" class="chunk">
        <div class="chunk-head">
          <span class="mono">#{{ chunk.chunk_index }} · {{ chunk.chunk_no }}</span>
          <span class="muted">
            字符 {{ chunk.char_start }}–{{ chunk.char_end }} · 向量 {{ chunk.embedding_dim }} 维 · tokens {{ chunk.tokens_count }}
          </span>
        </div>
        <div class="hit-content">{{ chunk.content }}</div>
      </div>
      <div class="pager">
        <el-pagination v-model:current-page="chunkPage" :page-size="chunkPageSize" :total="chunkData.total" layout="total, prev, pager, next" small @current-change="loadChunks" />
      </div>
    </el-drawer>
  </div>
</template>

<script setup>
import { computed, h, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { MagicStick, Connection, Refresh, Search, Upload } from '@element-plus/icons-vue'
import PageHead from '../components/PageHead.vue'
import { knowledgeApi } from '../api'
import { useAuthStore } from '../stores/auth'

const StatusDot = (props) =>
  h('span', { class: props.ok ? 'dot ok' : 'dot bad' }, props.ok ? '✓' : '✕')

const auth = useAuthStore()
const canWrite = computed(() => ['technician', 'approver', 'admin'].includes(auth.role))

const tab = ref('search')
const loading = ref(false)
const stats = reactive({})
const ragHealth = ref(null)
const checkingModel = ref(false)
const distressTypes = ['裂缝类', '坑槽', '车辙', '松散', '沉陷', '泛油', '修补不良', '其他']
const sampleQueries = [
  '沥青路面坑槽修补有哪些要求？',
  '路面裂缝如何评定与处理？',
  'PCI 指标如何计算与分级？'
]

const searchForm = reactive({ query: '沥青路面坑槽修补有哪些要求？', top_k: 5, distress_type: '', bm25_weight: 0.55 })
const searching = ref(false)
const searchResult = ref(null)

const askForm = reactive({ question: '沥青路面坑槽修补有哪些要求？' })
const asking = ref(false)
const askResult = ref(null)
const expandedCites = ref({})

function toggleCite(index) {
  expandedCites.value = { ...expandedCites.value, [index]: !expandedCites.value[index] }
}

const files = ref([])
const fileTotal = ref(0)
const filePage = ref(1)
const filePageSize = 20
const fileMeta = reactive({ max_mb: 20, chunk_size: 400, chunk_overlap: 80 })
const uploadForm = reactive({ file: null, doc_code: '' })
const uploading = ref(false)

const chunkDrawer = ref(false)
const chunkFile = ref(null)
const chunkData = reactive({ total: 0, list: [] })
const chunkPage = ref(1)
const chunkPageSize = 10

const clauses = ref([])
const clauseFilter = ref('')
const clauseDistress = ref('')
const evalReport = ref(null)

const filteredClauses = computed(() => {
  const key = clauseFilter.value.trim().toLowerCase()
  if (!key) return clauses.value
  return clauses.value.filter((row) =>
    [row.doc_code, row.clause_no, row.title, row.content].some((v) => (v || '').toLowerCase().includes(key))
  )
})

function formatSize(bytes) {
  if (!bytes) return '—'
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(2)} MB`
}

function scoreType(score) {
  if (score >= 0.75) return 'success'
  if (score >= 0.5) return 'warning'
  return 'danger'
}

function pct(value) {
  return value == null ? '—' : (value * 100).toFixed(1)
}

function applyQuery(q) {
  searchForm.query = q
  doSearch()
}

async function doSearch() {
  if (!searchForm.query.trim()) return ElMessage.warning('请输入检索内容')
  searching.value = true
  try {
    searchResult.value = await knowledgeApi.search({
      query: searchForm.query.trim(),
      top_k: searchForm.top_k,
      distress_type: searchForm.distress_type || undefined,
      bm25_weight: searchForm.bm25_weight
    })
  } finally {
    searching.value = false
  }
}

async function doAsk() {
  if (!askForm.question.trim()) return ElMessage.warning('请输入问题')
  asking.value = true
  expandedCites.value = {}
  try {
    askResult.value = await knowledgeApi.ask({ question: askForm.question.trim(), top_k: 5 })
  } finally {
    asking.value = false
  }
}

function onFileChange(file) {
  uploadForm.file = file.raw
}

async function submitUpload() {
  if (!uploadForm.file) return
  const form = new FormData()
  form.append('file', uploadForm.file)
  if (uploadForm.doc_code) form.append('doc_code', uploadForm.doc_code)
  uploading.value = true
  try {
    const data = await knowledgeApi.upload(form)
    ElMessage.success(`已入库 ${data.file.filename}，生成 ${data.file.chunk_count} 个分块`)
    uploadForm.file = null
    uploadForm.doc_code = ''
    await Promise.all([loadFiles(), loadStats(), loadClauses()])
  } finally {
    uploading.value = false
  }
}

async function loadStats() {
  Object.assign(stats, await knowledgeApi.stats())
}

async function loadFiles() {
  const data = await knowledgeApi.files({ page: filePage.value, page_size: filePageSize })
  files.value = data.list || []
  fileTotal.value = data.total || 0
  fileMeta.max_mb = data.max_mb
  fileMeta.chunk_size = data.chunk_size
  fileMeta.chunk_overlap = data.chunk_overlap
}

async function openChunks(row) {
  chunkFile.value = row
  chunkPage.value = 1
  chunkDrawer.value = true
  await loadChunks()
}

async function loadChunks() {
  const data = await knowledgeApi.chunks(chunkFile.value.file_no, { page: chunkPage.value, page_size: chunkPageSize })
  chunkData.total = data.total
  chunkData.list = data.list || []
}

async function reindex(row) {
  const data = await knowledgeApi.reindex(row.file_no)
  ElMessage.success(`已重建索引：${data.filename} · ${data.chunk_count} 块`)
  await Promise.all([loadFiles(), loadStats()])
}

async function remove(row) {
  await ElMessageBox.confirm(`确认删除 ${row.filename}？其分块与向量将同步移除。`, '删除资料', { type: 'warning' })
  await knowledgeApi.remove(row.file_no)
  ElMessage.success('资料已删除，索引已同步清理')
  await Promise.all([loadFiles(), loadStats()])
}

async function updateFileRow(row, uploadFile) {
  const raw = uploadFile?.raw
  if (!raw) return
  await ElMessageBox.confirm(
    `用《${raw.name}》覆盖 ${row.file_no}《${row.filename}》并重建索引？旧分块会被删除，新检索不再返回旧内容。`,
    '更新资料',
    { type: 'warning' }
  )
  const form = new FormData()
  form.append('file', raw)
  if (row.doc_code) form.append('doc_code', row.doc_code)
  const data = await knowledgeApi.update(row.file_no, form)
  ElMessage.success(`已更新：${data.old_chunks} 块 → ${data.new_chunks} 块，索引已同步`)
  await Promise.all([loadFiles(), loadStats(), loadClauses()])
}

async function loadClauses() {
  clauses.value = await knowledgeApi.clauses({ distress_type: clauseDistress.value || undefined })
}

async function loadEval() {
  const data = await knowledgeApi.evalReport()
  evalReport.value = data.available ? data : { available: false, note: data.note }
}

async function loadAll() {
  loading.value = true
  try {
    await Promise.all([loadStats(), loadFiles(), loadClauses(), loadEval()])
  } finally {
    loading.value = false
  }
}

async function checkRagModel() {
  checkingModel.value = true
  try {
    ragHealth.value = await knowledgeApi.modelHealth(true)
    ElMessage.success(`RAG 链路自检：${ragHealth.value.status}`)
  } finally {
    checkingModel.value = false
  }
}

onMounted(async () => {
  await loadAll()
  // 首次进入只做探活（不做补全），状态标签即可用
  try {
    ragHealth.value = await knowledgeApi.modelHealth(false)
  } catch {
    ragHealth.value = null
  }
})
</script>

<style scoped>
.kb-tabs { margin-top: 16px; border-radius: var(--radius); overflow: hidden; box-shadow: var(--shadow); }
.inline-upload { display: inline-block; margin: 0 8px; vertical-align: middle; }
.example-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 14px; }
.search-meta { display: flex; gap: 18px; font-size: 12px; color: var(--muted); background: #f8fafc; border: 1px solid var(--line); border-radius: 8px; padding: 8px 12px; margin-bottom: 12px; }
.hit-list { display: flex; flex-direction: column; gap: 10px; }
.hit { border: 1px solid var(--line); border-radius: 10px; padding: 12px 14px; background: #fff; }
.hit-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; margin-bottom: 8px; }
.hit-head b { color: var(--navy); font-size: 13px; }
.clause { margin-left: 8px; color: var(--brand); }
.page-no { margin-left: 10px; font-size: 11px; }
.score-box { text-align: right; }
.score-sub { font-size: 11px; margin-top: 4px; }
.hit-content { font-size: 13px; line-height: 1.75; color: #334155; white-space: pre-wrap; }
.cite-full { margin-top: 8px; padding: 10px 12px; background: #f8fafc; border-left: 3px solid var(--brand); border-radius: 6px; font-size: 13px; line-height: 1.8; color: #334155; white-space: pre-wrap; }
.ask-wrap { max-width: 960px; }
.answer-card { margin-top: 16px; border: 1px solid #bbf7d0; background: #f0fdf4; border-radius: 12px; padding: 16px 18px; }
.answer-card.refused { border-color: #fde68a; background: #fffbeb; }
.answer-head { display: flex; align-items: center; gap: 8px; margin-bottom: 10px; }
.answer-title { font-weight: 600; color: var(--navy); }
.answer-text { margin: 0; font-size: 14px; line-height: 1.85; color: #1f2a37; white-space: pre-wrap; }
.planner-note { margin-top: 10px; font-size: 12px; color: var(--muted); }
.citation-title { margin: 16px 0 8px; font-size: 12px; font-weight: 600; color: #64748b; border-left: 3px solid var(--brand); padding-left: 8px; }
.citation { background: #fff; border: 1px solid var(--line); border-radius: 8px; padding: 10px 12px; margin-bottom: 8px; }
.cite-head { display: flex; align-items: center; gap: 10px; margin-bottom: 6px; font-size: 12px; }
.pager { display: flex; justify-content: flex-end; padding-top: 12px; }
.eval-meta { font-size: 12px; }
.chunk-meta { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; background: #f8fafc; border: 1px solid var(--line); border-radius: 10px; padding: 12px 14px; margin-bottom: 14px; }
.chunk-meta label { display: block; font-size: 11px; color: #94a3b8; margin-bottom: 4px; }
.chunk-meta b { font-size: 13px; color: var(--navy); }
.chunk { border: 1px solid var(--line); border-radius: 10px; padding: 12px 14px; margin-bottom: 10px; }
.chunk-head { display: flex; justify-content: space-between; gap: 12px; margin-bottom: 8px; font-size: 12px; }
.dot { display: inline-flex; width: 20px; height: 20px; border-radius: 50%; align-items: center; justify-content: center; font-size: 12px; color: #fff; }
.dot.ok { background: var(--success); }
.dot.bad { background: var(--danger); }
.health { display: flex; align-items: center; gap: 10px; margin-bottom: 14px; padding: 10px 14px; border-radius: 10px; border: 1px solid var(--line); font-size: 12px; }
.health.ok { background: #f0fdf4; border-color: #bbf7d0; }
.health.warn { background: #fffbeb; border-color: #fde68a; }
.health-text { flex: 1; color: #475467; }
</style>
