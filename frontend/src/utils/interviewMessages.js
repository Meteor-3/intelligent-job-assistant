export function createMessage(params) {
  const {
    id = null,
    role,
    content,
    questionId = null,
    parentQuestionId = null,
    isFollowUp = false,
    questionSource = null,
    intent = null,
    depth = null,
    reason = null,
    score = null,
    feedback = null,
    evaluationSource = null,
    evaluationConfidence = null,
    createdAt = new Date().toISOString()
  } = params

  return {
    id,
    role,
    content,
    questionId,
    parentQuestionId,
    isFollowUp,
    questionSource: questionSource || (isFollowUp ? 'unknown' : null),
    intent: isFollowUp ? (intent ?? null) : null,
    depth: isFollowUp ? (depth ?? null) : null,
    reason: isFollowUp ? (reason ?? null) : null,
    score,
    feedback,
    evaluationSource,
    evaluationConfidence,
    createdAt
  }
}

export function mergeEvaluatedAnswerMessage(messages, evaluatedMessage) {
  if (!Array.isArray(messages) || !evaluatedMessage) {
    return messages
  }

  const targetIndex = [...messages]
    .map((message, index) => ({ message, index }))
    .reverse()
    .find(({ message }) => (
      message.role === evaluatedMessage.role
      && message.questionId === evaluatedMessage.questionId
      && message.parentQuestionId === evaluatedMessage.parentQuestionId
      && message.content === evaluatedMessage.content
      && (message.score === undefined || message.score === null)
      && !message.feedback
    ))?.index

  if (targetIndex === undefined) {
    messages.push(evaluatedMessage)
    return messages
  }

  const originalMessage = messages[targetIndex]
  messages[targetIndex] = {
    ...originalMessage,
    ...evaluatedMessage,
    createdAt: originalMessage.createdAt || evaluatedMessage.createdAt
  }

  return messages
}
