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
        <div><b>{{ counts.records ?? 0 }}</b><span>巡查记录总数</span></div>
        <div><b>{{ loop.loop_rate_percent ?? 0 }}<em>%</em></b><span>近 30 天中/重工单闭环率</span></div>
        <div><b>{{ loop.lead_time_hours ?? 0 }}<em>h</em></b><span>贯通时延中位数</span></div>
        <div><b>{{ counts.pending_records ?? 0 }}</b><span>待处理巡查记录</span></div>
        <div><b>{{ counts.open_orders ?? 0 }}</b><span>未完工工单</span></div>
      </div>
    </section>

    <div class="grid grid-5" style="margin-top: 16px">
      <div class="card kpi">
        <div class="accent"></div>
        <div class="label">本月巡查量</div>
        <div class="value">{{ counts.month_records ?? 0 }}<span class="unit">条</span></div>
        <div class="hint">今日新增 {{ counts.today_records ?? 0 }} 条</div>
      </div>
      <div class="card kpi success">
        <div class="accent"></div>
        <div class="label">已确认入库</div>
        <div class="value">{{ counts.confirmed_records ?? 0 }}<span class="unit">条</span></div>
        <div class="hint">挂接率 {{ counts.attach_rate_percent ?? 0 }}%</div>
      </div>
      <div class="card kpi warning">
        <div class="accent"></div>
        <div class="label">人工介入待办</div>
        <div class="value">{{ counts.manual_records ?? 0 }}<span class="unit">条</span></div>
        <div class="hint">低置信度 / R2 / R4</div>
      </div>
      <div class="card kpi">
        <div class="accent"></div>
        <div class="label">待审核建议</div>
        <div class="value">{{ counts.pending_plans ?? 0 }}<span class="unit">条</span></div>
        <div class="hint">审核通过后生成工单</div>
      </div>
      <div class="card kpi danger">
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
      <div class="card card-pad">
        <div class="section-title">路线风险概览 <small>PCI 等级分布</small></div>
        <div v-for="route in data.route_risk" :key="route.route_code" class="route-row">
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
        <div class="section-title">低 PCI 路段 <small>PCI &lt; 70，优先安排养护</small></div>
        <el-table :data="data.low_pci_elements || []" size="small" height="270" @row-click="openElement">
          <el-table-column prop="element_id" label="模型节点" min-width="200" show-overflow-tooltip />
          <el-table-column prop="route_code" label="路线" width="80" />
          <el-table-column prop="stk_range" label="桩号区间" width="140" />
          <el-table-column label="PCI" width="90">
            <template #default="{ row }">
              <b :style="{ color: pciColor(row.pci) }">{{ row.pci }}</b>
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
        <div v-for="item in data.recent_orders" :key="item.order_no" class="feed">
          <div class="feed-dot" :class="{ ok: item.status === 1 }"></div>
          <div class="feed-main">
            <div class="feed-title"><span class="mono">{{ item.order_no }}</span><StatusTag :value="item.status" kind="order" /></div>
            <div class="feed-sub">{{ item.element_id }} · 严重度 {{ item.severity }} · {{ item.finished_at || '未完工' }}</div>
          </div>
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
const levelColor = { 优: '#16a34a', 良: '#65a30d', 中: '#d97706', 次: '#ea580c', 差: '#dc2626' }

const monthlyOption = computed(() => ({
  grid: { left: 42, right: 16, top: 18, bottom: 28 },
  tooltip: { trigger: 'axis' },
  xAxis: {
    type: 'category',
    data: (data.monthly_records || []).map((item) => item.month.slice(2)),
    axisLine: { lineStyle: { color: '#dbe4ef' } },
    axisLabel: { color: '#6b7a90' }
  },
  yAxis: { type: 'value', splitLine: { lineStyle: { color: '#eef2f7' } }, axisLabel: { color: '#6b7a90' } },
  series: [{
    type: 'bar',
    barWidth: '46%',
    data: (data.monthly_records || []).map((item) => item.records),
    itemStyle: { borderRadius: [5, 5, 0, 0], color: { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: '#3b9dff' }, { offset: 1, color: '#1677ff' }] } }
  }]
}))

