<script setup>
import { ref, onActivated, onMounted, onUnmounted } from 'vue'
import { onBeforeRouteLeave, useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Plus,
  Document,
  Picture,
  FolderOpened,
  Clock,
  WarningFilled,
  Edit,
  RefreshRight,
  Delete
} from '@element-plus/icons-vue'
import {
  getResumes,
  deleteResume,
  formatFileSize,
  getFileTypeIcon,
  getStatusType,
  getStatusText,
  createProgressListener,
  isUsableResume
} from '@/api/resume'
import { formatShanghaiDateTime } from '@/utils/datetime'
import { useUserStore } from '@/stores/user'
import { useRequireLogin } from '@/composables/useRequireLogin'

const router = useRouter()
const route = useRoute()
const userStore = useUserStore()
const { requireLogin } = useRequireLogin()

defineOptions({ name: 'ResumeView' })

function resolveFileTypeIcon(fileType) {
  return getFileTypeIcon(fileType) === 'Picture' ? Picture : Document
}

// 状态
const resumes = ref([])
const loading = ref(false)
const total = ref(0)
const pagination = ref({
  page: 1,
  pageSize: 10
})

// 活跃的进度监听器
const progressListeners = ref(new Map())
const hasLoaded = ref(false)
const lastRefreshToken = ref(null)
const shouldRefreshOnReturn = ref(false)

function getRefreshToken() {
  const refreshToken = route.query.refresh
  return Array.isArray(refreshToken) ? refreshToken[0] : refreshToken || null
}

// 获取简历列表
async function fetchResumes() {
  loading.value = true
  try {
    const result = await getResumes({
      skip: (pagination.value.page - 1) * pagination.value.pageSize,
      limit: pagination.value.pageSize
    })
    resumes.value = result.items || []
    total.value = result.total || 0

    // 为处理中的简历启动进度监听
    resumes.value.forEach(resume => {
      if (resume.status === 'processing') {
        startProgressListener(resume.id)
      }
    })
  } catch (error) {
    console.error('获取简历列表失败:', error)
  } finally {
    loading.value = false
    hasLoaded.value = true
    lastRefreshToken.value = getRefreshToken()
  }
}

// 启动进度监听
function startProgressListener(resumeId) {
  if (progressListeners.value.has(resumeId)) return

  const eventSource = createProgressListener(
    resumeId,
    (data) => {
      // 更新列表中的进度
      const index = resumes.value.findIndex(r => r.id === resumeId)
      if (index !== -1) {
        resumes.value[index] = {
          ...resumes.value[index],
          ...data
        }
      }
    },
    (error) => {
      console.error('进度监听错误:', error)
      progressListeners.value.delete(resumeId)
    },
    () => {
      progressListeners.value.delete(resumeId)
    }
  )

  progressListeners.value.set(resumeId, eventSource)
}

// 跳转到新建简历页面
function goToCreate() {
  router.push('/resume/create')
}

// 跳转到上传页面
function goToUpload() {
  router.push('/resume/upload')
}

function exploreMatchingJobs(resume) {
  router.push({
    path: '/jobs',
    query: { resumeId: resume.id }
  })
}

// 跳转到编辑页面
function goToEdit(resume) {
  if (!isUsableResume(resume)) {
    ElMessage.warning('简历尚未就绪，无法编辑')
    return
  }
  router.push(`/resume/${resume.id}/edit`)
}

// 查看详情
function viewResume(resume) {
  if (isUsableResume(resume)) {
    goToEdit(resume)
  } else {
    ElMessage.info('简历正在处理中，请稍后...')
  }
}

// 删除简历
function getResumeDisplayName(resume) {
  return resume.title || resume.originalFilename || resume.filename || `简历 #${resume.id}`
}

async function handleDelete(resume) {
  try {
    await ElMessageBox.confirm(
      `确定要删除简历 "${getResumeDisplayName(resume)}" 吗？`,
      '删除确认',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      }
    )

    await deleteResume(resume.id)
    ElMessage.success('删除成功')
    fetchResumes()
  } catch (error) {
    if (error !== 'cancel') {
      console.error('删除失败:', error)
    }
  }
}

// 重新解析
async function handleReparse(resume) {
  router.push(`/resume/${resume.id}/edit`)
}

// 分页改变
function handlePageChange(page) {
  pagination.value.page = page
  fetchResumes()
}

// 格式化日期
function formatDate(dateStr) {
  return formatShanghaiDateTime(dateStr)
}

// 清理监听器
onMounted(() => {
  if (userStore.isLoggedIn) {
    fetchResumes()
  }
})

onActivated(() => {
  if (!userStore.isLoggedIn || !hasLoaded.value) {
    return
  }

  const refreshToken = getRefreshToken()
  if (shouldRefreshOnReturn.value || (refreshToken && refreshToken !== lastRefreshToken.value)) {
    shouldRefreshOnReturn.value = false
    fetchResumes()
  }
})

onBeforeRouteLeave((to) => {
  shouldRefreshOnReturn.value = to.path.startsWith('/resume') && to.path !== '/resume'
})

onUnmounted(() => {
  progressListeners.value.forEach(es => {
    es.close()
  })
  progressListeners.value.clear()
})
</script>

