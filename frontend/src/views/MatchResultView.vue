<script setup>
/**
 * MatchResultView.vue - 匹配结果页
 *
 * 功能：
 * - 展示岗位匹配分析结果
 * - 支持通过 matchId 加载已有结果或通过 resumeId 执行新匹配
 * - 支持在结果页切换简历并重新匹配
 * - 展示总分、雷达图、技能/经验/学历详细分析与润色建议
 */

import { ref, computed, onMounted, watch, defineAsyncComponent } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  ChartBarIcon,
  SparklesIcon
} from '@heroicons/vue/24/outline'
import {
  getJob,
  getMatchResult,
  normalizeMatchResult,
  convertToRadarData,
  getMatchScoreLevel,
  formatSkillsList,
  getEducationLabel
} from '@/api/jobs'
import {
  getMatchDiagnosisSummary,
  getStrongestDimension,
  getWeakestDimension,
  getGapDescription,
  getPrimaryAction,
  getMissingSkillsHint
} from '@/utils/matchDerivation'
import { getResumes, isUsableResume } from '@/api/resume'
import { useMatch } from '@/composables/useMatch'
import ChartLoadingState from '@/components/common/ChartLoadingState.vue'
import ChartErrorState from '@/components/common/ChartErrorState.vue'

const SkillRadar = defineAsyncComponent({
  loader: () => import('@/components/common/SkillRadar.vue'),
  delay: 200,
  timeout: 15000,
  loadingComponent: ChartLoadingState,
  errorComponent: ChartErrorState
})

const route = useRoute()
const router = useRouter()

function getSingleValue(value) {
  return Array.isArray(value) ? value[0] : value
}

function parseNumericId(value) {
  const rawValue = getSingleValue(value)
  const numericValue = Number(rawValue)
  return Number.isFinite(numericValue) && numericValue > 0 ? numericValue : null
}

function formatResumeLabel(resume) {
  if (!resume) {
    return ''
  }

  return resume.originalFilename || resume.title || `简历 #${resume.id}`
}

const jobId = computed(() => getSingleValue(route.params.id))
const currentMatchId = computed(() => parseNumericId(route.query.matchId))
const queryResumeId = computed(() => parseNumericId(route.query.resumeId))

const job = ref(null)
const resumes = ref([])
const selectedResumeId = ref(null)
const jobLoading = ref(false)
const resumesLoading = ref(false)
const matchLoading = ref(false)
const jobError = ref(null)
const resumesError = ref(null)
const matchError = ref(null)
const skipNextRouteReload = ref(false)

const {
  matching,
  matchResult,
  executeMatch,
  clearMatchResult
} = useMatch()

const hasMatchResult = computed(() => {
  return matchResult.value && matchResult.value.matchScore !== undefined
})

const hasParsedResumes = computed(() => resumes.value.length > 0)

const selectedResumeOption = computed(() => {
  return resumes.value.find(resume => String(resume.id) === String(selectedResumeId.value)) || null
})

const displayedResumeOption = computed(() => {
  return resumes.value.find(resume => String(resume.id) === String(matchResult.value?.resumeId)) || null
})

const activeResumeId = computed(() => {
  return parseNumericId(selectedResumeOption.value?.id)
    || parseNumericId(matchResult.value?.resumeId)
    || queryResumeId.value
})

const effectiveCategory = computed(() => {
  return job.value?.category || 'technology'
})

const radarData = computed(() => {
  return convertToRadarData(matchResult.value, effectiveCategory.value)
})

const scoreLevel = computed(() => {
  if (!matchResult.value) return null
  return getMatchScoreLevel(matchResult.value.matchScore)
})

const showResultLoading = computed(() => {
  return Boolean(
    matchLoading.value
    || matching.value
    || (resumesLoading.value && !hasMatchResult.value && !hasParsedResumes.value)
  )
})

const loadingMessage = computed(() => {
  if (jobLoading.value) {
    return '加载岗位信息...'
  }

  if (resumesLoading.value && !hasMatchResult.value && !hasParsedResumes.value) {
    return '加载简历列表...'
  }

  if (matchLoading.value) {
    return '加载匹配结果...'
  }

  if (matching.value) {
    return '正在执行匹配分析...'
  }

  return '加载中...'
})

const canSubmitMatch = computed(() => {
  return Boolean(jobId.value && selectedResumeOption.value && !matchLoading.value && !matching.value)
})

const canStartInterview = computed(() => {
  return Boolean(jobId.value && matchResult.value?.id && activeResumeId.value)
})

const needsRematch = computed(() => {
  const currentSelectedResumeId = parseNumericId(selectedResumeId.value)
  const currentResultResumeId = parseNumericId(matchResult.value?.resumeId)

  return Boolean(
    hasMatchResult.value
    && currentSelectedResumeId
    && currentResultResumeId
    && currentSelectedResumeId !== currentResultResumeId
  )
})

const matchActionLabel = computed(() => {
  if (matching.value) {
    return '正在匹配...'
  }

  if (needsRematch.value) {
    return '用所选简历重新匹配'
  }

  return hasMatchResult.value ? '重新匹配' : '开始匹配'
})

