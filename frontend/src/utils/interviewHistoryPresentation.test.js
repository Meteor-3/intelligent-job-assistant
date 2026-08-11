import test from 'node:test'
import assert from 'node:assert/strict'

import {
  getInterviewStatusOptions,
  shouldShowInterviewStatusTag
} from './interviewHistoryPresentation.js'

test('shouldShowInterviewStatusTag hides pending status tag in history list', () => {
  assert.equal(shouldShowInterviewStatusTag('pending'), false)
  assert.equal(shouldShowInterviewStatusTag('in_progress'), true)
  assert.equal(shouldShowInterviewStatusTag('completed'), true)
})

test('getInterviewStatusOptions omits pending from history filter options', () => {
  assert.deepEqual(getInterviewStatusOptions(), [
    { label: '全部状态', value: '' },
    { label: '进行中', value: 'in_progress' },
    { label: '已完成', value: 'completed' },
    { label: '已取消', value: 'cancelled' }
  ])
})
