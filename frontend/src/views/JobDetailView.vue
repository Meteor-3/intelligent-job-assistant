<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ArrowLeft, Timer, Collection, Location } from '@element-plus/icons-vue'
import { createJob, getJob, formatSalaryRange, getEducationLabel } from '@/api/jobs'
import { getJobProfileSummary, getSkillDemandLevel, getJobFocusDimension } from '@/utils/matchDerivation'
import { getJobTemplateById } from '@/api/jobTemplates'
import { getResumes, isUsableResume } from '@/api/resume'
import { getCurrentUser } from '@/api/auth'
import { templateToJobTarget } from '@/types/jobTarget'
import CategorySelectionModal from '@/components/common/CategorySelectionModal.vue'
import { useMatch } from '@/composables/useMatch'
import { useRequireLogin } from '@/composables/useRequireLogin'
import { useUserStore } from '@/stores/user'
import { formatShanghaiDateTime } from '@/utils/datetime'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const { requireLogin } = useRequireLogin()

const {
  matching,
  matchResult,
  executeMatch,
  loadLatestMatchResult,
  needCategorySelect,
  setNeedCategorySelect,
  clearMatchResult
} = useMatch()

const loading = ref(true)
const error = ref(null)
const job = ref(null)
const isTemplate = ref(false)
const resumes = ref([])
const resumesLoading = ref(false)
const selectedResume = ref(null)
const currentUser = ref(null)
const showCategoryModal = ref(false)
const pendingMatchAction = ref(false)

const jobId = computed(() => route.params.id)
const sourceType = computed(() => route.query.source || 'jd')
const category = computed(() => route.query.category || '')
const resumeIdFromQuery = computed(() => route.query.resumeId)

const hasParsedResumes = computed(() => resumes.value.length > 0)

const latestMatchedResume = computed(() => {
  if (!matchResult.value?.resumeId) {
    return null
  }

  return resumes.value.find(resume => String(resume.id) === String(matchResult.value.resumeId)) || null
})

const latestMatchHint = computed(() => {
  if (isTemplate.value || !matchResult.value?.id) {
    return null
  }

  const rawScore = Number(matchResult.value.matchScore)

  return {
    id: matchResult.value.id,
    score: Number.isFinite(rawScore) ? Math.round(rawScore) : null,
    resumeName: latestMatchedResume.value?.originalFilename || null,
    createdAt: formatDateTime(matchResult.value.createdAt)
  }
})

const matchButtonDisabled = computed(() => {
  if (!userStore.isLoggedIn) {
    return matching.value || loading.value
  }
  return !selectedResume.value || matching.value || loading.value
})

const advancedPathQuery = computed(() => {
  const query = {}

  if (isTemplate.value) {
    query.templateId = String(jobId.value)
  }

  if (selectedResume.value) {
    query.resumeId = String(selectedResume.value)
  }

  return query
})

const displaySalary = computed(() => {
  if (!job.value) return '面议'
  return formatSalaryRange(job.value.salaryMin, job.value.salaryMax, job.value.salaryCurrency)
})

const displayExperience = computed(() => {
  if (!job.value) return ''
  const min = job.value.experienceYearsMin
  const max = job.value.experienceYearsMax
  if (min === null && max === null) return '经验不限'
  if (max === null || max === undefined) return `${min || 0}年以上`
  return `${min || 0}-${max}年`
})

const displayEducation = computed(() => {
  if (!job.value) return ''
  return getEducationLabel(job.value.educationLevel)
})

const displayLocation = computed(() => {
  if (!job.value) return ''
  if (job.value.remoteAllowed) {
    return job.value.location ? `${job.value.location} · 可远程` : '可远程'
  }
  return job.value.location || '地点不限'
})

function formatDateTime(value) {
  if (!value) {
    return ''
  }
  const formatted = formatShanghaiDateTime(value)
  return formatted === '-' ? '' : formatted
}

function applyLatestResumeSelection(resumeId) {
  if (!resumeId) {
    return
  }

  const matchedResume = resumes.value.find(resume => String(resume.id) === String(resumeId))
  selectedResume.value = matchedResume ? matchedResume.id : null
}

function applyResumeIdFromQuery(queryResumeId) {
  if (!queryResumeId) {
    return
  }

  const rawResumeId = Array.isArray(queryResumeId) ? queryResumeId[0] : queryResumeId
  const targetId = Number(rawResumeId)

  if (!Number.isFinite(targetId)) {
    return
  }

  const matchedResume = resumes.value.find(resume => String(resume.id) === String(targetId))
  if (matchedResume) {
    selectedResume.value = matchedResume.id
  }
}