const resultResumeName = computed(() => {
  return formatResumeLabel(displayedResumeOption.value) || (activeResumeId.value ? `简历 #${activeResumeId.value}` : '当前简历')
})

const resumeSelectionHint = computed(() => {
  if (needsRematch.value) {
    return `当前展示结果来自 ${resultResumeName.value}，点击按钮可切换到 ${formatResumeLabel(selectedResumeOption.value)} 重新匹配。`
  }

  if (hasMatchResult.value) {
    return `当前结果基于 ${resultResumeName.value} 生成，可切换到其他已解析简历重新匹配。`
  }

  if (selectedResumeOption.value) {
    return `已选择 ${formatResumeLabel(selectedResumeOption.value)}，可以开始匹配。`
  }

  return '请选择一份已解析简历后开始匹配。'
})

const resumeEditPath = computed(() => {
  if (!activeResumeId.value) {
    return ''
  }

  let path = `/resume/${activeResumeId.value}/edit`

  if (jobId.value && currentMatchId.value) {
    path += `?jobId=${jobId.value}&matchId=${currentMatchId.value}`
  }

  return path
})

const suggestionCategoryLabels = {
  skill_suggestions: '技能建议',
  experience_suggestions: '经验建议',
  education_suggestions: '学历建议',
  overall_suggestions: '综合建议'
}

const normalizedSuggestionGroups = computed(() => {
  const suggestions = matchResult.value?.suggestions

  if (!suggestions) {
    return []
  }

  if (Array.isArray(suggestions)) {
    const items = suggestions.filter(item => typeof item === 'string' && item.trim())
    return items.length
      ? [{ key: 'overall_suggestions', label: suggestionCategoryLabels.overall_suggestions, items }]
      : []
  }

  if (typeof suggestions === 'object') {
    return Object.entries(suggestions)
      .filter(([, items]) => Array.isArray(items) && items.some(item => typeof item === 'string' && item.trim()))
      .map(([key, items]) => ({
        key,
        label: suggestionCategoryLabels[key] || key,
        items: items.filter(item => typeof item === 'string' && item.trim())
      }))
  }

  return []
})

const hasVisibleSuggestions = computed(() => normalizedSuggestionGroups.value.length > 0)

const suggestionEmptyState = computed(() => {
  const score = Number(matchResult.value?.matchScore ?? 0)

  if (score >= 80) {
    return {
      title: '当前匹配表现较好，暂无明显润色建议',
      description: '你可以继续查看技能、经验和学历匹配明细，确认是否还有想进一步强化的表达。'
    }
  }

  if (score >= 60) {
    return {
      title: '当前暂无明确润色建议',
      description: '建议结合技能匹配、经验要求和学历匹配结果，继续优化重点表达。'
    }
  }

  return {
    title: '当前匹配度偏低，系统暂未生成具体润色建议',
    description: '建议优先查看技能缺口、经验要求与学历匹配情况，针对短板补充相关内容。'
  }
})

const diagnosisSummary = computed(() => {
  return getMatchDiagnosisSummary(matchResult.value)
})

const strongestDimension = computed(() => {
  return getStrongestDimension(matchResult.value)
})

const weakestDimension = computed(() => {
  return getWeakestDimension(matchResult.value)
})

const primaryAction = computed(() => {
  return getPrimaryAction(matchResult.value)
})

const gapDescription = computed(() => {
  return job.value && matchResult.value
    ? getGapDescription(matchResult.value, job.value)
    : ''
})

const missingSkillsHint = computed(() => {
  return getMissingSkillsHint(matchResult.value)
})

function syncSelectedResume(resumeId) {
  const targetResumeId = parseNumericId(resumeId)

  if (!targetResumeId) {
    return
  }

  const matchedResume = resumes.value.find(resume => String(resume.id) === String(targetResumeId))
  selectedResumeId.value = matchedResume ? matchedResume.id : targetResumeId
}

async function loadJob() {
  if (!jobId.value) {
    jobError.value = '岗位 ID 无效'
    return
  }

  jobLoading.value = true
  jobError.value = null

  try {
    job.value = await getJob(jobId.value)
  } catch (error) {
    jobError.value = '加载岗位信息失败'
    ElMessage.error('加载岗位信息失败')
    console.error(error)
  } finally {
    jobLoading.value = false
  }
}

async function loadResumes() {
  resumesLoading.value = true
  resumesError.value = null

  try {
    const result = await getResumes({ limit: 100 })
    resumes.value = result.items?.filter(item => isUsableResume(item)) || []

    if (selectedResumeId.value) {
      syncSelectedResume(selectedResumeId.value)
    } else if (queryResumeId.value) {
      syncSelectedResume(queryResumeId.value)
    } else if (matchResult.value?.resumeId) {
      syncSelectedResume(matchResult.value.resumeId)
    }
  } catch (error) {
    resumes.value = []
    resumesError.value = '加载简历列表失败，请稍后重试'
    ElMessage.error('加载简历列表失败')
    console.error(error)
  } finally {
    resumesLoading.value = false
  }
}

