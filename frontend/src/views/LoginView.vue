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
.login-page { min-height: 100vh; display: grid; grid-template-columns: minmax(0, 1.15fr) minmax(420px, 0.85fr); background: #f4f7fb; }
.login-hero {
  position: relative; overflow: hidden; color: #fff; padding: 52px 64px 40px;
  background:
    radial-gradient(700px 320px at 80% 0%, rgba(34, 211, 238, 0.28), transparent 60%),
    radial-gradient(600px 400px at 10% 100%, rgba(22, 119, 255, 0.32), transparent 65%),
    linear-gradient(140deg, #071a31 0%, #0b2b50 48%, #0d4b73 100%);
  display: flex; flex-direction: column;
}
.login-hero::before {
  content: ""; position: absolute; inset: 0;
  background-image:
    linear-gradient(rgba(255,255,255,0.035) 1px, transparent 1px),
    linear-gradient(90deg, rgba(255,255,255,0.035) 1px, transparent 1px);
  background-size: 48px 48px; mask-image: linear-gradient(180deg, #000 30%, transparent 90%);
}
.brand-line { display: flex; align-items: center; gap: 14px; position: relative; z-index: 2; }
.logo { width: 48px; height: 48px; border-radius: 13px; background: linear-gradient(135deg, #3b9dff, #1fd1c5); display: flex; align-items: center; justify-content: center; font-size: 24px; font-weight: 700; box-shadow: 0 10px 26px rgba(45, 160, 255, 0.4); }
.logo-name { font-size: 22px; font-weight: 700; letter-spacing: 2px; }
.logo-sub { font-size: 10px; color: #87b4d4; letter-spacing: 1.6px; margin-top: 2px; }
h1 { position: relative; z-index: 2; margin: 64px 0 18px; font-size: 44px; line-height: 1.28; letter-spacing: 1px; font-weight: 700; }
h1 br { display: block; }
.lead { position: relative; z-index: 2; max-width: 560px; color: #a8c6dd; line-height: 1.9; font-size: 15px; margin: 0; }
.hero-stats { position: relative; z-index: 2; display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 16px; margin: 40px 0 0; }
.hero-stats div { border-top: 1px solid rgba(255,255,255,0.16); padding-top: 14px; }
.hero-stats b { display: block; font-size: 28px; font-weight: 700; letter-spacing: 0.5px; }
.hero-stats span { color: #8fb6d3; font-size: 12px; }
.flow { position: relative; z-index: 2; display: flex; align-items: center; gap: 12px; margin-top: 48px; color: #7fa8c7; }
.flow-node { background: rgba(255,255,255,0.07); border: 1px solid rgba(255,255,255,0.12); border-radius: 10px; padding: 10px 16px; backdrop-filter: blur(6px); }
.flow-node div { font-size: 14px; color: #e7f2fb; }
.flow-node small { display: block; margin-top: 4px; font-size: 11px; color: #8fb6d3; }
.hero-foot { position: relative; z-index: 2; margin-top: auto; padding-top: 36px; color: #6f97b6; font-size: 12px; letter-spacing: 0.5px; }
.login-panel { display: flex; align-items: center; justify-content: center; padding: 40px 56px; }
.form-card { width: 100%; max-width: 430px; background: #fff; border-radius: 18px; padding: 34px 36px 28px; box-shadow: 0 18px 50px rgba(15, 39, 68, 0.12); border: 1px solid #e8eef7; }
h2 { font-size: 24px; margin: 0 0 8px; font-weight: 650; }
.form-sub { color: #6b7a90; font-size: 13px; margin: 0 0 24px; line-height: 1.7; }
.login-btn { width: 100%; height: 46px; font-size: 15px; margin-top: 4px; letter-spacing: 2px; }
.login-error { background: #fef2f2; border: 1px solid #fecaca; color: #b91c1c; border-radius: 8px; padding: 9px 12px; font-size: 13px; margin-bottom: 12px; }
.demo-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.demo-item { text-align: left; border: 1px solid #e6ebf2; background: #f8fafc; border-radius: 9px; padding: 9px 12px; cursor: pointer; display: flex; flex-direction: column; gap: 3px; transition: all 0.15s; }
.demo-item:hover { border-color: #1677ff; background: #eff6ff; }
.demo-role { font-size: 12px; color: #334155; font-weight: 600; }
.demo-user { font-size: 11px; color: #1677ff; }
.demo-pass { font-size: 10px; color: #94a3b8; }
.tip { color: #94a3b8; font-size: 11px; margin: 10px 0 18px; }
.api-tip { border-top: 1px solid #eef2f7; padding-top: 14px; color: #64748b; font-size: 12px; display: flex; align-items: center; gap: 6px; }
.api-tip a { color: #1677ff; }
@media (max-width: 1080px) {
  .login-page { grid-template-columns: 1fr; }
  .login-hero { display: none; }
  .login-panel { padding: 24px; }
}
</style>