const riskOption = computed(() => ({
  grid: { left: 52, right: 20, top: 34, bottom: 30 },
  legend: { top: 0, textStyle: { color: '#6b7a90' } },
  tooltip: { trigger: 'axis' },
  xAxis: { type: 'category', data: (data.route_risk || []).map((item) => item.route_code), axisLabel: { color: '#6b7a90' } },
  yAxis: { type: 'value', min: 50, max: 100, splitLine: { lineStyle: { color: '#eef2f7' } }, axisLabel: { color: '#6b7a90' } },
  series: [
    { name: 'PCI 均值', type: 'bar', barWidth: '28%', data: (data.route_risk || []).map((item) => item.pci_avg), itemStyle: { color: '#1677ff', borderRadius: [4, 4, 0, 0] } },
    { name: 'PCI 最低值', type: 'bar', barWidth: '28%', data: (data.route_risk || []).map((item) => item.pci_min), itemStyle: { color: '#f97316', borderRadius: [4, 4, 0, 0] } }
  ]
}))

function pciColor(value) {
  if (value >= 90) return '#16a34a'
  if (value >= 80) return '#65a30d'
  if (value >= 70) return '#d97706'
  if (value >= 60) return '#ea580c'
  return '#dc2626'
}

async function load() {
  loading.value = true
  try {
    Object.assign(data, await dashboardApi.overview())
  } finally {
    loading.value = false
  }
}

function openRecord(item) {
  router.push({ path: '/workbench', query: { record: item.record_id } })
}

function openElement(row) {
  router.push({ path: '/analysis', query: { element: row.element_id } })
}

onMounted(load)
</script>

<style scoped>
.hero { margin-top: 2px; }
.hero-top { display: flex; justify-content: space-between; align-items: flex-start; position: relative; z-index: 2; gap: 20px; }
.hero-badges { display: flex; gap: 8px; flex-wrap: wrap; }
.hero-badges span { border: 1px solid rgba(255,255,255,0.18); background: rgba(255,255,255,0.08); border-radius: 999px; padding: 4px 10px; font-size: 12px; color: #cfe6f7; }
.hero-metrics { display: flex; gap: 48px; margin-top: 18px; position: relative; z-index: 2; flex-wrap: wrap; }
.hero-metrics div { min-width: 120px; }
.hero-metrics b { font-size: 28px; display: block; letter-spacing: 0.3px; }
.hero-metrics em { font-style: normal; font-size: 14px; color: #9fc3de; margin-left: 2px; }
.hero-metrics span { font-size: 12px; color: #9fc3de; }
.route-row { display: flex; align-items: center; gap: 14px; padding: 12px 0; border-bottom: 1px dashed #eef2f7; }
.route-row:last-child { border-bottom: none; }
.route-main { width: 42%; min-width: 200px; }
.route-name strong { color: #0f2744; margin-right: 8px; }
.route-name span { color: #475467; font-size: 13px; }
.route-meta { display: flex; gap: 12px; color: #8a99ad; font-size: 12px; margin-top: 5px; }
.route-meta b { color: #1677ff; }
.dist { display: flex; gap: 10px; flex-wrap: wrap; font-size: 12px; color: #667085; }
.dist-item { display: inline-flex; align-items: center; gap: 4px; }
.dist-item i { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
.feed { display: flex; align-items: center; gap: 12px; padding: 11px 4px; border-bottom: 1px dashed #eef2f7; cursor: pointer; border-radius: 8px; }
.feed:hover { background: #f8fbff; }
.feed:last-child { border-bottom: none; }
.feed-dot { width: 8px; height: 8px; border-radius: 50%; background: #94a3b8; flex: 0 0 8px; }
.feed-dot.warn { background: #f59e0b; }
.feed-dot.ok { background: #16a34a; }
.feed-main { flex: 1; min-width: 0; }
.feed-title { display: flex; align-items: center; gap: 10px; font-size: 13px; }
.feed-sub { color: #8a99ad; font-size: 12px; margin-top: 3px; }
</style>
