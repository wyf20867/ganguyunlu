<template>
  <div class="page">
    <PageHead title="巡查工作台" sub="口语记录 → 结构化抽取 → 桩号挂接 → 人工确认入库；四类高风险情况强制转人工。">
      <el-button v-if="canEdit" type="primary" :icon="Plus" @click="openCreate">新增巡查记录</el-button>
    </PageHead>

    <div class="workbench">
      <section class="card panel-left">
        <div class="toolbar">
          <el-radio-group v-model="filters.status" size="small" @change="reloadList">
            <el-radio-button label="">全部</el-radio-button>
            <el-radio-button label="0">待处理</el-radio-button>
            <el-radio-button label="1">待挂接</el-radio-button>
            <el-radio-button label="2">已确认</el-radio-button>
            <el-radio-button label="3">已退回</el-radio-button>
          </el-radio-group>
          <el-select v-model="filters.route_code" placeholder="全部路线" clearable size="small" style="width: 118px" @change="reloadList">
            <el-option v-for="r in routes" :key="r.route_code" :label="r.route_code" :value="r.route_code" />
          </el-select>
          <el-select v-model="filters.need_manual" placeholder="人工标记" clearable size="small" style="width: 118px" @change="reloadList">
            <el-option label="仅需人工" :value="1" />
            <el-option label="无需人工" :value="0" />
          </el-select>
          <el-input v-model="filters.keyword" size="small" clearable placeholder="记录号 / 文本 / 桩号" style="width: 190px" @keyup.enter="reloadList" @clear="reloadList">
            <template #append><el-button :icon="Search" @click="reloadList" /></template>
          </el-input>
          <el-tag v-if="pendingAttachCount" type="warning" effect="plain" size="small">待挂接队列 {{ pendingAttachCount }}</el-tag>
        </div>

        <el-table :data="records" size="small" class="record-table" highlight-current-row @row-click="loadDetail">
          <el-table-column prop="record_id" label="记录号" width="158" show-overflow-tooltip>
            <template #default="{ row }">
              <span class="mono rec-id">{{ row.record_id }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="route_code" label="路线" width="68" />
          <el-table-column prop="stk_raw" label="桩号" width="96">
            <template #default="{ row }">{{ row.stk_raw || '—' }}</template>
          </el-table-column>
          <el-table-column label="置信度" width="76">
            <template #default="{ row }">
              <span v-if="row.confidence != null" :class="row.confidence < 0.75 ? 'low-conf' : 'ok-conf'">{{ row.confidence }}</span>
              <span v-else class="muted">—</span>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="86">
            <template #default="{ row }"><StatusTag :value="row.status" kind="record" /></template>
          </el-table-column>
          <el-table-column label="人工" width="56" align="center">
            <template #default="{ row }">
              <el-icon v-if="row.need_manual" color="#b3701a"><WarningFilled /></el-icon>
              <span v-else class="muted">—</span>
            </template>
          </el-table-column>
          <el-table-column prop="inspect_time" label="巡查时间" min-width="106">
            <template #default="{ row }">{{ (row.inspect_time || '').replace('T', ' ').slice(5, 16) }}</template>
          </el-table-column>
        </el-table>
        <div class="pager">
          <el-pagination
            v-model:current-page="page"
            :page-size="pageSize"
            :total="total"
            layout="total, prev, pager, next"
            small
            @current-change="loadList"
          />
        </div>
      </section>

      <aside class="card panel-right" v-loading="detailLoading">
        <template v-if="detail.record">
          <div class="detail-head">
            <div class="head-left">
              <div class="detail-id mono">{{ detail.record.record_id }}</div>
              <div class="detail-meta">{{ detail.record.inspector || '—' }} · {{ fmt(detail.record.inspect_time) }}</div>
            </div>
            <div class="head-tags">
              <StatusTag :value="detail.record.status" kind="record" />
              <el-tag v-if="detail.record.need_manual" type="warning" size="small" effect="dark">转人工</el-tag>
            </div>
          </div>

          <div class="fact-grid">
            <div class="fact">
              <label>路线</label>
              <b>{{ detail.record.route_code || form.route_code || '—' }}</b>
            </div>
            <div class="fact">
              <label>桩号</label>
              <b>{{ detail.record.stk_raw || '—' }}</b>
            </div>
            <div class="fact">
              <label>抽取置信度</label>
              <b :class="detail.record.confidence == null ? '' : detail.record.confidence < 0.75 ? 'low-conf' : 'ok-conf'">
                {{ detail.record.confidence ?? '—' }}
              </b>
            </div>
            <div class="fact">
              <label>现场照片</label>
              <b>{{ detail.record.photo_count || 0 }} 张</b>
            </div>
          </div>

          <div class="step-bar">
            <span :class="{ done: detail.record.status >= 1 }">1 结构化抽取</span>
            <span :class="{ done: detail.record.status >= 2 || attachResult }">2 路段挂接</span>
            <span :class="{ done: detail.record.status >= 2 }">3 人工确认</span>
          </div>

          <div v-if="detail.record.status === 2" class="alert-strip success-strip">
            已确认入库，病害明细已写入并完成挂接。下方为最终字段，不可再次修改。
          </div>

          <div v-if="rejectInfo" class="alert-strip reject-strip">
            <div><b>该记录已被退回</b>{{ rejectInfo.comment ? `：${rejectInfo.comment}` : '（未填写退回原因）' }}</div>
            <div class="reject-guide">
              退回后需重新走完整流程：核对/修正原始信息 → 点「AI 结构化抽取」重新抽取（状态会回到待挂接）→ 挂接路段模型 → 确认入库。已退回记录不能直接确认入库。
            </div>
          </div>

          <div v-if="isLowConfidence && detail.record.status !== 2" class="alert-strip">
            R1 抽取置信度 {{ detail.record.confidence }} &lt; 0.75：必须逐字段人工核对，并勾选“已逐字段核对”后才能提交。
          </div>
          <div v-if="isHeavy && detail.record.status !== 2" class="alert-strip danger">
            R2 严重病害：需股长/管理员双人复核，首次提交留痕，再次提交后入库，系统保留两条复核记录。
          </div>
          <div v-if="noClause && detail.record.status !== 2" class="alert-strip">
            R3 未匹配到适用条文：不允许直接采用自动建议，请手写处置意见后再确认。
          </div>

          <div class="raw-box">
            <div class="raw-label">现场原始记录</div>
            <div class="raw-text">{{ detail.record.raw_text }}</div>
            <div v-if="detail.photos?.length" class="photo-strip">
              <el-image
                v-for="p in detail.photos"
                :key="p"
                :src="inspectionApi.photoUrl(p)"
                :preview-src-list="detail.photos.map((x) => inspectionApi.photoUrl(x))"
                :initial-index="detail.photos.indexOf(p)"
                fit="cover"
                class="photo-thumb"
                preview-teleported
              />
            </div>
            <div class="raw-foot">
              <span>照片 {{ detail.record.photo_count }} 张</span>
              <span>轨迹 {{ detail.record.track_file || '未上传' }}</span>
            </div>
          </div>

          <div class="action-row" v-if="detail.record.status !== 2">
            <el-button v-if="canEdit" size="small" :loading="busy.extract" :disabled="detail.record.status === 3 && !allowReextract" @click="doExtract">
              <el-icon><MagicStick /></el-icon>AI 结构化抽取
            </el-button>
            <el-button v-if="canEdit" size="small" :loading="busy.attach" @click="doAttach">挂接路段模型</el-button>
            <el-button v-if="canReview" size="small" type="danger" plain @click="openReject">退回重录</el-button>
            <el-button size="small" text type="warning" @click="simulateFailure">演示 R4 解析失败</el-button>
          </div>

          <div v-if="extraction && extraction.engine" class="extract-meta">
            <span>抽取引擎：<b>{{ extraction.engine }}</b></span>
            <span>条文命中：<b>{{ extraction.clause_matched ? '是' : '否' }}</b></span>
            <span>置信度：<b :class="isLowConfidence ? 'low-conf' : 'ok-conf'">{{ extraction.confidence }}</b></span>
            <span v-if="extraction.manual_reasons?.length">原因：{{ extraction.manual_reasons.join(', ') }}</span>
          </div>

          <div v-if="attachResult" class="attach-card">
            <div class="attach-title">挂接结果</div>
            <div class="attach-grid">
              <div><label>element_id</label><b class="mono">{{ attachResult.element_id || '未匹配' }}</b></div>
              <div><label>方式</label><b>{{ methodLabel(attachResult.attach_method) }}</b></div>
              <div><label>置信度</label><b>{{ attachResult.attach_confidence }}</b></div>
              <div><label>定位偏差</label><b>{{ attachResult.offset_m }} m</b></div>
            </div>
            <div v-if="attachResult.queue === 'pending_attach'" class="pending-tip">未匹配到单元，已进入待挂接队列，可在下方手动选择单元挂接。</div>
          </div>

          <div v-if="canEdit && detail.record.status !== 2 && detail.record.status !== 3" class="manual-attach">
            <el-select v-model="manualElementId" filterable clearable size="small" placeholder="自动匹配失败时，手动选择路段单元" style="flex: 1" @visible-change="loadElementOptions">
              <el-option v-for="el in elementOptions" :key="el.element_id" :label="`${el.element_id} · ${el.start_stk}-${el.end_stk}`" :value="el.element_id" />
            </el-select>
            <el-button size="small" type="primary" plain :disabled="!manualElementId" :loading="busy.attach" @click="doAttach(manualElementId)">挂接到该单元</el-button>
          </div>

          <el-form :model="form" label-position="top" size="small" class="confirm-form" :disabled="detail.record.status === 2">
            <div class="form-section">结构化工单字段</div>
            <el-row :gutter="12">
              <el-col :span="8">
                <el-form-item label="路线">
                  <el-select v-model="form.route_code" style="width: 100%">
                    <el-option v-for="r in routes" :key="r.route_code" :label="r.route_code" :value="r.route_code" />
                  </el-select>
                </el-form-item>
              </el-col>
              <el-col :span="8">
                <el-form-item label="桩号">
                  <el-input v-model="form.stk" placeholder="K12+350" />
                </el-form-item>
              </el-col>
              <el-col :span="8">
                <el-form-item label="病害类型">
                  <el-select v-model="form.distress_type" style="width: 100%">
                    <el-option v-for="t in distressTypes" :key="t" :label="t" :value="t" />
                  </el-select>
                </el-form-item>
              </el-col>
              <el-col :span="8">
                <el-form-item label="严重度">
                  <el-select v-model="form.severity" style="width: 100%">
                    <el-option label="轻" value="轻" /><el-option label="中" value="中" /><el-option label="重" value="重" />
                  </el-select>
                </el-form-item>
              </el-col>
              <el-col :span="16">
                <el-form-item label="引用条文（编号 / 条 / 版本）">
                  <div class="spec-row">
                    <el-input v-model="form.spec_code" placeholder="JTG 5142-2019" />
                    <el-input v-model="form.spec_clause" placeholder="5.1.1" />
                    <el-input v-model="form.spec_version" placeholder="2019" />
                  </div>
                </el-form-item>
              </el-col>
              <el-col :span="6">
                <el-form-item label="长度 (m)">
                  <el-input-number v-model="form.length_m" :min="0" :precision="1" controls-position="right" style="width: 100%" />
                </el-form-item>
              </el-col>
              <el-col :span="6">
                <el-form-item label="宽度 (mm)">
                  <el-input-number v-model="form.width_mm" :min="0" :precision="1" controls-position="right" style="width: 100%" />
                </el-form-item>
              </el-col>
              <el-col :span="6">
                <el-form-item label="面积 (m²)">
                  <el-input-number v-model="form.area_m2" :min="0" :precision="2" controls-position="right" style="width: 100%" />
                </el-form-item>
              </el-col>
              <el-col :span="6">
                <el-form-item label="深度 (mm)">
                  <el-input-number v-model="form.depth_mm" :min="0" :precision="1" controls-position="right" style="width: 100%" />
                </el-form-item>
              </el-col>
              <el-col :span="24">
                <el-form-item label="处置建议（≤ 200 字，无条文时必须手写）">
                  <el-input v-model="form.suggestion" type="textarea" :rows="2" maxlength="200" show-word-limit />
                </el-form-item>
              </el-col>
            </el-row>
            <div v-if="isLowConfidence && detail.record.status !== 2" class="manual-check">
              <el-checkbox v-model="form.manual_review">已逐字段核对并承担确认责任（R1 必选）</el-checkbox>
            </div>
            <div class="confirm-actions" v-if="detail.record.status !== 2">
              <el-button v-if="canConfirm" type="primary" :loading="busy.confirm" @click="doConfirm">
                {{ confirmLabel }}
              </el-button>
              <el-tooltip v-else content="确认入库为审核定案动作，技术员只能核对字段；请用股长（approver01）或管理员账号完成入库" placement="top">
                <span class="muted">待股长/管理员确认入库</span>
              </el-tooltip>
              <el-tooltip
                :content="hasExtraction ? '把下方表单一键恢复为 AI 最近一次抽取的字段值（手动改过后可用）' : '暂无抽取结果可恢复，请先点击上方「AI 结构化抽取」'"
                placement="top"
              >
                <span>
                  <el-button v-if="detail.record.confidence" :disabled="!hasExtraction" @click="applyExtraction()">
                    恢复抽取结果
                  </el-button>
                </span>
              </el-tooltip>
            </div>
          </el-form>

          <div v-if="detail.items?.length" class="form-section">已写入病害明细</div>
          <el-table v-if="detail.items?.length" :data="detail.items" size="small">
            <el-table-column prop="item_id" label="明细号" width="170" show-overflow-tooltip />
            <el-table-column prop="element_id" label="挂接单元" min-width="170" show-overflow-tooltip />
            <el-table-column prop="severity" label="严重度" width="72" />
          </el-table>

          <div v-if="detail.reviews?.length" class="form-section">复核留痕</div>
          <div v-for="(review, idx) in detail.reviews" :key="idx" class="review-item">
            <span class="review-dot"></span>
            <div>
              <div><b>{{ review.action }}</b> · {{ review.from_status }} → {{ review.to_status }}</div>
              <div class="muted">{{ review.comment }} · {{ review.created_at }}</div>
            </div>
          </div>
        </template>
        <div v-else class="empty-state">
          <el-icon :size="36"><Document /></el-icon>
          <p>从左侧选择一条巡查记录</p>
          <p class="muted">选中后这里会显示抽取结果、挂接信息与确认表单</p>
          <div class="empty-tips">
            · 待处理：先做 AI 结构化抽取<br />
            · 待挂接：核对桩号后挂接路段模型<br />
            · 已退回：按提示重新抽取再确认
          </div>
        </div>
      </aside>
    </div>

    <el-dialog v-model="createDialog" title="新增原始巡查记录" width="560px">
      <el-form :model="createForm" label-position="top">
        <el-form-item label="现场口语记录">
          <el-input v-model="createForm.raw_text" type="textarea" :rows="4" placeholder="例如：X101 线 K12+350 右侧路面有一条裂缝，宽约 3 毫米，长 6.5 米，需要灌缝处理" />
          <div class="muted" style="font-size: 11.5px; margin-top: 4px">
            路线与桩号无需填写，系统会自动从记录文本中识别（如「X101线K12+350…」）；识别不到的会在抽取后由 AI 结构化结果补充。
          </div>
        </el-form-item>
        <el-form-item label="现场照片（可选，可从电脑任意位置选择，最多 9 张）">
          <el-upload
            v-model:file-list="createPhotos"
            accept="image/*"
            multiple
            :auto-upload="false"
            :limit="9"
            :on-exceed="() => ElMessage.warning('最多 9 张照片')"
            list-type="picture-card"
          >
            <el-icon><Plus /></el-icon>
          </el-upload>
        </el-form-item>
        <el-form-item label="轨迹文件（可选，GPX，可从电脑任意位置选择上传）">
          <el-upload
            v-model:file-list="createTrack"
            accept=".gpx"
            :auto-upload="false"
            :limit="1"
            :on-exceed="() => ElMessage.warning('轨迹文件只能选一个，先移除再更换')"
          >
            <el-button :icon="Upload">选择 GPX 轨迹文件</el-button>
            <template #tip>
              <div class="muted">上传后保存到服务器 data/perception/uploads/，挂接时用于轨迹校正。</div>
            </template>
          </el-upload>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createDialog = false">取消</el-button>
        <el-button type="primary" :loading="busy.create" @click="doCreate">保存并进入队列</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="rejectDialog" title="退回重录" width="460px">
      <el-input v-model="rejectReason" type="textarea" :rows="3" placeholder="请填写退回原因（至少 2 个字）" />
      <template #footer>
        <el-button @click="rejectDialog = false">取消</el-button>
        <el-button type="danger" :loading="busy.reject" @click="doReject">确认退回</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Search, WarningFilled, MagicStick, Document, Upload } from '@element-plus/icons-vue'
