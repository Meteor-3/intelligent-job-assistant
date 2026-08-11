import request from '@/utils/request'

function toCamelCase(obj) {
  if (!obj) return obj
  if (Array.isArray(obj)) return obj.map(toCamelCase)
  if (typeof obj !== 'object') return obj

  const mapping = {
    is_realistic: 'isRealistic',
    required_skills: 'requiredSkills',
    preferred_skills: 'preferredSkills',
    experience_range: 'experienceRange',
    min_years: 'minYears',
    max_years: 'maxYears',
    typical_responsibilities: 'typicalResponsibilities',
    education_level: 'educationLevel',
    salary_min: 'salaryMin',
    salary_max: 'salaryMax',
    source_name: 'sourceName',
    source_url: 'sourceUrl'
  }

  const result = {}
  for (const [key, value] of Object.entries(obj)) {
    result[mapping[key] || key] = toCamelCase(value)
  }
  return result
}

export async function getAllJobTemplates() {
  const response = await request.get('/job-templates')
  return toCamelCase(response)
}

export async function getJobTemplatesByCategory(category) {
  const response = await request.get(`/job-templates/${category}`)
  return toCamelCase(response)
}

export async function getJobTemplateById(category, templateId) {
  const response = await request.get(`/job-templates/${category}/${templateId}`)
  return toCamelCase(response)
}
