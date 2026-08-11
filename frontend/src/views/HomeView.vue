<script setup>
import {
  ArrowRight,
  Briefcase,
  ChatDotRound,
  Check,
  CircleCheck,
  CircleCheckFilled,
  Connection,
  DataLine,
  Document,
  Files,
  Grid,
  Lightning,
  MagicStick,
  OfficeBuilding,
  Plus,
  Promotion,
  QuestionFilled,
  School,
  Star,
  SwitchButton,
  TrendCharts,
  Upload,
  Warning
} from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { getJobs } from '@/api/jobs'
import { getInterviews, getStatusLabel } from '@/api/interviews'
import { getResumes, isUsableResume } from '@/api/resume'
import { useRequireLogin } from '@/composables/useRequireLogin'
import { useUserStore } from '@/stores/user'
import { formatShanghaiDateTime } from '@/utils/datetime'

const router = useRouter()
const userStore = useUserStore()
const { requireLogin } = useRequireLogin()

const loading = ref(false)
const errorMessage = ref('')
const stats = ref({
  resumeCount: 0,
  parsedResumeCount: 0,
  jobCount: 0,
  interviewCount: 0,
  latestInterviewScore: null
})
const recentResumes = ref([])
const recentJobs = ref([])
const recentInterviews = ref([])

// ========== 登录态数据 ==========

const featureCards = [
  {
    title: '简历解析与校正',
    description: '上传 PDF、Word 或图片简历，自动抽取结构化信息，并支持人工校正。',
    icon: Document
  },
  {
    title: '岗位匹配分析',
    description: '录入岗位需求后分析技能、经验和学历匹配情况，快速定位差距。',
    icon: Briefcase
  },
  {
    title: '模拟面试训练',
    description: '围绕目标岗位发起模拟面试，形成多轮问答和复盘建议。',
    icon: ChatDotRound
  },
  {
    title: '数据化复盘',
    description: '用评分、建议与最近记录，把求职准备过程串成可展示的完整闭环。',
    icon: TrendCharts
  }
]

const journeySteps = computed(() => [
  {
    step: '01',
    title: '上传简历',
    description: stats.value.resumeCount > 0 ? `当前已有 ${stats.value.resumeCount} 份简历可继续使用` : '先上传一份简历，进入结构化解析与校正流程',
    icon: Files,
    actionLabel: stats.value.resumeCount > 0 ? '查看简历' : '上传简历',
    action: () => router.push(stats.value.resumeCount > 0 ? '/resume' : '/resume/upload')
  },
  {
    step: '02',
    title: '创建岗位',
    description: stats.value.jobCount > 0 ? `当前已有 ${stats.value.jobCount} 个岗位描述` : '从岗位模板开始，快速创建目标岗位',
    icon: Promotion,
    actionLabel: '浏览岗位',
    action: () => router.push('/jobs')
  },
  {
    step: '03',
    title: '开始匹配',
    description: stats.value.parsedResumeCount > 0 && stats.value.jobCount > 0
      ? '简历与岗位都已具备，可以直接进入匹配分析'
      : '先准备好已解析简历与目标岗位，再得到更准确的匹配结果',
    icon: MagicStick,
    actionLabel: '进入岗位探索',
    action: () => router.push('/jobs')
  },
  {
    step: '04',
    title: '模拟面试与复盘',
    description: stats.value.interviewCount > 0 ? `当前已有 ${stats.value.interviewCount} 次面试记录` : '完成匹配后开始模拟面试，生成可展示的复盘报告',
    icon: ChatDotRound,
    actionLabel: stats.value.interviewCount > 0 ? '查看历史' : '开始面试',
    action: () => router.push(stats.value.interviewCount > 0 ? '/interview-history' : '/interview')
  }
])

const continueCards = computed(() => {
  const resume = recentResumes.value[0]
  const job = recentJobs.value[0]
  const interview = recentInterviews.value[0]

  return [
    {
      title: '继续处理简历',
      description: resume
        ? `${resume.originalFilename} · ${getResumeStatusLabel(resume.status)}`
        : '还没有简历，建议先上传第一份简历',
      meta: resume ? formatDateTime(resume.updatedAt || resume.createdAt) : '立即开始',
      actionLabel: resume ? (isUsableResume(resume) ? '继续编辑' : '查看简历') : '上传简历',
      icon: Files,
      action: () => router.push(
        resume
          ? (isUsableResume(resume) ? `/resume/${resume.id}/edit` : '/resume')
          : '/resume/upload'
      )
    },
    {
      title: '继续查看岗位',
      description: job
        ? `${job.title || '未命名岗位'} · ${job.company || '未填写公司'}`
        : '还没有岗位描述，先浏览岗位模板再创建岗位描述',
      meta: job ? formatDateTime(job.updatedAt || job.createdAt) : '立即开始',
      actionLabel: job ? '查看详情' : '浏览模板',
      icon: Briefcase,
      action: () => router.push(job ? `/jobs/${job.id}` : '/jobs')
    },
    {
      title: '继续面试准备',
      description: interview
        ? `面试 #${interview.id} · ${getStatusLabel(interview.status)}`
        : '还没有面试记录，可以直接开始模拟面试',
      meta: interview ? formatDateTime(interview.updatedAt || interview.createdAt) : '立即开始',
      actionLabel: interview ? '继续查看' : '开始面试',
      icon: ChatDotRound,
      action: () => router.push(interview ? `/interview/${interview.id}` : '/interview')
    }
  ]
})

