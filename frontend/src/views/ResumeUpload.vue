<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  ArrowLeft,
  UploadFilled,
  Upload,
  Loading,
  CircleCheckFilled,
  CircleCloseFilled,
  Edit,
  Document,
  InfoFilled
} from '@element-plus/icons-vue'
import { formatFileSize } from '@/api/resume'
import { acceptedTypes, maxFileSize, useResumeUpload } from '@/composables/useResumeUpload'

const router = useRouter()
const fileInputRef = ref(null)

// 文件相关
const file = ref(null)
const fileList = ref([])
const dragActive = ref(false)

const {
  uploading,
  uploadProgress,
  processingProgress,
  processingMessage,
  processingStatus,
  currentResumeId,
  acceptString,
  startUpload: uploadSelectedFile,
  reset
} = useResumeUpload({
  onSuccess: () => {
    router.push(`/resume/${currentResumeId.value}/edit`)
  },
  onError: (error) => {
    if (error?.code === 'INVALID_FILE_TYPE') {
      ElMessage.error(`不支持的文件类型: .${error.ext}，请上传 ${acceptedTypes.join('/').toUpperCase()} 格式的文件`)
      return
    }

    if (error?.code === 'FILE_TOO_LARGE') {
      ElMessage.error(`文件大小超过限制（最大 ${formatFileSize(maxFileSize)}）`)
      return
    }

    ElMessage.error(processingStatus.value === 'error' && processingMessage.value ? processingMessage.value : '上传失败，请重试')
  }
})

// 文件选择处理
function handleFileChange(uploadFile) {
  const rawFile = uploadFile.raw
  
  // 验证文件类型
  const ext = rawFile.name.split('.').pop().toLowerCase()
  if (!acceptedTypes.includes(ext)) {
    ElMessage.error(`不支持的文件类型: .${ext}，请上传 ${acceptedTypes.join('/').toUpperCase()} 格式的文件`)
    return false
  }

  // 验证文件大小
  if (rawFile.size > maxFileSize) {
    ElMessage.error(`文件大小超过限制（最大 ${formatFileSize(maxFileSize)}）`)
    return false
  }

  file.value = rawFile
  fileList.value = [uploadFile]
  return false // 阻止自动上传
}

function handleNativeFileChange(event) {
  const rawFile = event.target.files?.[0]

  if (!rawFile) {
    return
  }

  handleFileChange({
    raw: rawFile,
    name: rawFile.name,
    size: rawFile.size
  })

  event.target.value = ''
}

function openFileDialog() {
  fileInputRef.value?.click()
}

// 拖拽处理
function handleDragEnter(e) {
  e.preventDefault()
  dragActive.value = true
}

function handleDragLeave(e) {
  e.preventDefault()
  dragActive.value = false
}

function handleDrop(e) {
  e.preventDefault()
  dragActive.value = false

  const droppedFiles = e.dataTransfer.files
  if (droppedFiles.length > 0) {
    const rawFile = droppedFiles[0]
    
    // 模拟 el-upload 的文件对象
    handleFileChange({
      raw: rawFile,
      name: rawFile.name,
      size: rawFile.size
    })
  }
}

// 移除文件
function handleRemove() {
  file.value = null
  fileList.value = []
  reset()
}

// 开始上传
async function startUpload() {
  if (!file.value) return
  await uploadSelectedFile(file.value)
  if (processingStatus.value !== 'error') {
    ElMessage.success('上传成功，正在解析简历...')
  }
}

// 查看简历
function goToResume() {
  if (currentResumeId.value) {
    router.push(`/resume/${currentResumeId.value}/edit`)
  } else {
    router.push('/resume')
  }
}

// 返回列表
function goBack() {
  router.push('/resume')
}

// 重新上传
function resetUpload() {
  handleRemove()
}
</script>