async function loadExistingMatchResult(targetMatchId) {
  if (!targetMatchId) {
    matchError.value = '匹配结果链接无效'
    return
  }

  matchLoading.value = true
  matchError.value = null
  clearMatchResult()

  try {
    const result = await getMatchResult(targetMatchId)
    matchResult.value = normalizeMatchResult(result)

    if (result?.resumeId) {
      syncSelectedResume(result.resumeId)
    }
  } catch (error) {
    matchError.value = '加载匹配结果失败，请检查链接是否有效'
    console.error(error)
  } finally {
    matchLoading.value = false
  }
}

async function syncRouteWithMatchResult(resultId, resumeId) {
  skipNextRouteReload.value = true

  await router.replace({
    path: `/jobs/${jobId.value}/match`,
    query: {
      matchId: String(resultId),
      resumeId: String(resumeId)
    }
  })
}

async function submitMatch(targetResumeId = selectedResumeId.value) {
  if (!jobId.value) {
    matchError.value = '岗位 ID 无效'
    return null
  }

  const matchedResume = resumes.value.find(resume => String(resume.id) === String(targetResumeId))

  if (!matchedResume) {
    matchError.value = '请选择一份已解析简历后再开始匹配'
    return null
  }

  matchError.value = null

  try {
    const result = await executeMatch(jobId.value, matchedResume.id)

    if (!result?.id) {
      throw new Error('匹配结果缺少标识')
    }

    selectedResumeId.value = matchedResume.id
    await syncRouteWithMatchResult(result.id, matchedResume.id)
    return result
  } catch (error) {
    matchError.value = '匹配执行失败，请稍后重试'
    console.error(error)
    return null
  }
}

async function resolveMatchContext() {
  matchError.value = null

  if (currentMatchId.value) {
    await loadExistingMatchResult(currentMatchId.value)
    return
  }

  if (queryResumeId.value) {
    selectedResumeId.value = queryResumeId.value
    await submitMatch(queryResumeId.value)
    return
  }

  clearMatchResult()
  selectedResumeId.value = null
}

async function initializeView() {
  clearMatchResult()
  matchError.value = null
  selectedResumeId.value = null

  await Promise.all([loadJob(), loadResumes()])

  if (!jobError.value) {
    await resolveMatchContext()
  }
}

function handleResumeSelectionChange(value) {
  selectedResumeId.value = parseNumericId(value)
  matchError.value = null
}

async function retryMatchAction() {
  if (currentMatchId.value) {
    await loadExistingMatchResult(currentMatchId.value)
    return
  }

  if (selectedResumeId.value) {
    await submitMatch(selectedResumeId.value)
  }
}

function startInterviewFromMatch() {
  if (!jobId.value || !matchResult.value?.id || !activeResumeId.value) {
    ElMessage.warning('当前匹配结果缺少必要上下文，请重新执行匹配后再开始模拟面试')
    return
  }

  router.push({
    path: '/interview',
    query: {
      jobId: String(jobId.value),
      matchId: String(matchResult.value.id),
      resumeId: String(activeResumeId.value),
      jobCategory: effectiveCategory.value
    }
  })
}

function goToJobDetail() {
  router.push(`/jobs/${jobId.value}`)
}

function goToMatchHistory() {
  router.push('/jobs/history')
}

onMounted(async () => {
  await initializeView()
})

watch(
  () => [route.params.id, route.query.matchId, route.query.resumeId],
  async ([newJobId, newMatchId, newResumeId], [oldJobId, oldMatchId, oldResumeId]) => {
    if (skipNextRouteReload.value) {
      skipNextRouteReload.value = false
      return
    }

    if (newJobId !== oldJobId) {
      await initializeView()
      return
    }

    if (newMatchId !== oldMatchId || newResumeId !== oldResumeId) {
      await resolveMatchContext()
    }
  }
)
</script>

