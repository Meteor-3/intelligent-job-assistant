<script setup>
/**
 * JobMatch.vue - JD匹配页面
 * 
 * 功能：
 * - JD创建/编辑/删除
 * - 简历选择与匹配
 * - 匹配结果展示（雷达图+详细分析）
 * - 润色建议展示
 */

import { ref, computed, onMounted, watch, defineAsyncComponent } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  DocumentTextIcon,
  BriefcaseIcon,
  ChartBarIcon,
  PlusIcon,
  TrashIcon,
  ArrowPathIcon,
  SparklesIcon
} from '@heroicons/vue/24/outline'
import {
  createJob,
  getJobs,
  getJob,
  getJobMatches,
  getMatchResult,
  updateJob,
  deleteJob,
  matchJob,
  EDUCATION_LEVELS,
  getEducationLabel,
  formatSalaryRange,
  getMatchScoreLevel,
  convertToRadarData,
  formatSkillsList
} from '@/api/jobs'
import { getResumes, isUsableResume } from '@/api/resume'
import { getCurrentUser } from '@/api/auth'
import { getJobCategories } from '@/api/jobCategories'
import ChartLoadingState from '@/components/common/ChartLoadingState.vue'
import ChartErrorState from '@/components/common/ChartErrorState.vue'
import CategorySelectionModal from '@/components/common/CategorySelectionModal.vue'
import { useJobTemplates } from '@/composables/useJobTemplates'
import { useResumeSkills } from '@/composables/useResumeSkills'

const { skills: resumeSkills, loadSkills } = useResumeSkills()
const { allTemplates, loadTemplates } = useJobTemplates()

const SkillRadar = defineAsyncComponent({
  loader: () => import('@/components/common/SkillRadar.vue'),
  delay: 200,
  timeout: 15000,
  loadingComponent: ChartLoadingState,
  errorComponent: ChartErrorState
})

// ==========================================
// 路由与状态
// ==========================================

const route = useRoute()
const router = useRouter()

// ==========================================
// 数据状态
// ==========================================

const loading = ref(false)
const activeTab = ref('list')

// 用户状态（用于岗位检查）
const currentUser = ref(null)
const showCategoryModal = ref(false)
const pendingMatchAction = ref(false)

// JD列表
const jobs = ref([])
const jobsLoading = ref(false)
const selectedJob = ref(null)

// 简历列表
const resumes = ref([])
const resumesLoading = ref(false)
const selectedResume = ref(null)

// JD表单
const jdFormRef = ref(null)
const appliedTemplateName = ref('')
const jdForm = ref({
  title: '',
  company: '',
  category: null,
  requiredSkills: [],
  preferredSkills: [],
  experienceYearsMin: null,
  experienceYearsMax: null,
  educationLevel: 'any',
  educationMajor: [],
  salaryMin: null,
  salaryMax: null,
  salaryCurrency: 'CNY',
  location: '',
  remoteAllowed: false,
  description: ''
})

// 岗位簇选项
const jobCategories = ref([])
const jobCategoriesLoading = ref(false)

const isEditing = ref(false)
const editingJobId = ref(null)

// 技能输入
const requiredSkillInput = ref('')
const preferredSkillInput = ref('')
const majorInput = ref('')

// 匹配结果
const matching = ref(false)
const matchResult = ref(null)

// ==========================================
// 表单校验规则
// ==========================================

const jdRules = {
  title: [
    { required: true, message: '请输入职位名称', trigger: 'blur' },
    { min: 2, max: 100, message: '职位名称长度为2-100字符', trigger: 'blur' }
  ],
  company: [
    { required: true, message: '请输入公司名称', trigger: 'blur' }
  ],
  requiredSkills: [
    { type: 'array', min: 1, message: '请至少添加一项必需技能', trigger: 'change' }
  ]
}

// ==========================================
// 计算属性
// ==========================================

const radarData = computed(() => {
  return convertToRadarData(matchResult.value, effectiveCategory.value)
})

const scoreLevel = computed(() => {
  if (!matchResult.value) return null
  return getMatchScoreLevel(matchResult.value.matchScore)
})

