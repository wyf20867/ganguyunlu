<template>
  <div class="app-shell" :class="{ 'is-collapsed': sidebarCollapsed }">
    <!-- 左侧：浅色分组导航栏 -->
    <aside class="app-sidebar">
      <div class="brand" @click="router.push('/dashboard')">
        <span class="brand-logo"><el-icon :size="20"><Coin /></el-icon></span>
        <span class="brand-name">甘谷云路</span>
      </div>

      <nav class="side-nav">
        <template v-for="group in visibleMenus" :key="group.title">
          <!-- 可折叠分组：框式标题 + 点击收缩 -->
          <div
            v-if="!group.standalone && group.collapsible"
            class="nav-group-title"
            @click="toggleGroup(group.title)"
          >
            <span>{{ group.title }}</span>
            <el-icon class="group-arrow" :class="{ open: isOpen(group.title) }"><ArrowDown /></el-icon>
          </div>
          <!-- 普通分组：常显小标题；standalone 组不渲染标题 -->
          <div v-else-if="!group.standalone" class="nav-group-plain">{{ group.title }}</div>
          <template v-if="!group.collapsible || isOpen(group.title)">
            <div
              v-for="item in group.items"
              :key="item.path"
              class="nav-item"
              :class="{ active: route.path === item.path, 'nav-item-standalone': group.standalone }"
              @click="go(item)"
            >
              <el-icon class="nav-ico"><component :is="item.icon" /></el-icon>
              <span class="nav-label">{{ item.title }}</span>
              <span v-if="item.badge" class="nav-badge">{{ item.badge }}</span>
            </div>
          </template>
        </template>
      </nav>

      <div class="side-user">
        <div class="side-avatar">{{ (auth.user?.real_name || auth.user?.username || 'U').charAt(0) }}</div>
        <div class="side-user-meta">
          <div class="side-user-name">{{ auth.user?.real_name || auth.user?.username || '未登录' }}</div>
          <div class="side-user-role">{{ auth.roleLabel }}</div>
        </div>
        <el-icon class="side-logout" title="退出登录" @click="onLogout"><SwitchButton /></el-icon>
      </div>
    </aside>

    <!-- 右侧：顶栏 + 内容区 -->
    <div class="app-body">
      <header class="app-topbar">
        <div class="crumbs">
          <button
            class="sidebar-toggle"
            type="button"
            :title="sidebarCollapsed ? '展开左侧导航' : '收起左侧导航'"
            :aria-label="sidebarCollapsed ? '展开左侧导航' : '收起左侧导航'"
            :aria-expanded="!sidebarCollapsed"
            @click="toggleSidebar"
          >
            <el-icon :size="17"><component :is="sidebarCollapsed ? Expand : Fold" /></el-icon>
          </button>
          <span class="crumb-root">甘谷云路</span>
          <span class="crumb-sep">/</span>
          <span class="crumb-cur">{{ route.meta?.title || '首页' }}</span>
        </div>
        <div class="top-right">
          <span class="sys-status"><span class="sys-dot"></span>系统运行中</span>
          <span class="top-role">{{ auth.roleLabel }}</span>
          <el-icon v-if="sidebarCollapsed" class="top-logout" title="退出登录" @click="onLogout"><SwitchButton /></el-icon>
        </div>
      </header>

      <main class="app-content">
        <router-view v-slot="{ Component }">
          <transition name="fade" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </main>
    </div>
  </div>
</template>

<script setup>
import { reactive, computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Coin, ArrowDown, SwitchButton, Fold, Expand } from '@element-plus/icons-vue'
import { useAuthStore } from '../stores/auth'
import { buildNavMenus } from '../router/nav'
import { knowledgeApi } from '../api'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

// 分组收缩状态：默认全部展开，点击分组标题切换
const groupOpen = reactive({})
const isOpen = (title) => groupOpen[title] !== false
function toggleGroup(title) {
  groupOpen[title] = !isOpen(title)
}

// 整条侧栏折叠：状态存 localStorage，刷新后保持；切换后触发 resize 让图表重绘
const SIDEBAR_KEY = 'gangu-sidebar-collapsed'
const savedSidebar = localStorage.getItem(SIDEBAR_KEY)
// 用户手动设置过就沿用；否则窄屏（<1100px）默认折叠，给内容区让出宽度
const sidebarCollapsed = ref(savedSidebar === null ? window.innerWidth < 1100 : savedSidebar === '1')
function toggleSidebar() {
  sidebarCollapsed.value = !sidebarCollapsed.value
  localStorage.setItem(SIDEBAR_KEY, sidebarCollapsed.value ? '1' : '0')
  // 侧栏宽度有 .22s 过渡动画，过渡期间内容区宽度持续变化。
  // 只发一次 resize 会让表格固定列/图表按旧宽度定位，展开后出现列重叠；
  // 因此在动画的起点、中途、终点各通知一次，最终宽度下再兜底重算。
  ;[0, 60, 140, 230, 300, 360].forEach((ms) => {
    setTimeout(() => window.dispatchEvent(new Event('resize')), ms)
  })
}