<template>
  <div class="match-result-view">
    <!-- Result Summary Banner -->
    <div class="result-summary-banner">
      <div class="banner-header">
        <div class="banner-title">
          <h1>{{ job?.title || '匹配结果' }}</h1>
          <p
            v-if="job?.company"
            class="subtitle"
          >
            {{ job.company }}
          </p>
          <p
            v-if="hasMatchResult"
            class="resume-name"
          >
            基于 {{ resultResumeName }}
          </p>
        </div>
        <div class="banner-actions">
          <el-button
            text
            size="small"
            @click="goToJobDetail"
          >
            返回岗位详情
          </el-button>
        </div>
      </div>

      <div
        v-if="hasMatchResult"
        class="banner-body"
      >
        <div class="score-section">
          <div class="score-number">
            {{ Math.round(matchResult.matchScore) }}
          </div>
          <div
            class="score-badge"
            :style="{ backgroundColor: scoreLevel?.color + '20', color: scoreLevel?.color }"
          >
            {{ scoreLevel?.text }}
          </div>
          <p class="diagnosis-summary">
            {{ diagnosisSummary }}
          </p>
        </div>
        <div class="banner-cta">
          <template v-if="primaryAction.primary === 'startInterview'">
            <el-button
              type="primary"
              size="large"
              :disabled="!canStartInterview"
              @click="startInterviewFromMatch"
            >
              {{ primaryAction.primaryLabel }}
            </el-button>
          </template>
          <template v-else>
            <router-link :to="resumeEditPath">
              <el-button
                type="primary"
                size="large"
                :disabled="!resumeEditPath"
              >
                {{ primaryAction.primaryLabel }}
              </el-button>
            </router-link>
            <el-button
              v-if="primaryAction.secondary === 'startInterview'"
              size="large"
              :disabled="!canStartInterview"
              @click="startInterviewFromMatch"
            >
              {{ primaryAction.secondaryLabel }}
            </el-button>
          </template>
        </div>
      </div>
    </div>

    <!-- Resume Selector Bar -->
    <div
      v-if="!jobLoading && !jobError"
      class="resume-selector-bar"
    >
      <div class="resume-selector-bar__left">
        <span class="selector-label">匹配简历</span>
        <el-select
          :model-value="selectedResumeId"
          class="resume-select"
          placeholder="选择已解析的简历"
          filterable
          clearable
          :loading="resumesLoading"
          :disabled="resumesLoading || !hasParsedResumes"
          @update:model-value="handleResumeSelectionChange"
        >
          <el-option
            v-for="resume in resumes"
            :key="resume.id"
            :label="formatResumeLabel(resume)"
            :value="resume.id"
          />
        </el-select>
      </div>
      <div class="resume-selector-bar__right">
        <el-button
          type="primary"
          :disabled="!canSubmitMatch"
          @click="submitMatch()"
        >
          {{ matchActionLabel }}
        </el-button>
      </div>

      <p class="selector-hint">
        {{ resumeSelectionHint }}
      </p>

      <div
        v-if="resumesError"
        class="inline-feedback error"
      >
        <span>{{ resumesError }}</span>
        <el-button
          link
          @click="loadResumes"
        >
          重试加载简历
        </el-button>
      </div>

      <div
        v-else-if="matchError && hasMatchResult"
        class="inline-feedback warning"
      >
        <span>{{ matchError }}</span>
        <el-button
          link
          :disabled="!canSubmitMatch"
          @click="submitMatch()"
        >
          再试一次
        </el-button>
      </div>
    </div>

    <!-- Job Loading -->
    <div
      v-if="jobLoading"
      class="empty-state-panel loading-state"
    >
      <div class="loading-spinner" />
      <p>{{ loadingMessage }}</p>
    </div>

    <!-- Job Error -->
    <div
      v-else-if="jobError"
      class="empty-state-panel error-state"
    >
      <p>{{ jobError }}</p>
      <div class="actions">
        <el-button
          type="primary"
          @click="loadJob"
        >
          重试
        </el-button>
        <el-button @click="goToJobDetail">
          返回岗位详情
        </el-button>
      </div>
    </div>

    <!-- Main Content -->
    <template v-else>
      <!-- Result Loading -->
      <div
        v-if="showResultLoading"
        class="empty-state-panel loading-state"
      >
        <div class="loading-spinner" />
        <p>{{ loadingMessage }}</p>
      </div>

      <!-- Match Error -->
      <div
        v-else-if="matchError && !hasMatchResult"
        class="empty-state-panel error-state"
      >
        <p>{{ matchError }}</p>
        <div class="actions">
          <el-button
            v-if="currentMatchId"
            type="primary"
            @click="loadExistingMatchResult(currentMatchId)"
          >
            重新加载结果
          </el-button>
          <el-button
            v-if="canSubmitMatch"
            :type="currentMatchId ? 'default' : 'primary'"
            @click="retryMatchAction"
          >
            {{ currentMatchId ? '改用当前简历重新匹配' : '重试匹配' }}
          </el-button>
          <el-button
            v-if="resumesError"
            @click="loadResumes"
          >
            重试加载简历
          </el-button>
          <el-button @click="goToMatchHistory">
            查看匹配历史
          </el-button>
        </div>
      </div>

      <!-- Resume Error -->
      <div
        v-else-if="resumesError && !hasMatchResult && !hasParsedResumes"
        class="empty-state-panel error-state"
      >
        <p>{{ resumesError }}</p>
        <div class="actions">
          <el-button
            type="primary"
            @click="loadResumes"
          >
            重试加载简历
          </el-button>
          <el-button @click="goToJobDetail">
            返回岗位详情
          </el-button>
        </div>
      </div>

      <!-- Has Match Result -->
      <template v-else-if="hasMatchResult">
        <div class="layout-with-sidebar">
          <div class="layout-main diagnosis-main">
            <!-- Skills Diagnosis -->
            <div
              class="diagnosis-section"
              :class="{
                'diagnosis-section--strong': strongestDimension?.dimension === 'skills',
                'diagnosis-section--weak': weakestDimension?.dimension === 'skills',
                'diagnosis-section--neutral': !strongestDimension || (strongestDimension?.dimension !== 'skills' && weakestDimension?.dimension !== 'skills')
              }"
              :data-score-lt-70="matchResult.skillsScore < 70 ? '' : undefined"
            >
              <div class="diagnosis-section__header">
                <h4>
                  <span v-if="strongestDimension?.dimension === 'skills'">✓ </span>
                  <span v-else-if="weakestDimension?.dimension === 'skills'">⚡ </span>
                  技能匹配
                </h4>
                <span class="diagnosis-score">{{ Math.round(matchResult.skillsScore) }}分</span>
              </div>
              <el-progress
                :percentage="matchResult.skillsScore"
                :color="getMatchScoreLevel(matchResult.skillsScore).color"
                :show-text="false"
              />
              <div class="item-details">
                <div class="detail-row success">
                  <span>匹配的必需技能:</span>
                  <span>{{ formatSkillsList(matchResult.matchedRequiredSkills) }}</span>
                </div>
                <div
                  v-if="matchResult.missingRequiredSkills?.length"
                  class="detail-row danger"
                >
                  <span>缺失的必需技能:</span>
                  <span>{{ formatSkillsList(matchResult.missingRequiredSkills) }}</span>
                </div>
                <div
                  v-if="matchResult.matchedPreferredSkills?.length"
                  class="detail-row info"
                >
                  <span>匹配的优先技能:</span>
                  <span>{{ formatSkillsList(matchResult.matchedPreferredSkills) }}</span>
                </div>
                <div
                  v-if="weakestDimension?.dimension === 'skills' && gapDescription"
                  class="detail-row hint"
                >
                  <span>{{ gapDescription }}</span>
                </div>
                <div
                  v-if="missingSkillsHint"
                  class="detail-row hint"
                >
                  <span>{{ missingSkillsHint }}</span>
                </div>
              </div>
            </div>

            <!-- Experience Diagnosis -->
            <div
              class="diagnosis-section"
              :class="{
                'diagnosis-section--strong': strongestDimension?.dimension === 'experience',
                'diagnosis-section--weak': weakestDimension?.dimension === 'experience',
                'diagnosis-section--neutral': !strongestDimension || (strongestDimension?.dimension !== 'experience' && weakestDimension?.dimension !== 'experience')
              }"
              :data-score-lt-70="matchResult.experienceScore < 70 ? '' : undefined"
            >
              <div class="diagnosis-section__header">
                <h4>
                  <span v-if="strongestDimension?.dimension === 'experience'">✓ </span>
                  <span v-else-if="weakestDimension?.dimension === 'experience'">⚡ </span>
                  经验匹配
                </h4>
                <span class="diagnosis-score">{{ Math.round(matchResult.experienceScore) }}分</span>
              </div>
              <el-progress
                :percentage="matchResult.experienceScore"
                :color="getMatchScoreLevel(matchResult.experienceScore).color"
                :show-text="false"
              />
              <div class="item-details">
                <div class="detail-row">
                  <span>候选人经验:</span>
                  <span>{{ matchResult.candidateExperienceYears || 0 }}年</span>
                </div>
                <div class="detail-row">
                  <span>匹配状态:</span>
                  <el-tag
                    size="small"
                    :type="matchResult.experienceMatchStatus === 'match' ? 'success' : 'warning'"
                  >
                    {{ matchResult.experienceMatchStatus === 'match' ? '符合要求' : '需关注' }}
                  </el-tag>
                </div>
                <div
                  v-if="weakestDimension?.dimension === 'experience' && gapDescription"
                  class="detail-row hint"
                >
                  <span>{{ gapDescription }}</span>
                </div>
              </div>
            </div>

            <!-- Education Diagnosis -->
            <div
              class="diagnosis-section"
              :class="{
                'diagnosis-section--strong': strongestDimension?.dimension === 'education',
                'diagnosis-section--weak': weakestDimension?.dimension === 'education',
                'diagnosis-section--neutral': !strongestDimension || (strongestDimension?.dimension !== 'education' && weakestDimension?.dimension !== 'education')
              }"
              :data-score-lt-70="matchResult.educationScore < 70 ? '' : undefined"
            >
              <div class="diagnosis-section__header">
                <h4>
                  <span v-if="strongestDimension?.dimension === 'education'">✓ </span>
                  <span v-else-if="weakestDimension?.dimension === 'education'">⚡ </span>
                  学历匹配
                </h4>
                <span class="diagnosis-score">{{ Math.round(matchResult.educationScore) }}分</span>
              </div>
              <el-progress
                :percentage="matchResult.educationScore"
                :color="getMatchScoreLevel(matchResult.educationScore).color"
                :show-text="false"
              />
              <div class="item-details">
                <div class="detail-row">
                  <span>候选人学历:</span>
                  <span>{{ getEducationLabel(matchResult.candidateEducationLevel) }}</span>
                </div>
                <div class="detail-row">
                  <span>匹配状态:</span>
                  <el-tag
                    size="small"
                    :type="matchResult.educationMatchStatus === 'match' ? 'success' : 'warning'"
                  >
                    {{ matchResult.educationMatchStatus === 'match' ? '符合要求' : '需关注' }}
                  </el-tag>
                </div>
                <div
                  v-if="weakestDimension?.dimension === 'education' && gapDescription"
                  class="detail-row hint"
                >
                  <span>{{ gapDescription }}</span>
                </div>
              </div>
            </div>
          </div>

          <div class="layout-sidebar">
            <div class="emphasis-panel evidence-panel">
              <SkillRadar
                :skills="radarData"
                :category="effectiveCategory"
                title="匹配度分析"
                :show-legend="false"
                :size="{ width: '100%', height: '280px' }"
              />
              <div class="dimension-progress-list">
                <div class="progress-item">
                  <span class="progress-label">技能</span>
                  <el-progress
                    :percentage="matchResult.skillsScore"
                    :color="getMatchScoreLevel(matchResult.skillsScore).color"
                    :show-text="false"
                    :stroke-width="8"
                  />
                  <span class="progress-value">{{ Math.round(matchResult.skillsScore) }}</span>
                </div>
                <div class="progress-item">
                  <span class="progress-label">经验</span>
                  <el-progress
                    :percentage="matchResult.experienceScore"
                    :color="getMatchScoreLevel(matchResult.experienceScore).color"
                    :show-text="false"
                    :stroke-width="8"
                  />
                  <span class="progress-value">{{ Math.round(matchResult.experienceScore) }}</span>
                </div>
                <div class="progress-item">
                  <span class="progress-label">学历</span>
                  <el-progress
                    :percentage="matchResult.educationScore"
                    :color="getMatchScoreLevel(matchResult.educationScore).color"
                    :show-text="false"
                    :stroke-width="8"
                  />
                  <span class="progress-value">{{ Math.round(matchResult.educationScore) }}</span>
                </div>
              </div>
              <div class="dimension-annotations">
                <div
                  v-if="strongestDimension"
                  class="annotation annotation--strong"
                >
                  <span class="annotation-icon">✓</span>
                  <span>最强：{{ strongestDimension.label }} {{ Math.round(strongestDimension.score) }}分</span>
                </div>
                <div
                  v-if="weakestDimension"
                  class="annotation annotation--weak"
                >
                  <span class="annotation-icon">⚡</span>
                  <span>最弱：{{ weakestDimension.label }} {{ Math.round(weakestDimension.score) }}分</span>
                </div>
                <div
                  v-else
                  class="annotation annotation--neutral"
                >
                  各项维度较为均衡，无明显短板
                </div>
              </div>
              <div class="current-conclusion">
                <p>{{ diagnosisSummary }}</p>
              </div>
            </div>
          </div>
        </div>

        <!-- Suggestions Area -->
        <div
          v-if="matchResult && (hasVisibleSuggestions || suggestionEmptyState)"
          class="suggestions-area detail-section"
        >
          <h3>
            <SparklesIcon class="icon-sm" />
            润色建议
          </h3>

          <div class="suggestions-content">
            <template v-if="hasVisibleSuggestions">
              <div
                v-for="group in normalizedSuggestionGroups"
                :key="group.key"
                class="suggestion-category"
              >
                <h4>{{ group.label }}</h4>
                <ul>
                  <li
                    v-for="(item, idx) in group.items"
                    :key="idx"
                  >
                    {{ item }}
                  </li>
                </ul>
              </div>
            </template>
            <div
              v-else
              class="suggestions-empty-state"
            >
              <p class="empty-title">
                {{ suggestionEmptyState.title }}
              </p>
              <p class="empty-description">
                {{ suggestionEmptyState.description }}
              </p>
            </div>
          </div>

          <div class="suggestions-footer">
            <div class="suggestions-footer__left">
              <el-button
                text
                size="small"
                @click="goToMatchHistory"
              >
                查看匹配历史
              </el-button>
            </div>
            <div
              v-if="resumeEditPath"
              class="suggestions-footer__right"
            >
              <router-link
                :to="resumeEditPath"
                class="resume-edit-link"
              >
                {{ hasMatchResult ? '优化简历' : '去补简历' }}
              </router-link>
            </div>
          </div>
        </div>
      </template>

      <!-- No Resumes -->
      <div
        v-else-if="!hasParsedResumes"
        class="empty-state-panel empty-state"
      >
        <p class="empty-title">
          暂无可用于匹配的已解析简历
        </p>
        <p class="hint">
          请先上传并解析简历，再返回此页开始匹配；已有结果仍可通过匹配历史查看。
        </p>
        <div class="actions">
          <el-button @click="goToJobDetail">
            返回岗位详情
          </el-button>
          <el-button
            type="primary"
            @click="goToMatchHistory"
          >
            查看匹配历史
          </el-button>
        </div>
      </div>

      <!-- No Selection -->
      <div
        v-else
        class="empty-state-panel empty-state"
      >
        <p class="empty-title">
          请选择简历开始匹配
        </p>
        <p class="hint">
          选择一份已解析简历后，点击上方"开始匹配"即可生成完整分析结果。
        </p>
        <div class="actions">
          <el-button @click="goToJobDetail">
            返回岗位详情
          </el-button>
          <el-button
            type="primary"
            @click="goToMatchHistory"
          >
            查看匹配历史
          </el-button>
        </div>
      </div>
    </template>
  </div>