const primaryAction = computed(() => {
  if (stats.value.resumeCount === 0) {
    return {
      label: '上传第一份简历',
      secondaryLabel: '查看简历模块',
      primary: () => router.push('/resume/upload'),
      secondary: () => router.push('/resume')
    }
  }

  if (stats.value.jobCount === 0) {
    return {
      label: '浏览岗位模板',
      secondaryLabel: '查看已解析简历',
      primary: () => router.push('/jobs'),
      secondary: () => router.push('/resume')
    }
  }

  return {
    label: '开始匹配分析',
    secondaryLabel: '开始模拟面试',
    primary: () => router.push('/jobs'),
    secondary: () => router.push('/interview')
  }
})

const readinessItems = computed(() => [
  {
    label: '上传至少一份简历',
    done: stats.value.resumeCount > 0,
    action: () => router.push('/resume/upload'),
    actionLabel: '去上传'
  },
  {
    label: '简历完成解析',
    done: stats.value.parsedResumeCount > 0,
    action: () => router.push('/resume'),
    actionLabel: '查看简历'
  },
  {
    label: '创建目标岗位',
    done: stats.value.jobCount > 0,
    action: () => router.push('/jobs'),
    actionLabel: '浏览岗位'
  },
  {
    label: '完成匹配分析',
    done: stats.value.parsedResumeCount > 0 && stats.value.jobCount > 0,
    action: () => router.push('/jobs'),
    actionLabel: '去匹配'
  },
  {
    label: '完成首次模拟面试',
    done: stats.value.interviewCount > 0,
    action: () => router.push('/interview'),
    actionLabel: '开始面试'
  },
  {
    label: '查看复盘报告',
    done: stats.value.latestInterviewScore !== null,
    action: () => router.push('/interview-history'),
    actionLabel: '查看历史'
  }
])

const quickLaunchers = [
  { title: '上传简历', icon: Document, path: '/resume/upload', color: 'rgba(37, 99, 235, 0.1)' },
  { title: '浏览岗位', icon: Briefcase, path: '/jobs', color: 'rgba(16, 185, 129, 0.1)' },
  { title: '开始面试', icon: ChatDotRound, path: '/interview', color: 'rgba(249, 115, 22, 0.1)' },
  { title: '面试历史', icon: TrendCharts, path: '/interview-history', color: 'rgba(139, 92, 246, 0.1)' },
  { title: '简历管理', icon: Files, path: '/resume', color: 'rgba(14, 165, 233, 0.1)' },
  { title: '新建岗位', icon: Plus, path: '/jobs', color: 'rgba(236, 72, 153, 0.1)' }
]

const smartTips = computed(() => {
  const tips = []

  if (stats.value.resumeCount === 0) {
    tips.push({
      type: 'important',
      title: '从上传简历开始',
      description: '系统需要一份简历作为基础，才能进行解析、匹配和面试训练。',
      action: () => router.push('/resume/upload'),
      actionLabel: '立即上传'
    })
  } else if (stats.value.parsedResumeCount === 0) {
    tips.push({
      type: 'warning',
      title: '简历尚未完成解析',
      description: '已上传的简历还在解析中或解析失败，请前往简历管理查看状态。',
      action: () => router.push('/resume'),
      actionLabel: '查看状态'
    })
  }

  if (stats.value.jobCount === 0 && stats.value.resumeCount > 0) {
    tips.push({
      type: 'important',
      title: '添加目标岗位',
      description: '有了简历之后，创建或选择一个岗位描述，才能进行精准的匹配分析。',
      action: () => router.push('/jobs'),
      actionLabel: '浏览岗位'
    })
  }

  if (stats.value.parsedResumeCount > 0 && stats.value.jobCount > 0 && stats.value.interviewCount === 0) {
    tips.push({
      type: 'success',
      title: '准备好模拟面试了',
      description: '简历与岗位都已就位，可以开始模拟面试训练，提前熟悉面试节奏。',
      action: () => router.push('/interview'),
      actionLabel: '开始面试'
    })
  }

  if (stats.value.latestInterviewScore !== null && stats.value.latestInterviewScore < 70) {
    tips.push({
      type: 'warning',
      title: '面试表现还有提升空间',
      description: `最近一次面试得分 ${stats.value.latestInterviewScore} 分，建议多练习常见问题并复盘薄弱项。`,
      action: () => router.push('/interview-history'),
      actionLabel: '查看复盘'
    })
  }

  if (tips.length === 0) {
    tips.push({
      type: 'info',
      title: '保持求职节奏',
      description: '定期更新简历、关注新岗位、持续模拟面试，能让求职准备更充分。',
      action: () => router.push('/jobs'),
      actionLabel: '探索岗位'
    })
  }

  return tips.slice(0, 3)
})

// ========== 游客态数据 ==========

const guestFlowSteps = [
  { icon: Upload, title: '上传简历', desc: '支持 PDF、Word、图片格式' },
  { icon: Connection, title: '匹配岗位', desc: '智能分析技能匹配度' },
  { icon: ChatDotRound, title: '模拟面试', desc: '围绕目标岗位多轮问答' },
  { icon: DataLine, title: '生成复盘', desc: '评分、建议与改进方向' }
]

