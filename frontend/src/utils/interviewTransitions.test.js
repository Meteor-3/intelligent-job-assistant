import test from 'node:test'
import assert from 'node:assert/strict'

import {
  buildLeaveInterviewTarget,
  formatNextQuestionContent,
  getProcessingStateOptions,
  shouldClearFollowUpClosureBeforeRequest,
  shouldScheduleAutoAdvanceOnAnswerReceived,
  shouldScheduleAutoAdvanceOnNoFollowUp
} from './interviewTransitions.js'

test('formatNextQuestionContent leaves normal next question unchanged', () => {
  assert.equal(
    formatNextQuestionContent('请介绍一下你的项目经验。', false),
    '请介绍一下你的项目经验。'
  )
})

test('formatNextQuestionContent prepends closure text when follow-up chain ends', () => {
  assert.equal(
    formatNextQuestionContent('请介绍一下你的项目经验。', true),
    '好的，我们继续下一题。\n\n请介绍一下你的项目经验。'
  )
})

test('formatNextQuestionContent returns empty string for invalid content', () => {
  assert.equal(formatNextQuestionContent(null, true), '')
})

test('shouldClearFollowUpClosureBeforeRequest keeps closure flag until next question renders', () => {
  assert.equal(shouldClearFollowUpClosureBeforeRequest(true), false)
})

test('shouldScheduleAutoAdvanceOnAnswerReceived waits for backend follow-up resolution', () => {
  assert.equal(shouldScheduleAutoAdvanceOnAnswerReceived(), false)
})

test('shouldScheduleAutoAdvanceOnNoFollowUp advances after explicit backend signal', () => {
  assert.equal(shouldScheduleAutoAdvanceOnNoFollowUp(), true)
})

test('getProcessingStateOptions keeps evaluating state silent and longer', () => {
  assert.deepEqual(getProcessingStateOptions('evaluating'), {
    silent: true,
    timeoutMs: 20000,
    autoAdvanceOnTimeout: false
  })
})

test('buildLeaveInterviewTarget returns prep route state', async () => {
  assert.deepEqual(buildLeaveInterviewTarget(), {
    path: '/interview',
    query: {},
    hash: ''
  })
})
