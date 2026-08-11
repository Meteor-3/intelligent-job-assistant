<script setup>
import { ref, reactive, computed, onMounted, onBeforeUnmount, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  ArrowLeft,
  Check,
  Loading,
  Delete,
  Document,
  Download,
  Plus,
  Upload
} from '@element-plus/icons-vue'
import {
  getResume,
  getResumeContent,
  createResume,
  correctResume,
  exportResumePdf
} from '@/api/resume'
import { useResumeAssistant } from '@/composables/useResumeAssistant'
import ResumeAssistantSidebar from '@/components/resume/ResumeAssistantSidebar.vue'
import { useResumeUpload } from '@/composables/useResumeUpload'
import { getShanghaiTodayCompact } from '@/utils/datetime'

const route = useRoute()
const router = useRouter()

// ==================== 模式识别 ====================
const isCreateMode = computed(() => route.path === '/resume/create')
const resumeId = computed(() => {
  const id = route.params.id
  return id ? Number(id) : null
})

// ==================== 移动端侧栏折叠状态 ====================
const mobileSidebarCollapsed = ref(true)
const assistantDockRef = ref(null)
const editorContentWrapperRef = ref(null)
const isAssistantSidebarFixed = ref(false)
const assistantSidebarStyle = ref({})
let assistantSidebarFrame = null

function toggleMobileSidebar() {
  mobileSidebarCollapsed.value = !mobileSidebarCollapsed.value
}

function resetAssistantSidebarPosition() {
  isAssistantSidebarFixed.value = false
  assistantSidebarStyle.value = {}
}

function getCssPixelVariable(name, fallback) {
  const value = window.getComputedStyle(document.documentElement).getPropertyValue(name).trim()
  const parsed = Number.parseFloat(value)
  return Number.isFinite(parsed) ? parsed : fallback
}

function updateAssistantSidebarPosition() {
  const dock = assistantDockRef.value
  const wrapper = editorContentWrapperRef.value
  if (!dock || !wrapper || window.innerWidth <= 768) {
    resetAssistantSidebarPosition()
    return
  }

  const dockRect = dock.getBoundingClientRect()
  const wrapperRect = wrapper.getBoundingClientRect()
  const topOffset = getCssPixelVariable('--header-height', 64) + getCssPixelVariable('--space-lg', 24)
  const bottomGap = getCssPixelVariable('--space-lg', 24)
  const availableHeight = window.innerHeight - topOffset - bottomGap

  if (wrapperRect.top > topOffset) {
    resetAssistantSidebarPosition()
    return
  }

  isAssistantSidebarFixed.value = true
  assistantSidebarStyle.value = {
    position: 'fixed',
    left: `${dockRect.left}px`,
    top: `${topOffset}px`,
    width: `${dockRect.width}px`,
    height: `${availableHeight}px`,
    maxHeight: `${availableHeight}px`,
    zIndex: '10'
  }
}

function scheduleAssistantSidebarPositionUpdate() {
  if (assistantSidebarFrame !== null) return

  assistantSidebarFrame = window.requestAnimationFrame(() => {
    assistantSidebarFrame = null
    updateAssistantSidebarPosition()
  })
}

// ==================== 页面状态 ====================
const loading = ref(false)
const saving = ref(false)
const exporting = ref(false)
const resume = ref(null)
const rawContent = ref('')
const importFileInputRef = ref(null)

// 简历标题（顶部可编辑）
const resumeTitle = ref('我的简历')

// ==================== 折叠面板 ====================
const activeCollapse = ref([
  'basic',
  'target',
  'advantage',
  'education',
  'work',
  'projects',
  'skills',
  'extra'
])

// ==================== 编辑表单（camelCase） ====================
const form = reactive({
  name: '',
  email: '',
  phone: '',
  location: '',
  jobTarget: {
    position: '',
    city: '',
    salary: '',
    jobType: ''
  },
  summary: '',
  skills: [],
  workExperience: [],
  education: [],
  projects: [],
  certifications: [],
  languages: [],
  awards: []
})

// ==================== 临时输入状态 ====================
const newSkill = ref('')

const newWork = reactive({
  company: '',
  position: '',
  duration: '',
  description: ''
})

const newEducation = reactive({
  school: '',
  degree: '',
  major: '',
  duration: []
})

const newProject = reactive({
  name: '',
  role: '',
  duration: '',
  description: '',
  result: '',
  technologies: []
})

const newTech = ref('')

const newCertification = ref('')
const newLanguage = ref('')
const newAward = ref('')

const hasEducationDraft = computed(() => {
  return !!(
    newEducation.school.trim() ||
    newEducation.degree.trim() ||
    newEducation.major.trim() ||
    newEducation.duration.length
  )
})

const canCommitEducationDraft = computed(() => {
  return !!(newEducation.school.trim() && newEducation.degree.trim())
})

const hasWorkDraft = computed(() => {
  return !!(
    newWork.company.trim() ||
    newWork.position.trim() ||
    newWork.duration.trim() ||
    newWork.description.trim()
  )
})

const canCommitWorkDraft = computed(() => {
  return !!(newWork.company.trim() && newWork.position.trim())
})

const hasProjectDraft = computed(() => {
  return !!(
    newProject.name.trim() ||
    newProject.role.trim() ||
    newProject.duration.trim() ||
    newProject.description.trim() ||
    newProject.result.trim() ||
    newProject.technologies.length
  )
})

const canCommitProjectDraft = computed(() => {
  return !!newProject.name.trim()
})

