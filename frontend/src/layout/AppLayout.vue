<template>
  <el-container class="shell">
    <el-aside :width="collapsed ? '66px' : '232px'" class="aside">
      <div class="brand" :class="{ compact: collapsed }">
        <div class="brand-mark">甘</div>
        <div v-if="!collapsed" class="brand-text">
          <div class="brand-name">甘谷云路</div>
          <div class="brand-sub">道路智慧运维平台</div>
        </div>
      </div>
      <el-menu
        :default-active="route.path"
        :collapse="collapsed"
        :collapse-transition="false"
        router
        class="menu"
        background-color="transparent"
        text-color="#c6d7e8"
        active-text-color="#ffffff"
      >
        <el-menu-item v-for="item in menus" :key="item.path" :index="item.path">
          <el-icon><component :is="item.icon" /></el-icon>
          <template #title>{{ item.title }}</template>
        </el-menu-item>
      </el-menu>
      <div v-if="!collapsed" class="aside-foot">
        <div class="foot-line">感知层 · 模型层 · 决策层</div>
        <div class="foot-line dim">443 个模型节点 / 3 条县道</div>
      </div>
    </el-aside>

    <el-container>
      <el-header class="header">
        <div class="header-left">
          <el-icon class="collapse-btn" @click="collapsed = !collapsed">
            <Fold v-if="!collapsed" /><Expand v-else />
          </el-icon>
          <div class="crumb">
            <span class="crumb-root">甘谷县公路养护管理站</span>
            <el-icon><ArrowRight /></el-icon>
            <span class="crumb-current">{{ route.meta?.title || '运营看板' }}</span>
          </div>
        </div>
        <div class="header-right">
          <a class="docs-link" href="/docs" target="_blank" rel="noopener">接口文档</a>
          <el-tag size="small" effect="plain" round>{{ auth.roleLabel }}</el-tag>
          <el-dropdown @command="onCommand">
            <span class="user-box">
              <el-avatar :size="30" class="avatar">{{ (auth.user?.real_name || 'U').slice(0, 1) }}</el-avatar>
              <span class="user-name">{{ auth.user?.real_name || auth.user?.username }}</span>
              <el-icon><ArrowDown /></el-icon>
            </span>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item disabled>{{ auth.user?.station || '甘谷县公路养护管理站' }}</el-dropdown-item>
                <el-dropdown-item command="logout" divided>退出登录</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </el-header>

      <el-main class="main">
        <router-view v-slot="{ Component }">
          <transition name="fade" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Odometer, EditPen, TrendCharts, Checked, Tickets, FolderOpened, MagicStick, Setting
} from '@element-plus/icons-vue'
import { useAuthStore } from '../stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const collapsed = ref(false)

const allMenus = [
  { path: '/dashboard', title: '运营看板', icon: Odometer, roles: ['admin', 'technician', 'approver', 'viewer'] },
  { path: '/workbench', title: '巡查工作台', icon: EditPen, roles: ['admin', 'technician', 'approver'] },
  { path: '/analysis', title: '路段分析', icon: TrendCharts, roles: ['admin', 'technician', 'approver', 'viewer'] },
  { path: '/plans', title: '审核发布', icon: Checked, roles: ['admin', 'technician', 'approver'] },
  { path: '/orders', title: '工单中心', icon: Tickets, roles: ['admin', 'technician', 'approver', 'viewer'] },
  { path: '/knowledge', title: '知识库 / RAG', icon: FolderOpened, roles: ['admin', 'technician', 'approver', 'viewer'] },
  { path: '/agent', title: '智能助手 / Agent', icon: MagicStick, roles: ['admin', 'technician', 'approver', 'viewer'] },
  { path: '/system', title: '系统管理', icon: Setting, roles: ['admin'] }
]

const menus = computed(() => allMenus.filter((item) => item.roles.includes(auth.role)))

function onCommand(command) {
  if (command === 'logout') {
    auth.logout()
    router.replace('/login')
  }
}
</script>

<style scoped>
.shell { height: 100%; }
.aside {
  background: linear-gradient(180deg, #0d2440 0%, #0f2d50 60%, #103456 100%);
  transition: width 0.2s ease;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.brand { display: flex; align-items: center; gap: 12px; padding: 20px 18px 18px; }
.brand.compact { justify-content: center; padding: 20px 0 18px; }
.brand-mark {
  width: 36px; height: 36px; border-radius: 10px; flex: 0 0 36px;
  background: linear-gradient(135deg, #3b9dff, #19c2c2);
  color: #fff; font-weight: 700; font-size: 18px;
  display: flex; align-items: center; justify-content: center;
  box-shadow: 0 6px 16px rgba(59, 157, 255, 0.35);
}
.brand-name { color: #fff; font-size: 17px; font-weight: 650; letter-spacing: 1px; }
.brand-sub { color: #8fb2d0; font-size: 11px; margin-top: 2px; letter-spacing: 0.5px; }
.menu { border-right: none; flex: 1; padding: 6px 8px; }
.menu :deep(.el-menu-item) {
  height: 46px; line-height: 46px; border-radius: 9px; margin-bottom: 4px;
  font-size: 14px;
}
.menu :deep(.el-menu-item.is-active) {
  background: linear-gradient(90deg, rgba(59, 157, 255, 0.9), rgba(25, 194, 194, 0.55));
  box-shadow: 0 8px 18px rgba(25, 118, 210, 0.25);
}
.menu :deep(.el-menu-item:hover) { background: rgba(255, 255, 255, 0.07); }
.aside-foot { padding: 14px 18px 20px; border-top: 1px solid rgba(255, 255, 255, 0.08); }
.foot-line { color: #a9c4da; font-size: 11px; line-height: 1.8; }
.foot-line.dim { color: #6f93b4; }
.header {
  height: 64px; background: #fff; border-bottom: 1px solid var(--line);
  display: flex; align-items: center; justify-content: space-between; padding: 0 24px;
}
.header-left { display: flex; align-items: center; gap: 16px; }
.collapse-btn { font-size: 19px; cursor: pointer; color: #51627a; }
.crumb { display: flex; align-items: center; gap: 6px; font-size: 13px; color: var(--muted); }
.crumb-root { color: #8a99ad; }
.crumb-current { color: var(--text); font-weight: 600; }
.header-right { display: flex; align-items: center; gap: 16px; }
.docs-link { font-size: 13px; color: #4b5c72; }
.docs-link:hover { color: var(--brand); }
.user-box { display: flex; align-items: center; gap: 8px; cursor: pointer; color: var(--text); }
.avatar { background: linear-gradient(135deg, #1677ff, #19c2c2); font-weight: 600; }
.user-name { font-size: 13px; }
.main { padding: 0; background: var(--bg); overflow-y: auto; }
</style>
