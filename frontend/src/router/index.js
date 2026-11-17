import { createRouter, createWebHashHistory } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '../stores/auth'
import { appRoutes } from './routes'
import { canVisit } from './nav'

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
    children: appRoutes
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
  if (!canVisit(to.name, auth.role)) {
    // 侧栏已按角色过滤，走到这里只可能是手输地址或旧书签；grouping 合并重复提示
    ElMessage.warning({ message: '当前角色无权访问该页面', grouping: true })
    return { name: 'dashboard' }
  }
  return true
})

export default router
