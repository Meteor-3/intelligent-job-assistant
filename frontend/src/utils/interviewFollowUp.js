export function resolveFollowUpQuestionState({
  normalizedQuestion,
  displayContent,
  currentQuestion,
  lastAnsweredQuestionId
}) {
  return {
    ...normalizedQuestion,
    question: displayContent,
    parentQuestionId: normalizedQuestion?.parentQuestionId
      ?? currentQuestion?.parentQuestionId
      ?? lastAnsweredQuestionId
      ?? currentQuestion?.id
      ?? null
  }
}

export function resolveAnswerIdentifiers({
  followUpPending,
  currentQuestion,
  lastAnsweredQuestionId
}) {
  if (!followUpPending) {
    return {
      questionId: currentQuestion?.id ?? null,
      parentQuestionId: null
    }
  }

  return {
    questionId: currentQuestion?.id ?? null,
    parentQuestionId: currentQuestion?.parentQuestionId ?? lastAnsweredQuestionId ?? null
  }
}

export function resolveRestoredCurrentQuestion({
  currentQuestion,
  messages
}) {
  if (currentQuestion?.id != null && currentQuestion?.question) {
    return currentQuestion
  }

  const latestInterviewerMessage = [...(messages || [])]
    .reverse()
    .find(message => message.role === 'interviewer' && message.questionId != null)

  if (!latestInterviewerMessage) {
    return null
  }

  return {
    id: latestInterviewerMessage.questionId,
    question: latestInterviewerMessage.content,
    category: latestInterviewerMessage.questionCategory ?? null,
    parentQuestionId: latestInterviewerMessage.parentQuestionId ?? null,
    isFollowUp: Boolean(latestInterviewerMessage.isFollowUp)
  }
}