const guestFeatureDetails = [
  {
    title: '简历解析与校正',
    icon: Document,
    abilities: ['支持 PDF/Word/图片上传', '自动抽取结构化信息', '人工校正与补充'],
    problem: '手工录入耗时、格式不统一',
    afterLogin: '保存解析结果、批量管理简历、导出结构化数据'
  },
  {
    title: '岗位匹配',
    icon: Briefcase,
    abilities: ['浏览岗位模板库', '查看技能要求与薪资', '了解行业趋势'],
    problem: '不知道自己缺什么技能、岗位需求不清晰',
    afterLogin: '上传简历后生成个性化匹配报告'
  },
  {
    title: '模拟面试训练',
    icon: ChatDotRound,
    abilities: ['了解面试流程与题型', '围绕岗位定向问答', '即时反馈与评分'],
    problem: '面试紧张无经验、不知道会问什么',
    afterLogin: '启动真实模拟面试、获得 AI 评分和反馈'
  },
  {
    title: '数据化复盘',
    icon: TrendCharts,
    abilities: ['多维度评分体系', '薄弱项定位', '改进建议'],
    problem: '面试后不知如何改进、缺乏系统性反馈',
    afterLogin: '查看完整报告和趋势分析'
  }
]

const guestTargetUsers = [
  {
    label: '应届毕业生',
    icon: School,
    pain: '简历没有工作经验、不知道怎么面试',
    help: '从零构建专业简历，模拟面试积累经验'
  },
  {
    label: '转行求职者',
    icon: SwitchButton,
    pain: '不知道如何包装过往经历',
    help: '梳理可迁移技能，针对新方向定制简历和面试'
  },
  {
    label: '在职跳槽 / 实习求职者',
    icon: OfficeBuilding,
    pain: '想精准匹配目标岗位',
    help: '岗位匹配定位差距，针对性提升面试表现'
  }
]

const guestJourneySteps = [
  {
    step: '01',
    title: '准备简历',
    description: '上传或创建简历，完成结构化解析',
    icon: Files,
    actionLabel: '登录后上传',
    action: () => requireLogin()
  },
  {
    step: '02',
    title: '选择目标岗位',
    description: '浏览岗位模板库，找到合适的目标',
    icon: Promotion,
    actionLabel: '浏览岗位',
    action: () => router.push('/jobs')
  },
  {
    step: '03',
    title: '分析匹配差距',
    description: '对比简历与岗位需求，定位技能短板',
    icon: MagicStick,
    actionLabel: '登录后匹配',
    action: () => requireLogin()
  },
  {
    step: '04',
    title: '模拟面试并复盘',
    description: '开始模拟面试，生成复盘报告',
    icon: ChatDotRound,
    actionLabel: '登录后面试',
    action: () => requireLogin()
  }
]

const faqItems = [
  {
    title: '支持哪些简历格式？',
    content: '目前支持 PDF、Word（.doc/.docx）和图片格式（.jpg/.png）的简历上传。系统会自动解析其中的文本内容并抽取结构化信息。'
  },
  {
    title: '岗位匹配是怎么计算的？',
    content: '系统会将你的简历技能、经验和学历与岗位要求进行多维度对比，生成匹配度评分和差距分析，帮助你快速定位需要提升的方向。'
  },
  {
    title: '模拟面试会保存记录吗？',
    content: '登录后进行的模拟面试会自动保存会话记录和评分报告，你可以在"面试历史"中随时查看过往面试和复盘内容。'
  },
  {
    title: '我的数据安全吗？',
    content: '你的简历和面试数据仅用于个人求职辅助，采用加密存储，不会泄露给第三方。你可以随时在设置中管理或删除个人数据。'
  }
]

// ========== 方法 ==========

function sortByRecent(items = []) {
  return [...items].sort((left, right) => {
    const leftTime = new Date(left.updatedAt || left.createdAt || 0).getTime()
    const rightTime = new Date(right.updatedAt || right.createdAt || 0).getTime()
    return rightTime - leftTime
  })
}

async function loadHomePage() {
  loading.value = true
  errorMessage.value = ''

  try {
    const [resumeResponse, jobResponse, interviewResponse] = await Promise.all([
      getResumes({ skip: 0, limit: 100 }),
      getJobs({ page: 1, pageSize: 100 }),
      getInterviews({ skip: 0, limit: 100 })
    ])

    const resumes = sortByRecent(resumeResponse.items || [])
    const jobs = sortByRecent(jobResponse.items || [])
    const interviews = sortByRecent(interviewResponse.items || [])
    const completedInterviews = interviews.filter(item => item.status === 'completed')

    recentResumes.value = resumes.slice(0, 3)
    recentJobs.value = jobs.slice(0, 3)
    recentInterviews.value = interviews.slice(0, 3)

    stats.value = {
      resumeCount: resumeResponse.total || 0,
      parsedResumeCount: resumes.filter(item => isUsableResume(item)).length,
      jobCount: jobResponse.total || 0,
      interviewCount: interviewResponse.total || 0,
      latestInterviewScore: completedInterviews.find(item => item.score !== null && item.score !== undefined)?.score ?? null
    }
  } catch (error) {
    console.error('加载首页数据失败:', error)
    errorMessage.value = '首页数据加载失败，请稍后重试'
    ElMessage.error(errorMessage.value)
  } finally {
    loading.value = false
  }
}

