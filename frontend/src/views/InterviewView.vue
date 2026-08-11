<script setup>
/**
 * 面试系统主视图
 * 包含：开始页面 + WebSocket聊天界面
 */
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Setting,
  InfoFilled,
  VideoPlay,
  Check,
  Clock,
  User,
  Briefcase,
  Bell,
  Loading,
  CircleCheck,
  ChatLineSquare,
  Right,
  Promotion
} from '@element-plus/icons-vue'
import {
  createInterviewSession,
  getInterviewSession,
  createInterviewWS,
  STATUS_LABELS,
  STATUS_COLORS,
  INTERVIEW_PROCESSING_STATE,
  INTERVIEW_STATUS,
  MESSAGE_ROLES
} from '@/api/interview.js'
import { getResumes, isUsableResume } from '@/api/resume.js'
import { getCurrentUser } from '@/api/auth'
import { formatShanghaiTime } from '@/utils/datetime'
import { getQuestionCategoriesByJobCategory } from '@/api/jobCategories'
import { createMessage, mergeEvaluatedAnswerMessage } from '@/utils/interviewMessages.js'
import { ANSWER_AUTO_ADVANCE_DELAY_MS, shouldAutoAdvanceAfterAnswer } from '@/utils/interviewAutoAdvance.js'
import {
  resolveAnswerIdentifiers,
  resolveFollowUpQuestionState,
  resolveRestoredCurrentQuestion
} from '@/utils/interviewFollowUp.js'
import {
  formatNextQuestionContent,
  buildLeaveInterviewTarget,
  getProcessingStateOptions,
  shouldClearFollowUpClosureBeforeRequest,
  shouldScheduleAutoAdvanceOnAnswerReceived,
  shouldScheduleAutoAdvanceOnNoFollowUp
} from '@/utils/interviewTransitions.js'
import { resolveInterviewStartPrefill } from '@/utils/interviewStartPrefill.js'
import { useUserStore } from '@/stores/user'
import { useRequireLogin } from '@/composables/useRequireLogin'
import { getJobCategories } from '@/api/jobCategories'
import CategorySelectionModal from '@/components/common/CategorySelectionModal.vue'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const { requireLogin } = useRequireLogin()

// 面试官过渡语
const INTERVIEW_TRANSITIONS = {
  start: '你好，我是你的 AI 面试官。我会结合你的岗位方向出题，并在回答后给出实时评估和追问。',
  end: '面试结束。系统已生成包含得分趋势、技能雷达图和改进建议的复盘报告，点击按钮即可查看。'
}

// ========== 状态 ==========
const phase = ref('start') // 'start' | 'chat' | 'result'
const loading = ref(false)
const connecting = ref(false)

// 用户状态（用于岗位检查）
const currentUser = ref(null)
const showCategoryModal = ref(false)
const pendingInterviewAction = ref(false)

// 开始页面状态
const resumeList = ref([])
const selectedResumeId = ref(null)
const questionCount = ref(10)
const categories = ref([])
const availableCategories = ref([]) // 动态加载的题库分类选项
const prefillJobId = ref(null)
const prefillMatchId = ref(null)
const prefillJobCategory = ref(null)

// 面试会话状态
const interviewId = ref(null)
const interviewStatus = ref('')
const currentQuestionIdx = ref(0)
const questionTotal = ref(0)
const currentPhase = ref(null)
const messages = ref([])
const currentQuestion = ref(null)
const inputMessage = ref('')
const processingState = ref(INTERVIEW_PROCESSING_STATE.IDLE)
const statistics = ref(null)
const processingStateTimeoutId = ref(null)
const autoAdvanceTimeoutId = ref(null)
const followUpPending = ref(false)
const pendingClosureType = ref(null)
const lastAnsweredQuestionId = ref(null)
const lastAnsweredMessageId = ref(null)
const hintRequesting = ref(false)
const hintRequestTimeoutId = ref(null)
const hintUsedQuestionIds = ref([])

// WebSocket
const ws = ref(null)

// 消息列表容器引用
const messagesContainer = ref(null)

// ========== 计算属性 ==========
const statusLabel = computed(() => STATUS_LABELS[interviewStatus.value] || '')
const statusColor = computed(() => STATUS_COLORS[interviewStatus.value] || '#909399')
const isInProgress = computed(() => interviewStatus.value === INTERVIEW_STATUS.IN_PROGRESS)
const isProcessing = computed(() => processingState.value !== INTERVIEW_PROCESSING_STATE.IDLE)
const currentQuestionId = computed(() => currentQuestion.value?.id ?? null)
const hintUsedForCurrentQuestion = computed(() => (
  currentQuestionId.value != null && hintUsedQuestionIds.value.includes(currentQuestionId.value)
))
const effectiveInterviewJobCategory = computed(() => {
  return prefillJobCategory.value || currentUser.value?.category || null
})
const interviewJobCategoryLabel = computed(() => {
  switch (effectiveInterviewJobCategory.value) {
    case 'technology':
      return '技术方向'
    case 'finance':
      return '财务方向'
    case 'sales':
      return '销售方向'
    default:
      return '未设置'
  }
})
const selectedResumeLabel = computed(() => {
  if (!selectedResumeId.value) {
    return '未关联'
  }

  const matchedResume = resumeList.value.find(resume => resume.id === selectedResumeId.value)
  return matchedResume?.parsedData?.name || matchedResume?.originalFilename || `简历 #${selectedResumeId.value}`
})
const selectedCategorySummary = computed(() => {
  if (categories.value.length > 0) {
    return categories.value.join('、')
  }

  if (availableCategories.value.length > 0) {
    return `综合面试（覆盖 ${availableCategories.value.length} 个方向）`
  }

  return '等待岗位方向确定后加载'
})
const interviewSummaryItems = computed(() => [
  {
    label: '岗位方向',
    value: interviewJobCategoryLabel.value,
    hint: effectiveInterviewJobCategory.value ? '决定可选题目分类范围' : '需先确定岗位方向'
  },
  {
    label: '题目数量',
    value: `${questionCount.value} 题`,
    hint: '范围 5 ~ 20 题'
  },
  {
    label: '题目范围',
    value: selectedCategorySummary.value,
    hint: categories.value.length > 0 ? '已按所选分类聚焦' : '未选择则按岗位簇综合出题'
  },
  {
    label: '关联简历',
    value: selectedResumeLabel.value,
    hint: selectedResumeId.value ? '当前主要用于面试会话与报告关联' : '不影响开始面试'
  }
])
const processingStateLabel = computed(() => {
  switch (processingState.value) {
    case INTERVIEW_PROCESSING_STATE.EVALUATING:
      return '正在评估你的回答...'
    case INTERVIEW_PROCESSING_STATE.FETCHING_QUESTION:
      return '正在准备下一题...'
    case INTERVIEW_PROCESSING_STATE.GENERATING_FOLLOWUP:
      return '面试官正在组织追问...'
    case INTERVIEW_PROCESSING_STATE.COMPLETING:
      return '正在生成面试总结...'
    default:
      return ''
  }
})
const currentPhaseLabel = computed(() => {
  switch (currentPhase.value) {
    case 'warm_up':
      return '热身阶段'
    case 'core':
      return '核心阶段'
    case 'deep_dive':
      return '深入阶段'
    default:
      return ''
  }
})
const latestCandidateMessage = computed(() => {
  // 使用 findLast 查找最新的候选人消息
  const found = messages.value.findLast(m => m.role === MESSAGE_ROLES.CANDIDATE)
  return found
})

