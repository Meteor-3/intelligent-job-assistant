import test from 'node:test'
import assert from 'node:assert/strict'

import {
  normalizeCategoryScoreItem,
  getDistributionItemColor,
  buildReportCategoryScoreItems,
  buildReportRadarSkills
} from './reportPresentation.js'

test('normalizeCategoryScoreItem extracts low-sample note from category name', () => {
  const normalized = normalizeCategoryScoreItem('数据库（题量较少，仅供参考）', 58)

  assert.deepEqual(normalized, {
    name: '数据库',
    note: '题量较少，仅供参考',
    value: 58
  })
})

test('getDistributionItemColor maps labels to distinct semantic colors', () => {
  assert.equal(getDistributionItemColor('高分回答'), '#10B981')
  assert.equal(getDistributionItemColor('中分回答'), '#F59E0B')
  assert.equal(getDistributionItemColor('低分回答'), '#EF4444')
  assert.equal(getDistributionItemColor('追问次数'), '#2563EB')
  assert.equal(getDistributionItemColor('其他'), '#94A3B8')
})

test('buildReportCategoryScoreItems and buildReportRadarSkills use normalized category names', () => {
  const categoryScores = {
    '数据库（题量较少，仅供参考）': 58,
    '系统设计': 81
  }

  assert.deepEqual(buildReportCategoryScoreItems(categoryScores), [
    { name: '数据库', note: '题量较少，仅供参考', value: 58 },
    { name: '系统设计', note: null, value: 81 }
  ])

  assert.deepEqual(buildReportRadarSkills(categoryScores), [
    { name: '数据库', value: 58, max: 100 },
    { name: '系统设计', value: 81, max: 100 }
  ])
})
