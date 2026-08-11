<script setup>
import { ref, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Clock,
  VideoPlay,
  CircleCheck,
  CircleClose,
  Document,
  Plus,
  Calendar,
  Timer,
  Delete
} from '@element-plus/icons-vue'
import {
  getInterviews,
  cancelInterview,
  getStatusLabel,
  getStatusType,
  formatDateTime,
  formatDuration,
  formatScore,
  INTERVIEW_STATUS
} from '@/api/interviews'
import {
  getInterviewStatusOptions,
  shouldShowInterviewStatusTag
} from '@/utils/interviewHistoryPresentation.js'
import { isWithinShanghaiDateRange } from '@/utils/datetime'

const router = useRouter()

// 状态图标映射
function getStatusIcon(status) {
  const icons = {
    pending: Clock,
    in_progress: VideoPlay,
    completed: CircleCheck,
    cancelled: CircleClose
  }
  return icons[status] || Document
}

// 状态
const interviews = ref([])
const loading = ref(false)
const total = ref(0)
const pagination = ref({
  page: 1,
  pageSize: 10
})

// 筛选条件
const filters = ref({
  status: '',
  dateRange: null
})

// 状态选项
const statusOptions = getInterviewStatusOptions()

// 计算筛选后的列表
const filteredInterviews = computed(() => {
  let result = interviews.value

  // 状态筛选（前端补充筛选，后端已支持）
  if (filters.value.status) {
    result = result.filter(i => i.status === filters.value.status)
  }

  // 日期范围筛选（前端补充筛选）
  if (filters.value.dateRange && filters.value.dateRange.length === 2) {
    result = result.filter(i => isWithinShanghaiDateRange(i.createdAt, filters.value.dateRange))
  }

  return result
})

// 获取面试列表
async function fetchInterviews() {
  loading.value = true
  try {
    const result = await getInterviews({
      skip: (pagination.value.page - 1) * pagination.value.pageSize,
      limit: pagination.value.pageSize
    })
    interviews.value = result.items || []
    total.value = result.total || 0
  } catch (error) {
    console.error('获取面试列表失败:', error)
    ElMessage.error('获取面试列表失败')
  } finally {
    loading.value = false
  }
}

// 搜索
function handleSearch() {
  pagination.value.page = 1
  fetchInterviews()
}

// 重置筛选
function handleReset() {
  filters.value = {
    status: '',
    dateRange: null
  }
  pagination.value.page = 1
  fetchInterviews()
}

// 查看详情
function viewDetail(interview) {
  if (interview.status === INTERVIEW_STATUS.COMPLETED) {
    // 已完成的面试跳转到复盘报告
    router.push(`/reports/${interview.id}`)
  } else if (interview.status === INTERVIEW_STATUS.IN_PROGRESS || interview.status === INTERVIEW_STATUS.PENDING) {
    // 进行中或暂停的面试跳转到面试页面
    router.push(`/interview/${interview.id}`)
  } else {
    ElMessage.info('该面试暂无详情可查看')
  }
}

// 继续面试
function continueInterview(interview) {
  router.push(`/interview/${interview.id}`)
}

// 删除面试
async function handleDelete(interview) {
  try {
    await ElMessageBox.confirm(
      `确定要删除面试记录吗？删除后无法恢复。`,
      '删除确认',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      }
    )

    // 调用取消接口
    await cancelInterview(interview.id)
    ElMessage.success('删除成功')
    fetchInterviews()
  } catch (error) {
    if (error !== 'cancel') {
      console.error('删除失败:', error)
      ElMessage.error('删除失败')
    }
  }
}

// 分页改变
function handlePageChange(page) {
  pagination.value.page = page
  fetchInterviews()
}

// 开始新面试
function startNewInterview() {
  router.push('/interview')
}

// 判断是否可以继续
function canContinue(status) {
  return status === INTERVIEW_STATUS.IN_PROGRESS || status === INTERVIEW_STATUS.PENDING
}

// 判断是否可以查看报告
function canViewReport(status) {
  return status === INTERVIEW_STATUS.COMPLETED
}

// 初始化
onMounted(() => {
  fetchInterviews()
})
</script>

