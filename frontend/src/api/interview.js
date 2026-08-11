// Interview API
// 面试系统接口封装 (WebSocket + REST)

import request from '@/utils/request'
import { mapObjectKeysDeep } from './utils/caseMapping'

function resolveWsBaseUrl() {
  const envBase = import.meta.env.VITE_WS_BASE_URL
  if (envBase && typeof envBase === 'string') {
    return envBase.replace(/\/$/, '')
  }

  const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  const host = window.location.hostname
  const port = import.meta.env.VITE_WS_PORT || '8000'
  return `${wsProtocol}//${host}:${port}`
}

// ============== 字段映射工具 ==============

/**
 * 后端 snake_case -> 前端 camelCase
 */
function toCamelCase(obj) {
  const mapping = {
    'user_id': 'userId',
    'resume_id': 'resumeId',
    'job_id': 'jobId',
    'match_id': 'matchId',
    'total_score': 'totalScore',
    'answer_count': 'answeredCount',
    'average_score': 'avgScore',
    'follow_up_count': 'followUpCount',
    'duration_minutes': 'durationMinutes',
    'total_questions': 'totalQuestions',
    'current_question_idx': 'currentQuestionIdx',
    'started_at': 'startedAt',
    'completed_at': 'completedAt',
    'question_count': 'questionCount',
    'created_at': 'createdAt',
    'updated_at': 'updatedAt',
    'interview_id': 'interviewId',
    'question_id': 'questionId',
    'parent_question_id': 'parentQuestionId',
    'question_category': 'questionCategory',
    'is_follow_up': 'isFollowUp',
    'question_idx': 'questionIdx',
    'current_phase': 'currentPhase',
    'current_question': 'currentQuestion',
    'evaluation_source': 'evaluationSource',
    'evaluation_breakdown': 'evaluationBreakdown',
    'evaluation_confidence': 'evaluationConfidence',
    'processing_state': 'processingState',
    'question_source': 'questionSource'
  }

  return mapObjectKeysDeep(obj, mapping)
}

/**
 * 前端 camelCase -> 后端 snake_case
 */