<template>
  <div class="resume-upload-view">
    <!-- 页面头部 -->
    <div class="page-header">
      <el-button
        text
        @click="goBack"
      >
        <el-icon class="mr-2">
          <ArrowLeft />
        </el-icon>
        返回列表
      </el-button>
      <h1>上传简历</h1>
    </div>

    <!-- 上传区域 -->
    <div class="upload-container card">
      <!-- 拖拽上传区域 -->
      <div
        v-if="processingStatus === '' && !file"
        class="upload-dragger"
        :class="{ 'drag-active': dragActive }"
        @dragenter="handleDragEnter"
        @dragover.prevent
        @dragleave="handleDragLeave"
        @drop="handleDrop"
        @click="openFileDialog"
      >
        <el-icon
          class="upload-icon"
          :size="64"
        >
          <UploadFilled />
        </el-icon>
        <div class="upload-text">
          <p class="upload-hint">
            拖拽文件到此处，或<em>点击上传</em>
          </p>
          <p class="upload-tip">
            支持 PDF、DOC、DOCX、TXT、PNG、JPG 格式，最大 10MB
          </p>
        </div>
        <input
          ref="fileInputRef"
          class="sr-only"
          type="file"
          :accept="acceptString"
          @change="handleNativeFileChange"
        >
        <el-button
          type="primary"
          class="upload-button"
          @click.stop="openFileDialog"
        >
          选择文件
        </el-button>
      </div>

      <!-- 已选择文件 -->
      <div
        v-else-if="file && !uploading && processingStatus === ''"
        class="file-preview"
      >
        <div class="file-info">
          <el-icon
            class="file-icon"
            :size="48"
          >
            <Document />
          </el-icon>
          <div class="file-details">
            <h3>{{ file.name }}</h3>
            <p>{{ formatFileSize(file.size) }}</p>
          </div>
        </div>
        <div class="file-actions">
          <el-button @click="handleRemove">
            移除
          </el-button>
          <el-button
            type="primary"
            @click="startUpload"
          >
            开始上传
          </el-button>
        </div>
      </div>

      <!-- 上传/处理进度 -->
      <div
        v-else
        class="progress-container"
      >
        <div class="progress-icon">
          <el-icon
            v-if="processingStatus === 'uploading'"
            :size="64"
            class="processing-icon"
          >
            <Upload />
          </el-icon>
          <el-icon
            v-else-if="processingStatus === 'processing'"
            :size="64"
            class="processing-icon spin"
          >
            <Loading />
          </el-icon>
          <el-icon
            v-else-if="processingStatus === 'success'"
            :size="64"
            class="success-icon"
          >
            <CircleCheckFilled />
          </el-icon>
          <el-icon
            v-else
            :size="64"
            class="error-icon"
          >
            <CircleCloseFilled />
          </el-icon>
        </div>

        <h3>{{ processingMessage }}</h3>

        <!-- 上传进度 -->
        <div
          v-if="processingStatus === 'uploading'"
          class="progress-section"
        >
          <el-progress
            :percentage="uploadProgress"
            :stroke-width="10"
            :show-text="false"
          />
          <span class="progress-text">{{ uploadProgress }}%</span>
        </div>

        <!-- 处理进度 -->
        <div
          v-if="processingStatus === 'processing'"
          class="progress-section"
        >
          <el-progress
            :percentage="processingProgress"
            :stroke-width="10"
            :show-text="false"
            status="success"
          />
          <span class="progress-text">{{ processingProgress }}%</span>
        </div>

        <!-- 成功后操作 -->
        <div
          v-if="processingStatus === 'success'"
          class="success-actions"
        >
          <el-button
            type="primary"
            size="large"
            @click="goToResume"
          >
            <el-icon class="mr-2">
              <Edit />
            </el-icon>
            查看并校正简历
          </el-button>
          <el-button
            size="large"
            @click="resetUpload"
          >
            上传新简历
          </el-button>
        </div>

        <!-- 失败后操作 -->
        <div
          v-if="processingStatus === 'error'"
          class="error-actions"
        >
          <el-button
            type="primary"
            size="large"
            @click="resetUpload"
          >
            重新上传
          </el-button>
        </div>
      </div>
    </div>

    <!-- 使用提示 -->
    <div class="tips-section card">
      <h3><el-icon><InfoFilled /></el-icon> 上传提示</h3>
      <ul>
        <li>推荐上传 PDF 格式的简历，解析效果最佳</li>
        <li>图片文件请确保文字清晰，避免模糊或倾斜</li>
        <li>上传后会自动进行 OCR 文字识别和结构化解析</li>
        <li>解析完成后可以在校正页面修改识别结果</li>
      </ul>
    </div>
  </div>
