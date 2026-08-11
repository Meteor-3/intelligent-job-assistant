import { createPinia } from 'pinia'
import { useUserStore } from './user'
import { useAppStore } from './app'

const pinia = createPinia()

export default pinia

// 导出所有 store
export { useUserStore, useAppStore }