function formatDateTime(dateStr) {
  if (!dateStr) return '暂无记录'
  return formatShanghaiDateTime(dateStr, {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit'
  })
}

function getResumeStatusLabel(status) {
  const statusMap = {
    uploaded: '已上传',
    processing: '解析中',
    parsed: '已解析',
    error: '解析失败'
  }

  return statusMap[status] || status || '未知状态'
}

onMounted(() => {
  if (userStore.isLoggedIn) {
    loadHomePage()
  }
})
</script>

<template>
  <div
    v-loading="loading"
    class="home-view"
  >
    <!-- ==================== 登录态 ==================== -->
    <template v-if="userStore.isLoggedIn">
      <section class="hero-panel glass-card">
        <div class="hero-copy">
          <div class="hero-badge">
            <el-icon><Promotion /></el-icon>
            <span>智能求职辅助系统</span>
          </div>
          <h1 class="hero-title">
            把简历优化、岗位匹配、模拟面试和复盘分析串成一条完整流程
          </h1>
          <p class="hero-description">
            面向真实求职场景，这里把简历准备、岗位匹配、模拟面试和复盘分析串成一条清晰流程，帮助求职者更高效地完成准备、训练与改进。
          </p>

          <div class="hero-actions">
            <el-button
              type="primary"
              size="large"
              @click="primaryAction.primary"
            >
              {{ primaryAction.label }}
            </el-button>
            <el-button
              size="large"
              @click="primaryAction.secondary"
            >
              {{ primaryAction.secondaryLabel }}
            </el-button>
          </div>
        </div>

        <div class="hero-side card">
          <div class="hero-side-title">
            <el-icon><TrendCharts /></el-icon>
            <span>当前进展概览</span>
          </div>
          <div class="hero-side-metrics">
            <div>
              <strong>{{ stats.resumeCount }}</strong>
              <span>简历</span>
            </div>
            <div>
              <strong>{{ stats.jobCount }}</strong>
              <span>岗位</span>
            </div>
            <div>
              <strong>{{ stats.interviewCount }}</strong>
              <span>面试</span>
            </div>
          </div>
          <p class="hero-side-tip">
            {{ stats.latestInterviewScore !== null ? `最近一次已完成面试得分 ${stats.latestInterviewScore} 分` : '当前还没有已完成的面试记录' }}
          </p>
        </div>
      </section>

      <el-alert
        v-if="errorMessage"
        :title="errorMessage"
        type="error"
        show-icon
        :closable="false"
      />

      <section class="quick-launcher card">
        <div class="section-header">
          <div>
            <h2>快速入口</h2>
            <p>一键直达常用模块，无需逐级查找。</p>
          </div>
        </div>
        <div class="launcher-grid">
          <button
            v-for="item in quickLaunchers"
            :key="item.title"
            type="button"
            class="launcher-card"
            @click="router.push(item.path)"
          >
            <div
              class="launcher-icon"
              :style="{ background: item.color }"
            >
              <el-icon :size="20">
                <component :is="item.icon" />
              </el-icon>
            </div>
            <span class="launcher-title">{{ item.title }}</span>
          </button>
        </div>
      </section>

      <section class="readiness-section card">
        <div class="section-header">
          <div>
            <h2>准备度清单</h2>
            <p>按步骤完成求职准备，系统会跟踪你的进度。</p>
          </div>
          <div class="readiness-progress">
            <span class="readiness-fraction">
              {{ readinessItems.filter(i => i.done).length }}/{{ readinessItems.length }}
            </span>
            <span class="readiness-label">已完成</span>
          </div>
        </div>
        <div class="readiness-list">
          <div
            v-for="item in readinessItems"
            :key="item.label"
            class="readiness-row"
            :class="{ 'is-done': item.done }"
          >
            <div class="readiness-main">
              <el-icon
                :size="18"
                class="readiness-check"
              >
                <CircleCheckFilled v-if="item.done" />
                <CircleCheck v-else />
              </el-icon>
              <span class="readiness-name">{{ item.label }}</span>
            </div>
            <el-button
              v-if="!item.done"
              type="primary"
              text
              size="small"
              @click="item.action"
            >
              {{ item.actionLabel }}
              <el-icon><ArrowRight /></el-icon>
            </el-button>
            <el-tag
              v-else
              type="success"
              size="small"
            >
              <el-icon><Check /></el-icon>
              已完成
            </el-tag>
          </div>
        </div>
      </section>

      <section
        v-if="smartTips.length"
        class="tips-section card"
      >
        <div class="section-header">
          <div>
            <h2>下一步建议</h2>
            <p>根据当前数据给出的个性化行动建议。</p>
          </div>
        </div>
        <div class="tips-list">
          <div
            v-for="tip in smartTips"
            :key="tip.title"
            class="tip-card"
            :class="`tip-card--${tip.type}`"
          >
            <div class="tip-icon">
              <el-icon :size="20">
                <Lightning v-if="tip.type === 'important'" />
                <Warning v-else-if="tip.type === 'warning'" />
                <Star v-else-if="tip.type === 'success'" />
                <Grid v-else />
              </el-icon>
            </div>
            <div class="tip-body">
              <strong>{{ tip.title }}</strong>
              <p>{{ tip.description }}</p>
            </div>
            <el-button
              type="primary"
              text
              size="small"
              @click="tip.action"
            >
              {{ tip.actionLabel }}
              <el-icon><ArrowRight /></el-icon>
            </el-button>
          </div>
        </div>
      </section>

      <section class="feature-section card">
        <div class="section-header">
          <div>
            <h2>系统能力概览</h2>
            <p>快速了解系统能提供哪些求职辅助能力。</p>
          </div>
        </div>

        <div class="feature-grid">
          <article
            v-for="feature in featureCards"
            :key="feature.title"
            class="feature-card"
          >
            <div class="feature-icon">
              <el-icon :size="22">
                <component :is="feature.icon" />
              </el-icon>
            </div>
            <strong>{{ feature.title }}</strong>
            <p>{{ feature.description }}</p>
          </article>
        </div>
      </section>

      <section class="journey-section card">
        <div class="section-header">
          <div>
            <h2>推荐使用路径</h2>
            <p>从简历准备到模拟面试，按步骤完成更顺畅。</p>
          </div>
        </div>

        <div class="journey-grid">
          <button
            v-for="step in journeySteps"
            :key="step.step"
            type="button"
            class="journey-card"
            @click="step.action"
          >
            <span class="journey-step">{{ step.step }}</span>
            <div class="journey-icon">
              <el-icon :size="20">
                <component :is="step.icon" />
              </el-icon>
            </div>
            <strong>{{ step.title }}</strong>
            <p>{{ step.description }}</p>
            <span class="journey-action">
              {{ step.actionLabel }}
              <el-icon><ArrowRight /></el-icon>
            </span>
          </button>
        </div>
      </section>

      <section class="continue-section card">
        <div class="section-header">
          <div>
            <h2>最近继续操作</h2>
            <p>从最近一次中断的位置继续，不必重复查找入口。</p>
          </div>
        </div>

        <div class="continue-grid">
          <button
            v-for="card in continueCards"
            :key="card.title"
            type="button"
            class="continue-card"
            @click="card.action"
          >
            <div class="continue-icon">
              <el-icon :size="22">
                <component :is="card.icon" />
              </el-icon>
            </div>
            <div class="continue-body">
              <strong>{{ card.title }}</strong>
              <p>{{ card.description }}</p>
              <span>{{ card.meta }}</span>
            </div>
            <div class="continue-link">
              {{ card.actionLabel }}
              <el-icon><ArrowRight /></el-icon>
            </div>
          </button>
        </div>
      </section>
    </template>

    <!-- ==================== 游客态 ==================== -->
    <template v-else>
      <!-- 区块 1：Hero（改造版） -->
      <section class="hero-panel glass-card">
        <div class="hero-copy">
          <div class="hero-badge">
            <el-icon><Promotion /></el-icon>
            <span>智能求职辅助系统</span>
          </div>
          <h1 class="hero-title">
            把简历优化、岗位匹配、模拟面试和复盘分析串成一条完整流程
          </h1>
          <p class="hero-description">
            面向真实求职场景，这里把简历准备、岗位匹配、模拟面试和复盘分析串成一条清晰流程，帮助求职者更高效地完成准备、训练与改进。
          </p>

          <div class="hero-actions">
            <el-button
              type="primary"
              size="large"
              @click="requireLogin()"
            >
              登录后开始使用
            </el-button>
            <el-button
              size="large"
              @click="router.push('/jobs')"
            >
              先看看岗位探索
            </el-button>
          </div>
        </div>

        <div class="hero-side card flow-preview">
          <div class="hero-side-title">
            <el-icon><TrendCharts /></el-icon>
            <span>求职准备流程</span>
          </div>
          <div class="flow-steps">
            <div
              v-for="(s, i) in guestFlowSteps"
              :key="i"
              class="flow-step"
            >
              <div class="flow-step-icon">
                <el-icon :size="18">
                  <component :is="s.icon" />
                </el-icon>
              </div>
              <div class="flow-step-body">
                <strong>{{ s.title }}</strong>
                <span>{{ s.desc }}</span>
              </div>
              <div
                v-if="i < guestFlowSteps.length - 1"
                class="flow-connector"
              />
            </div>
          </div>
        </div>
      </section>

      <!-- 区块 2：系统能力概览 -->
      <section class="feature-section card">
        <div class="section-header">
          <div>
            <h2>系统能力概览</h2>
            <p>快速了解系统能提供哪些求职辅助能力。</p>
          </div>
        </div>

        <div class="feature-grid">
          <article
            v-for="feature in featureCards"
            :key="feature.title"
            class="feature-card"
          >
            <div class="feature-icon">
              <el-icon :size="22">
                <component :is="feature.icon" />
              </el-icon>
            </div>
            <strong>{{ feature.title }}</strong>
            <p>{{ feature.description }}</p>
          </article>
        </div>
      </section>

      <!-- 区块 3：核心功能详解 -->
      <section class="detail-section card">
        <div class="section-header">
          <div>
            <h2>核心功能详解</h2>
            <p>从能力、痛点到登录后的完整体验，全面了解每个模块。</p>
          </div>
        </div>

        <div class="detail-grid">
          <article
            v-for="f in guestFeatureDetails"
            :key="f.title"
            class="detail-card"
          >
            <div class="detail-header">
              <div class="feature-icon">
                <el-icon :size="22">
                  <component :is="f.icon" />
                </el-icon>
              </div>
              <strong>{{ f.title }}</strong>
            </div>
            <div class="detail-body">
              <div class="detail-group">
                <span class="detail-label">能做什么</span>
                <ul>
                  <li
                    v-for="a in f.abilities"
                    :key="a"
                  >
                    {{ a }}
                  </li>
                </ul>
              </div>
              <div class="detail-group">
                <span class="detail-label">解决什么问题</span>
                <p>{{ f.problem }}</p>
              </div>
              <div class="detail-group">
                <span class="detail-label">登录后可以做什么</span>
                <p>{{ f.afterLogin }}</p>
              </div>
            </div>
          </article>
        </div>
      </section>

      <!-- 区块 4：适用人群 -->
      <section class="audience-section card">
        <div class="section-header">
          <div>
            <h2>适用人群</h2>
            <p>无论你是哪种求职者，这里都有适合你的辅助工具。</p>
          </div>
        </div>

        <div class="audience-grid">
          <article
            v-for="u in guestTargetUsers"
            :key="u.label"
            class="audience-card"
          >
            <div class="audience-icon">
              <el-icon :size="24">
                <component :is="u.icon" />
              </el-icon>
            </div>
            <strong>{{ u.label }}</strong>
            <div class="audience-group">
              <span class="audience-label">痛点</span>
              <p>{{ u.pain }}</p>
            </div>
            <div class="audience-group">
              <span class="audience-label">系统怎么帮</span>
              <p>{{ u.help }}</p>
            </div>
          </article>
        </div>
      </section>

      <!-- 区块 5：推荐使用路径 -->
      <section class="journey-section card">
        <div class="section-header">
          <div>
            <h2>推荐使用路径</h2>
            <p>从简历准备到模拟面试，按步骤完成更顺畅。</p>
          </div>
        </div>

        <div class="journey-grid">
          <button
            v-for="step in guestJourneySteps"
            :key="step.step"
            type="button"
            class="journey-card"
            @click="step.action"
          >
            <span class="journey-step">{{ step.step }}</span>
            <div class="journey-icon">
              <el-icon :size="20">
                <component :is="step.icon" />
              </el-icon>
            </div>
            <strong>{{ step.title }}</strong>
            <p>{{ step.description }}</p>
            <span class="journey-action">
              {{ step.actionLabel }}
              <el-icon><ArrowRight /></el-icon>
            </span>
          </button>
        </div>
      </section>

      <!-- 区块 6：CTA Banner -->
      <section class="cta-section card">
        <div class="cta-content">
          <h2>准备开始了吗？</h2>
          <p>登录后上传简历，系统会帮你串起岗位匹配、面试训练和复盘分析。</p>
          <div class="cta-actions">
            <el-button
              type="primary"
              size="large"
              @click="requireLogin()"
            >
              登录后开始
            </el-button>
            <el-button
              size="large"
              @click="router.push('/register')"
            >
              注册账号
            </el-button>
          </div>
        </div>
      </section>

      <!-- 区块 7：FAQ -->
      <section class="faq-section card">
        <div class="section-header">
          <div>
            <h2>常见问题</h2>
            <p>快速了解你可能关心的问题。</p>
          </div>
        </div>
        <el-collapse>
          <el-collapse-item
            v-for="item in faqItems"
            :key="item.title"
            :title="item.title"
          >
            <p>{{ item.content }}</p>
          </el-collapse-item>
        </el-collapse>
      </section>
    </template>
  </div>