import PageHead from '../components/PageHead.vue'
import StatusTag from '../components/StatusTag.vue'
import { inspectionApi, routeApi } from '../api'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const route = useRoute()
const userRole = computed(() => auth.role)
const canEdit = computed(() => ['technician', 'admin'].includes(auth.role))
// 退回重录属于审核否决动作，仅股长/管理员可用
const canReview = computed(() => ['approver', 'admin'].includes(auth.role))
// 确认入库是审核定案动作：技术员只能核对字段，股长/管理员才能入库
const canConfirm = computed(() => ['approver', 'admin'].includes(auth.role))
const confirmLabel = computed(() => (auth.role === 'admin' ? '管理员确认入库' : '股长确认入库'))
const distressTypes = ['裂缝类', '坑槽', '车辙', '松散', '沉陷', '泛油', '修补不良', '其他']

const routes = ref([])
const records = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = 20
const filters = reactive({ status: '', route_code: '', need_manual: '', keyword: '' })
const pendingAttachCount = ref(0)
const loading = ref(false)
const detailLoading = ref(false)
const detail = reactive({ record: null, extraction: null, photos: [], items: [], reviews: [], element: null })
const extraction = computed(() => detail.extraction || {})
const hasExtraction = computed(() => !!detail.extraction?.fields)
// 已退回记录：取最近一条退回留痕（含原因），用于详情页引导重新处理
const rejectInfo = computed(() => {
  if (detail.record?.status !== 3) return null
  const list = (detail.reviews || []).filter((x) => x.action === 'reject')
  return list.length ? list[list.length - 1] : null
})
const isLowConfidence = computed(() => detail.record?.confidence != null && detail.record.confidence < 0.75)
const isHeavy = computed(() => form.severity === '重')
const noClause = computed(() => detail.extraction && detail.extraction.clause_matched === false)
const attachResult = ref(null)
const elementOptions = ref([])
const manualElementId = ref('')
const allowReextract = ref(true)
const busy = reactive({ extract: false, attach: false, confirm: false, create: false, reject: false })
const form = reactive(emptyForm())

