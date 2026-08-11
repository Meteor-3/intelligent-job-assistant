<script setup>
import { ref, onMounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  Document,
  Timer,
  Trophy,
  ArrowRight,
  Search
} from '@element-plus/icons-vue'
import { useMatchHistory } from '@/composables/useMatchHistory'
import { getMatchScoreLevel } from '@/api/jobs'
import { getResumes, isUsableResume } from '@/api/resume'
import { formatShanghaiDateTime } from '@/utils/datetime'

const router = useRouter()

// Composable
const { history, loading, loadHistory, sortBy, setSortBy } = useMatchHistory()

// Page state
const resumes = ref([])
const selectedResumeId = ref('')
const resumesLoading = ref(false)
const pageError = ref('')

// Load resume list
async function fetchResumes() {
  resumesLoading.value = true
  pageError.value = ''
  try {
    const response = await getResumes({ limit: 100 })
    resumes.value = (response.items || []).filter(r => isUsableResume(r))
    // Auto-select first parsed resume if none selected
    if (!selectedResumeId.value && resumes.value.length > 0) {
      selectedResumeId.value = String(resumes.value[0].id)
      await loadHistory(selectedResumeId.value)
    }
  } catch (error) {
    console.error('Failed to load resumes:', error)
    pageError.value = '加载简历列表失败，请稍后重试'
  } finally {
    resumesLoading.value = false
  }
}

// When user changes resume selection
async function handleResumeChange(resumeId) {
  selectedResumeId.value = resumeId
  pageError.value = ''
  await loadHistory(resumeId)
}

// Toggle sort
function handleSortChange(field) {
  setSortBy(field)
}

// Navigate to match detail
function viewMatchDetail(record) {
  const jobId = record.jobId || record.job_id
  const matchId = record.id || record.matchId || record.match_id
  if (!jobId || !matchId) {
    console.warn('Missing jobId or matchId for record:', record)
    return
  }
  router.push({
    path: `/jobs/${jobId}/match`,
    query: {
      matchId: String(matchId),
      resumeId: selectedResumeId.value
    }
  })
}

// Navigate to jobs explore page
function goToJobs() {
  router.push('/jobs')
}

// Format datetime
function formatTime(time) {
  return formatShanghaiDateTime(time)
}

// Build missing skills summary text
function getMissingSkillsSummary(record) {
  const missing = [
    ...(record.missingRequiredSkills || record.missing_required_skills || []),
    ...(record.missingPreferredSkills || record.missing_preferred_skills || [])
  ]
  if (missing.length === 0) return null
  const slice = missing.slice(0, 3).join('、')
  return missing.length > 3 ? `${slice} 等${missing.length}项` : slice
}

// Build a brief analysis summary line
function getAnalysisSummary(record) {
  const parts = []
  const score = record.matchScore ?? record.overallScore ?? record.match_score ?? record.overall_score
  if (score != null) {
    const level = getMatchScoreLevel(score)
    parts.push(level.text || level.level)
  }
  const missingSummary = getMissingSkillsSummary(record)
  if (missingSummary) {
    parts.push(`待补: ${missingSummary}`)
  }
  return parts.join(' · ')
}

// Score display helpers
function getScoreDisplay(record) {
  return record.matchScore ?? record.overallScore ?? record.match_score ?? record.overall_score ?? 0
}

function getScoreLevelInfo(record) {
  const score = getScoreDisplay(record)
  return getMatchScoreLevel(score)
}

// Resume display name
function getResumeName(resume) {
  if (resume.originalFilename) return resume.originalFilename
  if (resume.parsedData?.name) return resume.parsedData.name
  return `简历 #${resume.id}`
}

onMounted(() => {
  fetchResumes()
})
</script>

