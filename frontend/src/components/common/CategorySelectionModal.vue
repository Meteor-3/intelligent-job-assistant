<script setup>
/**
 * CategorySelectionModal.vue
 * 
 * 岗位选择弹窗组件
 * - 仅在用户触发关键动作时显示（JD匹配、创建面试）
 * - 关闭弹窗允许继续浏览，但阻止关键动作直到选择完成
 * - 在 ProfileView 提供修改入口
 */
import { ref, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { BriefcaseIcon, CurrencyDollarIcon, PresentationChartLineIcon } from '@heroicons/vue/24/outline'
import { updateUserCategory } from '@/api/auth'

const props = defineProps({
  visible: {
    type: Boolean,
    default: false
  },
  currentCategory: {
    type: String,
    default: null
  }
})

const emit = defineEmits(['update:visible', 'category-selected', 'close'])

const loading = ref(false)
const selectedCategory = ref(props.currentCategory)

// 岗位选项配置
const categoryOptions = [
  {
    id: 'technology',
    name: '技术开发',
    description: '软件工程、前端开发、后端开发、移动开发等技术岗位',
    icon: BriefcaseIcon,
    color: '#2563EB'
  },
  {
    id: 'finance',
    name: '财务会计',
    description: '财务分析、会计核算、税务筹划、审计等财务岗位',
    icon: CurrencyDollarIcon,
    color: '#10B981'
  },
  {
    id: 'sales',
    name: '市场销售',
    description: '市场营销、销售管理、商务拓展、品牌运营等岗位',
    icon: PresentationChartLineIcon,
    color: '#F97316'
  }
]

const hasSelection = computed(() => selectedCategory.value !== null)

function handleClose() {
  emit('close')
  emit('update:visible', false)
}

function selectCategory(categoryId) {
  selectedCategory.value = categoryId
}

async function handleConfirm() {
  if (!selectedCategory.value) {
    ElMessage.warning('请选择一个职业方向')
    return
  }

  loading.value = true
  try {
    await updateUserCategory(selectedCategory.value)
    ElMessage.success('职业方向设置成功')
    emit('category-selected', selectedCategory.value)
    emit('update:visible', false)
  } catch (error) {
    console.error('Failed to update category:', error)
    ElMessage.error('设置失败，请重试')
  } finally {
    loading.value = false
  }
}

// 重置选择状态（用于外部调用）
function reset() {
  selectedCategory.value = props.currentCategory
}

defineExpose({ reset })
</script>

<template>
  <el-dialog
    :model-value="visible"
    :close-on-click-modal="false"
    :close-on-press-escape="true"
    :show-close="true"
    width="560px"
    class="category-selection-modal"
    @update:model-value="$emit('update:visible', $event)"
    @close="handleClose"
  >
    <template #header>
      <div class="modal-header">
        <h2>选择职业方向</h2>
        <p class="modal-subtitle">
          请选择您的目标职业方向，我们将为您提供个性化的服务
        </p>
      </div>
    </template>

    <div class="category-options">
      <button
        v-for="option in categoryOptions"
        :key="option.id"
        class="category-option"
        :class="{ selected: selectedCategory === option.id }"
        type="button"
        @click="selectCategory(option.id)"
      >
        <div
          class="option-icon"
          :style="{ backgroundColor: `${option.color}15`, color: option.color }"
        >
          <component :is="option.icon" />
        </div>
        <div class="option-content">
          <h3>{{ option.name }}</h3>
          <p>{{ option.description }}</p>
        </div>
        <div
          v-if="selectedCategory === option.id"
          class="option-check"
          :style="{ backgroundColor: option.color }"
        >
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="3"
          >
            <path d="M5 13l4 4L19 7" />
          </svg>
        </div>
      </button>
    </div>

    <template #footer>
      <div class="modal-footer">
        <el-button @click="handleClose">
          稍后再说
        </el-button>
        <el-button
          type="primary"
          :disabled="!hasSelection"
          :loading="loading"
          @click="handleConfirm"
        >
          确认选择
        </el-button>
      </div>
    </template>
  </el-dialog>
</template>

<style lang="scss" scoped>
.category-selection-modal {
  :deep(.el-dialog__header) {
    padding: var(--space-xl) var(--space-xl) var(--space-md);
    margin: 0;
    border-bottom: 1px solid var(--color-border);
  }

  :deep(.el-dialog__body) {
    padding: var(--space-xl);
  }

  :deep(.el-dialog__footer) {
    padding: var(--space-md) var(--space-xl) var(--space-xl);
    border-top: 1px solid var(--color-border);
  }
}

.modal-header {
  h2 {
    font-size: $font-size-xl;
    font-weight: $font-weight-bold;
    color: var(--color-text);
    margin: 0 0 var(--space-xs);
  }

  .modal-subtitle {
    font-size: $font-size-sm;
    color: var(--color-text-muted);
    margin: 0;
  }
}

.category-options {
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
}

.category-option {
  display: flex;
  align-items: center;
  gap: var(--space-md);
  padding: var(--space-lg);
  background: rgba(255, 255, 255, 0.72);
  border: 2px solid var(--color-border);
  border-radius: $radius-lg;
  cursor: pointer;
  transition: all $transition-normal;
  text-align: left;
  width: 100%;

  &:hover {
    border-color: var(--color-primary);
    background: rgba(37, 99, 235, 0.04);
    transform: translateY(-2px);
    box-shadow: $shadow-md;
  }

  &.selected {
    border-color: var(--color-primary);
    background: rgba(37, 99, 235, 0.08);

    .option-content h3 {
      color: var(--color-primary);
    }
  }
}

.option-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 48px;
  height: 48px;
  border-radius: $radius-lg;
  flex-shrink: 0;

  svg {
    width: 24px;
    height: 24px;
  }
}

.option-content {
  flex: 1;
  min-width: 0;

  h3 {
    font-size: $font-size-base;
    font-weight: $font-weight-semibold;
    color: var(--color-text);
    margin: 0 0 var(--space-xs);
    transition: color $transition-fast;
  }

  p {
    font-size: $font-size-sm;
    color: var(--color-text-muted);
    margin: 0;
    line-height: $line-height-normal;
  }
}

.option-check {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  border-radius: $radius-full;
  flex-shrink: 0;

  svg {
    width: 14px;
    height: 14px;
    color: white;
  }
}

.modal-footer {
  display: flex;
  justify-content: flex-end;
  gap: var(--space-sm);
}
</style>