// ========== 方法 ==========
/**
 * 滚动到底部
 */
function scrollToBottom() {
  nextTick(() => {
    if (messagesContainer.value) {
      messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight
    }
  })
}

function clearProcessingStateTimeout() {
  if (processingStateTimeoutId.value) {
    clearTimeout(processingStateTimeoutId.value)
    processingStateTimeoutId.value = null
  }
}

function clearAutoAdvanceTimeout() {
  if (autoAdvanceTimeoutId.value) {
    clearTimeout(autoAdvanceTimeoutId.value)
    autoAdvanceTimeoutId.value = null
  }
}

function resolveFollowUpContent(data) {
  if (typeof data?.content === 'string' && data.content.trim()) {
    return data.content.trim()
  }

  if (typeof data?.question?.content === 'string' && data.question.content.trim()) {
    return data.question.content.trim()
  }

  if (typeof data?.question?.text === 'string' && data.question.text.trim()) {
    return data.question.text.trim()
  }

  if (typeof data?.question === 'string' && data.question.trim()) {
    return data.question.trim()
  }

  if (typeof data?.question?.question === 'string' && data.question.question.trim()) {
    return data.question.question.trim()
  }

  return ''
}

function scheduleAutoAdvanceAfterAnswer() {
  clearAutoAdvanceTimeout()

  if (!shouldAutoAdvanceAfterAnswer({
    interviewStatus: interviewStatus.value,
    processingState: processingState.value,
    hasCurrentQuestion: !!currentQuestion.value,
    followUpPending: followUpPending.value
  })) {
    return
  }

  autoAdvanceTimeoutId.value = setTimeout(() => {
    autoAdvanceTimeoutId.value = null

    if (!shouldAutoAdvanceAfterAnswer({
      interviewStatus: interviewStatus.value,
      processingState: processingState.value,
      hasCurrentQuestion: !!currentQuestion.value,
      followUpPending: followUpPending.value
      })) {
      return
    }

    if (shouldClearFollowUpClosureBeforeRequest(pendingClosureType.value)) {
      pendingClosureType.value = null
    }

    requestNextQuestion()
  }, ANSWER_AUTO_ADVANCE_DELAY_MS)
}

function setProcessingState(nextState, options = {}) {
  processingState.value = nextState || INTERVIEW_PROCESSING_STATE.IDLE
  clearProcessingStateTimeout()

  if (processingState.value !== INTERVIEW_PROCESSING_STATE.IDLE) {
    clearAutoAdvanceTimeout()
  }

  if (processingState.value === INTERVIEW_PROCESSING_STATE.IDLE) {
    return
  }

  const timeoutMs = options.timeoutMs ?? 10000
  processingStateTimeoutId.value = setTimeout(() => {
    processingState.value = INTERVIEW_PROCESSING_STATE.IDLE
    processingStateTimeoutId.value = null

    if (options.autoAdvanceOnTimeout) {
      if (shouldScheduleAutoAdvanceOnAnswerReceived()) {
        scheduleAutoAdvanceAfterAnswer()
      }
    }

    if (!options.silent) {
      ElMessage.warning(options.timeoutMessage || '处理超时，请重试')
    }
  }, timeoutMs)
}

/**
 * 加载简历列表
 */
async function loadResumes() {
  try {
    const result = await getResumes({ limit: 50 })
    resumeList.value = result.items.filter(r => isUsableResume(r))
  } catch (error) {
    console.error('Failed to load resumes:', error)
  }
}

/**
 * 加载当前用户信息
 */
async function loadCurrentUser() {
  try {
    currentUser.value = await getCurrentUser()
  } catch (error) {
    console.error('Failed to load user:', error)
  }
}

/**
 * 加载岗位相关的题库分类
 */
async function loadQuestionCategories() {
  // 游客态：加载所有岗位分类（公开接口）
  if (!userStore.isLoggedIn) {
    try {
      const response = await getJobCategories()
      availableCategories.value = response.categories?.flatMap(c => c.subcategories || []) || []
    } catch (error) {
      console.error('Failed to load job categories:', error)
      availableCategories.value = []
    }
    return
  }

  if (!effectiveInterviewJobCategory.value) {
    availableCategories.value = []
    return
  }

  try {
    availableCategories.value = await getQuestionCategoriesByJobCategory(effectiveInterviewJobCategory.value)
  } catch (error) {
    console.error('Failed to load question categories:', error)
    availableCategories.value = []
  }
}

