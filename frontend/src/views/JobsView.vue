<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Search, Star, StarFilled } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getCurrentUser } from '@/api/auth'
import { getResumes, isUsableResume } from '@/api/resume'
import { useResumeSkills } from '@/composables/useResumeSkills'
import { useMatchHistory } from '@/composables/useMatchHistory'
import { useJobTemplates } from '@/composables/useJobTemplates'
import { useRecommendation } from '@/composables/useRecommendation'
import { useUserStore } from '@/stores/user'
import { useFavoriteStore } from '@/stores/favorites'

const router = useRouter()
const route = useRoute()

const { templatesByCategory, allTemplates, loadTemplates } = useJobTemplates()
const { skills: resumeSkills, loadSkills } = useResumeSkills()
const { history, loadHistory } = useMatchHistory()

const loading = ref(false)
const currentUser = ref(null)
const activeCategory = ref('all')
const keyword = ref('')
const parsedResumes = ref([])
const historyCountLoading = ref(false)

const categoryOptions = [
  { value: 'all', label: '全部岗位' },
  { value: 'technology', label: '技术' },
  { value: 'finance', label: '财务' },
  { value: 'sales', label: '销售' }
]

const userStore = useUserStore()
const favoriteStore = useFavoriteStore()
const isLoggedIn = computed(() => userStore.isLoggedIn)

const { recommendedItems: recommendedTemplates } = useRecommendation({
  source: allTemplates,
  skills: resumeSkills,
  category: computed(() => currentUser.value?.category),
  maxResults: 4
})

const visibleTemplates = computed(() => {
  const source = activeCategory.value === 'all'
    ? allTemplates.value
    : (templatesByCategory.value[activeCategory.value] || [])

  const searchValue = keyword.value.trim().toLowerCase()
  if (!searchValue) {
    return source
  }

  return source.filter(template => {
    const text = [
      template.title,
      template.description,
      ...(template.requiredSkills || []),
      ...(template.typicalResponsibilities || [])
    ]
      .filter(Boolean)
      .join(' ')
      .toLowerCase()

    return text.includes(searchValue)
  })
})

const matchHistoryCount = computed(() => history.value.length)

function createFromTemplate(template) {
  router.push({
    path: `/jobs/${template.id}`,
    query: {
      source: 'template',
      category: template.category,
      ...(route.query.resumeId ? { resumeId: route.query.resumeId } : {})
    }
  })
}

function goToMatchHistory() {
  router.push('/jobs/history')
}

async function toggleFavorite(template) {
  if (!userStore.isLoggedIn) {
    try {
      await ElMessageBox.confirm('请先登录后才能收藏岗位', '提示', {
        confirmButtonText: '去登录',
        cancelButtonText: '稍后再说',
        type: 'info',
      })
      router.push({ path: '/login', query: { redirect: route.fullPath } })
    } catch {
      // 用户点击取消，不处理
    }
    return
  }

  template._favLoading = true
  try {
    if (favoriteStore.isFavorited(template.id)) {
      await favoriteStore.removeFavorite(template.id)
      ElMessage.success('已取消收藏')
    } else {
      await favoriteStore.addFavorite(template.id)
      ElMessage.success('收藏成功')
    }
  } catch (error) {
    ElMessage.error('操作失败，请重试')
  } finally {
    template._favLoading = false
  }
}

function goToFavorites() {
  if (!isLoggedIn.value) {
    router.push({ path: '/login', query: { redirect: '/jobs' } })
    return
  }
  router.push('/jobs/favorites')
}

function resolvePreferredResumeId() {
  const queryResumeId = route.query.resumeId
  const rawResumeId = Array.isArray(queryResumeId) ? queryResumeId[0] : queryResumeId

  if (rawResumeId) {
    const matchedResume = parsedResumes.value.find(resume => String(resume.id) === String(rawResumeId))
    if (matchedResume) {
      return matchedResume.id
    }
  }

  return parsedResumes.value[0]?.id || null
}

async function loadHistoryCount() {
  if (!isLoggedIn.value) {
    parsedResumes.value = []
    history.value = []
    historyCountLoading.value = false
    return
  }

  historyCountLoading.value = true
  try {
    const resumeResult = await getResumes({ limit: 100 })
    parsedResumes.value = (resumeResult.items || []).filter(item => isUsableResume(item))

    const preferredResumeId = resolvePreferredResumeId()
    if (!preferredResumeId) {
      history.value = []
      return
    }

    const candidateResumeIds = [
      preferredResumeId,
      ...parsedResumes.value
        .map(resume => resume.id)
        .filter(id => String(id) !== String(preferredResumeId))
    ]

    let loaded = false

    for (const resumeId of candidateResumeIds) {
      await loadHistory(resumeId)
      if (history.value.length > 0) {
        loaded = true
        break
      }
    }

    if (!loaded) {
      history.value = []
    }
  } catch (error) {
    console.error('加载匹配历史数量失败:', error)
    history.value = []
  } finally {
    historyCountLoading.value = false
  }
}

