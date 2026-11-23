<template>
  <div class="page" v-loading="loading">
    <PageHead title="工单中心" sub="派发 → 完工回执 → 状态回写；闭环率与贯通时延由时间戳自动复算，完工缺回执号一律拒绝。">
      <el-button v-if="canDispatch" type="primary" :icon="Plus" @click="openCreate">由已发布建议派工</el-button>
      <el-button :icon="Refresh" @click="load">刷新</el-button>
    </PageHead>

    <div class="grid grid-4">
      <div class="card kpi success">
        <div class="accent"></div>
        <div class="label">近 30 天闭环率</div>
        <div class="value">{{ metrics.loop_rate_percent ?? 0 }}<span class="unit">%</span></div>
        <div class="hint">中/重应派工 {{ metrics.eligible_count ?? 0 }} 单</div>
      </div>
      <div class="card kpi">
        <div class="accent"></div>
        <div class="label">贯通时延中位数</div>
        <div class="value">{{ metrics.lead_time_hours ?? 0 }}<span class="unit">小时</span></div>
        <div class="hint">巡查时间 → 工单创建</div>
      </div>
      <div class="card kpi warning">
        <div class="accent"></div>
        <div class="label">近 30 天已完工</div>
        <div class="value">{{ metrics.finished_count ?? 0 }}<span class="unit">单</span></div>
        <div class="hint">需有回执号才计入闭环</div>
      </div>
      <div class="card kpi">
        <div class="accent"></div>
        <div class="label">历史完工总量</div>
        <div class="value">{{ metrics.finished_all ?? 0 }}<span class="unit">单</span></div>
        <div class="hint">时延样本 {{ metrics.lead_time_samples ?? 0 }} 条</div>
      </div>
    </div>

    <div class="card card-pad" style="margin-top: 16px">
      <div class="toolbar">
        <el-radio-group v-model="filters.status" size="small" @change="reload">
          <el-radio-button label="">全部</el-radio-button>
          <el-radio-button label="0">已派发</el-radio-button>
          <el-radio-button label="1">已完工</el-radio-button>
          <el-radio-button label="2">已作废</el-radio-button>
        </el-radio-group>
        <el-select v-model="filters.route_code" placeholder="全部路线" clearable size="small" style="width: 120px" @change="reload">
          <el-option v-for="r in routes" :key="r.route_code" :label="r.route_code" :value="r.route_code" />
        </el-select>
        <el-select v-model="filters.severity" placeholder="严重度" clearable size="small" style="width: 110px" @change="reload">
          <el-option label="轻" value="轻" /><el-option label="中" value="中" /><el-option label="重" value="重" />
        </el-select>
        <el-input v-model="filters.keyword" size="small" clearable placeholder="工单号" style="width: 200px" @keyup.enter="reload" @clear="reload">
          <template #append><el-button :icon="Search" @click="reload" /></template>
        </el-input>
        <span class="muted">共 {{ total }} 单</span>
      </div>

      <el-table :data="orders" size="small" @row-click="openDetail">
        <el-table-column prop="order_no" label="工单号" width="148">
          <template #default="{ row }"><span class="mono">{{ row.order_no }}</span></template>
        </el-table-column>
        <el-table-column prop="record_id" label="来源记录" width="140" show-overflow-tooltip>
          <template #default="{ row }"><span class="mono">{{ row.record_id }}</span></template>
        </el-table-column>
        <el-table-column prop="element_id" label="路段单元" min-width="190" show-overflow-tooltip />
        <el-table-column prop="distress_type" label="病害" width="88" />
        <el-table-column label="严重度" width="76">
          <template #default="{ row }"><StatusTag :value="row.severity" kind="severity" /></template>
        </el-table-column>
        <el-table-column prop="assignee" label="责任单位" min-width="148" show-overflow-tooltip />
        <el-table-column label="状态" width="86">
          <template #default="{ row }"><StatusTag :value="row.status" kind="order" /></template>
        </el-table-column>
        <el-table-column prop="dispatched_at" label="派发时间" width="164" show-overflow-tooltip>
          <template #default="{ row }"><span class="time-cell">{{ formatTime(row.dispatched_at) }}</span></template>
        </el-table-column>
        <el-table-column prop="finished_at" label="完工时间" width="164" show-overflow-tooltip>
          <template #default="{ row }"><span class="time-cell">{{ formatTime(row.finished_at) }}</span></template>
        </el-table-column>
        <el-table-column prop="receipt_no" label="回执号" width="120" show-overflow-tooltip>
          <template #default="{ row }">
            <span v-if="row.receipt_no" class="receipt mono">{{ row.receipt_no }}</span>
            <el-tag v-else type="warning" size="small" effect="plain">未回执</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="140" fixed="right">
          <template #default="{ row }">
            <template v-if="canDispatch && row.status === 0">
              <el-button link type="success" @click.stop="openFinish(row)">完工回写</el-button>
              <el-button link type="danger" @click.stop="cancelOrder(row)">作废</el-button>
            </template>
            <el-button v-else link type="primary" @click.stop="openDetail(row)">详情</el-button>
          </template>
        </el-table-column>
      </el-table>
      <div class="pager">
        <el-pagination v-model:current-page="page" :page-size="pageSize" :total="total" layout="total, prev, pager, next" small @current-change="load" />
      </div>
    </div>

    <el-dialog v-model="finishDialog" title="完工回写" width="500px">
      <div v-if="finishTarget" class="finish-target">
        <div class="mono">{{ finishTarget.order_no }}</div>
        <div class="muted">{{ finishTarget.element_id }} · {{ finishTarget.distress_type }} · {{ finishTarget.assignee }}</div>
      </div>
      <el-form :model="finishForm" label-position="top">
        <el-form-item label="回执号（必填）">
          <el-input v-model="finishForm.receipt_no" placeholder="施工方回执编号，例如 R20261103001" @input="finishError = ''" />
        </el-form-item>
        <el-form-item label="实际费用（元，可选）">
          <el-input-number v-model="finishForm.cost_yuan" :min="0" :precision="2" controls-position="right" style="width: 100%" />
        </el-form-item>
        <div class="rule-tip">
          业务约束：没有回执号时服务端返回 <b>code 4001</b> 并拒绝回写。可留空提交验证拦截效果。
        </div>
        <div v-if="finishError" class="finish-error">{{ finishError }}</div>
      </el-form>
      <template #footer>
        <el-button @click="finishDialog = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitFinish">提交完工</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="createDialog" title="由已发布建议生成工单" width="560px">
      <el-alert type="info" :closable="false" show-icon title="仅已审核通过的建议可派工；同一建议重复派工会产生新工单，请谨慎操作。" style="margin-bottom: 14px" />
      <el-form :model="createForm" label-position="top">
        <el-form-item label="已发布建议">
          <el-select v-model="createForm.plan_id" filterable placeholder="选择建议" style="width: 100%">
            <el-option v-for="plan in approvedPlans" :key="plan.id" :label="`${plan.plan_no} · ${plan.route_code} ${plan.element_id}`" :value="plan.id">
              <div class="option-row">
                <span>{{ plan.plan_no }} · {{ plan.route_code }}</span>
                <span class="muted">{{ plan.top_distress }} / PCI {{ plan.pci_value }}</span>
              </div>
            </el-option>
          </el-select>
        </el-form-item>
        <el-form-item label="责任单位">
          <el-input v-model="createForm.assignee" placeholder="甘谷县公路养护工程队" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createDialog = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitCreate">生成并派发</el-button>
      </template>
    </el-dialog>

    <el-drawer v-model="detailDrawer" size="620px" :title="detail?.order_no || '工单详情'">
      <template v-if="detail">
        <div class="detail-grid">
          <div><label>状态</label><StatusTag :value="detail.status" kind="order" /></div>
          <div><label>严重度</label><StatusTag :value="detail.severity" kind="severity" /></div>
          <div><label>桩号单元</label><b class="mono">{{ detail.element_id }}</b></div>
          <div><label>来源记录</label><b class="mono">{{ detail.record_id }}</b></div>
          <div><label>责任单位</label><b>{{ detail.assignee }}</b></div>
          <div><label>贯通时延</label><b>{{ detail.lead_time_hours ?? '—' }} h</b></div>
          <div><label>派发时间</label><b>{{ detail.dispatched_at || '—' }}</b></div>
          <div><label>完工时间</label><b>{{ detail.finished_at || '—' }}</b></div>
          <div><label>回执号</label><b class="mono">{{ detail.receipt_no || '未回执' }}</b></div>
          <div><label>费用</label><b>{{ detail.cost_yuan != null ? `${detail.cost_yuan} 元` : '—' }}</b></div>
        </div>
        <div class="drawer-section">关联养护建议</div>
        <div v-if="detail.plan" class="plan-box">
          <div><b class="mono">{{ detail.plan.plan_no }}</b><StatusTag :value="detail.plan.status" kind="plan" /></div>
          <p>{{ detail.plan.suggestion }}</p>
          <p v-if="detail.plan.spec_ref" class="muted mono">{{ detail.plan.spec_ref.code }} {{ detail.plan.spec_ref.clause }}</p>
        </div>
        <div v-else class="muted">该工单由巡查记录直接派发，无关联建议。</div>
      </template>
    </el-drawer>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Refresh, Search } from '@element-plus/icons-vue'
