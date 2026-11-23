<template>
  <div class="page" v-loading="loading">
    <PageHead title="路段分析" sub="500 m 路段单元 + 桥涵/边坡节点统一编码，PCI 趋势与病害 Top3 均来自检测 CSV 与已确认明细。">
      <el-radio-group v-model="routeCode" size="small" @change="load">
        <el-radio-button v-for="r in routes" :key="r.route_code" :label="r.route_code">{{ r.route_code }} {{ r.route_name || '' }}</el-radio-button>
      </el-radio-group>
    </PageHead>

    <div class="grid grid-4">
      <div class="card kpi">
        <div class="accent"></div>
        <div class="label">当前 PCI 均值</div>
        <div class="value">{{ data.current_pci ?? '—' }}</div>
        <div class="hint">最近一期检测 · {{ scopeLabel }}</div>
      </div>
      <div class="card kpi success">
        <div class="accent"></div>
        <div class="label">PCI 变化</div>
        <div class="value" :class="delta >= 0 ? 'up' : 'down'">{{ delta >= 0 ? '+' : '' }}{{ delta }}<span class="unit">分</span></div>
        <div class="hint">对比上一期检测</div>
      </div>
      <div class="card kpi warning">
        <div class="accent"></div>
        <div class="label">首个病害 Top1</div>
        <div class="value small">{{ topDistress[0]?.type || '—' }}</div>
        <div class="hint">{{ topDistress[0]?.count ?? 0 }} 条 · 占比 {{ ((topDistress[0]?.ratio ?? 0) * 100).toFixed(1) }}%</div>
      </div>
      <div class="card kpi danger">
        <div class="accent"></div>
        <div class="label">次/差等级单元</div>
        <div class="value">{{ poorCount }}<span class="unit">个</span></div>
        <div class="hint">PCI &lt; 70，需优先养护</div>
      </div>
    </div>

    <div class="grid grid-2" style="margin-top: 16px">
      <div class="card card-pad">
        <div class="section-title">PCI 趋势 <small>5 期检测样例（data/perception/detection_2025.csv）</small></div>
        <ChartCard :option="trendOption" height="280px" />
      </div>
      <div class="card card-pad">
        <div class="section-title">病害 Top3 <small>已确认巡查明细按记录数统计</small></div>
        <ChartCard :option="topOption" height="280px" />
      </div>
    </div>

    <div class="card card-pad" style="margin-top: 16px">
      <div class="section-title">
        <span>路段单元着色 <small>按线性参照排序，点击查看节点历史</small></span>
        <div class="legend">
          <span v-for="level in ['优', '良', '中', '次', '差']" :key="level"><i :style="{ background: levelColor[level] }"></i>{{ level }}</span>
        </div>
      </div>
      <div class="unit-strip">
        <el-tooltip v-for="el in sortedElements" :key="el.element_id" placement="top" :show-after="120">
          <template #content>
            <div class="tip-title">{{ el.element_id }}</div>
            <div>{{ el.stk_range }} · {{ typeLabel(el.component_type) }}</div>
            <div>PCI {{ el.pci }}（{{ el.pci_level }}）</div>
          </template>
          <div class="unit" :style="{ background: levelColor[el.pci_level] || '#cbd5e1' }" @click="openElement(el)"></div>
        </el-tooltip>
      </div>
      <div class="strip-foot">
        <span>0 km</span>
        <span>路线长度 {{ currentRoute?.length_km ?? '—' }} km</span>
        <span>{{ currentRoute?.end_stk || '—' }}</span>
      </div>
    </div>

    <div class="card card-pad unit-card">
      <div class="toolbar">
        <el-select v-model="routeCode" size="small" style="width: 200px" @change="load">
          <el-option v-for="r in routes" :key="r.route_code" :value="r.route_code" :label="`${r.route_code} ${r.route_name || ''}`" />
        </el-select>
        <el-select v-model="filterType" size="small" placeholder="构件类型" clearable style="width: 140px">
          <el-option label="路段单元" value="PAVEMENT" />
          <el-option label="桥梁" value="BRIDGE" />
          <el-option label="涵洞" value="CULVERT" />
          <el-option label="边坡" value="SLOPE" />
        </el-select>
        <el-select v-model="filterLevel" size="small" placeholder="PCI 等级" clearable style="width: 120px">
          <el-option v-for="level in ['优', '良', '中', '次', '差']" :key="level" :label="level" :value="level" />
        </el-select>
        <el-input v-model="keyword" size="small" clearable placeholder="element_id / 桩号" style="width: 220px" />
        <span class="muted">共 {{ filteredElements.length }} 个单元</span>
      </div>
      <el-table :data="filteredElements" size="small" height="340" class="unit-table" @row-click="openElement">
        <el-table-column prop="element_id" label="模型节点编码" min-width="200" show-overflow-tooltip>
          <template #default="{ row }"><span class="mono">{{ row.element_id }}</span></template>
        </el-table-column>
        <el-table-column prop="route_code" label="路线" width="68" />
        <el-table-column prop="stk_range" label="桩号区间" min-width="128" show-overflow-tooltip />
        <el-table-column label="构件类型" min-width="84">
          <template #default="{ row }">{{ typeLabel(row.component_type) }}</template>
        </el-table-column>
        <el-table-column label="PCI" width="72" sortable :sort-method="(a, b) => a.pci - b.pci">
          <template #default="{ row }">
            <b :style="{ color: levelColor[row.pci_level] }">{{ row.pci }}</b>
          </template>
        </el-table-column>
        <el-table-column label="等级" width="74" align="center">
          <template #default="{ row }">
            <span
              class="level-pill"
              :style="{ color: levelColor[row.pci_level], background: `${levelColor[row.pci_level]}14` }"
            >{{ row.pci_level }}</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" min-width="84">
          <template #default="{ row }">
            <el-button link type="primary" @click.stop="openElement(row)">查看历史</el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <el-drawer v-model="drawer" size="680px" :title="selected?.element?.element_id || '节点详情'">
      <template v-if="selected">
        <div class="drawer-head">
          <div class="drawer-metrics">
            <div><label>PCI</label><b :style="{ color: levelColor[selected.pci_level] }">{{ selected.element.pci_value }}</b><span>{{ selected.pci_level }}</span></div>
            <div><label>构件</label><b>{{ typeLabel(selected.element.component_type) }}</b><span>序号 {{ selected.element.seq }}</span></div>
            <div><label>桩号</label><b class="small">{{ selected.element.start_stk }} - {{ selected.element.end_stk }}</b><span>{{ selected.element.route_code }}</span></div>
            <div><label>线性参照</label><b class="small">{{ selected.element.lrs_start }} → {{ selected.element.lrs_end }}</b><span>米</span></div>
          </div>
        </div>
        <div class="drawer-section">GeoJSON LineString</div>
        <div class="geo mono">{{ geoText }}</div>
        <div class="drawer-section">病害 Top3</div>
        <div class="tag-group">
          <el-tag v-for="item in selected.top_distress" :key="item.type" type="warning" effect="plain">{{ item.type }} × {{ item.count }}</el-tag>
          <span v-if="!selected.top_distress?.length" class="muted">暂无已确认病害</span>
        </div>
        <div class="drawer-section">历史病害明细</div>
        <el-table :data="history.items" size="small" max-height="220" empty-text="暂无历史病害">
          <el-table-column prop="record_id" label="巡查记录" width="150" show-overflow-tooltip>
            <template #default="{ row }">
              <el-link type="primary" :underline="false" @click="openRecord(row.record_id)">{{ row.record_id }}</el-link>
            </template>
          </el-table-column>
          <el-table-column prop="distress_type" label="类型" width="88" />
          <el-table-column prop="severity" label="严重度" width="76">
            <template #default="{ row }"><StatusTag :value="row.severity" kind="severity" /></template>
          </el-table-column>
          <el-table-column prop="stk" label="桩号" width="92" />
          <el-table-column prop="confirmed_at" label="确认时间" min-width="140" />
        </el-table>
        <div class="drawer-section">关联工单</div>
        <el-table :data="history.work_orders" size="small" empty-text="暂无工单">
          <el-table-column prop="order_no" label="工单号" min-width="150">
            <template #default="{ row }">
              <el-link type="primary" :underline="false" @click="openOrder(row.order_no)">{{ row.order_no }}</el-link>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="86"><template #default="{ row }"><StatusTag :value="row.status" kind="order" /></template></el-table-column>
          <el-table-column prop="finished_at" label="完工时间" min-width="140" />
        </el-table>
        <div class="drawer-section">关联养护建议</div>
        <el-table :data="history.plans" size="small" empty-text="暂无建议">
          <el-table-column prop="plan_no" label="建议号" min-width="160" />
          <el-table-column prop="suggestion" label="建议内容" min-width="220" show-overflow-tooltip />
          <el-table-column label="状态" width="86"><template #default="{ row }"><StatusTag :value="row.status" kind="plan" /></template></el-table-column>
        </el-table>
      </template>
    </el-drawer>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import PageHead from '../components/PageHead.vue'