async function loadPrivateData() {
  if (!isLoggedIn.value) {
    currentUser.value = null
    parsedResumes.value = []
    history.value = []
    historyCountLoading.value = false
    return
  }

  const user = await getCurrentUser({
    silentAuthExpired: true,
    skipAuthRedirect: true,
    suppressErrorMessage: true
  }).catch(() => null)

  currentUser.value = user || userStore.userInfo || null

  if (user?.category) {
    activeCategory.value = user.category
  }

  await Promise.all([
    loadSkills().catch(() => null),
    loadHistoryCount(),
    favoriteStore.fetchFavorites().catch(() => null),
  ])
}

async function loadPage() {
  loading.value = true
  const privateDataPromise = loadPrivateData().catch(error => {
    console.error('加载岗位探索辅助数据失败:', error)
  })

  try {
    await loadTemplates()
  } finally {
    loading.value = false
  }

  await privateDataPromise
}

onMounted(() => {
  loadPage()
})
</script>

<template>
  <div class="jobs-view">
    <div class="page-header">
      <div>
        <h1>岗位探索</h1>
        <p>探索适合你的岗位方向，选择后进入匹配分析。</p>
      </div>
      <div class="header-actions">
          <el-button
            text
            class="history-entry-button"
            @click="goToFavorites"
          >
            我的收藏
            <el-tag
              v-if="favoriteStore.count > 0"
              class="history-count-badge"
              type="primary"
              size="small"
              effect="dark"
            >
              {{ favoriteStore.count }}
            </el-tag>
          </el-button>
          <el-button
            v-if="isLoggedIn"
            text
            class="history-entry-button"
            @click="goToMatchHistory"
          >
            匹配历史
            <el-tag
              v-if="!historyCountLoading && matchHistoryCount > 0"
              class="history-count-badge"
              type="primary"
              size="small"
              effect="dark"
            >
              {{ matchHistoryCount }}
            </el-tag>
          </el-button>
        <el-input
          v-model="keyword"
          placeholder="搜索岗位名称、技能或职责..."
          :prefix-icon="Search"
          style="width: 300px"
          clearable
        />
      </div>
    </div>

    <section
      v-loading="loading && visibleTemplates.length === 0"
      class="browse-section card"
    >
      <div class="section-title-row category-row">
        <div>
          <h2>浏览全部岗位</h2>
          <p>按岗位簇筛选，快速找到适合你的起点。</p>
        </div>
        <el-radio-group
          v-model="activeCategory"
          size="large"
        >
          <el-radio-button
            v-for="option in categoryOptions"
            :key="option.value"
            :label="option.value"
          >
            {{ option.label }}
          </el-radio-button>
        </el-radio-group>
      </div>

      <div class="jobs-grid">
        <article
          v-for="template in visibleTemplates"
          :key="template.id"
          class="job-card card template-card"
          @click="createFromTemplate(template)"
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
          <p
            v-if="template.company && template.description"
            class="job-description"
          >
            {{ template.description }}
          </p>
          <div class="job-tags">
            <el-tag
              v-for="skill in (template.requiredSkills || []).slice(0, 6)"
              :key="skill"
            >
              {{ skill }}
            </el-tag>
          </div>
          <ul class="responsibility-list">
            <li
              v-for="item in (template.typicalResponsibilities || []).slice(0, 3)"
              :key="item"
            >
              {{ item }}
            </li>
          </ul>
          <div class="job-footer">
            <el-icon
              class="favorite-icon"
              :class="{ 'is-favorited': favoriteStore.isFavorited(template.id) }"
              :loading="template._favLoading"
              @click.stop="toggleFavorite(template)"
            >
              <StarFilled v-if="favoriteStore.isFavorited(template.id)" />
              <Star v-else />
            </el-icon>
            <el-button
              type="primary"
              size="small"
              @click.stop="createFromTemplate(template)"
            >
              选择此岗位
            </el-button>
          </div>
        </article>

        <div
          v-if="!loading && visibleTemplates.length === 0"
          class="empty-state card"
        >
          没有找到符合条件的岗位
        </div>
      </div>
    </section>

    <section
      v-if="isLoggedIn && recommendedTemplates.length > 0"
      class="recommend-section"
    >
      <div class="recommend-header">
        <h3 class="recommend-title">
          你可能感兴趣的岗位
        </h3>
        <el-tag
          type="info"
          effect="light"
          size="small"
        >
          示例岗位
        </el-tag>
      </div>
      <p class="recommend-subtitle">
        基于简历技能与示例数据生成的参考岗位
      </p>

      <div class="recommend-list">
        <article
          v-for="template in recommendedTemplates"
          :key="template.id"
          class="recommend-item"
          @click="createFromTemplate(template)"
        >
          <div class="recommend-item-main">
            <h4 class="recommend-item-title">
              {{ template.title }}
            </h4>
            <div class="recommend-item-meta">
              <span class="recommend-item-category">{{ template.category }}</span>
              <span class="recommend-item-exp">
                {{ template.experienceRange?.minYears ?? 0 }}-{{ template.experienceRange?.maxYears ?? '不限' }}年
              </span>
            </div>
          </div>
          <el-button
            type="primary"
            size="small"
            plain
          >
            选择
          </el-button>
        </article>
      </div>
    </section>
  </div>
