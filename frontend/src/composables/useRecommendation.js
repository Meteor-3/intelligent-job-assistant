import { computed, unref } from 'vue'

/**
 * Lightweight client-side recommendation helper.
 *
 * ROLE: This composable provides simple, client-side recommendation logic for
 * presenting example/template job data to users. It is NOT the JD matching algorithm.
 *
 * BOUNDARY: The actual job description (JD) matching algorithm, resume parsing,
 * and competency scoring are handled by the backend matching service. This composable
 * serves only as a convenient client-side wrapper for filtering and sorting template
 * data based on basic signals (skills, category) for UI presentation purposes.
 *
 * @param {Object} options
 * @param {Array} options.source - Array of job template objects
 * @param {Array} options.skills - User's resume skills (optional)
 * @param {String} options.category - User's target category (optional)
 * @param {Number} options.maxResults - Max items to return (default: 4)
 */
export function useRecommendation({ source, skills, category, maxResults = 4 }) {
  const recommendedItems = computed(() => {
    const sourceValue = unref(source)
    const skillsValue = unref(skills)
    const categoryValue = category ? unref(category) : category

    if (!sourceValue || sourceValue.length === 0) {
      return []
    }

    if (skillsValue && skillsValue.length > 0) {
      const userSkillsLower = skillsValue.map(s => s.toLowerCase())

      const scored = sourceValue.map(item => {
        let score = 0
        for (const skill of (item.requiredSkills || [])) {
          if (userSkillsLower.includes(skill.toLowerCase())) {
            score += 1
          }
        }
        return {
          item,
          score,
          isCategoryMatch: categoryValue === item.category ? 1 : 0
        }
      })

      scored.sort((a, b) => {
        if (b.score !== a.score) {
          return b.score - a.score
        }
        return b.isCategoryMatch - a.isCategoryMatch
      })

      if (scored.some(s => s.score > 0)) {
        return scored.map(s => s.item).slice(0, maxResults)
      }
    }

    if (!categoryValue) {
      return sourceValue.slice(0, maxResults)
    }

    const categoryItems = sourceValue.filter(item => item.category === categoryValue)
    return categoryItems.slice(0, maxResults)
  })

  return {
    recommendedItems
  }
}