</template>

<style lang="scss" scoped>
.home-view {
  display: flex;
  flex-direction: column;
  gap: var(--space-xl);
}

.hero-panel {
  display: grid;
  grid-template-columns: minmax(0, 1.8fr) minmax(280px, 0.9fr);
  gap: var(--space-xl);
  padding: var(--space-2xl);

  @media (max-width: $breakpoint-lg) {
    grid-template-columns: 1fr;
  }
}

.hero-copy {
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
}

.hero-badge {
  display: inline-flex;
  align-items: center;
  gap: var(--space-xs);
  width: fit-content;
  padding: 6px 12px;
  border-radius: 999px;
  background: rgba(37, 99, 235, 0.12);
  color: var(--color-primary);
  font-size: $font-size-sm;
  font-weight: $font-weight-medium;
}

.hero-title {
  margin: 0;
  font-size: $font-size-4xl;
  color: var(--color-text);
  line-height: 1.2;
}

.hero-description {
  max-width: 760px;
  margin: 0;
  color: var(--color-text-muted);
  line-height: $line-height-relaxed;
}

.hero-actions {
  display: flex;
  gap: var(--space-md);
  flex-wrap: wrap;
}

.hero-side {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: var(--space-lg);
  padding: var(--space-xl);
}

.hero-side-title {
  display: inline-flex;
  align-items: center;
  gap: var(--space-xs);
  color: var(--color-text);
  font-weight: $font-weight-semibold;
}

