import { createApp } from 'vue'
import { createPinia } from 'pinia'
import ElementPlus from 'element-plus'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import 'element-plus/dist/index.css'
import App from './App.vue'
import router from './router'
import { useUserStore } from '@/stores/user'
import './styles/index.scss'

// Element Plus 主题覆盖 - 遵循设计系统规范
const elementPlusConfig = {
  locale: zhCn,
  // 颜色主题配置
  colors: {
    primary: '#2563EB',
    success: '#10B981',
    warning: '#F97316',
    danger: '#EF4444',
    info: '#3B82F6'
  }
}

const app = createApp(App)
const pinia = createPinia()

app.use(pinia)
app.use(router)
app.use(ElementPlus, elementPlusConfig)

const userStore = useUserStore(pinia)
userStore.init().finally(() => {
  app.mount('#app')
})
