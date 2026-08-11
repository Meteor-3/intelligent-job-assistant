const INTERVIEW_STATUS = {
  IN_PROGRESS: 'in_progress'
}

const INTERVIEW_PROCESSING_STATE = {
  IDLE: 'idle'
}

export const ANSWER_AUTO_ADVANCE_DELAY_MS = 1200

export function shouldAutoAdvanceAfterAnswer({
  interviewStatus,
  processingState,
  hasCurrentQuestion,
  followUpPending = false
}) {
  return interviewStatus === INTERVIEW_STATUS.IN_PROGRESS
    && processingState === INTERVIEW_PROCESSING_STATE.IDLE
    && !followUpPending
    && Boolean(hasCurrentQuestion)
}