const createDialog = ref(false)
const createForm = reactive({ route_code: 'X101', raw_text: '', stk_raw: '' })
const createPhotos = ref([])
const createTrack = ref([])
const rejectDialog = ref(false)
const rejectReason = ref('')

function emptyForm() {
  return {
    route_code: 'X101', stk: '', distress_type: '裂缝类', severity: '中',
    length_m: null, width_mm: null, area_m2: null, depth_mm: null,
    spec_code: '', spec_clause: '', spec_version: '', suggestion: '',
    manual_review: false
  }
}

function fmt(value) {
  return (value || '').replace('T', ' ').slice(0, 19)
}

function methodLabel(method) {
  return { stk_interval: '桩号区间匹配', track_corrected: 'GPX 轨迹校正', manual_est: '人工兜底', manual: '人工指定' }[method] || (method || '—')
}

async function reloadList() {
  page.value = 1
  await loadList()
}

async function loadList() {
  loading.value = true
  try {
    const [data, pending] = await Promise.all([
      inspectionApi.list({
        page: page.value, page_size: pageSize,
        route_code: filters.route_code || undefined,
        status: filters.status || undefined,
        need_manual: filters.need_manual === '' ? undefined : filters.need_manual,
        keyword: filters.keyword || undefined
      }),
      inspectionApi.pendingAttach({ page: 1, page_size: 1 })
    ])
    records.value = data.list || []
    total.value = data.total || 0
    pendingAttachCount.value = pending.total || 0
    if (route.query.record && !detail.record) await loadDetailById(route.query.record)
    else if (!detail.record && records.value.length) await loadDetail(records.value[0])
  } finally {
    loading.value = false
  }
}