const hasMatchResult = computed(() => {
  return matchResult.value && matchResult.value.matchScore !== undefined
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

const canStartInterview = computed(() => {
  return Boolean(editingJobId.value && matchResult.value?.id && selectedResume.value)
})

const hasFormData = computed(() => {
  return Boolean(
    jdForm.value.title?.trim() ||
    jdForm.value.company?.trim() ||
    jdForm.value.requiredSkills?.length ||
    jdForm.value.preferredSkills?.length ||
    jdForm.value.experienceYearsMin !== null ||
    jdForm.value.experienceYearsMax !== null ||
    jdForm.value.educationMajor?.length ||
    jdForm.value.salaryMin !== null ||
    jdForm.value.salaryMax !== null ||
    jdForm.value.location?.trim() ||
    jdForm.value.description?.trim()
  )
})

// 确定使用的岗位类型（优先JD岗位，其次用户岗位，默认technology）
const effectiveCategory = computed(() => {
  return selectedJob.value?.category || currentUser.value?.category || 'technology'
})

const pageTitle = computed(() => {
  return appliedTemplateName.value ? '自定义岗位（高级）' : '自定义岗位（高级）'
})

const pageSubtitle = computed(() => {
  return appliedTemplateName.value
    ? `当前正在基于「${appliedTemplateName.value}」进入高级匹配模式，可手动补充或调整岗位目标。`
    : '手动创建或编辑岗位目标，适用于已有真实岗位描述或需要自定义要求的高级场景。'
})

function getStoredMatchResultKey(jobId) {
  return `job-match:last-result:${jobId}`
}

function normalizeMatchResult(result) {
  if (!result) {
    return null
  }

  const skillMatch = result.skillMatch || result.skill_match || {}
  const experienceMatch = result.experienceMatch || result.experience_match || {}
  const educationMatch = result.educationMatch || result.education_match || {}

  return {
    ...result,
    matchedRequiredSkills: result.matchedRequiredSkills || skillMatch.matchedRequired || skillMatch.matched_required || [],
    matchedPreferredSkills: result.matchedPreferredSkills || skillMatch.matchedPreferred || skillMatch.matched_preferred || [],
    missingRequiredSkills: result.missingRequiredSkills || skillMatch.missingRequired || skillMatch.missing_required || [],
    missingPreferredSkills: result.missingPreferredSkills || skillMatch.missingPreferred || skillMatch.missing_preferred || [],
    candidateExperienceYears: result.candidateExperienceYears ?? experienceMatch.candidateYears ?? experienceMatch.candidate_years ?? 0,
    experienceMatchStatus: result.experienceMatchStatus || experienceMatch.matchStatus || experienceMatch.match_status || 'unknown',
    candidateEducationLevel: result.candidateEducationLevel || educationMatch.candidateLevel || educationMatch.candidate_level || 'unknown',
    educationMatchStatus: result.educationMatchStatus || educationMatch.matchStatus || educationMatch.match_status || 'unknown'
  }
}

// ==========================================
// 数据加载
// ==========================================

async function loadJobs() {
  jobsLoading.value = true
  try {
    const result = await getJobs()
    jobs.value = result.items || []
  } catch (error) {
    ElMessage.error('加载岗位列表失败')
    console.error(error)
  } finally {
    jobsLoading.value = false
  }
}

async function loadResumes() {
  resumesLoading.value = true
  try {
    const result = await getResumes({ limit: 100 })
    resumes.value = result.items?.filter(r => isUsableResume(r)) || []
  } catch (error) {
    ElMessage.error('加载简历列表失败')
    console.error(error)
  } finally {
    resumesLoading.value = false
  }
}

async function loadJobDetail(jobId) {
  try {
    const job = await getJob(jobId)
    selectedJob.value = job
    
    // 填充表单
    jdForm.value = {
      title: job.title || '',
      company: job.company || '',
      category: job.category || null,
      requiredSkills: job.requiredSkills || [],
      preferredSkills: job.preferredSkills || [],
      experienceYearsMin: job.experienceYearsMin,
      experienceYearsMax: job.experienceYearsMax,
      educationLevel: job.educationLevel || 'any',
      educationMajor: job.educationMajor || [],
      salaryMin: job.salaryMin,
      salaryMax: job.salaryMax,
      salaryCurrency: job.salaryCurrency || 'CNY',
      location: job.location || '',
      remoteAllowed: job.remoteAllowed || false,
      description: job.description || ''
    }
    
    isEditing.value = true
    editingJobId.value = jobId
    activeTab.value = 'form'
    await loadLatestMatchResult(jobId)
  } catch (error) {
    ElMessage.error('加载岗位详情失败')
    console.error(error)
    goToList()
  }
}

function buildTemplateDescription(template) {
  const responsibilities = (template.typicalResponsibilities || [])
    .map(item => `- ${item}`)
    .join('\n')

  return [template.description, responsibilities].filter(Boolean).join('\n\n')
}

// TODO(Phase 2): applyTemplate将改为接收JobTarget而非原始模板数据
// 当前保持原样，adapter已就绪待Phase 2切换
function applyTemplate(template) {
  appliedTemplateName.value = template.title || ''
  jdForm.value = {
    ...jdForm.value,
    title: template.title || '',
    company: template.company || '',
    category: template.category || jdForm.value.category,
    requiredSkills: [...(template.requiredSkills || [])],
    preferredSkills: [...(template.preferredSkills || [])],
    experienceYearsMin: template.experienceRange?.minYears ?? null,
    experienceYearsMax: template.experienceRange?.maxYears ?? null,
    educationLevel: template.educationLevel || 'any',
    salaryMin: template.salaryMin ?? null,
    salaryMax: template.salaryMax ?? null,
    location: template.location || '',
    description: buildTemplateDescription(template)
  }
  ElMessage.success(`已应用岗位：${template.title}`)
}

function executeTemplatePrefill(template) {
  resetForm()
  if (currentUser.value?.category) {
    jdForm.value.category = currentUser.value.category
  }
  applyTemplate(template)
  activeTab.value = 'form'
}

async function confirmTemplateOverwrite(template, onConfirm) {
  try {
    await ElMessageBox.confirm(
      `当前表单已有内容，应用“${template.title}”模板将覆盖当前编辑内容。是否继续？`,
      '确认覆盖',
      {
        type: 'warning',
        confirmButtonText: '覆盖并应用',
        cancelButtonText: '取消'
      }
    )
    onConfirm()
    return true
  } catch (error) {
    if (error !== 'cancel') {
      console.error('模板覆盖确认失败:', error)
    }

    return false
  }
}

async function applyTemplateById(templateId) {
  const normalizedTemplateId = Array.isArray(templateId) ? templateId[0] : templateId
  const template = allTemplates.value.find(item => String(item.id) === String(normalizedTemplateId))

  if (!template) {
    activeTab.value = 'list'
    ElMessage.warning('未找到该岗位模板，请从岗位探索页重新选择')
    return false
  }

  if (hasFormData.value) {
    return confirmTemplateOverwrite(template, () => executeTemplatePrefill(template))
  }

  executeTemplatePrefill(template)
  return true
}

async function loadLatestMatchResult(jobId) {
  matchResult.value = null

  try {
    const storedMatchId = localStorage.getItem(getStoredMatchResultKey(jobId))

    if (storedMatchId) {
      const storedDetail = await getMatchResult(storedMatchId)

      if (String(storedDetail.jobId) === String(jobId)) {
        matchResult.value = normalizeMatchResult(storedDetail)

        if (storedDetail.resumeId) {
          selectedResume.value = storedDetail.resumeId
        }

        return
      }
    }

    const resultList = await getJobMatches(jobId)
    const latestMatch = resultList.items?.[0]

    if (!latestMatch?.id) {
      return
    }

    const latestDetail = await getMatchResult(latestMatch.id)
    matchResult.value = normalizeMatchResult(latestDetail)

    if (latestDetail.resumeId) {
      selectedResume.value = latestDetail.resumeId
    }
  } catch (error) {
    console.error('加载历史匹配结果失败:', error)
  }
}

function applyResumeIdFromQuery(queryResumeId) {
  if (!queryResumeId) {
    return
  }

  const rawResumeId = Array.isArray(queryResumeId) ? queryResumeId[0] : queryResumeId
  const targetId = Number(rawResumeId)

  if (!Number.isFinite(targetId)) {
    selectedResume.value = null
    return
  }

  const exists = resumes.value.some(resume => resume.id === targetId)
  selectedResume.value = exists ? targetId : null
}

// ==========================================
// JD表单操作
// ==========================================

function resetForm() {
  jdForm.value = {
    title: '',
    company: '',
    category: null,
    requiredSkills: [],
    preferredSkills: [],
    experienceYearsMin: null,
    experienceYearsMax: null,
    educationLevel: 'any',
    educationMajor: [],
    salaryMin: null,
    salaryMax: null,
    salaryCurrency: 'CNY',
    location: '',
    remoteAllowed: false,
    description: ''
  }
  appliedTemplateName.value = ''
  isEditing.value = false
  editingJobId.value = null
  selectedJob.value = null
  matchResult.value = null
}

async function handleSubmit() {
  if (!jdFormRef.value) return
  
  await jdFormRef.value.validate(async (valid) => {
    if (!valid) return
    
    loading.value = true
    try {
      if (isEditing.value) {
        await updateJob(editingJobId.value, jdForm.value)
        ElMessage.success('岗位更新成功')
      } else {
        const newJob = await createJob(jdForm.value)
        ElMessage.success('岗位创建成功')
        editingJobId.value = newJob.id
        isEditing.value = true
        selectedJob.value = newJob
        await router.replace(`/job-match/${newJob.id}`)
      }
      
      await loadJobs()
    } catch (error) {
      ElMessage.error(isEditing.value ? '更新失败' : '创建失败')
      console.error(error)
    } finally {
      loading.value = false
    }
  })
}

async function handleDelete(job) {
  try {
    await ElMessageBox.confirm(
      `确定要删除职位"${job.title}"吗？`,
      '删除确认',
      {
        type: 'warning',
        confirmButtonText: '确定',
        cancelButtonText: '取消'
      }
    )
    
    await deleteJob(job.id)
    ElMessage.success('删除成功')
    await loadJobs()
    
    if (selectedJob.value?.id === job.id) {
      resetForm()
      activeTab.value = 'list'
      router.push('/job-match')
    }
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('删除失败')
      console.error(error)
    }
  }
}

// ==========================================
// 技能标签操作
// ==========================================

function addRequiredSkill() {
  const skill = requiredSkillInput.value.trim()
  if (skill && !jdForm.value.requiredSkills.includes(skill)) {
    jdForm.value.requiredSkills.push(skill)
  }
  requiredSkillInput.value = ''
}

function removeRequiredSkill(skill) {
  const index = jdForm.value.requiredSkills.indexOf(skill)
  if (index > -1) {
    jdForm.value.requiredSkills.splice(index, 1)
  }
}

function addPreferredSkill() {
  const skill = preferredSkillInput.value.trim()
  if (skill && !jdForm.value.preferredSkills.includes(skill)) {
    jdForm.value.preferredSkills.push(skill)
  }
  preferredSkillInput.value = ''
}

function removePreferredSkill(skill) {
  const index = jdForm.value.preferredSkills.indexOf(skill)
  if (index > -1) {
    jdForm.value.preferredSkills.splice(index, 1)
  }
}

function addMajor() {
  const major = majorInput.value.trim()
  if (major && !jdForm.value.educationMajor.includes(major)) {
    jdForm.value.educationMajor.push(major)
  }
  majorInput.value = ''
}

function removeMajor(major) {
  const index = jdForm.value.educationMajor.indexOf(major)
  if (index > -1) {
    jdForm.value.educationMajor.splice(index, 1)
  }
}

// ==========================================
// 匹配操作
// ==========================================

async function handleMatch() {
  if (!editingJobId.value) {
    ElMessage.warning('请先保存岗位')
    return
  }
  
  if (!selectedResume.value) {
    ElMessage.warning('请选择要匹配的简历')
    return
  }
  
  // 检查用户是否已设置岗位
  if (!currentUser.value?.category) {
    pendingMatchAction.value = true
    showCategoryModal.value = true
    return
  }
  
  await executeMatch()
}

async function executeMatch() {
  matching.value = true
  try {
    const result = await matchJob(editingJobId.value, selectedResume.value)
    matchResult.value = normalizeMatchResult(result)
    if (result?.id) {
      localStorage.setItem(getStoredMatchResultKey(editingJobId.value), String(result.id))
    }
    ElMessage.success('匹配分析完成')
  } catch (error) {
    ElMessage.error('匹配失败')
    console.error(error)
  } finally {
    matching.value = false
  }
}

async function handleCategorySelected(category) {
  currentUser.value = { ...currentUser.value, category }
  if (pendingMatchAction.value) {
    pendingMatchAction.value = false
    await executeMatch()
  }
}

function handleCategoryModalClose() {
  pendingMatchAction.value = false
}

async function loadCurrentUser() {
  try {
    currentUser.value = await getCurrentUser()
  } catch (error) {
    console.error('Failed to load user:', error)
  }
}

async function loadJobCategories() {
  jobCategoriesLoading.value = true
  try {
    const response = await getJobCategories()
    jobCategories.value = response.categories || []
  } catch (error) {
    console.error('Failed to load job categories:', error)
  } finally {
    jobCategoriesLoading.value = false
  }
}

// ==========================================
// 生命周期
// ==========================================

onMounted(async () => {
  await Promise.all([
    loadJobs(),
    loadResumes(),
    loadCurrentUser(),
    loadJobCategories(),
    loadTemplates(),
    loadSkills().catch(() => null)
  ])
  
  if (route.params.id) {
    await loadJobDetail(route.params.id)
    applyResumeIdFromQuery(route.query.resumeId)
    return
  }

  if (route.query.templateId) {
    await applyTemplateById(route.query.templateId)
  }

  applyResumeIdFromQuery(route.query.resumeId)
})

// 监听路由变化
watch(() => route.params.id, async (newId) => {
  if (newId) {
    await loadJobDetail(newId)
    applyResumeIdFromQuery(route.query.resumeId)
  } else {
    resetForm()
    activeTab.value = 'list'
    applyResumeIdFromQuery(route.query.resumeId)
  }
})

watch(() => route.query.templateId, async (newTemplateId) => {
  if (!newTemplateId || route.params.id || allTemplates.value.length === 0) {
    return
  }

  await applyTemplateById(newTemplateId)
})

watch(() => route.query.resumeId, (newResumeId) => {
  applyResumeIdFromQuery(newResumeId)
})

// ==========================================
// 页面导航
// ==========================================

function goToList() {
  resetForm()
  activeTab.value = 'list'
  if (route.name !== 'JobMatch') {
    router.push('/job-match')
  }
}

function goToCreate() {
  resetForm()
  if (currentUser.value?.category) {
    jdForm.value.category = currentUser.value.category
  }
  activeTab.value = 'form'
  if (route.name !== 'JobMatch') {
    router.push('/job-match')
  }
}

function browseTemplates() {
  const resumeId = selectedResume.value ? String(selectedResume.value) : route.query.resumeId

  router.push({
    path: '/jobs',
    query: resumeId ? { resumeId } : {}
  })
}

function startInterviewFromMatch() {
  if (!editingJobId.value || !matchResult.value?.id || !selectedResume.value) {
    ElMessage.warning('当前匹配结果缺少必要上下文，请重新执行匹配后再开始模拟面试')
    return
  }

  router.push({
    path: '/interview',
    query: {
      jobId: String(editingJobId.value),
      matchId: String(matchResult.value.id),
      resumeId: String(selectedResume.value),
      jobCategory: effectiveCategory.value
    }
  })
}

function openJobDetail(jobId) {
  if (String(route.params.id) === String(jobId)) {
    loadJobDetail(jobId)
    return
  }

  router.push(`/job-match/${jobId}`)
}

function handleReset() {
  if (isEditing.value && editingJobId.value) {
    loadJobDetail(editingJobId.value)
    return
  }

  resetForm()
}
</script>

<template>
  <div class="job-match-view">
    <!-- 页面标题 -->
    <div class="page-header">
      <div class="header-left">
        <h1>{{ pageTitle }}</h1>
        <p class="subtitle">
          {{ pageSubtitle }}
        </p>
      </div>
      <div class="header-actions">
        <el-button
          v-if="activeTab === 'form'"
          text
          size="small"
          @click="browseTemplates"
        >
          探索岗位
        </el-button>
        <el-button
          v-if="activeTab === 'form'"
          @click="goToList"
        >
          返回列表
        </el-button>
        <el-button
          v-if="activeTab === 'list'"
          @click="browseTemplates"
        >
          探索岗位
        </el-button>
        <el-button
          v-if="activeTab === 'list'"
          type="primary"
          @click="goToCreate"
        >
          <el-icon><PlusIcon class="icon-sm" /></el-icon>
          创建JD
        </el-button>
      </div>
    </div>

    <!-- 标签页切换 -->
    <div
      v-if="activeTab === 'list'"
      class="tab-container"
    >
      <!-- JD列表 -->
      <div class="jobs-section">
        <div class="section-header">
          <h2>
            <BriefcaseIcon class="icon-md" />
            我的职位描述
          </h2>
        </div>
        
        <div
          v-loading="jobsLoading"
          class="jobs-grid"
        >
          <div 
            v-for="job in jobs" 
            :key="job.id" 
            class="job-card card"
            @click="openJobDetail(job.id)"
          >
            <div class="job-card-header">
              <h3>{{ job.title }}</h3>
              <span class="company">{{ job.company }}</span>
            </div>
            
            <div class="job-card-body">
              <div class="info-row">
                <span class="label">经验要求:</span>
                <span class="value">
                  {{ job.experienceYearsMin || 0 }}-{{ job.experienceYearsMax || '不限' }}年
                </span>
              </div>
              <div class="info-row">
                <span class="label">学历要求:</span>
                <span class="value">{{ getEducationLabel(job.educationLevel) }}</span>
              </div>
              <div class="info-row">
                <span class="label">薪资范围:</span>
                <span class="value salary">
                  {{ formatSalaryRange(job.salaryMin, job.salaryMax) }}
                </span>
              </div>
            </div>
            
            <div class="job-card-skills">
              <el-tag 
                v-for="skill in (job.requiredSkills || []).slice(0, 4)" 
                :key="skill"
                size="small"
                type="primary"
              >
                {{ skill }}
              </el-tag>
              <el-tag 
                v-if="(job.requiredSkills || []).length > 4"
                size="small"
                type="info"
              >
                +{{ job.requiredSkills.length - 4 }}
              </el-tag>
            </div>
            
            <div class="job-card-footer">
              <span class="location">{{ job.location || '地点不限' }}</span>
              <div class="actions">
                <el-button 
                  size="small" 
                  text
                  @click.stop="handleDelete(job)"
                >
                  <TrashIcon class="icon-sm" />
                </el-button>
              </div>
            </div>
          </div>
          
          <div
            v-if="!jobsLoading && jobs.length === 0"
            class="empty-state"
          >
            <DocumentTextIcon class="empty-icon" />
            <p>暂无自定义岗位目标，先创建一份岗位描述再进入高级匹配</p>
            <el-button
              type="primary"
              @click="goToCreate"
            >
              <PlusIcon class="icon-sm" />
              创建JD
            </el-button>
          </div>
        </div>
      </div>
    </div>

    <!-- JD表单 -->
    <div
      v-if="activeTab === 'form'"
      class="form-container"
    >
      <div class="form-layout">
        <!-- 左侧：表单 -->
        <div class="form-section">
          <el-form
            ref="jdFormRef"
            :model="jdForm"
            :rules="jdRules"
            label-position="top"
            class="jd-form"
          >
            <div class="form-grid">
              <!-- 目标岗位入口 -->
              <div class="form-group full target-entry">
                <div class="target-entry-content">
                  <span class="target-label">目标岗位</span>
                  <template v-if="appliedTemplateName">
                    <span class="target-name">{{ appliedTemplateName }}</span>
                    <el-button 
                      type="primary" 
                      link 
                      size="small"
                      @click="browseTemplates"
                    >
                      更换目标
                    </el-button>
                  </template>
                  <template v-else>
                    <span class="target-hint">未选择</span>
                    <el-button 
                      type="primary" 
                      link 
                      size="small"
                      @click="browseTemplates"
                    >
                      选择目标岗位
                    </el-button>
                  </template>
                </div>
              </div>

              <!-- 基本信息 -->
              <div class="form-group full">
                <h3 class="group-title">
                  <BriefcaseIcon class="icon-sm" />
                  基本信息
                </h3>
                <div class="form-row">
                  <el-form-item
                    label="职位名称"
                    prop="title"
                    class="flex-1"
                  >
                    <el-input 
                      v-model="jdForm.title" 
                      placeholder="如：高级前端工程师"
                    />
                  </el-form-item>
                  <el-form-item
                    label="公司名称"
                    prop="company"
                    class="flex-1"
                  >
                    <el-input 
                      v-model="jdForm.company" 
                      placeholder="如：某知名互联网公司"
                    />
                  </el-form-item>
                </div>
                <div class="form-row">
                  <el-form-item
                    label="岗位类型"
                    class="flex-1"
                  >
                    <el-select
                      v-model="jdForm.category"
                      placeholder="选择岗位类型"
                      style="width: 100%"
                      :loading="jobCategoriesLoading"
                    >
                      <el-option
                        v-for="cat in jobCategories"
                        :key="cat.id"
                        :label="cat.name"
                        :value="cat.id"
                      />
                    </el-select>
                  </el-form-item>
                  <div class="flex-1" />
                </div>
              </div>

              <!-- 必需技能 -->
              <div class="form-group full">
                <h3 class="group-title">
                  <SparklesIcon class="icon-sm" />
                  必需技能
                </h3>
                <div class="skill-input">
                  <el-input
                    v-model="requiredSkillInput"
                    placeholder="输入技能后按回车添加"
                    @keyup.enter="addRequiredSkill"
                  >
                    <template #append>
                      <el-button @click="addRequiredSkill">
                        添加
                      </el-button>
                    </template>
                  </el-input>
                </div>
                <div class="skill-tags">
                  <el-tag
                    v-for="skill in jdForm.requiredSkills"
                    :key="skill"
                    closable
                    type="primary"
                    @close="removeRequiredSkill(skill)"
                  >
                    {{ skill }}
                  </el-tag>
                  <span
                    v-if="jdForm.requiredSkills.length === 0"
                    class="hint"
                  >
                    请添加必需技能（必填）
                  </span>
                </div>
              </div>

              <!-- 优先技能 -->
              <div class="form-group full">
                <h3 class="group-title">
                  优先技能
                </h3>
                <div class="skill-input">
                  <el-input
                    v-model="preferredSkillInput"
                    placeholder="输入技能后按回车添加"
                    @keyup.enter="addPreferredSkill"
                  >
                    <template #append>
                      <el-button @click="addPreferredSkill">
                        添加
                      </el-button>
                    </template>
                  </el-input>
                </div>
                <div class="skill-tags">
                  <el-tag
                    v-for="skill in jdForm.preferredSkills"
                    :key="skill"
                    closable
                    type="success"
                    @close="removePreferredSkill(skill)"
                  >
                    {{ skill }}
                  </el-tag>
                  <span
                    v-if="jdForm.preferredSkills.length === 0"
                    class="hint"
                  >
                    可选：添加优先考虑的技能
                  </span>
                </div>
              </div>

              <!-- 经验要求 -->
              <div class="form-group">
                <h3 class="group-title">
                  经验要求
                </h3>
                <div class="form-row">
                  <el-form-item label="最低年限">
                    <el-input-number 
                      v-model="jdForm.experienceYearsMin"
                      :min="0"
                      :max="20"
                      controls-position="right"
                    />
                  </el-form-item>
                  <span class="range-separator">-</span>
                  <el-form-item label="最高年限">
                    <el-input-number 
                      v-model="jdForm.experienceYearsMax"
                      :min="0"
                      :max="30"
                      controls-position="right"
                    />
                  </el-form-item>
                </div>
              </div>

              <!-- 学历要求 -->
              <div class="form-group">
                <h3 class="group-title">
                  学历要求
                </h3>
                <el-form-item label="最低学历">
                  <el-select
                    v-model="jdForm.educationLevel"
                    style="width: 100%"
                  >
                    <el-option
                      v-for="level in EDUCATION_LEVELS"
                      :key="level.value"
                      :label="level.label"
                      :value="level.value"
                    />
                  </el-select>
                </el-form-item>
                <div class="skill-input">
                  <el-input
                    v-model="majorInput"
                    placeholder="输入专业要求后按回车"
                    @keyup.enter="addMajor"
                  >
                    <template #append>
                      <el-button @click="addMajor">
                        添加
                      </el-button>
                    </template>
                  </el-input>
                </div>
                <div class="skill-tags">
                  <el-tag
                    v-for="major in jdForm.educationMajor"
                    :key="major"
                    closable
                    @close="removeMajor(major)"
                  >
                    {{ major }}
                  </el-tag>
                </div>
              </div>

              <!-- 薪资与地点 -->
              <div class="form-group">
                <h3 class="group-title">
                  薪资范围
                </h3>
                <div class="form-row">
                  <el-form-item
                    label="最低(K)"
                    class="flex-1"
                  >
                    <el-input-number 
                      v-model="jdForm.salaryMin"
                      :min="1"
                      :max="200"
                      controls-position="right"
                    />
                  </el-form-item>
                  <span class="range-separator">-</span>
                  <el-form-item
                    label="最高(K)"
                    class="flex-1"
                  >
                    <el-input-number 
                      v-model="jdForm.salaryMax"
                      :min="1"
                      :max="500"
                      controls-position="right"
                    />
                  </el-form-item>
                </div>
              </div>

              <div class="form-group">
                <h3 class="group-title">
                  工作地点
                </h3>
                <el-form-item label="地点">
                  <el-input 
                    v-model="jdForm.location" 
                    placeholder="如：北京、上海"
                  />
                </el-form-item>
                <el-form-item>
                  <el-checkbox v-model="jdForm.remoteAllowed">
                    接受远程工作
                  </el-checkbox>
                </el-form-item>
              </div>

              <!-- 职位描述 -->
              <div class="form-group full">
                <h3 class="group-title">
                  职位描述
                </h3>
                <el-form-item>
                  <el-input
                    v-model="jdForm.description"
                    type="textarea"
                    :rows="6"
                    placeholder="粘贴完整的职位描述..."
                  />
                </el-form-item>
              </div>
            </div>

            <!-- 提交按钮 -->
            <div class="form-actions">
              <el-button @click="handleReset">
                重置
              </el-button>
              <el-button 
                type="primary" 
                :loading="loading"
                @click="handleSubmit"
              >
                {{ isEditing ? '更新岗位' : '保存岗位' }}
              </el-button>
            </div>
          </el-form>
        </div>

        <!-- 右侧：匹配与分析 -->
        <div class="match-section">
          <!-- 简历选择 -->
          <div class="match-panel card">
            <h3>
              <DocumentTextIcon class="icon-sm" />
              选择简历进行匹配
            </h3>
            
            <el-select
              v-model="selectedResume"
              placeholder="选择已解析的简历"
              style="width: 100%"
              :loading="resumesLoading"
            >
              <el-option
                v-for="resume in resumes"
                :key="resume.id"
                :label="resume.originalFilename"
                :value="resume.id"
              >
                <span>{{ resume.originalFilename }}</span>
                <span style="color: var(--color-text-muted); font-size: 12px; margin-left: 8px;">
                  {{ resume.parsedData?.name || '未命名' }}
                </span>
              </el-option>
            </el-select>
            
            <el-button
              type="primary"
              :loading="matching"
              :disabled="!editingJobId || !selectedResume"
              style="width: 100%; margin-top: 12px;"
              @click="handleMatch"
            >
              <ArrowPathIcon class="icon-sm" />
              开始高级匹配
            </el-button>
            
            <p
              v-if="!editingJobId"
              class="hint"
            >
              请先保存岗位后再进行匹配
            </p>
          </div>

          <!-- 匹配结果 -->
          <div
            v-if="hasMatchResult"
            class="result-panel"
          >
            <!-- 总分展示 -->
            <div class="score-card card">
              <div class="score-header">
                <h3>匹配度分析</h3>
                <div 
                  class="score-badge"
                  :style="{ backgroundColor: scoreLevel?.color + '20', color: scoreLevel?.color }"
                >
                  {{ scoreLevel?.text }}
                </div>
              </div>
              <div class="score-value">
                <span class="number">{{ Math.round(matchResult.matchScore) }}</span>
                <span class="unit">分</span>
              </div>
              <el-button
                type="primary"
                :disabled="!canStartInterview"
                class="start-interview-button"
                @click="startInterviewFromMatch"
              >
                开始模拟面试
              </el-button>
            </div>

            <!-- 雷达图 -->
            <div class="radar-card card">
              <SkillRadar
                :skills="radarData"
                :category="effectiveCategory"
                title="匹配度分析"
                :show-legend="false"
                :size="{ width: '100%', height: '300px' }"
              />
            </div>

            <!-- 详细分析 -->
            <div class="analysis-card card">
              <h3>
                <ChartBarIcon class="icon-sm" />
                详细分析
              </h3>
              
              <div class="analysis-grid">
                <!-- 技能匹配 -->
                <div class="analysis-item">
                  <div class="item-header">
                    <span class="label">技能匹配</span>
                    <span class="score">{{ Math.round(matchResult.skillsScore) }}分</span>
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
                  </div>
                </div>

                <!-- 经验匹配 -->
                <div class="analysis-item">
                  <div class="item-header">
                    <span class="label">经验匹配</span>
                    <span class="score">{{ Math.round(matchResult.experienceScore) }}分</span>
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
                  </div>
                </div>

                <!-- 学历匹配 -->
                <div class="analysis-item">
                  <div class="item-header">
                    <span class="label">学历匹配</span>
                    <span class="score">{{ Math.round(matchResult.educationScore) }}分</span>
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
                  </div>
                </div>
              </div>
            </div>

            <!-- 润色建议 -->
            <div
              v-if="matchResult && (hasVisibleSuggestions || suggestionEmptyState)"
              class="suggestions-card card"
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
            </div>
          </div>

          <!-- 空状态 -->
          <div
            v-else
            class="empty-result card"
          >
            <ChartBarIcon class="empty-icon" />
            <p>选择简历并开始高级匹配</p>
            <p class="hint">
              适用于已有真实岗位描述或需要手动自定义岗位要求的高级匹配场景
            </p>
          </div>
        </div>
      </div>
    </div>

    <CategorySelectionModal
      v-model:visible="showCategoryModal"
      :current-category="currentUser?.category"
      @category-selected="handleCategorySelected"
      @close="handleCategoryModalClose"
    />
  </div>
</template>

<style lang="scss" scoped>
.job-match-view {
  display: flex;
  flex-direction: column;
  gap: var(--space-lg);
  max-width: 1400px;
  margin: 0 auto;
}

// 页面头部
.page-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-lg);
  
  h1 {
    font-size: 1.75rem;
    font-weight: 700;
    color: var(--color-text);
    margin: 0;
  }
  
  .subtitle {
    color: var(--color-text-muted);
    margin: 4px 0 0;
    font-size: 0.875rem;
  }
}

