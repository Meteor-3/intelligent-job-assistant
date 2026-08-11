<script setup>
/**
 * AI简历生成主视图 - 已弃用，前端无入口
 * 使用SSE实现流式AI对话
 */
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Refresh,
  Loading,
  InfoFilled,
  VideoPause,
  Promotion,
  Download,
  ArrowDown,
  FolderAdd
} from '@element-plus/icons-vue'
import ChatBubble from '@/components/chat/ChatBubble.vue'
import ResumePreview from '@/components/resume/ResumePreview.vue'
import {
  chatWithSSE,
  getPreview,
  exportResume,
  downloadExport,
  saveResume,
  getSessionDetail,
  resetSession,
  STATUS_LABELS,
  STATUS_COLORS
} from '@/api/resumeGenerator.js'

const route = useRoute()
const router = useRouter()

// ========== 状态 ==========
const sessionId = ref(null)
const status = ref('init')
const messages = ref([])
const collectedData = ref({})
const generatedResume = ref(null)
const progress = ref({})
const isLoading = ref(false)
const isStreaming = ref(false)
const currentStreamContent = ref('')
const inputMessage = ref('')
const abortController = ref(null)

// 消息列表容器引用
const messagesContainer = ref(null)

// ========== 计算属性 ==========
const statusLabel = computed(() => STATUS_LABELS[status.value] || '未知状态')
const statusColor = computed(() => STATUS_COLORS[status.value] || '#909399')
const isCompleted = computed(() => status.value === 'completed')
const canExport = computed(() => isCompleted.value || Object.keys(collectedData.value).length > 0)

// ========== 方法 ==========
/**
 * 滚动到底部
 */
function scrollToBottom() {
  nextTick(() => {
    if (messagesContainer.value) {
      messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight
    }
  })
}

/**
 * 发送消息
 */
async function sendMessage() {
  const message = inputMessage.value.trim()
  if (!message || isStreaming.value) return
  
  inputMessage.value = ''
  
  // 添加用户消息
  messages.value.push({
    role: 'user',
    content: message,
    timestamp: new Date().toISOString()
  })
  
  scrollToBottom()
  
  // 准备AI回复占位
  const aiMessageIndex = messages.value.length
  messages.value.push({
    role: 'assistant',
    content: '',
    timestamp: new Date().toISOString()
  })
  
  isStreaming.value = true
  currentStreamContent.value = ''
  
  // 发起SSE请求
  abortController.value = chatWithSSE(
    { message, sessionId: sessionId.value },
    {
      onChunk: (content) => {
        currentStreamContent.value += content
        messages.value[aiMessageIndex].content = currentStreamContent.value
        scrollToBottom()
      },
      onDone: (data) => {
        isStreaming.value = false
        
        // 更新状态
        if (data.session_id) {
          sessionId.value = data.session_id
        }
        if (data.status) {
          status.value = data.status
        }
        if (data.progress) {
          progress.value = data.progress
        }
        
        // 更新预览数据
        fetchPreview()
        
        // 更新URL（首次创建会话）
        if (sessionId.value && route.params.id !== String(sessionId.value)) {
          router.replace({ name: 'ResumeGeneratorSession', params: { id: sessionId.value } })
        }
      },
      onError: (error) => {
        isStreaming.value = false
        ElMessage.error(`对话出错: ${error}`)
        // 移除AI占位消息
        messages.value.pop()
      }
    }
  )
}

/**
 * 停止生成
 */
function stopGeneration() {
  if (abortController.value) {
    abortController.value()
    abortController.value = null
  }
  isStreaming.value = false
}

/**
 * 获取预览数据
 */
async function fetchPreview() {
  if (!sessionId.value) return
  
  try {
    const data = await getPreview(sessionId.value)
    collectedData.value = data.collected_data || {}
    generatedResume.value = data.resume || null
    progress.value = data.progress || {}
  } catch (error) {
    console.error('Failed to fetch preview:', error)
  }
}

/**
 * 加载会话详情
 */
async function loadSession(id) {
  try {
    isLoading.value = true
    const data = await getSessionDetail(id)
    
    sessionId.value = data.id
    status.value = data.status
    messages.value = data.conversation_history || []
    collectedData.value = data.collected_data || {}
    generatedResume.value = data.generated_resume || null
    progress.value = data.progress || {}
    
    scrollToBottom()
  } catch (error) {
    ElMessage.error('加载会话失败')
    console.error(error)
  } finally {
    isLoading.value = false
  }
}

