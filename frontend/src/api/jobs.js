// Jobs API
// JD匹配模块接口封装

import request from '@/utils/request'
import { getUnifiedMatchScoreLevel } from '@/utils/scoreConstants'

// ============== 字段映射工具 ==============

/**
 * 后端 snake_case -> 前端 camelCase
 */
function toCamelCase(obj) {
  if (!obj) return obj
  if (Array.isArray(obj)) return obj.map(toCamelCase)
  if (typeof obj !== 'object') return obj

  const mapping = {
    'job_id': 'jobId',
    'job_title': 'jobTitle',
    'resume_id': 'resumeId',
    'match_score': 'matchScore',
    'skills_score': 'skillsScore',
    'experience_score': 'experienceScore',
    'education_score': 'educationScore',
    'overall_score': 'overallScore',
    'matched_required_skills': 'matchedRequiredSkills',
    'matched_preferred_skills': 'matchedPreferredSkills',
    'missing_required_skills': 'missingRequiredSkills',
    'missing_preferred_skills': 'missingPreferredSkills',
    'candidate_experience_years': 'candidateExperienceYears',
    'experience_match_status': 'experienceMatchStatus',
    'candidate_education_level': 'candidateEducationLevel',
    'education_match_status': 'educationMatchStatus',
    'analysis_details': 'analysisDetails',
    'created_at': 'createdAt',
    'updated_at': 'updatedAt',
    'user_id': 'userId',
    'required_skills': 'requiredSkills',
    'preferred_skills': 'preferredSkills',
    'experience_years_min': 'experienceYearsMin',
    'experience_years_max': 'experienceYearsMax',
    'education_level': 'educationLevel',
    'education_major': 'educationMajor',
    'salary_min': 'salaryMin',
    'salary_max': 'salaryMax',
    'salary_currency': 'salaryCurrency',
    'remote_allowed': 'remoteAllowed',
    'page_size': 'pageSize'
  }

  const result = {}
  for (const [key, value] of Object.entries(obj)) {
    const newKey = mapping[key] || key
    result[newKey] = toCamelCase(value)
  }
  return result
}

/**
 * 前端 camelCase -> 后端 snake_case
 */
function toSnakeCase(obj) {
  if (!obj) return obj
  if (Array.isArray(obj)) return obj.map(toSnakeCase)
  if (typeof obj !== 'object') return obj

  const mapping = {
    'jobId': 'job_id',
    'resumeId': 'resume_id',
    'matchScore': 'match_score',
    'skillsScore': 'skills_score',
    'experienceScore': 'experience_score',
    'educationScore': 'education_score',
    'overallScore': 'overall_score',
    'matchedRequiredSkills': 'matched_required_skills',
    'matchedPreferredSkills': 'matched_preferred_skills',
    'missingRequiredSkills': 'missing_required_skills',
    'missingPreferredSkills': 'missing_preferred_skills',
    'candidateExperienceYears': 'candidate_experience_years',
    'experienceMatchStatus': 'experience_match_status',
    'candidateEducationLevel': 'candidate_education_level',
    'educationMatchStatus': 'education_match_status',
    'analysisDetails': 'analysis_details',
    'createdAt': 'created_at',
    'updatedAt': 'updated_at',
    'userId': 'user_id',
    'requiredSkills': 'required_skills',
    'preferredSkills': 'preferred_skills',
    'experienceYearsMin': 'experience_years_min',
    'experienceYearsMax': 'experience_years_max',
    'educationLevel': 'education_level',
    'educationMajor': 'education_major',
    'salaryMin': 'salary_min',
    'salaryMax': 'salary_max',
    'salaryCurrency': 'salary_currency',
    'remoteAllowed': 'remote_allowed',
    'pageSize': 'page_size'
  }

  const result = {}
  for (const [key, value] of Object.entries(obj)) {
    const newKey = mapping[key] || key
    result[newKey] = toSnakeCase(value)
  }
  return result
}

// ============== JD 管理 API ==============

/**
 * 创建JD
 * @param {Object} data - JD数据
 * @returns {Promise<Object>} 创建的JD
 */
