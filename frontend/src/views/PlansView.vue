<template>
  <div class="page" v-loading="loading">
    <PageHead title="养护建议与审核发布" sub="建议由病害与 PCI 自动起草，股长逐条审核；未审核不发布，系统不提供批量自动发布开关。">
      <el-button v-if="canGenerate" type="primary" :icon="MagicStick" @click="openGenerate">生成养护建议</el-button>
      <el-button :icon="Refresh" @click="load">刷新</el-button>
    </PageHead>

    <div class="grid grid-4">
      <div class="card kpi">
        <div class="accent"></div>
        <div class="label">筛选结果</div>
        <div class="value">{{ total }}<span class="unit">条</span></div>
        <div class="hint">{{ filters.month || '全部月份' }} · {{ filters.route_code || '全部路线' }}</div>
      </div>
      <div class="card kpi warning">
        <div class="accent"></div>
        <div class="label">待审核</div>
        <div class="value">{{ statusCount[0] }}</div>
        <div class="hint">审核通过后才可生成工单</div>
      </div>
      <div class="card kpi success">
        <div class="accent"></div>
        <div class="label">已发布</div>
        <div class="value">{{ statusCount[1] }}</div>
        <div class="hint">已写入审核留痕</div>
      </div>
      <div class="card kpi danger">
        <div class="accent"></div>
        <div class="label">已退回</div>
        <div class="value">{{ statusCount[2] }}</div>
        <div class="hint">退回后不进入派工</div>
      </div>
    </div>

    <div class="card card-pad" style="margin-top: 16px">
      <div class="toolbar">
        <el-date-picker v-model="filters.month" type="month" value-format="YYYY-MM" placeholder="选择月份" size="small" style="width: 150px" @change="reload" />
        <el-select v-model="filters.route_code" placeholder="全部路线" clearable size="small" style="width: 120px" @change="reload">
          <el-option v-for="r in routes" :key="r.route_code" :label="r.route_code" :value="r.route_code" />
        </el-select>
        <el-select v-model="filters.status" placeholder="全部状态" clearable size="small" style="width: 120px" @change="reload">
          <el-option label="待审核" :value="0" /><el-option label="已发布" :value="1" /><el-option label="已退回" :value="2" />
        </el-select>
        <span class="muted">共 {{ total }} 条 · 第 {{ page }} 页</span>
        <span class="scroll-hint muted">↔ 表格可左右滑动查看全部列</span>
      </div>

      <div class="table-scroll">
        <el-table :data="plans" size="small" class="plan-table" @row-click="showDetail">
          <el-table-column prop="plan_no" label="建议号" width="138">
            <template #default="{ row }"><span class="mono">{{ row.plan_no }}</span></template>
          </el-table-column>
          <el-table-column prop="route_code" label="路线" width="64" />
          <el-table-column prop="element_id" label="路段单元" min-width="180" show-overflow-tooltip />
          <el-table-column label="PCI" width="68">
            <template #default="{ row }"><b :style="{ color: pciColor(row.pci_value) }">{{ row.pci_value }}</b></template>
          </el-table-column>
          <el-table-column prop="top_distress" label="主导病害" width="82" />
          <el-table-column prop="suggestion" label="建议内容" min-width="200" show-overflow-tooltip />
          <el-table-column label="引用条文" width="156">
            <template #default="{ row }">
              <span v-if="row.spec_ref" class="mono">{{ row.spec_ref.code }} {{ row.spec_ref.clause }}</span>
              <el-tag v-else type="danger" size="small" effect="plain">无依据 · 需手写</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="优先级" width="72">
            <template #default="{ row }"><StatusTag :value="row.priority" kind="severity" /></template>
          </el-table-column>
          <el-table-column label="状态" width="80">
            <template #default="{ row }"><StatusTag :value="row.status" kind="plan" /></template>
          </el-table-column>
          <el-table-column label="操作" width="112">
            <template #default="{ row }">
              <template v-if="canReview && row.status === 0">
                <el-button link type="success" @click.stop="openReview(row, 'approve')">通过</el-button>
                <el-button link type="danger" @click.stop="openReview(row, 'reject')">退回</el-button>
              </template>
              <span v-else class="muted">{{ row.status === 1 ? '已发布' : row.status === 2 ? '已退回' : '待股长审核' }}</span>
            </template>
          </el-table-column>
        </el-table>
      </div>
      <div class="pager">
        <el-pagination v-model:current-page="page" :page-size="pageSize" :total="total" layout="total, prev, pager, next" small @current-change="load" />
      </div>
    </div>

    <el-dialog v-model="detailDialog" title="建议详情与审核留痕" width="620px">
      <template v-if="current">
        <div class="detail-grid">
          <div><label>建议号</label><b class="mono">{{ current.plan_no }}</b></div>
          <div><label>状态</label><StatusTag :value="current.status" kind="plan" /></div>
          <div><label>路段单元</label><b class="mono">{{ current.element_id }}</b></div>
          <div><label>PCI / 病害</label><b>{{ current.pci_value }} / {{ current.top_distress }}</b></div>
        </div>
        <div class="detail-block">
          <label>处置建议</label>
          <p>{{ current.suggestion }}</p>
        </div>
        <div class="detail-block">
          <label>引用条文</label>
          <p v-if="current.spec_ref">{{ current.spec_ref.code }} 第 {{ current.spec_ref.clause }} 条（{{ current.spec_ref.version }} 版）</p>
          <p v-else class="danger-text">未匹配到适用条文，必须由技术员手写处置意见，不得自动发布。</p>
        </div>
        <div class="detail-block">
          <label>审核信息</label>
          <p>审核人 ID：{{ current.reviewer_id ?? '—' }} · 发布时间：{{ current.published_at || '—' }}</p>
          <p>审核意见：{{ current.review_comment || '—' }}</p>
          <p class="muted">创建时间：{{ current.created_at || '—' }}</p>
        </div>
      </template>
      <template #footer>
        <el-button @click="detailDialog = false">关闭</el-button>
        <template v-if="canReview && current?.status === 0">
          <el-button type="danger" plain @click="openReview(current, 'reject')">退回</el-button>
          <el-button type="success" @click="openReview(current, 'approve')">审核通过</el-button>
        </template>
      </template>
    </el-dialog>

    <el-dialog v-model="reviewDialog" :title="reviewAction === 'approve' ? '审核通过' : '退回建议'" width="480px">
      <div v-if="reviewTarget" class="review-target">
        <div class="mono">{{ reviewTarget.plan_no }}</div>
        <div class="muted">{{ reviewTarget.element_id }} · {{ reviewTarget.suggestion }}</div>
      </div>
      <el-input v-model="reviewComment" type="textarea" :rows="3" :placeholder="reviewAction === 'approve' ? '审核意见（可选）' : '退回原因（必填）'" />
      <template #footer>
        <el-button @click="reviewDialog = false">取消</el-button>
        <el-button :type="reviewAction === 'approve' ? 'success' : 'danger'" :loading="submitting" @click="submitReview">
          {{ reviewAction === 'approve' ? '确认通过并发布' : '确认退回' }}
        </el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="generateDialog" title="生成养护建议草稿" width="520px">
      <el-form :model="generateForm" label-position="top">
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="路线">
              <el-select v-model="generateForm.route_code" style="width: 100%">
                <el-option v-for="r in routes" :key="r.route_code" :label="`${r.route_code} · ${r.route_name}`" :value="r.route_code" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="月份">
              <el-date-picker v-model="generateForm.plan_month" type="month" value-format="YYYY-MM" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <p class="muted generate-tip">系统按已确认病害聚合，优先选择 PCI 最低的重点路段（最多 3 条）。未匹配条文的路段只返回人工清单，不生成自动建议。</p>
      </el-form>
      <template #footer>
        <el-button @click="generateDialog = false">取消</el-button>
        <el-button type="primary" :loading="generating" @click="submitGenerate">生成草稿</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { MagicStick, Refresh } from '@element-plus/icons-vue'
