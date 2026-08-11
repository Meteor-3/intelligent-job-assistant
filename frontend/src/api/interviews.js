// Interviews API
// 面试历史列表接口封装

import request from '@/utils/request'
import { mapObjectKeysDeep } from './utils/caseMapping'
import { formatShanghaiDateTime } from '@/utils/datetime'

// ============== 字段映射工具 ==============

/**
 * 后端 snake_case -> 前端 camelCase
 */
function toCamelCase(obj) {
  const mapping = {
    'user_id': 'userId',
    'resume_id': 'resumeId',
    'current_question_idx': 'currentQuestionIdx',
    'started_at': 'startedAt',
    'completed_at': 'completedAt',
    'question_count': 'questionCount',
    'created_at': 'createdAt',
    'updated_at': 'updatedAt',
    'interview_id': 'interviewId',
    'question_id': 'questionId',
    'is_follow_up': 'isFollowUp',
    'question_idx': 'questionIdx',
    'job_category': 'jobCategory'
  }

  return mapObjectKeysDeep(obj, mapping)
}

// ============== 状态常量 ==============

export const INTERVIEW_STATUS = {
  PENDING: 'pending',
  IN_PROGRESS: 'in_progress',
  COMPLETED: 'completed',
  CANCELLED: 'cancelled'
}

export const STATUS_LABELS = {
  pending: '待开始',
  in_progress: '进行中',
  completed: '已完成',
  cancelled: '已取消'
}

export const STATUS_COLORS = {
  pending: '#909399',
  in_progress: '#409EFF',
  completed: '#67C23A',
  cancelled: '#F56C6C'
}

export const STATUS_TYPES = {
  pending: 'info',
  in_progress: 'primary',
  completed: 'success',
  cancelled: 'danger'
}

// ============== REST API ==============

/**
 * 获取面试列表（支持分页和筛选）
 * @param {Object} params - 查询参数
 * @param {number} [params.skip=0] - 跳过数量
 * @param {number} [params.limit=20] - 返回数量
 * @param {string} [params.status] - 状态筛选
 * @param {string} [params.startDate] - 开始日期
 * @param {string} [params.endDate] - 结束日期
 * @returns {Promise<Object>} 面试列表
 */
export async function getInterviews(params = {}) {
  const response = await request.get('/interview/sessions', { params })
  const items = Array.isArray(response?.items)
    ? response.items.map(toCamelCase)
    : Array.isArray(response)
      ? response.map(toCamelCase)
      : []

  return {
    items,
    total: typeof response?.total === 'number' ? response.total : items.length
  }
}

/**
 * 获取面试详情
 * @param {number} interviewId - 面试ID
 * @returns {Promise<Object>} 面试详情
 */
export async function getInterviewDetail(interviewId) {
  const response = await request.get(`/interview/sessions/${interviewId}`)
  return toCamelCase(response)
}

/**
 * 获取面试统计
 * @param {number} interviewId - 面试ID
 * @returns {Promise<Object>} 统计信息
 */
export async function getInterviewStats(interviewId) {
  const response = await request.get(`/interview/sessions/${interviewId}/statistics`)
  return toCamelCase(response)
}

/**
 * 取消面试（更新状态为cancelled）
 * @param {number} interviewId - 面试ID
 * @returns {Promise<Object>} 更新结果
 */
export async function cancelInterview(interviewId) {
  const response = await request.delete(`/interviews/${interviewId}`)
  return toCamelCase(response)
}

// ============== 工具函数 ==============

/**
 * 获取状态标签
 * @param {string} status - 状态值
 * @returns {string} 状态标签
 */
export function getStatusLabel(status) {
  return STATUS_LABELS[status] || status
}

/**
 * 获取状态颜色
 * @param {string} status - 状态值
 * @returns {string} 颜色值
 */
export function getStatusColor(status) {
  return STATUS_COLORS[status] || '#909399'
}

/**
 * 获取状态类型（用于Element Plus Tag）
 * @param {string} status - 状态值
 * @returns {string} 类型值
 */
export function getStatusType(status) {
  return STATUS_TYPES[status] || 'info'
}

/**
 * 格式化日期时间
 * @param {string} dateStr - 日期字符串
 * @returns {string} 格式化后的日期
 */
export function formatDateTime(dateStr) {
  return formatShanghaiDateTime(dateStr)
}

/**
 * 格式化持续时间（分钟）
 * @param {string} startedAt - 开始时间
 * @param {string} completedAt - 完成时间
 * @returns {string} 持续时间
 */
export function formatDuration(startedAt, completedAt) {
  if (!startedAt || !completedAt) return '-'
  const start = new Date(startedAt)
  const end = new Date(completedAt)
  const minutes = Math.round((end - start) / 1000 / 60)
  if (minutes < 60) {
    return `${minutes}分钟`
  }
  const hours = Math.floor(minutes / 60)
  const remainingMinutes = minutes % 60
  return `${hours}小时${remainingMinutes}分钟`
}

/**
 * 格式化分数
 * @param {number} score - 分数
 * @returns {string} 格式化后的分数
 */
export function formatScore(score) {
  if (score === null || score === undefined) return '-'
  return Math.round(score)
}
