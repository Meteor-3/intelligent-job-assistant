// User Store
// 用户状态管理 - Pinia

import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { login as loginApi, register as registerApi, getCurrentUser, logout as logoutApi } from '@/api/auth'
import { clearAuthStorage } from '@/utils/request'
import { clearStoredTokenIfInvalid, hasUsableToken, shouldClearAuthForError } from '@/utils/auth-state'

export const useUserStore = defineStore('user', () => {
  // 状态
  const token = ref(localStorage.getItem('token') || '')
  const tokenType = ref(localStorage.getItem('token_type') || 'Bearer')
  const userInfo = ref(null)
  const loading = ref(false)

  // 计算属性
  const isLoggedIn = computed(() => !!token.value && !!userInfo.value)
  const username = computed(() => userInfo.value?.username || '')
  const userRole = computed(() => userInfo.value?.role || '')

  /**
   * 用户登录
   * @param {string} email 
   * @param {string} password 
   */
  async function login(email, password) {
    loading.value = true
    try {
      const data = await loginApi(email, password)
      
      // 保存token
      token.value = data.access_token
      tokenType.value = data.token_type || 'Bearer'
      localStorage.setItem('token', data.access_token)
      localStorage.setItem('token_type', data.token_type || 'Bearer')
      
      // 获取用户信息
      await fetchUserInfo()
      
      return { success: true }
    } catch (error) {
      return {
        success: false,
        error,
        message: error.response?.data?.detail || '登录失败，请稍后重试'
      }
    } finally {
      loading.value = false
    }
  }

  /**
   * 用户注册
   * @param {Object} data - 注册信息
   */
  async function register(data) {
    loading.value = true
    try {
      await registerApi(data)
      return { success: true }
    } catch (error) {
      return { success: false, error }
    } finally {
      loading.value = false
    }
  }

  /**
   * 获取当前用户信息
   */
  async function fetchUserInfo(options = {}) {
    if (!hasUsableToken(token.value)) {
      logout()
      return null
    }
    
    try {
      const data = await getCurrentUser(options)
      userInfo.value = data
      return data
    } catch (error) {
      if (shouldClearAuthForError(error)) {
        logout()
      }
      throw error
    }
  }

  /**
   * 登出
   */
  function logout() {
    token.value = ''
    tokenType.value = 'Bearer'
    userInfo.value = null
    clearAuthStorage()
    logoutApi()
  }

  /**
   * 初始化 - 恢复登录状态
   */
  async function init() {
    clearStoredTokenIfInvalid()
    token.value = localStorage.getItem('token') || ''
    tokenType.value = localStorage.getItem('token_type') || 'Bearer'

    if (hasUsableToken(token.value)) {
      try {
        await fetchUserInfo({
          silentAuthExpired: true,
          skipAuthRedirect: true,
          suppressErrorMessage: true
        })
      } catch {
        // token无效，忽略
      }
    }
  }

  return {
    // 状态
    token,
    tokenType,
    userInfo,
    loading,
    // 计算属性
    isLoggedIn,
    username,
    userRole,
    // 方法
    login,
    register,
    fetchUserInfo,
    logout,
    init
  }
})