async function loadDetail(row) {
  await loadDetailById(row.record_id)
}

async function loadDetailById(recordId) {
  detailLoading.value = true
  try {
    const data = await inspectionApi.detail(recordId)
    detail.record = data.record
    detail.extraction = data.extraction
    detail.photos = data.photos || []
    detail.items = data.items || []
    detail.reviews = data.reviews || []
    detail.element = data.element
    attachResult.value = null
    manualElementId.value = ''
    applyExtraction(true)
    // 已确认入库的记录：用已写入的病害明细回填表单，只读展示最终字段（老数据无抽取结果时不再显示空白）
    if (data.record.status === 2 && data.items?.length) {
      const item = data.items[data.items.length - 1]
      form.route_code = data.record.route_code || form.route_code
      form.stk = item.stk || form.stk
      form.distress_type = item.distress_type || form.distress_type
      form.severity = item.severity || form.severity
      const qty = item.quantity || {}
      form.length_m = qty.length_m ?? null
      form.width_mm = qty.width_mm ?? null
      form.area_m2 = qty.area_m2 ?? null
      form.depth_mm = qty.depth_mm ?? null
      const spec = item.spec_ref || {}
      form.spec_code = spec.code || ''
      form.spec_clause = spec.clause || ''
      form.spec_version = spec.version || ''
    }
    if (data.record.status !== 3) allowReextract.value = true
    form.manual_review = false
  } finally {
    detailLoading.value = false
  }
}

