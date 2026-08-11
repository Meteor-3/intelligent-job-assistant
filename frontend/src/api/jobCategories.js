// Job Categories API
// 岗位簇接口封装

import request from '@/utils/request'

/**
 * 获取岗位簇列表
 * @returns {Promise<{categories: Array<{
 *   id: string,
 *   name: string,
 *   description: string,
 *   subcategories: string[]
 * }>}>}
 */
export function getJobCategories() {
  return request.get('/job-categories')
}

/**
 * 根据岗位ID获取对应的题库分类
 * @param {string} categoryId - 岗位ID ('technology' | 'finance' | 'sales')
 * @returns {Promise<string[]>} 题库分类列表
 */
export async function getQuestionCategoriesByJobCategory(categoryId) {
  if (!categoryId) return []
  
  const response = await getJobCategories()
  const category = response.categories.find(c => c.id === categoryId)
  return category?.subcategories || []
}