.hero-side-metrics {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--space-md);

  div {
    display: flex;
    flex-direction: column;
    gap: 4px;
    padding: var(--space-md);
    border-radius: $radius-lg;
    background: rgba(37, 99, 235, 0.06);
  }

  strong {
    font-size: $font-size-2xl;
    color: var(--color-text);
  }

  span {
    color: var(--color-text-muted);
    font-size: $font-size-sm;
  }
}

.hero-side-tip {
  margin: 0;
  color: var(--color-text-muted);
  font-size: $font-size-sm;
  line-height: $line-height-normal;
}

.section-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-md);
  margin-bottom: var(--space-lg);

  h2 {
    margin: 0 0 4px;
    font-size: $font-size-xl;
    color: var(--color-text);
  }

  p {
    margin: 0;
    color: var(--color-text-muted);
    font-size: $font-size-sm;
  }
}

.feature-section,
.journey-section,
.continue-section,
.detail-section,
.audience-section,
.cta-section,
.faq-section {
  padding: var(--space-xl);
}

.feature-grid,
.journey-grid,
.continue-grid,
.detail-grid,
.audience-grid {
  display: grid;
  gap: var(--space-lg);
}

.feature-grid,
.journey-grid,
.detail-grid {
  grid-template-columns: repeat(4, minmax(0, 1fr));

  @media (max-width: $breakpoint-xl) {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  @media (max-width: $breakpoint-sm) {
    grid-template-columns: 1fr;
  }
}

.continue-grid {
  grid-template-columns: repeat(3, minmax(0, 1fr));

  @media (max-width: $breakpoint-lg) {
    grid-template-columns: 1fr;
  }
}

.audience-grid {
  grid-template-columns: repeat(3, minmax(0, 1fr));

  @media (max-width: $breakpoint-lg) {
    grid-template-columns: 1fr;
  }
}

.feature-card,
.journey-card,
.continue-card,
.detail-card,
.audience-card {
  border: 1px solid var(--color-border);
  border-radius: $radius-xl;
  background: rgba(255, 255, 255, 0.72);
}

.feature-card {
  display: flex;
  flex-direction: column;
  gap: var(--space-sm);
  padding: var(--space-xl);

  strong {
    color: var(--color-text);
  }

  p {
    margin: 0;
    color: var(--color-text-muted);
    font-size: $font-size-sm;
    line-height: $line-height-relaxed;
  }
}

.feature-icon,
.journey-icon,
.continue-icon,
.flow-step-icon,
.audience-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 48px;
  height: 48px;
  border-radius: $radius-lg;
  background: rgba(37, 99, 235, 0.1);
  color: var(--color-primary);
}

