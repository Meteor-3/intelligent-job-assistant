// Reports API
// 复盘报告接口封装

import request from '@/utils/request'
import { getUnifiedScoreLevel } from '@/utils/scoreConstants'
import { mapObjectKeysDeep } from './utils/caseMapping'

// ============== 字段映射工具 ==============

/**
 * 后端 snake_case -> 前端 camelCase
 */
function toCamelCase(obj) {
  const mapping = {
    'interview_id': 'interviewId',
    'user_id': 'userId',
    'total_score': 'totalScore',
    'skill_scores': 'skillScores',
    'category_scores': 'categoryScores',
    'answer_count': 'answerCount',
    'evaluated_count': 'evaluatedCount',
    'follow_up_count': 'followUpCount',
    'score_distribution': 'scoreDistribution',
    'duration_minutes': 'durationMinutes',
    'started_at': 'startedAt',
    'completed_at': 'completedAt',
    'interview_details': 'interviewDetails',
    'target_job': 'targetJob',
    'match_summary': 'matchSummary',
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
    'match_score': 'matchScore',
    'matched_required_skills': 'matchedRequiredSkills',
    'matched_preferred_skills': 'matchedPreferredSkills',
    'missing_required_skills': 'missingRequiredSkills',
    'missing_preferred_skills': 'missingPreferredSkills',
    'experience_score': 'experienceScore',
    'education_score': 'educationScore',
    'overall_score': 'overallScore',
    'is_follow_up': 'isFollowUp',
    'created_at': 'createdAt'
  }

  return mapObjectKeysDeep(obj, mapping)
}

// ============== API 方法 ==============

/**
 * 获取面试复盘报告
 * @param {number} interviewId - 面试ID
 * @returns {Promise<Object>} 报告数据
 */
export async function getInterviewReport(interviewId) {
  const response = await request.get(`/reports/interview/${interviewId}`)
  return toCamelCase(response)
}

/**
 * 获取报告统计
 * @param {number} interviewId - 面试ID
 * @returns {Promise<Object>} 统计数据
 */
export async function getReportStatistics(interviewId) {
  const response = await request.get(`/reports/interview/${interviewId}/statistics`)
  return toCamelCase(response)
}

/**
 * 导出PDF报告
 * @param {number} interviewId - 面试ID
 * @returns {Promise<Blob>} PDF文件
 */
export async function exportReportPDF(interviewId) {
  const response = await request.get(`/reports/interview/${interviewId}/export`, {
    responseType: 'blob'
  })
  return response
}

/**
 * 下载PDF报告
 * @param {number} interviewId - 面试ID
 * @param {string} filename - 文件名
 */
export async function downloadReportPDF(interviewId, filename = '面试报告.pdf') {
  const blob = await exportReportPDF(interviewId)
  const url = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  window.URL.revokeObjectURL(url)
}

// ============== 工具函数 ==============

/**
 * 获取分数等级
 * @param {number} score - 分数 0-100
 * @returns {Object} 等级信息 { level, color, label }
 */
export function getScoreLevel(score) {
  return getUnifiedScoreLevel(score)
}

/**
 * 将分类评分转换为雷达图数据
 * @param {Object} categoryScores - 分类评分对象
 * @returns {Array} 雷达图数据
 */
export function skillScoresToRadarData(categoryScores) {
  if (!categoryScores || Object.keys(categoryScores).length === 0) return []

  return Object.entries(categoryScores).map(([name, value]) => ({
    name,
    value: Math.round(value || 0),
    max: 100
  }))
}
