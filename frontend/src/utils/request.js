// Axios Request Wrapper
// API请求封装

import axios from 'axios'
import { ElMessage } from 'element-plus'

export function clearAuthStorage() {
  localStorage.removeItem('token')
  localStorage.removeItem('token_type')
}

// 创建axios实例
const request = axios.create({
  baseURL: '/api/v1',
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json'
  }
})

// 请求拦截器
request.interceptors.request.use(
  (config) => {
    if (config.skipAuth) {
      return config
    }

    // 从localStorage获取token
    const token = localStorage.getItem('token')
    const tokenType = localStorage.getItem('token_type') || 'Bearer'

    if (token) {
      config.headers.Authorization = `${tokenType} ${token}`
    }

    return config
  },
  (error) => {
    return Promise.reject(error)
  }
)

// 响应拦截器
request.interceptors.response.use(
  (response) => {
    return response.data
  },
  (error) => {
    // 处理错误响应
    const { response } = error
    const suppressErrorMessage = error.config?.suppressErrorMessage
    const skipAuthRedirect = error.config?.skipAuthRedirect
    const silentAuthExpired = error.config?.silentAuthExpired
    const shouldShowErrorMessage = !suppressErrorMessage

    if (response) {
      const { status, data } = response

      switch (status) {
        case 400:
          if (shouldShowErrorMessage) {
            ElMessage.error(data.detail || '请求参数错误')
          }
          break
        case 401:
          // 未授权，清除token并跳转登录
          if (!skipAuthRedirect) {
            clearAuthStorage()
          }

          if (shouldShowErrorMessage && !silentAuthExpired) {
            ElMessage.error(data.detail || '登录已过期，请重新登录')
          }

          // 跳转登录页
          if (!skipAuthRedirect && window.location.pathname !== '/login') {
            window.location.href = '/login'
          }
          break
        case 403:
          if (!skipAuthRedirect) {
            clearAuthStorage()
          }

          if (shouldShowErrorMessage) {
            ElMessage.error('没有权限执行此操作')
          }

          if (!skipAuthRedirect && window.location.pathname !== '/login') {
            window.location.href = '/login'
          }
          break
        case 404:
          if (shouldShowErrorMessage) {
            ElMessage.error('请求的资源不存在')
          }
          break
        case 500:
          if (shouldShowErrorMessage) {
            ElMessage.error('服务器内部错误')
          }
          break
        default:
          if (shouldShowErrorMessage) {
            ElMessage.error(data.detail || '请求失败')
          }
      }
    } else {
      if (shouldShowErrorMessage) {
        ElMessage.error('网络连接失败，请检查网络')
      }
    }

    return Promise.reject(error)
  }
)

export default request