.journey-card,
.continue-card {
  width: 100%;
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
  padding: var(--space-xl);
  text-align: left;
  cursor: pointer;
  transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease;

  &:hover {
    transform: translateY(-2px);
    border-color: rgba(37, 99, 235, 0.3);
    box-shadow: var(--shadow-md);
  }
}

.journey-step {
  color: var(--color-primary);
  font-size: $font-size-sm;
  font-weight: $font-weight-semibold;
}

.journey-card {
  strong {
    color: var(--color-text);
  }

  p {
    margin: 0;
    color: var(--color-text-muted);
    font-size: $font-size-sm;
    line-height: $line-height-relaxed;
  }
}

.journey-action,
.continue-link {
  display: inline-flex;
  align-items: center;
  gap: var(--space-xs);
  color: var(--color-primary);
  font-size: $font-size-sm;
  font-weight: $font-weight-medium;
}

.continue-card {
  flex-direction: row;
  align-items: center;
}

.continue-body {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 4px;

  strong {
    color: var(--color-text);
  }

  p {
    margin: 0;
    color: var(--color-text-muted);
    font-size: $font-size-sm;
    line-height: $line-height-normal;
  }

  span {
    color: var(--color-text-secondary);
    font-size: $font-size-sm;
  }
}

@media (max-width: $breakpoint-sm) {
  .hero-title {
    font-size: $font-size-3xl;
  }

  .continue-card {
    flex-direction: column;
    align-items: flex-start;
  }

  .hero-side-metrics {
    grid-template-columns: 1fr;
  }
}

.quick-launcher,
.readiness-section,
.tips-section {
  padding: var(--space-xl);
}

.launcher-grid {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: var(--space-md);

  @media (max-width: $breakpoint-xl) {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }

  @media (max-width: $breakpoint-sm) {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

.launcher-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--space-sm);
  padding: var(--space-lg);
  border: 1px solid var(--color-border);
  border-radius: $radius-xl;
  background: rgba(255, 255, 255, 0.72);
  cursor: pointer;
  transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease;

  &:hover {
    transform: translateY(-2px);
    border-color: rgba(37, 99, 235, 0.3);
    box-shadow: var(--shadow-md);
  }
}

.launcher-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  border-radius: $radius-lg;
  color: var(--color-primary);
}

.launcher-title {
  color: var(--color-text);
  font-size: $font-size-sm;
  font-weight: $font-weight-medium;
}

.readiness-progress {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
}

.readiness-fraction {
  font-size: $font-size-2xl;
  font-weight: $font-weight-bold;
  color: var(--color-primary);
}

.readiness-label {
  color: var(--color-text-muted);
  font-size: $font-size-sm;
}

.readiness-list {
  display: flex;
  flex-direction: column;
  gap: var(--space-sm);
}

.readiness-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-md);
  padding: var(--space-md) var(--space-lg);
  border: 1px solid var(--color-border);
  border-radius: $radius-xl;
  background: rgba(255, 255, 255, 0.72);
  transition: border-color 0.2s ease;

  &.is-done {
    border-color: rgba(16, 185, 129, 0.25);
    background: rgba(16, 185, 129, 0.04);
  }
}