import { useRoute } from 'vue-router'
import PageHead from '../components/PageHead.vue'
import StatusTag from '../components/StatusTag.vue'
import { orderApi, planApi, routeApi } from '../api'
import { useAuthStore } from '../stores/auth'

const route = useRoute()

const auth = useAuthStore()
const canDispatch = computed(() => ['technician', 'admin'].includes(auth.role))
const routes = ref([])
const orders = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = 20
const metrics = reactive({})
const loading = ref(false)
const filters = reactive({ status: '', route_code: '', severity: '', keyword: '' })
const detail = ref(null)
const detailDrawer = ref(false)
const finishDialog = ref(false)
const finishTarget = ref(null)
const finishForm = reactive({ receipt_no: '', cost_yuan: null })
const finishError = ref('')
const submitting = ref(false)
const createDialog = ref(false)
const createForm = reactive({ plan_id: null, assignee: '甘谷县公路养护工程队' })
const approvedPlans = ref([])

// ISO 时间统一显示为「YYYY-MM-DD HH:mm:ss」，避免单元格内被截断
function formatTime(value) {
  if (!value) return '—'
  const text = String(value).replace('T', ' ')
  return text.length > 19 ? text.slice(0, 19) : text
}

async function reload() {  page.value = 1
  await load()
}

