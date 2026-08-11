import test from 'node:test'
import assert from 'node:assert/strict'

import { mapObjectKeysDeep } from './caseMapping.js'

test('mapObjectKeysDeep remaps nested object keys recursively', () => {
  const mapping = {
    user_id: 'userId',
    question_id: 'questionId',
    created_at: 'createdAt'
  }

  const source = {
    user_id: 1,
    items: [
      {
        question_id: 10,
        created_at: '2026-04-19T10:00:00.000Z'
      }
    ]
  }

  assert.deepEqual(mapObjectKeysDeep(source, mapping), {
    userId: 1,
    items: [
      {
        questionId: 10,
        createdAt: '2026-04-19T10:00:00.000Z'
      }
    ]
  })
})

test('mapObjectKeysDeep preserves primitives and unmapped keys', () => {
  const mapping = { total_score: 'totalScore' }

  assert.equal(mapObjectKeysDeep(null, mapping), null)
  assert.equal(mapObjectKeysDeep(12, mapping), 12)
  assert.deepEqual(mapObjectKeysDeep({ total_score: 88, extra: true }, mapping), {
    totalScore: 88,
    extra: true
  })
})