function applyStartQueryPrefill() {
  const prefill = resolveInterviewStartPrefill(route, resumeList.value)

  prefillJobId.value = prefill.jobId
  prefillMatchId.value = prefill.matchId
  prefillJobCategory.value = prefill.jobCategory
  selectedResumeId.value = prefill.resumeId
}

/**
 * 创建面试会话
 */
async function handleStartInterview() {
  requireLogin(async () => {
    // 检查用户是否已设置岗位
    if (!effectiveInterviewJobCategory.value) {
      pendingInterviewAction.value = true
      showCategoryModal.value = true
      return
    }

    await executeStartInterview()
  })
}

/**
 * 执行创建面试会话
 */
async function executeStartInterview() {
  if (!userStore.isLoggedIn) return

  loading.value = true
  try {
    const data = await createInterviewSession({
      resumeId: selectedResumeId.value || null,
      jobId: prefillJobId.value,
      matchId: prefillMatchId.value,
      questionCount: questionCount.value,
      categories: categories.value.length > 0 ? categories.value : null,
      jobCategory: effectiveInterviewJobCategory.value
    })
    
    interviewId.value = data.id
    interviewStatus.value = data.status
    questionTotal.value = data.questionCount
    currentPhase.value = data.currentPhase || null
    
    // 切换到聊天界面
    phase.value = 'chat'
    
    // 连接WebSocket
    connectWebSocket()
  } catch (error) {
    ElMessage.error('创建面试失败')
    console.error(error)
  } finally {
    loading.value = false
  }
}

/**
 * 处理岗位选择完成
 */
async function handleCategorySelected(category) {
  currentUser.value = { ...currentUser.value, category }
  if (!prefillJobCategory.value) {
    prefillJobCategory.value = category
  }
  await loadQuestionCategories()
  if (pendingInterviewAction.value) {
    pendingInterviewAction.value = false
    await executeStartInterview()
  }
}

/**
 * 处理岗位选择弹窗关闭
 */
function handleCategoryModalClose() {
  pendingInterviewAction.value = false
}

/**
 * 连接WebSocket
 */
function connectWebSocket() {
  // 游客态不启动 WebSocket
  if (!userStore.isLoggedIn) return

  const token = localStorage.getItem('token')

  connecting.value = true
  
  ws.value = createInterviewWS(interviewId.value, token, {
    onConnected: (data) => {
      connecting.value = false
      interviewStatus.value = data.status
      currentQuestionIdx.value = data.currentQuestionIdx
      currentPhase.value = data.currentPhase || currentPhase.value
      setProcessingState(data.processingState || INTERVIEW_PROCESSING_STATE.IDLE)
      
      // 恢复历史消息
      if (data.messages && data.messages.length > 0) {
        messages.value = data.messages.map(m => createMessage({
          role: m.role,
          content: m.content,
          questionId: m.questionId,
          isFollowUp: m.isFollowUp,
          questionSource: m.questionSource,
          intent: m.intent,
          depth: m.depth,
          reason: m.reason,
          score: m.score,
          feedback: m.feedback,
          evaluationSource: m.evaluationSource,
          evaluationConfidence: m.evaluationConfidence,
          createdAt: m.createdAt
        }))
        scrollToBottom()
      }

      currentQuestion.value = resolveRestoredCurrentQuestion({
        currentQuestion: data.currentQuestion,
        messages: messages.value
      })
      
      // 如果正在进行中，提示继续
      if (data.status === INTERVIEW_STATUS.IN_PROGRESS) {
        ElMessage.success('面试进行中，请继续回答')
        return
      }

      if (data.status === INTERVIEW_STATUS.PENDING) {
        setProcessingState(INTERVIEW_PROCESSING_STATE.FETCHING_QUESTION)
        ws.value?.start()
      }
    },
    
    onStarted: (data) => {
      interviewStatus.value = INTERVIEW_STATUS.IN_PROGRESS
      currentQuestionIdx.value = 1
      currentPhase.value = data.currentPhase || currentPhase.value
      followUpPending.value = false
      setProcessingState(data.processingState || INTERVIEW_PROCESSING_STATE.IDLE)

      addInterviewerMessage(INTERVIEW_TRANSITIONS.start, null)

      if (data.question) {
        currentQuestion.value = data.question
        setTimeout(() => {
          addInterviewerMessage(
            formatNextQuestionContent(data.question.question, pendingClosureType.value),
            data.question.id
          )
          pendingClosureType.value = null
        }, 1200)
      }

      ElMessage.success('面试已开始')
    },
    
    onQuestion: (data) => {
      clearAutoAdvanceTimeout()
      followUpPending.value = false
      setProcessingState(data.processingState || INTERVIEW_PROCESSING_STATE.IDLE)
      currentQuestionIdx.value = data.questionIdx + 1
      currentPhase.value = data.currentPhase || currentPhase.value
      
      if (data.question) {
        currentQuestion.value = data.question

        if (!pendingClosureType.value) {
          if (data.questionIdx === 0) {
            pendingClosureType.value = 'first_question'
          } else if (data.questionIdx === Math.floor(questionTotal.value / 2) - 1) {
            pendingClosureType.value = 'halfway'
          } else if (data.questionIdx === questionTotal.value - 1) {
            pendingClosureType.value = 'last_question'
          }
        }

        addInterviewerMessage(
          formatNextQuestionContent(data.question.question, pendingClosureType.value),
          data.question.id
        )
        pendingClosureType.value = null
      }
    },

    onAnswerReceived: (data) => {
      setProcessingState(data.processingState || INTERVIEW_PROCESSING_STATE.IDLE)

      if (data.message) {
        pendingClosureType.value = data.message.parentQuestionId ? 'follow_up' : null
        lastAnsweredQuestionId.value = data.message.questionId ?? data.message.parentQuestionId ?? currentQuestion.value?.parentQuestionId ?? null
        lastAnsweredMessageId.value = data.message.id ?? null
        mergeEvaluatedAnswerMessage(messages.value, {
          id: data.message.id,
          role: data.message.role,
          content: data.message.content,
          questionId: data.message.questionId,
          parentQuestionId: data.message.parentQuestionId,
          score: data.message.score,
          feedback: data.message.feedback,
          evaluationSource: data.message.evaluationSource,
          evaluationConfidence: data.message.evaluationConfidence,
          createdAt: data.message.createdAt
        })
        scrollToBottom()
      }

      scheduleAutoAdvanceAfterAnswer()
    },
    
    onFollowUp: (data) => {
      clearAutoAdvanceTimeout()
      setProcessingState(data.processingState || INTERVIEW_PROCESSING_STATE.IDLE)
      currentPhase.value = data.currentPhase || currentPhase.value
      const followUpContent = resolveFollowUpContent(data)
      const normalizedQuestion = typeof data.question === 'object' && data.question
        ? data.question
        : {}
      const displayContent = followUpContent || '（追问已触发，但内容缺失）'

      pendingClosureType.value = null
      currentQuestion.value = resolveFollowUpQuestionState({
        normalizedQuestion,
        displayContent,
        currentQuestion: currentQuestion.value,
        lastAnsweredQuestionId: lastAnsweredQuestionId.value
      })
      followUpPending.value = !!followUpContent
      addInterviewerMessage(
        displayContent,
        normalizedQuestion.id,
        true,
        data.questionSource,
        data.intent,
        data.reason,
        data.depth
      )

      if (!followUpContent) {
        console.warn('[InterviewView] follow_up_question missing content', data)
      }
    },
    
    onNoFollowUp: (data) => {
      clearAutoAdvanceTimeout()
      setProcessingState(data.processingState || INTERVIEW_PROCESSING_STATE.IDLE)
      if (!followUpPending.value && !shouldScheduleAutoAdvanceOnNoFollowUp()) {
        ElMessage.info(data.message || '暂无追问，请继续下一题')
      }
      if (shouldScheduleAutoAdvanceOnNoFollowUp()) {
        scheduleAutoAdvanceAfterAnswer()
      }
    },
    
    onCompleted: (data) => {
      clearAutoAdvanceTimeout()
      interviewStatus.value = INTERVIEW_STATUS.COMPLETED
      statistics.value = data.statistics
      setProcessingState(data.processingState || INTERVIEW_PROCESSING_STATE.IDLE)

      addInterviewerMessage(INTERVIEW_TRANSITIONS.end, null)

      setTimeout(() => {
        phase.value = 'result'
      }, 1500)

      ElMessage.success('面试已完成')
    },
    
    onProcessingState: (nextState) => {
      setProcessingState(nextState, getProcessingStateOptions(nextState))
    },

    onHint: (data) => {
      hintRequesting.value = false
      clearHintRequestTimeout()
      messages.value.push(createMessage({
        role: MESSAGE_ROLES.INTERVIEWER,
        content: data.content,
        questionSource: 'hint'
      }))
      scrollToBottom()
    },

    onError: (data) => {
      clearAutoAdvanceTimeout()
      setProcessingState(data.processingState || INTERVIEW_PROCESSING_STATE.IDLE)
      connecting.value = false
      hintRequesting.value = false
      clearHintRequestTimeout()
      ElMessage.error(data.message || '发生错误')
    },

    onDisconnected: (data) => {
      clearAutoAdvanceTimeout()
      connecting.value = false
      setProcessingState(INTERVIEW_PROCESSING_STATE.IDLE)
      hintRequesting.value = false
      clearHintRequestTimeout()
      if (data.code !== 1000) {
        ElMessage.warning('连接已断开')
      }
    }
  })
  
  ws.value.connect()
}