// 知识库徽标：已入库资料数（加载失败静默隐藏）
const docCount = ref(0)
onMounted(async () => {
  try {
    const data = await knowledgeApi.stats()
    // 徽标只计上传资料数：内置规范是随代码分发的固件，不占用户上传配额
    docCount.value = data.files ?? 0
  } catch {
    docCount.value = 0
  }
})

// 侧栏菜单由路由表派生：当前角色无权限的页面不会出现在菜单里，
// 因此不存在"能点进去、点完被弹回首页"的路径。
const visibleMenus = computed(() =>
  buildNavMenus(auth.role).map((group) => ({
    ...group,
    items: group.items.map((item) => ({
      ...item,
      badge: item.badgeKey === 'knowledge' ? docCount.value || '' : ''
    }))
  }))
)

function go(item) {
  if (route.path !== item.path) router.push(item.path)
}

function onLogout() {
  auth.logout()
  router.replace('/login')
}
</script>

<style scoped>
.app-shell {
  display: flex;
  height: 100vh;
  background: var(--bg);
}
/* ---------- 侧边栏 ---------- */
.app-sidebar {
  width: 232px;
  flex: none;
  display: flex;
  flex-direction: column;
  background: #fff;
  border-right: 1px solid var(--line);
  overflow: hidden;
  transition: width .22s var(--ease), opacity .18s ease, border-color .22s ease;
}
/* 整条侧栏折叠：宽度归零，内容区自动占满；内部元素用固定宽度避免挤压换行 */
.app-shell.is-collapsed .app-sidebar {
  width: 0;
  opacity: 0;
  border-right: 0;
  pointer-events: none;
}
.app-sidebar > * { flex: none; width: 232px; }
.side-nav { flex: 1 1 auto; min-height: 0; }

.brand {
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 19px 20px 17px;
  cursor: pointer;
  user-select: none;
}
.brand-logo {
  width: 34px;
  height: 34px;
  border-radius: 10px;
  background: linear-gradient(140deg, #3a7cad 0%, #2f6b9d 52%, #235a86 100%);
  color: #fff;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 4px 12px -4px rgba(47, 107, 157, 0.55), inset 0 1px 0 rgba(255, 255, 255, 0.22);
  transition: transform var(--dur) var(--ease);
}
.brand:hover .brand-logo { transform: translateY(-1px); }
.brand-name {
  font-size: 17px;
  font-weight: 700;
  color: var(--text);
  letter-spacing: 0.8px;
}

/* 导航：分组标题与条目共用一套排版节奏 */
.side-nav {
  flex: 1;
  overflow-y: auto;
  padding: 2px 12px 14px;
  scrollbar-width: thin;
}
.nav-group-title,
.nav-group-plain {
  font-size: 11.5px;
  font-weight: 600;
  letter-spacing: 1px;
  color: #9aa7b8;
  padding: 9px 10px 5px;
}
.nav-group-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 6px;
  border: 0;
  background: transparent;
  cursor: pointer;
  user-select: none;
  transition: color var(--dur) var(--ease);
}
.nav-group-title:first-child { margin-top: 2px; }
.nav-group-title:hover { color: var(--brand-600); }
.group-arrow {
  font-size: 12px;
  color: #c3ccd8;
  transition: transform var(--dur) var(--ease), color var(--dur) var(--ease);
}
.nav-group-title:hover .group-arrow { color: var(--brand-500); }
.group-arrow.open { transform: rotate(0deg); }
.group-arrow:not(.open) { transform: rotate(-90deg); }