export async function createJob(data) {
  const snakeData = toSnakeCase(data)
  const response = await request.post('/jobs', snakeData)
  return toCamelCase(response)
}

/**
 * 获取当前用户的JD列表
 * @param {Object} [params] - 查询参数
 * @returns {Promise<{items: Array, total: number}>}
 */
export async function getJobs(params = {}) {
  const snakeParams = toSnakeCase(params)
  const response = await request.get('/jobs', { params: snakeParams })
  return toCamelCase(response)
}

/**
 * 获取所有JD（可筛选）
 * @param {Object} [params] - 查询参数
 * @returns {Promise<{items: Array, total: number}>}
 */
export async function getAllJobs(params = {}) {
  const snakeParams = toSnakeCase(params)
  const response = await request.get('/jobs/all', { params: snakeParams })
  return toCamelCase(response)
}

/**
 * 获取JD详情
 * @param {number} jobId - JD ID
 * @returns {Promise<Object>} JD详情
 */
export async function getJob(jobId) {
  const response = await request.get(`/jobs/${jobId}`)
  return toCamelCase(response)
}

/**
 * 更新JD
 * @param {number} jobId - JD ID
 * @param {Object} data - 更新数据
 * @returns {Promise<Object>} 更新后的JD
 */
export async function updateJob(jobId, data) {
  const snakeData = toSnakeCase(data)
  const response = await request.put(`/jobs/${jobId}`, snakeData)
  return toCamelCase(response)
}

/**
 * 删除JD
 * @param {number} jobId - JD ID
 * @returns {Promise<{id: number, message: string}>}
 */
export async function deleteJob(jobId) {
  return request.delete(`/jobs/${jobId}`)
}

// ============== 匹配 API ==============

/**
 * 执行JD与简历匹配
 * @param {number} jobId - JD ID
 * @param {number} resumeId - 简历ID
 * @returns {Promise<Object>} 匹配结果
 */
export async function matchJob(jobId, resumeId) {
  const response = await request.post(`/jobs/${jobId}/match`, {
    resume_id: resumeId
  })
  return toCamelCase(response)
}

/**
 * 获取JD的所有匹配结果
 * @param {number} jobId - JD ID
 * @returns {Promise<{items: Array, total: number}>}
 */
export async function getJobMatches(jobId) {
  const response = await request.get(`/jobs/${jobId}/matches`)
  return toCamelCase(response)
}

/**
 * 对比简历与所有JD
 * @param {number} resumeId - 简历ID
 * @returns {Promise<{items: Array, total: number}>}
 */
export async function compareResumeWithJobs(resumeId) {
  const response = await request.get(`/jobs/matches/compare/${resumeId}`)
  return toCamelCase(response)
}

/**
 * 获取匹配结果详情
 * @param {number} matchId - 匹配结果ID
 * @returns {Promise<Object>} 匹配结果详情
 */
export async function getMatchResult(matchId) {
  const response = await request.get(`/jobs/match-result/${matchId}`)
  return toCamelCase(response)
}

/**
 * 删除匹配结果
 * @param {number} matchId - 匹配结果ID
 * @returns {Promise<{id: number, message: string}>}
 */
export async function deleteMatchResult(matchId) {
  return request.delete(`/jobs/match-result/${matchId}`)
}

// ============== 工具函数 ==============

/**
 * 学历等级映射
 */
export const EDUCATION_LEVELS = [
  { value: 'any', label: '学历不限' },
  { value: 'high_school', label: '高中' },
  { value: 'associate', label: '大专' },
  { value: 'bachelor', label: '本科' },
  { value: 'master', label: '硕士' },
  { value: 'phd', label: '博士' }
]

/**
 * 获取学历显示文本
 * @param {string} level - 学历等级
 * @returns {string} 中文显示文本
 */
export function getEducationLabel(level) {
  const item = EDUCATION_LEVELS.find(e => e.value === level)
  return item?.label || level || '学历不限'
}

/**
 * 格式化薪资范围
 * @param {number} min - 最低薪资
 * @param {number} max - 最高薪资
 * @param {string} [currency='CNY'] - 货币
 * @returns {string} 格式化后的薪资范围
 */