function buildTemplateJobPayload() {
  return {
    title: job.value?.title || '',
    company: job.value?.company || '示例公司',
    category: job.value?.category || category.value || null,
    requiredSkills: [...(job.value?.requiredSkills || [])],
    preferredSkills: [...(job.value?.preferredSkills || [])],
    experienceYearsMin: job.value?.experienceYearsMin ?? null,
    experienceYearsMax: job.value?.experienceYearsMax ?? null,
    educationLevel: job.value?.educationLevel || 'any',
    educationMajor: [],
    salaryMin: job.value?.salaryMin ?? null,
    salaryMax: job.value?.salaryMax ?? null,
    salaryCurrency: job.value?.salaryCurrency || 'CNY',
    location: job.value?.location || '',
    remoteAllowed: job.value?.remoteAllowed || false,
    description: job.value?.description || ''
  }
}

async function loadJob() {
  loading.value = true
  error.value = null
  job.value = null

  try {
    const id = jobId.value
    const source = sourceType.value

    if (source === 'template') {
      isTemplate.value = true
      const cat = category.value
      if (!cat) {
        throw new Error('缺少岗位分类参数')
      }
      const template = await getJobTemplateById(cat, id)
      const adapted = templateToJobTarget(template)

      job.value = {
        id,
        title: adapted.title,
        company: template.company || '示例公司',
        category: adapted.category,
        requiredSkills: adapted.requiredSkills,
        preferredSkills: adapted.preferredSkills,
        experienceYearsMin: adapted.minExperienceYears,
        experienceYearsMax: adapted.maxExperienceYears,
        educationLevel: adapted.educationLevel,
        salaryMin: template.salaryMin ?? null,
        salaryMax: template.salaryMax ?? null,
        salaryCurrency: 'CNY',
        location: template.location || '',
        remoteAllowed: false,
        description: adapted.description,
        responsibilities: adapted.responsibilities,
        sourceType: 'template'
      }
      return
    }

    isTemplate.value = false

    if (!userStore.isLoggedIn) {
      error.value = '登录后查看完整岗位信息'
      return
    }

    const jd = await getJob(id)
    job.value = {
      ...jd,
      sourceType: 'jd'
    }
  } catch (err) {
    console.error('加载岗位详情失败:', err)
    error.value = err.message || '加载失败'
    ElMessage.error('加载岗位详情失败')
  } finally {
    loading.value = false
  }
}

async function loadResumes() {
  resumesLoading.value = true
  try {
    const result = await getResumes({ limit: 100 })
    resumes.value = result.items?.filter(item => isUsableResume(item)) || []
  } catch (err) {
    console.error('加载简历列表失败:', err)
    resumes.value = []
    ElMessage.error('加载简历列表失败')
  } finally {
    resumesLoading.value = false
  }
}

async function loadCurrentUserProfile() {
  try {
    currentUser.value = await getCurrentUser({ skipAuthRedirect: true })
  } catch (err) {
    console.error('加载用户信息失败:', err)
    currentUser.value = null
  }
}

async function loadLatestMatchHintData() {
  clearMatchResult()

  if (!job.value || isTemplate.value || !userStore.isLoggedIn) {
    return
  }

  const latest = await loadLatestMatchResult(jobId.value)
  applyLatestResumeSelection(latest?.resumeId)
}

async function loadViewData() {
  selectedResume.value = null
  await loadJob()
   applyResumeIdFromQuery(resumeIdFromQuery.value)
  await loadLatestMatchHintData()
}

function goBack() {
  router.push('/jobs')
}

async function goToAdvancedPath() {
  await router.push({
    path: '/job-match',
    query: advancedPathQuery.value
  })
}

async function navigateToMatchResult(result, resumeId) {
  await router.push({
    path: `/jobs/${jobId.value}/match`,
    query: {
      matchId: String(result.id),
      resumeId: String(resumeId)
    }
  })
}

async function runMatchFlow() {
  try {
    const resumeId = selectedResume.value
    const targetJobId = isTemplate.value
      ? (await createJob(buildTemplateJobPayload())).id
      : jobId.value

    const result = await executeMatch(targetJobId, resumeId)

    if (!result?.id) {
      throw new Error('匹配结果缺少标识')
    }

    ElMessage.success('匹配分析完成')
    await router.push({
      path: `/jobs/${targetJobId}/match`,
      query: {
        matchId: String(result.id),
        resumeId: String(resumeId)
      }
    })
  } catch (err) {
    console.error('执行岗位匹配失败:', err)
    ElMessage.error(err.message || '匹配失败')
  }
}

