import test from 'node:test'
import assert from 'node:assert/strict'

import {
  resolveAnswerIdentifiers,
  resolveFollowUpQuestionState,
  resolveRestoredCurrentQuestion
} from './interviewFollowUp.js'

test('resolveAnswerIdentifiers sends current follow-up question id and root parent id', () => {
  const identifiers = resolveAnswerIdentifiers({
    followUpPending: true,
    currentQuestion: {
      id: -23,
      parentQuestionId: 9
    },
    lastAnsweredQuestionId: -11
  })

  assert.deepEqual(identifiers, {
    questionId: -23,
    parentQuestionId: 9
  })
})

test('resolveAnswerIdentifiers sends main question id without parent for normal answer', () => {
  const identifiers = resolveAnswerIdentifiers({
    followUpPending: false,
    currentQuestion: {
      id: 12,
      parentQuestionId: null
    },
    lastAnsweredQuestionId: 9
  })

  assert.deepEqual(identifiers, {
    questionId: 12,
    parentQuestionId: null
  })
})

test('resolveFollowUpQuestionState preserves root parent for nested follow-up', () => {
  const state = resolveFollowUpQuestionState({
    normalizedQuestion: {
      id: -24,
      parentQuestionId: 9
    },
    displayContent: '这种压力体现在哪些方面？',
    currentQuestion: {
      id: -23,
      parentQuestionId: 9,
      question: '你提到人员转型压力，能否具体说明这种压力体现在哪些方面？'
    },
    lastAnsweredQuestionId: -23
  })

  assert.equal(state.id, -24)
  assert.equal(state.parentQuestionId, 9)
  assert.equal(state.question, '这种压力体现在哪些方面？')
})

test('resolveFollowUpQuestionState falls back to current question id as root anchor', () => {
  const state = resolveFollowUpQuestionState({
    normalizedQuestion: {
      id: -31,
      parentQuestionId: null
    },
    displayContent: '能具体说明原因吗？',
    currentQuestion: {
      id: 7,
      parentQuestionId: null,
      question: '请说明你的判断。'
    },
    lastAnsweredQuestionId: null
  })

  assert.equal(state.id, -31)
  assert.equal(state.parentQuestionId, 7)
  assert.equal(state.question, '能具体说明原因吗？')
})

test('resolveRestoredCurrentQuestion prefers payload current question when available', () => {
  const restored = resolveRestoredCurrentQuestion({
    currentQuestion: {
      id: 12,
      question: '请介绍你最近的项目。',
      category: 'project_experience'
    },
    messages: []
  })

  assert.deepEqual(restored, {
    id: 12,
    question: '请介绍你最近的项目。',
    category: 'project_experience'
  })
})

test('resolveRestoredCurrentQuestion falls back to latest interviewer message', () => {
  const restored = resolveRestoredCurrentQuestion({
    currentQuestion: null,
    messages: [
      {
        role: 'candidate',
        content: '我负责推进预算分析。',
        questionId: 8,
        parentQuestionId: null,
        isFollowUp: false
      },
      {
        role: 'interviewer',
        content: '你在预算分析中具体负责哪一部分？',
        questionId: -18,
        parentQuestionId: 8,
        questionCategory: 'budget_analysis',
        isFollowUp: true
      }
    ]
  })

  assert.deepEqual(restored, {
    id: -18,
    question: '你在预算分析中具体负责哪一部分？',
    category: 'budget_analysis',
    parentQuestionId: 8,
    isFollowUp: true
  })
})
