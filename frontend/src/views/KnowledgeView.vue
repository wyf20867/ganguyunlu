<template>
  <div class="docs-page" v-loading="loading">
    <!-- 页头 -->
    <div class="page-head">
      <div>
        <div class="page-head-label">知识库管理</div>
        <div class="page-head-title">文档列表</div>
        <div class="page-head-sub">查看已导入资料及其检索分块，管理你的知识库内容。</div>
      </div>
      <el-button v-if="canWrite" type="primary" :icon="Upload" @click="importDialog = true">导入文档</el-button>
    </div>

    <!-- 已入库文档卡片：固定高度，表格内部滚动 -->
    <el-card shadow="never" class="doc-card">
      <template #header>
        <div class="list-head">
          <span class="list-title">知识库内容</span>
          <div class="source-switch">
            <button type="button" class="source-tab" :class="{ active: source === 'files' }" @click="source = 'files'">
              已上传资料 <b>{{ stats.files ?? files.length }}</b>
            </button>
            <button type="button" class="source-tab" :class="{ active: source === 'builtin' }" @click="source = 'builtin'">
              内置规范 <b>{{ stats.docs ?? builtinDocs.length }}</b>
            </button>
          </div>
          <el-tag size="small" effect="plain" type="info">{{ stats.clauses ?? 0 }} 条内置条文</el-tag>
          <el-button size="small" text :icon="Refresh" :loading="loading" class="list-refresh" @click="loadAll">刷新</el-button>
        </div>
      </template>

      <el-alert
        v-if="!canWrite"
        title="当前角色仅可查看与预览；导入 / 重建索引 / 删除仅管理员可操作。"
        type="info"
        :closable="false"
        style="margin-bottom: 12px"
      />

      <div v-if="source === 'files'" class="table-wrap">
        <el-table :data="files" size="default" height="100%" empty-text="暂无已入库文档，点击右上角「导入文档」开始">
          <el-table-column label="文档" min-width="280">
            <template #default="{ row }">
              <div class="doc-cell">
                <span class="doc-ico"><el-icon><Document /></el-icon></span>
                <div class="doc-meta">
                  <div class="doc-name" :title="row.filename">{{ row.filename }}</div>
                  <div class="muted doc-type">{{ (row.file_type || '').toLowerCase() }}</div>
                </div>
              </div>
            </template>
          </el-table-column>
          <el-table-column prop="chunk_count" label="文本片段" width="100" align="center" />
          <el-table-column label="处理状态" width="120" align="center">
            <template #default="{ row }">
              <el-tag v-if="row.status === 1" size="small" type="success" effect="light">可用于问答</el-tag>
              <el-tag v-else size="small" type="danger" effect="light">处理失败</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="原文字数" width="110" align="center">
            <template #default="{ row }">{{ formatChars(row.char_count) }}</template>
          </el-table-column>
          <el-table-column prop="created_at" label="添加时间" width="164">
            <template #default="{ row }">
              <span class="time-cell">{{ formatTime(row.created_at) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="220" align="right" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" size="small" @click="openPreview(row)">预览</el-button>
              <el-button v-if="canWrite" link type="primary" size="small" :loading="reindexing === row.file_no" @click="reindex(row)">重建索引</el-button>
              <el-button v-if="canWrite" link type="danger" size="small" @click="remove(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>
      <div v-if="source === 'files'" class="pager">
        <el-pagination
          v-model:current-page="filePage"
          :page-size="filePageSize"
          :total="fileTotal"
          layout="total, prev, pager, next"
          small
          @current-change="loadFiles"
        />
      </div>

      <!-- 内置规范：按规范编号分组，展开可见其下全部条文（只读，不属于上传件） -->
      <div v-else class="table-wrap">
        <el-table ref="builtinTableRef" :data="builtinDocs" size="default" height="100%" row-key="doc_code"
          empty-text="暂无内置规范条文">
          <el-table-column type="expand" width="44">
            <template #default="{ row }">
              <div class="clause-list">
                <div v-for="clause in row.clauses" :key="clause.id" class="clause-row">
                  <span class="clause-no">{{ clause.clause_no }}</span>
                  <span class="clause-title">{{ clause.title }}</span>
                  <span class="clause-body">{{ clause.content }}</span>
                </div>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="内置规范" min-width="280">
            <template #default="{ row }">
              <div class="doc-cell">
                <span class="doc-ico"><el-icon><Reading /></el-icon></span>
                <div class="doc-meta">
                  <div class="doc-name" :title="row.name">{{ row.name }}</div>
                  <div class="muted doc-type mono">{{ row.doc_code }}</div>
                </div>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="条文数" width="100" align="center">
            <template #default="{ row }"><span class="count-cell">{{ row.clauses.length }}</span></template>
          </el-table-column>
          <el-table-column label="适用病害" min-width="180">
            <template #default="{ row }">
              <el-tag v-for="type in row.distressTypes" :key="type" size="small" effect="plain" class="type-tag">
                {{ type }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="实施日期" width="130" align="center">
            <template #default="{ row }"><span class="time-cell">{{ row.effectiveDate || '—' }}</span></template>
          </el-table-column>
          <el-table-column label="版本" width="80" align="center" prop="version" />
          <el-table-column label="操作" width="110" align="right" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" size="small" @click="toggleBuiltin(row)">展开条文</el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>
      <div v-if="source === 'builtin'" class="builtin-tip muted">
        共 {{ builtinDocs.length }} 部内置规范 / {{ stats.clauses ?? 0 }} 条条文。内置条文随代码分发、由初始化脚本写入，不占用上传配额，仅管理员可导入新资料。
      </div>
    </el-card>

    <!-- 导入文档：独立弹窗（批量拖拽，单文件 ≤ 20MB） -->
    <el-dialog v-model="importDialog" title="导入文档" width="640px" :close-on-click-modal="false" @closed="resetImport">
      <div
        class="drop-zone"
        :class="{ dragging }"
        @dragover.prevent="dragging = true"
        @dragleave.prevent="dragging = false"
        @drop.prevent="onDrop"
        @click="fileInput?.click()"
      >
        <el-icon :size="34" class="drop-ico"><UploadFilled /></el-icon>
        <div class="drop-title">将文件拖拽到此处，或 <em>点击选择文件</em></div>
        <div class="muted drop-tip">
          支持 {{ supportedTypes.join(' / ') }}，可批量添加；单文件不超过 {{ maxMb }}MB
        </div>
        <input
          ref="fileInput"
          type="file"
          multiple
          :accept="supportedTypes.join(',')"
          style="display: none"
          @change="(e) => addFiles(Array.from(e.target.files || []))"
        />
      </div>

      <!-- 待上传文件列表 -->
      <div v-if="uploadQueue.length" class="upload-list">
        <div v-for="(item, i) in uploadQueue" :key="item.key" class="upload-item">
          <div class="upload-row">
            <el-icon class="upload-ico"><Document /></el-icon>
            <span class="upload-name" :title="item.name">{{ item.name }}</span>
            <span class="upload-size muted">{{ formatSize(item.size) }}</span>
            <el-tag v-if="item.status === 'pending'" size="small" effect="plain" type="info">待上传</el-tag>
            <el-tag v-else-if="item.status === 'uploading'" size="small" effect="plain">上传中…</el-tag>
            <el-tag v-else-if="item.status === 'done'" size="small" type="success" effect="light">{{ item.chunks }} 分块</el-tag>
            <el-tag v-else-if="item.status === 'error'" size="small" type="danger" effect="light" :title="item.message">失败</el-tag>
            <el-icon v-if="item.status === 'pending'" class="upload-remove" @click="removeQueueItem(i)"><Close /></el-icon>
          </div>
          <div v-if="item.status === 'error'" class="upload-error">{{ item.message }}</div>
        </div>

        <div class="upload-footer">
          <span class="muted">{{ queueSummary }}</span>
          <span class="upload-btns">
            <el-button size="small" :disabled="importing" @click="uploadQueue = []">清空</el-button>
            <el-button type="primary" size="small" :loading="importing" :disabled="!pendingCount" @click="startImport">
              {{ importing ? '导入中…' : `开始导入（${pendingCount}）` }}
            </el-button>
          </span>
        </div>
      </div>

      <div class="muted import-note">
        同一文件重复上传会被拦截；导入完成后文档自动分块并建立索引，即可用于智能问答。
      </div>
    </el-dialog>

    <!-- 分块预览抽屉 -->
    <el-drawer v-model="previewDrawer" size="640px" :title="previewFile?.filename || '分块详情'">
      <div v-if="previewFile" class="chunk-meta">
        <div><label>文档编号</label><b class="mono">{{ previewFile.file_no }}</b></div>
        <div><label>分块数</label><b>{{ previewData.total }}</b></div>
        <div><label>字符数</label><b>{{ previewFile.char_count }}</b></div>
        <div><label>向量维度</label><b>{{ previewData.list?.[0]?.embedding_dim ?? '—' }}</b></div>
      </div>
      <div v-for="chunk in previewData.list" :key="chunk.chunk_no" class="chunk">
        <div class="chunk-head">
          <span class="mono">#{{ chunk.chunk_index }} · {{ chunk.chunk_no }}</span>
          <span class="muted">字符 {{ chunk.char_start }}–{{ chunk.char_end }}</span>
        </div>
        <div class="chunk-content">{{ chunk.content }}</div>
      </div>
      <div class="pager">
        <el-pagination
          v-model:current-page="previewPage"
          :page-size="previewPageSize"
          :total="previewData.total"
          layout="total, prev, pager, next"
          small
          @current-change="loadPreview"
        />
      </div>
    </el-drawer>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Document, Reading, Refresh, Upload, UploadFilled, Close } from '@element-plus/icons-vue'
import { knowledgeApi } from '../api'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const canWrite = computed(() => auth.role === 'admin')

const loading = ref(false)
// 上传资料与内置规范分属两张表：过去只渲染上传件，20 条内置条文统计在标签里却无处可看
const source = ref('files')
const files = ref([])
const fileTotal = ref(0)
const filePage = ref(1)
const filePageSize = 20
const stats = ref({})
const builtinClauses = ref([])
const builtinTableRef = ref(null)

// 规范编号 → 中文名：仅用于展示，新增规范时回退显示编号
const BUILTIN_NAMES = {
  'JTG 5120-2021': '公路桥涵养护规范',
  'JTG 5142-2019': '公路沥青路面养护技术规范',
  'JTG 5150-2020': '公路路基养护技术规范',
  'JTG 5210-2018': '公路技术状况评定标准'
}

// 内置条文按规范编号聚合成"部"，展开后仍是逐条原文
const builtinDocs = computed(() => {
  const grouped = new Map()
  for (const clause of builtinClauses.value) {
    let doc = grouped.get(clause.doc_code)
    if (!doc) {
      doc = {
        doc_code: clause.doc_code,
        name: BUILTIN_NAMES[clause.doc_code] || clause.doc_code,
        clauses: [],
        distressTypes: [],
        effectiveDate: '',
        version: ''
      }
      grouped.set(clause.doc_code, doc)
    }
    doc.clauses.push(clause)
    for (const type of String(clause.distress_types || '').split(',').map((t) => t.trim()).filter(Boolean)) {
      if (!doc.distressTypes.includes(type)) doc.distressTypes.push(type)
    }
    if (!doc.effectiveDate && clause.effective_date) doc.effectiveDate = clause.effective_date
    if (!doc.version && clause.version) doc.version = clause.version
  }
  return [...grouped.values()].sort((a, b) => a.doc_code.localeCompare(b.doc_code))
})

function toggleBuiltin(row) {
  builtinTableRef.value?.toggleRowExpansion(row)
}
const maxMb = ref(20)
const supportedTypes = ref(['.txt', '.md', '.pdf', '.docx'])

function formatSize(bytes) {
  if (!bytes) return '—'
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(2)} MB`
}

function formatChars(n) {
  if (n == null) return '—'
  return n >= 10000 ? `${(n / 10000).toFixed(1)} 万` : String(n)
}

// ISO 时间统一显示为「YYYY-MM-DD HH:mm:ss」，去掉 T 与微秒，避免表格内折行
function formatTime(value) {
  if (!value) return '—'
  const text = String(value).replace('T', ' ')
  return text.length > 19 ? text.slice(0, 19) : text
}

async function loadFiles() {
  const data = await knowledgeApi.files({ page: filePage.value, page_size: filePageSize })
  files.value = data.list || []
  fileTotal.value = data.total || 0
  maxMb.value = data.max_mb || 20
  supportedTypes.value = (data.supported_types || ['txt', 'md', 'pdf', 'docx']).map((t) =>
    t.startsWith('.') ? t : `.${t}`
  )
}

async function loadStats() {
  try {
    stats.value = await knowledgeApi.stats()
  } catch {
    stats.value = {}
  }
}

async function loadBuiltin() {
  try {
    const data = await knowledgeApi.clauses()
    builtinClauses.value = Array.isArray(data) ? data : []
  } catch {
    builtinClauses.value = []
  }
}

async function loadAll() {
  loading.value = true
  try {
    await Promise.all([loadFiles(), loadStats(), loadBuiltin()])
  } finally {
    loading.value = false
  }
}

// ---------- 导入文档 ----------
const importDialog = ref(false)
const dragging = ref(false)
const fileInput = ref(null)
const uploadQueue = ref([])
const importing = ref(false)
let queueSeq = 0

const pendingCount = computed(() => uploadQueue.value.filter((i) => i.status === 'pending').length)
const queueSummary = computed(() => {
  const total = uploadQueue.value.length
  const done = uploadQueue.value.filter((i) => i.status === 'done').length
  const failed = uploadQueue.value.filter((i) => i.status === 'error').length
  return `共 ${total} 个文件 · 成功 ${done}${failed ? ` · 失败 ${failed}` : ''}`
})

function resetImport() {
  uploadQueue.value = []
  importing.value = false
  dragging.value = false
}

function addFiles(list) {
  for (const file of list) {
    const ext = `.${(file.name.split('.').pop() || '').toLowerCase()}`
    if (!supportedTypes.value.includes(ext)) {
      ElMessage.warning(`不支持的文件类型：${file.name}（仅支持 ${supportedTypes.value.join(' / ')}）`)
      continue
    }
    if (file.size > maxMb.value * 1024 * 1024) {
      ElMessage.warning(`「${file.name}」超过 ${maxMb.value}MB 限制，已跳过`)
      continue
    }
    uploadQueue.value.push({
      key: `f${++queueSeq}`,
      name: file.name,
      size: file.size,
      raw: file,
      status: 'pending',
      chunks: 0,
      message: '',
    })
  }
}

function onDrop(e) {
  dragging.value = false
  addFiles(Array.from(e.dataTransfer?.files || []))
}

function removeQueueItem(index) {
  uploadQueue.value.splice(index, 1)
}

async function startImport() {
  importing.value = true
  try {
    for (const item of uploadQueue.value) {
      if (item.status !== 'pending') continue
      item.status = 'uploading'
      try {
        const form = new FormData()
        form.append('file', item.raw)
        const data = await knowledgeApi.upload(form)
        item.status = 'done'
        item.chunks = data.file?.chunk_count ?? 0
      } catch (err) {
        item.status = 'error'
        item.message = err?.message || '上传失败'
      }
    }
    const ok = uploadQueue.value.filter((i) => i.status === 'done').length
    const failed = uploadQueue.value.filter((i) => i.status === 'error').length
    if (ok) ElMessage.success(`导入完成：成功 ${ok} 个${failed ? `，失败 ${failed} 个` : ''}`)
    await loadAll()
  } finally {
    importing.value = false
  }
}

// ---------- 预览 / 重建 / 删除 ----------
const previewDrawer = ref(false)
const previewFile = ref(null)
const previewData = ref({ total: 0, list: [] })
const previewPage = ref(1)
const previewPageSize = 10
const reindexing = ref(null)

async function openPreview(row) {
  previewFile.value = row
  previewPage.value = 1
  previewDrawer.value = true
  await loadPreview()
}

async function loadPreview() {
  const data = await knowledgeApi.chunks(previewFile.value.file_no, {
    page: previewPage.value,
    page_size: previewPageSize,
  })
  previewData.value = { total: data.total, list: data.list || [] }
}

async function reindex(row) {
  reindexing.value = row.file_no
  try {
    const data = await knowledgeApi.reindex(row.file_no)
    ElMessage.success(`已重建索引：${data.filename} · ${data.chunk_count} 块`)
    await loadFiles()
  } finally {
    reindexing.value = null
  }
}

async function remove(row) {
  await ElMessageBox.confirm(`确认删除 ${row.filename}？其分块与向量将同步移除。`, '删除文档', { type: 'warning' })
  await knowledgeApi.remove(row.file_no)
  ElMessage.success('文档已删除，索引已同步清理')
  await loadAll()
}

onMounted(loadAll)
</script>

<style scoped>
.docs-page {
  max-width: 1200px;
  margin: 0 auto;
  /* 固定整屏高度：页头与分页不动，仅表格区域内部滚动 */
  height: calc(100vh - 108px);
  min-height: 460px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.page-head { flex: none; }
.doc-card { flex: 1; min-height: 0; display: flex; flex-direction: column; }
.doc-card :deep(.el-card__body) {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}
.table-wrap { flex: 1; min-height: 0; position: relative; }
/* 表格在固定高度容器内滚动：底部渐隐遮罩提示还有更多行，避免出现"半行被硬切"的观感 */
.table-wrap::after {
  content: "";
  position: absolute;
  left: 0;
  right: 8px;
  bottom: 0;
  height: 18px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0), rgba(255, 255, 255, 0.9));
  pointer-events: none;
  z-index: 3;
}
/* 表格内部滚动时固定表头、滚动条细化 */
.table-wrap :deep(.el-table) { height: 100%; }
.table-wrap :deep(.el-scrollbar__bar.is-vertical) { width: 7px; }
.table-wrap :deep(.el-table__body-wrapper) { overscroll-behavior: contain; }
.list-head { display: flex; align-items: center; gap: 10px; }
.time-cell {
  font-size: 12.5px;
  color: var(--text-2);
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}
.list-title { font-size: 15px; font-weight: 600; }
.list-refresh { margin-left: auto; }

.doc-cell { display: flex; align-items: center; gap: 10px; }
.doc-ico {
  width: 34px;
  height: 34px;
  border-radius: 8px;
  background: #e9f1f8;
  color: #27587f;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
}
.doc-meta { min-width: 0; }
.doc-name {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--zk-text);
  max-width: 320px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.doc-type { font-size: 11.5px; }

.pager { flex: none; display: flex; justify-content: flex-end; padding-top: 12px; }

/* 导入弹窗 */
.drop-zone {
  border: 1.5px dashed #c4ccd8;
  border-radius: 12px;
  background: #fafbfd;
  padding: 32px 20px;
  text-align: center;
  cursor: pointer;
  transition: border-color 0.2s, background 0.2s;
}
.drop-zone:hover, .drop-zone.dragging { border-color: var(--zk-primary); background: #f0f7ff; }
.drop-ico { color: #7fa6c6; }
.drop-title { font-size: 14px; color: var(--zk-text); margin-top: 8px; }
.drop-title em { font-style: normal; color: var(--zk-primary); }
.drop-tip { font-size: 12px; margin-top: 6px; }

.upload-list { margin-top: 14px; border: 1px solid var(--zk-border); border-radius: 10px; padding: 6px 12px; max-height: 300px; overflow-y: auto; }
.upload-item { padding: 8px 0; border-bottom: 1px solid #f3f4f6; }
.upload-item:last-of-type { border-bottom: none; }
.upload-row { display: flex; align-items: center; gap: 8px; }
.upload-ico { color: #7fa6c6; }
.upload-name { flex: 1; min-width: 0; font-size: 13px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.upload-size { font-size: 11.5px; flex: none; }
.upload-remove { color: #b7bdc9; cursor: pointer; }
.upload-remove:hover { color: #ef4444; }
.upload-error { font-size: 11.5px; color: #c0392b; margin-top: 4px; padding-left: 24px; }
.upload-footer { display: flex; align-items: center; justify-content: space-between; padding: 10px 0 6px; font-size: 12px; }
.upload-btns { display: flex; gap: 8px; }
.import-note { margin-top: 12px; font-size: 12px; line-height: 1.6; }

/* 预览抽屉 */
.chunk-meta {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 12px;
  background: #f8fafc;
  border: 1px solid var(--zk-border);
  border-radius: 10px;
  padding: 12px 14px;
  margin-bottom: 14px;
}
.chunk-meta label { display: block; font-size: 11px; color: #94a3b8; margin-bottom: 4px; }
.chunk-meta b { font-size: 13px; color: var(--zk-text); }
.chunk { border: 1px solid var(--zk-border); border-radius: 10px; padding: 12px 14px; margin-bottom: 10px; }
.chunk-head { display: flex; justify-content: space-between; gap: 12px; margin-bottom: 8px; font-size: 12px; }
.chunk-content { font-size: 13px; line-height: 1.75; color: #334155; white-space: pre-wrap; }

/* 资料来源切换：上传件与内置规范分表展示，避免"统计有 20、列表只有 1"的错觉 */
.source-switch {
  display: inline-flex;
  padding: 3px;
  gap: 2px;
  border: 1px solid var(--zk-border);
  border-radius: 9px;
  background: #f7f9fc;
}
.source-tab {
  border: 0;
  background: transparent;
  padding: 5px 12px;
  border-radius: 7px;
  font-size: 12.5px;
  color: #64748b;
  cursor: pointer;
  transition: background-color .18s, color .18s, box-shadow .18s;
}
.source-tab b {
  margin-left: 3px;
  font-weight: 600;
  color: inherit;
}
.source-tab:hover { color: #27587f; }
.source-tab.active {
  background: #fff;
  color: #27587f;
  font-weight: 600;
  box-shadow: 0 1px 3px rgba(15, 40, 70, .1);
}
.count-cell { font-weight: 600; color: #27587f; font-variant-numeric: tabular-nums; }
.type-tag { margin: 2px 4px 2px 0; }
.mono { font-family: ui-monospace, SFMono-Regular, Consolas, monospace; }

/* 内置条文展开区 */
.clause-list {
  padding: 4px 40px 12px;
  background: #fafcff;
  max-height: 320px;
  overflow-y: auto;
}
.clause-row {
  display: grid;
  grid-template-columns: 62px minmax(140px, 210px) 1fr;
  gap: 12px;
  align-items: start;
  padding: 9px 0;
  border-bottom: 1px solid #eef2f7;
  font-size: 12.5px;
}
.clause-row:last-child { border-bottom: 0; }
.clause-no { font-family: ui-monospace, SFMono-Regular, Consolas, monospace; color: #27587f; }
.clause-title { font-weight: 600; color: #334155; }
.clause-body { color: #526175; line-height: 1.7; }
.builtin-tip { flex: none; font-size: 11.5px; padding-top: 10px; }
</style>
