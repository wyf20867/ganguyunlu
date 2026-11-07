<template>
  <div class="eval-page">
    <div class="page-head">
      <div>
        <div class="page-head-label">RAG Evaluation</div>
        <div class="page-head-title">问答评估</div>
        <div class="page-head-sub">
          用固定问题检查回答与引用，记录人工评价，对比每次调整的效果。检索测试可独立调用，参数可调。
        </div>
      </div>
      <div class="head-actions">
        <el-badge :value="historyCount" :hidden="!historyCount" type="info">
          <el-button @click="openHistory">
            <el-icon style="margin-right: 4px"><Clock /></el-icon>历史记录
          </el-button>
        </el-badge>
      </div>
    </div>

    <div class="search-layout" :class="{ 'is-folded': !freeOpen }">
      <!-- 左列：检索测试（可折叠） -->
      <div class="col-left">
        <el-card shadow="never" class="param-card" :class="{ 'is-collapsed': !freeOpen }">
          <template #header>
            <div class="card-head collapsible" @click="freeOpen = !freeOpen">
              <span>
                <el-icon><Operation /></el-icon> 检索测试（自由检索 · 参数可调）
                <span v-if="!freeOpen" class="muted fold-hint">已折叠 · 点击展开</span>
              </span>
              <el-icon class="fold-arrow" :class="{ open: freeOpen }"><ArrowDown /></el-icon>
            </div>
          </template>
          <div v-show="freeOpen">
            <el-form label-position="top">
              <el-form-item label="检索问题">
                <el-input
                  v-model="form.question"
                  type="textarea"
                  :rows="4"
                  maxlength="500"
                  show-word-limit
                  placeholder="例如：沥青路面坑槽修补有什么要求？"
                  @keydown.enter.exact.prevent="runSearch"
                />
              </el-form-item>
              <el-form-item label="召回数量 K">
                <el-slider v-model="form.top_k" :min="1" :max="10" show-stops show-input />
              </el-form-item>
              <el-form-item label="检索模式">
                <el-radio-group v-model="form.mode">
                  <el-radio-button value="hybrid">融合</el-radio-button>
                  <el-radio-button value="vector">语义</el-radio-button>
                  <el-radio-button value="keyword">关键词</el-radio-button>
                </el-radio-group>
                <div class="mode-tip muted">{{ modeTip }}</div>
              </el-form-item>
              <el-button
                type="primary"
                size="large"
                :loading="loading"
                :disabled="!form.question.trim()"
                @click="runSearch"
              >
                <el-icon v-if="!loading" style="margin-right: 4px"><Search /></el-icon>
                执行检索
              </el-button>
            </el-form>
          </div>
        </el-card>
      </div>

      <!-- 右：召回结果 -->
      <el-card v-show="freeOpen" shadow="never" class="result-card">
        <template #header>
          <span class="card-head">
            <el-icon><List /></el-icon> 召回结果
            <el-tag v-if="results.length" size="small" effect="plain" style="margin-left: 8px">
              {{ results.length }} 条
            </el-tag>
          </span>
        </template>
        <el-empty
          v-if="!results.length && !loading"
          :image-size="80"
          :description="
            searched
              ? '未召回到候选片段，试试换一种检索模式或调整 K'
              : '输入问题并执行检索，结果将展示在这里'
          "
        />
        <div v-for="(c, i) in results" :key="c.chunk_no" class="hit-item">
          <div class="hit-head">
            <el-tag size="small" type="primary" effect="plain">Top {{ i + 1 }}</el-tag>
            <span class="hit-title">
              {{ c.source_name }}<template v-if="c.clause_no"> · 第 {{ c.clause_no }} 条</template>
            </span>
          </div>
          <div class="hit-scores">
            <el-tag v-if="c.score != null" size="small" effect="plain">融合 {{ c.score }}</el-tag>
            <el-tag v-if="c.vector_score != null" size="small" effect="plain" type="success">语义 {{ c.vector_score }}</el-tag>
            <el-tag v-if="c.bm25_score != null" size="small" effect="plain" type="warning">关键词 {{ c.bm25_score }}</el-tag>
          </div>
          <div class="hit-content">{{ c.content }}</div>
        </div>
      </el-card>
    </div>

    <!-- RAG 评估：评测用例 / 运行记录 -->
    <el-card shadow="never" class="eval-card">
      <template #header>
        <div class="card-head">
          <el-icon><TrendCharts /></el-icon> RAG 评估
        </div>
      </template>

      <div class="eval-desc muted">
        固定问题集逐题判定：检索是否命中预期依据、回答是否有引用支撑、资料外是否诚实拒答，并对比
        hybrid / vector / keyword 三种检索模式。全部本地执行，不调用大模型，不写问答历史。
      </div>

      <div class="eval-warn">
        机器规则全绿仅代表<em>格式与引用合规</em>，不代表答案正确；请结合「有依据」「资料外」与人工复核综合判断。
      </div>

      <!-- 评估进度：含问答时逐题调用大模型，实时展示推进情况 -->
      <div v-if="evalLoading" class="eval-progress">
        <div class="eval-progress-head">
          <span class="eval-progress-title">
            评估进行中：<b>{{ evalProgress.done }}/{{ evalProgress.total || '—' }}</b>
            <span class="muted">已通过 {{ evalProgress.passed }}</span>
          </span>
          <span class="eval-progress-right muted">
            已耗时 {{ Math.round(evalProgress.elapsedMs / 1000) }}s
            <template v-if="etaSec != null"> · 预计剩余约 {{ etaSec }}s</template>
          </span>
        </div>
        <el-progress
          :percentage="progressPct"
          :stroke-width="10"
          :show-text="false"
          :indeterminate="!evalProgress.total"
        />
        <div v-if="evalProgress.current" class="eval-progress-q muted">
          正在评估：{{ evalProgress.current }}
        </div>
      </div>

      <el-tabs v-model="evalTab" class="eval-tabs">
        <!-- 评测用例 -->
        <el-tab-pane label="评测用例" name="cases">
          <div class="case-toolbar">
            <el-button type="primary" size="small" @click="openCaseDialog()">
              <el-icon style="margin-right: 4px"><Plus /></el-icon>新增用例
            </el-button>
            <el-button size="small" :loading="seeding" @click="importSeed">导入示例</el-button>
            <span class="muted case-count">已启用 {{ evalEnabledCount }}/{{ evalCases.length }} 条</span>
            <span class="case-toolbar-right">
              <el-input v-model="evalRunName" size="small" placeholder="运行名称（可选）" class="run-name" />
              <el-radio-group v-model="evalMode" size="small">
                <el-radio-button value="hybrid">融合</el-radio-button>
                <el-radio-button value="vector">语义</el-radio-button>
                <el-radio-button value="keyword">关键词</el-radio-button>
              </el-radio-group>
              <span class="muted">K</span>
              <el-input-number v-model="evalTopK" :min="1" :max="20" size="small" controls-position="right" class="eval-k" />
              <el-checkbox v-model="evalWithAnswer" size="small" title="逐题调用大模型生成回答并校验引用，较慢，运行时会显示进度条">含离线问答</el-checkbox>
              <el-button size="small" :disabled="evalLoading || !evalSelCases.length" @click="runEval('sel')">
                运行选中 ({{ evalSelCases.length }})
              </el-button>
              <el-button type="primary" size="small" :loading="evalLoading" @click="runEval('all')">
                <el-icon v-if="!evalLoading" style="margin-right: 4px"><CaretRight /></el-icon>
                运行全部启用用例
              </el-button>
            </span>
          </div>

          <el-table
            :data="pagedCases"
            size="small"
            border
            class="case-table"
            :row-class-name="({ row }) => (row.enabled ? '' : 'case-row-disabled')"
            @selection-change="(rows) => (evalSelCases = rows)"
            @expand-change="onCaseExpand"
          >
            <el-table-column type="expand">
              <template #default="{ row }">
                <div class="case-expand">
                  <div class="expand-col">
                    <div class="expand-head">
                      <span><el-icon><List /></el-icon> 检索候选（{{ modeLabel }} · K={{ evalTopK }}）</span>
                      <el-button link size="small" :loading="caseHitsLoading[row.id]" @click="fetchCaseHits(row)">
                        刷新召回
                      </el-button>
                    </div>
                    <div v-if="caseHitsLoading[row.id]" class="muted">检索中…</div>
                    <el-empty v-else-if="!caseHits[row.id]?.length" :image-size="50" description="未召回到候选片段，可调整 K / 模式后刷新召回" />
                    <div v-else class="expand-hits">
                      <div v-for="(c, i) in caseHits[row.id]" :key="c.chunk_no" class="hit-item">
                        <div class="hit-head">
                          <el-tag size="small" type="primary" effect="plain">Top {{ i + 1 }}</el-tag>
                          <span class="hit-title">{{ c.source_name }}<template v-if="c.clause_no"> · 第 {{ c.clause_no }} 条</template></span>
                        </div>
                        <div class="hit-content">{{ c.content }}</div>
                      </div>
                    </div>
                  </div>
                </div>
              </template>
            </el-table-column>
            <el-table-column type="selection" width="40" />
            <el-table-column label="#" type="index" width="46" />
            <el-table-column prop="question" label="问题 / 依据" min-width="260">
              <template #default="{ row }">
                <div class="case-question">{{ row.question }}</div>
                <div v-if="row.remark" class="muted case-remark">{{ row.remark }}</div>
              </template>
            </el-table-column>
            <el-table-column label="预期依据" width="120" align="center">
              <template #default="{ row }">
                <el-tag v-if="row.expect_keywords" size="small" type="primary" effect="plain">{{ row.expect_keywords }}</el-tag>
                <el-tag v-else size="small" type="info" effect="plain">有召回即可</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="最低来源要求" width="120" align="center">
              <template #default="{ row }">
                <span v-if="row.min_sources > 0">≥ {{ row.min_sources }} 条依据</span>
                <span v-else class="muted">无需引用</span>
              </template>
            </el-table-column>
            <el-table-column label="状态" width="90" align="center">
              <template #default="{ row }">
                <el-switch :model-value="row.enabled" size="small" @change="(v) => toggleCase(row, v)" />
              </template>
            </el-table-column>
            <el-table-column label="操作" width="170" align="center" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" size="small" @click="runEval('one', row)">运行</el-button>
                <el-button link type="primary" size="small" @click="openCaseDialog(row)">编辑</el-button>
                <el-button link type="danger" size="small" @click="removeCase(row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
          <div class="pager">
            <el-pagination
              v-model:current-page="casePage"
              :page-size="casePageSize"
              :total="evalCases.length"
              layout="total, prev, pager, next"
              small
            />
          </div>
        </el-tab-pane>

        <!-- 运行记录 -->
        <el-tab-pane label="运行记录" name="runs">
          <div class="runs-toolbar">
            <span class="muted">
              共 {{ runs.length }} 次运行<template v-if="compareSel.length === 2">，勾选 2 次可对比</template><template v-else>，勾选 2 次可对比</template>
            </span>
            <el-button size="small" :loading="runsLoading" @click="loadRuns">刷新</el-button>
          </div>

          <el-table
            :data="runs"
            size="small"
            border
            v-loading="runsLoading"
            @selection-change="onCompareSelChange"
          >
            <el-table-column type="selection" width="40" :selectable="canSelectRun" />
            <el-table-column prop="id" label="ID" width="60" />
            <el-table-column label="名称" min-width="170">
              <template #default="{ row }">
                <el-link type="primary" :underline="false" @click="openRun(row)">{{ runTitle(row) }}</el-link>
              </template>
            </el-table-column>
            <el-table-column label="时间" width="110">
              <template #default="{ row }">{{ fmtTime(row.created_at) }}</template>
            </el-table-column>
            <el-table-column prop="mode" label="模式" width="80" align="center" />
            <el-table-column label="命中率" width="80" align="center">
              <template #default="{ row }">{{ pct(row.hit_count, row.total) }}</template>
            </el-table-column>
            <el-table-column label="有依据" width="80" align="center">
              <template #default="{ row }">
                <el-tooltip
                  v-if="!row.with_answer"
                  content="该次运行未开启「含问答」，无法评估有依据。在「评估用例」页勾选「含问答」后运行即可评估"
                  placement="top"
                >
                  <span class="muted">—</span>
                </el-tooltip>
                <span v-else>{{ pct(row.grounded_count, row.total) }}</span>
              </template>
            </el-table-column>
            <el-table-column label="规则通过" width="86" align="center">
              <template #default="{ row }">
                <span :class="row.passed === row.total ? 'rate-good' : 'rate-warn'">{{ pct(row.passed, row.total) }}</span>
              </template>
            </el-table-column>
            <el-table-column label="人工" width="86" align="center">
              <template #default="{ row }">
                <el-tag v-if="row.review === 1" size="small" type="success" effect="light">认可</el-tag>
                <el-tag v-else-if="row.review === 2" size="small" type="danger" effect="light">需改进</el-tag>
                <span v-else class="muted">未评</span>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="236" align="center" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" size="small" @click="openRun(row)">详情</el-button>
                <el-button link type="success" size="small" :disabled="row.review === 1" @click="setReview(row, 1)">认可</el-button>
                <el-button link type="danger" size="small" :disabled="row.review === 2" @click="setReview(row, 2)">需改进</el-button>
                <el-button link type="primary" size="small" :loading="rerunning === row.run_no" @click="rerun(row)">重跑</el-button>
              </template>
            </el-table-column>
          </el-table>

          <!-- 对比视图：勾选两次运行后出现 -->
          <template v-if="compareSel.length === 2">
            <div class="compare-title">对比视图（v{{ appVersion }}）</div>
            <div class="compare-cards" v-if="compareData">
              <div v-for="(r, idx) in compareData.runs" :key="r.run_no" class="compare-card">
                <div class="compare-card-head">{{ idx === 0 ? 'A' : 'B' }} · #{{ r.id }} · {{ fmtTime(r.created_at) }}</div>
                <div class="compare-card-line">模式={{ r.mode }}&nbsp;&nbsp;K={{ r.k }}{{ r.with_answer ? ' · 含问答' : '' }}</div>
                <div class="compare-card-line">
                  命中 {{ pct(r.hit_count, r.total) }}&nbsp;&nbsp;有依据 {{ r.with_answer ? pct(r.grounded_count, r.total) : '—' }}&nbsp;&nbsp;规则通过 {{ pct(r.passed, r.total) }}
                </div>
                <div class="compare-card-line muted">耗时 {{ r.duration_ms ? `${(r.duration_ms / 1000).toFixed(1)}s` : '—' }}</div>
              </div>
            </div>
            <div v-if="compareData" class="compare-flips">
              <template v-if="compareData.flips.length">
                <span class="muted">规则通过题数变化（A→B）：</span>
                <el-tag
                  v-for="f in compareData.flips"
                  :key="f.name"
                  size="small"
                  effect="plain"
                  :type="f.pb > f.pa ? 'success' : 'danger'"
                  class="flip-tag"
                >
                  {{ f.name }}：{{ f.pa }}→{{ f.pb }}
                </el-tag>
              </template>
              <span v-else class="muted">两次运行各规则通过题数完全一致</span>
            </div>
            <el-table v-if="compareData" :data="compareData.rows" size="small" border max-height="480" class="compare-table">
              <el-table-column type="index" label="#" width="46" />
              <el-table-column prop="question" label="问题" min-width="180" show-overflow-tooltip />
              <el-table-column label="A 答案" min-width="280">
                <template #default="{ row }">
                  <span :class="{ 'muted': !row.aText }">{{ row.aText || '—' }}</span>
                </template>
              </el-table-column>
              <el-table-column label="B 答案" min-width="280">
                <template #default="{ row }">
                  <span :class="{ 'muted': !row.bText }">{{ row.bText || '—' }}</span>
                </template>
              </el-table-column>
              <el-table-column label="规则差异" width="160">
                <template #default="{ row }">
                  <template v-if="row.ruleDiff && row.ruleDiff.length">
                    <el-tag
                      v-for="d in row.ruleDiff"
                      :key="d.name"
                      size="small"
                      effect="plain"
                      :type="d.b ? 'success' : 'danger'"
                      class="rule-tag"
                    >
                      {{ d.name }} {{ d.a ? '✓→✗' : '✗→✓' }}
                    </el-tag>
                  </template>
                  <span v-else class="muted">—</span>
                </template>
              </el-table-column>
              <el-table-column label="差异" width="76" align="center">
                <template #default="{ row }">
                  <span :class="row.same ? 'diff-same' : 'diff-diff'">{{ row.same ? '一致' : '不同' }}</span>
                </template>
              </el-table-column>
            </el-table>
          </template>
        </el-tab-pane>
      </el-tabs>

      <!-- 评估空态 -->
      <el-empty
        v-if="evalTab === 'cases' && !evalCases.length"
        :image-size="80"
        description="在「评测用例」中点击「导入示例」或「新增用例」，再运行全部启用用例开始评估"
      />
    </el-card>

    <!-- 用例编辑弹窗 -->
    <el-dialog v-model="caseDialog" :title="editingCase ? '编辑评估用例' : '新增评估用例'" width="560px" :close-on-click-modal="false">
      <el-form :model="caseForm" label-width="110px">
        <el-form-item label="评估问题">
          <el-input v-model="caseForm.question" type="textarea" :rows="3" maxlength="500" show-word-limit />
        </el-form-item>
        <el-form-item label="预期依据">
          <el-input v-model="caseForm.expect_keywords" placeholder="如：坑槽；顿号/逗号分隔多个关键词，留空表示有召回即可" />
        </el-form-item>
        <el-form-item label="最低来源要求">
          <el-input-number v-model="caseForm.min_sources" :min="0" :max="10" controls-position="right" />
          <span class="muted" style="margin-left: 8px">0 表示资料外问题，应拒答</span>
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="caseForm.remark" maxlength="200" placeholder="可选" />
        </el-form-item>
        <el-form-item label="启用">
          <el-switch v-model="caseForm.enabled" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="caseDialog = false">取消</el-button>
        <el-button type="primary" :loading="caseSaving" @click="saveCase">保存</el-button>
      </template>
    </el-dialog>

    <!-- 历史记录抽屉 -->
    <el-drawer v-model="histDrawer" title="评估历史记录" size="520px">
      <el-table :data="runs" size="small" v-loading="runsLoading">
        <el-table-column prop="run_no" label="编号" width="160">
          <template #default="{ row }"><span class="mono">{{ row.run_no }}</span></template>
        </el-table-column>
        <el-table-column label="通过" width="90" align="center">
          <template #default="{ row }">{{ row.passed }}/{{ row.total }}</template>
        </el-table-column>
        <el-table-column label="时间" width="110">
          <template #default="{ row }">{{ fmtTime(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="80" align="center">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="openRun(row)">详情</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-drawer>

    <!-- 运行详情弹窗 -->
    <el-dialog v-model="runDialog" title="评估运行详情" width="920px">
      <div v-if="currentRun" class="run-meta muted">
        {{ currentRun.run_no }} · K={{ currentRun.k }}{{ currentRun.with_answer ? ' · 含离线问答' : '' }} ·
        通过 <b>{{ currentRun.passed }}/{{ currentRun.total }}</b> · 检索命中 {{ currentRun.hit_count }}
        <template v-if="currentRun.with_answer"> · 有依据 {{ currentRun.grounded_count }}</template>
      </div>
      <el-table :data="currentRun?.detail || []" size="small" border max-height="480">
        <el-table-column type="index" label="#" width="46" />
        <el-table-column prop="question" label="问题" min-width="200" show-overflow-tooltip />
        <el-table-column label="检索命中" width="90" align="center">
          <template #default="{ row }">
            <span :class="row.hit ? 'verdict-ok' : 'verdict-bad'">{{ row.hit ? '✅' : '❌' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="有依据" width="90" align="center">
          <template #default="{ row }">
            <span v-if="row.grounded == null" class="muted">—</span>
            <span v-else :class="row.grounded ? 'verdict-ok' : 'verdict-bad'">{{ row.grounded ? '✅' : '❌' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="机器规则" min-width="180">
          <template #default="{ row }">
            <template v-if="row.rules && row.rules.length">
              <el-tag
                v-for="r in row.rules"
                :key="r.name"
                size="small"
                effect="plain"
                :type="r.ok ? 'success' : 'danger'"
                class="rule-tag"
              >
                {{ r.ok ? '✓' : '✗' }} {{ r.name }}
              </el-tag>
            </template>
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="Top1" min-width="150" show-overflow-tooltip>
          <template #default="{ row }">{{ row.top1 || '—' }}</template>
        </el-table-column>
        <el-table-column label="结论" width="80" align="center">
          <template #default="{ row }">
            <el-tag :type="row.passed ? 'success' : 'danger'" size="small">{{ row.passed ? '通过' : '未过' }}</el-tag>
          </template>
        </el-table-column>
      </el-table>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Clock, Operation, ArrowDown, Search, List, TrendCharts, Plus, CaretRight,
} from '@element-plus/icons-vue'
import { knowledgeApi, platformApi } from '../api'

// ---------- 检索测试 ----------
const freeOpen = ref(true)
const form = reactive({ question: '沥青路面坑槽修补有哪些要求？', top_k: 5, mode: 'hybrid' })
const loading = ref(false)
const searched = ref(false)
const results = ref([])

const modeTip = computed(
  () =>
    ({
      hybrid: '融合：关键词得分与语义得分加权相加，兼顾准确与泛化，推荐默认使用',
      vector: '语义：仅按向量相似度召回，换一种说法也能命中，专业术语可能漂移',
      keyword: '关键词：仅按 BM25 关键词得分召回，术语精确命中，换说法会漏',
    })[form.mode]
)
const modeLabel = computed(() => ({ hybrid: '融合', vector: '语义', keyword: '关键词' })[form.mode])

async function runSearch() {
  if (!form.question.trim()) return
  loading.value = true
  searched.value = true
  try {
    const data = await knowledgeApi.search({
      query: form.question.trim(),
      top_k: form.top_k,
      bm25_weight: form.mode === 'vector' ? 0 : form.mode === 'keyword' ? 1 : undefined,
    })
    results.value = data.hits || []
  } finally {
    loading.value = false
  }
}

// ---------- 评测用例 ----------
const evalTab = ref('cases')
const evalCases = ref([])
const evalSelCases = ref([])
const evalRunName = ref('')
const evalTopK = ref(5)
const evalWithAnswer = ref(false)
const evalLoading = ref(false)
// 评估进度（含问答时逐题调用大模型，用进度条展示推进）
const evalProgress = reactive({ done: 0, total: 0, current: '', passed: 0, elapsedMs: 0 })
const progressPct = computed(() =>
  evalProgress.total ? Math.round((evalProgress.done / evalProgress.total) * 100) : 0
)
const etaSec = computed(() => {
  if (!evalProgress.done || !evalProgress.total || evalProgress.done >= evalProgress.total) return null
  const avg = evalProgress.elapsedMs / evalProgress.done
  return Math.max(0, Math.round((avg * (evalProgress.total - evalProgress.done)) / 1000))
})
const seeding = ref(false)
const casePage = ref(1)
const casePageSize = 10
const caseHits = ref({})
const caseHitsLoading = ref({})

const evalEnabledCount = computed(() => evalCases.value.filter((c) => c.enabled).length)
const pagedCases = computed(() =>
  evalCases.value.slice((casePage.value - 1) * casePageSize, casePage.value * casePageSize)
)

async function loadCases() {
  const res = await platformApi.evalCases()
  evalCases.value = res.list || []
}

async function toggleCase(row, value) {
  await platformApi.updateCase(row.id, { ...row, enabled: value })
  row.enabled = value
}

function onCaseExpand(row, expandedRows) {
  if (expandedRows.includes(row) && !caseHits.value[row.id]) fetchCaseHits(row)
}

async function fetchCaseHits(row) {
  caseHitsLoading.value = { ...caseHitsLoading.value, [row.id]: true }
  try {
    const data = await knowledgeApi.search({ query: row.question, top_k: evalTopK.value })
    caseHits.value = { ...caseHits.value, [row.id]: data.hits || [] }
  } finally {
    caseHitsLoading.value = { ...caseHitsLoading.value, [row.id]: false }
  }
}

// ---------- 用例编辑 ----------
const caseDialog = ref(false)
const editingCase = ref(null)
const caseSaving = ref(false)
const caseForm = reactive({ question: '', expect_keywords: '', min_sources: 1, remark: '', enabled: true })

function openCaseDialog(row) {
  editingCase.value = row || null
  caseForm.question = row?.question || ''
  caseForm.expect_keywords = row?.expect_keywords || ''
  caseForm.min_sources = row?.min_sources ?? 1
  caseForm.remark = row?.remark || ''
  caseForm.enabled = row ? !!row.enabled : true
  caseDialog.value = true
}

async function saveCase() {
  if (!caseForm.question.trim()) return ElMessage.warning('请输入评估问题')
  caseSaving.value = true
  try {
    if (editingCase.value) {
      await platformApi.updateCase(editingCase.value.id, { ...caseForm })
      ElMessage.success('用例已更新')
    } else {
      await platformApi.createCase({ ...caseForm })
      ElMessage.success('用例已新增')
    }
    caseDialog.value = false
    loadCases()
  } finally {
    caseSaving.value = false
  }
}

function removeCase(row) {
  ElMessageBox.confirm(`确认删除用例「${row.question.slice(0, 30)}…」？`, '删除确认', { type: 'warning' })
    .then(async () => {
      await platformApi.removeCase(row.id)
      ElMessage.success('已删除')
      loadCases()
    })
    .catch(() => {})
}

async function importSeed() {
  seeding.value = true
  try {
    const res = await platformApi.seedCases()
    ElMessage.success(`已导入 ${res?.count ?? 0} 条示例用例`)
    loadCases()
  } finally {
    seeding.value = false
  }
}

// ---------- 运行评估 ----------
const evalMode = ref('hybrid')
const rerunning = ref(null)

async function runEval(scope, row) {
  if (evalLoading.value) return
  evalLoading.value = true
  evalProgress.done = 0
  evalProgress.total = 0
  evalProgress.current = ''
  evalProgress.passed = 0
  evalProgress.elapsedMs = 0
  const startedAt = Date.now()
  try {
    const payload = {
      run_name: evalRunName.value || null,
      k: evalTopK.value,
      with_answer: evalWithAnswer.value,
      mode: evalMode.value,
    }
    if (scope === 'sel') payload.case_ids = evalSelCases.value.map((c) => c.id)
    if (scope === 'one') payload.case_ids = [row.id]
    const job = await platformApi.startEvalJob(payload)
    evalProgress.total = job.total || 0
    const result = await pollEvalJob(job.job_id, startedAt)
    if (result) {
      ElMessage.success(
        `评估完成：通过 ${result.passed}/${result.total}，耗时 ${(result.duration_ms / 1000).toFixed(1)}s`
      )
      loadRuns()
      evalTab.value = 'cases'
    }
  } catch {
    // 启动失败已由请求层提示
  } finally {
    stopPolling()
    evalLoading.value = false
  }
}

// 轮询后台评估任务，实时推进进度条
let jobTimer = null
function stopPolling() {
  if (jobTimer) {
    clearInterval(jobTimer)
    jobTimer = null
  }
}

function pollEvalJob(jobId, startedAt) {
  return new Promise((resolve) => {
    stopPolling()
    jobTimer = setInterval(async () => {
      try {
        const j = await platformApi.evalJob(jobId)
        evalProgress.done = j.done || 0
        evalProgress.total = j.total || evalProgress.total
        evalProgress.current = j.question || ''
        evalProgress.passed = j.passed_count || 0
        evalProgress.elapsedMs = j.elapsed_ms || Date.now() - startedAt
        if (j.status === 'done') {
          stopPolling()
          resolve(j.result)
        } else if (j.status === 'error') {
          stopPolling()
          ElMessage.error(j.error || '评估失败')
          resolve(null)
        }
      } catch {
        stopPolling()
        resolve(null)
      }
    }, 700)
  })
}

// ---------- 运行记录 ----------
const runs = ref([])
const runsLoading = ref(false)
const historyCount = ref(0)
const histDrawer = ref(false)
const runDialog = ref(false)
const currentRun = ref(null)
const appVersion = ref('1.0.0')

const pct = (part, total) => (total ? `${Math.round((part / total) * 100)}%` : '—')
// 时间只显示到分钟：同年显示「MM-DD HH:mm」，跨年补上年份
const fmtTime = (value) => {
  if (!value) return '—'
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return value
  const pad = (n) => String(n).padStart(2, '0')
  const hm = `${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
  return d.getFullYear() === new Date().getFullYear() ? hm : `${d.getFullYear()}-${hm}`
}
const runTitle = (row) => row.run_name || `${row.mode} · K=${row.k} · ${row.total} 条${row.with_answer ? ' · 含问答' : ''}`

// 勾选对比：最多两次
const compareSel = ref([])
const compareData = ref(null)

const canSelectRun = (row) => compareSel.value.length < 2 || compareSel.value.some((r) => r.run_no === row.run_no)

function onCompareSelChange(rows) {
  compareSel.value = rows.slice(-2)
  loadCompare()
}

async function loadCompare() {
  if (compareSel.value.length !== 2) {
    compareData.value = null
    return
  }
  const [a, b] = compareSel.value
  try {
    const [da, dbRes] = await Promise.all([platformApi.evalRun(a.run_no), platformApi.evalRun(b.run_no)])
    const mapB = new Map((dbRes.detail || []).map((d) => [d.question, d]))
    const rows = (da.detail || []).map((x) => {
      const y = mapB.get(x.question)
      const same = !!y && x.hit === y.hit && (x.grounded ?? null) === (y.grounded ?? null) && x.passed === y.passed
      // 逐题规则差异：同一规则 A/B 判定结果不同时标记出来
      const ruleDiff = []
      if (y) {
        const mapB = new Map((y.rules || []).map((r) => [r.name, r.ok]))
        for (const r of x.rules || []) {
          const bOk = mapB.get(r.name)
          if (bOk != null && bOk !== r.ok) ruleDiff.push({ name: r.name, a: r.ok, b: bOk })
        }
      }
      return { question: x.question, a: x, b: y, aText: answerText(x), bText: y ? answerText(y) : null, same, ruleDiff }
    })
    // 参考智矿云：按规则统计通过题数，找出 A→B 发生变化的规则
    const ruleStats = (d) => {
      const m = {}
      for (const r0 of d.detail || []) {
        for (const r of r0.rules || []) {
          m[r.name] = m[r.name] || { pass: 0 }
          if (r.ok) m[r.name].pass += 1
        }
      }
      return m
    }
    const ma = ruleStats(da)
    const mb = ruleStats(dbRes)
    const flips = Object.keys(ma)
      .map((name) => ({ name, pa: ma[name].pass, pb: mb[name]?.pass ?? ma[name].pass }))
      .filter((f) => f.pa !== f.pb)
    compareData.value = {
      runs: [
        { ...da, id: a.id, created_at: a.created_at },
        { ...dbRes, id: b.id, created_at: b.created_at },
      ],
      rows,
      flips,
    }
  } catch {
    compareData.value = null
  }
}

function answerText(d) {
  if (d.answer) return d.answer
  const cites = (d.citations || []).filter(Boolean)
  const sources = cites.length ? cites : (d.top_scores || []).map((t) => t.source).filter(Boolean).slice(0, 3)
  if (d.hit === false) return '未检索到预期依据' + (d.grounded ? '' : '，按资料外拒答处理')
  if (!sources.length) return d.hit ? '有召回，未提取到依据来源' : '—'
  return `根据《${sources.join('》《')}》等资料作答`
}

async function setReview(row, value) {
  await platformApi.evalReview(row.run_no, value)
  row.review = value
  ElMessage.success(value === 1 ? '已标记为认可' : '已标记为需改进')
}

async function rerun(row) {
  if (evalLoading.value) return
  rerunning.value = row.run_no
  evalLoading.value = true
  evalProgress.done = 0
  evalProgress.total = 0
  evalProgress.current = ''
  evalProgress.passed = 0
  evalProgress.elapsedMs = 0
  const startedAt = Date.now()
  try {
    const job = await platformApi.startEvalJob({ rerun_of: row.run_no })
    evalProgress.total = job.total || 0
    const d = await pollEvalJob(job.job_id, startedAt)
    if (d) {
      ElMessage.success(`重跑完成：通过 ${d.passed}/${d.total}，耗时 ${(d.duration_ms / 1000).toFixed(1)}s`)
      loadRuns()
    }
  } catch {
    // 启动失败已由请求层提示
  } finally {
    stopPolling()
    evalLoading.value = false
    rerunning.value = null
  }
}

async function loadRuns() {
  runsLoading.value = true
  try {
    const res = await platformApi.evalRuns({ page: 1, page_size: 50 })
    runs.value = res.list || []
    historyCount.value = res.total || runs.value.length
    compareSel.value = []
    compareData.value = null
  } finally {
    runsLoading.value = false
  }
}

function openHistory() {
  histDrawer.value = true
  loadRuns()
}

async function openRun(row) {
  currentRun.value = await platformApi.evalRun(row.run_no)
  runDialog.value = true
}

onMounted(() => {
  loadCases()
  loadRuns()
})

onBeforeUnmount(stopPolling)
</script>

<style scoped>
.eval-page { width: 100%; }
.search-layout {
  display: grid;
  grid-template-columns: 1fr 1.2fr;
  gap: 16px;
  align-items: stretch;
  margin-bottom: 16px;
}
/* 折叠时右列隐藏，切换为单列让检索测试卡片占满整行 */
.search-layout.is-folded { grid-template-columns: minmax(0, 1fr); }
/* 左列卡片撑满，与右侧召回结果等高 */
.col-left { display: flex; }
.param-card { flex: 1; }
/* 折叠时收掉卡体内边距，避免出现一块“空白” */
.param-card.is-collapsed :deep(.el-card__body) { padding: 0; height: 0; overflow: hidden; }
@media (max-width: 960px) { .search-layout { grid-template-columns: 1fr; } }

.mode-tip { font-size: 11.5px; margin-top: 6px; line-height: 1.6; }
.fold-hint { font-size: 11.5px; margin-left: 8px; font-weight: 400; }

/* 召回结果卡片：固定高度，超出部分内部滚动；左列卡片拉伸至同高 */
.result-card :deep(.el-card__body) {
  height: 520px;
  overflow-y: auto;
  scrollbar-width: thin;
  scrollbar-color: #cbd5e1 transparent;
}
.result-card :deep(.el-card__body)::-webkit-scrollbar { width: 7px; }
.result-card :deep(.el-card__body)::-webkit-scrollbar-thumb { background: #cbd5e1; border-radius: 4px; }
.result-card :deep(.el-card__body)::-webkit-scrollbar-track { background: transparent; }

.hit-item { border: 1px solid var(--zk-border); border-radius: 10px; padding: 10px 12px; margin-bottom: 10px; }
.hit-head { display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }
.hit-title { font-size: 13px; font-weight: 600; color: var(--zk-text); }
.hit-scores { display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 6px; }
.hit-content { font-size: 12.5px; line-height: 1.75; color: #334155; white-space: pre-wrap; max-height: 120px; overflow: hidden; }

.eval-card { margin-top: 4px; }
/* 评估进度条 */
.eval-progress {
  border: 1px solid #dbeafe;
  background: #f5f9ff;
  border-radius: 10px;
  padding: 10px 14px 12px;
  margin-bottom: 12px;
}
.eval-progress-head { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; margin-bottom: 8px; font-size: 12.5px; }
.eval-progress-title b { font-size: 13.5px; color: #1d4ed8; }
.eval-progress-q { font-size: 12px; margin-top: 8px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.eval-desc { font-size: 12.5px; line-height: 1.7; margin-bottom: 10px; }
.eval-warn {
  border: 1px solid #fde68a;
  background: #fffbeb;
  color: #92400e;
  border-radius: 8px;
  padding: 8px 12px;
  font-size: 12.5px;
  margin-bottom: 14px;
}
.eval-warn em { font-style: normal; font-weight: 600; }

.case-toolbar { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 12px; }
.case-count { font-size: 12px; }
.case-toolbar-right { margin-left: auto; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.run-name { width: 150px; }
.eval-k { width: 90px; }

.case-table :deep(.case-row-disabled) { color: #b0b7c3; }
.case-question { font-size: 13px; color: var(--zk-text); }
.case-remark { font-size: 11.5px; margin-top: 2px; }

.case-expand { padding: 4px 8px; }
.expand-col { min-width: 0; }
.expand-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; font-size: 13px; font-weight: 600; margin-bottom: 8px; }
.expand-hits { max-height: 420px; overflow-y: auto; }

.pager { display: flex; justify-content: flex-end; padding-top: 10px; }

/* 运行记录：工具条与对比视图 */
.runs-toolbar { display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px; font-size: 12.5px; }
.rate-good { color: #16a34a; font-weight: 600; }
.rate-warn { color: #d97706; font-weight: 600; }
.compare-title { font-size: 14px; font-weight: 600; color: var(--zk-text); margin: 18px 0 10px; }
.compare-cards { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-bottom: 12px; }
.compare-card { border: 1px solid var(--zk-border); border-radius: 10px; padding: 10px 14px; background: #fafbfc; }
.compare-card-head { font-size: 13px; font-weight: 600; color: var(--zk-text); margin-bottom: 6px; }
.compare-card-line { font-size: 12.5px; color: #334155; line-height: 1.8; }
.diff-same { color: #6b7280; }
.diff-diff { color: #d97706; font-weight: 600; }
.compare-table { margin-bottom: 4px; }
.compare-flips { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; font-size: 12.5px; }
.flip-tag { font-size: 12px; }

.verdict-ok { font-size: 14px; }
.verdict-bad { font-size: 14px; }
.run-meta { font-size: 12.5px; margin-bottom: 10px; }
.rule-tag { margin: 2px 4px 2px 0; }

.case-table { width: 100%; }
</style>