// JD列表
.jobs-section {
  .section-header {
    margin-bottom: var(--space-md);
    
    h2 {
      display: flex;
      align-items: center;
      gap: var(--space-sm);
      font-size: 1.25rem;
      font-weight: 600;
      margin: 0;
    }
  }
}

.jobs-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: var(--space-lg);
  min-height: 260px;
}

.job-card {
  display: flex;
  flex-direction: column;
  gap: var(--space-sm);
  cursor: pointer;
  transition: all 200ms ease;
  
  &:hover {
    box-shadow: var(--shadow-lg);
    transform: translateY(-2px);
  }
  
  .job-card-header {
    h3 {
      font-size: 1.125rem;
      font-weight: 600;
      margin: 0;
    }
    
    .company {
      color: var(--color-text-muted);
      font-size: 0.875rem;
    }
  }
  
  .job-card-body {
    display: flex;
    flex-direction: column;
    gap: var(--space-xs);
    
    .info-row {
      display: flex;
      justify-content: space-between;
      font-size: 0.875rem;
      
      .label {
        color: var(--color-text-muted);
      }
      
      .salary {
        color: var(--color-cta);
        font-weight: 600;
      }
    }
  }
  
  .job-card-skills {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-xs);
    margin-top: var(--space-xs);
  }
  
  .job-card-footer {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-top: auto;
    padding-top: var(--space-sm);
    border-top: 1px solid var(--color-border);
    
    .location {
      font-size: 0.875rem;
      color: var(--color-text-muted);
    }
  }
}