async function load() {
  loading.value = true
  try {
    const data = await orderApi.list({
      page: page.value, page_size: pageSize,
      status: filters.status === '' ? undefined : filters.status,
      route_code: filters.route_code || undefined,
      severity: filters.severity || undefined,
      keyword: filters.keyword || undefined
    })
    orders.value = data.list || []
    total.value = data.total || 0
    Object.assign(metrics, data.metrics || {})
  } finally {
    loading.value = false
  }
}

async function openDetail(row) {
  detail.value = await orderApi.detail(row.order_no)
  detailDrawer.value = true
}

function openFinish(row) {
  finishTarget.value = row
  finishForm.receipt_no = ''
  finishForm.cost_yuan = null
  finishError.value = ''
  finishDialog.value = true
}

async function submitFinish() {
  submitting.value = true
  finishError.value = ''
  try {
    const data = await orderApi.updateStatus(finishTarget.value.order_no, {
      action: 'finish',
      receipt_no: finishForm.receipt_no || null,
      cost_yuan: finishForm.cost_yuan
    })
    ElMessage.success(`完工回写成功，闭环率 ${data.loop_rate_percent ?? (data.loop_rate * 100).toFixed(1)}%`)
    finishDialog.value = false
    await load()
  } catch (err) {
    if (err.code === 4001) {
      finishError.value = '服务端已拒绝：code 4001 · 完工必须填写回执号。'
    } else {
      finishError.value = err.message
    }
  } finally {
    submitting.value = false
  }
}

async function cancelOrder(row) {
  await ElMessageBox.confirm(`确认作废工单 ${row.order_no}？作废后不计入闭环率。`, '作废工单', { type: 'warning' })
  await orderApi.updateStatus(row.order_no, { action: 'cancel' })
  ElMessage.success('工单已作废')
  await load()
}

async function openCreate() {
  const data = await planApi.list({ page: 1, page_size: 100, status: 1 })
  approvedPlans.value = data.list || []
  if (!approvedPlans.value.length) return ElMessage.warning('当前没有已发布建议，请先在审核发布页审核通过')
  createForm.plan_id = approvedPlans.value[0].id
  createDialog.value = true
}

async function submitCreate() {
  if (!createForm.plan_id) return ElMessage.warning('请选择已发布建议')
  submitting.value = true
  try {
    const data = await orderApi.create({ plan_id: createForm.plan_id, assignee: createForm.assignee })
    ElMessage.success(`已生成工单 ${data.order_no}`)
    createDialog.value = false
    await load()
  } finally {
    submitting.value = false
  }
}

onMounted(async () => {
  routes.value = await routeApi.list()
  if (route.query.keyword) filters.keyword = String(route.query.keyword)
  if (route.query.status !== undefined) filters.status = String(route.query.status)
  await load()
})
</script>

<style scoped>
.pager { display: flex; justify-content: flex-end; padding-top: 12px; }
.time-cell {
  display: block;
  font-size: 12px;
  color: var(--text-2);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  font-variant-numeric: tabular-nums;
}
.receipt { color: #12805a; }
.finish-target { background: #f8fafc; border: 1px solid #e8edf3; border-radius: 8px; padding: 10px 12px; margin-bottom: 14px; font-size: 12px; }
.finish-target .muted { margin-top: 4px; }
.rule-tip { background: #fffbeb; border: 1px solid #fde68a; border-radius: 8px; padding: 9px 12px; color: #92400e; font-size: 12px; line-height: 1.7; }
.finish-error { margin-top: 10px; background: #fef2f2; border: 1px solid #fecaca; color: #b91c1c; border-radius: 8px; padding: 9px 12px; font-size: 12px; }
.option-row { display: flex; justify-content: space-between; gap: 16px; }
.option-row .muted { font-size: 11px; }
.detail-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; background: #f8fafc; border: 1px solid #e8edf3; border-radius: 10px; padding: 14px; }
.detail-grid label { display: block; color: #94a3b8; font-size: 11px; margin-bottom: 4px; }
.detail-grid b { color: #0f2744; font-size: 13px; }
.drawer-section { font-size: 12px; font-weight: 600; color: #64748b; margin: 18px 0 10px; border-left: 3px solid #2f6b9d; padding-left: 8px; }
.plan-box { border: 1px solid #e8edf3; border-radius: 10px; padding: 12px 14px; }
.plan-box > div { display: flex; align-items: center; gap: 10px; }
.plan-box p { margin: 8px 0 0; font-size: 13px; line-height: 1.7; color: #334155; }
</style>
