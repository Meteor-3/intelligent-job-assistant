<script setup>
/**
 * ReportView.vue - 面试复盘报告页面
 * 
 * 功能：
 * - 展示面试总分和各维度评分
 * - 技能雷达图可视化
 * - 改进建议列表
 * - 面试详情时间线
 * - PDF导出
 */
import { ref, computed, onMounted, defineAsyncComponent } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import ChartLoadingState from '@/components/common/ChartLoadingState.vue'
import ChartErrorState from '@/components/common/ChartErrorState.vue'
import {
  getInterviewReport,
  downloadReportPDF,
  getScoreLevel
} from '@/api/reports'
import { getInterviewDetail } from '@/api/interviews'
import { getCurrentUser } from '@/api/auth'
import {
  buildCategoryInsights,
  buildReportSummary,
  buildScoreTrend,
  buildScoreTrendSummary,
  buildStrengthsWeaknesses
} from '@/utils/reportInsights'
import { buildFallbackHighlights } from '@/utils/reportFallback'
import {
  buildReportCategoryScoreItems,
  buildReportRadarSkills,
  getDistributionItemColor
} from '@/utils/reportPresentation'
import { formatShanghaiDateTime, getShanghaiTodayCompact } from '@/utils/datetime'

const SkillRadar = defineAsyncComponent({
  loader: () => import('@/components/common/SkillRadar.vue'),
  delay: 200,
  timeout: 15000,
  loadingComponent: ChartLoadingState,
  errorComponent: ChartErrorState
})

const ScoreTrendChart = defineAsyncComponent({
  loader: () => import('@/components/common/ScoreTrendChart.vue'),
  delay: 200,
  timeout: 15000,
  loadingComponent: ChartLoadingState,
  errorComponent: ChartErrorState
})

const SingleCategoryCard = defineAsyncComponent({
  loader: () => import('@/components/common/SingleCategoryCard.vue'),
  delay: 200,
  timeout: 15000,
  loadingComponent: ChartLoadingState,
  errorComponent: ChartErrorState
})

// ==========================================
// 路由和状态
// ==========================================
const route = useRoute()
const router = useRouter()

// 数据状态
const loading = ref(true)
const report = ref(null)
const error = ref(null)

// 岗位信息（用于雷达图维度）
const interviewCategory = ref(null)
const userCategory = ref(null)

// ==========================================
// 计算属性
// ==========================================

// 面试ID
const interviewId = computed(() => Number(route.params.id))

// 确定使用的岗位类型（优先面试岗位，其次用户岗位，默认technology）
const effectiveCategory = computed(() => {
  return interviewCategory.value || userCategory.value || 'technology'
})

// 总分等级
const totalScoreLevel = computed(() => {
  if (!report.value) return null
  return getScoreLevel(report.value.totalScore)
})

const reportSummary = computed(() => buildReportSummary(report.value))

const categoryScoreItems = computed(() => {
  if (!report.value?.categoryScores) return []

  return buildReportCategoryScoreItems(report.value.categoryScores).map((item) => ({
    ...item,
    level: getScoreLevel(item.value || 0)
  }))
})

// 雷达图数据
const radarSkills = computed(() => {
  if (!report.value?.categoryScores) return []
  return buildReportRadarSkills(report.value.categoryScores)
})

const hasSingleCategory = computed(() => categoryScoreItems.value.length === 1)
const hasCategoryRadar = computed(() => radarSkills.value.length >= 2)

const categoryInsights = computed(() => buildCategoryInsights(report.value?.categoryScores))

const fallbackHighlights = computed(() => buildFallbackHighlights(report.value, categoryScoreItems.value))

const fallbackDescription = computed(() => {
  if (categoryScoreItems.value.length === 1) {
    return '当前仅形成 1 个有效分类，先结合综合得分、主分类得分和真实统计展示本次表现。'
  }

  return '当前有效分类较少，先展示综合得分与真实统计，帮助你更准确地查看本次表现。'
})

const scoreDistributionItems = computed(() => {
  const distribution = report.value?.scoreDistribution
  if (!distribution) return []

  return [
    { label: '高分回答', value: distribution.high ?? 0, color: getDistributionItemColor('高分回答') },
    { label: '中分回答', value: distribution.medium ?? 0, color: getDistributionItemColor('中分回答') },
    { label: '低分回答', value: distribution.low ?? 0, color: getDistributionItemColor('低分回答') },
    { label: '追问次数', value: report.value?.followUpCount ?? 0, color: getDistributionItemColor('追问次数') }
  ]
})

const strengthsWeaknesses = computed(() => buildStrengthsWeaknesses(report.value, categoryScoreItems.value))

const hasInsightContent = computed(() => {
  return strengthsWeaknesses.value.strengths.length > 0
    || strengthsWeaknesses.value.weaknesses.length > 0
    || (report.value?.suggestions?.length || 0) > 0
})

const scoreTrendPoints = computed(() => buildScoreTrend(report.value?.interviewDetails || []))
const scoreTrendSummary = computed(() => buildScoreTrendSummary(scoreTrendPoints.value))