const assistantForm = computed(() => ({
  ...form,
  education: canCommitEducationDraft.value
    ? [
      ...form.education,
      {
        school: newEducation.school.trim(),
        degree: newEducation.degree.trim(),
        major: newEducation.major.trim(),
        duration: formatMonthRange(newEducation.duration)
      }
    ]
    : form.education,
  workExperience: canCommitWorkDraft.value
    ? [
      ...form.workExperience,
      {
        company: newWork.company.trim(),
        position: newWork.position.trim(),
        duration: newWork.duration.trim(),
        description: newWork.description.trim()
      }
    ]
    : form.workExperience,
  projects: canCommitProjectDraft.value
    ? [
      ...form.projects,
      {
        name: newProject.name.trim(),
        role: newProject.role.trim(),
        duration: newProject.duration.trim(),
        description: newProject.description.trim(),
        result: newProject.result.trim(),
        technologies: [...newProject.technologies]
      }
    ]
    : form.projects
}))

const {
  mode: assistantMode,
  canUseAi,
  aiLoading,
  aiResult,
  aiError,
  showDirtyTip,
  runHealthCheck,
  targetedContext,
  loadTargetedContext,
  runTargetedOptimize
} = useResumeAssistant(
  assistantForm,
  resume
)

const {
  uploading: importing,
  uploadProgress: importUploadProgress,
  processingProgress: importProcessingProgress,
  processingMessage: importProcessingMessage,
  processingStatus: importProcessingStatus,
  currentResumeId: importedResumeId,
  acceptString: importAcceptString,
  startUpload: startImportUpload,
  reset: resetImport
} = useResumeUpload({
  onSuccess: handleImportSuccess,
  onError: () => {
    ElMessage.error('导入失败')
  }
})

const importProgress = computed(() => {
  return importProcessingStatus.value === 'uploading'
    ? importUploadProgress.value
    : importProcessingProgress.value
})

const jobTypeOptions = [
  { label: '全职', value: '全职' },
  { label: '实习', value: '实习' },
  { label: '校招', value: '校招' },
  { label: '社招', value: '社招' },
  { label: '兼职', value: '兼职' }
]

// ==================== 初始化 ====================
onMounted(async () => {
  if (isCreateMode.value) {
    await handleCreate()
  } else if (resumeId.value) {
    await fetchResume()
  } else {
    ElMessage.error('无效的简历 ID')
    router.push('/resume')
  }

  if (route.query?.matchId) {
    await loadTargetedContext(route.query.jobId, route.query.matchId)
  }

  await nextTick()
  updateAssistantSidebarPosition()
  window.addEventListener('scroll', scheduleAssistantSidebarPositionUpdate, { passive: true })
  window.addEventListener('resize', scheduleAssistantSidebarPositionUpdate)
})

onBeforeUnmount(() => {
  window.removeEventListener('scroll', scheduleAssistantSidebarPositionUpdate)
  window.removeEventListener('resize', scheduleAssistantSidebarPositionUpdate)

  if (assistantSidebarFrame !== null) {
    window.cancelAnimationFrame(assistantSidebarFrame)
  }
})

// ==================== 创建模式 ====================
async function handleCreate() {
  loading.value = true
  try {
    const result = await createResume(resumeTitle.value)
    if (result?.id) {
      await router.replace({ path: `/resume/${result.id}/edit`, query: route.query })
      await fetchResume(result.id)
    } else {
      throw new Error('创建简历失败：未返回 ID')
    }
  } catch (error) {
    console.error('创建简历失败:', error)
    ElMessage.error('创建简历失败，请重试')
    loading.value = false
  }
}

// ==================== 加载简历数据 ====================
async function fetchResume(targetResumeId = resumeId.value) {
  loading.value = true
  try {
    const result = await getResume(targetResumeId)
    resume.value = result

    // 设置标题
    resumeTitle.value = result.title || result.originalFilename || '我的简历'

    // 填充表单：优先 correctedData，其次 parsedData
    const data = result.correctedData || result.parsedData
    if (data) {
      fillForm(data)
    }

    // 如果是上传来源，获取原始内容
    if (result.source === 'upload') {
      try {
        const content = await getResumeContent(targetResumeId)
        rawContent.value = content?.rawContent || ''
      } catch (e) {
        console.warn('获取原始内容失败:', e)
      }
    }
  } catch (error) {
    console.error('获取简历失败:', error)
    ElMessage.error('获取简历失败')
    router.push('/resume')
  } finally {
    loading.value = false
  }
}

function fillForm(data) {
  if (!data) return
  form.name = data.name || ''
  form.email = data.email || ''
  form.phone = data.phone || ''
  form.location = data.location || ''
  form.jobTarget = {
    position: data.jobTarget?.position || data.targetPosition || '',
    city: data.jobTarget?.city || data.targetCity || '',
    salary: data.jobTarget?.salary || data.expectedSalary || '',
    jobType: data.jobTarget?.jobType || data.jobTarget?.availability || data.availability || ''
  }
  form.summary = data.summary || ''
  form.skills = Array.isArray(data.skills) ? [...data.skills] : []
  form.workExperience = Array.isArray(data.workExperience) ? [...data.workExperience.map(w => ({ ...w }))] : []
  form.education = Array.isArray(data.education) ? [...data.education.map(e => ({ ...e }))] : []
  form.projects = Array.isArray(data.projects)
    ? [...data.projects.map(p => ({
      ...p,
      role: p.role || '',
      duration: p.duration || '',
      result: p.result || '',
      technologies: Array.isArray(p.technologies) ? [...p.technologies] : []
    }))]
    : []
  form.certifications = Array.isArray(data.certifications) ? [...data.certifications] : []
  form.languages = Array.isArray(data.languages) ? [...data.languages] : []
  form.awards = Array.isArray(data.awards) ? [...data.awards] : []
}

// ==================== 表单操作：技能 ====================
function addSkill() {
  const skill = newSkill.value.trim()
  if (skill && !form.skills.includes(skill)) {
    form.skills.push(skill)
  }
  newSkill.value = ''
}

