<template>
  <div class="page" v-loading="loading">
    <PageHead title="运营看板" sub="闭环率、贯通时延与待办全部由数据库时间戳自动计算，不依赖人工填报。">
      <el-button :icon="Refresh" :loading="loading" @click="load">刷新数据</el-button>
    </PageHead>

    <section class="hero">
      <div class="hero-top">
        <div>
          <h2>甘谷县公路养护管理站 · 今日运行概览</h2>
          <p>监测 {{ data.generated_at || '-' }} · 3 条县道 / 443 个模型节点 / 近 12 个月巡查趋势</p>
        </div>
        <div class="hero-badges">
          <span>LLM {{ knowledge.llm_enabled ? '已接入' : '未配置 · 抽取式降级' }}</span>
          <span>知识片段 {{ knowledge.chunks ?? 0 }}</span>
        </div>
      </div>
      <div class="hero-metrics">
        <div class="clickable" role="button" tabindex="0" title="进入巡查工作台" @click="go('/workbench')" @keyup.enter="go('/workbench')"><b>{{ counts.records ?? 0 }}</b><span>巡查记录总数</span></div>
        <div class="clickable" role="button" tabindex="0" title="进入工单中心查看闭环指标" @click="go('/orders')" @keyup.enter="go('/orders')"><b>{{ loop.loop_rate_percent ?? 0 }}<em>%</em></b><span>近 30 天中/重工单闭环率</span></div>
        <div class="clickable" role="button" tabindex="0" title="进入工单中心" @click="go('/orders')" @keyup.enter="go('/orders')"><b>{{ loop.lead_time_hours ?? 0 }}<em>h</em></b><span>贯通时延中位数</span></div>
        <div class="clickable" role="button" tabindex="0" title="进入巡查工作台" @click="go('/workbench', { status: 0 })" @keyup.enter="go('/workbench', { status: 0 })"><b>{{ counts.pending_records ?? 0 }}</b><span>待处理巡查记录</span></div>
        <div class="clickable" role="button" tabindex="0" title="查看未完工工单" @click="go('/orders', { status: 0 })" @keyup.enter="go('/orders', { status: 0 })"><b>{{ counts.open_orders ?? 0 }}</b><span>未完工工单</span></div>
      </div>
    </section>

    <div class="grid grid-5" style="margin-top: 16px">
      <div class="card kpi clickable" role="button" tabindex="0" title="进入巡查工作台" @click="go('/workbench')" @keyup.enter="go('/workbench')">
        <div class="accent"></div>
        <div class="label">本月巡查量</div>
        <div class="value">{{ counts.month_records ?? 0 }}<span class="unit">条</span></div>
        <div class="hint">今日新增 {{ counts.today_records ?? 0 }} 条</div>
      </div>
      <div class="card kpi success clickable" role="button" tabindex="0" title="查看已确认入库记录" @click="go('/workbench', { status: 2 })" @keyup.enter="go('/workbench', { status: 2 })">
        <div class="accent"></div>
        <div class="label">已确认入库</div>
        <div class="value">{{ counts.confirmed_records ?? 0 }}<span class="unit">条</span></div>
        <div class="hint">挂接率 {{ counts.attach_rate_percent ?? 0 }}%</div>
      </div>
      <div class="card kpi warning clickable" role="button" tabindex="0" title="查看需人工介入的记录" @click="go('/workbench', { need_manual: 1 })" @keyup.enter="go('/workbench', { need_manual: 1 })">
        <div class="accent"></div>
        <div class="label">人工介入待办</div>
        <div class="value">{{ counts.manual_records ?? 0 }}<span class="unit">条</span></div>
        <div class="hint">低置信度 / R2 / R4</div>
      </div>
      <div class="card kpi clickable" role="button" tabindex="0" title="查看待审核养护建议" @click="go('/plans', { status: 0 })" @keyup.enter="go('/plans', { status: 0 })">
        <div class="accent"></div>
        <div class="label">待审核建议</div>
        <div class="value">{{ counts.pending_plans ?? 0 }}<span class="unit">条</span></div>
        <div class="hint">审核通过后生成工单</div>
      </div>
      <div class="card kpi danger clickable" role="button" tabindex="0" title="进入工单中心" @click="go('/orders')" @keyup.enter="go('/orders')">
        <div class="accent"></div>
        <div class="label">近 30 天应派工</div>
        <div class="value">{{ loop.eligible_count ?? 0 }}<span class="unit">单</span></div>
        <div class="hint">已完工 {{ loop.finished_count ?? 0 }} 单</div>
      </div>
    </div>

    <div class="grid grid-2" style="margin-top: 16px">
      <div class="card card-pad">
        <div class="section-title">近 12 个月巡查记录量 <small>SQL 实时统计</small></div>
        <ChartCard :option="monthlyOption" height="290px" />
      </div>
      <div class="card card-pad">
        <div class="section-title">路线 PCI 均值与最低值 <small>JTG 5210-2018 评定</small></div>
        <ChartCard :option="riskOption" height="290px" />
      </div>
    </div>

    <div class="grid grid-2" style="margin-top: 16px">
      <div class="card card-pad route-card">
        <div class="section-title">路线风险概览 <small>PCI 等级分布</small></div>
        <div
          v-for="route in data.route_risk"
          :key="route.route_code"
          class="route-row clickable"
          role="button"
          tabindex="0"
          :title="`查看 ${route.route_code} 路段分析`"
          @click="go('/analysis', { route: route.route_code })"
          @keyup.enter="go('/analysis', { route: route.route_code })"
        >
          <div class="route-main">
            <div class="route-name">
              <strong>{{ route.route_code }}</strong>
              <span>{{ route.route_name }}</span>
            </div>
            <div class="route-meta">
              <span>{{ route.length_km }} km</span>
              <span>均值 <b>{{ route.pci_avg ?? '-' }}</b></span>
              <span>最低 <b>{{ route.pci_min ?? '-' }}</b></span>
            </div>
          </div>
          <div class="dist">
            <span v-for="level in ['优', '良', '中', '次', '差']" :key="level" class="dist-item">
              <i :style="{ background: levelColor[level] }"></i>{{ level }} {{ route.distribution?.[level] ?? 0 }}
            </span>
          </div>
        </div>
      </div>
      <div class="card card-pad">
        <div class="section-title">低 PCI 路段 <small>点击行查看该单元详情</small></div>
        <el-table :data="data.low_pci_elements || []" size="small" max-height="252" row-class-name="clickable-row" @row-click="openElement">
          <el-table-column prop="element_id" label="模型节点" min-width="200" show-overflow-tooltip />
          <el-table-column prop="route_code" label="路线" width="80" />
          <el-table-column prop="stk_range" label="桩号区间" width="140" />
          <el-table-column label="PCI" width="90" align="right">
            <template #default="{ row }">
              <b class="pci-value" :style="{ color: pciColor(row.pci) }">{{ row.pci }}</b>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </div>

    <div class="grid grid-2" style="margin-top: 16px">
      <div class="card card-pad">
        <div class="section-title">最近巡查动态 <small>点击记录进入工作台</small></div>
        <div v-for="item in data.recent_records" :key="item.record_id" class="feed" @click="openRecord(item)">
          <div class="feed-dot" :class="{ warn: item.need_manual }"></div>
          <div class="feed-main">
            <div class="feed-title"><span class="mono">{{ item.record_id }}</span><StatusTag :value="item.status" kind="record" /></div>
            <div class="feed-sub">{{ item.route_code }} · {{ item.stk || '桩号缺失' }} · {{ item.inspect_time }}</div>
          </div>
          <el-icon><ArrowRight /></el-icon>
        </div>
      </div>
      <div class="card card-pad">
        <div class="section-title">最近工单 <small>派发 → 完工 → 回执</small></div>
        <div
          v-for="item in data.recent_orders"
          :key="item.order_no"
          class="feed"
          :title="`在工单中心查看 ${item.order_no}`"
          @click="openOrder(item)"
        >
          <div class="feed-dot" :class="{ ok: item.status === 1 }"></div>
          <div class="feed-main">
            <div class="feed-title"><span class="mono">{{ item.order_no }}</span><StatusTag :value="item.status" kind="order" /></div>
            <div class="feed-sub">{{ item.element_id }} · 严重度 {{ item.severity }} · {{ item.finished_at || '未完工' }}</div>
          </div>
          <el-icon><ArrowRight /></el-icon>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Refresh } from '@element-plus/icons-vue'