import ChartCard from '../components/ChartCard.vue'
import StatusTag from '../components/StatusTag.vue'
import { analyticsApi, routeApi } from '../api'

const route = useRoute()
const router = useRouter()

/** 跳转到巡查工作台，按记录号搜索 */
function openRecord(recordId) {
  router.push({ path: '/workbench', query: { keyword: recordId } })
}
/** 跳转到工单中心，按工单号搜索 */
function openOrder(orderNo) {
  router.push({ path: '/orders', query: { keyword: orderNo } })
}
const routes = ref([])
const routeCode = ref('X101')
const loading = ref(false)
const data = reactive({})
const filterType = ref('')
const filterLevel = ref('')
const keyword = ref('')
const drawer = ref(false)
const selected = ref(null)
const history = reactive({ items: [], work_orders: [], plans: [] })
const levelColor = { 优: '#12805a', 良: '#7d9438', 中: '#b3701a', 次: '#c05f2b', 差: '#c0392b' }

const scopeLabel = computed(() => {
  const overview = (data.route_overviews || []).find((item) => item.route_code === routeCode.value)
  return overview ? `${overview.route} · ${overview.pavement_units} 个路段单元` : ''
})
const currentRoute = computed(() => routes.value.find((item) => item.route_code === routeCode.value))
const topDistress = computed(() => data.top_distress || [])
const sortedElements = computed(() => [...(data.elements || [])].sort((a, b) => a.lrs_start - b.lrs_start))
const delta = computed(() => {
  const trend = data.pci_trend || []
  if (trend.length < 2) return 0
  return Number((trend[trend.length - 1].pci - trend[trend.length - 2].pci).toFixed(1))
})
const poorCount = computed(() => (data.elements || []).filter((el) => el.pci < 70).length)
const filteredElements = computed(() => (data.elements || []).filter((el) => {
  if (filterType.value && el.component_type !== filterType.value) return false
  if (filterLevel.value && el.pci_level !== filterLevel.value) return false
  if (keyword.value && !`${el.element_id} ${el.stk_range}`.includes(keyword.value.trim())) return false
  return true
}))
const geoText = computed(() => {
  const coords = selected.value?.element?.geometry?.coordinates
  if (!coords?.length) return '暂无几何数据'
  return coords.map((pair) => `[${pair[0].toFixed(6)}, ${pair[1].toFixed(6)}]`).join('  →  ')
})