function applyExtraction(silent = false) {
  const fields = detail.extraction?.fields
  if (!fields) {
    if (detail.record) {
      form.route_code = detail.record.route_code
      form.stk = detail.record.stk_raw || ''
    }
    return
  }
  const q = fields.quantity || {}
  const same =
    form.route_code === fields.route_code &&
    form.stk === fields.stk &&
    form.distress_type === fields.distress_type &&
    form.severity === fields.severity &&
    (form.length_m ?? null) === (q.length_m ?? null) &&
    (form.width_mm ?? null) === (q.width_mm ?? null) &&
    (form.area_m2 ?? null) === (q.area_m2 ?? null) &&
    (form.depth_mm ?? null) === (q.depth_mm ?? null) &&
    form.spec_code === (fields.spec_ref?.code || '') &&
    form.spec_clause === (fields.spec_ref?.clause || '') &&
    form.spec_version === (fields.spec_ref?.version || '') &&
    form.suggestion === (fields.suggestion || '')
  form.route_code = fields.route_code
  form.stk = fields.stk
  form.distress_type = fields.distress_type
  form.severity = fields.severity
  form.length_m = q.length_m ?? null
  form.width_mm = q.width_mm ?? null
  form.area_m2 = q.area_m2 ?? null
  form.depth_mm = q.depth_mm ?? null
  form.spec_code = fields.spec_ref?.code || ''
  form.spec_clause = fields.spec_ref?.clause || ''
  form.spec_version = fields.spec_ref?.version || ''
  form.suggestion = fields.suggestion || ''
  if (!silent) ElMessage.success(same ? '表单当前就是抽取结果，已重新填入一遍' : '已恢复最近一次抽取结果')
}