import PageHead from '../components/PageHead.vue'
import StatusTag from '../components/StatusTag.vue'
import { planApi, routeApi } from '../api'
import { useAuthStore } from '../stores/auth'

const route = useRoute()
const auth = useAuthStore()
const canReview = computed(() => ['admin', 'approver'].includes(auth.role))
const canGenerate = computed(() => ['admin', 'technician'].includes(auth.role))

const routes = ref([])
const plans = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = 20
const statusCount = reactive({ 0: 0, 1: 0, 2: 0 })
const loading = ref(false)
const filters = reactive({ month: '2026-11', route_code: '', status: '' })
const detailDialog = ref(false)
const current = ref(null)
const reviewDialog = ref(false)
const reviewTarget = ref(null)
const reviewAction = ref('approve')
const reviewComment = ref('')
const submitting = ref(false)
const generateDialog = ref(false)
const generating = ref(false)
const generateForm = reactive({ route_code: 'X101', plan_month: '2026-11' })

function pciColor(value) {
  if (value >= 90) return '#12805a'
  if (value >= 80) return '#7d9438'
  if (value >= 70) return '#b3701a'
  return '#c0392b'
}

async function reload() {
  page.value = 1
  await load()
}

async function load() {
  loading.value = true
  try {
    const data = await planApi.list({
      page: page.value, page_size: pageSize,
      month: filters.month || undefined,
      route_code: filters.route_code || undefined,
      status: filters.status === '' ? undefined : filters.status
    })
    plans.value = data.list || []
    total.value = data.total || 0
    await loadCounts()
  } finally {
    loading.value = false
  }
}