const trendDirectionText = computed(() => {
  switch (scoreTrendSummary.value.direction) {
    case 'improving':
      return '整体呈上升趋势'
    case 'declining':
      return '后段表现略有回落'
    default:
      return '整体表现较为稳定'
  }
})

const groupedInterviewDetails = computed(() => {
  const details = report.value?.interviewDetails || []
  const rootItems = []
  const rootMap = new Map()

  details.forEach((detail, index) => {
    const item = {
      ...detail,
      originalIndex: index,
      followUps: []
    }

    if (detail.role === 'interviewer' && detail.questionId && !detail.parentQuestionId) {
      rootItems.push(item)
      rootMap.set(detail.questionId, item)
      return
    }

    if (detail.parentQuestionId && rootMap.has(detail.parentQuestionId)) {
      rootMap.get(detail.parentQuestionId).followUps.push(item)
      return
    }

    rootItems.push(item)
  })

  return rootItems
})

// 格式化时长
const formattedDuration = computed(() => {
  if (!report.value?.durationMinutes) return '-'
  const mins = report.value.durationMinutes
  if (mins < 60) return `${mins}分钟`
  const hours = Math.floor(mins / 60)
  const remainMins = mins % 60
  return `${hours}小时${remainMins}分钟`
})

// 格式化日期时间
function formatDateTime(dateStr) {
  return formatShanghaiDateTime(dateStr)
}

function formatSkillList(skills) {
  if (!Array.isArray(skills) || skills.length === 0) {
    return '暂无'
  }

  return skills.join('、')
}

function getTimelineRoleLabel(item) {
  if (item.role === 'candidate') return '候选人'
  if (item.role === 'interviewer') return '面试官'
  return '系统提示'
}

// ==========================================
// 方法
// ==========================================

// 加载报告数据
async function loadReport() {
  loading.value = true
  error.value = null
  
  try {
    // 并行加载报告、面试详情和用户信息
    const [reportData, interviewDetail, userData] = await Promise.all([
      getInterviewReport(interviewId.value),
      getInterviewDetail(interviewId.value).catch(() => null), // 失败时不阻塞
      getCurrentUser().catch(() => null) // 失败时不阻塞
    ])
    
    report.value = reportData

    if (reportData?.targetJob?.category) {
      interviewCategory.value = reportData.targetJob.category
    }
    
    // 提取岗位信息
    if (interviewDetail?.jobCategory) {
      interviewCategory.value = interviewDetail.jobCategory
    }
    if (userData?.category) {
      userCategory.value = userData.category
    }
  } catch (err) {
    error.value = err.message || '加载报告失败'
    ElMessage.error('加载报告失败，请稍后重试')
  } finally {
    loading.value = false
  }
}

// 导出PDF
async function handleExportPDF() {
  try {
    const filename = `面试报告_${interviewId.value}_${getShanghaiTodayCompact()}.pdf`
    await downloadReportPDF(interviewId.value, filename)
    ElMessage.success('报告已下载')
  } catch (err) {
    ElMessage.error('导出失败，请稍后重试')
  }
}

// 返回面试列表
function goBack() {
  router.push('/interview')
}

// ==========================================
// 生命周期
// ==========================================

onMounted(() => {
  loadReport()
})
</script>