function removeSkill(index) {
  form.skills.splice(index, 1)
}

function formatMonthRange(range) {
  return Array.isArray(range) && range.length === 2
    ? range.filter(Boolean).join(' - ')
    : ''
}

// ==================== 表单操作：工作经历 ====================
function addWork() {
  if (!newWork.company.trim() || !newWork.position.trim()) {
    ElMessage.warning('请先填写公司 / 组织和职位 / 角色')
    return
  }

  form.workExperience.push({
    company: newWork.company.trim(),
    position: newWork.position.trim(),
    duration: newWork.duration.trim(),
    description: newWork.description.trim()
  })
  newWork.company = ''
  newWork.position = ''
  newWork.duration = ''
  newWork.description = ''
}

function removeWork(index) {
  form.workExperience.splice(index, 1)
}

// ==================== 表单操作：教育经历 ====================
function addEducation() {
  if (!newEducation.school.trim() || !newEducation.degree.trim()) {
    ElMessage.warning('请先填写学校和学历 / 学位')
    return
  }

  form.education.push({
    school: newEducation.school.trim(),
    degree: newEducation.degree.trim(),
    major: newEducation.major.trim(),
    duration: formatMonthRange(newEducation.duration)
  })
  newEducation.school = ''
  newEducation.degree = ''
  newEducation.major = ''
  newEducation.duration = []
}

function removeEducation(index) {
  form.education.splice(index, 1)
}

// ==================== 表单操作：项目经历 ====================
function addTech() {
  const tech = newTech.value.trim()
  if (tech && !newProject.technologies.includes(tech)) {
    newProject.technologies.push(tech)
  }
  newTech.value = ''
}

function removeTech(index) {
  newProject.technologies.splice(index, 1)
}

function addProject() {
  if (!newProject.name.trim()) {
    ElMessage.warning('请先填写项目名称')
    return
  }

  form.projects.push({
    name: newProject.name.trim(),
    role: newProject.role.trim(),
    duration: newProject.duration.trim(),
    description: newProject.description.trim(),
    result: newProject.result.trim(),
    technologies: [...newProject.technologies]
  })
  newProject.name = ''
  newProject.role = ''
  newProject.duration = ''
  newProject.description = ''
  newProject.result = ''
  newProject.technologies = []
}

function removeProject(index) {
  form.projects.splice(index, 1)
}

// ==================== 表单操作：其他 ====================
function addCertification() {
  const cert = newCertification.value.trim()
  if (cert && !form.certifications.includes(cert)) {
    form.certifications.push(cert)
  }
  newCertification.value = ''
}

function removeCertification(index) {
  form.certifications.splice(index, 1)
}

function addLanguage() {
  const lang = newLanguage.value.trim()
  if (lang && !form.languages.includes(lang)) {
    form.languages.push(lang)
  }
  newLanguage.value = ''
}

function removeLanguage(index) {
  form.languages.splice(index, 1)
}

function addAward() {
  const award = newAward.value.trim()
  if (award && !form.awards.includes(award)) {
    form.awards.push(award)
  }
  newAward.value = ''
}

function removeAward(index) {
  form.awards.splice(index, 1)
}

function commitPendingSectionDrafts() {
  if (hasEducationDraft.value) {
    if (!canCommitEducationDraft.value) {
      ElMessage.warning('请补全教育背景的学校和学历 / 学位，或清空该草稿')
      return false
    }
    addEducation()
  }

  if (hasWorkDraft.value) {
    if (!canCommitWorkDraft.value) {
      ElMessage.warning('请补全工作 / 实习经历的公司 / 组织和职位 / 角色，或清空该草稿')
      return false
    }
    addWork()
  }

  if (hasProjectDraft.value) {
    if (!canCommitProjectDraft.value) {
      ElMessage.warning('请补全项目名称，或清空该草稿')
      return false
    }
    addProject()
  }

  return true
}

// ==================== 保存 ====================
async function handleSave() {
  if (!resumeId.value) return false
  if (!commitPendingSectionDrafts()) return false
  saving.value = true
  try {
    const correctedData = {
      name: form.name,
      email: form.email,
      phone: form.phone,
      location: form.location,
      jobTarget: form.jobTarget,
      summary: form.summary,
      skills: form.skills,
      workExperience: form.workExperience,
      education: form.education,
      projects: form.projects,
      certifications: form.certifications,
      languages: form.languages,
      awards: form.awards
    }
    await correctResume(resumeId.value, correctedData, resumeTitle.value)
    ElMessage.success('保存成功')
    // 刷新简历数据以获取最新状态
    await fetchResume()
    return true
  } catch (error) {
    console.error('保存失败:', error)
    ElMessage.error('保存失败')
    return false
  } finally {
    saving.value = false
  }
}

// ==================== 导出 PDF ====================
async function handleExportPdf() {
  if (!resumeId.value) return
  exporting.value = true
  try {
    const blob = await exportResumePdf(resumeId.value)
    const url = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    const fileName = `简历_${resumeTitle.value}_${getShanghaiTodayCompact()}.pdf`
    link.href = url
    link.download = fileName
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    window.URL.revokeObjectURL(url)
    ElMessage.success('PDF 导出成功')
  } catch (error) {
    console.error('导出 PDF 失败:', error)
    ElMessage.error('导出 PDF 失败')
  } finally {
    exporting.value = false
  }
}

// ==================== 从文件导入 ====================
function openImportFileDialog() {
  importFileInputRef.value?.click()
}

async function handleImportFileChange(event) {
  const rawFile = event.target.files?.[0]
  event.target.value = ''

  if (!rawFile) return

  resetImport()
  await startImportUpload(rawFile)
}