.readiness-main {
  display: flex;
  align-items: center;
  gap: var(--space-md);
}

.readiness-check {
  color: var(--color-text-muted);
  flex-shrink: 0;

  .is-done & {
    color: $color-success;
  }
}

.readiness-name {
  color: var(--color-text);
  font-size: $font-size-sm;

  .is-done & {
    color: var(--color-text-muted);
  }
}

.tips-list {
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
}

.tip-card {
  display: flex;
  align-items: flex-start;
  gap: var(--space-md);
  padding: var(--space-lg);
  border: 1px solid var(--color-border);
  border-radius: $radius-xl;
  background: rgba(255, 255, 255, 0.72);

  &--important {
    border-left: 3px solid $color-primary;
  }

  &--warning {
    border-left: 3px solid $color-warning;
  }

  &--success {
    border-left: 3px solid $color-success;
  }

  &--info {
    border-left: 3px solid var(--color-text-muted);
  }
}

.tip-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  border-radius: $radius-lg;
  background: rgba(37, 99, 235, 0.1);
  color: var(--color-primary);
  flex-shrink: 0;
}

.tip-body {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 4px;

  strong {
    color: var(--color-text);
  }

  p {
    margin: 0;
    color: var(--color-text-muted);
    font-size: $font-size-sm;
    line-height: $line-height-relaxed;
  }
}

// ========== 游客态新增样式 ==========

.flow-preview {
  justify-content: flex-start;
  gap: var(--space-lg);
}

.flow-steps {
  display: flex;
  flex-direction: column;
  gap: var(--space-sm);
}

.flow-step {
  position: relative;
  display: flex;
  align-items: center;
  gap: var(--space-md);
  padding: var(--space-md) var(--space-sm);

  &:not(:last-child) {
    padding-bottom: var(--space-lg);
  }
}

.flow-step-icon {
  width: 40px;
  height: 40px;
  border-radius: $radius-md;
  flex-shrink: 0;
}

.flow-step-body {
  display: flex;
  flex-direction: column;
  gap: 2px;

  strong {
    color: var(--color-text);
    font-size: $font-size-sm;
    font-weight: $font-weight-semibold;
  }

  span {
    color: var(--color-text-muted);
    font-size: $font-size-sm;
  }
}

.flow-connector {
  position: absolute;
  left: 31px;
  bottom: 0;
  width: 2px;
  height: 20px;
  background: rgba(37, 99, 235, 0.2);
}

.detail-card {
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
  padding: var(--space-xl);

  strong {
    color: var(--color-text);
    font-size: $font-size-base;
  }
}

.detail-header {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  padding-bottom: var(--space-md);
  border-bottom: 1px solid var(--color-border);
}

.detail-body {
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
}

.detail-group {
  display: flex;
  flex-direction: column;
  gap: 4px;

  ul {
    margin: 0;
    padding-left: var(--space-lg);
    color: var(--color-text-muted);
    font-size: $font-size-sm;
    line-height: $line-height-relaxed;
  }

  p {
    margin: 0;
    color: var(--color-text-muted);
    font-size: $font-size-sm;
    line-height: $line-height-relaxed;
  }
}

.detail-label {
  display: inline-flex;
  align-items: center;
  gap: var(--space-xs);
  color: var(--color-primary);
  font-size: $font-size-sm;
  font-weight: $font-weight-semibold;
}

.audience-card {
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
  padding: var(--space-xl);

  strong {
    color: var(--color-text);
    font-size: $font-size-lg;
  }
}

.audience-icon {
  width: 52px;
  height: 52px;
  border-radius: $radius-lg;
}

.audience-group {
  display: flex;
  flex-direction: column;
  gap: 4px;

  p {
    margin: 0;
    color: var(--color-text-muted);
    font-size: $font-size-sm;
    line-height: $line-height-relaxed;
  }
}

.audience-label {
  color: var(--color-primary);
  font-size: $font-size-sm;
  font-weight: $font-weight-semibold;
}

.cta-section {
  display: flex;
  justify-content: center;
  text-align: center;
}

.cta-content {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--space-md);
  max-width: 600px;

  h2 {
    margin: 0;
    font-size: $font-size-2xl;
    color: var(--color-text);
  }

  p {
    margin: 0;
    color: var(--color-text-muted);
    font-size: $font-size-base;
    line-height: $line-height-relaxed;
  }
}

.cta-actions {
  display: flex;
  gap: var(--space-md);
  flex-wrap: wrap;
  justify-content: center;
}

.faq-section {
  :deep(.el-collapse) {
    border: none;
  }

  :deep(.el-collapse-item__header) {
    font-size: $font-size-base;
    font-weight: $font-weight-medium;
    color: var(--color-text);
    padding: var(--space-md) 0;
    border-bottom: 1px solid var(--color-border);
  }

  :deep(.el-collapse-item__wrap) {
    border-bottom: 1px solid var(--color-border);
  }

  :deep(.el-collapse-item__content) {
    padding: var(--space-md) 0;
    color: var(--color-text-muted);
    font-size: $font-size-sm;
    line-height: $line-height-relaxed;

    p {
      margin: 0;
    }
  }
}
</style>