function toSnakeCase(obj) {
  const mapping = {
    'userId': 'user_id',
    'resumeId': 'resume_id',
    'jobId': 'job_id',
    'matchId': 'match_id',
    'currentQuestionIdx': 'current_question_idx',
    'startedAt': 'started_at',
    'completedAt': 'completed_at',
    'questionCount': 'question_count',
    'createdAt': 'created_at',
    'updatedAt': 'updated_at',
    'interviewId': 'interview_id',
    'questionId': 'question_id',
    'parentQuestionId': 'parent_question_id',
    'questionCategory': 'question_category',
    'isFollowUp': 'is_follow_up',
    'questionIdx': 'question_idx',
    'evaluationSource': 'evaluation_source',
    'evaluationBreakdown': 'evaluation_breakdown',
    'evaluationConfidence': 'evaluation_confidence'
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

export const INTERVIEW_PROCESSING_STATE = {
  IDLE: 'idle',
  EVALUATING: 'evaluating',
  FETCHING_QUESTION: 'fetching_question',
  GENERATING_FOLLOWUP: 'generating_followup',
  COMPLETING: 'completing'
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

export const MESSAGE_ROLES = {
  CANDIDATE: 'candidate',
  INTERVIEWER: 'interviewer',
  SYSTEM: 'system'
}

// ============== REST API ==============

/**
 * 创建面试会话
 * @param {Object} data - 创建参数
 * @param {number} [data.resumeId] - 关联简历ID
 * @param {number} [data.jobId] - 关联JD ID
 * @param {number} [data.matchId] - 关联匹配结果ID
 * @param {number} [data.questionCount=10] - 题目数量
 * @param {string[]} [data.categories] - 分类筛选
 * @param {string} [data.jobCategory] - 岗位类型 (technology/finance/sales)
 * @returns {Promise<Object>} 面试会话信息
 */
export async function createInterviewSession(data = {}) {
  const snakeData = toSnakeCase(data)
  const response = await request.post('/interview/sessions', snakeData)
  return toCamelCase(response)
}

/**
 * 获取面试列表
 * @param {number} [limit=20] - 返回数量
 * @returns {Promise<Array>} 面试列表
 */
export async function getInterviewSessions(limit = 20) {
  const response = await request.get('/interview/sessions', { params: { limit } })
  return response.map(toCamelCase)
}

/**
 * 获取面试详情
 * @param {number} interviewId - 面试ID
 * @returns {Promise<Object>} 面试详情
 */
export async function getInterviewSession(interviewId) {
  const response = await request.get(`/interview/sessions/${interviewId}`)
  return toCamelCase(response)
}

/**
 * 获取面试统计
 * @param {number} interviewId - 面试ID
 * @returns {Promise<Object>} 统计信息
 */
export async function getInterviewStatistics(interviewId) {
  const response = await request.get(`/interview/sessions/${interviewId}/statistics`)
  return toCamelCase(response)
}

// ============== WebSocket ==============

/**
 * 面试WebSocket客户端类
 */
export class InterviewWebSocket {
  constructor(interviewId, token, options = {}) {
    this.interviewId = interviewId
    this.token = token
    this.ws = null
    this.reconnectAttempts = 0
    this.maxReconnectAttempts = options.maxReconnectAttempts || 3
    this.reconnectDelay = options.reconnectDelay || 1000
    this.heartbeatInterval = null
    
    // 回调函数
    this.onConnected = options.onConnected || (() => {})
    this.onStarted = options.onStarted || (() => {})
    this.onQuestion = options.onQuestion || (() => {})
    this.onAnswerReceived = options.onAnswerReceived || (() => {})
    this.onFollowUp = options.onFollowUp || (() => {})
    this.onNoFollowUp = options.onNoFollowUp || (() => {})
    this.onCompleted = options.onCompleted || (() => {})
    this.onProcessingState = options.onProcessingState || (() => {})
    this.onHint = options.onHint || (() => {})
    this.onError = options.onError || (() => {})
    this.onDisconnected = options.onDisconnected || (() => {})
  }

  /**
   * 连接WebSocket
   */
  connect() {
    const wsBaseUrl = resolveWsBaseUrl()
    const wsUrl = `${wsBaseUrl}/ws/interview/${this.interviewId}?token=${this.token}`
    
    this.ws = new WebSocket(wsUrl)
    
    this.ws.onopen = () => {
      console.log('[InterviewWS] Connected')
      this.reconnectAttempts = 0
      this.startHeartbeat()
    }
    
    this.ws.onmessage = (event) => {
      try {
        const message = JSON.parse(event.data)
        this.handleMessage(message)
      } catch (e) {
        console.error('[InterviewWS] Failed to parse message:', e)
      }
    }
    
    this.ws.onerror = (error) => {
      console.error('[InterviewWS] Error:', error)
      this.onError({ message: 'WebSocket连接错误' })
    }
    
    this.ws.onclose = (event) => {
      console.log('[InterviewWS] Closed:', event.code, event.reason)
      this.stopHeartbeat()
      
      // 非正常关闭且未达到重连上限
      if (event.code !== 1000 && this.reconnectAttempts < this.maxReconnectAttempts) {
        this.reconnect()
      } else {
        this.onDisconnected({ code: event.code, reason: event.reason })
      }
    }
  }
  
  /**
   * 处理消息
   */
  handleMessage(message) {
    const { type, data } = message
    const camelData = toCamelCase(data)

    if (camelData?.processingState) {
      this.onProcessingState(camelData.processingState, camelData)
    }
    
    switch (type) {
      case 'connected':
        this.onConnected(camelData)
        break
      case 'started':
        this.onStarted(camelData)
        break
      case 'question':
        this.onQuestion(camelData)
        break
      case 'answer_received':
        this.onAnswerReceived(camelData)
        break
      case 'follow_up_question':
        this.onFollowUp(camelData)
        break
      case 'no_follow_up':
        this.onNoFollowUp(camelData)
        break
      case 'hint':
        this.onHint(camelData)
        break
      case 'completed':
        this.onCompleted(camelData)
        break
      case 'processing_state':
        break
      case 'error':
        this.onError(camelData)
        break
      case 'pong':
        // 心跳响应，忽略
        break
      default:
        console.warn('[InterviewWS] Unknown message type:', type)
    }
  }
  
  /**
   * 发送消息
   */
  send(type, data = {}) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({ type, data }))
    } else {
      console.warn('[InterviewWS] Cannot send, connection not open')
    }
  }
  
  /**
   * 开始面试
   */
  start() {
    this.send('start')
  }
  
  /**
   * 发送回答
   * @param {string} content - 回答内容
   * @param {number|null} questionId - 题目ID
   * @param {number|null} parentQuestionId - 追问锚点问题ID
   */
  answer(content, questionId = null, parentQuestionId = null) {
    this.send('answer', {
      content,
      question_id: questionId,
      parent_question_id: parentQuestionId
    })
  }
  
  hint(questionId) {
    this.send('hint_request', { question_id: questionId })
  }

  /**
   * 请求下一题
   */
  nextQuestion() {
    this.send('next_question')
  }

  /**
   * 完成面试
   * @param {number} [score] - 总分
   */
  complete(score) {
    this.send('complete', { score })
  }
  
  /**
   * 开启心跳
   */
  startHeartbeat() {
    this.heartbeatInterval = setInterval(() => {
      this.send('ping')
    }, 30000) // 30秒心跳
  }
  
  /**
   * 停止心跳
   */
  stopHeartbeat() {
    if (this.heartbeatInterval) {
      clearInterval(this.heartbeatInterval)
      this.heartbeatInterval = null
    }
  }
  
  /**
   * 重连
   */
  reconnect() {
    this.reconnectAttempts++
    console.log(`[InterviewWS] Reconnecting (${this.reconnectAttempts}/${this.maxReconnectAttempts})...`)
    
    setTimeout(() => {
      this.connect()
    }, this.reconnectDelay * this.reconnectAttempts)
  }
  
  /**
   * 断开连接
   */
  disconnect() {
    this.stopHeartbeat()
    if (this.ws) {
      this.ws.close(1000, 'User disconnect')
      this.ws = null
    }
  }
  
  /**
   * 是否已连接
   */
  isConnected() {
    return this.ws && this.ws.readyState === WebSocket.OPEN
  }
}

/**
 * 创建面试WebSocket客户端
 * @param {number} interviewId - 面试ID
 * @param {string} token - JWT Token
 * @param {Object} options - 选项
 * @returns {InterviewWebSocket}
 */
export function createInterviewWS(interviewId, token, options = {}) {
  return new InterviewWebSocket(interviewId, token, options)
}
