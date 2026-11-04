import { defineStore } from 'pinia'
import { authApi } from '../api'

const ROLE_LABEL = {
  admin: '管理员',
  technician: '技术员',
  approver: '股长',
  viewer: '查看员'
}

// localStorage 可能被其它版本/手工改坏，解析失败时按未登录处理，避免整页白屏
function readUser() {
  try {
    return JSON.parse(localStorage.getItem('gangu_user') || 'null')
  } catch {
    localStorage.removeItem('gangu_user')
    return null
  }
}

export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: localStorage.getItem('gangu_token') || '',
    user: readUser()
  }),
  getters: {
    isLoggedIn: (state) => Boolean(state.token),
    role: (state) => state.user?.role || '',
    roleLabel: (state) => ROLE_LABEL[state.user?.role] || state.user?.role || '',
    isAdmin: (state) => state.user?.role === 'admin',
    isTechnician: (state) => ['technician', 'admin'].includes(state.user?.role),
    isApprover: (state) => ['approver', 'admin'].includes(state.user?.role)
  },
  actions: {
    async login(username, password) {
      const data = await authApi.login({ username, password })
      this.token = data.token
      this.user = data.user
      localStorage.setItem('gangu_token', data.token)
      localStorage.setItem('gangu_user', JSON.stringify(data.user))
      return data
    },
    async loadMe() {
      if (!this.token) return null
      const user = await authApi.me()
      this.user = user
      localStorage.setItem('gangu_user', JSON.stringify(user))
      return user
    },
    logout() {
      this.token = ''
      this.user = null
      localStorage.removeItem('gangu_token')
      localStorage.removeItem('gangu_user')
    }
  }
})

export { ROLE_LABEL }
