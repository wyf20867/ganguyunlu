/**
 * 侧边栏菜单派生：菜单不单独维护一份白名单，而是从 routes.js 的 meta 里长出来。
 *
 * 这样"菜单里看得到"与"守卫允许进入"永远同源 —— 无权访问的页面直接不出现在菜单里，
 * 不会出现点进去再被弹回首页、还附带一条"无权访问"提示的情况。
 */
import {
  Odometer, ChatDotRound, DataAnalysis, Cpu, Share, Connection,
  Document, EditPen, TrendCharts, Checked, Tickets, User
} from '@element-plus/icons-vue'
import { appRoutes } from './routes'

// 分组顺序与折叠行为：纯展示配置，不参与权限判断
const NAV_GROUPS = [
  { title: '工作台' },
  { title: '智能体平台', collapsible: true },
  { title: '知识库管理', collapsible: true },
  { title: '业务管理' },
  { title: '系统管理' }
]

// meta.icon 用字符串声明（路由表保持纯数据），在这里映射成组件
const NAV_ICONS = {
  Odometer, ChatDotRound, DataAnalysis, Cpu, Share, Connection,
  Document, EditPen, TrendCharts, Checked, Tickets, User
}

const groupOrder = (title) => {
  const index = NAV_GROUPS.findIndex((group) => group.title === title)
  return index === -1 ? NAV_GROUPS.length : index
}

/**
 * 生成指定角色的侧栏菜单。
 * @param {string} role 当前登录角色
 * @returns {Array<{title: string, collapsible?: boolean, standalone?: boolean, items: Array}>}
 */
export function buildNavMenus(role) {
  const groups = []
  const byGroup = new Map()

  for (const route of appRoutes) {
    const meta = route.meta || {}
    if (!meta.group || !meta.roles || !meta.roles.includes(role)) continue

    const item = {
      path: `/${route.path}`,
      title: meta.title,
      icon: NAV_ICONS[meta.icon],
      badgeKey: meta.badgeKey || ''
    }

    if (meta.standalone) {
      // 独立一级入口：不并入分组，紧跟所属分组之后渲染
      groups.push({ title: meta.title, standalone: true, order: groupOrder(meta.group) + 0.5, items: [item] })
      continue
    }

    let group = byGroup.get(meta.group)
    if (!group) {
      const config = NAV_GROUPS.find((entry) => entry.title === meta.group) || {}
      group = {
        title: meta.group,
        collapsible: Boolean(config.collapsible),
        order: groupOrder(meta.group),
        items: []
      }
      byGroup.set(meta.group, group)
      groups.push(group)
    }
    group.items.push(item)
  }

  return groups.sort((a, b) => a.order - b.order)
}

/** 某页面是否对该角色开放：页内跳转链接（如"管理 →"）复用同一判据 */
export function canVisit(name, role) {
  const route = appRoutes.find((item) => item.name === name)
  return Boolean(route?.meta?.roles?.includes(role))
}