const trendOption = computed(() => ({
  grid: { left: 46, right: 22, top: 24, bottom: 30 },
  tooltip: { trigger: 'axis' },
  xAxis: { type: 'category', data: (data.pci_trend || []).map((item) => item.date.slice(5)), axisLabel: { color: '#7b8a9e' } },
  yAxis: { type: 'value', min: 60, max: 100, splitLine: { lineStyle: { color: '#eef2f7' } }, axisLabel: { color: '#7b8a9e' } },
  series: [{
    type: 'line', smooth: true, symbolSize: 7,
    data: (data.pci_trend || []).map((item) => item.pci),
    lineStyle: { width: 3, color: '#2f6b9d' },
    itemStyle: { color: '#2f6b9d' },
    areaStyle: { color: { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: 'rgba(47,107,157,0.22)' }, { offset: 1, color: 'rgba(47,107,157,0.02)' }] } }
  }]
}))

const topOption = computed(() => ({
  grid: { left: 78, right: 30, top: 18, bottom: 24 },
  tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
  xAxis: { type: 'value', splitLine: { lineStyle: { color: '#eef2f7' } }, axisLabel: { color: '#7b8a9e' } },
  yAxis: { type: 'category', data: [...topDistress.value].reverse().map((item) => item.type), axisLabel: { color: '#475467' } },
  series: [{
    type: 'bar', barWidth: '44%',
    data: [...topDistress.value].reverse().map((item) => item.count),
    label: { show: true, position: 'right', color: '#667085' },
    itemStyle: { borderRadius: [0, 5, 5, 0], color: { type: 'linear', x: 0, y: 0, x2: 1, y2: 0, colorStops: [{ offset: 0, color: '#d9a35f' }, { offset: 1, color: '#b3701a' }] } }
  }]
}))

