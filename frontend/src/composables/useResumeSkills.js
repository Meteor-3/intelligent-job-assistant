import { ref } from 'vue'
import { getPrimaryResumeSkills } from '@/api/resume'

export function useResumeSkills() {
  const skills = ref([])
  const loading = ref(false)

  async function loadSkills() {
    loading.value = true
    try {
      skills.value = await getPrimaryResumeSkills()
    } finally {
      loading.value = false
    }
  }

  return {
    skills,
    loading,
    loadSkills
  }
}