export function formatSalaryRange(min, max, currency = 'CNY') {
  const unit = currency === 'CNY' ? 'K' : 'K'
  if (!min && !max) return '面议'
  if (!max) return `${min}${unit}+`
  if (!min) return `至${max}${unit}`
  return `${min}-${max}${unit}`
}

/**
 * 获取匹配分数等级
 * @param {number} score - 匹配分数 0-100
 * @returns {{ level: string, color: string, text: string }}
 */
export function getMatchScoreLevel(score) {
  return getUnifiedMatchScoreLevel(score)
}

/**
 * 岗位相关的雷达维度名称映射
 */
const RADAR_DIMENSIONS_BY_CATEGORY = {
  technology: [
    { key: 'skills', name: '技能匹配' },
    { key: 'experience', name: '经验匹配' },
    { key: 'education', name: '学历匹配' },
    { key: 'overall', name: '综合评分' }
  ],
  finance: [
    { key: 'skills', name: '技能匹配' },
    { key: 'experience', name: '经验匹配' },
    { key: 'education', name: '学历匹配' },
    { key: 'overall', name: '综合评分' }
  ],
  sales: [
    { key: 'skills', name: '技能匹配' },
    { key: 'experience', name: '经验匹配' },
    { key: 'education', name: '学历匹配' },
    { key: 'overall', name: '综合评分' }
  ]
}

/**
 * 将匹配结果转换为雷达图数据
 * @param {Object} matchResult - 匹配结果
 * @param {string} [category='technology'] - 岗位类型
 * @returns {Array<{ name: string, value: number }>}
 */
export function convertToRadarData(matchResult, category = 'technology') {
  if (!matchResult) return []
  
  const dimensions = RADAR_DIMENSIONS_BY_CATEGORY[category] || RADAR_DIMENSIONS_BY_CATEGORY.technology
  const scoreMap = {
    skills: matchResult.skillsScore || 0,
    experience: matchResult.experienceScore || 0,
    education: matchResult.educationScore || 0,
    overall: matchResult.overallScore || matchResult.matchScore || 0
  }
  
  return dimensions.map(dim => ({
    name: dim.name,
    value: scoreMap[dim.key],
    max: 100
  }))
}

/**
 * 格式化技能列表为标签
 * @param {Array} skills - 技能数组
 * @returns {string} 格式化后的字符串
 */
export function formatSkillsList(skills) {
  if (!skills || skills.length === 0) return '无'
  return skills.join('、')
}

/**
 * 标准化匹配结果
 * 将后端返回的 snake_case / camelCase 混合数据统一为前端格式
 * @param {Object} result - 原始匹配结果
 * @returns {Object|null} 标准化后的匹配结果
 */
export function normalizeMatchResult(result) {
  if (!result) {
    return null
  }

  const skillMatch = result.skillMatch || result.skill_match || {}
  const experienceMatch = result.experienceMatch || result.experience_match || {}
  const educationMatch = result.educationMatch || result.education_match || {}

  return {
    ...result,
    matchedRequiredSkills: result.matchedRequiredSkills || skillMatch.matchedRequired || skillMatch.matched_required || [],
    matchedPreferredSkills: result.matchedPreferredSkills || skillMatch.matchedPreferred || skillMatch.matched_preferred || [],
    missingRequiredSkills: result.missingRequiredSkills || skillMatch.missingRequired || skillMatch.missing_required || [],
    missingPreferredSkills: result.missingPreferredSkills || skillMatch.missingPreferred || skillMatch.missing_preferred || [],
    candidateExperienceYears: result.candidateExperienceYears ?? experienceMatch.candidateYears ?? experienceMatch.candidate_years ?? 0,
    experienceMatchStatus: result.experienceMatchStatus || experienceMatch.matchStatus || experienceMatch.match_status || 'unknown',
    candidateEducationLevel: result.candidateEducationLevel || educationMatch.candidateLevel || educationMatch.candidate_level || 'unknown',
    educationMatchStatus: result.educationMatchStatus || educationMatch.matchStatus || educationMatch.match_status || 'unknown'
  }
}
