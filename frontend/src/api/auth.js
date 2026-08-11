// Authentication API
// 用户认证接口封装

import request, { clearAuthStorage } from '@/utils/request'

function toCamelCase(obj) {
  if (!obj || typeof obj !== 'object') return obj
  if (Array.isArray(obj)) return obj.map(toCamelCase)

  const mapping = {
    full_name: 'fullName',
    is_active: 'isActive',
    is_superuser: 'isSuperuser',
    created_at: 'createdAt',
    updated_at: 'updatedAt'
  }

  const result = {}
  for (const [key, value] of Object.entries(obj)) {
    result[mapping[key] || key] = toCamelCase(value)
  }
  return result
}

/**
 * 用户登录
 * @param {string} email - 用户邮箱
 * @param {string} password - 用户密码
 * @returns {Promise<{access_token: string, token_type: string}>}
 */
export function login(email, password) {
  // username 字段实际传递 email
  const formData = new URLSearchParams()
  formData.append('username', email)
  formData.append('password', password)

  return request.post('/auth/login', formData, {
    skipAuth: true,
    suppressErrorMessage: true,
    headers: {
      'Content-Type': 'application/x-www-form-urlencoded'
    }
  })
}

/**
 * 请求密码重置链接
 * @param {string} email - 用户邮箱
 * @returns {Promise<{message: string, reset_url?: string}>}
 */
export function forgotPassword(email) {
  return request.post('/auth/forgot-password', { email }, {
    skipAuth: true,
    suppressErrorMessage: true
  })
}

/**
 * 使用重置 token 设置新密码
 * @param {{token: string, password: string, confirm_password: string}} payload
 * @returns {Promise<{message: string}>}
 */
export function resetPassword(payload) {
  return request.post('/auth/reset-password', payload, {
    skipAuth: true,
    suppressErrorMessage: true
  })
}

/**
 * 用户注册
 * @param {Object} data - 注册信息
 * @param {string} data.email - 邮箱
 * @param {string} data.username - 用户名
 * @param {string} data.password - 密码
 * @param {string} [data.full_name] - 全名
 * @param {string} [data.role] - 角色 (candidate/interviewer)
 * @returns {Promise<Object>} 用户信息
 */
export function register(data) {
  return request.post('/auth/register', data, {
    suppressErrorMessage: true
  })
}

/**
 * 获取当前用户信息
 * @returns {Promise<Object>} 用户信息
 */
export function getCurrentUser(config = {}) {
  return request.get('/auth/me', config).then(toCamelCase)
}

/**
 * 登出（清除本地token）
 */
export function logout() {
  clearAuthStorage()
}

/**
 * 更新用户岗位偏好
 * @param {string} category - 岗位类型 ('technology' | 'finance' | 'sales')
 * @returns {Promise<Object>} 更新后的用户信息
 */
export function updateUserCategory(category) {
  return request.patch('/auth/me', { category }).then(toCamelCase)
}


/**
 * ??????????
 * @param {{current_password: string, new_password: string, confirm_password: string}} payload
 * @returns {Promise<{message: string}>}
 */
export function changePassword(payload) {
  return request.post('/auth/change-password', payload, {
    suppressErrorMessage: true
  })
}