// 表单布局
.form-layout {
  display: grid;
  grid-template-columns: 1fr 400px;
  gap: var(--space-xl);
  align-items: start;
}

.form-section {
  .jd-form {
    background: var(--color-background);
    border-radius: 12px;
    padding: var(--space-lg);
  }
}

.form-grid {
  display: flex;
  flex-direction: column;
  gap: var(--space-lg);
}

.target-entry {
  background: var(--color-background-soft, #f8fafc);
  border-radius: 8px;
  padding: var(--space-sm) var(--space-md);
  border: 1px solid var(--color-border);
  
  .target-entry-content {
    display: flex;
    align-items: center;
    gap: var(--space-sm);
    font-size: 0.875rem;
  }
  
  .target-label {
    color: var(--color-text-muted);
    font-weight: 500;
  }
  
  .target-name {
    color: var(--color-text);
    font-weight: 600;
  }
  
  .target-hint {
    color: var(--color-text-muted);
    font-style: italic;
  }
}

.form-group {
  &.full {
    grid-column: 1 / -1;
  }
  
  .group-title {
    display: flex;
    align-items: center;
    gap: var(--space-sm);
    font-size: 1rem;
    font-weight: 600;
    margin-bottom: var(--space-md);
    padding-bottom: var(--space-xs);
    border-bottom: 1px solid var(--color-border);
  }
}


.form-row {
  display: flex;
  align-items: flex-end;
  gap: var(--space-md);
  
  .flex-1 {
    flex: 1;
  }
}

.range-separator {
  padding-bottom: 22px;
  color: var(--color-text-muted);
}

.skill-input {
  margin-bottom: var(--space-sm);
}

.skill-tags {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-xs);
  min-height: 32px;
  
  .hint {
    color: var(--color-text-muted);
    font-size: 0.875rem;
    line-height: 32px;
  }
}