/**
 * 添加面试官消息
 */
function addInterviewerMessage(content, questionId, isFollowUp = false, questionSource, intent, reason = null, depth = null) {
  messages.value.push(createMessage({
    role: MESSAGE_ROLES.INTERVIEWER,
    content,
    questionId,
    isFollowUp,
    questionSource,
    intent,
    reason,
    depth
  }))
  scrollToBottom()
}

/**
 * 添加系统消息
 */
function addSystemMessage(content) {
  messages.value.push(createMessage({
    role: MESSAGE_ROLES.SYSTEM,
    content
  }))
  scrollToBottom()
}

/**
 * 请求提示
 */
function requestHint() {
  const qid = currentQuestionId.value
  if (!qid || hintRequesting.value || hintUsedForCurrentQuestion.value) return

  if (!ws.value || !ws.value.isConnected()) {
    ElMessage.error('连接未建立')
    return
  }

  hintUsedQuestionIds.value.push(qid)
  hintRequesting.value = true

  ws.value.hint(qid)

  hintRequestTimeoutId.value = setTimeout(() => {
    if (hintRequesting.value) {
      hintRequesting.value = false
    }
    hintRequestTimeoutId.value = null
  }, 20000)
}

function clearHintRequestTimeout() {
  if (hintRequestTimeoutId.value) {
    clearTimeout(hintRequestTimeoutId.value)
    hintRequestTimeoutId.value = null
  }
}

/**
 * 发送回答
 */
function sendAnswer() {
  const content = inputMessage.value.trim()
  if (!content || isProcessing.value) return
  
  if (!ws.value || !ws.value.isConnected()) {
    ElMessage.error('连接未建立')
    return
  }
  
  const { questionId: answerQuestionId, parentQuestionId } = resolveAnswerIdentifiers({
    followUpPending: followUpPending.value,
    currentQuestion: currentQuestion.value,
    lastAnsweredQuestionId: lastAnsweredQuestionId.value
  })

  // 添加候选人消息到列表
  messages.value.push(createMessage({
    role: MESSAGE_ROLES.CANDIDATE,
    content,
    questionId: answerQuestionId,
    parentQuestionId,
    createdAt: new Date().toISOString()
  }))

  inputMessage.value = ''
  followUpPending.value = false
  setProcessingState(
    INTERVIEW_PROCESSING_STATE.EVALUATING,
    getProcessingStateOptions(INTERVIEW_PROCESSING_STATE.EVALUATING)
  )
  scrollToBottom()
  
  // 发送到服务器
  ws.value.answer(content, answerQuestionId, parentQuestionId)
}