<template>
  <div class="interview-history">
    <!-- 页面头部 -->
    <div class="page-header">
      <div class="header-left">
        <h1>面试历史</h1>
        <span class="interview-count">共 {{ total }} 次面试</span>
      </div>
      <el-button
        type="primary"
        @click="startNewInterview"
      >
        <el-icon class="mr-2">
          <Plus />
        </el-icon>
        开始新面试
      </el-button>
    </div>

    <!-- 筛选区域 -->
    <div class="filter-section card">
      <div class="filter-row">
        <div class="filter-item">
          <label>状态筛选</label>
          <el-select
            v-model="filters.status"
            placeholder="选择状态"
            clearable
            style="width: 150px"
          >
            <el-option
              v-for="item in statusOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
        </div>

        <div class="filter-item">
          <label>日期范围</label>
          <el-date-picker
            v-model="filters.dateRange"
            type="daterange"
            range-separator="至"
            start-placeholder="开始日期"
            end-placeholder="结束日期"
            value-format="YYYY-MM-DD"
            style="width: 280px"
          />
        </div>

        <div class="filter-actions">
          <el-button @click="handleReset">
            重置
          </el-button>
          <el-button
            type="primary"
            @click="handleSearch"
          >
            搜索
          </el-button>
        </div>
      </div>
    </div>

    <!-- 面试列表 -->
    <div
      v-loading="loading"
      class="interview-list"
    >
      <template v-if="filteredInterviews.length > 0">
        <div
          v-for="interview in filteredInterviews"
          :key="interview.id"
          class="interview-card card cursor-pointer"
          @click="viewDetail(interview)"
        >
          <!-- 状态图标 -->
          <div class="interview-status-icon">
            <el-icon :size="32">
              <component :is="getStatusIcon(interview.status)" />
            </el-icon>
          </div>

          <!-- 面试信息 -->
          <div class="interview-info">
            <div class="interview-header">
              <h3>面试 #{{ interview.id }}</h3>
              <el-tag
                v-if="shouldShowInterviewStatusTag(interview.status)"
                :type="getStatusType(interview.status)"
                size="small"
              >
                {{ getStatusLabel(interview.status) }}
              </el-tag>
            </div>

            <div class="interview-meta">
              <span>
                <el-icon><Calendar /></el-icon>
                {{ formatDateTime(interview.createdAt) }}
              </span>
              <span v-if="interview.startedAt && interview.completedAt">
                <el-icon><Timer /></el-icon>
                {{ formatDuration(interview.startedAt, interview.completedAt) }}
              </span>
              <span v-if="interview.questionCount">
                <el-icon><Document /></el-icon>
                {{ interview.questionCount }} 道题目
              </span>
            </div>

            <!-- 分数展示 -->
            <div
              v-if="interview.status === 'completed' && interview.score !== null"
              class="score-section"
            >
              <div class="score-label">
                综合得分
              </div>
              <div class="score-value">
                <span class="score-number">{{ formatScore(interview.score) }}</span>
                <span class="score-unit">分</span>
              </div>
            </div>
          </div>

          <!-- 操作按钮 -->
          <div
            class="interview-actions"
            @click.stop
          >
            <el-button
              v-if="canContinue(interview.status)"
              type="primary"
              text
              @click="continueInterview(interview)"
            >
              <el-icon><VideoPlay /></el-icon>
              {{ interview.status === 'pending' ? '开始' : '继续' }}
            </el-button>
            <el-button
              v-if="canViewReport(interview.status)"
              type="primary"
              text
              @click="viewDetail(interview)"
            >
              <el-icon><Document /></el-icon>
              查看报告
            </el-button>
            <el-button
              type="danger"
              text
              @click="handleDelete(interview)"
            >
              <el-icon><Delete /></el-icon>
              删除
            </el-button>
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
        <p>暂无面试记录</p>
        <el-button
          type="primary"
          @click="startNewInterview"
        >
          <el-icon class="mr-2">
            <Plus />
          </el-icon>
          开始第一次面试
        </el-button>
      </div>
    </div>

    <!-- 分页 -->
    <div
      v-if="total > pagination.pageSize"
      class="pagination-section"
    >
      <el-pagination
        v-model:current-page="pagination.page"
        :page-size="pagination.pageSize"
        :total="total"
        layout="prev, pager, next"
        @current-change="handlePageChange"
      />
    </div>
  </div>
</template>

<style lang="scss" scoped>
.interview-history {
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

.interview-count {
  font-size: $font-size-sm;
  color: var(--color-text-muted);
}

.filter-section {
  padding: var(--space-lg);
}

.filter-row {
  display: flex;
  align-items: flex-end;
  gap: var(--space-lg);
  flex-wrap: wrap;
}

.filter-item {
  display: flex;
  flex-direction: column;
  gap: var(--space-xs);

  label {
    font-size: $font-size-sm;
    color: var(--color-text-muted);
  }
}

.filter-actions {
  display: flex;
  gap: var(--space-sm);
  margin-left: auto;
}

.interview-list {
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
  min-height: 300px;
}

.interview-card {
  display: flex;
  align-items: flex-start;
  gap: var(--space-lg);
  padding: var(--space-lg);
  transition: all 0.2s ease;

  &:hover {
    background: var(--color-bg-hover);
  }
}

.interview-status-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 64px;
  height: 64px;
  background: linear-gradient(135deg, rgba(37, 99, 235, 0.1), rgba(59, 130, 246, 0.1));
  border-radius: $radius-lg;
  color: var(--color-primary);
  flex-shrink: 0;
}

.interview-info {
  flex: 1;
  min-width: 0;
}

.interview-header {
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

.interview-meta {
  display: flex;
  gap: var(--space-lg);
  font-size: $font-size-sm;
  color: var(--color-text-muted);

  span {
    display: flex;
    align-items: center;
    gap: var(--space-xs);
  }
}

.score-section {
  margin-top: var(--space-sm);
  display: flex;
  align-items: baseline;
  gap: var(--space-sm);
}

.score-label {
  font-size: $font-size-sm;
  color: var(--color-text-muted);
}

.score-value {
  display: flex;
  align-items: baseline;
}

.score-number {
  font-size: $font-size-2xl;
  font-weight: $font-weight-bold;
  color: var(--color-primary);
}

.score-unit {
  font-size: $font-size-sm;
  color: var(--color-text-muted);
  margin-left: 2px;
}

.interview-actions {
  display: flex;
  gap: var(--space-xs);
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
    margin: var(--space-lg) 0;
    font-size: $font-size-lg;
    color: var(--color-text-muted);
  }
}

.pagination-section {
  display: flex;
  justify-content: center;
  padding: var(--space-md) 0;
}

.mr-2 {
  margin-right: var(--space-xs);
}
</style>
