import test from 'node:test'
import assert from 'node:assert/strict'

import { shouldAutoAdvanceAfterAnswer } from './interviewAutoAdvance.js'

test('shouldAutoAdvanceAfterAnswer returns true only for idle in-progress interview with current question', () => {
  assert.equal(shouldAutoAdvanceAfterAnswer({
    interviewStatus: 'in_progress',
    processingState: 'idle',
    hasCurrentQuestion: true
  }), true)

  assert.equal(shouldAutoAdvanceAfterAnswer({
    interviewStatus: 'in_progress',
    processingState: 'evaluating',
    hasCurrentQuestion: true
  }), false)

  assert.equal(shouldAutoAdvanceAfterAnswer({
    interviewStatus: 'in_progress',
    processingState: 'idle',
    hasCurrentQuestion: false
  }), false)
})