async function doExtract() {
  busy.extract = true
  try {
    const data = await inspectionApi.extract(detail.record.record_id)
    ElMessage.success(`抽取完成，置信度 ${data.confidence}`)
    await loadDetailById(detail.record.record_id)
    await loadList()
  } catch (err) {
    if (err.code === 5001 || err.code === 4003) {
      ElMessage.warning(err.message)
      await loadDetailById(detail.record.record_id)
    }
  } finally {
    busy.extract = false
  }
}

async function simulateFailure() {
  try {
    await inspectionApi.extract(detail.record.record_id, { simulate_failure: true })
  } catch (err) {
    ElMessage.warning(err.message)
    await loadDetailById(detail.record.record_id)
  }
}

async function doAttach(elementId = null) {
  busy.attach = true
  try {
    const data = await inspectionApi.attach(detail.record.record_id, elementId ? { element_id: elementId } : {})
    attachResult.value = data
    ElMessage.success(`已挂接 ${data.element_id || '失败（进入队列）'}，方式 ${methodLabel(data.attach_method)}`)
    await loadDetailById(detail.record.record_id)
    attachResult.value = data
    await loadList()
  } finally {
    busy.attach = false
  }
}

async function loadElementOptions(open) {
  if (!open) return
  const routeCode = form.route_code || detail.record.route_code
  if (!routeCode) return
  const all = []
  let page = 1
  while (page <= 10) {
    const data = await routeApi.elements(routeCode, { page, page_size: 100 })
    all.push(...(data.list || []))
    if (all.length >= (data.total || 0) || !(data.list || []).length) break
    page += 1
  }
  elementOptions.value = all
}

async function doConfirm() {
  if (detail.record?.status === 3) {
    return ElMessage.warning('该记录已被退回，请先点「AI 结构化抽取」重新抽取后再确认入库')
  }
  if (!form.stk) return ElMessage.warning('请填写桩号')
  if ((form.spec_code || form.spec_clause || form.spec_version) && !(form.spec_code && form.spec_clause && form.spec_version)) {
    return ElMessage.warning('引用条文需同时填写编号、条号和版本，或全部留空')
  }
  if (!form.spec_code && !form.suggestion.trim()) {
    return ElMessage.warning('无匹配条文时必须手写处置意见（R3）')
  }
  if (isLowConfidence.value && !form.manual_review) {
    return ElMessage.warning('低置信度记录需勾选“已逐字段核对”（R1）')
  }
  await ElMessageBox.confirm(
    `确认将 ${detail.record.record_id} 写入病害明细并自动匹配挂接单元？`,
    '确认入库',
    { type: 'warning', confirmButtonText: '确认入库' }
  )
  busy.confirm = true
  try {
    const payload = {
      route_code: form.route_code,
      stk: form.stk,
      distress_type: form.distress_type,
      severity: form.severity,
      quantity: { length_m: form.length_m, width_mm: form.width_mm, area_m2: form.area_m2, depth_mm: form.depth_mm },
      spec_ref: form.spec_code ? { code: form.spec_code, clause: form.spec_clause, version: form.spec_version } : null,
      suggestion: form.suggestion || null,
      element_id: null,
      manual_review: form.manual_review,
      comment: '人工确认'
    }
    const data = await inspectionApi.confirm(detail.record.record_id, payload)
    ElMessage.success(`确认入库成功，病害明细 ${data.item?.item_id}`)
    await loadDetailById(detail.record.record_id)
    await loadList()
  } catch (err) {
    if (err.code === 4002) {
      ElMessageBox.alert('首次确认已留痕（R2 严重病害双人复核）。请在同一记录上换一个股长（approver01 / demo1234）或管理员账号再次提交确认，即可完成入库。', '需要双人复核', { type: 'warning' })
    }
  } finally {
    busy.confirm = false
  }
}

