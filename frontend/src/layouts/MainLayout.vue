<script setup>
import { computed } from 'vue'
import { useAppStore } from '@/stores'
import AppHeader from '@/components/layout/AppHeader.vue'
import AppSidebar from '@/components/layout/AppSidebar.vue'

const appStore = useAppStore()

const sidebarWidth = computed(() => 
  appStore.sidebarCollapsed ? 'var(--sidebar-collapsed-width)' : 'var(--sidebar-width)'
)

const mainStyle = computed(() => ({
  marginLeft: appStore.isMobile ? '0' : sidebarWidth.value,
  transition: 'margin-left 0.3s ease'
}))
</script>

<template>
  <el-container class="main-layout">
    <!-- 侧边栏 -->
    <AppSidebar />
    
    <!-- 主内容区 -->
    <el-container
      class="main-container"
      :style="mainStyle"
    >
      <AppHeader />
      
      <el-main class="main-content">
        <div class="content-wrapper">
          <slot />
        </div>
      </el-main>
  
    </el-container>
    
    <!-- 移动端遮罩层 -->
    <div 
      v-if="appStore.isMobile && !appStore.sidebarCollapsed"
      class="sidebar-overlay"
      @click="appStore.toggleSidebar"
    />
  </el-container>
</template>

<style lang="scss" scoped>
.main-layout {
  min-height: 100vh;
  background: var(--color-background);
}

.main-container {
  flex-direction: column;
  min-height: 100vh;
  margin-left: var(--sidebar-width);
  transition: margin-left 0.3s ease;
  
  @media (max-width: $breakpoint-lg) {
    margin-left: 0;
  }
}

.main-content {
  flex: 1;
  padding: var(--space-lg);
  background: var(--color-background);
  min-height: calc(100vh - var(--header-height));
  overflow-y: visible;
  
  @media (max-width: $breakpoint-md) {
    padding: var(--space-md);
  }
}

.content-wrapper {
  max-width: 1400px;
  margin: 0 auto;
}

.sidebar-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  backdrop-filter: blur(4px);
  z-index: $z-modal-backdrop;
  cursor: pointer;
}
</style>
