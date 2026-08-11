import test from 'node:test'
import assert from 'node:assert/strict'

import {
  buildCategoryInsights,
  buildReportSummary,
  buildScoreTrend,
  buildScoreTrendSummary,
  buildStrengthsWeaknesses
} from './reportInsights.js'

test('buildCategoryInsights returns spread and balance text for multi-category scores', () => {
  const insights = buildCategoryInsights({
    税务筹划: 86,
    审计实务: 78,
    会计核算: 74
  })

  assert.deepEqual(insights, {
    topCategory: { name: '税务筹划', score: 86 },
    lowestCategory: { name: '会计核算', score: 74 },
    spread: 12,
    categoryCount: 3,
    balanceText: '分类表现略有差异'
  })
})

test('buildReportSummary uses only real report data and avoids fake percentile language', () => {
  const summary = buildReportSummary({
    totalScore: 85,
    answerCount: 7,
    categoryScores: {
      税务筹划: 85,
      审计实务: 84,
      会计核算: 83
    }
  })

  assert.equal(summary, '本次面试覆盖3个分类，综合得分85分，各分类表现较为均衡，整体表现优秀。')
  assert.equal(summary.includes('超过'), false)
})

test('buildStrengthsWeaknesses derives balanced strengths and focused weaknesses', () => {
  const result = buildStrengthsWeaknesses({
    totalScore: 72,
    followUpCount: 1,
    answerCount: 6,
    categoryScores: {
      税务筹划: 88,
      审计实务: 66,
      会计核算: 70
    }
  }, [
    { name: '税务筹划', value: 88 },
    { name: '审计实务', value: 66 },
    { name: '会计核算', value: 70 }
  ])

  assert.deepEqual(result, {
    strengths: [
      '整体作答较为稳健，具备较好的专业基础。',
      '税务筹划方向表现突出，可继续保持。'
    ],
    weaknesses: [
      '审计实务与其他分类存在明显分差，可优先加强。'
    ]
  })
})

test('buildScoreTrend extracts candidate scored answers and labels follow-ups separately', () => {
  const trend = buildScoreTrend([
    { role: 'interviewer', content: '问题1', questionId: 1 },
    { role: 'candidate', content: '回答1', score: 84, parentQuestionId: null, questionCategory: '税务筹划', createdAt: '2026-04-23T13:41:00+08:00' },
    { role: 'interviewer', content: '追问1', questionId: -1, parentQuestionId: 1 },
    { role: 'candidate', content: '追答1', score: 88, parentQuestionId: 1, questionCategory: '税务筹划', createdAt: '2026-04-23T13:42:00+08:00' },
    { role: 'candidate', content: '无评分', score: null, parentQuestionId: null }
  ])

  assert.deepEqual(trend, [
    { label: '第1题', value: 84, isFollowUp: false, category: '税务筹划', createdAt: '2026-04-23T13:41:00+08:00' },
    { label: '追问1', value: 88, isFollowUp: true, category: '税务筹划', createdAt: '2026-04-23T13:42:00+08:00' }
  ])
})

test('buildScoreTrendSummary returns improving direction for rising scores', () => {
  const summary = buildScoreTrendSummary([
    { label: '第1题', value: 68 },
    { label: '第2题', value: 74 },
    { label: '第3题', value: 81 }
  ])

  assert.deepEqual(summary, {
    startScore: 68,
    endScore: 81,
    avgScore: 74,
    maxScore: 81,
    minScore: 68,
    direction: 'improving'
  })
})