.form-actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--space-sm);
  margin-top: var(--space-lg);
  padding-top: var(--space-lg);
  border-top: 1px solid var(--color-border);
}

// 匹配区域
.match-section {
  position: sticky;
  top: 100px;
  display: flex;
  flex-direction: column;
  gap: var(--space-lg);
}

.match-panel {
  h3 {
    display: flex;
    align-items: center;
    gap: var(--space-sm);
    font-size: 1rem;
    font-weight: 600;
    margin: 0 0 var(--space-md);
  }
  
  .hint {
    color: var(--color-text-muted);
    font-size: 0.75rem;
    margin-top: var(--space-sm);
  }
}

// 匹配结果
.result-panel {
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
}

.score-card {
  .score-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: var(--space-md);
    
    h3 {
      font-size: 1rem;
      font-weight: 600;
      margin: 0;
    }
    
    .score-badge {
      padding: 4px 12px;
      border-radius: 20px;
      font-size: 0.75rem;
      font-weight: 600;
    }
  }
  
  .score-value {
    text-align: center;
    
    .number {
      font-size: 3rem;
      font-weight: 700;
      color: var(--color-primary);
    }
    
    .unit {
      font-size: 1rem;
      color: var(--color-text-muted);
    }
  }

  .start-interview-button {
    width: 100%;
    margin-top: var(--space-md);
  }
}