<template>
  <div class="report-view">
    <!-- 加载状态 -->
    <div
      v-if="loading"
      class="loading-container"
    >
      <el-icon
        class="is-loading"
        :size="48"
      >
        <svg
          viewBox="0 0 1024 1024"
          xmlns="http://www.w3.org/2000/svg"
        >
          <path
            fill="currentColor"
            d="M512 64a32 32 0 0 1 32 32v192a32 32 0 0 1-64 0V96a32 32 0 0 1 32-32zm0 640a32 32 0 0 1 32 32v192a32 32 0 0 1-64 0V736a32 32 0 0 1 32-32zm448-192a32 32 0 0 1-32 32H736a32 32 0 0 1 0-64h192a32 32 0 0 1 32 32zm-640 0a32 32 0 0 1-32 32H96a32 32 0 0 1 0-64h192a32 32 0 0 1 32 32zM195.2 195.2a32 32 0 0 1 45.248 0L376.32 331.008a32 32 0 0 1-45.248 45.248L195.2 240.448a32 32 0 0 1 0-45.248zm452.544 452.544a32 32 0 0 1 45.248 0L828.8 783.552a32 32 0 0 1-45.248 45.248L647.744 692.992a32 32 0 0 1 0-45.248zM828.8 195.2a32 32 0 0 1 0 45.248L692.992 376.32a32 32 0 0 1-45.248-45.248L783.552 195.2a32 32 0 0 1 45.248 0zM376.32 647.744a32 32 0 0 1 0 45.248L240.448 828.8a32 32 0 0 1-45.248-45.248l135.808-135.808a32 32 0 0 1 45.248 0z"
          />
        </svg>
      </el-icon>
      <p>正在加载报告...</p>
    </div>

    <!-- 错误状态 -->
    <div
      v-else-if="error"
      class="error-container"
    >
      <el-empty description="加载失败">
        <el-button
          type="primary"
          @click="loadReport"
        >
          重试
        </el-button>
      </el-empty>
    </div>

    <!-- 报告内容 -->
    <template v-else-if="report">
      <!-- 页面头部 -->
      <header class="report-header">
        <div class="header-left">
          <el-button
            text
            class="back-btn"
            @click="goBack"
          >
            <svg
              xmlns="http://www.w3.org/2000/svg"
              width="20"
              height="20"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="2"
              stroke-linecap="round"
              stroke-linejoin="round"
            >
              <path d="m15 18-6-6 6-6" />
            </svg>
            返回
          </el-button>
          <h1 class="page-title">
            面试复盘报告
          </h1>
        </div>
        <div class="header-right">
          <el-button
            type="primary"
            @click="handleExportPDF"
          >
            <svg
              xmlns="http://www.w3.org/2000/svg"
              width="16"
              height="16"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="2"
              stroke-linecap="round"
              stroke-linejoin="round"
            >
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
              <polyline points="7 10 12 15 17 10" />
              <line
                x1="12"
                x2="12"
                y1="15"
                y2="3"
              />
            </svg>
            导出PDF
          </el-button>
        </div>
      </header>

      <!-- 主内容区 -->
      <main class="report-content">
        <!-- 概览卡片 -->
        <section class="overview-section">
          <div class="score-card">
            <div
              class="score-ring"
              :style="{ borderColor: totalScoreLevel?.color }"
            >
              <span
                class="score-value"
                :style="{ color: totalScoreLevel?.color }"
              >
                {{ Math.round(report.totalScore) }}
              </span>
              <span class="score-label">综合得分</span>
            </div>
            <div class="score-info">
              <span
                class="level-badge"
                :style="{ backgroundColor: totalScoreLevel?.color }"
              >
                {{ totalScoreLevel?.label }}
              </span>
              <div class="stats-grid">
                <div class="stat-item">
                  <span class="stat-value">{{ report.answerCount }}</span>
                  <span class="stat-label">回答问题</span>
                </div>
                <div class="stat-item">
                  <span class="stat-value">{{ report.evaluatedCount }}</span>
                  <span class="stat-label">已评分</span>
                </div>
                <div class="stat-item">
                  <span class="stat-value">{{ formattedDuration }}</span>
                  <span class="stat-label">面试时长</span>
                </div>
              </div>
              <p
                v-if="reportSummary"
                class="score-summary"
              >
                {{ reportSummary }}
              </p>
            </div>
          </div>

          <div class="info-card">
            <h3>面试信息</h3>
            <dl class="info-list">
              <div class="info-item">
                <dt>面试状态</dt>
                <dd>
                  <el-tag :type="report.status === 'completed' ? 'success' : 'info'">
                    {{ report.status === 'completed' ? '已完成' : report.status }}
                  </el-tag>
                </dd>
              </div>
              <div class="info-item">
                <dt>开始时间</dt>
                <dd>{{ formatDateTime(report.startedAt) }}</dd>
              </div>
              <div class="info-item">
                <dt>完成时间</dt>
                <dd>{{ formatDateTime(report.completedAt) }}</dd>
              </div>
            </dl>
          </div>
        </section>

        <section
          v-if="report.targetJob || report.matchSummary"
          class="context-section"
        >
          <div
            v-if="report.targetJob"
            class="context-card"
          >
            <h2>目标岗位</h2>
            <div class="context-grid">
              <div class="context-item">
                <span class="context-label">岗位名称</span>
                <strong>{{ report.targetJob.title || '-' }}</strong>
              </div>
              <div class="context-item">
                <span class="context-label">公司</span>
                <strong>{{ report.targetJob.company || '-' }}</strong>
              </div>
              <div class="context-item">
                <span class="context-label">岗位类别</span>
                <strong>{{ report.targetJob.category || '-' }}</strong>
              </div>
              <div class="context-item full-width">
                <span class="context-label">必需技能</span>
                <strong>{{ formatSkillList(report.targetJob.requiredSkills) }}</strong>
              </div>
            </div>
          </div>

          <div
            v-if="report.matchSummary"
            class="context-card"
          >
            <h2>匹配摘要</h2>
            <div class="context-grid">
              <div class="context-item">
                <span class="context-label">匹配分数</span>
                <strong>{{ Math.round(report.matchSummary.matchScore) }}分</strong>
              </div>
              <div class="context-item full-width">
                <span class="context-label">已匹配必需技能</span>
                <strong>{{ formatSkillList(report.matchSummary.matchedRequiredSkills) }}</strong>
              </div>
              <div class="context-item full-width">
                <span class="context-label">缺失必需技能</span>
                <strong>{{ formatSkillList(report.matchSummary.missingRequiredSkills) }}</strong>
              </div>
            </div>
          </div>
        </section>

        <!-- 真实统计 / 技能分析区 -->
        <section class="analysis-section">
          <div class="radar-card">
            <h2>{{ hasCategoryRadar ? '分类表现分析' : hasSingleCategory ? '主分类表现分析' : '综合表现概览' }}</h2>
            <div class="radar-container">
              <SkillRadar
                v-if="hasCategoryRadar"
                :skills="radarSkills"
                :category="effectiveCategory"
                title="分类表现图"
                :show-legend="false"
                :size="{ width: '100%', height: '360px' }"
              />
              <SingleCategoryCard
                v-else-if="hasSingleCategory"
                :total-score="report.totalScore"
                :total-score-level="totalScoreLevel"
                :category-items="categoryScoreItems"
                :answer-count="report.answerCount"
                :follow-up-count="report.followUpCount"
                :description="fallbackDescription"
              />
              <div
                v-else
                class="honest-score-fallback"
              >
                <div class="fallback-score-card">
                  <span class="fallback-badge">真实表现概览</span>
                  <div class="fallback-highlights">
                    <div
                      v-for="item in fallbackHighlights"
                      :key="item.label"
                      class="fallback-highlight"
                      :class="`is-${item.tone}`"
                    >
                      <span class="fallback-highlight-label">{{ item.label }}</span>
                      <strong class="fallback-highlight-value">{{ item.value }}</strong>
                    </div>
                  </div>
                  <p class="fallback-score-label">
                    {{ fallbackDescription }}
                  </p>
                </div>
              </div>
            </div>
          </div>

          <div class="scores-card">
            <h2>{{ categoryScoreItems.length > 0 ? '分类得分概览' : '答题表现概览' }}</h2>
            <div
              v-if="categoryScoreItems.length > 0"
              class="score-list category-score-list"
            >
              <div 
                v-for="item in categoryScoreItems" 
                :key="item.name" 
                class="score-item"
              >
                <div class="score-header">
                  <span class="skill-name">{{ item.name }}</span>
                  <span
                    v-if="item.note"
                    class="score-note"
                  >{{ item.note }}</span>
                  <span
                    class="skill-value"
                    :style="{ color: item.level.color }"
                  >
                    {{ item.value }}分
                  </span>
                </div>
                <div class="progress-bar">
                  <div 
                    class="progress-fill" 
                    :style="{ 
                      width: `${item.value}%`,
                      backgroundColor: item.level.color 
                    }"
                  />
                </div>
              </div>
              <div class="category-insight-panel">
                <div class="insight-badge-row">
                  <span class="insight-badge">{{ categoryInsights.balanceText }}</span>
                  <span
                    v-if="categoryInsights.categoryCount > 0"
                    class="insight-muted"
                  >
                    覆盖 {{ categoryInsights.categoryCount }} 个分类
                  </span>
                </div>
                <div class="insight-grid">
                  <div class="insight-item-card">
                    <span class="insight-label">主分类</span>
                    <strong>{{ categoryInsights.topCategory?.name || '暂无' }}</strong>
                  </div>
                  <div class="insight-item-card">
                    <span class="insight-label">分类分差</span>
                    <strong>{{ categoryInsights.spread }}分</strong>
                  </div>
                </div>
              </div>
            </div>
            <div
              v-else
              class="score-list real-stats-list"
            >
              <div 
                v-for="item in scoreDistributionItems" 
                :key="item.label" 
                class="score-item"
              >
                <div class="score-header">
                  <span class="skill-name">{{ item.label }}</span>
                  <span
                    class="skill-value"
                  >
                    {{ item.value }}
                  </span>
                </div>
                <div class="progress-bar real-stats-bar">
                  <div 
                    class="progress-fill" 
                    :style="{ 
                      width: `${Math.min(100, (item.value / Math.max(report.answerCount || 1, report.followUpCount || 1, 1)) * 100)}%`
                      ,backgroundColor: item.color
                    }"
                  />
                </div>
              </div>
            </div>
          </div>
        </section>

        <section
          v-if="scoreTrendPoints.length > 0"
          class="trend-section"
        >
          <div class="trend-card">
            <h2>作答表现趋势</h2>
            <ScoreTrendChart
              :data="scoreTrendPoints"
              title="单题得分趋势"
              height="320px"
            />
          </div>
          <div class="trend-summary-card">
            <h2>过程观察</h2>
            <div class="trend-summary-grid">
              <div class="trend-summary-item">
                <span class="trend-summary-label">起始得分</span>
                <strong>{{ scoreTrendSummary.startScore ?? '-' }}分</strong>
              </div>
              <div class="trend-summary-item">
                <span class="trend-summary-label">结束得分</span>
                <strong>{{ scoreTrendSummary.endScore ?? '-' }}分</strong>
              </div>
              <div class="trend-summary-item">
                <span class="trend-summary-label">平均得分</span>
                <strong>{{ scoreTrendSummary.avgScore ?? '-' }}分</strong>
              </div>
              <div class="trend-summary-item">
                <span class="trend-summary-label">最高得分</span>
                <strong>{{ scoreTrendSummary.maxScore ?? '-' }}分</strong>
              </div>
            </div>
            <p class="trend-summary-text">
              {{ trendDirectionText }}，结合追问表现可更直观地查看本次面试中的发挥变化。
            </p>
          </div>
        </section>

        <!-- 建议区域 -->
        <section
          v-if="hasInsightContent"
          class="suggestions-section"
        >
          <h2>复盘结论</h2>
          <div class="insight-columns">
            <div class="insight-column is-strength">
              <div class="insight-column-header">
                <span class="insight-column-title">优势亮点</span>
              </div>
              <ul class="insight-list">
                <li
                  v-for="(item, index) in strengthsWeaknesses.strengths"
                  :key="`strength-${index}`"
                  class="insight-list-item"
                >
                  {{ item }}
                </li>
              </ul>
            </div>
            <div class="insight-column is-weakness">
              <div class="insight-column-header">
                <span class="insight-column-title">待提升点</span>
              </div>
              <ul class="insight-list">
                <li
                  v-for="(item, index) in strengthsWeaknesses.weaknesses"
                  :key="`weakness-${index}`"
                  class="insight-list-item"
                >
                  {{ item }}
                </li>
              </ul>
            </div>
          </div>
          <div
            v-if="report.suggestions?.length > 0"
            class="recommendation-panel"
          >
            <h3>补充建议</h3>
            <ul class="suggestions-list">
              <li 
                v-for="(suggestion, index) in report.suggestions" 
                :key="index"
                class="suggestion-item"
              >
                <div class="suggestion-icon">
                  <svg
                    xmlns="http://www.w3.org/2000/svg"
                    width="20"
                    height="20"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="2"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                  >
                    <circle
                      cx="12"
                      cy="12"
                      r="10"
                    />
                    <path d="M12 16v-4" />
                    <path d="M12 8h.01" />
                  </svg>
                </div>
                <p>{{ suggestion }}</p>
              </li>
            </ul>
          </div>
        </section>

        <!-- 面试详情 -->
        <section
          v-if="report.interviewDetails?.length > 0"
          class="details-section"
        >
          <h2>面试详情</h2>
          <div class="timeline grouped-timeline">
            <div 
              v-for="(detail, index) in groupedInterviewDetails" 
              :key="`${index}-${detail.originalIndex}`"
              class="timeline-group"
            >
              <div
                class="timeline-item"
                :class="`role-${detail.role}`"
              >
                <div class="timeline-marker">
                  <svg
                    v-if="detail.role === 'interviewer'"
                    xmlns="http://www.w3.org/2000/svg"
                    width="16"
                    height="16"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="2"
                  >
                    <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
                    <circle
                      cx="12"
                      cy="7"
                      r="4"
                    />
                  </svg>
                  <svg
                    v-else
                    xmlns="http://www.w3.org/2000/svg"
                    width="16"
                    height="16"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="2"
                  >
                    <path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2" />
                    <circle
                      cx="12"
                      cy="7"
                      r="4"
                    />
                  </svg>
                </div>
                <div class="timeline-content">
                  <div class="message-header">
                    <span class="role-label">
                      {{ detail.role === 'interviewer' ? '面试官' : detail.role === 'candidate' ? '候选人' : '系统' }}
                    </span>
                    <span
                      v-if="detail.isFollowUp"
                      class="follow-up-badge"
                    >追问</span>
                    <span class="time-label">{{ formatDateTime(detail.createdAt) }}</span>
                  </div>
                  <div
                    v-if="detail.questionCategory || detail.score !== null && detail.score !== undefined"
                    class="message-meta-tags"
                  >
                    <span
                      v-if="detail.questionCategory"
                      class="meta-tag"
                    >{{ detail.questionCategory }}</span>
                    <span
                      v-if="detail.score !== null && detail.score !== undefined"
                      class="meta-tag is-score"
                    >{{ detail.score }}分</span>
                  </div>
                  <p class="message-content">
                    {{ detail.content }}
                  </p>

                  <div
                    v-if="detail.score !== null && detail.score !== undefined"
                    class="feedback-area"
                  >
                    <div
                      class="feedback-score"
                      :style="{ color: getScoreLevel(detail.score).color }"
                    >
                      得分: {{ detail.score }}分
                      <span class="score-level">({{ getScoreLevel(detail.score).label }})</span>
                    </div>
                    <p
                      v-if="detail.feedback"
                      class="feedback-text"
                    >
                      {{ detail.feedback }}
                    </p>
                  </div>
                </div>
              </div>

              <div
                v-if="detail.followUps.length > 0"
                class="follow-up-group"
              >
                <div
                  v-for="followUp in detail.followUps"
                  :key="`follow-${followUp.originalIndex}`"
                  class="timeline-item role-interviewer nested-follow-up"
                >
                  <div class="timeline-marker">
                    <svg
                      xmlns="http://www.w3.org/2000/svg"
                      width="16"
                      height="16"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      stroke-width="2"
                    >
                      <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
                      <circle
                        cx="12"
                        cy="7"
                        r="4"
                      />
                    </svg>
                  </div>
                  <div class="timeline-content">
                    <div class="message-header">
                      <span class="role-label">面试官</span>
                      <span class="follow-up-badge">追问</span>
                      <span class="time-label">{{ formatDateTime(followUp.createdAt) }}</span>
                    </div>
                    <div
                      v-if="followUp.questionCategory"
                      class="message-meta-tags"
                    >
                      <span class="meta-tag">{{ followUp.questionCategory }}</span>
                    </div>
                    <p class="message-content">
                      {{ followUp.content }}
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>
      </main>
    </template>
  </div>