async function handleImportSuccess(resumeId) {
  const targetResumeId = resumeId || importedResumeId.value
  if (!targetResumeId) return

  try {
    const result = await getResume(targetResumeId)
    const data = result?.parsedData
    if (!data) {
      throw new Error('未获取到解析结果')
    }

    if (hasContent.value) {
      await ElMessageBox.confirm(
        '当前表单已有内容，是否覆盖当前内容？',
        '确认导入',
        {
          confirmButtonText: '覆盖',
          cancelButtonText: '保留',
          type: 'warning'
        }
      )
    }

    fillForm(data)
    ElMessage.success('导入成功')
  } catch (error) {
    if (error === 'cancel' || error === 'close' || error?.action === 'cancel' || error?.action === 'close') {
      ElMessage.info('已保留当前内容')
      return
    }

    console.error('导入简历失败:', error)
    ElMessage.error('导入失败')
  }
}

// ==================== 返回列表 ====================
function goBack() {
  if (route.query?.matchId && route.query?.jobId) {
    router.push(`/jobs/${route.query.jobId}/match?matchId=${route.query.matchId}`)
    return
  }
  router.push('/resume')
}

async function handleHealthCheck() {
  await runHealthCheck(resumeId.value, handleSave)
}

async function handleTargetedOptimize() {
  await runTargetedOptimize(resumeId.value, handleSave)
}

async function handleAssistantNavigate(moduleName) {
  if (!activeCollapse.value.includes(moduleName)) {
    activeCollapse.value = [...activeCollapse.value, moduleName]
  }

  await nextTick()

  const target = document.getElementById(`resume-section-${moduleName}`)
  if (!target) return

  target.scrollIntoView({ behavior: 'smooth', block: 'center' })
  target.classList.add('highlight-section')
  window.setTimeout(() => {
    target.classList.remove('highlight-section')
  }, 2000)
}

// ==================== 是否有数据（用于导出按钮状态） ====================
const hasContent = computed(() => {
  return !!(form.name || form.email || form.phone || form.summary ||
    form.jobTarget.position || form.jobTarget.city ||
    form.skills.length || form.workExperience.length ||
    form.education.length || form.projects.length ||
    form.certifications.length || form.languages.length || form.awards.length)
})

// ==================== 是否显示来源信息区 ====================
const showSourceInfo = computed(() => {
  return resume.value?.source === 'upload' && !!rawContent.value
})
</script>