.radar-card {
  padding: var(--space-md);
}

.analysis-card {
  h3 {
    display: flex;
    align-items: center;
    gap: var(--space-sm);
    font-size: 1rem;
    font-weight: 600;
    margin: 0 0 var(--space-md);
  }
}

.analysis-grid {
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
}

.analysis-item {
  .item-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: var(--space-xs);
    
    .label {
      font-weight: 500;
    }
    
    .score {
      font-weight: 600;
      color: var(--color-primary);
    }
  }
  
  .item-details {
    margin-top: var(--space-sm);
    display: flex;
    flex-direction: column;
    gap: var(--space-xs);
    
    .detail-row {
      display: flex;
      justify-content: space-between;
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
    }
  }
}

.suggestions-card {
  h3 {
    display: flex;
    align-items: center;
    gap: var(--space-sm);
    font-size: 1rem;
    font-weight: 600;
    margin: 0 0 var(--space-md);
  }
}

.suggestions-content {
  .suggestion-item {
    display: flex;
    gap: var(--space-sm);
    padding: var(--space-sm) 0;
    border-bottom: 1px solid var(--color-border);
    
    &:last-child {
      border-bottom: none;
    }
    
    .index {
      display: flex;
      align-items: center;
      justify-content: center;
      width: 24px;
      height: 24px;
      background: var(--color-primary);
      color: white;
      border-radius: 50%;
      font-size: 0.75rem;
      font-weight: 600;
      flex-shrink: 0;
    }
    
    .text {
      font-size: 0.875rem;
      line-height: 1.5;
    }
  }
  
  .suggestion-category {
    margin-bottom: var(--space-md);
    
    h4 {
      font-size: 0.875rem;
      font-weight: 600;
      margin: 0 0 var(--space-xs);
      color: var(--color-primary);
    }
    
    ul {
      margin: 0;
      padding-left: var(--space-lg);
      
      li {
        font-size: 0.875rem;
        margin-bottom: var(--space-xs);
      }
    }
  }

  .suggestions-empty-state {
    padding: var(--space-sm) 0;

    .empty-title {
      margin: 0 0 var(--space-xs);
      font-size: 0.9375rem;
      font-weight: 600;
      color: var(--color-text);
    }

    .empty-description {
      margin: 0;
      font-size: 0.875rem;
      line-height: 1.6;
      color: var(--color-text-muted);
    }
  }
}