import PageHead from '../components/PageHead.vue'
import ChartCard from '../components/ChartCard.vue'
import StatusTag from '../components/StatusTag.vue'
import { dashboardApi } from '../api'

const router = useRouter()
const loading = ref(false)
const data = reactive({})
const counts = computed(() => data.counts || {})
const loop = computed(() => data.loop || {})
const knowledge = computed(() => data.knowledge || {})
const levelColor = { 优: '#12805a', 良: '#7d9438', 中: '#b3701a', 次: '#c05f2b', 差: '#c0392b' }

const monthlyOption = computed(() => ({
  grid: { left: 44, right: 18, top: 22, bottom: 26 },
  tooltip: { trigger: 'axis', borderColor: '#e8edf3', textStyle: { color: '#1b2634', fontSize: 12 } },
  xAxis: {
    type: 'category',
    data: (data.monthly_records || []).map((item) => item.month.slice(2)),
    axisLine: { lineStyle: { color: '#e3e9f0' } },
    axisTick: { show: false },
    axisLabel: { color: '#8593a5', fontSize: 11 }
  },
  yAxis: {
    type: 'value',
    splitLine: { lineStyle: { color: '#eff3f8' } },
    axisLabel: { color: '#8593a5', fontSize: 11 }
  },
  series: [{
    type: 'bar',
    barWidth: '46%',
    data: (data.monthly_records || []).map((item) => item.records),
    itemStyle: {
      borderRadius: [4, 4, 0, 0],
      color: { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: '#74a3c6' }, { offset: 1, color: '#2f6b9d' }] }
    },
    emphasis: { itemStyle: { color: '#27587f' } }
  }]
}))

