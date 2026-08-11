<script setup>
/**
 * SingleCategoryCard.vue - 单分类表现卡片
 *
 * 功能：
 * - 当面试报告仅有 1 个有效分类时，提供正式、有冲击力的视觉展示
 * - 包含综合得分圆环、主分类卡片、核心统计
 */

import { computed } from 'vue'

// ==========================================
// Props 定义
// ==========================================

const props = defineProps({
  /**
   * 综合得分
   */
  totalScore: {
    type: Number,
    required: true
  },

  /**
   * 综合得分等级对象 { label, color }
   */
  totalScoreLevel: {
    type: Object,
    default: null
  },

  /**
   * 分类得分项数组
   * 格式: { name: string, value: number, note?: string }[]
   */
  categoryItems: {
    type: Array,
    default: () => []
  },

  /**
   * 已评分题数
   */
  answerCount: {
    type: Number,
    default: 0
  },

  /**
   * 追问次数
   */
  followUpCount: {
    type: Number,
    default: 0
  },

  /**
   * 底部说明文字
   */
  description: {
    type: String,
    default: ''
  }
})

// ==========================================
// 计算属性
// ==========================================

const roundedTotal = computed(() => Math.round(props.totalScore || 0))

const defaultLevel = computed(() => {
  const score = roundedTotal.value
  if (score >= 85) return { label: '优秀', color: '#10B981' }
  if (score >= 70) return { label: '良好', color: '#2563EB' }
  if (score >= 60) return { label: '及格', color: '#F59E0B' }
  return { label: '待提升', color: '#EF4444' }
})

const level = computed(() => props.totalScoreLevel || defaultLevel.value)

const mainCategory = computed(() => {
  if (props.categoryItems.length === 1) {
    return props.categoryItems[0]
  }
  return null
})

const circumference = 2 * Math.PI * 52
const dashOffset = computed(() => {
  const percent = Math.min(100, Math.max(0, roundedTotal.value)) / 100
  return circumference * (1 - percent)
})

const stats = computed(() => [
  { label: '已评分题数', value: `${props.answerCount}题`, icon: 'questions' },
  { label: '追问次数', value: `${props.followUpCount}次`, icon: 'followups' }
])
</script>

<template>
  <div class="single-category-card">
    <!-- 顶部徽章 -->
    <div class="card-badge">
      <span class="badge-text">真实表现概览</span>
    </div>

    <!-- 主体内容 -->
    <div class="card-body">
      <!-- 左侧：综合得分圆环 -->
      <div class="score-ring-section">
        <div class="score-ring-wrapper">
          <svg
            class="score-ring-svg"
            viewBox="0 0 120 120"
          >
            <!-- 背景圆环 -->
            <circle
              class="ring-track"
              cx="60"
              cy="60"
              r="52"
            />
            <!-- 进度圆环 -->
            <circle
              class="ring-progress"
              cx="60"
              cy="60"
              r="52"
              :stroke="level.color"
              :stroke-dasharray="circumference"
              :stroke-dashoffset="dashOffset"
            />
          </svg>
          <div class="ring-content">
            <span
              class="ring-score"
              :style="{ color: level.color }"
            >
              {{ roundedTotal }}
            </span>
            <span class="ring-label">综合得分</span>
          </div>
        </div>
        <span
          class="level-tag"
          :style="{ backgroundColor: level.color + '18', color: level.color }"
        >
          {{ level.label }}
        </span>
      </div>

      <!-- 右侧：分类与统计 -->
      <div class="details-section">
        <!-- 主分类卡片 -->
        <div
          v-if="mainCategory"
          class="category-pill"
        >
          <div class="pill-header">
            <span class="pill-name">{{ mainCategory.name }}</span>
            <span
              v-if="mainCategory.note"
              class="pill-note"
            >{{ mainCategory.note }}</span>
          </div>
          <div class="pill-score">
            <span
              class="pill-score-value"
              :style="{ color: level.color }"
            >
              {{ mainCategory.value }}
            </span>
            <span class="pill-score-unit">分</span>
          </div>
        </div>

        <!-- 统计网格 -->
        <div class="stats-row">
          <div
            v-for="stat in stats"
            :key="stat.label"
            class="stat-block"
          >
            <div class="stat-icon">
              <svg
                v-if="stat.icon === 'questions'"
                xmlns="http://www.w3.org/2000/svg"
                width="18"
                height="18"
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
                <path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3" />
                <path d="M12 17h.01" />
              </svg>
              <svg
                v-else
                xmlns="http://www.w3.org/2000/svg"
                width="18"
                height="18"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
                stroke-linejoin="round"
              >
                <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
                <path d="M13 8H7" />
                <path d="M17 12H7" />
              </svg>
            </div>
            <div class="stat-info">
              <span class="stat-value">{{ stat.value }}</span>
              <span class="stat-label">{{ stat.label }}</span>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 底部说明 -->
    <p
      v-if="description"
      class="card-footer"
    >
      {{ description }}
    </p>
  </div>