</template>

<style scoped lang="scss">
.report-view {
  min-height: 100vh;
  background: #F8FAFC;
  padding: 24px;
  max-width: 1200px;
  margin: 0 auto;
}

// 加载和错误状态
.loading-container,
.error-container {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 60vh;
  
  .el-icon {
    color: #2563EB;
    margin-bottom: 16px;
  }
  
  p {
    color: #64748B;
    font-size: 14px;
  }
}

// 页面头部
.report-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 24px;
  padding-bottom: 16px;
  border-bottom: 1px solid rgba(0, 0, 0, 0.05);
  
  .header-left {
    display: flex;
    align-items: center;
    gap: 16px;
  }
  
  .back-btn {
    display: flex;
    align-items: center;
    gap: 4px;
    color: #64748B;
    cursor: pointer;
    transition: color 200ms ease;
    
    &:hover {
      color: #2563EB;
    }
  }
  
  .page-title {
    font-size: 24px;
    font-weight: 600;
    color: #1E293B;
    margin: 0;
  }
  
  .header-right {
    .el-button {
      display: flex;
      align-items: center;
      gap: 8px;
      background: #F97316;
      border-color: #F97316;
      
      &:hover {
        background: #EA580C;
        border-color: #EA580C;
      }
    }
  }
}

// 概览区域
.overview-section {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 24px;
  margin-bottom: 24px;
  
  @media (max-width: 768px) {
    grid-template-columns: 1fr;
  }
}