</template>

<style lang="scss" scoped>
.jobs-view {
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

  p {
    margin: 8px 0 0;
    color: var(--color-text-muted);
  }
}

.header-actions {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  flex-wrap: wrap;
}

.history-entry-button {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-weight: $font-weight-semibold;
}

.history-count-badge {
  margin-left: 2px;
}

.section-title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-md);
  margin-bottom: var(--space-lg);

  h2 {
    margin: 0;
  }

  p {
    margin: 8px 0 0;
    color: var(--color-text-muted);
  }
}

.browse-section {
  h2 {
    font-size: $font-size-2xl;
    font-weight: $font-weight-bold;
  }

  p {
    font-size: $font-size-sm;
  }
}

.recommend-section {
  background: $color-white;
  border-radius: $radius-lg;
  padding: var(--space-md);
  border: 1px solid var(--color-border);
}

.recommend-header {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  margin-bottom: var(--space-xs);
}

.recommend-title {
  font-size: $font-size-base;
  font-weight: $font-weight-semibold;
  color: var(--color-text);
  margin: 0;
}

.recommend-subtitle {
  font-size: $font-size-xs;
  color: var(--color-text-muted);
  margin: 0 0 var(--space-md);
}

.recommend-list {
  display: flex;
  flex-direction: column;
  gap: var(--space-xs);
}

.recommend-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-md);
  padding: var(--space-sm) var(--space-md);
  background: $color-white;
  border-radius: $radius-md;
  border: 1px solid var(--color-border);
  cursor: pointer;
  transition: all $transition-fast;

  &:hover {
    border-color: var(--color-border);
    background: rgba(0, 0, 0, 0.02);
  }
}

.recommend-item-main {
  flex: 1;
  min-width: 0;
}

.recommend-item-title {
  font-size: $font-size-sm;
  font-weight: $font-weight-medium;
  color: var(--color-text);
  margin: 0 0 2px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.recommend-item-meta {
  display: flex;
  gap: var(--space-sm);
  font-size: $font-size-xs;
  color: var(--color-text-muted);
}

.recommend-item-category {
  &::after {
    content: '·';
    margin-left: var(--space-sm);
  }
}

.jobs-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: var(--space-lg);
}

.job-card {
  display: flex;
  flex-direction: column;
  gap: var(--space-sm);
}

.template-card {
  min-height: 100%;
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
  align-items: center;
  gap: var(--space-xs);
  min-width: 0;

  h3 {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
}

.favorite-icon {
  font-size: 18px;
  cursor: pointer;
  color: var(--color-text-muted);
  transition: color 0.2s, transform 0.2s;
  flex-shrink: 0;
}

.favorite-icon:hover {
  color: var(--color-cta);
  transform: scale(1.15);
}

.favorite-icon.is-favorited {
  color: var(--color-cta);
}

.job-salary {
  font-size: $font-size-lg;
  font-weight: $font-weight-bold;
  color: var(--color-cta);
}

.job-company {
  font-size: $font-size-sm;
  color: var(--color-text-muted);
  margin: 0;
  line-height: 1.6;
}

.job-description {
  font-size: $font-size-sm;
  color: var(--color-text-muted);
  margin: 0;
  line-height: 1.6;
}

.job-tags {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-xs);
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

.responsibility-list {
  margin: 0;
  padding-left: 18px;
  color: var(--color-text-muted);
  font-size: $font-size-sm;
  line-height: 1.6;
}

.empty-state {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 180px;
  color: var(--color-text-muted);
}

@media (max-width: 768px) {
  .section-title-row,
  .page-header,
  .category-row {
    flex-direction: column;
    align-items: stretch;
  }

  .recommend-item {
    flex-wrap: wrap;
    padding: var(--space-sm);
    
    .el-button {
      margin-top: var(--space-xs);
      width: 100%;
    }
  }

  .jobs-grid {
    grid-template-columns: 1fr;
  }
}
</style>