</template>

<style lang="scss" scoped>
.match-result-view {
  display: flex;
  flex-direction: column;
  gap: $space-lg;
  padding: $space-lg;
}

.result-summary-banner {
  .banner-header {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: $space-lg;
    margin-bottom: $space-lg;

    h1 {
      font-size: $font-size-3xl;
      font-weight: $font-weight-bold;
      color: var(--color-text);
      margin: 0;
    }

    .subtitle {
      color: var(--color-text-muted);
      margin: 4px 0 0;
      font-size: $font-size-sm;
    }

    .resume-name {
      color: var(--color-primary);
      margin: 4px 0 0;
      font-size: $font-size-sm;
      font-weight: $font-weight-medium;
    }

    .banner-actions {
      display: flex;
      gap: $space-sm;
      flex-shrink: 0;
    }
  }

  .banner-body {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: $space-xl;
    flex-wrap: wrap;

    .score-section {
      display: flex;
      align-items: center;
      gap: $space-md;
      flex-wrap: wrap;

      .score-number {
        font-size: $font-size-4xl;
        font-weight: $font-weight-bold;
        color: var(--color-primary);
        line-height: 1;
      }

      .score-badge {
        padding: 4px 12px;
        border-radius: 20px;
        font-size: $font-size-xs;
        font-weight: $font-weight-semibold;
      }

      .diagnosis-summary {
        margin: 0;
        font-size: $font-size-sm;
        color: var(--color-text-muted);
        line-height: 1.5;
        max-width: 400px;
      }
    }

    .banner-cta {
      display: flex;
      align-items: center;
      gap: $space-sm;
      flex-shrink: 0;
    }
  }
}

