import test from 'node:test'
import assert from 'node:assert/strict'

import { mergeEvaluatedAnswerMessage } from './interviewMessages.js'

test('mergeEvaluatedAnswerMessage updates the latest pending candidate answer with evaluation data', () => {
  const createdAt = '2026-04-19T10:00:00.000Z'
  const messages = [
    {
      role: 'interviewer',
      content: '请介绍一个你做过的项目',
      questionId: 101,
      createdAt: '2026-04-19T09:59:00.000Z'
    },
    {
      role: 'candidate',
      content: '我负责一个 Vue 管理后台项目。',
      questionId: 101,
      createdAt
    }
  ]

  const evaluatedMessage = {
    id: 88,
    role: 'candidate',
    content: '我负责一个 Vue 管理后台项目。',
    questionId: 101,
    score: 82,
    feedback: '回答比较完整，可以再补充结果指标。',
    evaluationSource: 'rule',
    evaluationConfidence: 'low',
    createdAt: '2026-04-19T10:00:05.000Z'
  }

  const merged = mergeEvaluatedAnswerMessage(messages, evaluatedMessage)

  assert.equal(merged, messages, 'should update existing array in place for Vue reactivity')
  assert.equal(merged[1].id, 88)
  assert.equal(merged[1].score, 82)
  assert.equal(merged[1].feedback, '回答比较完整，可以再补充结果指标。')
  assert.equal(merged[1].evaluationSource, 'rule')
  assert.equal(merged[1].evaluationConfidence, 'low')
  assert.equal(merged[1].createdAt, createdAt, 'should preserve optimistic message timestamp for chat ordering')
})

test('mergeEvaluatedAnswerMessage appends evaluated message when no optimistic candidate answer exists', () => {
  const messages = []
  const evaluatedMessage = {
    id: 99,
    role: 'candidate',
    content: '补充回答',
    questionId: 202,
    score: 90,
    feedback: '很好',
    evaluationSource: 'ai',
    evaluationConfidence: 'high',
    createdAt: '2026-04-19T11:00:00.000Z'
  }

  const merged = mergeEvaluatedAnswerMessage(messages, evaluatedMessage)

  assert.equal(merged.length, 1)
  assert.deepEqual(merged[0], evaluatedMessage)
})

test('mergeEvaluatedAnswerMessage uses parentQuestionId to target the correct follow-up answer', () => {
  const messages = [
    {
      role: 'candidate',
      content: '我会补充更多细节。',
      questionId: null,
      parentQuestionId: 101,
      createdAt: '2026-04-22T10:00:00.000Z'
    },
    {
      role: 'candidate',
      content: '我会补充更多细节。',
      questionId: null,
      parentQuestionId: 202,
      createdAt: '2026-04-22T10:00:01.000Z'
    }
  ]

  const evaluatedMessage = {
    id: 120,
    role: 'candidate',
    content: '我会补充更多细节。',
    questionId: null,
    parentQuestionId: 101,
    score: 78,
    feedback: '补充了关键细节。',
    evaluationSource: 'ai',
    evaluationConfidence: 'medium',
    createdAt: '2026-04-22T10:00:02.000Z'
  }

  mergeEvaluatedAnswerMessage(messages, evaluatedMessage)

  assert.equal(messages[0].id, 120)
  assert.equal(messages[0].feedback, '补充了关键细节。')
  assert.equal(messages[1].id, undefined)
  assert.equal(messages[1].feedback, undefined)
})
