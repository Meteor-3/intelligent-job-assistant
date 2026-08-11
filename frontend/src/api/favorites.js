// Favorites API
// 收藏岗位 API 封装

import request from '@/utils/request'

/**
 * 收藏岗位
 * @param {string} templateId - 岗位模板ID
 * @returns {Promise<Object>}
 */
export function addFavorite(templateId) {
  return request.post('/favorites', { template_id: templateId })
}

/**
 * 取消收藏
 * @param {string} templateId - 岗位模板ID
 * @returns {Promise<Object>}
 */
export function removeFavorite(templateId) {
  return request.delete(`/favorites/${templateId}`)
}

/**
 * 获取收藏列表
 * @returns {Promise<{items: Array, total: number}>}
 */
export function getFavorites() {
  return request.get('/favorites')
}
