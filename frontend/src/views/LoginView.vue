<template>
  <div class="login-page">
    <div class="login-hero">
      <div class="brand-line">
        <div class="logo">甘</div>
        <div>
          <div class="logo-name">甘谷云路</div>
          <div class="logo-sub">GAN GU YUN LU · ROAD O&M</div>
        </div>
      </div>
      <h1>县域公路<br />智慧运维数据底座</h1>
      <p class="lead">
        从一条巡查记录，到路段模型、规范依据、养护建议与工单闭环。
        数据贯通、模型承载、闭环反馈，全部在这里发生。
      </p>
      <div class="hero-stats">
        <div><b>3</b><span>条县道 · 214 km</span></div>
        <div><b>443</b><span>个模型节点</span></div>
        <div><b>1,200</b><span>条巡查记录</span></div>
        <div><b>RAG</b><span>条文检索增强</span></div>
      </div>
      <div class="flow">
        <div class="flow-node">感知层<small>巡查 / 检测 / 轨迹</small></div>
        <el-icon><Right /></el-icon>
        <div class="flow-node">模型层<small>element_id / LRS</small></div>
        <el-icon><Right /></el-icon>
        <div class="flow-node">决策层<small>建议 / 工单 / 指标</small></div>
      </div>
      <div class="hero-foot">甘谷县交通运输局公路养护管理站 · 内网部署</div>
    </div>

    <div class="login-panel">
      <div class="form-card">
        <h2>登录平台</h2>
        <p class="form-sub">使用站内账号登录，按角色开放菜单与操作权限。</p>
        <el-form :model="form" label-position="top" @submit.prevent="submit">
          <el-form-item label="账号">
            <el-input v-model="form.username" size="large" placeholder="请输入账号" autocomplete="username">
              <template #prefix><el-icon><User /></el-icon></template>
            </el-input>
          </el-form-item>
          <el-form-item label="密码">
            <el-input
              v-model="form.password"
              size="large"
              type="password"
              show-password
              placeholder="请输入密码"
              autocomplete="current-password"
              @keyup.enter="submit"
            >
              <template #prefix><el-icon><Lock /></el-icon></template>
            </el-input>
          </el-form-item>
          <div v-if="error" class="login-error">{{ error }}</div>
          <el-button type="primary" size="large" class="login-btn" :loading="loading" @click="submit">
            进入平台
          </el-button>
        </el-form>

        <el-divider content-position="left">演示账号</el-divider>
        <div class="demo-grid">
          <button v-for="item in demos" :key="item.username" class="demo-item" type="button" @click="fill(item)">
            <span class="demo-role">{{ item.label }}</span>
            <span class="demo-user mono">{{ item.username }}</span>
            <span class="demo-pass">{{ item.password }}</span>
          </button>
        </div>
        <p class="tip">点击账号卡片自动填充；密码仅用于本地演示环境。</p>
        <div class="api-tip">
          <el-icon><Link /></el-icon>
          <span>接口文档 <a href="/docs" target="_blank" rel="noopener">/docs</a> · 健康检查 <a href="/healthz" target="_blank" rel="noopener">/healthz</a></span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()
const loading = ref(false)
const error = ref('')
const form = reactive({ username: 'tech01', password: 'demo1234' })

const demos = [
  { label: '技术员', username: 'tech01', password: 'demo1234' },
  { label: '股长', username: 'approver01', password: 'demo1234' },
  { label: '管理员', username: 'admin', password: 'admin12345' },
  { label: '查看员', username: 'viewer01', password: 'demo1234' }
]

function fill(item) {
  form.username = item.username
  form.password = item.password
  error.value = ''
}