/**
 * 请求下一题
 */
function requestNextQuestion() {
  clearAutoAdvanceTimeout()
  if (!ws.value || !ws.value.isConnected()) return
  setProcessingState(INTERVIEW_PROCESSING_STATE.FETCHING_QUESTION)
  ws.value.nextQuestion()
}

function cleanupConnection() {
  clearAutoAdvanceTimeout()
  clearProcessingStateTimeout()

  if (ws.value) {
    ws.value.disconnect()
    ws.value = null
  }
}

async function handleLeaveInterview() {
  if (!interviewId.value) {
    phase.value = 'start'
    currentQuestion.value = null
    followUpPending.value = false
    pendingClosureType.value = null
    inputMessage.value = ''
    await router.replace(buildLeaveInterviewTarget())
    return
  }

  try {
    await ElMessageBox.confirm(
      '离开当前面试后，本次进度会自动保留，您可以稍后继续。',
      '稍后继续',
      {
        confirmButtonText: '离开面试',
        cancelButtonText: '继续面试',
        type: 'info'
      }
    )

    cleanupConnection()
    ElMessage.success('当前面试已保留，可在面试记录中继续')
    phase.value = 'start'
    currentQuestion.value = null
    followUpPending.value = false
    pendingClosureType.value = null
    inputMessage.value = ''
    await router.replace(buildLeaveInterviewTarget())
  } catch {
    // 用户选择继续面试
  }
}

/**
 * 完成面试
 */
async function handleComplete() {
  try {
    await ElMessageBox.confirm('确定要结束面试吗？', '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    
    if (ws.value && ws.value.isConnected()) {
      setProcessingState(INTERVIEW_PROCESSING_STATE.COMPLETING)
      ws.value.complete()
    }
  } catch {
    // 取消
  }
}

/**
 * 处理键盘事件
 */
function handleKeydown(event) {
  if (hintRequesting.value) return
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault()
    sendAnswer()
  }
}

/**
 * 查看历史面试
 */
function viewHistory() {
  router.push('/interview-history')
}

/**
 * 开始新面试
 */
function startNewInterview() {
  clearAutoAdvanceTimeout()
  // 重置状态
  phase.value = 'start'
  interviewId.value = null
  interviewStatus.value = ''
  currentQuestionIdx.value = 0
  messages.value = []
  currentQuestion.value = null
  statistics.value = null
  followUpPending.value = false
  pendingClosureType.value = null
  lastAnsweredQuestionId.value = null
  lastAnsweredMessageId.value = null
  // 跳转回无 id 的面试页面，确保准备页正常显示
  if (route.params.id) {
    router.replace('/interview')
  }
}

// ========== 生命周期 ==========
onMounted(async () => {
  // 游客态不加载需要认证的简历列表和用户信息
  if (userStore.isLoggedIn) {
    await Promise.all([
      loadResumes(),
      loadCurrentUser()
    ])
  }

  applyStartQueryPrefill()

  // 加载岗位相关的题库分类
  await loadQuestionCategories()

  // 检查是否有面试ID（从路由参数或历史记录恢复）
  const id = route.params.id
  if (id && userStore.isLoggedIn) {
    // 加载已有面试
    try {
      const data = await getInterviewSession(id)
      interviewId.value = data.id
      interviewStatus.value = data.status
      currentQuestionIdx.value = data.currentQuestionIdx
      questionTotal.value = data.questionCount
      currentPhase.value = data.currentPhase || null

      // 如果面试未完成，进入聊天界面
      if (data.status !== INTERVIEW_STATUS.COMPLETED && data.status !== INTERVIEW_STATUS.CANCELLED) {
        phase.value = 'chat'
        connectWebSocket()
      } else if (data.status === INTERVIEW_STATUS.COMPLETED) {
        // 已完成，显示结果
        phase.value = 'result'
      }
    } catch (error) {
      ElMessage.error('加载面试失败')
      console.error(error)
    }
  }
})

onUnmounted(() => {
  cleanupConnection()
})
</script>

