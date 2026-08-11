const SUPPORTED_JOB_CATEGORIES = ['technology', 'finance', 'sales']

export function parseInterviewStartNumber(value) {
  if (!value) {
    return null
  }

  const rawValue = Array.isArray(value) ? value[0] : value
  const parsed = Number(rawValue)
  return Number.isFinite(parsed) ? parsed : null
}

export function parseInterviewStartJobCategory(value) {
  if (!value) {
    return null
  }

  const rawValue = Array.isArray(value) ? value[0] : value
  return SUPPORTED_JOB_CATEGORIES.includes(rawValue) ? rawValue : null
}

export function resolveInterviewStartPrefill(route, resumeList = []) {
  if (route?.params?.id) {
    return {
      jobId: null,
      matchId: null,
      jobCategory: null,
      resumeId: null
    }
  }

  const jobId = parseInterviewStartNumber(route?.query?.jobId)
  const matchId = parseInterviewStartNumber(route?.query?.matchId)
  const jobCategory = parseInterviewStartJobCategory(route?.query?.jobCategory)
  const queryResumeId = parseInterviewStartNumber(route?.query?.resumeId)

  if (!queryResumeId) {
    return {
      jobId,
      matchId,
      jobCategory,
      resumeId: null
    }
  }

  const exists = resumeList.some((resume) => resume.id === queryResumeId)

  return {
    jobId,
    matchId,
    jobCategory,
    resumeId: exists ? queryResumeId : null
  }
}