function typeLabel(type) {
  return { PAVEMENT: '路段单元', BRIDGE: '桥梁', CULVERT: '涵洞', SLOPE: '边坡' }[type] || type
}

async function load() {
  loading.value = true
  try {
    Object.assign(data, await analyticsApi.pci({ route_code: routeCode.value }))
  } finally {
    loading.value = false
  }
}

async function openElement(row) {
  const elementId = row.element_id
  const [detail, hist] = await Promise.all([routeApi.detail(elementId), routeApi.history(elementId)])
  selected.value = detail
  Object.assign(history, hist)
  drawer.value = true
}

onMounted(async () => {
  routes.value = await routeApi.list()
  if (route.query.route) routeCode.value = String(route.query.route)
  if (route.query.element) {
    const elementId = String(route.query.element)
    routeCode.value = elementId.split('-')[0] || 'X101'
  }
  await load()
  if (route.query.element) {
    const found = (data.elements || []).find((el) => el.element_id === route.query.element)
    if (found) await openElement(found)
  }
})
</script>

<style scoped>
.kpi .value.small { font-size: 24px; }
.kpi .value.up { color: #12805a; }
.kpi .value.down { color: #c0392b; }
.legend { display: flex; gap: 12px; font-size: 12px; color: #667085; }
.legend span { display: inline-flex; align-items: center; gap: 5px; }
.legend i { width: 9px; height: 9px; border-radius: 2px; display: inline-block; }
.level-pill {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 36px;
  height: 22px;
  padding: 0 9px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.2px;
}
.unit-strip { display: flex; gap: 2px; height: 32px; border-radius: 8px; overflow: hidden; background: #f1f5f9; padding: 3px; }
.unit { flex: 1; min-width: 2px; border-radius: 2px; cursor: pointer; transition: transform 0.12s, filter 0.12s; }
.unit:hover { transform: scaleY(1.35); filter: brightness(0.88); }
.tip-title { font-weight: 600; margin-bottom: 3px; }
.strip-foot { display: flex; justify-content: space-between; color: #94a3b8; font-size: 11px; margin-top: 8px; }
.drawer-head { background: #f8fafc; border: 1px solid #e8edf3; border-radius: 10px; padding: 14px; }
.drawer-metrics { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
.drawer-metrics label { display: block; color: #94a3b8; font-size: 11px; margin-bottom: 4px; }
.drawer-metrics b { font-size: 20px; display: block; color: #0f2744; }
.drawer-metrics b.small { font-size: 12px; line-height: 1.6; }
.drawer-metrics span { color: #8a99ad; font-size: 11px; }
.drawer-section { font-size: 12px; font-weight: 600; color: #64748b; margin: 20px 0 10px; border-left: 3px solid #2f6b9d; padding-left: 8px; }
.geo { background: #0f2744; color: #a7d3f5; border-radius: 8px; padding: 10px 12px; line-height: 1.8; word-break: break-all; }
/* 底部单元表格：收紧卡片内边距、工具栏间距与行高 */
.unit-card { margin-top: 12px; padding: 12px 14px; position: relative; }
/* 单元表在固定高度内滚动：底部渐隐，避免最后一行被硬切 */
.unit-card::after {
  content: "";
  position: absolute;
  left: 1px;
  right: 1px;
  bottom: 1px;
  height: 18px;
  border-radius: 0 0 var(--radius) var(--radius);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0), rgba(255, 255, 255, 0.9));
  pointer-events: none;
  z-index: 4;
}
.unit-card .toolbar { margin-bottom: 8px; gap: 8px; }
.unit-card :deep(.el-table__header th.el-table__cell),
.unit-card :deep(.el-table__body td.el-table__cell) { padding: 2px 0; }
.unit-card :deep(.el-table .cell) { padding-left: 6px; padding-right: 6px; line-height: 20px; }
.unit-card :deep(.el-tag--small) { height: 20px; padding: 0 5px; }
</style>
