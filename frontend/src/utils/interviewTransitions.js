export const QUESTION_CLOSURES = {
  first_question: '我们先从第一题开始。',
  follow_up: '追问结束，我们继续。',
  halfway: '已经进行一半了，保持节奏。',
  last_question: '下面是最后一题，请尽量完整地表达。'
}

export function formatNextQuestionContent(content, closureType = null) {
  const questionText = typeof content === 'string' ? content.trim() : ''

  if (!closureType || !questionText) {
    return questionText
  }

  const closure = QUESTION_CLOSURES[closureType]
  if (!closure) {
    return questionText
  }

  return `${closure}\n\n${questionText}`
}

export function shouldClearFollowUpClosureBeforeRequest(_shouldAddClosure = false) {
  return false
}

export function shouldScheduleAutoAdvanceOnAnswerReceived() {
  return false
}

export function shouldScheduleAutoAdvanceOnNoFollowUp() {
  return true
}

export function buildLeaveInterviewTarget() {
  return {
    path: '/interview',
    query: {},
    hash: ''
  }
}

export function getProcessingStateOptions(nextState) {
  if (nextState === 'evaluating') {
    return {
      silent: true,
      timeoutMs: 20000,
      autoAdvanceOnTimeout: false
    }
  }

  if (nextState === 'generating_followup') {
    return {
      silent: true,
      autoAdvanceOnTimeout: true
    }
  }

  return {}
}
