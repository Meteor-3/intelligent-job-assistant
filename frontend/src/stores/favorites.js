// Favorites Store
// 收藏岗位状态管理 - Pinia

import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { addFavorite as addFavoriteApi, removeFavorite as removeFavoriteApi, getFavorites as getFavoritesApi } from '@/api/favorites'
import { useUserStore } from '@/stores/user'

export const useFavoriteStore = defineStore('favorites', () => {
  const favoriteSet = ref(new Set())
  const loading = ref(false)

  const count = computed(() => favoriteSet.value.size)

  /**
   * 判断是否已收藏
   * @param {string} templateId
   * @returns {boolean}
   */
  function isFavorited(templateId) {
    return favoriteSet.value.has(templateId)
  }

  /**
   * 获取收藏列表（登录后调用）
   */
  async function fetchFavorites() {
    const userStore = useUserStore()
    if (!userStore.isLoggedIn) {
      favoriteSet.value = new Set()
      return
    }

    loading.value = true
    try {
      const data = await getFavoritesApi()
      favoriteSet.value = new Set((data.items || []).map(item => item.template_id))
    } catch (error) {
      console.error('加载收藏列表失败:', error)
    } finally {
      loading.value = false
    }
  }

  /**
   * 添加收藏
   * @param {string} templateId
   */
  async function addFavorite(templateId) {
    const data = await addFavoriteApi(templateId)
    favoriteSet.value = new Set([...favoriteSet.value, templateId])
    return data
  }

  /**
   * 取消收藏
   * @param {string} templateId
   */
  async function removeFavorite(templateId) {
    await removeFavoriteApi(templateId)
    const newSet = new Set(favoriteSet.value)
    newSet.delete(templateId)
    favoriteSet.value = newSet
    return { template_id: templateId }
  }

  return {
    favoriteSet,
    loading,
    count,
    isFavorited,
    fetchFavorites,
    addFavorite,
    removeFavorite,
  }
})