<template>
  <div class="interview-view">
    <!-- ========== 开始页面 ========== -->
    <div
      v-if="phase === 'start' && !route.params.id"
      class="start-phase"
    >
      <div class="page-header">
        <h1>模拟面试</h1>
        <p class="subtitle">
          AI 驱动的智能面试，帮助您提升面试技巧
        </p>
      </div>
      
      <div class="start-content">
        <div class="config-card glass-card">
          <h2>
            <el-icon><Setting /></el-icon>
            面试配置
          </h2>
          
          <!-- 简历选择 -->
          <div class="config-item">
            <label>关联简历（可选）</label>
            <el-select
              v-model="selectedResumeId"
              placeholder="选择简历，AI将根据简历出题"
              clearable
              style="width: 100%"
            >
              <el-option
                v-for="resume in resumeList"
                :key="resume.id"
                :label="resume.parsedData?.name || resume.originalFilename"
                :value="resume.id"
              >
                <span>{{ resume.parsedData?.name || resume.originalFilename }}</span>
                <span style="color: var(--color-text-muted); font-size: 12px; margin-left: 8px">
                  {{ resume.parsedData?.target_position || '' }}
                </span>
              </el-option>
            </el-select>
            <p class="hint">
              <el-icon><InfoFilled /></el-icon>
              选择简历后，AI会根据您的经历定制面试题目
            </p>
          </div>
          
          <!-- 题目数量 -->
          <div class="config-item">
            <label>题目数量</label>
            <el-slider
              v-model="questionCount"
              :min="5"
              :max="20"
              :marks="{ 5: '5题', 10: '10题', 15: '15题', 20: '20题' }"
              show-stops
            />
          </div>
          
          <!-- 分类筛选 -->
          <div class="config-item">
            <label>题目分类（可选）</label>
            <el-select
              v-model="categories"
              multiple
              placeholder="选择题目分类，不选则为综合面试"
              style="width: 100%"
            >
              <el-option
                v-for="cat in availableCategories"
                :key="cat"
                :label="cat"
                :value="cat"
              />
            </el-select>
          </div>
          
          <!-- 开始按钮 -->
          <el-button
            type="primary"
            size="large"
            :loading="loading"
            class="start-button"
            @click="handleStartInterview"
          >
            <el-icon><VideoPlay /></el-icon>
            开始面试
          </el-button>
        </div>
        
        <!-- 面试摘要 -->
        <div class="summary-card glass-card">
          <h2>
            <el-icon><InfoFilled /></el-icon>
            本次面试摘要
          </h2>
          <div class="summary-list">
            <div
              v-for="item in interviewSummaryItems"
              :key="item.label"
              class="summary-item"
            >
              <div class="summary-item__meta">
                <span class="summary-item__label">{{ item.label }}</span>
                <span class="summary-item__value">{{ item.value }}</span>
              </div>
              <p class="summary-item__hint">
                {{ item.hint }}
              </p>
            </div>
          </div>

          <div class="summary-note">
            <el-icon><Check /></el-icon>
            <span>评估与追问优先使用 AI；不可用时再回退到规则或模板。</span>
          </div>
        </div>
      </div>
      
      <!-- 历史记录入口 -->
      <div class="history-entry">
        <el-button @click="viewHistory">
          <el-icon><Clock /></el-icon>
          查看面试记录
        </el-button>
      </div>
    </div>
    
    <!-- ========== 聊天界面 ========== -->
    <div
      v-else-if="phase === 'chat'"
      class="chat-phase"
    >
      <div class="chat-container">
        <!-- 顶部状态栏 -->
        <div class="status-bar">
          <div class="status-left">
            <el-tag
              :style="{ background: statusColor, borderColor: statusColor }"
              effect="dark"
              size="small"
            >
              {{ statusLabel }}
            </el-tag>
            
            <span
              v-if="isInProgress"
              class="progress"
            >
              第 {{ currentQuestionIdx }} / {{ questionTotal }} 题
            </span>
            <span
              v-if="currentPhaseLabel"
              class="phase-chip"
            >
              {{ currentPhaseLabel }}
            </span>
            
            <span
              v-if="connecting"
              class="connecting"
            >
              <el-icon class="is-loading"><Loading /></el-icon>
              连接中...
            </span>
          </div>
          
          <div class="status-actions">
            <el-button
              size="small"
              plain
              @click="handleLeaveInterview"
            >
              返回
            </el-button>
            <el-button
              type="danger"
              size="small"
              plain
              @click="handleComplete"
            >
              结束面试
            </el-button>
          </div>
        </div>
        
        <!-- 消息列表 -->
        <div
          ref="messagesContainer"
          class="messages-container"
        >
          <!-- 消息气泡 -->
          <div
            v-for="(msg, index) in messages"
            :key="index"
            class="message-bubble"
            :class="[msg.role]"
          >
            <!-- 头像 -->
            <div class="avatar">
              <el-avatar
                v-if="msg.role === MESSAGE_ROLES.CANDIDATE"
                :size="36"
                class="candidate-avatar"
              >
                <el-icon><User /></el-icon>
              </el-avatar>
              <el-avatar
                v-else-if="msg.role === MESSAGE_ROLES.INTERVIEWER"
                :size="36"
                class="interviewer-avatar"
              >
                <el-icon><Briefcase /></el-icon>
              </el-avatar>
              <el-avatar
                v-else
                :size="36"
                class="system-avatar"
              >
                <el-icon><Bell /></el-icon>
              </el-avatar>
            </div>
            
            <!-- 消息内容 -->
            <div
              class="message-content"
              :class="{ 'hint-message': msg.questionSource === 'hint' }"
            >
              <div class="message-header">
                <span class="role-name">
                  {{ msg.role === MESSAGE_ROLES.CANDIDATE ? '我' :
                    msg.role === MESSAGE_ROLES.INTERVIEWER ? '面试官' : '系统' }}
                </span>
                <span
                  v-if="msg.role === MESSAGE_ROLES.CANDIDATE && msg.feedback"
                  class="evaluation-tag"
                  :class="msg.evaluationSource === 'ai' ? 'ai' : 'rule'"
                >
                  {{ msg.evaluationSource === 'ai' ? 'AI评估' : '初步评估' }}
                </span>
                <span
                  v-if="msg.isFollowUp"
                  class="follow-up-tag"
                  :class="{ 'ai': msg.questionSource === 'ai' }"
                >{{ msg.questionSource === 'ai' ? 'AI追问' : '追问' }}</span>
                <span
                  v-if="msg.questionSource === 'hint'"
                  class="hint-tag"
                >💡提示</span>
                <span class="time">{{ formatShanghaiTime(msg.createdAt) }}</span>
              </div>
              <div class="message-text">
                {{ msg.content }}
              </div>
              
              <!-- 回答反馈 -->
              <div
                v-if="msg.feedback && msg.role === MESSAGE_ROLES.CANDIDATE"
                class="feedback"
              >
                <el-icon><ChatLineSquare /></el-icon>
                {{ msg.feedback }}
              </div>
            </div>
          </div>
          
          <!-- 等待提示 -->
          <div
            v-if="isProcessing"
            class="waiting-indicator"
          >
            <el-icon class="is-loading">
              <Loading />
            </el-icon>
            <span>{{ processingStateLabel }}</span>
          </div>
        </div>
        
        <!-- 输入区域 -->
        <div class="input-area">
          <div class="input-wrapper">
            <el-input
              v-model="inputMessage"
              type="textarea"
              :rows="3"
              :disabled="!isInProgress || isProcessing"
              placeholder="输入您的回答... (Enter发送，Shift+Enter换行)"
              resize="none"
              @keydown="handleKeydown"
            />
          </div>
          
          <div class="input-actions">
            <div class="action-buttons-left">
              <el-button
                v-if="isInProgress && !isProcessing"
                size="small"
                :disabled="hintRequesting"
                @click="requestNextQuestion"
              >
                <el-icon><Right /></el-icon>
                下一题
              </el-button>
              <el-button
                v-if="isInProgress && !isProcessing"
                size="small"
                :disabled="hintRequesting || hintUsedForCurrentQuestion"
                @click="requestHint"
              >
                <template v-if="hintRequesting">
                  <el-icon class="is-loading">
                    <Loading />
                  </el-icon>
                  请求中...
                </template>
                <template v-else-if="hintUsedForCurrentQuestion">
                  ✓ 已提示
                </template>
                <template v-else>
                  💡 提示
                </template>
              </el-button>
            </div>
            
            <el-button
              type="primary"
              :disabled="!inputMessage.trim() || !isInProgress || isProcessing || hintRequesting"
              @click="sendAnswer"
            >
              <el-icon><Promotion /></el-icon>
              发送
            </el-button>
          </div>
        </div>
      </div>
    </div>
    
    <!-- ========== 结果页面 ========== -->
    <div
      v-else-if="phase === 'result'"
      class="result-phase"
    >
      <div class="result-card glass-card">
        <div class="result-header">
          <el-icon
            :size="64"
            class="success-icon"
          >
            <CircleCheck />
          </el-icon>
          <h1>面试完成！</h1>
        </div>
        
        <div
          v-if="statistics"
          class="statistics"
        >
          <div class="stat-item">
            <span class="stat-value">{{ statistics.totalScore || 0 }}</span>
            <span class="stat-label">总分</span>
          </div>
          <div class="stat-item">
            <span class="stat-value">{{ statistics.answeredCount || 0 }}</span>
            <span class="stat-label">回答题目</span>
          </div>
          <div class="stat-item">
            <span class="stat-value">{{ statistics.avgScore?.toFixed(1) || 0 }}</span>
            <span class="stat-label">平均分</span>
          </div>
        </div>
        
        <div class="result-actions">
          <el-button
            type="primary"
            size="large"
            @click="router.push(`/reports/${interviewId}`)"
          >
            查看完整报告
          </el-button>
          <el-button
            size="large"
            @click="startNewInterview"
          >
            再来一次
          </el-button>
          <el-button
            size="large"
            @click="viewHistory"
          >
            查看历史
          </el-button>
        </div>
      </div>
    </div>

    <CategorySelectionModal
      v-model:visible="showCategoryModal"
      :current-category="currentUser?.category"
      @category-selected="handleCategorySelected"
      @close="handleCategoryModalClose"
    />
  </div>
