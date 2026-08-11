<script setup>
import { computed } from 'vue'
import { RouterView, useRoute, useRouter } from 'vue-router'
import MainLayout from '@/layouts/MainLayout.vue'

const route = useRoute()
const router = useRouter()
const useMainLayout = computed(() => route.meta.noLayout !== true)
const cachedViewNames = computed(() => {
  return router
    .getRoutes()
    .filter(routeRecord => routeRecord.meta.keepAlive && routeRecord.meta.cacheName)
    .map(routeRecord => routeRecord.meta.cacheName)
})
</script>

<template>
  <MainLayout v-if="useMainLayout">
    <RouterView v-slot="{ Component }">
      <KeepAlive
        :include="cachedViewNames"
        :max="3"
      >
        <component :is="Component" />
      </KeepAlive>
    </RouterView>
  </MainLayout>
  <RouterView v-else />
</template>

<style lang="scss">
// 全局样式已在 styles/index.scss 中定义
</style>