async function submit() {
  if (!form.username || !form.password) {
    error.value = '请输入账号与密码'
    return
  }
  loading.value = true
  error.value = ''
  try {
    await auth.login(form.username.trim(), form.password)
    const target = route.query.redirect || '/dashboard'
    router.replace(typeof target === 'string' ? target : '/dashboard')
  } catch (err) {
    error.value = err.message || '登录失败'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-page {
  min-height: 100vh;
  display: grid;
  grid-template-columns: minmax(0, 1.12fr) minmax(420px, 0.88fr);
  background:
    radial-gradient(760px 420px at 78% 8%, #eaf1f9 0%, rgba(234, 241, 249, 0) 60%),
    #f5f8fc;
}
.login-hero {
  position: relative;
  overflow: hidden;
  color: #fff;
  padding: 52px 64px 40px;
  background:
    radial-gradient(720px 340px at 82% -4%, rgba(96, 190, 230, 0.30), transparent 62%),
    radial-gradient(620px 420px at 6% 104%, rgba(38, 118, 178, 0.36), transparent 64%),
    linear-gradient(140deg, #071a30 0%, #0c2b4b 46%, #12507a 100%);
  display: flex;
  flex-direction: column;
}
.login-hero::before {
  content: "";
  position: absolute;
  inset: 0;
  background-image:
    linear-gradient(rgba(255, 255, 255, 0.035) 1px, transparent 1px),
    linear-gradient(90deg, rgba(255, 255, 255, 0.035) 1px, transparent 1px);
  background-size: 46px 46px;
  -webkit-mask-image: linear-gradient(180deg, #000 26%, transparent 88%);
  mask-image: linear-gradient(180deg, #000 26%, transparent 88%);
  pointer-events: none;
}
.brand-line { display: flex; align-items: center; gap: 14px; position: relative; z-index: 2; }
.logo {
  width: 46px;
  height: 46px;
  border-radius: 13px;
  background: linear-gradient(140deg, #4a9fd8 0%, #2f8fc4 48%, #1f9bb5 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 23px;
  font-weight: 700;
  letter-spacing: 0;
  box-shadow: 0 10px 26px -8px rgba(45, 160, 255, 0.6), inset 0 1px 0 rgba(255, 255, 255, 0.3);
}
.logo-name { font-size: 21px; font-weight: 700; letter-spacing: 2.4px; }
.logo-sub { font-size: 9.5px; color: #86b0d0; letter-spacing: 1.7px; margin-top: 3px; }
h1 {
  position: relative;
  z-index: 2;
  margin: 62px 0 18px;
  font-size: 43px;
  line-height: 1.3;
  letter-spacing: 1.2px;
  font-weight: 700;
  color: #fff;
}
h1 br { display: block; }
.lead {
  position: relative;
  z-index: 2;
  max-width: 552px;
  color: #a6c3da;
  line-height: 1.95;
  font-size: 14.5px;
  margin: 0;
}
.hero-stats {
  position: relative;
  z-index: 2;
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
  margin: 38px 0 0;
}
.hero-stats div {
  position: relative;
  padding-top: 14px;
}
.hero-stats div::before {
  content: "";
  position: absolute;
  left: 0;
  right: 0;
  top: 0;
  height: 1px;
  background: linear-gradient(90deg, rgba(255, 255, 255, 0.28), rgba(255, 255, 255, 0.04));
}
.hero-stats b {
  display: block;
  font-size: 27px;
  font-weight: 700;
  letter-spacing: 0.4px;
  font-variant-numeric: tabular-nums;
  line-height: 1.25;
}
.hero-stats span { color: #8fb4d2; font-size: 11.5px; }
.flow { position: relative; z-index: 2; display: flex; align-items: center; gap: 10px; margin-top: 46px; color: #7fa8c7; flex-wrap: wrap; }
.flow-node {
  background: rgba(255, 255, 255, 0.07);
  border: 1px solid rgba(255, 255, 255, 0.13);
  border-radius: 11px;
  padding: 10px 16px;
  backdrop-filter: blur(6px);
  transition: background-color var(--dur) var(--ease), border-color var(--dur) var(--ease);
}
.flow-node:hover { background: rgba(255, 255, 255, 0.11); border-color: rgba(255, 255, 255, 0.22); }
.flow-node div { font-size: 13.5px; color: #e7f2fb; }
.flow-node small { display: block; margin-top: 4px; font-size: 10.5px; color: #8fb4d2; }
.hero-foot {
  position: relative;
  z-index: 2;
  margin-top: auto;
  padding-top: 36px;
  color: #6d93b1;
  font-size: 11.5px;
  letter-spacing: 0.6px;
}
.login-panel { display: flex; align-items: center; justify-content: center; padding: 40px 56px; }
.form-card {
  width: 100%;
  max-width: 428px;
  background: #fff;
  border-radius: 20px;
  padding: 34px 36px 26px;
  box-shadow: 0 24px 60px -30px rgba(15, 39, 68, 0.35), 0 2px 8px rgba(15, 39, 68, 0.04);
  border: 1px solid #e9eff7;
}
h2 { font-size: 23px; margin: 0 0 8px; font-weight: 650; letter-spacing: 0.3px; color: var(--text); }
.form-sub { color: var(--muted); font-size: 12.5px; margin: 0 0 24px; line-height: 1.7; }
.login-btn {
  width: 100%;
  height: 46px;
  font-size: 15px;
  margin-top: 6px;
  letter-spacing: 3px;
  border-radius: 10px;
  box-shadow: 0 8px 20px -10px rgba(47, 107, 157, 0.7);
}
.login-error {
  background: var(--danger-soft);
  border: 1px solid #f3d3ce;
  color: #a3332a;
  border-radius: 9px;
  padding: 9px 12px;
  font-size: 12.5px;
  margin-bottom: 12px;
}
.demo-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.demo-item {
  text-align: left;
  border: 1px solid var(--line);
  background: #fafcfe;
  border-radius: 10px;
  padding: 9px 12px;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 2px;
  transition: border-color var(--dur) var(--ease), background-color var(--dur) var(--ease),
    transform var(--dur) var(--ease);
}
.demo-item:hover {
  border-color: var(--brand-300);
  background: var(--brand-50);
  transform: translateY(-1px);
}
.demo-role { font-size: 12px; color: #33415a; font-weight: 600; }
.demo-user { font-size: 11px; color: var(--brand-600); }
.demo-pass { font-size: 10px; color: #9aa7b8; }
.tip { color: #9aa7b8; font-size: 11px; margin: 10px 0 18px; }
.api-tip {
  border-top: 1px solid var(--line);
  padding-top: 14px;
  color: #6b7c92;
  font-size: 12px;
  display: flex;
  align-items: center;
  gap: 6px;
}
.api-tip a { color: var(--brand-600); }
.api-tip a:hover { text-decoration: underline; }
@media (max-width: 1080px) {
  .login-page { grid-template-columns: 1fr; }
  .login-hero { display: none; }
  .login-panel { padding: 24px; }
}
</style>