/**
 * 导出简历
 */
async function handleExport(format) {
  if (!sessionId.value) return
  
  try {
    if (format === 'download') {
      downloadExport(sessionId.value, 'markdown')
    } else {
      const result = await exportResume(sessionId.value, format)
      
      // 复制到剪贴板
      await navigator.clipboard.writeText(result.content)
      ElMessage.success(`已复制${result.format.toUpperCase()}格式内容到剪贴板`)
    }
  } catch (error) {
    ElMessage.error('导出失败')
    console.error(error)
  }
}

/**
 * 保存简历
 */
async function handleSave() {
  if (!sessionId.value) return
  
  try {
    const { value: title } = await ElMessageBox.prompt('请输入简历标题', '保存简历', {
      confirmButtonText: '保存',
      cancelButtonText: '取消',
      inputPlaceholder: '例如：我的前端开发简历',
      inputValidator: (value) => {
        if (!value || !value.trim()) {
          return '请输入标题'
        }
        return true
      }
    })
    
    const result = await saveResume(sessionId.value, title)
    ElMessage.success(result.message || '保存成功')
    
    // 跳转到简历管理
    router.push('/resume')
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('保存失败')
      console.error(error)
    }
  }
}

/**
 * 重新开始
 */
async function handleReset() {
  try {
    await ElMessageBox.confirm('确定要重新开始吗？当前对话将被清空。', '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    
    await resetSession(sessionId.value)
    
    // 重置状态
    status.value = 'init'
    messages.value = []
    collectedData.value = {}
    generatedResume.value = null
    progress.value = {}
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('重置失败')
      console.error(error)
    }
  }
}

/**
 * 处理键盘事件
 */
function handleKeydown(event) {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault()
    sendMessage()
  }
}

// ========== 生命周期 ==========
onMounted(() => {
  // 如果有会话ID，加载会话
  const id = route.params.id
  if (id) {
    loadSession(id)
  } else {
    // 显示欢迎消息
    messages.value.push({
      role: 'assistant',
      content: '你好！我是AI简历助手，可以帮你快速生成专业简历。\n\n请告诉我你想申请什么职位？或者直接介绍你的基本情况，我会一步步引导你完善简历内容。',
      timestamp: new Date().toISOString()
    })
  }
})

onUnmounted(() => {
  stopGeneration()
})
</script>

<template>
  <div class="resume-generator">
    <!-- 左侧对话区域 -->
    <div class="chat-section">
      <!-- 顶部状态栏 -->
      <div class="status-bar">
        <div class="status-info">
          <el-tag 
            :style="{ background: statusColor, borderColor: statusColor }"
            effect="dark"
            size="small"
          >
            {{ statusLabel }}
          </el-tag>
          
          <span
            v-if="isStreaming"
            class="streaming-indicator"
          >
            <span class="dot" />
            AI正在输入...
          </span>
        </div>
        
        <div class="action-buttons">
          <el-button 
            v-if="sessionId"
            :icon="Refresh"
            size="small"
            @click="handleReset"
          >
            重新开始
          </el-button>
        </div>
      </div>
      
      <!-- 消息列表 -->
      <div
        ref="messagesContainer"
        class="messages-container"
      >
        <ChatBubble
          v-for="(msg, index) in messages"
          :key="index"
          :role="msg.role"
          :content="msg.content"
          :timestamp="msg.timestamp"
          :is-typing="isStreaming && index === messages.length - 1 && msg.role === 'assistant'"
        />
        
        <!-- 加载状态 -->
        <div
          v-if="isLoading"
          class="loading-indicator"
        >
          <el-icon class="is-loading">
            <Loading />
          </el-icon>
          <span>加载中...</span>
        </div>
      </div>
      
      <!-- 输入区域 -->
      <div class="input-area">
        <div class="input-wrapper">
          <el-input
            v-model="inputMessage"
            type="textarea"
            :rows="3"
            :disabled="isStreaming"
            placeholder="输入消息... (Shift+Enter换行，Enter发送)"
            resize="none"
            @keydown="handleKeydown"
          />
        </div>
        
        <div class="input-actions">
          <div class="tips">
            <el-icon><InfoFilled /></el-icon>
            <span>AI会引导你完善简历内容</span>
          </div>
          
          <div class="buttons">
            <el-button
              v-if="isStreaming"
              type="danger"
              :icon="VideoPause"
              @click="stopGeneration"
            >
              停止
            </el-button>
            <el-button
              v-else
              type="primary"
              :icon="Promotion"
              :disabled="!inputMessage.trim()"
              @click="sendMessage"
            >
              发送
            </el-button>
          </div>
        </div>
      </div>
    </div>
    
    <!-- 右侧预览区域 -->
    <div class="preview-section">
      <ResumePreview
        :collected-data="collectedData"
        :generated-resume="generatedResume"
        :status="status"
        :progress="progress"
      />
      
      <!-- 操作按钮 -->
      <div class="preview-actions">
        <el-dropdown 
          :disabled="!canExport"
          trigger="click"
          @command="handleExport"
        >
          <el-button
            :icon="Download"
            :disabled="!canExport"
          >
            导出简历
            <el-icon class="el-icon--right">
              <ArrowDown />
            </el-icon>
          </el-button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="json">
                JSON格式
              </el-dropdown-item>
              <el-dropdown-item command="markdown">
                Markdown格式
              </el-dropdown-item>
              <el-dropdown-item command="html">
                HTML格式
              </el-dropdown-item>
              <el-dropdown-item
                divided
                command="download"
              >
                下载文件
              </el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
        
        <el-button
          v-if="isCompleted"
          type="primary"
          :icon="FolderAdd"
          @click="handleSave"
        >
          保存到我的简历
        </el-button>
      </div>
    </div>
  </div>