<template>
  <div class="job-match-history-view">
    <!-- 页面头部 -->
    <div class="page-header">
      <div class="header-left">
        <h1>匹配历史</h1>
        <span class="history-count">
          {{ history.length > 0 ? `共 ${history.length} 条记录` : '' }}
        </span>
      </div>
    </div>

    <!-- 控制栏：简历选择 + 排序 -->
    <div class="controls-section card">
      <div class="controls-row">
        <div class="control-item">
          <label>选择简历</label>
          <el-select
            v-model="selectedResumeId"
            placeholder="请选择简历"
            :loading="resumesLoading"
            style="width: 260px"
            @change="handleResumeChange"
          >
            <el-option
              v-for="resume in resumes"
              :key="resume.id"
              :label="getResumeName(resume)"
              :value="String(resume.id)"
            />
          </el-select>
        </div>

        <div class="control-item">
          <label>排序方式</label>
          <el-radio-group
            v-model="sortBy"
            size="default"
            @change="handleSortChange"
          >
            <el-radio-button label="score">
              <el-icon class="mr-2">
                <Trophy />
              </el-icon>
              按分数
            </el-radio-button>
            <el-radio-button label="time">
              <el-icon class="mr-2">
                <Timer />
              </el-icon>
              按时间
            </el-radio-button>
          </el-radio-group>
        </div>
      </div>

      <el-alert
        v-if="pageError"
        :title="pageError"
        type="error"
        :closable="false"
        show-icon
        style="margin-top: var(--space-md)"
      />
    </div>

    <!-- 历史记录列表 -->
    <div
      v-loading="loading || resumesLoading"
      class="history-list"
    >
      <template v-if="history.length > 0">
        <div
          v-for="record in history"
          :key="record.id || record.matchId || record.jobId"
          class="history-card card cursor-pointer"
          @click="viewMatchDetail(record)"
        >
          <!-- 分数区域 -->
          <div class="score-block">
            <div
              class="score-circle"
              :style="{ '--score-color': getScoreLevelInfo(record).color }"
            >
              <span class="score-number">{{ getScoreDisplay(record) }}</span>
              <span class="score-unit">分</span>
            </div>
            <el-tag
              size="small"
              :type="getScoreLevelInfo(record).type || 'info'"
              effect="light"
            >
              {{ getScoreLevelInfo(record).text || getScoreLevelInfo(record).level }}
            </el-tag>
          </div>

          <!-- 岗位信息 -->
          <div class="record-info">
            <div class="record-header">
              <h3>{{ record.jobTitle || record.title || '未知名称' }}</h3>
            </div>
            <p class="record-company">
              {{ record.company || record.companyName || '' }}
            </p>
            <div class="record-meta">
              <span>
                <el-icon><Timer /></el-icon>
                {{ formatTime(record.createdAt || record.created_at) }}
              </span>
            </div>
            <p
              v-if="getAnalysisSummary(record)"
              class="record-summary"
            >
              {{ getAnalysisSummary(record) }}
            </p>
          </div>

          <!-- 操作箭头 -->
          <div class="record-action">
            <el-icon
              :size="20"
              color="var(--color-text-muted)"
            >
              <ArrowRight />
            </el-icon>
          </div>
        </div>
      </template>

      <!-- 空状态 -->
      <div
        v-else
        class="empty-state"
      >
        <el-icon
          :size="80"
          color="#94A3B8"
        >
          <Document />
        </el-icon>
        <p>还没有匹配记录</p>
        <p class="empty-hint">
          选择一份简历，或去岗位探索开始新的匹配
        </p>
        <el-button
          type="primary"
          @click="goToJobs"
        >
          <el-icon class="mr-2">
            <Search />
          </el-icon>
          去岗位探索
        </el-button>
      </div>
    </div>
  </div>
</template>

<style lang="scss" scoped>
.job-match-history-view {
  display: flex;
  flex-direction: column;
  gap: var(--space-xl);
}

.page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.header-left {
  display: flex;
  align-items: baseline;
  gap: var(--space-md);

  h1 {
    font-size: $font-size-2xl;
    font-weight: $font-weight-bold;
    color: var(--color-text);
    margin: 0;
  }
}

.history-count {
  font-size: $font-size-sm;
  color: var(--color-text-muted);
}

.controls-section {
  padding: var(--space-lg);
}

.controls-row {
  display: flex;
  align-items: flex-end;
  gap: var(--space-lg);
  flex-wrap: wrap;
}

.control-item {
  display: flex;
  flex-direction: column;
  gap: var(--space-xs);

  label {
    font-size: $font-size-sm;
    color: var(--color-text-muted);
  }
}

.history-list {
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
  min-height: 300px;
}

.history-card {
  display: flex;
  align-items: center;
  gap: var(--space-lg);
  padding: var(--space-lg);
  transition: all 0.2s ease;

  &:hover {
    background: var(--color-bg-hover);
  }
}

.score-block {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--space-xs);
  min-width: 80px;
  flex-shrink: 0;
}

.score-circle {
  display: flex;
  align-items: baseline;
  justify-content: center;
  color: var(--score-color, var(--color-primary));
}

.score-number {
  font-size: $font-size-2xl;
  font-weight: $font-weight-bold;
}

.score-unit {
  font-size: $font-size-sm;
  margin-left: 2px;
}

.record-info {
  flex: 1;
  min-width: 0;
}

.record-header {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  margin-bottom: var(--space-xs);

  h3 {
    font-size: $font-size-lg;
    font-weight: $font-weight-semibold;
    color: var(--color-text);
    margin: 0;
  }
}

.record-company {
  margin: 0 0 var(--space-xs);
  font-size: $font-size-sm;
  color: var(--color-text-muted);
}

.record-meta {
  display: flex;
  gap: var(--space-lg);
  font-size: $font-size-sm;
  color: var(--color-text-muted);
  margin-bottom: var(--space-xs);

  span {
    display: inline-flex;
    align-items: center;
    gap: var(--space-xs);
  }
}

.record-summary {
  margin: 0;
  font-size: $font-size-sm;
  color: var(--color-text-secondary);
}

.record-action {
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: var(--space-3xl) var(--space-xl);
  text-align: center;

  p {
    margin: var(--space-sm) 0 0;
    font-size: $font-size-lg;
    color: var(--color-text-muted);
  }

  .empty-hint {
    margin: var(--space-xs) 0 var(--space-lg);
    font-size: $font-size-sm;
    color: var(--color-text-muted);
  }
}

.cursor-pointer {
  cursor: pointer;
}

.mr-2 {
  margin-right: var(--space-xs);
}

@media (max-width: 768px) {
  .page-header,
  .controls-row {
    flex-direction: column;
    align-items: stretch;
  }

  .history-card {
    flex-wrap: wrap;
  }

  .record-action {
    width: 100%;
    justify-content: flex-end;
    margin-top: var(--space-sm);
  }
}
</style>
