import test from 'node:test'
import assert from 'node:assert/strict'

import { buildFallbackHighlights } from './reportFallback.js'

test('buildFallbackHighlights includes total score and category score when exactly one category exists', () => {
  const highlights = buildFallbackHighlights({
    totalScore: 64,
    answerCount: 8,
    followUpCount: 2
  }, [
    { name: '数据库', value: 58 }
  ])

  assert.deepEqual(highlights, [
    { label: '综合得分', value: '64分', tone: 'primary' },
    { label: '当前主分类', value: '数据库 58分', tone: 'category' },
    { label: '已评分题数', value: '8题', tone: 'neutral' },
    { label: '追问次数', value: '2次', tone: 'neutral' }
  ])
})

test('buildFallbackHighlights falls back to generic stats when there are no categories', () => {
  const highlights = buildFallbackHighlights({
    totalScore: 72,
    answerCount: 10,
    followUpCount: 0
  }, [])

  assert.deepEqual(highlights, [
    { label: '综合得分', value: '72分', tone: 'primary' },
    { label: '已评分题数', value: '10题', tone: 'neutral' },
    { label: '追问次数', value: '0次', tone: 'neutral' }
  ])
})
