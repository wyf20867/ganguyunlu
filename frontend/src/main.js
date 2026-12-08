import axios from 'axios'
import { createApp } from 'vue'
import { createPinia } from 'pinia'
import http from './api/http'
import { installMockApi } from './mock'
import ElementPlus from 'element-plus'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'
import 'element-plus/dist/index.css'
import App from './App.vue'
import router from './router'
import './styles/global.css'

if (import.meta.env.VITE_DEMO === '1') {
  // 演示模式：axios 默认走 XHR，必须切到 fetch 才能被 mock 拦截
  axios.defaults.adapter = 'fetch'
  http.defaults.adapter = 'fetch'
  installMockApi()
}

const app = createApp(App)
for (const [key, component] of Object.entries(ElementPlusIconsVue)) {
  app.component(key, component)
}
app.use(createPinia())
app.use(router)
app.use(ElementPlus, { locale: zhCn })
app.mount('#app')
