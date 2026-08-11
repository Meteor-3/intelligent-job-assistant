import { useRouter, useRoute } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { getSafeRedirect } from '@/utils/auth-redirect'

export function useRequireLogin() {
  const userStore = useUserStore()
  const router = useRouter()
  const route = useRoute()

  function requireLogin(action) {
    if (userStore.isLoggedIn) {
      action?.()
    } else {
      const safePath = getSafeRedirect(route.fullPath)
      router.push({ path: '/login', query: { redirect: safePath } })
    }
  }

  return {
    requireLogin
  }
}
