// Resume API
// 简历管理接口封装

import request from '@/utils/request'

// ============== 字段映射工具 ==============

/**
 * 后端 snake_case -> 前端 camelCase
 */
function toCamelCase(obj) {
  if (!obj) return obj
  if (Array.isArray(obj)) return obj.map(toCamelCase)
  if (typeof obj !== 'object') return obj

  const mapping = {
    'original_filename': 'originalFilename',
    'file_size': 'fileSize',
    'file_type': 'fileType',
    'file_path': 'filePath',
    'title': 'title',
    'user_id': 'userId',
    'progress_message': 'progressMessage',
    'raw_content': 'rawContent',
    'parsed_data': 'parsedData',
    'corrected_data': 'correctedData',
    'error_message': 'errorMessage',
    'created_at': 'createdAt',
    'updated_at': 'updatedAt',
    'parsed_at': 'parsedAt',
    'page_size': 'pageSize'
  }

  const result = {}
  for (const [key, value] of Object.entries(obj)) {
    const newKey = mapping[key] || key
    result[newKey] = toCamelCase(value)
  }
  return result
}

/**
 * 前端 camelCase -> 后端 snake_case
 */
function toSnakeCase(obj) {
  if (!obj) return obj
  if (Array.isArray(obj)) return obj.map(toSnakeCase)
  if (typeof obj !== 'object') return obj

  const mapping = {
    'originalFilename': 'original_filename',
    'fileSize': 'file_size',
    'fileType': 'file_type',
    'filePath': 'file_path',
    'title': 'title',
    'userId': 'user_id',
    'progressMessage': 'progress_message',
    'rawContent': 'raw_content',
    'parsedData': 'parsed_data',
    'correctedData': 'corrected_data',
    'errorMessage': 'error_message',
    'createdAt': 'created_at',
    'updatedAt': 'updated_at',
    'parsedAt': 'parsed_at',
    'pageSize': 'page_size'
  }

  const result = {}
  for (const [key, value] of Object.entries(obj)) {
    const newKey = mapping[key] || key
    result[newKey] = toSnakeCase(value)
  }
  return result
}

// ============== API 函数 ==============

/**
 * 上传简历
 * @param {File} file - 简历文件 (PDF/DOC/DOCX/TXT/PNG/JPG)
 * @param {number} [userId] - 用户ID (可选，后端会从token获取)
 * @param {Function} [onUploadProgress] - 上传进度回调
 * @returns {Promise<Object>} 简历信息
 */
export async function uploadResume(file, userId, onUploadProgress) {
  const formData = new FormData()
  formData.append('file', file)
  if (userId) {
    formData.append('user_id', userId)
  }

  const response = await request.post('/resumes/upload', formData, {
    headers: {
      'Content-Type': 'multipart/form-data'
    },
    onUploadProgress: (progressEvent) => {
      if (onUploadProgress) {
        const percent = Math.round((progressEvent.loaded * 100) / progressEvent.total)
        onUploadProgress(percent)
      }
    }
  })

  return toCamelCase(response)
}

/**
 * 获取简历列表
 * @param {Object} [params] - 查询参数
 * @param {number} [params.userId] - 用户ID筛选
 * @param {number} [params.skip=0] - 跳过记录数
 * @param {number} [params.limit=100] - 返回记录数
 * @returns {Promise<{items: Array, total: number, page: number, pageSize: number}>}
 */
export async function getResumes(params = {}) {
  const snakeParams = toSnakeCase(params)
  const response = await request.get('/resumes', { params: snakeParams })
  return toCamelCase(response)
}

/**
 * 获取简历详情
 * @param {number} resumeId - 简历ID
 * @returns {Promise<Object>} 简历详情
 */
export async function getResume(resumeId) {
  const response = await request.get(`/resumes/${resumeId}`)
  return toCamelCase(response)
}

/**
 * 删除简历
 * @param {number} resumeId - 简历ID
 * @returns {Promise<{id: number, message: string}>}
 */
export async function deleteResume(resumeId) {
  return request.delete(`/resumes/${resumeId}`)
}

/**
 * 获取简历原始内容 (OCR文本)
 * @param {number} resumeId - 简历ID
 * @returns {Promise<Object>} 原始内容
 */
export async function getResumeContent(resumeId) {
  const response = await request.get(`/resumes/${resumeId}/content`)
  return toCamelCase(response)
}

/**
 * 触发简历解析
 * @param {number} resumeId - 简历ID
 * @returns {Promise<Object>} 解析状态
 */
export async function parseResume(resumeId) {
  const response = await request.post(`/resumes/${resumeId}/parse`)
  return toCamelCase(response)
}

/**
 * 获取解析结果
 * @param {number} resumeId - 简历ID
 * @returns {Promise<Object>} 解析结果
 */
export async function getParseResult(resumeId) {
  const response = await request.get(`/resumes/${resumeId}/parse`)
  return toCamelCase(response)
}

export async function createResume(title) {
  const response = await request.post('/resumes/create', { title })
  return toCamelCase(response)
}

export async function correctResume(resumeId, correctedData, title) {
  const payload = { corrected_data: correctedData }
  if (title !== undefined) {
    payload.title = title
  }
  const response = await request.post(`/resumes/${resumeId}/correct`, payload)
  return toCamelCase(response)
}

export async function updateResume(id, data) {
  if (data.correctedData !== undefined) {
    return correctResume(id, data.correctedData, data.title)
  }
  const payload = {}
  if (data.title !== undefined) payload.title = data.title
  if (data.status !== undefined) payload.status = data.status
  const response = await request.put(`/resumes/${id}`, payload)
  return toCamelCase(response)
}