function handleMatchClick() {
  requireLogin(() => startMatch())
}

async function startMatch() {
  if (!selectedResume.value) {
    ElMessage.warning('请选择要匹配的简历')
    return
  }

  if (!currentUser.value?.category) {
    pendingMatchAction.value = true
    setNeedCategorySelect(true)
    showCategoryModal.value = true
    return
  }

  await runMatchFlow()
}

async function handleCategorySelected(selectedCategory) {
  currentUser.value = {
    ...(currentUser.value || {}),
    category: selectedCategory
  }
  showCategoryModal.value = false
  setNeedCategorySelect(false)

  if (pendingMatchAction.value) {
    pendingMatchAction.value = false
    await runMatchFlow()
  }
}

function handleCategoryModalClose() {
  pendingMatchAction.value = false
  showCategoryModal.value = false
  setNeedCategorySelect(false)
}

onMounted(async () => {
  if (userStore.isLoggedIn) {
    await Promise.allSettled([
      loadCurrentUserProfile(),
      loadResumes()
    ])
  }

  await loadViewData()
})

watch(
  () => [route.params.id, route.query.source, route.query.category],
  async () => {
    await loadViewData()
  }
)
</script>

<template>
  <div
    v-loading="loading"
    class="job-detail-view"
  >
    <div
      v-if="error && !loading"
      class="error-state empty-state-panel"
    >
      <p>{{ error }}</p>
      <div class="error-actions">
        <el-button
          v-if="!userStore.isLoggedIn"
          type="primary"
          @click="requireLogin"
        >
          登录
        </el-button>
        <el-button @click="goBack">
          返回岗位探索
        </el-button>
      </div>
    </div>

    <div
      v-else-if="!job && !loading"
      class="empty-state empty-state-panel"
    >
      <p>未找到岗位信息</p>
      <el-button @click="goBack">
        返回岗位探索
      </el-button>
    </div>

    <template v-else-if="job">
      <div class="page-container">
        <div class="detail-header">
          <el-button
            text
            @click="goBack"
          >
            <el-icon><ArrowLeft /></el-icon>
            返回
          </el-button>
        </div>

        <div class="opportunity-banner">
          <div class="banner-tags">
            <el-tag
              type="warning"
              size="small"
              effect="light"
              class="focus-tag"
            >
              {{ getJobFocusDimension(job) }}
            </el-tag>
            <el-tag
              type="info"
              size="small"
              effect="light"
            >
              {{ getSkillDemandLevel(job) }}
            </el-tag>
            <el-tag
              v-if="isTemplate"
              type="info"
              size="small"
              class="template-tag"
            >
              示例岗位
            </el-tag>
          </div>
          <h1 class="hero-title">
            {{ job.title }}
          </h1>
          <div class="metrics-strip">
            <span>{{ displaySalary }}</span>
            <span>{{ job.company }}</span>
            <span>{{ displayLocation }}</span>
            <span>{{ displayExperience || '经验不限' }}</span>
            <span>{{ displayEducation || '不限' }}</span>
          </div>
          <p class="hero-profile">
            {{ getJobProfileSummary(job) }}
          </p>
        </div>

        <div
          v-if="job.requiredSkills?.length"
          class="detail-section"
        >
          <h2 class="section-title">
            必需技能
            <span class="section-count">· {{ job.requiredSkills.length }} 项</span>
          </h2>
          <div class="skill-tags skill-tags--required">
            <el-tag
              v-for="skill in job.requiredSkills"
              :key="skill"
              type="primary"
              size="small"
              effect="light"
            >
              {{ skill }}
            </el-tag>
          </div>
        </div>

        <div
          v-if="job.description || job.responsibilities?.length"
          class="detail-section"
        >
          <h2 class="section-title">
            岗位描述
          </h2>
          <p
            v-if="job.description"
            class="desc-text"
          >
            {{ job.description }}
          </p>
          <ul
            v-if="job.responsibilities?.length"
            class="desc-list"
          >
            <li
              v-for="item in job.responsibilities"
              :key="item"
            >
              {{ item }}
            </li>
          </ul>
        </div>

        <div
          v-if="job.preferredSkills?.length"
          class="detail-section preferred-section"
        >
          <h2 class="section-title section-title--sub">
            优先技能
          </h2>
          <div class="skill-tags skill-tags--preferred">
            <el-tag
              v-for="skill in job.preferredSkills"
              :key="skill"
              type="info"
              size="small"
              effect="plain"
            >
              {{ skill }}
            </el-tag>
          </div>
        </div>
      </div>

      <div class="sticky-cta-bar">
        <div class="cta-bar-inner page-container">
          <div class="match-history-info">
            <template v-if="latestMatchHint">
              <span
                v-if="latestMatchHint.score !== null"
                class="match-score"
              >{{ latestMatchHint.score }} 分</span>
              <span class="match-hint-text">历史匹配</span>
              <span
                v-if="latestMatchHint.resumeName"
                class="match-hint-detail"
              >{{ latestMatchHint.resumeName }}</span>
              <span v-if="latestMatchHint.createdAt"> · {{ latestMatchHint.createdAt }}</span>
            </template>
            <template v-else>
              <span class="match-hint-text">选择简历，开始匹配</span>
            </template>
          </div>

          <div class="cta-row">
            <div class="resume-selector">
              <el-select
                v-if="userStore.isLoggedIn"
                v-model="selectedResume"
                placeholder="选择已解析的简历"
                class="resume-select"
                :loading="resumesLoading"
                :disabled="!hasParsedResumes"
              >
                <el-option
                  v-for="resume in resumes"
                  :key="resume.id"
                  :label="resume.originalFilename"
                  :value="resume.id"
                >
                  <span>{{ resume.originalFilename }}</span>
                  <span class="resume-option-extra">
                    {{ resume.parsedData?.name || '未命名' }}
                  </span>
                </el-option>
              </el-select>
              <el-select
                v-else
                disabled
                placeholder="登录后选择简历"
                class="resume-select"
              />
            </div>

            <div class="action-buttons">
              <el-button
                type="primary"
                size="large"
                :loading="matching"
                :disabled="matchButtonDisabled"
                class="match-cta"
                @click="handleMatchClick"
              >
                开始匹配
              </el-button>
              <el-button
                v-if="userStore.isLoggedIn"
                text
                type="primary"
                class="advanced-link"
                @click="goToAdvancedPath"
              >
                自定义岗位高级路径
              </el-button>
            </div>
          </div>

          <div class="hints-row">
            <div
              v-if="userStore.isLoggedIn && (!currentUser?.category || needCategorySelect)"
              class="hint category-hint"
            >
              开始匹配前需要先设置职业方向，首次点击按钮时会弹出选择框。
            </div>

            <p
              v-if="userStore.isLoggedIn && !hasParsedResumes"
              class="hint resume-empty-hint"
            >
              暂无已解析简历，请先完成简历上传与解析后再开始匹配。
            </p>

            <p
              v-else-if="isTemplate"
              class="hint template-match-hint"
            >
              当前为模板岗位，开始匹配时会先生成一份可追踪的目标岗位，再进入匹配结果页。
            </p>

            <p
              v-if="!userStore.isLoggedIn"
              class="hint guest-hint"
            >
              登录后选择简历并开始匹配分析。
            </p>
          </div>
        </div>
      </div>
    </template>

    <CategorySelectionModal
      v-model:visible="showCategoryModal"
      :current-category="currentUser?.category || null"
      @category-selected="handleCategorySelected"
      @close="handleCategoryModalClose"
    />
  </div>
