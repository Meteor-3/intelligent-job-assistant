export const SCORE_THRESHOLDS = Object.freeze({
  excellent: 85,
  good: 70,
  pass: 60
})

export function getUnifiedScoreLevel(score) {
  if (score >= SCORE_THRESHOLDS.excellent) {
    return { level: 'excellent', color: '#10B981', label: '优秀' }
  }

  if (score >= SCORE_THRESHOLDS.good) {
    return { level: 'good', color: '#F97316', label: '良好' }
  }

  if (score >= SCORE_THRESHOLDS.pass) {
    return { level: 'pass', color: '#F59E0B', label: '达标' }
  }

  return { level: 'need_improve', color: '#EF4444', label: '需改进' }
}

export function getUnifiedMatchScoreLevel(score) {
  if (score >= SCORE_THRESHOLDS.excellent) {
    return { level: 'excellent', color: '#10B981', text: '优秀匹配' }
  }

  if (score >= SCORE_THRESHOLDS.good) {
    return { level: 'good', color: '#3B82F6', text: '良好匹配' }
  }

  if (score >= SCORE_THRESHOLDS.pass) {
    return { level: 'fair', color: '#F97316', text: '一般匹配' }
  }

  return { level: 'poor', color: '#EF4444', text: '匹配度低' }
}
