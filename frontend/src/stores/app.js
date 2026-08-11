// App Store
// 应用全局状态管理 - Pinia

import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

export const useAppStore = defineStore('app', () => {
  // 状态
  const sidebarCollapsed = ref(false)
  const isMobile = ref(false)
  const theme = ref('light')

  // 计算属性
  const sidebarWidth = computed(() => sidebarCollapsed.value ? 64 : 200)

  /**
   * 切换侧边栏折叠状态
   */
  function toggleSidebar() {
    sidebarCollapsed.value = !sidebarCollapsed.value
  }

  /**
   * 设置侧边栏折叠状态
   * @param {boolean} collapsed
   */
  function setSidebarCollapsed(collapsed) {
    sidebarCollapsed.value = collapsed
  }

  /**
   * 设置移动端状态
   * @param {boolean} mobile
   */
  function setMobile(mobile) {
    isMobile.value = mobile
  }

  /**
   * 切换主题
   */
  function toggleTheme() {
    theme.value = theme.value === 'light' ? 'dark' : 'light'
  }

  return {
    // 状态
    sidebarCollapsed,
    isMobile,
    theme,
    // 计算属性
    sidebarWidth,
    // 方法
    toggleSidebar,
    setSidebarCollapsed,
    setMobile,
    toggleTheme
  }
})