async function loadCounts() {
  const [pending, published, returned] = await Promise.all([
    planApi.list({ page: 1, page_size: 1, month: filters.month || undefined, route_code: filters.route_code || undefined, status: 0 }),
    planApi.list({ page: 1, page_size: 1, month: filters.month || undefined, route_code: filters.route_code || undefined, status: 1 }),
    planApi.list({ page: 1, page_size: 1, month: filters.month || undefined, route_code: filters.route_code || undefined, status: 2 })
  ])
  statusCount[0] = pending.total || 0
  statusCount[1] = published.total || 0
  statusCount[2] = returned.total || 0
}

function showDetail(row) {
  current.value = row
  detailDialog.value = true
}

function openReview(row, action) {
  reviewTarget.value = row
  reviewAction.value = action
  reviewComment.value = ''
  detailDialog.value = false
  reviewDialog.value = true
}

async function submitReview() {
  if (reviewAction.value === 'reject' && reviewComment.value.trim().length < 2) {
    return ElMessage.warning('退回必须填写原因（至少 2 个字）')
  }
  submitting.value = true
  try {
    await planApi.review(reviewTarget.value.id, { action: reviewAction.value, comment: reviewComment.value.trim() || null })
    ElMessage.success(reviewAction.value === 'approve' ? '已审核通过并发布' : '已退回')
    reviewDialog.value = false
    await load()
  } finally {
    submitting.value = false
  }
}

function openGenerate() {
  generateForm.route_code = filters.route_code || 'X101'
  generateForm.plan_month = filters.month || '2026-11'
  generateDialog.value = true
}

async function submitGenerate() {
  generating.value = true
  try {
    const data = await planApi.suggest({ route_code: generateForm.route_code, plan_month: generateForm.plan_month })
    const manual = data.manual_required || []
    ElMessage.success(`生成 ${data.count || 0} 条草稿${manual.length ? `，${manual.length} 条需人工手写` : ''}${data.skipped?.length ? `，跳过 ${data.skipped.length} 条已存在` : ''}`)
    generateDialog.value = false
    filters.month = generateForm.plan_month
    filters.route_code = generateForm.route_code
    await reload()
  } finally {
    generating.value = false
  }
}

onMounted(async () => {
  routes.value = await routeApi.list()
  if (route.query.status !== undefined) filters.status = Number(route.query.status)
  await load()
})
</script>

<style scoped>
/* 列较多时整表横向滚动：表头与内容同步左右滑，列不会被压扁或互相覆盖 */
.table-scroll { width: 100%; overflow-x: auto; overflow-y: hidden; }
.plan-table { min-width: 1120px; }
.table-scroll::-webkit-scrollbar { height: 8px; }
.table-scroll::-webkit-scrollbar-track { background: #f1f5f9; border-radius: 8px; }
.table-scroll::-webkit-scrollbar-thumb { background: #cbd5e1; border-radius: 8px; }
.table-scroll::-webkit-scrollbar-thumb:hover { background: #94a3b8; }
.scroll-hint { margin-left: auto; font-size: 12px; white-space: nowrap; }
.pager { display: flex; justify-content: flex-end; padding-top: 12px; }
.detail-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; background: #f8fafc; border: 1px solid #e8edf3; border-radius: 10px; padding: 14px; }
.detail-grid label { display: block; color: #94a3b8; font-size: 11px; margin-bottom: 4px; }
.detail-grid b { color: #0f2744; font-size: 13px; }
.detail-block { margin-top: 14px; }
.detail-block label { color: #94a3b8; font-size: 11px; display: block; margin-bottom: 5px; }
.detail-block p { margin: 4px 0; font-size: 13px; line-height: 1.8; color: #334155; }
.danger-text { color: #b91c1c; }
.review-target { background: #f8fafc; border: 1px solid #e8edf3; border-radius: 8px; padding: 10px 12px; margin-bottom: 12px; font-size: 12px; }
.review-target .muted { margin-top: 4px; }
.generate-tip { font-size: 12px; line-height: 1.8; background: #f8fafc; border-radius: 8px; padding: 10px 12px; }
</style>
