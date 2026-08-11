import { SCORE_THRESHOLDS } from './scoreConstants.js'

export const ACTION_THRESHOLDS = Object.freeze({
  interview: 80,
  fixResume: 60
})

export function getDimensionLabel(key) {
  const map = {
    skills: '技能匹配',
    experience: '经验匹配',
    education: '学历匹配'
  }
  return map[key] || key || '未知维度'
}

export function getJobProfileSummary(job) {
  if (!job || typeof job !== 'object') {
    return '未标注 · 未标注 · 信息暂缺'
  }

  const company = job.company || '未标注'
  const title = job.title || '未标注'

  const skills = Array.isArray(job.requiredSkills) ? job.requiredSkills : []
  const skillLabel = skills.length > 0
    ? `${skills.slice(0, 3).join('/')} 深度方向`
    : '信息暂缺'

  return `${company} · ${title} · ${skillLabel}`
}

export function getSkillDemandLevel(job) {
  if (!job || typeof job !== 'object') {
    return '信息暂缺'
  }

  const skills = Array.isArray(job.requiredSkills) ? job.requiredSkills : []
  const count = skills.length

  if (count === 0) {
    return '核心技能要求较集中'
  }

  return `需要 ${count} 项核心技能`
}

export function getJobFocusDimension(job) {
  if (!job || typeof job !== 'object') {
    return '信息暂缺'
  }

  const skills = Array.isArray(job.requiredSkills) ? job.requiredSkills : []
  const skillCount = skills.length
  const expMin = typeof job.experienceYearsMin === 'number' ? job.experienceYearsMin : 0

  const EDUCATION_STRICTNESS = {
    any: 0,
    high_school: 1,
    associate: 2,
    bachelor: 3,
    master: 4,
    phd: 5
  }
  const eduStrict = EDUCATION_STRICTNESS[job.educationLevel] || 0

  const skillScore = skillCount >= 5 ? 1 : 0
  const expScore = expMin >= 5 ? 1 : 0
  const eduScore = eduStrict >= 3 ? 1 : 0

  if (skillScore + expScore + eduScore === 0) {
    return skillCount > 0 ? '技能导向' : '信息暂缺'
  }

  if (skillScore === 1) {
    return '技能导向'
  }

  if (expScore === 1) {
    return '经验导向'
  }

  if (eduScore === 1) {
    return '学历导向'
  }

  return '信息暂缺'
}

const EDUCATION_STRICTNESS = {
  any: 0,
  high_school: 1,
  associate: 2,
  bachelor: 3,
  master: 4,
  phd: 5
}

const EDUCATION_LABELS = {
  any: '学历不限',
  high_school: '高中',
  associate: '大专',
  bachelor: '本科',
  master: '硕士',
  phd: '博士'
}

function getDimensionEntries(matchResult) {
  if (!matchResult || typeof matchResult !== 'object') {
    return []
  }

  const entries = []

  if (typeof matchResult.skillsScore === 'number') {
    entries.push({ dimension: 'skills', label: '技能匹配', score: matchResult.skillsScore })
  }

  if (typeof matchResult.experienceScore === 'number') {
    entries.push({ dimension: 'experience', label: '经验匹配', score: matchResult.experienceScore })
  }

  if (typeof matchResult.educationScore === 'number') {
    entries.push({ dimension: 'education', label: '学历匹配', score: matchResult.educationScore })
  }

  return entries
}

export function getMatchDiagnosisSummary(matchResult) {
  const entries = getDimensionEntries(matchResult)

  if (entries.length === 0) {
    return '暂无诊断数据'
  }

  const scores = entries.map(e => e.score)
  const maxScore = Math.max(...scores)
  const minScore = Math.min(...scores)
  const gap = maxScore - minScore

  if (gap <= 15) {
    return '各项维度较为均衡，整体表现稳定'
  }

  const strongest = entries.find(e => e.score === maxScore)
  const weakest = entries.find(e => e.score === minScore)

  return `你的最强项是${strongest.label}（${Math.round(strongest.score)}分），最弱项是${weakest.label}（${Math.round(weakest.score)}分）`
}