<template>
  <div class="resume-editor-view">
    <!-- 顶部操作栏 -->
    <div class="editor-header action-bar">
      <el-button
        text
        @click="goBack"
      >
        <el-icon class="mr-2">
          <ArrowLeft />
        </el-icon>
        返回列表
      </el-button>

      <div class="header-title">
        <el-input
          v-model="resumeTitle"
          class="title-input"
          placeholder="简历标题"
        />
      </div>

      <div class="header-actions">
        <el-button
          type="primary"
          :loading="saving"
          @click="handleSave"
        >
          <el-icon class="mr-2">
            <Check />
          </el-icon>
          保存
        </el-button>
        <el-button
          :loading="exporting"
          :disabled="!hasContent"
          @click="handleExportPdf"
        >
          <el-icon class="mr-2">
            <Download />
          </el-icon>
          导出PDF
        </el-button>
        <el-button
          :loading="importing"
          @click="openImportFileDialog"
        >
          <el-icon class="mr-2">
            <Upload />
          </el-icon>
          从文件导入
        </el-button>
        <input
          ref="importFileInputRef"
          class="sr-only"
          type="file"
          :accept="importAcceptString"
          @change="handleImportFileChange"
        >
      </div>
    </div>

    <div
      ref="editorContentWrapperRef"
      class="editor-content-wrapper"
    >
      <!-- 加载中 -->
      <div
        v-if="loading"
        class="loading-container layout-main"
      >
        <el-icon
          class="is-loading"
          :size="48"
        >
          <Loading />
        </el-icon>
        <p>加载中...</p>
      </div>

      <!-- 编辑区域 -->
      <div
        v-else
        class="editor-body layout-main"
      >
        <div
          v-if="importProcessingStatus && importProcessingStatus !== 'success'"
          class="import-progress-card"
        >
          <div class="import-progress-header">
            <el-icon class="is-loading">
              <Loading />
            </el-icon>
            <span>{{ importProcessingMessage || '正在导入...' }}</span>
          </div>
          <el-progress
            :percentage="importProgress"
            :stroke-width="8"
            :status="importProcessingStatus === 'error' ? 'exception' : undefined"
          />
        </div>

        <el-collapse v-model="activeCollapse">
          <!-- 基本信息 -->
          <el-collapse-item
            id="resume-section-basic"
            title="基本信息"
            name="basic"
          >
            <div class="section-body">
              <el-row :gutter="16">
                <el-col :span="12">
                  <el-form-item label="姓名">
                    <el-input
                      v-model="form.name"
                      placeholder="请输入姓名"
                    />
                  </el-form-item>
                </el-col>
                <el-col :span="12">
                  <el-form-item label="电话">
                    <el-input
                      v-model="form.phone"
                      placeholder="请输入电话"
                    />
                  </el-form-item>
                </el-col>
              </el-row>
              <el-row :gutter="16">
                <el-col :span="12">
                  <el-form-item label="邮箱">
                    <el-input
                      v-model="form.email"
                      placeholder="请输入邮箱"
                    />
                  </el-form-item>
                </el-col>
                <el-col :span="12">
                  <el-form-item label="所在地">
                    <el-input
                      v-model="form.location"
                      placeholder="请输入所在地"
                    />
                  </el-form-item>
                </el-col>
              </el-row>
            </div>
          </el-collapse-item>

          <!-- 求职意向 -->
          <el-collapse-item
            id="resume-section-target"
            title="求职意向"
            name="target"
          >
            <div class="section-body">
              <el-row :gutter="16">
                <el-col :span="12">
                  <el-form-item label="期望职位">
                    <el-input
                      v-model="form.jobTarget.position"
                      placeholder="如：前端开发工程师、Java 后端开发"
                    />
                  </el-form-item>
                </el-col>
                <el-col :span="12">
                  <el-form-item label="期望城市">
                    <el-input
                      v-model="form.jobTarget.city"
                      placeholder="如：上海、杭州、深圳"
                    />
                  </el-form-item>
                </el-col>
              </el-row>
              <el-row :gutter="16">
                <el-col :span="12">
                  <el-form-item label="期望薪资">
                    <el-input
                      v-model="form.jobTarget.salary"
                      placeholder="如：8k-12k，可选"
                    />
                  </el-form-item>
                </el-col>
                <el-col :span="12">
                  <el-form-item label="求职类型">
                    <el-select
                      v-model="form.jobTarget.jobType"
                      placeholder="请选择求职类型"
                      clearable
                      class="full-width"
                    >
                      <el-option
                        v-for="item in jobTypeOptions"
                        :key="item.value"
                        :label="item.label"
                        :value="item.value"
                      />
                    </el-select>
                  </el-form-item>
                </el-col>
              </el-row>
            </div>
          </el-collapse-item>

          <!-- 个人优势 -->
          <el-collapse-item
            id="resume-section-advantage"
            title="个人优势"
            name="advantage"
          >
            <div class="section-body">
              <el-form-item label="优势摘要">
                <el-input
                  v-model="form.summary"
                  type="textarea"
                  :rows="4"
                  placeholder="用 2-3 句话概括你的求职方向、核心技能和代表经历，尽量避免空泛描述"
                />
              </el-form-item>
            </div>
          </el-collapse-item>

          <!-- 教育背景 -->
          <el-collapse-item
            id="resume-section-education"
            title="教育背景"
            name="education"
          >
            <div class="section-body">
              <div
                v-if="!form.education.length"
                class="empty-section"
              >
                添加教育背景后，系统会按学校、学历、专业和在校时间展示。
              </div>
              <div class="item-list">
                <div
                  v-for="(edu, index) in form.education"
                  :key="index"
                  class="item-card"
                >
                  <div class="item-header">
                    <div class="item-meta">
                      <span class="item-title">{{ edu.school }}</span>
                      <span class="item-subtitle">{{ edu.degree }}</span>
                      <span
                        v-if="edu.major || edu.duration"
                        class="item-duration"
                      >
                        {{ [edu.major, edu.duration].filter(Boolean).join(' | ') }}
                      </span>
                    </div>
                    <el-button
                      type="danger"
                      text
                      @click="removeEducation(index)"
                    >
                      <el-icon><Delete /></el-icon>
                    </el-button>
                  </div>
                </div>
              </div>

              <div class="add-form">
                <h4 class="add-form-title">
                  添加教育背景
                </h4>
                <el-row :gutter="16">
                  <el-col :span="12">
                    <el-form-item label="学校">
                      <el-input
                        v-model="newEducation.school"
                        placeholder="学校名称"
                      />
                    </el-form-item>
                  </el-col>
                  <el-col :span="12">
                    <el-form-item label="学历 / 学位">
                      <el-input
                        v-model="newEducation.degree"
                        placeholder="如：本科、硕士、学士"
                      />
                    </el-form-item>
                  </el-col>
                </el-row>
                <el-row :gutter="16">
                  <el-col :span="12">
                    <el-form-item label="专业">
                      <el-input
                        v-model="newEducation.major"
                        placeholder="专业名称"
                      />
                    </el-form-item>
                  </el-col>
                  <el-col :span="12">
                    <el-form-item label="在校时间">
                      <el-date-picker
                        v-model="newEducation.duration"
                        type="monthrange"
                        range-separator="至"
                        start-placeholder="入学月份"
                        end-placeholder="毕业月份"
                        value-format="YYYY.MM"
                        class="full-width"
                      />
                    </el-form-item>
                  </el-col>
                </el-row>
                <el-button
                  type="primary"
                  @click="addEducation"
                >
                  <el-icon class="mr-2">
                    <Plus />
                  </el-icon>
                  添加教育背景
                </el-button>
              </div>
            </div>
          </el-collapse-item>

          <!-- 工作 / 实习经历 -->
          <el-collapse-item
            id="resume-section-work"
            title="工作 / 实习经历"
            name="work"
          >
            <div class="section-body">
              <div
                v-if="!form.workExperience.length"
                class="empty-section"
              >
                添加实习、工作、校园组织等经历，重点写清职责和可量化成果。
              </div>
              <div class="item-list">
                <div
                  v-for="(work, index) in form.workExperience"
                  :key="index"
                  class="item-card"
                >
                  <div class="item-header">
                    <div class="item-meta">
                      <span class="item-title">{{ work.company }}</span>
                      <span class="item-subtitle">{{ work.position }}</span>
                      <span
                        v-if="work.duration"
                        class="item-duration"
                      >{{ work.duration }}</span>
                    </div>
                    <el-button
                      type="danger"
                      text
                      @click="removeWork(index)"
                    >
                      <el-icon><Delete /></el-icon>
                    </el-button>
                  </div>
                  <p
                    v-if="work.description"
                    class="item-desc"
                  >
                    {{ work.description }}
                  </p>
                </div>
              </div>

              <div class="add-form work-add-form">
                <h4 class="add-form-title">
                  添加工作 / 实习经历
                </h4>
                <el-row :gutter="16">
                  <el-col :span="12">
                    <el-form-item label="公司 / 组织">
                      <el-input
                        v-model="newWork.company"
                        placeholder="公司、组织或实习单位"
                      />
                    </el-form-item>
                  </el-col>
                  <el-col :span="12">
                    <el-form-item label="职位 / 角色">
                      <el-input
                        v-model="newWork.position"
                        placeholder="职位、岗位或承担角色"
                      />
                    </el-form-item>
                  </el-col>
                </el-row>
                <el-form-item label="时间段">
                  <el-input
                    v-model="newWork.duration"
                    placeholder="如：2020.06 - 2023.08"
                  />
                </el-form-item>
                <el-form-item label="工作职责与成果">
                  <el-input
                    v-model="newWork.description"
                    type="textarea"
                    :rows="3"
                    placeholder="描述你负责的工作、使用的方法或工具，以及可量化的结果"
                  />
                </el-form-item>
                <el-button
                  type="primary"
                  @click="addWork"
                >
                  <el-icon class="mr-2">
                    <Plus />
                  </el-icon>
                  添加工作 / 实习经历
                </el-button>
              </div>
            </div>
          </el-collapse-item>

          <!-- 项目经历 -->
          <el-collapse-item
            id="resume-section-projects"
            title="项目经历"
            name="projects"
          >
            <div class="section-body">
              <div
                v-if="!form.projects.length"
                class="empty-section"
              >
                添加课程设计、毕业设计、实战项目或比赛项目，突出你的角色、技术和结果。
              </div>
              <div class="item-list">
                <div
                  v-for="(project, index) in form.projects"
                  :key="index"
                  class="item-card"
                >
                  <div class="item-header">
                    <div class="item-meta">
                      <span class="item-title">{{ project.name }}</span>
                      <span
                        v-if="project.role"
                        class="item-subtitle"
                      >{{ project.role }}</span>
                      <span
                        v-if="project.duration"
                        class="item-duration"
                      >{{ project.duration }}</span>
                    </div>
                    <el-button
                      type="danger"
                      text
                      @click="removeProject(index)"
                    >
                      <el-icon><Delete /></el-icon>
                    </el-button>
                  </div>
                  <p
                    v-if="project.description"
                    class="item-desc"
                  >
                    {{ project.description }}
                  </p>
                  <p
                    v-if="project.result"
                    class="item-desc result-desc"
                  >
                    成果：{{ project.result }}
                  </p>
                  <div
                    v-if="project.technologies?.length"
                    class="tech-tags"
                  >
                    <el-tag
                      v-for="(tech, i) in project.technologies"
                      :key="i"
                      size="small"
                      type="info"
                    >
                      {{ tech }}
                    </el-tag>
                  </div>
                </div>
              </div>

              <div class="add-form">
                <h4 class="add-form-title">
                  添加项目
                </h4>
                <el-row :gutter="16">
                  <el-col :span="12">
                    <el-form-item label="项目名称">
                      <el-input
                        v-model="newProject.name"
                        placeholder="项目名称"
                      />
                    </el-form-item>
                  </el-col>
                  <el-col :span="12">
                    <el-form-item label="项目角色">
                      <el-input
                        v-model="newProject.role"
                        placeholder="如：负责人、前端开发、核心成员"
                      />
                    </el-form-item>
                  </el-col>
                </el-row>
                <el-form-item label="项目时间">
                  <el-input
                    v-model="newProject.duration"
                    placeholder="如：2023.09 - 2024.03"
                  />
                </el-form-item>
                <el-form-item label="负责内容">
                  <el-input
                    v-model="newProject.description"
                    type="textarea"
                    :rows="3"
                    placeholder="描述项目背景、你负责的模块、技术选型和关键实现"
                  />
                </el-form-item>
                <el-form-item label="项目成果">
                  <el-input
                    v-model="newProject.result"
                    type="textarea"
                    :rows="2"
                    placeholder="写清结果或影响，如性能提升、上线使用、获奖、完成论文/答辩等"
                  />
                </el-form-item>
                <el-form-item label="使用技术">
                  <div class="tech-input">
                    <el-tag
                      v-for="(tech, i) in newProject.technologies"
                      :key="i"
                      closable
                      size="small"
                      @close="removeTech(i)"
                    >
                      {{ tech }}
                    </el-tag>
                    <el-input
                      v-model="newTech"
                      placeholder="输入技术后按回车"
                      @keyup.enter="addTech"
                    />
                  </div>
                </el-form-item>
                <el-button
                  type="primary"
                  @click="addProject"
                >
                  <el-icon class="mr-2">
                    <Plus />
                  </el-icon>
                  添加项目
                </el-button>
              </div>
            </div>
          </el-collapse-item>

          <!-- 专业技能 -->
          <el-collapse-item
            id="resume-section-skills"
            title="专业技能"
            name="skills"
          >
            <div class="section-body">
              <div
                v-if="!form.skills.length"
                class="empty-section"
              >
                添加与目标岗位直接相关的技能，例如语言、框架、工具、数据库或业务能力。
              </div>
              <div class="tag-list">
                <el-tag
                  v-for="(skill, index) in form.skills"
                  :key="index"
                  closable
                  @close="removeSkill(index)"
                >
                  {{ skill }}
                </el-tag>
              </div>
              <div class="add-input-row">
                <el-input
                  v-model="newSkill"
                  placeholder="输入技能后按回车添加，如 Vue、Spring Boot、MySQL"
                  @keyup.enter="addSkill"
                />
                <el-button @click="addSkill">
                  <el-icon><Plus /></el-icon>
                </el-button>
              </div>
            </div>
          </el-collapse-item>

          <!-- 证书与语言 -->
          <el-collapse-item
            id="resume-section-extra"
            title="证书与语言 / 附加信息"
            name="extra"
          >
            <div class="section-body">
              <!-- 证书 -->
              <div class="sub-section">
                <h4 class="sub-section-title">
                  证书
                </h4>
                <div
                  v-if="!form.certifications.length"
                  class="empty-section small"
                >
                  可填写四六级、软考、教师资格、职业资格证等。
                </div>
                <div class="tag-list">
                  <el-tag
                    v-for="(cert, index) in form.certifications"
                    :key="index"
                    closable
                    @close="removeCertification(index)"
                  >
                    {{ cert }}
                  </el-tag>
                </div>
                <div class="add-input-row">
                  <el-input
                    v-model="newCertification"
                    placeholder="输入证书名称后按回车添加"
                    @keyup.enter="addCertification"
                  />
                  <el-button @click="addCertification">
                    <el-icon><Plus /></el-icon>
                  </el-button>
                </div>
              </div>

              <!-- 语言能力 -->
              <div class="sub-section">
                <h4 class="sub-section-title">
                  语言能力
                </h4>
                <div
                  v-if="!form.languages.length"
                  class="empty-section small"
                >
                  可填写英语 CET-4/CET-6、雅思、托福或其他语言能力。
                </div>
                <div class="tag-list">
                  <el-tag
                    v-for="(lang, index) in form.languages"
                    :key="index"
                    closable
                    @close="removeLanguage(index)"
                  >
                    {{ lang }}
                  </el-tag>
                </div>
                <div class="add-input-row">
                  <el-input
                    v-model="newLanguage"
                    placeholder="输入语言后按回车添加"
                    @keyup.enter="addLanguage"
                  />
                  <el-button @click="addLanguage">
                    <el-icon><Plus /></el-icon>
                  </el-button>
                </div>
              </div>

              <!-- 奖项 / 附加信息 -->
              <div class="sub-section">
                <h4 class="sub-section-title">
                  奖项 / 附加信息
                </h4>
                <div
                  v-if="!form.awards.length"
                  class="empty-section small"
                >
                  可填写竞赛奖项、奖学金、优秀干部、论文、专利或其他亮点。
                </div>
                <div class="tag-list">
                  <el-tag
                    v-for="(award, index) in form.awards"
                    :key="index"
                    closable
                    @close="removeAward(index)"
                  >
                    {{ award }}
                  </el-tag>
                </div>
                <div class="add-input-row">
                  <el-input
                    v-model="newAward"
                    placeholder="输入奖项或附加信息后按回车添加"
                    @keyup.enter="addAward"
                  />
                  <el-button @click="addAward">
                    <el-icon><Plus /></el-icon>
                  </el-button>
                </div>
              </div>
            </div>
          </el-collapse-item>

          <!-- 来源信息（仅上传来源显示） -->
          <el-collapse-item
            v-if="showSourceInfo"
            title="来源信息"
            name="source"
          >
            <div class="section-body">
              <div class="source-meta">
                <el-icon><Document /></el-icon>
                <span>原始文件: {{ resume.originalFilename || resume.filename }}</span>
              </div>
              <div class="raw-content">
                <pre>{{ rawContent }}</pre>
              </div>
            </div>
          </el-collapse-item>
        </el-collapse>
      </div>

      <div
        v-if="!loading"
        ref="assistantDockRef"
        class="assistant-sidebar-dock"
      >
        <ResumeAssistantSidebar
          class="assistant-sidebar"
          :class="{ 'is-docked': isAssistantSidebarFixed }"
          :style="assistantSidebarStyle"
          :form="assistantForm"
          :mode="assistantMode"
          :can-use-ai="canUseAi"
          :resume-status="resume?.status || ''"
          :ai-loading="aiLoading"
          :ai-result="aiResult"
          :ai-error="aiError"
          :show-dirty-tip="showDirtyTip"
          :mobile-collapsed="mobileSidebarCollapsed"
          :targeted-context="targetedContext"
          @navigate="handleAssistantNavigate"
          @run-health-check="handleHealthCheck"
          @run-targeted-optimize="handleTargetedOptimize"
          @toggle-mobile="toggleMobileSidebar"
        />
      </div>
    </div>
  </div>