</template>

<style scoped lang="scss">
@use '@/styles/variables.scss' as *;

.single-category-card {
  width: 100%;
  max-width: 560px;
  display: flex;
  flex-direction: column;
  gap: $space-lg;
  padding: $space-xl;
  border-radius: $radius-xl;
  background: linear-gradient(180deg, #F8FAFC 0%, #FFFFFF 100%);
  border: 1px solid rgba($color-primary, 0.08);
  box-shadow: 0 16px 30px rgba(15, 23, 42, 0.06);
  margin: 0 auto;
}

.card-badge {
  display: flex;
  justify-content: center;

  .badge-text {
    display: inline-flex;
    padding: 6px 14px;
    border-radius: $radius-full;
    background: rgba($color-primary, 0.08);
    color: $color-primary;
    font-size: $font-size-xs;
    font-weight: $font-weight-semibold;
    letter-spacing: 0.02em;
  }
}

.card-body {
  display: grid;
  grid-template-columns: 140px 1fr;
  gap: $space-xl;
  align-items: center;

  @media (max-width: 520px) {
    grid-template-columns: 1fr;
    text-align: center;
  }
}

.score-ring-section {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: $space-md;
}

.score-ring-wrapper {
  position: relative;
  width: 120px;
  height: 120px;
}

.score-ring-svg {
  width: 100%;
  height: 100%;
  transform: rotate(-90deg);
}

.ring-track {
  fill: none;
  stroke: rgba($color-text-muted, 0.12);
  stroke-width: 8;
  stroke-linecap: round;
}

.ring-progress {
  fill: none;
  stroke-width: 8;
  stroke-linecap: round;
  transition: stroke-dashoffset 800ms cubic-bezier(0.4, 0, 0.2, 1);
}

.ring-content {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;

  .ring-score {
    font-size: 28px;
    font-weight: $font-weight-bold;
    line-height: 1;
  }

  .ring-label {
    margin-top: 4px;
    font-size: $font-size-xs;
    color: $color-text-muted;
    font-weight: $font-weight-medium;
  }
}

.level-tag {
  display: inline-flex;
  padding: 4px 12px;
  border-radius: $radius-full;
  font-size: $font-size-xs;
  font-weight: $font-weight-semibold;
}

.details-section {
  display: flex;
  flex-direction: column;
  gap: $space-lg;
}

.category-pill {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: $space-md $space-lg;
  background: $color-white;
  border: 1px solid rgba($color-primary, 0.1);
  border-radius: $radius-lg;
  box-shadow: $shadow-sm;

  .pill-header {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }

  .pill-name {
    font-size: $font-size-sm;
    font-weight: $font-weight-semibold;
    color: $color-text;
  }

  .pill-note {
    font-size: 11px;
    color: $color-text-muted;
    background: rgba($color-text-muted, 0.1);
    padding: 2px 8px;
    border-radius: $radius-full;
    width: fit-content;
  }

  .pill-score {
    display: flex;
    align-items: baseline;
    gap: 2px;
  }

  .pill-score-value {
    font-size: $font-size-2xl;
    font-weight: $font-weight-bold;
    line-height: 1;
  }

  .pill-score-unit {
    font-size: $font-size-sm;
    color: $color-text-muted;
    font-weight: $font-weight-medium;
  }
}

.stats-row {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: $space-md;
}

.stat-block {
  display: flex;
  align-items: center;
  gap: $space-md;
  padding: $space-md;
  background: $color-white;
  border-radius: $radius-lg;
  border: 1px solid rgba($color-border, 0.6);

  .stat-icon {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 36px;
    height: 36px;
    border-radius: $radius-md;
    background: rgba($color-primary, 0.08);
    color: $color-primary;
    flex-shrink: 0;
  }

  .stat-info {
    display: flex;
    flex-direction: column;
    gap: 2px;
  }

  .stat-value {
    font-size: $font-size-lg;
    font-weight: $font-weight-bold;
    color: $color-text;
    line-height: 1.2;
  }

  .stat-label {
    font-size: $font-size-xs;
    color: $color-text-muted;
    font-weight: $font-weight-medium;
  }
}

.card-footer {
  margin: 0;
  padding-top: $space-md;
  border-top: 1px solid rgba($color-border, 0.5);
  color: $color-text-muted;
  font-size: $font-size-sm;
  line-height: 1.7;
  text-align: center;
}
</style>