export function getStrongestDimension(matchResult) {
  const entries = getDimensionEntries(matchResult)

  if (entries.length === 0) {
    return null
  }

  const scores = entries.map(e => e.score)
  const maxScore = Math.max(...scores)
  const minScore = Math.min(...scores)

  if (maxScore - minScore <= 15) {
    return null
  }

  const entry = entries.find(e => e.score === maxScore)
  return entry ? { dimension: entry.dimension, label: entry.label, score: entry.score } : null
}

export function getWeakestDimension(matchResult) {
  const entries = getDimensionEntries(matchResult)

  if (entries.length === 0) {
    return null
  }

  const scores = entries.map(e => e.score)
  const maxScore = Math.max(...scores)
  const minScore = Math.min(...scores)

  if (maxScore - minScore <= 15) {
    return null
  }

  const entry = entries.find(e => e.score === minScore)
  return entry ? { dimension: entry.dimension, label: entry.label, score: entry.score } : null
}

export function getGapDescription(matchResult, job) {
  if (!matchResult || typeof matchResult !== 'object' || !job || typeof job !== 'object') {
    return ''
  }

  const entries = getDimensionEntries(matchResult)
  if (entries.length === 0) {
    return ''
  }

  const minScore = Math.min(...entries.map(e => e.score))
  const weakest = entries.find(e => e.score === minScore)

  if (weakest.dimension === 'experience') {
    const required = typeof job.experienceYearsMin === 'number' ? job.experienceYearsMin : null
    const current = matchResult.candidateExperienceYears || 0

    if (required !== null && required > current) {
      return `岗位要求 ${required} 年经验，你目前 ${current} 年，差 ${required - current} 年`
    }

    if (required !== null && required <= current) {
      return `岗位要求 ${required} 年经验，你目前 ${current} 年，已达标`
    }

    return '经验要求信息暂缺'
  }

  if (weakest.dimension === 'skills') {
    const missing = Array.isArray(matchResult.missingRequiredSkills) ? matchResult.missingRequiredSkills : []

    if (missing.length > 0) {
      return `核心技能缺口：${missing.slice(0, 4).join('、')}${missing.length > 4 ? ' 等' : ''}`
    }

    return '核心技能已基本覆盖，可进一步扩展优先技能'
  }

  if (weakest.dimension === 'education') {
    const requiredLevel = job.educationLevel || 'any'
    const currentLevel = matchResult.candidateEducationLevel || 'unknown'
    const requiredLabel = EDUCATION_LABELS[requiredLevel] || requiredLevel
    const currentLabel = EDUCATION_LABELS[currentLevel] || currentLevel

    if (EDUCATION_STRICTNESS[requiredLevel] > EDUCATION_STRICTNESS[currentLevel]) {
      return `岗位要求 ${requiredLabel}，你目前 ${currentLabel}，学历未达标`
    }

    return `岗位要求 ${requiredLabel}，你目前 ${currentLabel}，已达标`
  }

  return ''
}

export function getPrimaryAction(matchResult) {
  const score = Number(matchResult?.matchScore ?? 0)

  if (score >= 80) {
    return {
      primary: 'startInterview',
      primaryLabel: '开始模拟面试',
      description: '匹配度优秀，建议直接开始模拟面试'
    }
  }

  if (score >= 60) {
    return {
      primary: 'fixResume',
      primaryLabel: '优化简历',
      secondary: 'startInterview',
      secondaryLabel: '模拟面试',
      description: '匹配度尚可，建议先优化简历再面试'
    }
  }

  return {
    primary: 'fixResume',
    primaryLabel: '优化简历',
    description: '匹配度偏低，建议优先补充简历短板'
  }
}

export function getMissingSkillsHint(matchResult) {
  if (!matchResult || typeof matchResult !== 'object') {
    return ''
  }

  const missingRequired = Array.isArray(matchResult.missingRequiredSkills) ? matchResult.missingRequiredSkills : []
  const missingPreferred = Array.isArray(matchResult.missingPreferredSkills) ? matchResult.missingPreferredSkills : []

  if (missingRequired.length > 0) {
    return `建议优先补齐核心技能：${missingRequired.slice(0, 4).join('、')}${missingRequired.length > 4 ? ' 等' : ''}`
  }

  if (missingPreferred.length > 0) {
    return `优先技能尚有缺失：${missingPreferred.slice(0, 4).join('、')}${missingPreferred.length > 4 ? ' 等' : ''}`
  }

  return '核心技能已基本覆盖，可进一步扩展优先技能'
}
