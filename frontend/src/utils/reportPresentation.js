export function normalizeCategoryScoreItem(name, value) {
  const match = /^(.*)（(.+)）$/.exec(name || '')

  if (!match) {
    return {
      name,
      note: null,
      value
    }
  }

  return {
    name: match[1],
    note: match[2],
    value
  }
}

export function getDistributionItemColor(label) {
  switch (label) {
    case '高分回答':
      return '#10B981'
    case '中分回答':
      return '#F59E0B'
    case '低分回答':
      return '#EF4444'
    case '追问次数':
      return '#2563EB'
    default:
      return '#94A3B8'
  }
}

export function buildReportCategoryScoreItems(categoryScores = {}) {
  return Object.entries(categoryScores).map(([name, value]) => {
    const roundedValue = Math.round(value || 0)
    const normalized = normalizeCategoryScoreItem(name, roundedValue)

    return {
      name: normalized.name,
      note: normalized.note,
      value: roundedValue
    }
  })
}

export function buildReportRadarSkills(categoryScores = {}) {
  return buildReportCategoryScoreItems(categoryScores).map((item) => ({
    name: item.name,
    value: item.value,
    max: 100
  }))
}