</template>

<style lang="scss" scoped>
.interview-view {
  display: flex;
  flex-direction: column;
  min-height: calc(100vh - var(--header-height) - var(--space-lg) * 2);
}

// ========== 开始页面 ==========
.start-phase {
  display: flex;
  flex-direction: column;
  gap: var(--space-xl);
}

.page-header {
  h1 {
    font-size: $font-size-2xl;
    font-weight: $font-weight-bold;
    margin-bottom: var(--space-sm);
  }
  
  .subtitle {
    color: var(--color-text-muted);
    font-size: $font-size-base;
  }
}

.start-content {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: var(--space-lg);
  
  @media (max-width: $breakpoint-md) {
    grid-template-columns: 1fr;
  }
}

.glass-card {
  background: rgba(255, 255, 255, 0.8);
  backdrop-filter: blur(10px);
  border-radius: $radius-lg;
  border: 1px solid rgba(255, 255, 255, 0.2);
  padding: var(--space-xl);
  box-shadow: $shadow-md;
  
  h2 {
    display: flex;
    align-items: center;
    gap: var(--space-sm);
    font-size: $font-size-lg;
    font-weight: $font-weight-semibold;
    margin-bottom: var(--space-lg);
  }
}

.config-item {
  margin-bottom: var(--space-lg);
  
  label {
    display: block;
    font-weight: $font-weight-medium;
    margin-bottom: var(--space-sm);
  }
  
  .hint {
    display: flex;
    align-items: center;
    gap: var(--space-xs);
    font-size: $font-size-xs;
    color: var(--color-text-muted);
    margin-top: var(--space-xs);
  }
}

.start-button {
  width: 100%;
  height: 48px;
  font-size: $font-size-lg;
  margin-top: var(--space-md);
}

.summary-list {
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
}

.summary-item {
  padding: var(--space-md);
  border-radius: $radius-md;
  background: rgba(37, 99, 235, 0.04);
  border: 1px solid rgba(37, 99, 235, 0.08);
}

.summary-item__meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-md);
  margin-bottom: var(--space-xs);
}

.summary-item__label {
  color: var(--color-text-muted);
  font-size: $font-size-sm;
}

.summary-item__value {
  color: var(--color-text);
  font-size: $font-size-sm;
  font-weight: $font-weight-semibold;
  text-align: right;
}

.summary-item__hint {
  margin: 0;
  color: var(--color-text-muted);
  font-size: $font-size-xs;
  line-height: 1.6;
}

.summary-note {
  display: flex;
  align-items: flex-start;
  gap: var(--space-sm);
  margin-top: var(--space-lg);
  padding-top: var(--space-lg);
  border-top: 1px dashed var(--color-border);
  color: var(--color-text-muted);
  font-size: $font-size-sm;

  .el-icon {
    color: var(--color-primary);
    margin-top: 2px;
  }
}

.history-entry {
  text-align: center;
  padding: var(--space-lg) 0;
}

// ========== 聊天界面 ==========
.chat-phase {
  flex: 1;
  display: flex;
}

.chat-container {
  flex: 1;
  display: flex;
  flex-direction: column;
  background: white;
  border-radius: $radius-lg;
  box-shadow: $shadow-md;
  overflow: hidden;
  max-height: calc(100vh - var(--header-height) - var(--space-lg) * 2);
}

.status-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: var(--space-md) var(--space-lg);
  border-bottom: 1px solid var(--color-border);
  background: linear-gradient(135deg, rgba($color-primary, 0.03), rgba($color-secondary, 0.03));
}

.status-left {
  display: flex;
  align-items: center;
  gap: var(--space-md);
}

