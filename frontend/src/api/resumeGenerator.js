/**
 * AI简历生成 API 封装
 * 支持SSE流式响应
 */

import { clearAuthStorage } from '@/utils/request'

// DEPRECATED: 简历生成功能已弃用，以下代码仅保留供参考
const API_BASE = '/api/v1/resume-generator'

/**
 * 获取 JWT Token
 * @returns {string|null}
 */
function getToken() {
  return localStorage.getItem('token')
}

/**
 * 获取认证请求头
 * @returns {Object}
 */
function getAuthHeaders(contentType = 'application/json') {
  const token = getToken()
  const headers = {
    'Content-Type': contentType
  }
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }
  return headers
}

/**
 * 处理认证错误
 * @param {Response} response 
 */
function handleAuthError(response) {
  if (response.status === 401) {
    // 清除token并跳转到登录页
    clearAuthStorage()
    window.location.href = '/login'
    throw new Error('认证已过期，请重新登录')
  }
}

/**
 * 创建SSE连接进行对话
 * @param {Object} params
 * @param {string} params.message - 用户消息
 * @param {number|null} params.sessionId - 会话ID（首次为null）
 * @param {Function} onChunk - 接收到内容片段的回调
 * @param {Function} onDone - 完成的回调
 * @param {Function} onError - 错误回调
 * @returns {Function} abort - 取消请求的函数
 */
