import { createRouter, createWebHashHistory } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '../stores/auth'

const routes = [
  {
    path: '/login',
    name: 'login',
    component: () => import('../views/LoginView.vue'),
    meta: { title: '登录', public: true }
  },
  {
    path: '/',
    component: () => import('../layout/AppLayout.vue'),
    redirect: '/dashboard',
    children: [
      {
        path: 'dashboard',
        name: 'dashboard',
        component: () => import('../views/DashboardView.vue'),
        meta: { title: '首页', group: '工作台', icon: 'Odometer', roles: ['admin', 'technician', 'approver', 'viewer'] }
      },
      {
        path: 'agent',
        name: 'agent',
        component: () => import('../views/AgentView.vue'),
        meta: { title: '智能问答', group: '工作台', icon: 'ChatDotRound', roles: ['admin', 'technician', 'approver', 'viewer'] }
      },
      {
        path: 'evaluation',
        name: 'evaluation',
        component: () => import('../views/EvaluationView.vue'),
        meta: { title: '问答评估', group: '智能体平台', icon: 'DataAnalysis', roles: ['admin', 'approver'] }
      },
      {
        path: 'models',
        name: 'models',
        component: () => import('../views/ModelServiceView.vue'),
        meta: { title: '模型服务管理', group: '智能体平台', icon: 'Cpu', roles: ['admin', 'approver'] }
      },
      {
        path: 'orchestration',
        name: 'orchestration',
        component: () => import('../views/OrchestrationView.vue'),
        meta: { title: '智能体编排', group: '智能体平台', icon: 'Share', roles: ['admin', 'approver'] }
      },
      {
        path: 'multi-agent',
        name: 'multi-agent',
        component: () => import('../views/MultiAgentView.vue'),
        meta: { title: '多智能体协同研判', group: '智能体平台', icon: 'Share', roles: ['admin', 'approver'] }
      },
      {
        path: 'mcp',
        name: 'mcp',
        component: () => import('../views/McpView.vue'),
        meta: { title: 'MCP 协议服务', group: '智能体平台', icon: 'Connection', roles: ['admin', 'approver'] }
      },
      {
        path: 'knowledge',
        name: 'knowledge',
        component: () => import('../views/KnowledgeView.vue'),
        meta: { title: '文档列表', group: '知识库管理', icon: 'Document', roles: ['admin', 'approver'] }
      },
      {
        path: 'workbench',
        name: 'workbench',
        component: () => import('../views/WorkbenchView.vue'),
        meta: { title: '巡查工作台', group: '业务管理', icon: 'EditPen', roles: ['admin', 'technician', 'approver'] }
      },
      {
        path: 'analysis',
        name: 'analysis',
        component: () => import('../views/AnalysisView.vue'),
        meta: { title: '路段分析', group: '业务管理', icon: 'TrendCharts', roles: ['admin', 'technician', 'approver', 'viewer'] }
      },
      {
        path: 'plans',
        name: 'plans',
        component: () => import('../views/PlansView.vue'),
        meta: { title: '审核发布', group: '业务管理', icon: 'Checked', roles: ['admin', 'technician', 'approver'] }
      },
      {
        path: 'orders',
        name: 'orders',
        component: () => import('../views/OrdersView.vue'),
        meta: { title: '工单中心', group: '业务管理', icon: 'Tickets', roles: ['admin', 'technician', 'approver', 'viewer'] }
      },
      {
        path: 'system',
        name: 'system',
        component: () => import('../views/SystemView.vue'),
        meta: { title: '用户与矿区', group: '系统管理', icon: 'User', roles: ['admin'] }
      }
    ]
  },
  { path: '/:pathMatch(.*)*', redirect: '/dashboard' }
]

const router = createRouter({
  history: createWebHashHistory(),
  routes
})

router.beforeEach((to) => {
  const auth = useAuthStore()
  if (to.meta?.public) {
    if (to.name === 'login' && auth.isLoggedIn) return { name: 'dashboard' }
    return true
  }
  if (!auth.isLoggedIn) return { name: 'login', query: { redirect: to.fullPath } }
  const roles = to.meta?.roles
  if (roles && !roles.includes(auth.role)) {
    ElMessage.warning('当前角色无权访问该页面')
    return { name: 'dashboard' }
  }
  return true
})

export default router
