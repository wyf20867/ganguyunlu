<template>
  <div class="ms-page">
    <!-- 页头 -->
    <div class="page-head">
      <div>
        <div class="page-head-label">Model Provider Management</div>
        <div class="page-head-title">模型服务管理</div>
        <div class="page-head-sub">统一维护 DeepSeek 与通义千问的模型和 API Key，并设置智能问答使用的服务商。</div>
      </div>
      <el-button v-if="canManage" type="primary" :icon="Plus" @click="openCreate">新增模型服务</el-button>
    </div>

    <!-- 密钥安全提示 -->
    <div class="soft-alert">
      <el-icon><Lock /></el-icon>
      <span>
        <b>密钥安全</b>　API Key 混淆保存于数据库，页面不会读取或展示密钥原文，也不会写入配置文件。
      </span>
    </div>

    <!-- 已配置服务卡片 -->
    <el-card shadow="never">
      <template #header>
        <div class="list-head">
          <span class="list-title">已配置服务</span>
          <span v-if="defaultModel" class="muted">默认模型：{{ defaultModel }}</span>
          <el-tag size="small" effect="plain" type="info" class="list-count">{{ list.length }} / {{ list.length }} 个服务</el-tag>
          <el-button size="small" text :icon="Refresh" :loading="loading" class="list-refresh" @click="load">刷新</el-button>
        </div>
      </template>

      <el-table :data="list" v-loading="loading" empty-text="暂未配置模型服务，点击右上角新增">
        <el-table-column label="服务商" min-width="160">
          <template #default="{ row }">
            <div class="vendor-cell">
              <span class="vendor-logo">{{ (row.name || '?').charAt(0) }}</span>
              <span class="vendor-name">{{ row.name }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="model" label="模型" min-width="150" />
        <el-table-column label="密钥状态" width="110" align="center">
          <template #default="{ row }">
            <el-tag size="small" :type="row.key_saved ? 'success' : 'info'" effect="light">
              {{ row.key_saved ? '密钥已保存' : '未保存' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="接口地址" min-width="260">
          <template #default="{ row }">
            <span class="base-url" :title="row.base_url">{{ row.base_url }}</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="280" align="right" fixed="right">
          <template #default="{ row }">
            <template v-if="canManage">
              <el-button link type="primary" size="small" :loading="testingId === row.id" @click="test(row)">测试</el-button>
              <el-button v-if="!row.is_default" link type="primary" size="small" @click="setDefault(row)">设为默认</el-button>
              <el-tag v-else size="small" type="success" effect="plain">默认</el-tag>
              <el-button link type="primary" size="small" @click="openEdit(row)">编辑</el-button>
              <el-button link type="danger" size="small" @click="del(row)">删除</el-button>
            </template>
            <template v-else-if="canTest">
              <el-button link type="primary" size="small" :loading="testingId === row.id" @click="test(row)">测试</el-button>
              <el-tag v-if="row.is_default" size="small" type="success" effect="plain">默认</el-tag>
              <span v-else class="muted">仅管理员可维护</span>
            </template>
            <template v-else>
              <el-tag v-if="row.is_default" size="small" type="success" effect="plain">默认</el-tag>
              <span v-else class="muted">仅查看</span>
            </template>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 新增/编辑弹窗 -->
    <el-dialog v-model="dialogVisible" :title="editing ? '编辑模型服务' : '新增模型服务'" width="560px" :close-on-click-modal="false">
      <el-form :model="form" label-width="90px">
        <el-form-item label="服务商">
          <el-select v-model="form.vendor" style="width: 100%" @change="applyPreset">
            <el-option label="DeepSeek" value="deepseek" />
            <el-option label="通义千问（DashScope）" value="dashscope" />
            <el-option label="其他（OpenAI 兼容）" value="custom" />
          </el-select>
        </el-form-item>
        <el-form-item label="名称">
          <el-input v-model="form.name" placeholder="如 DeepSeek" />
        </el-form-item>
        <el-form-item label="模型">
          <el-input v-model="form.model" placeholder="如 deepseek-chat / qwen-plus" />
        </el-form-item>
        <el-form-item label="接口地址">
          <el-input v-model="form.base_url" placeholder="https://api.deepseek.com/v1" />
        </el-form-item>
        <el-form-item label="API Key">
          <el-input
            v-model="form.api_key"
            type="password"
            show-password
            :placeholder="editing ? '留空表示不修改密钥' : 'sk-...'"
          />
        </el-form-item>
        <el-form-item label="">
          <el-checkbox v-model="form.is_default">设为问答默认服务商</el-checkbox>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Refresh, Lock } from '@element-plus/icons-vue'
import { platformApi } from '../api'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()

const list = ref([])
const defaultModel = ref('')
const loading = ref(false)
const dialogVisible = ref(false)
const editing = ref(null)
const saving = ref(false)
const testingId = ref(null)
const presets = {}

const form = ref({ name: '', vendor: 'deepseek', model: '', base_url: '', api_key: '', is_default: false })

// 本地预置兜底：即使 /models/presets 不可用，选择服务商也能默认填充
const LOCAL_PRESETS = {
  deepseek: { name: 'DeepSeek', base_url: 'https://api.deepseek.com/v1', model: 'deepseek-chat' },
  dashscope: { name: '通义千问', base_url: 'https://dashscope.aliyuncs.com/compatible-mode/v1', model: 'qwen-plus' },
}

const canManage = computed(() => auth.role === 'admin')
const canTest = computed(() => ['admin', 'technician', 'approver'].includes(auth.role))

onMounted(async () => {
  load()
  try {
    const res = await platformApi.providerPresets()
    Object.assign(presets, res.list || {})
  } catch (err) { /* 预置项加载失败不影响页面：回落本地预置 */ }
})

async function load() {
  loading.value = true
  try {
    const res = await platformApi.providers()
    list.value = res.list || []
    defaultModel.value = res.default_model || ''
  } finally {
    loading.value = false
  }
}

function applyPreset(v) {
  const p = presets[v] || LOCAL_PRESETS[v]
  if (p) {
    form.value.name = p.name
    form.value.base_url = p.base_url
    form.value.model = p.model
  }
}

function openCreate() {
  editing.value = null
  form.value = { name: '', vendor: 'deepseek', model: '', base_url: '', api_key: '', is_default: false }
  applyPreset('deepseek')
  dialogVisible.value = true
}

function openEdit(row) {
  editing.value = row
  form.value = { name: row.name, vendor: row.vendor, model: row.model, base_url: row.base_url, api_key: '', is_default: row.is_default }
  dialogVisible.value = true
}

async function save() {
  if (!form.value.name || !form.value.model || !form.value.base_url) {
    ElMessage.warning('请填写名称、模型与接口地址')
    return
  }
  if (!editing.value && !form.value.api_key) {
    ElMessage.warning('请填写 API Key')
    return
  }
  saving.value = true
  try {
    if (editing.value) {
      await platformApi.updateProvider(editing.value.id, form.value)
      ElMessage.success('已保存')
    } else {
      await platformApi.createProvider(form.value)
      ElMessage.success('已新增模型服务')
    }
    dialogVisible.value = false
    load()
  } finally {
    saving.value = false
  }
}

async function setDefault(row) {
  await platformApi.setDefaultProvider(row.id)
  ElMessage.success(`已将 ${row.name} · ${row.model} 设为问答默认服务商`)
  load()
}

async function test(row) {
  testingId.value = row.id
  try {
    const info = await platformApi.testProvider(row.id)
    ElMessage.success(info?.message || `连接成功（${row.model}）`)
  } catch (err) {
    // 连接失败：拦截器已展示后端返回的 message
  } finally {
    testingId.value = null
  }
}

function del(row) {
  ElMessageBox.confirm(`确认删除模型服务「${row.name}」？`, '删除确认', { type: 'warning' })
    .then(async () => {
      await platformApi.removeProvider(row.id)
      ElMessage.success('已删除')
      load()
    })
    .catch(() => {})
}
</script>

<style scoped>
.ms-page { max-width: 1200px; margin: 0 auto; }
.list-head { display: flex; align-items: center; gap: 10px; }
.list-title { font-size: 15px; font-weight: 600; }
.list-count { margin-left: auto; }
.list-refresh { margin-left: 8px; }
.vendor-cell { display: flex; align-items: center; gap: 10px; }
.vendor-logo {
  width: 30px;
  height: 30px;
  border-radius: 8px;
  background: #e9f1f8;
  color: #27587f;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}
.vendor-name { font-weight: 600; }
.base-url {
  color: var(--zk-text-2);
  font-size: 12.5px;
  max-width: 260px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  display: inline-block;
}
.muted { color: var(--zk-text-3); font-size: 12px; }
</style>