.resume-selector-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: $space-sm;
  padding: $space-sm $space-md;
  background: rgba(0, 0, 0, 0.02);
  border-radius: $radius-md;

  .resume-selector-bar__left {
    display: flex;
    align-items: center;
    gap: $space-sm;
    flex: 1 1 auto;
  }

  .resume-selector-bar__right {
    flex-shrink: 0;
  }

  .selector-label {
    font-size: $font-size-xs;
    font-weight: $font-weight-semibold;
    color: var(--color-primary);
    letter-spacing: 0.04em;
    white-space: nowrap;
  }

  .resume-select {
    flex: 1 1 240px;
    min-width: 200px;
  }

  .selector-hint {
    width: 100%;
    margin: 0;
    font-size: $font-size-sm;
    line-height: 1.6;
    color: var(--color-text-muted);
  }
}

.inline-feedback {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: $space-sm;
  padding: 10px 12px;
  border-radius: 8px;
  font-size: $font-size-sm;
  width: 100%;

  &.error {
    background: rgba(239, 68, 68, 0.08);
    color: #B91C1C;
  }

  &.warning {
    background: rgba(245, 158, 11, 0.12);
    color: #B45309;
  }
}

.empty-state-panel {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: $space-md;
  min-height: 260px;

  &.loading-state {
    text-align: center;

    .loading-spinner {
      width: 40px;
      height: 40px;
      border: 3px solid var(--color-border);
      border-top-color: var(--color-primary);
      border-radius: 50%;
      animation: spin 1s linear infinite;
    }

    p {
      color: var(--color-text-muted);
      margin: 0;
    }
  }
}

