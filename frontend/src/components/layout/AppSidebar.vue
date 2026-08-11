<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  TrendCharts,
  HomeFilled,
  Document,
  Briefcase,
  ChatDotRound,
  User,
  Expand,
  Fold
} from '@element-plus/icons-vue'
import { useAppStore } from '@/stores'

const route = useRoute()
const router = useRouter()
const appStore = useAppStore()

// 菜单项配置
const menuItems = [
  {
    index: '/',
    title: '首页',
    icon: HomeFilled
  },
  {
    index: '/resume',
    title: '简历管理',
    icon: Document
  },
  {
    index: '/jobs',
    title: '岗位探索',
    icon: Briefcase
  },
  {
    index: '/interview',
    title: '面试准备',
    icon: ChatDotRound
  },
  {
    index: '/profile',
    title: '个人中心',
    icon: User
  }
]

const activeIndex = computed(() => {
  // 岗位相关的主路径（/jobs、/jobs/history、/jobs/:id、/jobs/:id/match）
  // 与保留的高级路径（/job-match、/job-match/:id）在导航语义上都归属“岗位探索”。
  // 因此统一高亮 /jobs，避免新旧路径并存时出现高亮漂移。
  if (route.path.startsWith('/jobs') || route.path.startsWith('/job-match')) {
    return '/jobs'
  }

  return route.path
})

const handleSelect = (index) => {
  router.push(index)
  if (appStore.isMobile) {
    appStore.toggleSidebar()
  }
}

const sidebarStyle = computed(() => ({
  width: appStore.sidebarCollapsed ? 'var(--sidebar-collapsed-width)' : 'var(--sidebar-width)',
  transform: appStore.isMobile && appStore.sidebarCollapsed ? 'translateX(-100%)' : 'translateX(0)'
}))
</script>

<template>
  <aside
    class="app-sidebar"
    :style="sidebarStyle"
  >
    <!-- Logo 区域 -->
    <div class="sidebar-header">
      <div class="logo">
        <div class="logo-icon">
          <el-icon :size="28">
            <TrendCharts />
          </el-icon>
        </div>
        <transition name="fade">
          <span
            v-if="!appStore.sidebarCollapsed"
            class="logo-text"
          >
            智能求职
          </span>
        </transition>
      </div>
    </div>
    
    <!-- 导航菜单 -->
    <el-scrollbar class="sidebar-menu-wrapper">
      <el-menu
        :default-active="activeIndex"
        :collapse="appStore.sidebarCollapsed && !appStore.isMobile"
        :collapse-transition="false"
        class="sidebar-menu"
        @select="handleSelect"
      >
        <el-menu-item
          v-for="item in menuItems"
          :key="item.index"
          :index="item.index"
          class="menu-item"
        >
          <el-icon><component :is="item.icon" /></el-icon>
          <template #title>
            {{ item.title }}
          </template>
        </el-menu-item>
      </el-menu>
    </el-scrollbar>
    
    <!-- 底部折叠按钮 -->
    <div
      v-if="!appStore.isMobile"
      class="sidebar-footer"
    >
      <el-button
        class="collapse-btn"
        :icon="appStore.sidebarCollapsed ? Expand : Fold"
        @click="appStore.toggleSidebar"
      />
    </div>
  </aside>
</template>

<style lang="scss" scoped>
.app-sidebar {
  position: fixed;
  top: 0;
  left: 0;
  height: 100vh;
  background: rgba(255, 255, 255, 0.9);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border-right: 1px solid rgba(255, 255, 255, 0.2);
  box-shadow: var(--shadow-md);
  z-index: $z-fixed;
  display: flex;
  flex-direction: column;
  transition: all 0.3s ease;
  
  @media (max-width: $breakpoint-lg) {
    width: var(--sidebar-width);
    transform: translateX(-100%);
  }
}

.sidebar-header {
  height: var(--header-height);
  display: flex;
  align-items: center;
  padding: 0 var(--space-md);
  border-bottom: 1px solid rgba(255, 255, 255, 0.2);
}

.logo {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  overflow: hidden;
}

.logo-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  background: linear-gradient(135deg, var(--color-primary), var(--color-secondary));
  border-radius: $radius-lg;
  color: white;
  flex-shrink: 0;
}

.logo-text {
  font-size: $font-size-lg;
  font-weight: $font-weight-bold;
  color: var(--color-text);
  white-space: nowrap;
}

.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.3s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}

.sidebar-menu-wrapper {
  flex: 1;
  padding: var(--space-md) 0;
}

.sidebar-menu {
  border-right: none !important;
  background: transparent !important;
  
  :deep(.el-menu-item) {
    height: 48px;
    line-height: 48px;
    margin: 4px var(--space-sm);
    border-radius: $radius-md;
    transition: all $transition-normal;
    
    &:hover {
      background: rgba(var(--color-primary), 0.08) !important;
    }
    
    &.is-active {
      background: linear-gradient(135deg, var(--color-primary), var(--color-secondary)) !important;
      color: white !important;
      
      .el-icon {
        color: white !important;
      }
    }
    
    .el-icon {
      font-size: 20px;
      color: var(--color-text-muted);
      transition: color $transition-normal;
    }
  }
  
  &.el-menu--collapse {
    :deep(.el-menu-item) {
      margin: 4px;
      justify-content: center;
    }
  }
}

.sidebar-footer {
  padding: var(--space-md);
  border-top: 1px solid rgba(255, 255, 255, 0.2);
}

.collapse-btn {
  width: 100%;
  background: transparent;
  border: 1px solid var(--color-border);
  color: var(--color-text-muted);
  transition: all $transition-normal;
  
  &:hover {
    background: rgba(var(--color-primary), 0.05);
    border-color: var(--color-primary);
    color: var(--color-primary);
  }
}
</style>
