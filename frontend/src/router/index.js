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
        meta: { title: '运营看板', icon: 'Odometer', roles: ['admin', 'technician', 'approver', 'viewer'] }
      },
      {
        path: 'workbench',
        name: 'workbench',
        component: () => import('../views/WorkbenchView.vue'),
        meta: { title: '巡查工作台', icon: 'EditPen', roles: ['admin', 'technician', 'approver'] }
      },
      {
        path: 'analysis',
        name: 'analysis',
        component: () => import('../views/AnalysisView.vue'),
        meta: { title: '路段分析', icon: 'TrendCharts', roles: ['admin', 'technician', 'approver', 'viewer'] }
      },
      {
        path: 'plans',
        name: 'plans',
        component: () => import('../views/PlansView.vue'),
        meta: { title: '审核发布', icon: 'Checked', roles: ['admin', 'technician', 'approver'] }
      },
      {
        path: 'orders',
        name: 'orders',
        component: () => import('../views/OrdersView.vue'),
        meta: { title: '工单中心', icon: 'Tickets', roles: ['admin', 'technician', 'approver', 'viewer'] }
      },
      {
        path: 'knowledge',
        name: 'knowledge',
        component: () => import('../views/KnowledgeView.vue'),
        meta: { title: '知识库 / RAG', icon: 'FolderOpened', roles: ['admin', 'technician', 'approver', 'viewer'] }
      },
      {
        path: 'agent',
        name: 'agent',
        component: () => import('../views/AgentView.vue'),
        meta: { title: '智能助手 / Agent', icon: 'MagicStick', roles: ['admin', 'technician', 'approver', 'viewer'] }
      },
      {
        path: 'system',
        name: 'system',
        component: () => import('../views/SystemView.vue'),
        meta: { title: '系统管理', icon: 'Setting', roles: ['admin'] }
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