function openReject() {
  rejectReason.value = ''
  rejectDialog.value = true
}

async function doReject() {
  if (rejectReason.value.trim().length < 2) return ElMessage.warning('请填写退回原因')
  busy.reject = true
  try {
    await inspectionApi.reject(detail.record.record_id, { reason: rejectReason.value.trim() })
    ElMessage.success('已退回重录')
    rejectDialog.value = false
    await loadDetailById(detail.record.record_id)
    await loadList()
  } finally {
    busy.reject = false
  }
}

function openCreate() {
  Object.assign(createForm, { route_code: '', raw_text: '', stk_raw: '' })
  createPhotos.value = []
  createTrack.value = []
  createDialog.value = true
}

async function doCreate() {
  if (createForm.raw_text.trim().length < 5) return ElMessage.warning('现场记录至少 5 个字')
  busy.create = true
  try {
    // 先上传附件（轨迹 gpx + 照片），再创建记录并把暂存照片归档到该记录名下
    let trackFile = null
    const photoFiles = []
    if (createTrack.value.length && createTrack.value[0].raw) {
      const fd = new FormData()
      fd.append('file', createTrack.value[0].raw)
      trackFile = (await inspectionApi.uploadTrack(fd)).track_file
    }
    const photos = createPhotos.value.filter((f) => f.raw)
    if (photos.length) {
      const fd = new FormData()
      photos.forEach((f) => fd.append('files', f.raw))
      const up = await inspectionApi.uploadPhotos(fd)
      photoFiles.push(...(up.photo_files || []))
    }
    const data = await inspectionApi.create({
      ...createForm,
      route_code: createForm.route_code || null,
      stk_raw: createForm.stk_raw || null,
      track_file: trackFile,
      photo_count: photoFiles.length,
      photo_files: photoFiles
    })
    ElMessage.success(
      `已创建 ${data.record_id}${photoFiles.length ? `，照片 ${photoFiles.length} 张` : ''}${trackFile ? '，轨迹已上传' : ''}`
    )
    createDialog.value = false
    await loadList()
    await loadDetailById(data.record_id)
  } finally {
    busy.create = false
  }
}

function applyRouteQuery(reset = false) {
  if (reset) Object.assign(filters, { status: '', route_code: '', need_manual: '', keyword: '' })
  if (route.query.keyword) filters.keyword = String(route.query.keyword)
  if (route.query.status !== undefined) filters.status = String(route.query.status)
  if (route.query.need_manual !== undefined) filters.need_manual = Number(route.query.need_manual)
  if (route.query.route_code) filters.route_code = String(route.query.route_code)
}

onMounted(async () => {
  routes.value = await routeApi.list()
  applyRouteQuery()
  await loadList()
  if (route.query.record) await loadDetailById(route.query.record)
})

// 同一页面内 query 变化时组件会复用，需同步筛选并重新拉列表
watch(() => route.query, async (q) => {
  applyRouteQuery(true)
  await loadList()
  if (q.record) await loadDetailById(q.record)
})
</script>

