export function buildFallbackHighlights(report, categoryScoreItems = []) {
  const highlights = [
    {
      label: '综合得分',
      value: `${Math.round(report?.totalScore || 0)}分`,
      tone: 'primary'
    }
  ]

  if (categoryScoreItems.length === 1) {
    highlights.push({
      label: '当前主分类',
      value: `${categoryScoreItems[0].name} ${categoryScoreItems[0].value}分`,
      tone: 'category'
    })
  }

  highlights.push(
    {
      label: '已评分题数',
      value: `${report?.answerCount || 0}题`,
      tone: 'neutral'
    },
    {
      label: '追问次数',
      value: `${report?.followUpCount || 0}次`,
      tone: 'neutral'
    }
  )

  return highlights
}