<template>
  <div class="resume-view">
    <!-- 页面头部 -->
    <div class="page-header">
      <div class="header-left">
        <h1>简历管理</h1>
        <span class="resume-count">共 {{ total }} 份简历</span>
      </div>
      <div class="header-actions">
        <el-button @click="requireLogin(goToUpload)">
          上传已有简历
        </el-button>
        <el-button
          type="primary"
          @click="requireLogin(goToCreate)"
        >
          <el-icon class="mr-2">
            <Plus />
          </el-icon>
          新建简历
        </el-button>
      </div>
    </div>

    <!-- 简历列表 -->
    <div
      v-loading="loading"
      class="resume-list"
    >
      <template v-if="resumes.length > 0">
        <div
          v-for="resume in resumes"
          :key="resume.id"
          class="resume-card card cursor-pointer"
          @click="viewResume(resume)"
        >
          <!-- 文件图标 -->
          <div class="resume-icon">
            <el-icon :size="40">
              <component :is="resolveFileTypeIcon(resume.fileType)" />
            </el-icon>
          </div>

          <!-- 简历信息 -->
          <div class="resume-info">
            <div class="resume-title">
              <h3>{{ getResumeDisplayName(resume) }}</h3>
              <el-tag
                :type="getStatusType(resume.status)"
                size="small"
              >
                {{ getStatusText(resume.status) }}
              </el-tag>
            </div>
            
            <div class="resume-meta">
              <span>
                <el-icon><Document /></el-icon>
                {{ resume.fileType?.toUpperCase() }}
              </span>
              <span>
                <el-icon><FolderOpened /></el-icon>
                {{ formatFileSize(resume.fileSize) }}
              </span>
              <span>
                <el-icon><Clock /></el-icon>
                {{ formatDate(resume.createdAt) }}
              </span>
            </div>

            <!-- 进度条 -->
            <div
              v-if="resume.status === 'processing'"
              class="progress-section"
            >
              <el-progress
                :percentage="resume.progress || 0"
                :format="(p) => `${p}%`"
                :stroke-width="6"
              />
              <span class="progress-message">{{ resume.progressMessage || '处理中...' }}</span>
            </div>

            <!-- 错误信息 -->
            <div
              v-if="resume.status === 'error'"
              class="error-section"
            >
              <el-icon><WarningFilled /></el-icon>
              <span>{{ resume.errorMessage || '解析失败，请重新上传' }}</span>
            </div>
          </div>

          <!-- 操作按钮 -->
          <div
            class="resume-actions"
            @click.stop
          >
            <el-button
              v-if="isUsableResume(resume)"
              type="primary"
              text
              @click="exploreMatchingJobs(resume)"
            >
              <el-icon><FolderOpened /></el-icon>
              探索匹配岗位
            </el-button>
            <el-button
              v-if="isUsableResume(resume)"
              type="primary"
              text
              @click="goToEdit(resume)"
            >
              <el-icon><Edit /></el-icon>
              编辑
            </el-button>
            <el-button
              v-if="resume.status === 'error'"
              type="warning"
              text
              @click="handleReparse(resume)"
            >
              <el-icon><RefreshRight /></el-icon>
              重试
            </el-button>
            <el-button
              type="danger"
              text
              @click="handleDelete(resume)"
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
        <p>暂无简历</p>
        <el-button
          type="primary"
          @click="requireLogin(goToCreate)"
        >
          <el-icon class="mr-2">
            <Plus />
          </el-icon>
          登录后新建简历
        </el-button>
        <p class="empty-hint">
          或
          <a
            class="link"
            @click="requireLogin(goToUpload)"
          >登录后上传简历</a>
        </p>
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
.resume-view {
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

.resume-count {
  font-size: $font-size-sm;
  color: var(--color-text-muted);
}

.resume-list {
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
  min-height: 300px;
}

.resume-card {
  display: flex;
  align-items: flex-start;
  gap: var(--space-lg);
  padding: var(--space-lg);
  transition: all 0.2s ease;

  &:hover {
    background: var(--color-bg-hover);
  }
}

.resume-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 72px;
  height: 72px;
  background: linear-gradient(135deg, rgba(37, 99, 235, 0.1), rgba(59, 130, 246, 0.1));
  border-radius: $radius-lg;
  color: var(--color-primary);
  flex-shrink: 0;
}

.resume-info {
  flex: 1;
  min-width: 0;
}

.resume-title {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  margin-bottom: var(--space-xs);

  h3 {
    font-size: $font-size-lg;
    font-weight: $font-weight-semibold;
    color: var(--color-text);
    margin: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
}

.resume-meta {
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

.progress-section {
  margin-top: var(--space-sm);

  .el-progress {
    max-width: 300px;
  }

  .progress-message {
    display: block;
    margin-top: var(--space-xs);
    font-size: $font-size-xs;
    color: var(--color-text-muted);
  }
}

.error-section {
  display: flex;
  align-items: center;
  gap: var(--space-xs);
  margin-top: var(--space-sm);
  color: var(--color-danger);
  font-size: $font-size-sm;
}

.resume-actions {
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

  .empty-hint {
    margin: var(--space-sm) 0 0;
    font-size: $font-size-sm;
    color: var(--color-text-muted);

    .link {
      color: var(--color-primary);
      cursor: pointer;
      text-decoration: none;

      &:hover {
        text-decoration: underline;
      }
    }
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
