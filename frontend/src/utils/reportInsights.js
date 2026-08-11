import { SCORE_THRESHOLDS } from './scoreConstants.js'

function getScoreTone(score) {
  if (score >= SCORE_THRESHOLDS.excellent) return '表现优秀'
  if (score >= SCORE_THRESHOLDS.good) return '表现良好'
  if (score >= SCORE_THRESHOLDS.pass) return '达到基础要求'
  return '仍有提升空间'
}

export function buildCategoryInsights(categoryScores = {}) {
  const entries = Object.entries(categoryScores || {})

  if (entries.length === 0) {
    return {
      topCategory: null,
      lowestCategory: null,
      spread: 0,
      categoryCount: 0,
      balanceText: '暂无分类数据'
    }
  }

  const sorted = [...entries].sort((a, b) => (b[1] || 0) - (a[1] || 0))
  const topCategory = { name: sorted[0][0], score: Math.round(sorted[0][1] || 0) }
  const lowestCategory = { name: sorted[sorted.length - 1][0], score: Math.round(sorted[sorted.length - 1][1] || 0) }
  const spread = Math.max(0, topCategory.score - lowestCategory.score)

  let balanceText = '表现均衡'
  if (sorted.length === 1) {
    balanceText = '单一方向表现稳定'
  } else if (spread >= 15) {
    balanceText = '分类表现差异较明显'
  } else if (spread >= 8) {
    balanceText = '分类表现略有差异'
  }

  return {
    topCategory,
    lowestCategory,
    spread,
    categoryCount: sorted.length,
    balanceText
  }
}

export function buildReportSummary(report) {
  if (!report) return ''

  const score = Math.round(report.totalScore || 0)
  const answerCount = report.answerCount || 0
  const insights = buildCategoryInsights(report.categoryScores)
  const tone = getScoreTone(score)

  if (insights.categoryCount <= 0) {
    return `本次面试共完成${answerCount}道有效回答，综合得分${score}分，整体${tone}。`
  }

  if (insights.categoryCount === 1 && insights.topCategory) {
    return `本次面试共完成${answerCount}道有效回答，综合得分${score}分，主要聚焦在${insights.topCategory.name}方向，整体${tone}。`
  }

  if (insights.spread >= 15 && insights.topCategory && insights.lowestCategory) {
    return `本次面试覆盖${insights.categoryCount}个分类，综合得分${score}分，在${insights.topCategory.name}表现更强，${insights.lowestCategory.name}仍可继续提升。`
  }

  return `本次面试覆盖${insights.categoryCount}个分类，综合得分${score}分，各分类表现较为均衡，整体${tone}。`
}

export function buildStrengthsWeaknesses(report, categoryScoreItems = []) {
  if (!report) {
    return { strengths: [], weaknesses: [] }
  }

  const strengths = []
  const weaknesses = []
  const totalScore = report.totalScore || 0
  const categoryInsights = buildCategoryInsights(report.categoryScores)
  const followUpCount = report.followUpCount || 0
  const answerCount = report.answerCount || 0

  if (totalScore >= SCORE_THRESHOLDS.excellent) {
    strengths.push('整体回答完成度较高，核心问题表现稳定。')
  } else if (totalScore >= SCORE_THRESHOLDS.good) {
    strengths.push('整体作答较为稳健，具备较好的专业基础。')
  }

  if (categoryInsights.topCategory?.score >= SCORE_THRESHOLDS.excellent) {
    strengths.push(`${categoryInsights.topCategory.name}方向表现突出，可继续保持。`)
  }

  if (categoryInsights.categoryCount >= 2 && categoryInsights.spread <= 8) {
    strengths.push('多分类得分接近，说明整体表现较均衡。')
  }

  if (followUpCount >= 2 && totalScore >= SCORE_THRESHOLDS.good) {
    strengths.push('面对追问时仍能保持较稳定的输出质量。')
  }

  if (totalScore < SCORE_THRESHOLDS.pass) {
    weaknesses.push('综合表现偏弱，建议先补齐核心知识与作答结构。')
  }

  if (categoryInsights.categoryCount >= 2 && categoryInsights.spread >= 15 && categoryInsights.lowestCategory) {
    weaknesses.push(`${categoryInsights.lowestCategory.name}与其他分类存在明显分差，可优先加强。`)
  } else if (categoryInsights.categoryCount === 1 && categoryInsights.topCategory) {
    weaknesses.push(`当前结果主要集中在${categoryInsights.topCategory.name}方向，建议后续补充更多维度练习。`)
  }

  if (answerCount >= 5 && totalScore < SCORE_THRESHOLDS.good) {
    weaknesses.push('回答数量充足，但论证深度和细节支撑仍可继续加强。')
  }

  return {
    strengths: strengths.slice(0, 3),
    weaknesses: weaknesses.slice(0, 3)
  }
}

export function buildScoreTrend(interviewDetails = []) {
  if (!Array.isArray(interviewDetails) || interviewDetails.length === 0) {
    return []
  }

  let mainAnswerIndex = 0
  let followUpAnswerIndex = 0

  return interviewDetails.reduce((points, detail) => {
    const hasScore = detail?.score !== null && detail?.score !== undefined
    if (detail?.role !== 'candidate' || !hasScore) {
      return points
    }

    const isFollowUp = Boolean(detail.parentQuestionId)
    if (isFollowUp) {
      followUpAnswerIndex += 1
    } else {
      mainAnswerIndex += 1
    }

    points.push({
      label: isFollowUp ? `追问${followUpAnswerIndex}` : `第${mainAnswerIndex}题`,
      value: Math.round(Number(detail.score) || 0),
      isFollowUp,
      category: detail.questionCategory || null,
      createdAt: detail.createdAt || null
    })
    return points
  }, [])
}

export function buildScoreTrendSummary(trendPoints = []) {
  if (!trendPoints.length) {
    return {
      startScore: null,
      endScore: null,
      avgScore: null,
      maxScore: null,
      minScore: null,
      direction: 'stable'
    }
  }

  const scores = trendPoints.map((point) => point.value)
  const startScore = scores[0] ?? null
  const endScore = scores[scores.length - 1] ?? null
  const avgScore = Math.round(scores.reduce((sum, score) => sum + score, 0) / scores.length)
  const maxScore = Math.max(...scores)
  const minScore = Math.min(...scores)

  let direction = 'stable'
  if (startScore !== null && endScore !== null) {
    if (endScore - startScore >= 5) direction = 'improving'
    else if (startScore - endScore >= 5) direction = 'declining'
  }

  return {
    startScore,
    endScore,
    avgScore,
    maxScore,
    minScore,
    direction
  }
}