.score-card {
  background: white;
  border-radius: 16px;
  padding: 32px;
  box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
  display: flex;
  align-items: center;
  gap: 32px;
  
  .score-ring {
    width: 140px;
    height: 140px;
    border-radius: 50%;
    border: 8px solid #10B981;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    
    .score-value {
      font-size: 36px;
      font-weight: 700;
      line-height: 1;
    }
    
    .score-label {
      font-size: 12px;
      color: #64748B;
      margin-top: 4px;
    }
  }
  
  .score-info {
    flex: 1;
    
    .level-badge {
      display: inline-block;
      padding: 4px 12px;
      border-radius: 20px;
      color: white;
      font-size: 12px;
      font-weight: 600;
      margin-bottom: 16px;
    }
    
    .stats-grid {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 16px;
      
      .stat-item {
        text-align: center;
        
        .stat-value {
          display: block;
          font-size: 20px;
          font-weight: 600;
          color: #1E293B;
        }
        
        .stat-label {
          display: block;
          font-size: 12px;
          color: #64748B;
          margin-top: 4px;
        }
      }
    }

    .score-summary {
      margin: 16px 0 0;
      color: #475569;
      font-size: 14px;
      line-height: 1.7;
      max-width: 460px;
    }
  }
}

.info-card {
  background: white;
  border-radius: 16px;
  padding: 24px;
  box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
  
  h3 {
    font-size: 16px;
    font-weight: 600;
    color: #1E293B;
    margin: 0 0 16px 0;
  }
  
  .info-list {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  
  .info-item {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 8px 0;
    border-bottom: 1px solid rgba(0, 0, 0, 0.05);
    
    &:last-child {
      border-bottom: none;
    }
    
    dt {
      font-size: 14px;
      color: #64748B;
    }
    
    dd {
      font-size: 14px;
      color: #1E293B;
      margin: 0;
    }
  }
}

.context-section {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 24px;
  margin-bottom: 24px;

  @media (max-width: 768px) {
    grid-template-columns: 1fr;
  }
}

.context-card {
  background: white;
  border-radius: 16px;
  padding: 24px;
  box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);

  h2 {
    font-size: 18px;
    font-weight: 600;
    color: #1E293B;
    margin: 0 0 20px 0;
  }
}