// 空状态
.empty-state,
.empty-result {
  grid-column: 1 / -1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: var(--space-md);
  min-height: 260px;
  text-align: center;
  padding: var(--space-2xl);
  border: 1px dashed var(--color-border);
  border-radius: $radius-xl;
  background: rgba(255, 255, 255, 0.72);
  
  .empty-icon {
    width: 48px;
    height: 48px;
    color: var(--color-text-muted);
    margin-bottom: var(--space-md);
  }
  
  p {
    color: var(--color-text-muted);
    margin: 0;
    
    &.hint {
      font-size: 0.75rem;
      margin-top: var(--space-sm);
    }
  }
}

// 图标
.icon-sm {
  width: 16px;
  height: 16px;
}

.icon-md {
  width: 20px;
  height: 20px;
}

// 卡片
.card {
  background: white;
  border-radius: 12px;
  padding: var(--space-lg);
  box-shadow: var(--shadow-md);
}

// 响应式
@media (max-width: 1024px) {
  .form-layout {
    grid-template-columns: 1fr;
  }
  
  .match-section {
    position: static;
  }
}

@media (max-width: 768px) {
  .page-header {
    flex-direction: column;
    
    .header-actions {
      width: 100%;
      display: flex;
      gap: var(--space-sm);
      
      .el-button {
        flex: 1;
      }
    }
  }
  
  .form-row {
    flex-direction: column;
    
    .range-separator {
      display: none;
    }
  }
}
</style>