<style scoped>
.page { padding-bottom: 20px; }
.workbench { display: grid; grid-template-columns: minmax(0, 1fr) minmax(400px, 40%); gap: 16px; align-items: stretch; }
.panel-left { min-width: 0; padding: 14px; display: flex; flex-direction: column; }
.panel-left .toolbar { margin-bottom: 12px; }
.panel-right { min-width: 0; min-height: 0; padding: 16px 18px 24px; overflow-y: auto; }
.pager { display: flex; justify-content: flex-end; padding-top: 10px; margin-top: auto; }
.rec-id { letter-spacing: -0.2px; color: #1e3a5f; font-size: 12px; }

/* 列表视觉：表头浅底、行悬浮、当前行高亮 */
.record-table :deep(.el-table__header th) {
  background: #f8fafc;
  color: #64748b;
  font-weight: 600;
}
.record-table :deep(.el-table__body tr) { cursor: pointer; }
.record-table :deep(.el-table__body tr:hover > td) { background: #f6faff; }
.record-table :deep(.el-table__body tr.current-row > td) { background: #f2f8fc; }

.detail-head { display: flex; justify-content: space-between; gap: 12px; align-items: flex-start; }
.head-left { min-width: 0; }
.detail-id { font-size: 17px; font-weight: 700; color: #0f2744; letter-spacing: 0.2px; }
.detail-meta { color: #8a99ad; font-size: 12px; margin-top: 5px; }
.head-tags { display: flex; gap: 6px; flex: 0 0 auto; }

/* 关键信息四宫格：填充右侧横向留白 */
.fact-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; margin-top: 14px; }
.fact { background: linear-gradient(180deg, #fbfdff, #f6f9fd); border: 1px solid #e8edf3; border-radius: 9px; padding: 8px 10px; }
.fact label { display: block; font-size: 10.5px; color: #94a3b8; margin-bottom: 3px; }
.fact b { font-size: 13px; color: #0f2744; font-weight: 600; word-break: break-all; }

.step-bar { display: flex; gap: 6px; margin: 14px 0 12px; }
.step-bar span { flex: 1; text-align: center; font-size: 11px; color: #94a3b8; background: #f1f5f9; border-radius: 6px; padding: 5px 0; border: 1px solid #e8edf3; }
.step-bar span.done { color: #2f6b9d; background: #f2f8fc; border-color: #cfe0ee; font-weight: 600; }
.success-strip { border-color: #bbf7d0; background: #f0fdf4; color: #166534; }
.reject-strip { border-color: #fecaca; background: #fef2f2; color: #991b1b; }
.reject-guide { font-size: 12px; margin-top: 4px; color: #b45309; line-height: 1.7; }
.photo-strip {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  padding: 10px 12px 0;
}
.photo-thumb {
  width: 64px;
  height: 48px;
  border-radius: 6px;
  border: 1px solid #e8edf3;
  cursor: zoom-in;
}
.raw-box { background: #f8fafc; border: 1px solid #e8edf3; border-radius: 10px; padding: 12px 14px; margin-bottom: 14px; }
.raw-label { font-size: 11px; color: #94a3b8; margin-bottom: 6px; }
.raw-text { font-size: 13px; line-height: 1.8; color: #334155; }
.raw-foot { display: flex; gap: 18px; color: #94a3b8; font-size: 11px; margin-top: 8px; }
.action-row { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 12px; }
.extract-meta { display: flex; gap: 14px; flex-wrap: wrap; color: #64748b; font-size: 11px; background: #f8fafc; border-radius: 8px; padding: 8px 10px; margin-bottom: 12px; }
.attach-card { border: 1px solid #dbeafe; background: #f6fbff; border-radius: 10px; padding: 10px 12px; margin-bottom: 14px; }
.attach-title { font-size: 12px; color: #2f6b9d; font-weight: 600; margin-bottom: 8px; }
.attach-grid { display: grid; grid-template-columns: 1.6fr 1fr 0.8fr 0.8fr; gap: 8px; font-size: 12px; }
.attach-grid label { display: block; color: #94a3b8; font-size: 10px; margin-bottom: 2px; }
.attach-grid b { color: #1e3a5f; font-weight: 600; }
.pending-tip { margin-top: 8px; color: #b45309; font-size: 11px; }
.manual-attach { display: flex; align-items: center; gap: 8px; margin-top: 10px; }
.form-section { font-size: 12px; font-weight: 600; color: #64748b; margin: 12px 0 8px; border-left: 3px solid #2f6b9d; padding-left: 8px; }
.spec-row { display: grid; grid-template-columns: 1.4fr 0.8fr 0.8fr; gap: 6px; width: 100%; }
.manual-check { background: #fffbeb; border: 1px solid #fde68a; border-radius: 8px; padding: 8px 12px; margin-bottom: 10px; }
.confirm-actions { display: flex; gap: 10px; justify-content: flex-end; }
.review-item { display: flex; gap: 10px; padding: 8px 0; border-bottom: 1px dashed #eef2f7; font-size: 12px; }
.review-dot { width: 7px; height: 7px; background: #2f6b9d; border-radius: 50%; margin-top: 5px; flex: 0 0 7px; }
.low-conf { color: #b3701a; font-weight: 600; }
.ok-conf { color: #12805a; font-weight: 600; }
.empty-state { text-align: center; padding: 56px 24px; color: #94a3b8; }
.empty-state p { margin: 10px 0 4px; color: #475467; font-size: 14px; }
.empty-tips { margin: 18px auto 0; max-width: 300px; text-align: left; font-size: 12px; line-height: 1.9; color: #94a3b8; background: #f8fafc; border: 1px dashed #e2e8f0; border-radius: 10px; padding: 12px 16px; }
@media (max-width: 1280px) {
  .workbench { grid-template-columns: minmax(0, 1fr) minmax(360px, 40%); }
  .fact-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 1024px) {
  .workbench { grid-template-columns: minmax(0, 1fr); }
  .panel-right { max-height: 560px; }
}
</style>
