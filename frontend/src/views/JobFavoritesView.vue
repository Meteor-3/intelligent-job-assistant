<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { StarFilled, ArrowLeft } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { useJobTemplates } from '@/composables/useJobTemplates'
import { useFavoriteStore } from '@/stores/favorites'

const router = useRouter()
const favoriteStore = useFavoriteStore()
const { allTemplates, loadTemplates } = useJobTemplates()

const loading = ref(true)

const favoriteJobs = computed(() => {
  return allTemplates.value.filter(t => favoriteStore.isFavorited(t.id))
})

function goToJobDetail(template) {
  router.push({
    path: `/jobs/${template.id}`,
    query: { source: 'template', category: template.category }
  })
}

async function handleRemoveFavorite(template) {
  template._favLoading = true
  try {
    await favoriteStore.removeFavorite(template.id)
    ElMessage.success('已取消收藏')
  } catch {
    ElMessage.error('取消收藏失败')
  } finally {
    template._favLoading = false
  }
}

function goBack() {
  router.push('/jobs')
}

onMounted(async () => {
  loading.value = true
  await Promise.all([
    loadTemplates(),
    favoriteStore.fetchFavorites(),
  ])
  loading.value = false
})
</script>

<template>
  <div class="favorites-view">
    <div class="page-header">
      <div class="page-header-left">
        <el-button text @click="goBack">
          <template #icon><ArrowLeft /></template>
          返回岗位探索
        </el-button>
        <h1>我的收藏</h1>
      </div>
      <el-tag v-if="favoriteJobs.length > 0" type="warning" effect="light">
        共 {{ favoriteJobs.length }} 个岗位
      </el-tag>
    </div>

    <div v-loading="loading" class="jobs-grid">
      <article
        v-for="template in favoriteJobs"
        :key="template.id"
        class="job-card card template-card"
        @click="goToJobDetail(template)"
      >
        <div class="job-header">
          <div class="job-title-block">
            <h3>{{ template.title }}</h3>
            <el-tag
              v-if="template.isRealistic"
              type="success"
              size="small"
              effect="light"
            >
              真实职位
            </el-tag>
          </div>
          <span class="job-salary">
            {{ template.experienceRange?.minYears ?? 0 }}-{{ template.experienceRange?.maxYears ?? '不限' }}年
          </span>
        </div>
        <p class="job-company">
          {{ template.company || template.description }}
        </p>
        <div class="job-footer">
          <span class="job-location">{{ template.location || template.category }}</span>
          <el-button
            type="danger"
            size="small"
            plain
            :loading="template._favLoading"
            @click.stop="handleRemoveFavorite(template)"
          >
            取消收藏
          </el-button>
        </div>
      </article>

      <div
        v-if="!loading && favoriteJobs.length === 0"
        class="empty-state card"
      >
        <div class="empty-content">
          <el-icon class="empty-icon" :size="48"><StarFilled /></el-icon>
          <p>还没有收藏的岗位</p>
          <el-button type="primary" @click="goBack">去发现岗位</el-button>
        </div>
      </div>
    </div>
  </div>
</template>

<style lang="scss" scoped>
@use '@/styles/variables' as *;

.favorites-view {
  display: flex;
  flex-direction: column;
  gap: var(--space-xl);
}

.page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: var(--space-md);

  h1 {
    font-size: $font-size-2xl;
    font-weight: $font-weight-bold;
    margin: 0;
  }
}

.page-header-left {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
}

.jobs-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: var(--space-lg);
}

.job-card {
  cursor: pointer;
  transition: all $transition-normal;

  &:hover {
    box-shadow: $shadow-lg;
    transform: translateY(-2px);
  }
}

.job-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-sm);

  h3 {
    font-size: $font-size-lg;
    font-weight: $font-weight-semibold;
  }
}

.job-title-block {
  display: flex;
  flex-direction: column;
  gap: var(--space-xs);
}

.job-salary {
  font-size: $font-size-lg;
  font-weight: $font-weight-bold;
  color: var(--color-cta);
  white-space: nowrap;
}

.job-company {
  font-size: $font-size-sm;
  color: var(--color-text-muted);
  margin: 0;
  line-height: 1.6;
}

.job-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: auto;
  padding-top: var(--space-sm);
  border-top: 1px solid var(--color-border);
}

.job-location {
  font-size: $font-size-sm;
  color: var(--color-text-muted);
}

.empty-state {
  grid-column: 1 / -1;
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 240px;
}

.empty-content {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--space-sm);
  color: var(--color-text-muted);
}

.empty-icon {
  color: var(--color-border);
}
</style>
