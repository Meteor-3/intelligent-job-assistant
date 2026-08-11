<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Expand,
  Fold,
  ArrowDown,
  User,
  SwitchButton
} from '@element-plus/icons-vue'
import { useAppStore, useUserStore } from '@/stores'
import { getSafeRedirect } from '@/utils/auth-redirect'

const route = useRoute()
const router = useRouter()
const appStore = useAppStore()
const userStore = useUserStore()

const pageTitle = computed(() => route.meta.title || '首页')
const userDisplayName = computed(() => {
  return userStore.userInfo?.fullName || userStore.username || '求职者'
})

const userAvatar = computed(() => {
  const seed = encodeURIComponent(userStore.username || userStore.userInfo?.email || 'user')
  return `https://api.dicebear.com/7.x/avataaars/svg?seed=${seed}`
})

// 用户下拉菜单
const handleCommand = (command) => {
  if (command === 'profile') {
    router.push('/profile')
  } else if (command === 'logout') {
    userStore.logout()
    router.push('/login')
  }
}

const handleLogin = () => {
  const safeRedirect = getSafeRedirect(route.fullPath)
  router.push({ path: '/login', query: { redirect: safeRedirect } })
}

const handleRegister = () => {
  router.push('/register')
}
</script>

<template>
  <el-header class="app-header">
    <div class="header-left">
      <!-- 移动端菜单按钮 -->
      <el-button 
        v-if="appStore.isMobile"
        class="menu-btn"
        :icon="appStore.sidebarCollapsed ? Expand : Fold"
        @click="appStore.toggleSidebar"
      />
      
      <!-- 页面标题 -->
      <h1 class="page-title">
        {{ pageTitle }}
      </h1>
    </div>
    
    <div class="header-right">
      <!-- 已登录态：用户头像下拉 -->
      <template v-if="userStore.isLoggedIn">
        <el-dropdown
          class="user-dropdown"
          @command="handleCommand"
        >
          <div class="user-info">
            <el-avatar
              :size="36"
              :src="userAvatar"
              class="user-avatar"
            />
            <span class="user-name">{{ userDisplayName }}</span>
            <el-icon><ArrowDown /></el-icon>
          </div>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="profile">
                <el-icon><User /></el-icon>
                个人中心
              </el-dropdown-item>
              <el-dropdown-item
                divided
                command="logout"
              >
                <el-icon><SwitchButton /></el-icon>
                退出登录
              </el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </template>

      <!-- 游客态：登录/注册按钮 -->
      <template v-else>
        <el-button
          class="auth-btn"
          @click="handleLogin"
        >
          登录
        </el-button>
        <el-button
          class="auth-btn auth-btn--primary"
          type="primary"
          @click="handleRegister"
        >
          注册
        </el-button>
      </template>
    </div>
  </el-header>
</template>

<style lang="scss" scoped>
.app-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  height: var(--header-height);
  padding: 0 var(--space-lg);
  background: rgba(255, 255, 255, 0.8);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border-bottom: 1px solid rgba(255, 255, 255, 0.2);
  box-shadow: var(--shadow-sm);
  position: sticky;
  top: 0;
  z-index: $z-sticky;
  
  @media (max-width: $breakpoint-md) {
    padding: 0 var(--space-md);
  }
}

.header-left {
  display: flex;
  align-items: center;
  gap: var(--space-md);
}

.menu-btn {
  @media (min-width: $breakpoint-lg) {
    display: none;
  }
}

.page-title {
  font-size: $font-size-xl;
  font-weight: $font-weight-semibold;
  color: var(--color-text);
  white-space: nowrap;
  
  @media (max-width: $breakpoint-sm) {
    display: none;
  }
}

.header-right {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
}

.user-dropdown {
  cursor: pointer;
}

.user-info {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  padding: var(--space-xs) var(--space-sm);
  border-radius: $radius-md;
  transition: background $transition-fast;
  
  &:hover {
    background: rgba(0, 0, 0, 0.04);
  }
}

.user-avatar {
  border: 2px solid var(--color-border);
}

.user-name {
  font-weight: $font-weight-medium;
  color: var(--color-text);

  @media (max-width: $breakpoint-sm) {
    display: none;
  }
}

.auth-btn {
  font-weight: $font-weight-medium;
}

.auth-btn--primary {
  box-shadow: 0 2px 8px rgba(var(--color-primary-rgb), 0.25);
}
</style>
