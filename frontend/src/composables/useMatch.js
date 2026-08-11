import { ref } from 'vue'
import { matchJob, getMatchResult, getJobMatches, normalizeMatchResult } from '@/api/jobs'
import { getStoredMatchResultKey } from '@/utils/matchCache'

export function useMatch() {
  const matching = ref(false)
  const matchResult = ref(null)
  const needCategorySelect = ref(false)

  async function executeMatch(jobId, resumeId) {
    if (!jobId || !resumeId) {
      throw new Error('jobId and resumeId are required')
    }

    matching.value = true
    try {
      const result = await matchJob(jobId, resumeId)
      matchResult.value = normalizeMatchResult(result)
      if (result?.id) {
        localStorage.setItem(getStoredMatchResultKey(jobId), String(result.id))
      }
      return matchResult.value
    } catch (error) {
      console.error('Match execution failed:', error)
      throw error
    } finally {
      matching.value = false
    }
  }

  async function loadLatestMatchResult(jobId) {
    matchResult.value = null

    if (!jobId) {
      return null
    }

    try {
      const storedMatchId = localStorage.getItem(getStoredMatchResultKey(jobId))

      if (storedMatchId) {
        const storedDetail = await getMatchResult(storedMatchId)
        if (String(storedDetail.jobId) === String(jobId)) {
          matchResult.value = normalizeMatchResult(storedDetail)
          return matchResult.value
        }
      }

      const resultList = await getJobMatches(jobId)
      const latestMatch = resultList.items?.[0]

      if (!latestMatch?.id) {
        return null
      }

      const latestDetail = await getMatchResult(latestMatch.id)
      matchResult.value = normalizeMatchResult(latestDetail)
      return matchResult.value
    } catch (error) {
      console.error('Failed to load latest match result:', error)
      return null
    }
  }

  function clearMatchResult() {
    matchResult.value = null
  }

  function setNeedCategorySelect(value) {
    needCategorySelect.value = value
  }

  return {
    matching,
    matchResult,
    executeMatch,
    loadLatestMatchResult,
    getStoredMatchResultKey,
    needCategorySelect,
    setNeedCategorySelect,
    clearMatchResult
  }
}