.context-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;

  @media (max-width: 640px) {
    grid-template-columns: 1fr;
  }
}

.context-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 12px 16px;
  border-radius: 12px;
  background: #F8FAFC;

  &.full-width {
    grid-column: 1 / -1;
  }

  strong {
    color: #1E293B;
    line-height: 1.6;
  }
}

.context-label {
  font-size: 12px;
  color: #64748B;
}

// 技能分析区
.analysis-section {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 24px;
  margin-bottom: 24px;
  
  @media (max-width: 768px) {
    grid-template-columns: 1fr;
  }
}

.honest-score-fallback {
  min-height: 360px;
  display: flex;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 24px;
}

.fallback-score-card {
  width: min(100%, 460px);
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding: 24px;
  border-radius: 20px;
  background: linear-gradient(180deg, #F8FAFC 0%, #FFFFFF 100%);
  border: 1px solid rgba(37, 99, 235, 0.08);
  box-shadow: 0 16px 30px rgba(15, 23, 42, 0.06);
}

.fallback-badge {
  display: inline-flex;
  align-self: center;
  padding: 6px 12px;
  border-radius: 999px;
  background: rgba(37, 99, 235, 0.1);
  color: #2563EB;
  font-size: 12px;
  font-weight: 600;
}

.fallback-highlights {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;

  @media (max-width: 520px) {
    grid-template-columns: 1fr;
  }
}

.fallback-highlight {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 16px;
  border-radius: 16px;
  text-align: left;
  background: #FFFFFF;
  border: 1px solid rgba(148, 163, 184, 0.16);

  &.is-primary {
    background: linear-gradient(135deg, rgba(37, 99, 235, 0.12), rgba(96, 165, 250, 0.08));
    border-color: rgba(37, 99, 235, 0.2);
  }

  &.is-category {
    background: linear-gradient(135deg, rgba(14, 165, 233, 0.1), rgba(59, 130, 246, 0.08));
    border-color: rgba(14, 165, 233, 0.18);
  }
}

.fallback-highlight-label {
  font-size: 12px;
  color: #64748B;
}

.fallback-highlight-value {
  font-size: 20px;
  line-height: 1.4;
  color: #0F172A;
}

.fallback-score-label {
  margin: 0;
  color: #64748B;
  line-height: 1.7;
  font-size: 14px;
}

.real-stats-list {
  gap: 16px;
}

.real-stats-bar .progress-fill {
  background: linear-gradient(90deg, #2563EB, #60A5FA);
}

.radar-card,
.scores-card {
  background: white;
  border-radius: 16px;
  padding: 24px;
  box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
  
  h2 {
    font-size: 18px;
    font-weight: 600;
    color: #1E293B;
    margin: 0 0 20px 0;
  }
}

.radar-container {
  min-height: 360px;
}

.score-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.score-item {
  .score-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 8px;
    
    .skill-name {
      font-size: 14px;
      font-weight: 500;
      color: #1E293B;
    }

    .score-note {
      margin-left: 8px;
      padding: 2px 8px;
      border-radius: 999px;
      background: rgba(148, 163, 184, 0.14);
      color: #64748B;
      font-size: 11px;
      font-weight: 500;
      line-height: 1.4;
    }
    
    .skill-value {
      font-size: 14px;
      font-weight: 600;
    }
  }
  
  .progress-bar {
    height: 8px;
    background: rgba(0, 0, 0, 0.05);
    border-radius: 4px;
    overflow: hidden;
    
    .progress-fill {
      height: 100%;
      border-radius: 4px;
      transition: width 300ms ease;
    }
  }
}

.category-insight-panel {
  margin-top: 20px;
  padding-top: 20px;
  border-top: 1px solid rgba(15, 23, 42, 0.06);
}

.insight-badge-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 16px;
  flex-wrap: wrap;
}