</template>

<style lang="scss" scoped>
.resume-editor-view {
  display: flex;
  flex-direction: column;
  gap: $space-xl;
  min-height: 100%;
  width: 100%;
  max-width: 100%;
  margin: 0 auto;
  padding: $space-xl clamp($space-lg, 4vw, $space-3xl);
}

:global(.main-content) {
  overflow-y: visible !important;
}

.editor-header {
  display: flex;
  align-items: center;
  gap: $space-lg;
  flex-wrap: wrap;
}

.header-title {
  flex: 1;
  min-width: 200px;
  display: flex;
  justify-content: center;

  .title-input {
    max-width: 400px;

    :deep(.el-input__inner) {
      font-size: $font-size-xl;
      font-weight: $font-weight-bold;
      text-align: center;
      border: none;
      background: transparent;
      padding: $space-sm $space-md;

      &:hover,
      &:focus {
        background: $color-white;
        border-radius: $radius-md;
        box-shadow: $shadow-sm;
      }
    }
  }
}

.header-actions {
  display: flex;
  gap: $space-sm;
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}

.loading-container {
  display: flex;
  flex: 1 1 auto;
  min-height: calc(100vh - var(--header-height, 64px) - var(--space-3xl, 64px));
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: $space-3xl;
  color: $color-primary;
}