const riskOption = computed(() => ({
  grid: { left: 48, right: 20, top: 36, bottom: 28 },
  legend: { top: 0, right: 0, itemWidth: 9, itemHeight: 9, itemGap: 14, textStyle: { color: '#6b7c92', fontSize: 11 } },
  tooltip: { trigger: 'axis', borderColor: '#e8edf3', textStyle: { color: '#1b2634', fontSize: 12 } },
  xAxis: {
    type: 'category',
    data: (data.route_risk || []).map((item) => item.route_code),
    axisLine: { lineStyle: { color: '#e3e9f0' } },
    axisTick: { show: false },
    axisLabel: { color: '#8593a5', fontSize: 11 }
  },
  yAxis: {
    type: 'value',
    min: 50,
    max: 100,
    splitLine: { lineStyle: { color: '#eff3f8' } },
    axisLabel: { color: '#8593a5', fontSize: 11 }
  },
  series: [
    { name: 'PCI 均值', type: 'bar', barWidth: '26%', data: (data.route_risk || []).map((item) => item.pci_avg), itemStyle: { color: '#2f6b9d', borderRadius: [4, 4, 0, 0] } },
    { name: 'PCI 最低值', type: 'bar', barWidth: '26%', data: (data.route_risk || []).map((item) => item.pci_min), itemStyle: { color: '#d08653', borderRadius: [4, 4, 0, 0] } }
  ]
}))

function pciColor(value) {
  if (value >= 90) return '#12805a'
  if (value >= 80) return '#7d9438'
  if (value >= 70) return '#b3701a'
  if (value >= 60) return '#c05f2b'
  return '#c0392b'
}

async function load() {
  loading.value = true
  try {
    Object.assign(data, await dashboardApi.overview())
  } finally {
    loading.value = false
  }
}

function go(path, query = {}) {
  router.push({ path, query })
}

function openRecord(item) {
  go('/workbench', { record: item.record_id })
}

function openElement(row) {
  go('/analysis', { element: row.element_id })
}

function openOrder(item) {
  go('/orders', { keyword: item.order_no })
}

onMounted(load)
</script>