</template>

<style lang="scss" scoped>
.job-detail-view {
  min-height: 100vh;
  background: var(--color-bg, #f8fafc);
  padding-bottom: $space-2xl;
}

.page-container {
  margin: 0 auto;
  padding: 0 $space-lg;
}

.detail-header {
  display: flex;
  align-items: center;
  padding: $space-lg 0;
}

// === Banner ===
.banner-tags {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: $space-xs;
  margin-bottom: $space-sm;
}

.hero-title {
  font-size: $font-size-3xl;
  font-weight: $font-weight-bold;
  margin: 0 0 $space-sm;
  color: var(--color-text);
  line-height: 1.2;
}

.hero-profile {
  margin: $space-md 0 0;
  font-size: $font-size-sm;
  color: var(--color-text-muted);
  line-height: 1.6;
}

// === Content Sections ===
.section-title {
  font-size: $font-size-xl;
  font-weight: $font-weight-semibold;
  margin: 0 0 $space-md;
  color: var(--color-text);

  .section-count {
    font-size: $font-size-sm;
    font-weight: $font-weight-normal;
    color: var(--color-text-muted);
  }

  &--sub {
    font-size: $font-size-lg;
    color: var(--color-text-muted);
  }
}

.skill-tags {
  display: flex;
  flex-wrap: wrap;
  gap: $space-xs;

  &--required {
    :deep(.el-tag) {
      background: rgba(37, 99, 235, 0.08);
      border-color: rgba(37, 99, 235, 0.15);
      color: #2563eb;
      font-size: $font-size-sm;
      padding: 4px 10px;
    }
  }

  &--preferred {
    :deep(.el-tag) {
      font-size: $font-size-sm;
      padding: 4px 10px;
    }
  }
}

.desc-text {
  margin: 0 0 $space-md;
  line-height: 1.8;
  color: var(--color-text);
  font-size: $font-size-base;
}

.desc-list {
  margin: 0;
  padding-left: $space-lg;
  color: var(--color-text);
  line-height: 1.8;
  font-size: $font-size-base;

  li {
    margin-bottom: $space-xs;
  }
}

.preferred-section {
  opacity: 0.85;
}

// === Sticky CTA Bar ===
.cta-bar-inner {
  display: flex;
  flex-direction: column;
  gap: $space-md;
}

.match-history-info {
  display: flex;
  align-items: baseline;
  gap: $space-xs;
  flex-wrap: wrap;

  .match-score {
    color: #f97316;
    font-size: $font-size-xl;
    font-weight: $font-weight-semibold;
  }

  .match-hint-text {
    font-size: $font-size-sm;
    color: var(--color-text-muted);
  }

  .match-hint-detail {
    font-size: $font-size-sm;
    color: var(--color-text-muted);
  }
}

.cta-row {
  display: flex;
  align-items: center;
  gap: $space-md;
  flex-wrap: wrap;
}

.resume-selector {
  flex: 1 1 280px;
  min-width: 200px;
}

.resume-select {
  width: 100%;
}

.action-buttons {
  display: flex;
  align-items: center;
  gap: $space-sm;
  flex-shrink: 0;
}

.match-cta {
  font-size: $font-size-base;
  font-weight: $font-weight-semibold;
  background: #f97316;
  border-color: #f97316;

  &:hover {
    background: #ea580c;
    border-color: #ea580c;
  }
}

.advanced-link {
  font-size: $font-size-sm;
}

.hints-row {
  display: flex;
  flex-direction: column;
  gap: $space-sm;
}

.hint {
  border-radius: $radius-md;
  padding: $space-sm $space-md;
  font-size: $font-size-sm;
  line-height: 1.6;
  margin: 0;
}

.category-hint {
  background: rgba(249, 115, 22, 0.08);
  border: 1px solid rgba(249, 115, 22, 0.12);
  color: #c2410c;
}

.template-match-hint,
.resume-empty-hint,
.guest-hint {
  background: rgba(15, 23, 42, 0.04);
  border: 1px solid rgba(15, 23, 42, 0.08);
  color: var(--color-text-muted);
}

.error-actions {
  display: flex;
  gap: $space-sm;
}

.resume-option-extra {
  margin-left: 8px;
  color: var(--color-text-muted);
  font-size: 12px;
}

.error-state,
.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: $space-md;
  min-height: 260px;
  text-align: center;
  max-width: 480px;
  margin: $space-2xl auto 0;

  p {
    color: var(--color-text-muted);
    margin: 0;
  }
}

// === Responsive ===
@media (max-width: 768px) {
  .page-container {
    padding: 0 $space-md;
  }

  .opportunity-banner {
    .metrics-strip {
      gap: $space-xs;

      > * + *::before {
        margin: 0 $space-xs;
      }
    }

    .hero-profile {
      margin-top: $space-sm;
    }
  }

  .hero-title {
    font-size: $font-size-2xl;
  }

  .sticky-cta-bar {
    .cta-bar-inner {
      gap: $space-sm;
    }
  }

  .cta-row {
    flex-direction: column;
    align-items: stretch;
    gap: $space-sm;
  }

  .resume-selector {
    width: 100%;
    flex: 1 1 auto;
    min-width: auto;
  }

  .action-buttons {
    width: 100%;
    justify-content: stretch;
  }

  .match-cta {
    flex: 1;
  }

  .hints-row {
    gap: $space-xs;
  }

  .hint {
    padding: $space-sm;
  }
}
</style>