</template>

<style lang="scss" scoped>
.resume-generator {
  display: flex;
  gap: var(--space-lg);
  height: calc(100vh - var(--header-height) - var(--space-lg) * 2);
  min-height: 600px;
  
  @media (max-width: $breakpoint-lg) {
    flex-direction: column;
    height: auto;
    min-height: auto;
  }
}

// ===== 对话区域 =====
.chat-section {
  flex: 1;
  display: flex;
  flex-direction: column;
  background: white;
  border-radius: $radius-lg;
  box-shadow: $shadow-md;
  overflow: hidden;
  
  @media (max-width: $breakpoint-lg) {
    min-height: 500px;
  }
}

.status-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: var(--space-md) var(--space-lg);
  border-bottom: 1px solid var(--color-border);
  background: linear-gradient(135deg, rgba($color-primary, 0.03), rgba($color-secondary, 0.03));
}

.status-info {
  display: flex;
  align-items: center;
  gap: var(--space-md);
}

.streaming-indicator {
  display: flex;
  align-items: center;
  gap: var(--space-xs);
  font-size: $font-size-sm;
  color: var(--color-primary);
  
  .dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--color-primary);
    animation: pulse 1.5s infinite;
  }
}

@keyframes pulse {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.5; transform: scale(0.8); }
}

.messages-container {
  flex: 1;
  overflow-y: auto;
  padding: var(--space-lg);
  background: linear-gradient(180deg, rgba($color-background, 0.5), white);
}

.loading-indicator {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: var(--space-sm);
  padding: var(--space-xl);
  color: var(--color-text-muted);
  
  .el-icon {
    font-size: 20px;
    color: var(--color-primary);
  }
}

.input-area {
  padding: var(--space-md) var(--space-lg);
  border-top: 1px solid var(--color-border);
  background: white;
}

.input-wrapper {
  margin-bottom: var(--space-sm);
  
  :deep(.el-textarea__inner) {
    border-radius: $radius-lg;
    border-color: var(--color-border);
    transition: all $transition-normal;
    
    &:focus {
      border-color: var(--color-primary);
      box-shadow: 0 0 0 3px rgba($color-primary, 0.1);
    }
  }
}

.input-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.tips {
  display: flex;
  align-items: center;
  gap: var(--space-xs);
  font-size: $font-size-xs;
  color: var(--color-text-muted);
  
  .el-icon {
    font-size: 14px;
  }
}

.buttons {
  display: flex;
  gap: var(--space-sm);
}

// ===== 预览区域 =====
.preview-section {
  width: 400px;
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
  
  @media (max-width: $breakpoint-lg) {
    width: 100%;
    min-height: 400px;
  }
  
  @media (max-width: $breakpoint-xl) {
    width: 350px;
  }
}

.preview-actions {
  display: flex;
  gap: var(--space-sm);
  
  .el-button {
    flex: 1;
  }
}
</style>