</template>

<style lang="scss" scoped>
.resume-upload-view {
  display: flex;
  flex-direction: column;
  gap: var(--space-xl);
  max-width: 800px;
  margin: 0 auto;
}

.page-header {
  display: flex;
  align-items: center;
  gap: var(--space-md);

  h1 {
    font-size: $font-size-2xl;
    font-weight: $font-weight-bold;
    color: var(--color-text);
    margin: 0;
  }
}

.upload-container {
  padding: var(--space-2xl);
}

.upload-dragger {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: var(--space-3xl);
  border: 2px dashed var(--color-border);
  border-radius: $radius-lg;
  cursor: pointer;
  transition: all 0.2s ease;

  &:hover,
  &.drag-active {
    border-color: var(--color-primary);
    background: rgba(37, 99, 235, 0.05);
  }
}

.upload-icon {
  color: var(--color-primary);
  margin-bottom: var(--space-lg);
}

.upload-text {
  text-align: center;
  margin-bottom: var(--space-lg);
}

.upload-hint {
  font-size: $font-size-lg;
  color: var(--color-text);
  margin: 0 0 var(--space-sm);

  em {
    color: var(--color-primary);
    font-style: normal;
  }
}

.upload-tip {
  font-size: $font-size-sm;
  color: var(--color-text-muted);
  margin: 0;
}

.upload-button {
  margin-top: var(--space-md);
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

.file-preview {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--space-xl);
  padding: var(--space-xl);
}

.file-info {
  display: flex;
  align-items: center;
  gap: var(--space-lg);
}

.file-icon {
  color: var(--color-primary);
}

.file-details {
  h3 {
    font-size: $font-size-lg;
    font-weight: $font-weight-semibold;
    color: var(--color-text);
    margin: 0 0 var(--space-xs);
  }

  p {
    font-size: $font-size-sm;
    color: var(--color-text-muted);
    margin: 0;
  }
}

.file-actions {
  display: flex;
  gap: var(--space-md);
}

.progress-container {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: var(--space-3xl);
  text-align: center;

  h3 {
    font-size: $font-size-lg;
    color: var(--color-text);
    margin: var(--space-lg) 0;
  }
}

.progress-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 120px;
  height: 120px;
  border-radius: 50%;
  background: linear-gradient(135deg, rgba(37, 99, 235, 0.1), rgba(59, 130, 246, 0.1));
}

.processing-icon {
  color: var(--color-primary);
}

.success-icon {
  color: var(--color-success);
}

.error-icon {
  color: var(--color-danger);
}

.spin {
  animation: spin 1.5s linear infinite;
}

@keyframes spin {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}

.progress-section {
  width: 100%;
  max-width: 400px;
  margin-top: var(--space-md);
}

.progress-text {
  display: block;
  margin-top: var(--space-sm);
  font-size: $font-size-sm;
  color: var(--color-text-muted);
}

.success-actions,
.error-actions {
  display: flex;
  gap: var(--space-md);
  margin-top: var(--space-xl);
}

.tips-section {
  padding: var(--space-lg);

  h3 {
    display: flex;
    align-items: center;
    gap: var(--space-sm);
    font-size: $font-size-base;
    font-weight: $font-weight-semibold;
    color: var(--color-text);
    margin: 0 0 var(--space-md);

    .el-icon {
      color: var(--color-primary);
    }
  }

  ul {
    margin: 0;
    padding-left: var(--space-xl);
    color: var(--color-text-muted);
    font-size: $font-size-sm;
    line-height: 1.8;
  }
}

.mr-2 {
  margin-right: var(--space-xs);
}
</style>
