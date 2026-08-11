import { ref, computed } from 'vue'
import { getAllJobTemplates } from '@/api/jobTemplates'

export function useJobTemplates() {
  const templatesByCategory = ref({})
  const templatesLoading = ref(false)

  const allTemplates = computed(() => {
    return Object.values(templatesByCategory.value).flat()
  })

  async function loadTemplates() {
    templatesLoading.value = true
    try {
      const response = await getAllJobTemplates()
      templatesByCategory.value = response?.templates || {}
    } catch (error) {
      console.error('Failed to load job templates:', error)
      templatesByCategory.value = {}
    } finally {
      templatesLoading.value = false
    }
  }

  return {
    templatesByCategory,
    allTemplates,
    templatesLoading,
    loadTemplates
  }
}
