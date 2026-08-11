<script setup>
/**
 * 聊天消息气泡组件
 * 支持 user 和 assistant 两种角色
 */
import { computed } from 'vue'
import { User, Cpu } from '@element-plus/icons-vue'
import { formatShanghaiTime } from '@/utils/datetime'

const props = defineProps({
  // 消息角色: 'user' | 'assistant'
  role: {
    type: String,
    required: true,
    validator: (value) => ['user', 'assistant'].includes(value)
  },
  // 消息内容
  content: {
    type: String,
    default: ''
  },
  // 是否正在输入（打字机效果）
  isTyping: {
    type: Boolean,
    default: false
  },
  // 时间戳
  timestamp: {
    type: String,
    default: ''
  }
})

// 是否是用户消息
const isUser = computed(() => props.role === 'user')

// 格式化时间
const formattedTime = computed(() => {
  if (!props.timestamp) return ''
  return formatShanghaiTime(props.timestamp)
})
</script>

<template>
  <div 
    class="chat-bubble" 
    :class="[role, { typing: isTyping }]"
  >
    <!-- 头像 -->
    <div class="avatar">
      <el-avatar 
        v-if="isUser"
        :size="36"
        class="user-avatar"
      >
        <el-icon><User /></el-icon>
      </el-avatar>
      <el-avatar 
        v-else
        :size="36"
        class="ai-avatar"
      >
        <el-icon><Cpu /></el-icon>
      </el-avatar>
    </div>
    
    <!-- 消息内容 -->
    <div class="message-wrapper">
      <div class="message-content">
        <!-- 角色标签 -->
        <span class="role-label">
          {{ isUser ? '我' : 'AI助手' }}
        </span>
        
        <!-- 消息文本 -->
        <div class="message-text">
          {{ content }}
          
          <!-- 打字机光标 -->
          <span
            v-if="isTyping"
            class="typing-cursor"
          >|</span>
        </div>
        
        <!-- 时间戳 -->
        <span
          v-if="formattedTime"
          class="timestamp"
        >
          {{ formattedTime }}
        </span>
      </div>
    </div>
  </div>
</template>

<style lang="scss" scoped>
.chat-bubble {
  display: flex;
  gap: var(--space-md);
  margin-bottom: var(--space-lg);
  animation: fadeIn 0.3s ease;
  
  &.user {
    flex-direction: row-reverse;
    
    .message-content {
      background: linear-gradient(135deg, var(--color-primary), var(--color-secondary));
      color: white;
      border-radius: $radius-lg $radius-sm $radius-lg $radius-lg;
    }
    
    .role-label {
      color: rgba(255, 255, 255, 0.9);
    }
    
    .timestamp {
      color: rgba(255, 255, 255, 0.7);
    }
  }
  
  &.assistant {
    .message-content {
      background: white;
      border: 1px solid var(--color-border);
      border-radius: $radius-sm $radius-lg $radius-lg $radius-lg;
    }
  }
  
  &.typing {
    .message-content {
      background: white;
      border: 1px solid var(--color-primary);
      box-shadow: 0 0 0 3px rgba($color-primary, 0.1);
    }
  }
}

.avatar {
  flex-shrink: 0;
}

.user-avatar {
  background: var(--color-primary);
}

.ai-avatar {
  background: linear-gradient(135deg, #10B981, #059669);
}

.message-wrapper {
  max-width: 70%;
  min-width: 100px;
  
  @media (max-width: $breakpoint-sm) {
    max-width: 85%;
  }
}

.message-content {
  padding: var(--space-md);
  box-shadow: $shadow-sm;
  position: relative;
}

.role-label {
  display: block;
  font-size: $font-size-xs;
  font-weight: $font-weight-medium;
  margin-bottom: var(--space-xs);
}

.message-text {
  font-size: $font-size-base;
  line-height: $line-height-relaxed;
  white-space: pre-wrap;
  word-break: break-word;
}

.typing-cursor {
  display: inline-block;
  animation: blink 1s infinite;
  color: var(--color-primary);
  font-weight: bold;
  margin-left: 2px;
}

.timestamp {
  display: block;
  font-size: $font-size-xs;
  color: var(--color-text-muted);
  margin-top: var(--space-xs);
  text-align: right;
}

@keyframes fadeIn {
  from {
    opacity: 0;
    transform: translateY(10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes blink {
  0%, 100% { opacity: 1; }
  50% { opacity: 0; }
}
</style>