<style scoped>
.hero { margin-top: 0; }
.hero-top { display: flex; justify-content: space-between; align-items: flex-start; position: relative; z-index: 2; gap: 20px; flex-wrap: wrap; }
.hero-badges { display: flex; gap: 8px; flex-wrap: wrap; }
.hero-badges span {
  border: 1px solid rgba(255, 255, 255, 0.16);
  background: rgba(255, 255, 255, 0.09);
  backdrop-filter: blur(6px);
  border-radius: 999px;
  padding: 5px 11px;
  font-size: 11.5px;
  color: #d3e7f6;
  letter-spacing: 0.2px;
}
.hero-metrics div { min-width: 118px; }
.hero-metrics em { font-style: normal; font-size: 13px; color: #9dbdd6; margin-left: 3px; }
.hero-metrics span { display: block; margin-top: 1px; }

/* 看板全页可点击：键盘可达、悬停反馈 */
.clickable { cursor: pointer; }
.hero-metrics .clickable { padding: 4px 8px; margin: -4px -8px; border-radius: 8px; transition: background-color var(--dur) var(--ease); }
.hero-metrics .clickable:hover { background: rgba(255, 255, 255, 0.13); }
.hero-metrics .clickable:focus-visible { outline: 2px solid #9dbdd6; outline-offset: 1px; }
.card.kpi.clickable { transition: transform var(--dur) var(--ease), box-shadow var(--dur) var(--ease); }
.card.kpi.clickable:hover { transform: translateY(-2px); box-shadow: 0 10px 22px rgba(30, 63, 95, 0.13); }
.card.kpi.clickable:focus-visible { outline: 2px solid var(--brand-500); outline-offset: 2px; }
.route-row.clickable { padding-left: 8px; padding-right: 8px; margin: 0 -8px; border-radius: 8px; transition: background-color var(--dur) var(--ease); }
.route-row.clickable:hover { background: var(--brand-50); }
.route-row.clickable:focus-visible { outline: 2px solid var(--brand-500); outline-offset: -2px; }
:deep(.clickable-row) { cursor: pointer; }

.route-card { display: flex; flex-direction: column; }
.route-card .section-title { flex: none; }
.route-row {
  display: flex;
  flex: 1;
  min-height: 58px;
  align-items: center;
  gap: 14px;
  padding: 10px 2px;
  border-bottom: 1px solid #f1f5f9;
}
.route-row:last-child { border-bottom: none; }
.route-main { width: 42%; min-width: 200px; }
.route-name strong { color: var(--text); margin-right: 8px; font-size: 13.5px; letter-spacing: 0.2px; }
.route-name span { color: var(--text-2); font-size: 12.5px; }
.route-meta { display: flex; gap: 12px; color: var(--muted); font-size: 12px; margin-top: 5px; }
.route-meta b { color: var(--brand-600); font-variant-numeric: tabular-nums; }
.dist { display: flex; gap: 10px; flex-wrap: wrap; font-size: 12px; color: var(--text-2); }
.dist-item { display: inline-flex; align-items: center; gap: 5px; }
.dist-item i { width: 7px; height: 7px; border-radius: 50%; display: inline-block; }

.feed {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 11px 8px;
  margin: 0 -8px;
  border-bottom: 1px solid #f1f5f9;
  cursor: pointer;
  border-radius: 8px;
  transition: background-color var(--dur) var(--ease);
}
.feed:hover { background: var(--brand-50); }
.feed:last-child { border-bottom: none; }
.feed-dot { width: 8px; height: 8px; border-radius: 50%; background: #b6c1cf; flex: 0 0 8px; }
.feed-dot.warn { background: #d9a13c; box-shadow: 0 0 0 3px rgba(217, 161, 60, 0.14); }
.feed-dot.ok { background: #12805a; box-shadow: 0 0 0 3px rgba(18, 128, 90, 0.12); }
.feed-main { flex: 1; min-width: 0; }
.feed-title { display: flex; align-items: center; gap: 10px; font-size: 13px; color: var(--text); }
.feed-sub { color: var(--muted); font-size: 12px; margin-top: 3px; }
.feed > .el-icon { color: #b6c1cf; transition: transform var(--dur) var(--ease), color var(--dur) var(--ease); }
.feed:hover > .el-icon { color: var(--brand-500); transform: translateX(2px); }
.pci-value { font-variant-numeric: tabular-nums; font-size: 13px; }
</style>
