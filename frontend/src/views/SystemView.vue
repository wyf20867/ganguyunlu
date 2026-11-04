<template>
  <div class="page" v-loading="loading">
    <PageHead title="系统管理" sub="账号与角色控制（admin / technician / approver / viewer），审计日志合并人工审核留痕与系统操作留痕。">
      <el-button type="primary" :icon="Plus" @click="openCreate">新增用户</el-button>
      <el-button :icon="Refresh" @click="loadAll">刷新</el-button>
    </PageHead>

    <el-tabs v-model="tab" type="border-card" class="sys-tabs">
      <el-tab-pane label="用户管理" name="users">
        <div class="toolbar">
          <el-select v-model="userFilter.role" placeholder="全部角色" clearable style="width: 140px" @change="reloadUsers">
            <el-option v-for="r in roles" :key="r.value" :label="r.label" :value="r.value" />
          </el-select>
          <el-input v-model="userFilter.keyword" placeholder="用户名 / 姓名" clearable style="width: 220px"
            @keyup.enter="reloadUsers" @clear="reloadUsers">
            <template #append><el-button :icon="Search" @click="reloadUsers" /></template>
          </el-input>
          <span class="muted">共 {{ userTotal }} 个账号</span>
        </div>

        <el-table :data="users" size="small">
          <el-table-column prop="id" label="ID" width="60" />
          <el-table-column prop="username" label="用户名" width="140">
            <template #default="{ row }"><span class="mono">{{ row.username }}</span></template>
          </el-table-column>
          <el-table-column prop="real_name" label="姓名" width="110" />
          <el-table-column label="角色" width="120">
            <template #default="{ row }">
              <el-tag :type="roleColor(row.role)" size="small" effect="plain">{{ roleLabel(row.role) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="station_code" label="单位" min-width="180" show-overflow-tooltip />
          <el-table-column prop="phone" label="电话" width="130" />
          <el-table-column label="状态" width="90">
            <template #default="{ row }">
              <el-tag :type="row.status === 1 ? 'success' : 'info'" size="small">
                {{ row.status === 1 ? '启用' : '禁用' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="created_at" label="创建时间" width="170" />
          <el-table-column label="操作" width="130" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
              <el-button link type="danger" :disabled="row.id === auth.user?.id" @click="remove(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
        <div class="pager">
          <el-pagination v-model:current-page="userPage" :page-size="userPageSize" :total="userTotal" layout="total, prev, pager, next" small @current-change="loadUsers" />
        </div>
      </el-tab-pane>

      <el-tab-pane label="审计日志" name="audit">
        <div class="toolbar">
          <el-select v-model="auditFilter.action" placeholder="全部动作" clearable style="width: 160px" @change="loadAudit">
            <el-option v-for="a in auditActions" :key="a" :label="a" :value="a" />
          </el-select>
          <span class="muted">合并展示人工审核与系统操作，最多 200 条后分页</span>
        </div>
        <el-table :data="auditLogs" size="small">
          <el-table-column prop="time" label="时间" width="180" />
          <el-table-column label="来源" width="90">
            <template #default="{ row }">
              <el-tag :type="row.source === 'review' ? 'warning' : 'info'" size="small" effect="plain">
                {{ row.source === 'review' ? '人工审核' : '系统操作' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="action" label="动作" width="170">
            <template #default="{ row }"><span class="mono">{{ row.action }}</span></template>
          </el-table-column>
          <el-table-column prop="biz_type" label="业务类型" width="120" />
          <el-table-column prop="target" label="对象" min-width="180" show-overflow-tooltip />
          <el-table-column prop="operator_id" label="操作人ID" width="100" />
          <el-table-column prop="detail" label="详情" min-width="260" show-overflow-tooltip />
        </el-table>
        <div class="pager">
          <el-pagination v-model:current-page="auditPage" :page-size="auditPageSize" :total="auditTotal" layout="total, prev, pager, next" small @current-change="loadAudit" />
        </div>
      </el-tab-pane>
    </el-tabs>

    <el-dialog v-model="dialog" :title="editing ? '编辑用户' : '新增用户'" width="520px">
      <el-form :model="form" label-position="top">
        <el-form-item label="用户名">
          <el-input v-model="form.username" :disabled="editing" placeholder="3-50 位字母、数字或下划线" />
        </el-form-item>
        <el-form-item v-if="!editing" label="初始密码">
          <el-input v-model="form.password" type="password" show-password placeholder="至少 6 位" />
        </el-form-item>
        <el-form-item v-else label="重置密码（留空则不修改）">
          <el-input v-model="form.password" type="password" show-password placeholder="至少 6 位" />
        </el-form-item>
        <el-form-item label="姓名">
          <el-input v-model="form.real_name" placeholder="例如：张三" />
        </el-form-item>
        <el-form-item label="角色">
          <el-select v-model="form.role" style="width: 100%">
            <el-option v-for="r in roles" :key="r.value" :label="r.label" :value="r.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="单位">
          <el-input v-model="form.station_code" />
        </el-form-item>
        <el-form-item label="电话">
          <el-input v-model="form.phone" />
        </el-form-item>
        <el-form-item label="状态">
          <el-radio-group v-model="form.status">
            <el-radio :label="1">启用</el-radio>
            <el-radio :label="0">禁用</el-radio>
          </el-radio-group>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialog = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submit">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Refresh, Search } from '@element-plus/icons-vue'
import PageHead from '../components/PageHead.vue'
import { systemApi } from '../api'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const loading = ref(false)
const tab = ref('users')
const roles = [
  { value: 'admin', label: '管理员 admin' },
  { value: 'technician', label: '技术员 technician' },
  { value: 'approver', label: '股长 approver' },
  { value: 'viewer', label: '查看者 viewer' }
]
const roleMap = Object.fromEntries(roles.map((r) => [r.value, r]))
const roleLabel = (r) => roleMap[r]?.label || r
const roleColor = (r) => ({ admin: 'danger', technician: 'primary', approver: 'warning', viewer: 'info' }[r] || 'info')

const users = ref([])
const userTotal = ref(0)
const userPage = ref(1)
const userPageSize = 20
const userFilter = reactive({ role: '', keyword: '' })

const auditLogs = ref([])
const auditTotal = ref(0)
const auditPage = ref(1)
const auditPageSize = 20
const auditFilter = reactive({ action: '' })
const auditActions = [
  'create_inspection', 'extract', 'attach', 'confirm', 'reject', 'delete_inspection',
  'suggest', 'review_plan', 'create_work_order', 'work_order_status', 'agent_run',
  'login', 'export', 'create_user', 'update_user', 'delete_user', 'approve', 'force_manual'
]

const dialog = ref(false)
const editing = ref(null)
const submitting = ref(false)
const form = reactive({
  username: '', password: '', real_name: '', role: 'viewer',
  station_code: '甘谷县公路养护管理站', phone: '', status: 1
})

function resetForm() {
  Object.assign(form, {
    username: '', password: '', real_name: '', role: 'viewer',
    station_code: '甘谷县公路养护管理站', phone: '', status: 1
  })
}

async function loadUsers() {
  const data = await systemApi.users({
    page: userPage.value, page_size: userPageSize,
    role: userFilter.role || undefined, keyword: userFilter.keyword || undefined
  })
  users.value = data.list || []
  userTotal.value = data.total || 0
}

async function reloadUsers() {
  userPage.value = 1
  await loadUsers()
}

async function loadAudit() {
  const data = await systemApi.auditLogs({
    page: auditPage.value, page_size: auditPageSize, action: auditFilter.action || undefined
  })
  auditLogs.value = data.list || []
  auditTotal.value = data.total || 0
}

function openCreate() {
  editing.value = null
  resetForm()
  dialog.value = true
}

function openEdit(row) {
  editing.value = row
  Object.assign(form, {
    username: row.username, password: '', real_name: row.real_name || '',
    role: row.role, station_code: row.station_code || '', phone: row.phone || '', status: row.status
  })
  dialog.value = true
}

async function submit() {
  submitting.value = true
  try {
    if (editing.value) {
      const payload = {
        real_name: form.real_name || null, role: form.role,
        station_code: form.station_code || null, phone: form.phone || null, status: form.status
      }
      if (form.password) payload.password = form.password
      await systemApi.updateUser(editing.value.id, payload)
      ElMessage.success('用户已更新')
    } else {
      await systemApi.createUser({
        username: form.username, password: form.password, real_name: form.real_name || null,
        role: form.role, station_code: form.station_code || null, phone: form.phone || null, status: form.status
      })
      ElMessage.success('用户已创建')
    }
    dialog.value = false
    await loadUsers()
  } finally {
    submitting.value = false
  }
}

async function remove(row) {
  await ElMessageBox.confirm(`确认删除账号 ${row.username}？该操作为软删除并禁用登录。`, '删除用户', { type: 'warning' })
  await systemApi.removeUser(row.id)
  ElMessage.success('用户已删除')
  await loadUsers()
}

async function loadAll() {
  loading.value = true
  try {
    await Promise.all([loadUsers(), loadAudit()])
  } finally {
    loading.value = false
  }
}

onMounted(loadAll)
</script>

<style scoped>
.sys-tabs { border-radius: var(--radius); overflow: hidden; box-shadow: var(--shadow); }
.pager { display: flex; justify-content: flex-end; padding-top: 12px; }
</style>