.editor-content-wrapper {
  display: flex;
  align-items: flex-start;
  gap: $space-xl;
  position: relative;
  width: 100%;
}

.editor-body {
  flex: 1 1 auto;
  min-width: 0;

  :deep(.el-collapse) {
    border: none;
  }

  :deep(.el-collapse-item) {
    margin-bottom: $space-lg;
    background: $color-white;
    border-radius: $radius-lg;
    box-shadow: $shadow-md;
    overflow: hidden;
    transition: all $transition-normal;

    &:hover {
      box-shadow: $shadow-lg;
    }

    .el-collapse-item__header {
      padding: $space-lg;
      font-size: $font-size-lg;
      font-weight: $font-weight-semibold;
      color: $color-text;
      border: none;
    }

    .el-collapse-item__wrap {
      border: none;
    }

    .el-collapse-item__content {
      padding: 0 $space-lg $space-lg;
    }
  }
}

.assistant-sidebar-dock {
  flex: 0 0 320px;
  align-self: flex-start;
  min-height: calc(100vh - var(--header-height, 64px) - var(--space-2xl, 48px));
}

.assistant-sidebar {
  width: 100%;
  height: calc(100vh - var(--header-height, 64px) - var(--space-2xl, 48px));
  max-height: calc(100vh - var(--header-height, 64px) - var(--space-2xl, 48px));
  overflow-y: auto;

  &.is-docked {
    margin: 0;
  }
}

