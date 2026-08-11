import { ref } from 'vue'
import { compareResumeWithJobs } from '@/api/jobs'

export function useMatchHistory() {
  const history = ref([])
  const loading = ref(false)
  const sortBy = ref('score')

  async function loadHistory(resumeId) {
    if (!resumeId) {
      history.value = []
      return
    }

    loading.value = true
    try {
      const response = await compareResumeWithJobs(resumeId)
      const items = response.comparisons || response.items || []

      history.value = sortItems(items, sortBy.value)
    } catch (error) {
      console.error('Failed to load match history:', error)
      history.value = []
    } finally {
      loading.value = false
    }
  }

  function setSortBy(field) {
    sortBy.value = field
    history.value = sortItems(history.value, field)
  }

  function sortItems(items, field) {
    const copy = [...items]
    if (field === 'score') {
      copy.sort((a, b) => (b.matchScore || b.overallScore || 0) - (a.matchScore || a.overallScore || 0))
    } else if (field === 'time') {
      copy.sort((a, b) => new Date(b.createdAt || 0) - new Date(a.createdAt || 0))
    }
    return copy
  }

  return {
    history,
    loading,
    loadHistory,
    sortBy,
    setSortBy
  }
}