export function chatWithSSE({ message, sessionId }, { onChunk, onDone, onError }) {
  const controller = new AbortController()
  
  // 构建请求体
  const body = JSON.stringify({
    message,
    session_id: sessionId
  })
  
  // 获取认证头
  const headers = getAuthHeaders('application/json')
  headers['Accept'] = 'text/event-stream'
  
  fetch(`${API_BASE}/chat`, {
    method: 'POST',
    headers,
    body,
    signal: controller.signal
  })
    .then(async response => {
      handleAuthError(response)
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`)
      }
      
      const reader = response.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      
      let done = false
      while (!done) {
        const result = await reader.read()
        done = result.done

        if (done) break

        const { value } = result
        
        buffer += decoder.decode(value, { stream: true })
        
        // 解析SSE事件
        const lines = buffer.split('\n')
        buffer = lines.pop() || '' // 保留不完整的行
        
        for (const line of lines) {
          if (line.startsWith('data: ')) {
            try {
              const data = JSON.parse(line.slice(6))
              
              if (data.type === 'chunk') {
                onChunk?.(data.content)
              } else if (data.type === 'done') {
                onDone?.(data)
              } else if (data.type === 'error') {
                onError?.(data.message)
              }
            } catch (e) {
              console.warn('Failed to parse SSE data:', line)
            }
          }
        }
      }
    })
    .catch(error => {
      if (error.name !== 'AbortError') {
        onError?.(error.message)
      }
    })
  
  return () => controller.abort()
}

/**
 * 非流式对话接口
 * @param {Object} params
 * @returns {Promise<Object>}
 */
export async function chatJson({ message, sessionId }) {
  const response = await fetch(`${API_BASE}/chat/json`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: JSON.stringify({
      message,
      session_id: sessionId
    })
  })
  
  handleAuthError(response)
  
  if (!response.ok) {
    throw new Error(`HTTP error! status: ${response.status}`)
  }
  
  return response.json()
}

/**
 * 获取简历预览
 * @param {number} sessionId
 * @returns {Promise<Object>}
 */
export async function getPreview(sessionId) {
  const response = await fetch(`${API_BASE}/preview?session_id=${sessionId}`, {
    headers: getAuthHeaders()
  })
  
  handleAuthError(response)
  
  if (!response.ok) {
    throw new Error(`HTTP error! status: ${response.status}`)
  }
  
  return response.json()
}

/**
 * 导出简历
 * @param {number} sessionId
 * @param {string} format - json/markdown/html
 * @returns {Promise<Object>}
 */
export async function exportResume(sessionId, format = 'json') {
  const response = await fetch(`${API_BASE}/export?session_id=${sessionId}`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: JSON.stringify({ format })
  })
  
  handleAuthError(response)
  
  if (!response.ok) {
    throw new Error(`HTTP error! status: ${response.status}`)
  }
  
  return response.json()
}

/**
 * 下载导出的文件
 * @param {number} sessionId
 * @param {string} format
 */
export function downloadExport(sessionId, format = 'json') {
  const token = getToken()
  const url = `${API_BASE}/export/download?session_id=${sessionId}&format=${format}`
  
  if (token) {
    // 使用隐藏的iframe或form来下载，带上token
    const form = document.createElement('form')
    form.method = 'GET'
    form.action = url
    form.target = '_blank'
    
    // 添加token到header需要通过其他方式，这里简化处理
    // 实际项目中可以使用Blob下载
    const headers = new Headers({
      'Authorization': `Bearer ${token}`
    })
    
    fetch(url, { headers })
      .then(response => {
        if (!response.ok) {
          throw new Error('下载失败')
        }
        return response.blob()
      })
      .then(blob => {
        const downloadUrl = window.URL.createObjectURL(blob)
        const a = document.createElement('a')
        a.href = downloadUrl
        a.download = `resume_${sessionId}.${format}`
        document.body.appendChild(a)
        a.click()
        document.body.removeChild(a)
        window.URL.revokeObjectURL(downloadUrl)
      })
      .catch(error => {
        console.error('下载失败:', error)
        alert('下载失败，请稍后重试')
      })
  } else {
    // 无token直接打开（会401）
    window.open(url, '_blank')
  }
}

/**
 * 保存简历到数据库
 * @param {number} sessionId
 * @param {string} title - 简历标题
 * @returns {Promise<Object>}
 */
export async function saveResume(sessionId, title) {
  const response = await fetch(`${API_BASE}/save?session_id=${sessionId}`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: JSON.stringify({ title })
  })
  
  handleAuthError(response)
  
  if (!response.ok) {
    throw new Error(`HTTP error! status: ${response.status}`)
  }
  
  return response.json()
}

/**
 * 获取用户会话列表
 * @param {number} userId
 * @param {Object} options
 * @returns {Promise<Array>}
 */
export async function getSessions(userId, { skip = 0, limit = 10 } = {}) {
  const response = await fetch(
    `${API_BASE}/sessions?user_id=${userId}&skip=${skip}&limit=${limit}`,
    {
      headers: getAuthHeaders()
    }
  )
  
  handleAuthError(response)
  
  if (!response.ok) {
    throw new Error(`HTTP error! status: ${response.status}`)
  }
  
  return response.json()
}

/**
 * 获取会话详情
 * @param {number} sessionId
 * @returns {Promise<Object>}
 */
export async function getSessionDetail(sessionId) {
  const response = await fetch(`${API_BASE}/sessions/${sessionId}`, {
    headers: getAuthHeaders()
  })
  
  handleAuthError(response)
  
  if (!response.ok) {
    throw new Error(`HTTP error! status: ${response.status}`)
  }
  
  return response.json()
}

/**
 * 删除会话
 * @param {number} sessionId
 * @returns {Promise<void>}
 */
export async function deleteSession(sessionId) {
  const response = await fetch(`${API_BASE}/sessions/${sessionId}`, {
    method: 'DELETE',
    headers: getAuthHeaders()
  })
  
  handleAuthError(response)
  
  if (!response.ok) {
    throw new Error(`HTTP error! status: ${response.status}`)
  }
}

/**
 * 重置会话
 * @param {number} sessionId
 * @returns {Promise<Object>}
 */
export async function resetSession(sessionId) {
  const response = await fetch(`${API_BASE}/sessions/${sessionId}/reset`, {
    method: 'POST',
    headers: getAuthHeaders()
  })
  
  handleAuthError(response)
  
  if (!response.ok) {
    throw new Error(`HTTP error! status: ${response.status}`)
  }
  
  return response.json()
}

/**
 * 状态映射
 */
export const STATUS_LABELS = {
  init: '初始化',
  collecting_basic: '收集基本信息',
  collecting_education: '收集教育背景',
  collecting_work: '收集工作经历',
  collecting_skills: '收集技能',
  collecting_projects: '收集项目经验',
  generating: 'AI生成中',
  reviewing: '审阅中',
  completed: '已完成'
}

/**
 * 状态颜色映射
 */
export const STATUS_COLORS = {
  init: '#909399',
  collecting_basic: '#409EFF',
  collecting_education: '#409EFF',
  collecting_work: '#409EFF',
  collecting_skills: '#409EFF',
  collecting_projects: '#409EFF',
  generating: '#E6A23C',
  reviewing: '#E6A23C',
  completed: '#67C23A'
}