.insight-badge {
  display: inline-flex;
  padding: 6px 12px;
  border-radius: 999px;
  background: rgba(37, 99, 235, 0.08);
  color: #2563EB;
  font-size: 12px;
  font-weight: 600;
}

.insight-muted {
  color: #64748B;
  font-size: 12px;
}

.insight-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.insight-item-card {
  padding: 14px 16px;
  border-radius: 14px;
  background: #F8FAFC;
  border: 1px solid rgba(148, 163, 184, 0.12);
  display: flex;
  flex-direction: column;
  gap: 6px;

  strong {
    color: #0F172A;
    font-size: 16px;
  }
}

.insight-label {
  color: #64748B;
  font-size: 12px;
}

.trend-section {
  display: grid;
  grid-template-columns: 1.4fr 1fr;
  gap: 24px;
  margin-bottom: 24px;

  @media (max-width: 900px) {
    grid-template-columns: 1fr;
  }
}

.trend-card,
.trend-summary-card {
  background: white;
  border-radius: 16px;
  padding: 24px;
  box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);

  h2 {
    font-size: 18px;
    font-weight: 600;
    color: #1E293B;
    margin: 0 0 20px 0;
  }
}

.trend-summary-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.trend-summary-item {
  padding: 16px;
  border-radius: 14px;
  background: linear-gradient(180deg, #F8FAFC 0%, #FFFFFF 100%);
  border: 1px solid rgba(148, 163, 184, 0.14);
  display: flex;
  flex-direction: column;
  gap: 6px;

  strong {
    font-size: 18px;
    color: #0F172A;
  }
}

.trend-summary-label {
  color: #64748B;
  font-size: 12px;
}

.trend-summary-text {
  margin: 18px 0 0;
  color: #475569;
  font-size: 14px;
  line-height: 1.7;
}

// 建议区域
.suggestions-section {
  background: white;
  border-radius: 16px;
  padding: 24px;
  box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
  margin-bottom: 24px;
  
  h2 {
    font-size: 18px;
    font-weight: 600;
    color: #1E293B;
    margin: 0 0 20px 0;
  }
}

.insight-columns {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;

  @media (max-width: 768px) {
    grid-template-columns: 1fr;
  }
}

.insight-column {
  border-radius: 16px;
  padding: 18px;
  border: 1px solid rgba(148, 163, 184, 0.14);
  background: #F8FAFC;

  &.is-strength {
    background: linear-gradient(180deg, rgba(16, 185, 129, 0.08) 0%, #FFFFFF 100%);
  }

  &.is-weakness {
    background: linear-gradient(180deg, rgba(249, 115, 22, 0.08) 0%, #FFFFFF 100%);
  }
}

.insight-column-header {
  margin-bottom: 12px;
}

.insight-column-title {
  font-size: 15px;
  font-weight: 600;
  color: #0F172A;
}

.insight-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.insight-list-item {
  position: relative;
  padding-left: 16px;
  color: #475569;
  line-height: 1.7;

  &::before {
    content: '';
    position: absolute;
    left: 0;
    top: 10px;
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: #2563EB;
  }
}

.recommendation-panel {
  margin-top: 20px;

  h3 {
    margin: 0 0 12px;
    font-size: 15px;
    color: #0F172A;
  }
}

.suggestions-list {
  list-style: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.suggestion-item {
  display: flex;
  gap: 12px;
  padding: 16px;
  background: #F8FAFC;
  border-radius: 12px;
  border-left: 4px solid #F97316;
  
  .suggestion-icon {
    flex-shrink: 0;
    width: 32px;
    height: 32px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: #FFF7ED;
    border-radius: 8px;
    color: #F97316;
  }
  
  p {
    margin: 0;
    font-size: 14px;
    color: #475569;
    line-height: 1.6;
  }
}

// 面试详情
.details-section {
  background: white;
  border-radius: 16px;
  padding: 24px;
  box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
  
  h2 {
    font-size: 18px;
    font-weight: 600;
    color: #1E293B;
    margin: 0 0 20px 0;
  }
}

.timeline {
  position: relative;
  padding-left: 32px;
  
  &::before {
    content: '';
    position: absolute;
    left: 11px;
    top: 0;
    bottom: 0;
    width: 2px;
    background: rgba(0, 0, 0, 0.1);
  }
}

.timeline-item {
  position: relative;
  padding-bottom: 24px;
  
  &:last-child {
    padding-bottom: 0;
  }
  
  .timeline-marker {
    position: absolute;
    left: -32px;
    width: 24px;
    height: 24px;
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    background: white;
    border: 2px solid #2563EB;
  }
  
  &.role-interviewer .timeline-marker {
    border-color: #2563EB;
    color: #2563EB;
  }
  
  &.role-candidate .timeline-marker {
    border-color: #10B981;
    color: #10B981;
  }
  
  &.role-system .timeline-marker {
    border-color: #64748B;
    color: #64748B;
  }
  
  .timeline-content {
    background: #F8FAFC;
    border-radius: 12px;
    padding: 16px;
    cursor: default;
    transition: box-shadow 200ms ease;
    
    &:hover {
      box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
    }
  }
  
  .message-header {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 8px;
    
    .role-label {
      font-size: 12px;
      font-weight: 600;
      color: #1E293B;
    }
    
    .follow-up-badge {
      font-size: 10px;
      padding: 2px 6px;
      background: #F97316;
      color: white;
      border-radius: 4px;
    }
    
    .time-label {
      font-size: 12px;
      color: #94A3B8;
      margin-left: auto;
    }
  }
  
  .message-content {
    margin: 0;
    font-size: 14px;
    color: #475569;
    line-height: 1.6;
    white-space: pre-wrap;
  }
  
  .feedback-area {
    margin-top: 12px;
    padding-top: 12px;
    border-top: 1px solid rgba(0, 0, 0, 0.05);
    
    .feedback-score {
      font-size: 14px;
      font-weight: 600;
      margin-bottom: 8px;
      
      .score-level {
        font-weight: 400;
        font-size: 12px;
      }
    }
    
    .feedback-text {
      margin: 0;
      font-size: 13px;
      color: #64748B;
      font-style: italic;
    }
  }
}

.details-section {
  .grouped-timeline {
    .timeline-group {
      padding-bottom: 24px;

      &:last-child {
        padding-bottom: 0;
      }
    }
  }

  .message-meta-tags {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-bottom: 10px;
  }

  .meta-tag {
    display: inline-flex;
    align-items: center;
    padding: 4px 10px;
    border-radius: 999px;
    background: rgba(37, 99, 235, 0.08);
    color: #2563EB;
    font-size: 12px;
    font-weight: 500;

    &.is-score {
      background: rgba(16, 185, 129, 0.1);
      color: #10B981;
    }
  }

  .follow-up-group {
    margin-left: 32px;
  }

  .nested-follow-up .timeline-marker {
    width: 20px;
    height: 20px;
    left: -30px;
  }

  .nested-follow-up .timeline-content {
    background: rgba(249, 115, 22, 0.04);
    border: 1px solid rgba(249, 115, 22, 0.08);
  }
}
</style>