@keyframes spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

.empty-state,
.error-state {
  text-align: center;
  padding: $space-2xl;

  .empty-title {
    font-size: $font-size-lg;
    font-weight: $font-weight-semibold;
    color: var(--color-text);
    margin: 0;
  }

  p {
    color: var(--color-text-muted);
    margin: 0;
  }

  .hint {
    font-size: $font-size-sm;
    margin-top: $space-xs;
  }

  .actions {
    display: flex;
    gap: $space-sm;
    margin-top: $space-md;
  }
}

.diagnosis-main {
  display: flex;
  flex-direction: column;
  gap: $space-lg;
}

.diagnosis-section {
  border-bottom: 1px solid $color-border;

  &:last-child {
    border-bottom: none;
  }

  .diagnosis-section__header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: $space-xs;

    h4 {
      font-size: $font-size-base;
      font-weight: $font-weight-semibold;
      margin: 0;
      color: var(--color-text);
    }

    .diagnosis-score {
      font-weight: $font-weight-semibold;
      color: var(--color-primary);
    }
  }
}

.item-details {
  margin-top: $space-sm;
  display: flex;
  flex-direction: column;
  gap: $space-xs;

  .detail-row {
    display: flex;
    justify-content: space-between;
    gap: $space-sm;
    font-size: 0.8125rem;
    padding: 4px 8px;
    border-radius: 4px;

    &.success {
      background: rgba(16, 185, 129, 0.1);
      color: #059669;
    }

    &.danger {
      background: rgba(239, 68, 68, 0.1);
      color: #DC2626;
    }

    &.info {
      background: rgba(59, 130, 246, 0.1);
      color: #2563EB;
    }

    &.hint {
      background: rgba(249, 115, 22, 0.08);
      color: #C2410C;
    }
  }
}

