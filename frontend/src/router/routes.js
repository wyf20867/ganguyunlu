/**
 * 业务页面路由表（AppLayout 的子路由）。
 *
 * meta 同时承担三件事，且是唯一来源：
 *   - title / group / icon：侧边栏如何展示（由 router/nav.js 派生菜单）
 *   - roles：谁能进（路由守卫与菜单过滤读同一份数据）
 *   - badgeKey / standalone：少量展示开关，不参与权限判断
 *
 * 因此新增页面只需在这里加一条，菜单与权限自动跟上，
 * 不会再出现"菜单能点、进去被弹回首页"的错位。
 */
export const appRoutes = [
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
    // standalone：RAG + Agent 主链路入口，侧栏独立成一级，不并入分组
    meta: {
      title: '智能问答', group: '工作台', icon: 'ChatDotRound', standalone: true,
      roles: ['admin', 'technician', 'approver', 'viewer']
    }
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
    // 与后端一致：/knowledge/files 等读接口对四种角色开放，写操作仅 admin。
    // 页面内用 canWrite 收敛上传/删除按钮，因此这里放开只读访问。
    meta: {
      title: '文档列表', group: '知识库管理', icon: 'Document', badgeKey: 'knowledge',
      roles: ['admin', 'technician', 'approver', 'viewer']
    }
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
    meta: { title: '用户与系统', group: '系统管理', icon: 'User', roles: ['admin'] }
  }
]
