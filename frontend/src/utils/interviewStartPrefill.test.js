import test from 'node:test'
import assert from 'node:assert/strict'

import {
  resolveInterviewStartPrefill,
  parseInterviewStartNumber,
  parseInterviewStartJobCategory
} from './interviewStartPrefill.js'

test('parseInterviewStartNumber returns finite number or null', () => {
  assert.equal(parseInterviewStartNumber('12'), 12)
  assert.equal(parseInterviewStartNumber(['25']), 25)
  assert.equal(parseInterviewStartNumber('abc'), null)
  assert.equal(parseInterviewStartNumber(undefined), null)
})

test('parseInterviewStartJobCategory only accepts supported categories', () => {
  assert.equal(parseInterviewStartJobCategory('technology'), 'technology')
  assert.equal(parseInterviewStartJobCategory(['finance']), 'finance')
  assert.equal(parseInterviewStartJobCategory('other'), null)
})

test('resolveInterviewStartPrefill returns nulls for restored interview mode', () => {
  const prefill = resolveInterviewStartPrefill({
    params: { id: '9' },
    query: { jobId: '1', resumeId: '2', matchId: '3', jobCategory: 'technology' }
  }, [{ id: 2 }])

  assert.deepEqual(prefill, {
    jobId: null,
    matchId: null,
    jobCategory: null,
    resumeId: null
  })
})

test('resolveInterviewStartPrefill keeps only resume ids that exist in current list', () => {
  const prefill = resolveInterviewStartPrefill({
    params: {},
    query: { jobId: '1', resumeId: '2', matchId: '3', jobCategory: 'sales' }
  }, [{ id: 2 }])

  assert.deepEqual(prefill, {
    jobId: 1,
    matchId: 3,
    jobCategory: 'sales',
    resumeId: 2
  })

  const missingResumePrefill = resolveInterviewStartPrefill({
    params: {},
    query: { resumeId: '99' }
  }, [{ id: 2 }])

  assert.equal(missingResumePrefill.resumeId, null)
})