.evidence-panel {
  display: flex;
  flex-direction: column;
  gap: $space-md;

  .dimension-progress-list {
    display: flex;
    flex-direction: column;
    gap: $space-sm;

    .progress-item {
      display: grid;
      grid-template-columns: 40px 1fr 32px;
      align-items: center;
      gap: $space-sm;

      .progress-label {
        font-size: $font-size-xs;
        color: var(--color-text-muted);
        text-align: right;
      }

      .progress-value {
        font-size: $font-size-xs;
        font-weight: $font-weight-semibold;
        color: var(--color-text);
        text-align: right;
      }
    }
  }

  .dimension-annotations {
    display: flex;
    flex-wrap: wrap;
    gap: $space-sm;
    justify-content: center;

    .annotation {
      display: flex;
      align-items: center;
      gap: $space-xs;
      font-size: 0.8125rem;
      padding: 4px 10px;
      border-radius: $radius-md;

      .annotation-icon {
        font-size: $font-size-sm;
      }
    }

    .annotation--strong {
      background: rgba(16, 185, 129, 0.1);
      color: #059669;
    }

    .annotation--weak {
      background: rgba(239, 68, 68, 0.1);
      color: #DC2626;
    }

    .annotation--neutral {
      background: rgba(100, 116, 139, 0.08);
      color: var(--color-text-muted);
    }
  }

  .current-conclusion {
    padding-top: $space-sm;
    border-top: 1px solid $color-border;

    p {
      margin: 0;
      font-size: $font-size-sm;
      color: var(--color-text-muted);
      line-height: 1.5;
    }
  }
}

.suggestions-area {
  h3 {
    display: flex;
    align-items: center;
    gap: $space-sm;
    font-size: $font-size-base;
    font-weight: $font-weight-semibold;
    margin: 0 0 $space-md;
  }
}

.suggestions-content {
  .suggestion-category {
    margin-bottom: $space-md;

    h4 {
      font-size: $font-size-sm;
      font-weight: $font-weight-semibold;
      margin: 0 0 $space-xs;
      color: var(--color-primary);
    }

    ul {
      margin: 0;
      padding-left: $space-lg;

      li {
        font-size: $font-size-sm;
        margin-bottom: $space-xs;
      }
    }
  }

  .suggestions-empty-state {
    padding: $space-sm 0;

    .empty-title {
      margin: 0 0 $space-xs;
      font-size: 0.9375rem;
      font-weight: $font-weight-semibold;
      color: var(--color-text);
    }

    .empty-description {
      margin: 0;
      font-size: $font-size-sm;
      line-height: 1.6;
      color: var(--color-text-muted);
    }
  }
}

.suggestions-footer {
  margin-top: $space-md;
  padding-top: $space-md;
  border-top: 1px solid $color-border;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.resume-edit-link {
  color: var(--color-primary);
  font-size: $font-size-sm;
  font-weight: $font-weight-semibold;
  text-decoration: none;

  &:hover {
    text-decoration: underline;
  }
}

.icon-sm {
  width: 16px;
  height: 16px;
}

@media (max-width: 768px) {
  .match-result-view {
    padding: $space-md;
  }

  .result-summary-banner {
    .banner-header {
      flex-direction: column;

      .banner-actions {
        width: 100%;
        display: flex;
        gap: $space-sm;

        .el-button {
          flex: 1;
        }
      }
    }

    .banner-body {
      flex-direction: column;
      align-items: stretch;
      gap: $space-md;

      .score-section {
        width: 100%;
        justify-content: center;
      }

      .banner-cta {
        width: 100%;
        justify-content: center;
      }
    }
  }

  .resume-selector-bar {
    flex-direction: column;
    align-items: stretch;

    .resume-selector-bar__left {
      flex-direction: column;
      align-items: stretch;
    }

    .resume-select {
      width: 100%;
    }

    .resume-selector-bar__right {
      width: 100%;

      .el-button {
        width: 100%;
      }
    }
  }

  .inline-feedback {
    flex-direction: column;
    align-items: flex-start;
  }

  .layout-sidebar {
    position: static;
    top: auto;
  }

  .evidence-panel {
    :deep(.skill-radar) {
      height: 200px !important;
      min-height: 200px;
    }

    .dimension-progress-list {
      .progress-item {
        grid-template-columns: 36px 1fr 28px;
      }
    }
  }

  .suggestions-footer {
    flex-direction: column;
    align-items: stretch;
    gap: $space-sm;

    .suggestions-footer__left,
    .suggestions-footer__right {
      width: 100%;
      display: flex;
      justify-content: center;
    }
  }
}
</style>