.progress {
  font-size: $font-size-sm;
  font-weight: $font-weight-medium;
}

.phase-chip {
  display: inline-flex;
  align-items: center;
  padding: 4px 10px;
  border-radius: 999px;
  background: rgba(37, 99, 235, 0.08);
  color: #2563EB;
  font-size: 12px;
  font-weight: 600;
}

.connecting {
  display: flex;
  align-items: center;
  gap: var(--space-xs);
  font-size: $font-size-sm;
  color: var(--color-primary);
}

.messages-container {
  flex: 1;
  overflow-y: auto;
  padding: var(--space-lg);
  background: linear-gradient(180deg, rgba($color-background, 0.5), white);
}

.message-bubble {
  display: flex;
  gap: var(--space-md);
  margin-bottom: var(--space-lg);
  animation: fadeIn 0.3s ease;
  
  &.candidate {
    flex-direction: row-reverse;
    
    .message-content {
      background: linear-gradient(135deg, rgba($color-primary, 0.08), rgba($color-secondary, 0.12));
      color: var(--color-text);
      border: 1px solid rgba($color-primary, 0.15);
      border-radius: $radius-sm $radius-lg $radius-lg $radius-lg;
    }
    
    .role-name {
      color: var(--color-primary);
    }
    
    .time {
      color: var(--color-text-muted);
    }
    
    .feedback {
      border-top-color: rgba($color-primary, 0.15);
      color: var(--color-text-muted);
      opacity: 1;
    }
  }
  
  &.interviewer {
    .message-content {
      background: white;
      border: 1px solid var(--color-border);
      border-radius: $radius-lg $radius-sm $radius-lg $radius-lg;
    }
  }
  
  &.system {
    justify-content: center;
    
    .avatar {
      display: none;
    }
    
    .message-content {
      background: rgba($color-primary, 0.1);
      border: 1px dashed var(--color-primary);
      border-radius: $radius-lg;
      max-width: 80%;
      text-align: center;
    }
    
    .message-header {
      justify-content: center;
    }
  }
}

.avatar {
  flex-shrink: 0;
}

.candidate-avatar {
  background: var(--color-primary);
}

.interviewer-avatar {
  background: linear-gradient(135deg, #10B981, #059669);
}

.system-avatar {
  background: #909399;
}

.message-content {
  max-width: 70%;
  padding: var(--space-md);
  box-shadow: $shadow-sm;
  
  @media (max-width: $breakpoint-sm) {
    max-width: 85%;
  }
}

.message-header {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  margin-bottom: var(--space-xs);
}

.role-name {
  font-size: $font-size-xs;
  font-weight: $font-weight-medium;
}

.follow-up-tag {
  font-size: $font-size-xs;
  padding: 2px 6px;
  background: var(--color-cta);
  color: white;
  border-radius: $radius-sm;

  &.ai {
    background: #2563EB;
  }
}

.hint-tag {
  font-size: $font-size-xs;
  padding: 2px 6px;
  background: #f59e0b;
  color: white;
  border-radius: $radius-sm;
}

.message-content.hint-message {
  background: rgba(251, 191, 36, 0.1) !important;
  border-left: 3px solid #f59e0b !important;
}

.evaluation-tag {
  font-size: $font-size-xs;
  padding: 2px 6px;
  border-radius: $radius-sm;
  color: white;

  &.ai {
    background: #2563EB;
  }

  &.rule {
    background: #64748B;
  }
}

.time {
  font-size: $font-size-xs;
  color: var(--color-text-muted);
  margin-left: auto;
}

.message-text {
  font-size: $font-size-base;
  line-height: $line-height-relaxed;
  white-space: pre-wrap;
  word-break: break-word;
}

.feedback {
  display: flex;
  align-items: flex-start;
  gap: var(--space-xs);
  margin-top: var(--space-sm);
  padding-top: var(--space-sm);
  border-top: 1px solid rgba(255, 255, 255, 0.2);
  font-size: $font-size-sm;
  opacity: 0.9;
}

.waiting-indicator {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: var(--space-sm);
  padding: var(--space-lg);
  color: var(--color-text-muted);
  
  .el-icon {
    color: var(--color-primary);
  }
}

.input-area {
  padding: var(--space-md) var(--space-lg);
  border-top: 1px solid var(--color-border);
  background: white;
}

.input-wrapper {
  margin-bottom: var(--space-sm);
  
  :deep(.el-textarea__inner) {
    border-radius: $radius-lg;
    border-color: var(--color-border);
    transition: all $transition-normal;
    
    &:focus {
      border-color: var(--color-primary);
      box-shadow: 0 0 0 3px rgba($color-primary, 0.1);
    }
  }
}

.input-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.action-buttons-left {
  display: flex;
  gap: var(--space-sm);
}

// ========== 结果页面 ==========
.result-phase {
  display: flex;
  align-items: center;
  justify-content: center;
  flex: 1;
}

.result-card {
  text-align: center;
  max-width: 500px;
  width: 100%;
}

.result-header {
  margin-bottom: var(--space-xl);
  
  .success-icon {
    color: var(--color-primary);
    margin-bottom: var(--space-md);
  }
  
  h1 {
    font-size: $font-size-2xl;
    font-weight: $font-weight-bold;
  }
}

.statistics {
  display: flex;
  justify-content: center;
  gap: var(--space-xl);
  margin-bottom: var(--space-xl);
  padding: var(--space-lg);
  background: rgba($color-primary, 0.05);
  border-radius: $radius-lg;
}

.stat-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  
  .stat-value {
    font-size: $font-size-2xl;
    font-weight: $font-weight-bold;
    color: var(--color-primary);
  }
  
  .stat-label {
    font-size: $font-size-sm;
    color: var(--color-text-muted);
    margin-top: var(--space-xs);
  }
}

.result-actions {
  display: flex;
  gap: var(--space-md);
  justify-content: center;
}

// ========== 动画 ==========
@keyframes fadeIn {
  from {
    opacity: 0;
    transform: translateY(10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}
</style>