.editor-body :deep(.highlight-section) {
  animation: resume-section-highlight 2s ease;
}

@keyframes resume-section-highlight {
  0%, 100% {
    box-shadow: $shadow-md;
    background: $color-white;
  }

  20%, 70% {
    box-shadow: 0 0 0 3px rgba($color-primary, 0.18), $shadow-lg;
    background: rgba($color-primary, 0.04);
  }
}

.import-progress-card {
  padding: $space-lg;
  margin-bottom: $space-lg;
  background: $color-white;
  border-radius: $radius-lg;
  box-shadow: $shadow-md;
}

.import-progress-header {
  display: flex;
  align-items: center;
  gap: $space-sm;
  margin-bottom: $space-md;
  font-size: $font-size-sm;
  color: $color-text-muted;
}

.section-body {
  padding-top: $space-sm;
}

.tag-list {
  display: flex;
  flex-wrap: wrap;
  gap: $space-sm;
  margin-bottom: $space-md;
}

.add-input-row {
  display: flex;
  gap: $space-sm;
  max-width: 400px;
}

.full-width {
  width: 100%;
}

.item-list {
  display: flex;
  flex-direction: column;
  gap: $space-md;
  margin-bottom: $space-xl;
}

.item-card {
  padding: $space-md;
  background: rgba($color-text, 0.03);
  border-radius: $radius-md;
  border: 1px solid $color-border;
}

.item-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: $space-sm;
}

.item-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: $space-xs $space-sm;
  flex: 1;
}

.item-title {
  font-size: $font-size-base;
  font-weight: $font-weight-semibold;
  color: $color-text;
}

.item-subtitle {
  font-size: $font-size-base;
  color: $color-text-muted;
}

.item-duration {
  font-size: $font-size-sm;
  color: $color-text-muted;
}

.item-desc {
  font-size: $font-size-sm;
  color: $color-text;
  line-height: $line-height-normal;
  margin: $space-sm 0 0;
}

.result-desc {
  color: $color-primary;
}

.empty-section {
  padding: $space-md;
  margin-bottom: $space-md;
  color: $color-text-muted;
  font-size: $font-size-sm;
  line-height: $line-height-normal;
  background: rgba($color-primary, 0.04);
  border: 1px dashed rgba($color-primary, 0.24);
  border-radius: $radius-md;

  &.small {
    padding: $space-sm $space-md;
  }
}

.tech-tags {
  display: flex;
  flex-wrap: wrap;
  gap: $space-xs;
  margin-top: $space-sm;
}

.add-form {
  padding: $space-lg;
  background: rgba($color-text, 0.02);
  border-radius: $radius-md;
  border: 1px dashed $color-border;
}

.add-form-title {
  font-size: $font-size-base;
  font-weight: $font-weight-semibold;
  color: $color-text;
  margin: 0 0 $space-md;
}

.work-add-form {
  :deep(.el-form-item) {
    display: flex;
    align-items: flex-start;
    margin-bottom: $space-md;
  }

  :deep(.el-form-item__label) {
    width: 112px;
    flex: 0 0 112px;
    justify-content: flex-start;
    padding-right: $space-md;
  }

  :deep(.el-form-item__content) {
    flex: 1;
    min-width: 0;
  }
}

.sub-section {
  & + .sub-section {
    margin-top: $space-xl;
  }
}

.sub-section-title {
  font-size: $font-size-base;
  font-weight: $font-weight-semibold;
  color: $color-text;
  margin: 0 0 $space-md;
}

.tech-input {
  display: flex;
  flex-wrap: wrap;
  gap: $space-sm;
  align-items: center;

  .el-input {
    width: 180px;
  }
}

.source-meta {
  display: flex;
  align-items: center;
  gap: $space-sm;
  font-size: $font-size-sm;
  color: $color-text-muted;
  margin-bottom: $space-md;
  padding-bottom: $space-md;
  border-bottom: 1px solid $color-border;
}

.raw-content {
  pre {
    margin: 0;
    padding: $space-md;
    background: rgba($color-text, 0.03);
    border-radius: $radius-md;
    font-size: $font-size-sm;
    line-height: $line-height-normal;
    white-space: pre-wrap;
    word-break: break-all;
    color: $color-text-muted;
    max-height: 400px;
    overflow: auto;
  }
}

.mr-2 {
  margin-right: $space-xs;
}

@media (max-width: $breakpoint-md) {
  .resume-editor-view {
    padding: $space-md;
  }

  .editor-header {
    flex-direction: column;
    align-items: stretch;
    gap: $space-md;
  }

  .header-title {
    justify-content: flex-start;

    .title-input {
      max-width: 100%;
    }
  }

  .header-actions {
    justify-content: flex-end;
  }

  .editor-content-wrapper {
    flex-direction: column;
    gap: $space-lg;
  }

  .assistant-sidebar-dock {
    width: 100%;
    flex: 1 1 auto;
    min-height: 0;
    order: -1;
  }

  .assistant-sidebar {
    width: 100%;
    position: static;
    height: auto;
    max-height: none;
  }
}
</style>