/**
 * 导出简历 PDF
 * @param {number} resumeId - 简历ID
 * @returns {Promise<Blob>} PDF 文件 Blob
 */
export async function exportResumePdf(resumeId) {
  return request.get(`/resumes/${resumeId}/export/pdf`, {
    responseType: 'blob'
  })
}

/**
 * 创建进度监听器 (Server-Sent Events)
 * @param {number} resumeId - 简历ID
 * @param {Function} onProgress - 进度回调 (data) => void
 * @param {Function} [onError] - 错误回调
 * @param {Function} [onComplete] - 完成回调
 * @returns {EventSource} 事件源对象
 */
export function createProgressListener(resumeId, onProgress, onError, onComplete) {
  const baseURL = '/api/v1'
  const token = localStorage.getItem('token')
  const progressURL = new URL(`${baseURL}/resumes/${resumeId}/progress`, window.location.origin)

  if (token) {
    progressURL.searchParams.set('token', token)
  }

  const eventSource = new EventSource(progressURL.toString())

  eventSource.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data)
      
      if (data.done) {
        eventSource.close()
        if (onComplete) onComplete()
        return
      }

      onProgress(toCamelCase(data))

      // 处理完成或错误状态
      if (data.status === 'ready' || data.status === 'error' || data.status === 'failed') {
        eventSource.close()
        if (onComplete) onComplete()
      }
    } catch (e) {
      console.error('Failed to parse SSE data:', e)
    }
  }

  eventSource.onerror = (error) => {
    console.error('SSE connection error:', error)

    if (eventSource.readyState === EventSource.CLOSED && onError) {
      onError(error)
    }
  }

  return eventSource
}

/**
 * 格式化文件大小
 * @param {number} bytes - 字节数
 * @returns {string} 格式化后的字符串
 */
export function formatFileSize(bytes) {
  if (!bytes) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB']
  let i = 0
  let size = bytes
  while (size >= 1024 && i < units.length - 1) {
    size /= 1024
    i++
  }
  return `${size.toFixed(i > 0 ? 1 : 0)} ${units[i]}`
}

/**
 * 获取文件类型图标
 * @param {string} fileType - 文件类型
 * @returns {string} 图标名称
 */
export function getFileTypeIcon(fileType) {
  const icons = {
    'pdf': 'Document',
    'doc': 'Document',
    'docx': 'Document',
    'txt': 'Document',
    'png': 'Picture',
    'jpg': 'Picture',
    'jpeg': 'Picture'
  }
  return icons[fileType?.toLowerCase()] || 'Document'
}

/**
 * 获取状态标签类型
 * @param {string} status - 状态值
 * @returns {string} Element Plus tag type
 */
export function getStatusType(status) {
  const types = {
    'uploaded': 'info',
    'processing': 'warning',
    'parsed': 'success',
    'ready': 'success',
    'draft': 'info',
    'error': 'danger'
  }
  return types[status] || 'info'
}

/**
 * 获取状态显示文本
 * @param {string} status - 状态值
 * @returns {string} 中文显示文本
 */
export function getStatusText(status) {
  const texts = {
    'uploaded': '已上传',
    'processing': '处理中',
    'parsed': '已解析',
    'ready': '已就绪',
    'draft': '草稿',
    'error': '解析失败'
  }
  return texts[status] || status
}

export function isUsableResume(resume) {
  return resume?.status === 'ready'
}

/**
 * 简历 AI 诊断
 * @param {number} resumeId - 简历ID
 * @returns {Promise<Object>} 诊断结果
 */
export async function healthCheck(resumeId) {
  const response = await request.post(`/resumes/${resumeId}/health-check`)
  return toCamelCase(response)
}

/**
 * 简历定向优化
 * @param {number} resumeId - 简历ID
 * @param {number} jobId - 岗位ID
 * @param {number} matchId - 匹配结果ID
 * @returns {Promise<Object>} 定向优化结果
 */
export async function targetedOptimize(resumeId, jobId, matchId) {
  const response = await request.post(`/resumes/${resumeId}/targeted-optimize`, {
    job_id: jobId,
    match_id: matchId
  })
  return toCamelCase(response)
}

/**
 * 从简历对象中提取技能列表
 * 优先使用 correctedData，其次使用 parsedData
 * @param {Object} resume - 简历对象
 * @returns {string[]} 技能列表
 */
export function extractSkillsFromResume(resume) {
  if (!resume) return []

  const data = resume.correctedData || resume.parsedData
  if (!data) return []

  const skills = new Set()

  for (const skill of data.skills || []) {
    if (typeof skill === 'string' && skill.trim()) {
      skills.add(skill.trim())
    }
  }

  for (const project of data.projects || []) {
    for (const tech of project?.technologies || []) {
      if (typeof tech === 'string' && tech.trim()) {
        skills.add(tech.trim())
      }
    }
  }

  return Array.from(skills)
}

/**
 * 获取最近一份已解析简历的技能列表
 * @returns {Promise<string[]>} 技能列表
 */
export async function getPrimaryResumeSkills() {
  const response = await getResumes({ limit: 20 })
  const resumes = (response.items || [])
    .filter(item => item.status === 'ready')
    .sort((left, right) => {
      const leftTime = new Date(left.updatedAt || left.createdAt || 0).getTime()
      const rightTime = new Date(right.updatedAt || right.createdAt || 0).getTime()
      return rightTime - leftTime
    })

  return extractSkillsFromResume(resumes[0])
}