.nav-item {
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  margin: 1px 0;
  border-radius: 9px;
  font-size: 13.5px;
  color: #46566b;
  cursor: pointer;
  transition: background-color var(--dur) var(--ease), color var(--dur) var(--ease);
}
.nav-item:hover { background: #f5f8fc; color: var(--text); }
.nav-item.active {
  background: linear-gradient(90deg, var(--brand-100) 0%, #f3f8fc 100%);
  color: var(--brand-800);
  font-weight: 600;
}
/* 选中态左侧指示条：列表当前项的强锚点 */
.nav-item.active::before {
  content: "";
  position: absolute;
  left: 0;
  top: 8px;
  bottom: 8px;
  width: 3px;
  border-radius: 0 3px 3px 0;
  background: var(--brand-600);
}
.nav-item-standalone {
  margin: 4px 0 6px;
  padding: 9px 10px;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--brand-700);
  background: #f8fbfe;
  border: 1px solid #dcE9f4;
}
.nav-item-standalone:hover { background: var(--brand-50); border-color: var(--brand-200); color: var(--brand-800); }
.nav-item-standalone.active { background: var(--brand-100); border-color: var(--brand-200); color: var(--brand-800); }

.nav-ico { font-size: 15px; color: #8394a8; transition: color var(--dur) var(--ease); }
.nav-item:hover .nav-ico { color: #5d7793; }
.nav-item.active .nav-ico { color: var(--brand-600); }
.nav-badge {
  margin-left: auto;
  min-width: 20px;
  height: 18px;
  padding: 0 6px;
  border-radius: 999px;
  background: var(--brand-100);
  color: var(--brand-700);
  font-size: 11px;
  font-weight: 600;
  line-height: 18px;
  text-align: center;
}

.side-user {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 16px;
  border-top: 1px solid var(--line);
  background: linear-gradient(180deg, #fbfcfe, #fff);
}
.side-avatar {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: linear-gradient(140deg, #4a83b0, #27587f);
  color: #fff;
  font-size: 13.5px;
  font-weight: 600;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 2px 8px -2px rgba(47, 107, 157, 0.5);
}
.side-user-meta { flex: 1; min-width: 0; }
.side-user-name { font-size: 12.5px; font-weight: 600; color: var(--text); line-height: 1.4; }
.side-user-role { font-size: 11px; color: var(--muted); line-height: 1.4; }
.side-logout { color: #a9b4c2; cursor: pointer; transition: color var(--dur) var(--ease); }
.side-logout:hover { color: #c0392b; }

/* ---------- 顶栏 + 内容 ---------- */
.app-body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.app-topbar {
  height: 56px;
  flex: none;
  background: rgba(255, 255, 255, 0.88);
  backdrop-filter: saturate(180%) blur(10px);
  border-bottom: 1px solid var(--line);
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 26px;
  position: relative;
  z-index: 10;
}
.crumbs { display: flex; align-items: center; gap: 8px; font-size: 12.5px; }
.sidebar-toggle {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  margin-right: 4px;
  padding: 0;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fff;
  color: var(--text-2);
  cursor: pointer;
  flex: none;
  transition: background-color var(--dur) var(--ease), color var(--dur) var(--ease),
    border-color var(--dur) var(--ease);
}
.sidebar-toggle:hover { background: var(--brand-50); color: var(--brand-700); border-color: var(--brand-200); }
.sidebar-toggle:focus-visible { outline: 2px solid var(--brand-500); outline-offset: 2px; }
.crumb-root { color: #94a1b2; }
.crumb-sep { color: #d5dce5; font-size: 11px; }
.crumb-cur { color: var(--text); font-weight: 600; }
.top-right { display: flex; align-items: center; gap: 12px; font-size: 12.5px; }
.sys-status {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 10px;
  border-radius: 999px;
  background: var(--success-soft);
  color: #0f6b4c;
  font-size: 12px;
}
.sys-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #16a06b;
  box-shadow: 0 0 0 3px rgba(22, 160, 107, 0.14);
  animation: sys-breathe 2.6s ease-in-out infinite;
}
@keyframes sys-breathe {
  0%, 100% { box-shadow: 0 0 0 3px rgba(22, 160, 107, 0.14); }
  50% { box-shadow: 0 0 0 5px rgba(22, 160, 107, 0.05); }
}
.top-role {
  padding: 3px 10px;
  border-radius: 999px;
  background: var(--brand-50);
  color: var(--brand-700);
  font-weight: 600;
  font-size: 12px;
}
.top-logout { font-size: 16px; color: #a9b4c2; cursor: pointer; transition: color var(--dur) var(--ease); }
.top-logout:hover { color: #c0392b; }

.app-content {
  flex: 1;
  min-width: 0;
  overflow-y: auto;
  overflow-x: hidden; /* 横向滚动交给表格容器内部，整页不左右晃 */
  padding: 22px 26px 30px;
  background:
    radial-gradient(900px 320px at 10% -10%, #eaf0f8 0%, rgba(234, 240, 248, 0) 62%),
    var(--bg);
}

.fade-enter-active, .fade-leave-active { transition: opacity .18s; }
.fade-enter-from, .fade-leave-to { opacity: 0; }
</style>
