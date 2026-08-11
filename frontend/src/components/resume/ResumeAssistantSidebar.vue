<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  CircleCheck,
  CircleClose,
  ArrowRight,
  ArrowLeft,
  MagicStick,
  Aim,
  Warning,
  RefreshRight,
  CopyDocument,
  Check,
  ArrowDown,
  ArrowUp
} from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { computeCompletion, getPendingItems } from '@/composables/useResumeAssistant'

const props = defineProps({
  form: {
    type: Object,
    required: true
  },
  mode: {
    type: String,
    default: 'idle'
  },
  canUseAi: {
    type: Boolean,
    default: false
  },
  resumeStatus: {
    type: String,
    default: ''
  },
  aiLoading: {
    type: Boolean,
    default: false
  },
  aiResult: {
    type: Object,
    default: null
  },
  aiError: {
    type: String,
    default: null
  },
  showDirtyTip: {
    type: Boolean,
    default: false
  },
  // Mobile collapsible state (controlled by parent)
  mobileCollapsed: {
    type: Boolean,
    default: true
  },
  targetedContext: {
    type: Object,
    default: null
  }
})

const emit = defineEmits(['navigate', 'ai-action', 'run-health-check', 'run-targeted-optimize', 'toggle-mobile'])

const router = useRouter()

const completionData = computed(() => computeCompletion(props.form))
const pendingItems = computed(() => getPendingItems(props.form))

const totalCompletion = computed(() => Math.round(completionData.value.total))

// Button disable logic: completion <10% OR status not ready
const isCompletionTooLow = computed(() => totalCompletion.value < 10)
const isStatusNotReady = computed(() => props.resumeStatus !== 'ready')
const isAiButtonDisabled = computed(() => {
  if (!props.canUseAi) return true
  return isCompletionTooLow.value || isStatusNotReady.value
})

const aiButtonDisabledTip = computed(() => {
  if (isCompletionTooLow.value) return '简历内容过少，请先填写基本信息'
  if (isStatusNotReady.value) return '请先保存简历再进行诊断'
  return ''
})

const sidebarTitle = computed(() => {
  if (props.mode === 'targeted') return '岗位定向优化'
  return '简历填写助手'
})

const aiActionLabel = computed(() => {
  if (props.mode === 'targeted') return '开始定向优化'
  if (props.mode === 'general') return '开始诊断'
  return ''
})

const moduleNavList = [
  { key: 'basic', label: '基本信息' },
  { key: 'target', label: '求职意向' },
  { key: 'advantage', label: '个人优势' },
  { key: 'education', label: '教育背景' },
  { key: 'work', label: '工作/实习经历' },
  { key: 'projects', label: '项目经历' },
  { key: 'skills', label: '专业技能' },
  { key: 'extra', label: '证书与语言' }
]

function handleNavigate(moduleName) {
  emit('navigate', moduleName)
}

function handleAiAction() {
  if (props.mode === 'general') {
    emit('run-health-check')
  } else if (props.mode === 'targeted') {
    emit('run-targeted-optimize')
  } else {
    emit('ai-action', props.mode)
  }
}

function handleRetryAi() {
  if (props.mode === 'targeted') {
    emit('run-targeted-optimize')
  } else {
    emit('run-health-check')
  }
}

function handleMobileToggle() {
  emit('toggle-mobile')
}

// Issue type label mapping
const issueTypeMap = {
  empty_field: '字段缺失',
  vague_expression: '表达空泛',
  missing_module: '模块缺失',
  missing_result: '缺少结果',
  skill_structure: '技能结构'
}

function getIssueTypeLabel(type) {
  return issueTypeMap[type] || type
}

function getIssueTypeTag(type) {
  const typeMap = {
    empty_field: 'danger',
    vague_expression: 'warning',
    missing_module: 'info',
    missing_result: 'warning',
    skill_structure: 'info'
  }
  return typeMap[type] || 'info'
}

function getScoreBadgeClass(score) {
  if (score >= 80) return 'badge-success'
  if (score >= 60) return 'badge-warning'
  return 'badge-danger'
}

function getScoreBadgeColor(score) {
  if (score >= 80) return '#10B981'
  if (score >= 60) return '#F97316'
  return '#EF4444'
}

// Copy state: track which issues have been copied (key: "moduleName-issueIndex")
const copiedIssues = ref(new Set())

async function handleCopyIssue(moduleName, issueIndex, message) {
  const key = `${moduleName}-${issueIndex}`
  try {
    await navigator.clipboard.writeText(message)
    copiedIssues.value.add(key)
    ElMessage.success('已复制到剪贴板')
    setTimeout(() => {
      copiedIssues.value.delete(key)
    }, 2000)
  } catch (err) {
    console.error('复制失败:', err)
    ElMessage.error('复制失败，请手动选择文字')
  }
}

function isIssueCopied(moduleName, issueIndex) {
  return copiedIssues.value.has(`${moduleName}-${issueIndex}`)
}

function buildSuggestionCopyText(sug) {
  const parts = []
  if (sug.original) parts.push(`原文：${sug.original}`)
  parts.push(`建议：${sug.suggestion}`)
  if (sug.reason) parts.push(`原因：${sug.reason}`)
  return parts.join('\n')
}
</script>

<template>
  <div class="resume-assistant-sidebar layout-sidebar">
    <!-- Mobile toggle header (visible only on mobile via CSS) -->
    <button
      class="mobile-toggle-header"
      @click="handleMobileToggle"
    >
      <span class="mobile-toggle-title">
        <el-icon :size="18"><MagicStick /></el-icon>
        简历助手
      </span>
      <el-icon
        :size="16"
        class="mobile-toggle-arrow"
      >
        <ArrowDown v-if="mobileCollapsed" />
        <ArrowUp v-else />
      </el-icon>
    </button>

    <!-- Collapsible content area -->
    <div
      v-show="!mobileCollapsed"
      class="sidebar-content-wrapper"
    >
      <div class="sidebar-header">
        <h3 class="sidebar-title">
          {{ sidebarTitle }}
        </h3>
        <el-tag
          v-if="mode === 'idle' && resumeStatus"
          size="small"
          :type="resumeStatus === 'ready' ? 'success' : 'info'"
        >
          {{ resumeStatus === 'ready' ? '已保存' : '未保存' }}
        </el-tag>
      </div>

      <!-- 返回匹配结果链接（仅定向模式） -->
      <Transition
        name="fade-mode"
        mode="out-in"
      >
        <div
          v-if="mode === 'targeted' && targetedContext"
          key="back-link"
          class="sidebar-section back-link-section"
        >
          <a
            class="back-to-match-link"
            :href="`/jobs/${targetedContext.jobId}/match?matchId=${targetedContext.matchId}`"
            @click.prevent="router.push(`/jobs/${targetedContext.jobId}/match?matchId=${targetedContext.matchId}`)"
          >
            <el-icon :size="14"><ArrowLeft /></el-icon>
            <span>返回匹配结果</span>
          </a>
        </div>
      </Transition>

      <div class="sidebar-section completion-section">
        <div class="section-header">
          <span class="section-title">完成度</span>
          <span class="completion-value">{{ totalCompletion }}%</span>
        </div>
        <el-progress
          :percentage="totalCompletion"
          :show-text="false"
          :stroke-width="10"
          :color="totalCompletion >= 80 ? '#10B981' : totalCompletion >= 50 ? '#F97316' : '#EF4444'"
        />
        <div class="module-status-list">
          <div
            v-for="mod in moduleNavList"
            :key="mod.key"
            class="module-status-item"
          >
            <el-icon
              :size="14"
              :class="completionData.modules[mod.key]?.completed ? 'status-completed' : 'status-pending'"
            >
              <CircleCheck v-if="completionData.modules[mod.key]?.completed" />
              <CircleClose v-else />
            </el-icon>
            <span class="module-label">{{ mod.label }}</span>
          </div>
        </div>
      </div>

      <div
        v-if="pendingItems.length > 0"
        class="sidebar-section pending-section"
      >
        <div class="section-header">
          <span class="section-title">待完善</span>
          <span class="pending-count">{{ pendingItems.length }} 项</span>
        </div>
        <div class="pending-list">
          <div
            v-for="item in pendingItems"
            :key="item.module"
            class="pending-item"
          >
            <div class="pending-item-label">
              {{ item.label }}
            </div>
            <div class="pending-item-fields">
              缺少：{{ item.missing.join('、') }}
            </div>
          </div>
        </div>
      </div>

      <div class="sidebar-section nav-section">
        <div class="section-header">
          <span class="section-title">快速导航</span>
        </div>
        <div class="nav-list">
          <button
            v-for="mod in moduleNavList"
            :key="mod.key"
            class="nav-button"
            @click="handleNavigate(mod.key)"
          >
            <span>{{ mod.label }}</span>
            <el-icon :size="14">
              <ArrowRight />
            </el-icon>
          </button>
        </div>
      </div>

      <!-- 岗位定向信息（仅 targeted 模式） -->
      <Transition
        name="fade-mode"
        mode="out-in"
      >
        <div
          v-if="mode === 'targeted' && targetedContext"
          key="targeted-info"
          class="sidebar-section targeted-info-section"
        >
          <div class="section-header">
            <span class="section-title">岗位信息</span>
          </div>
          <div class="targeted-job-card">
            <div class="targeted-job-header">
              <div class="targeted-job-title">
                {{ targetedContext.job?.title || '未知岗位' }}
              </div>
              <div
                v-if="targetedContext.match?.matchScore !== undefined"
                class="targeted-match-badge"
              >
                <span class="match-badge-label">匹配度</span>
                <span
                  class="match-badge-value"
                  :class="getScoreBadgeClass(targetedContext.match.matchScore)"
                >
                  {{ targetedContext.match.matchScore }}
                </span>
              </div>
            </div>
            <div
              v-if="targetedContext.job?.company"
              class="targeted-job-company"
            >
              <el-icon
                :size="14"
                class="company-icon"
              >
                <Aim />
              </el-icon>
              {{ targetedContext.job.company }}
            </div>
          </div>

          <!-- 匹配短板 -->
          <div
            v-if="targetedContext.match?.missingRequiredSkills?.length || targetedContext.match?.missingPreferredSkills?.length"
            class="targeted-weaknesses"
          >
            <div class="subsection-title">
              匹配短板
            </div>
            <div class="weakness-list">
              <div
                v-for="(skill, idx) in (targetedContext.match.missingRequiredSkills || [])"
                :key="'req-' + idx"
                class="weakness-card"
              >
                <div class="weakness-card-header">
                  <el-tag
                    size="small"
                    type="danger"
                    effect="plain"
                    class="weakness-type-tag"
                  >
                    必需
                  </el-tag>
                  <span class="weakness-skill">{{ skill }}</span>
                </div>
                <p class="weakness-hint">
                  岗位要求此技能但简历中未体现，请确认是否掌握
                </p>
              </div>
              <div
                v-for="(skill, idx) in (targetedContext.match.missingPreferredSkills || [])"
                :key="'pref-' + idx"
                class="weakness-card"
              >
                <div class="weakness-card-header">
                  <el-tag
                    size="small"
                    type="warning"
                    effect="plain"
                    class="weakness-type-tag"
                  >
                    优选
                  </el-tag>
                  <span class="weakness-skill">{{ skill }}</span>
                </div>
                <p class="weakness-hint">
                  岗位优先考虑此技能，如有相关经验建议补充
                </p>
              </div>
            </div>
          </div>

          <!-- 推荐优化模块（来自 AI 结果） -->
          <div
            v-if="aiResult?.recommendedModules?.length"
            class="targeted-recommended-modules"
          >
            <div class="subsection-title">
              推荐优化模块
            </div>
            <div class="recommended-module-list">
              <button
                v-for="modKey in aiResult.recommendedModules"
                :key="modKey"
                class="recommended-module-btn"
                @click="handleNavigate(modKey)"
              >
                <span>{{ moduleNavList.find(m => m.key === modKey)?.label || modKey }}</span>
                <el-icon :size="12">
                  <ArrowRight />
                </el-icon>
              </button>
            </div>
          </div>
        </div>
      </Transition>

      <div class="sidebar-section ai-section">
        <div class="section-header">
          <span class="section-title">AI 助手</span>
        </div>

        <!-- 脏数据提示条 -->
        <div
          v-if="showDirtyTip"
          class="dirty-tip-bar"
        >
          <el-icon
            :size="16"
            class="dirty-tip-icon"
          >
            <Warning />
          </el-icon>
          <span class="dirty-tip-text">简历已修改，建议重新诊断</span>
          <el-button
            size="small"
            type="primary"
            link
            @click="emit('run-health-check')"
          >
            重新诊断
          </el-button>
        </div>

        <!-- 加载态：骨架屏 -->
        <div
          v-if="aiLoading"
          class="ai-loading-skeleton"
        >
          <el-skeleton
            animated
            :rows="3"
          />
          <el-skeleton
            animated
            :rows="2"
            style="margin-top: 12px"
          />
          <el-skeleton
            animated
            :rows="3"
            style="margin-top: 12px"
          />
          <el-skeleton
            animated
            :rows="2"
            style="margin-top: 12px"
          />
        </div>

        <!-- 错误状态 -->
        <div
          v-else-if="aiError"
          class="ai-error-state"
        >
          <el-icon
            :size="32"
            class="ai-error-icon"
          >
            <CircleClose />
          </el-icon>
          <p class="ai-error-text">
            {{ aiError }}
          </p>
          <el-button
            type="primary"
            size="small"
            @click="handleRetryAi"
          >
            <el-icon class="mr-2">
              <RefreshRight />
            </el-icon>
            {{ mode === 'targeted' ? '重新优化' : '重新诊断' }}
          </el-button>
        </div>

        <!-- 诊断结果 / 定向优化结果 -->
        <div
          v-else-if="aiResult"
          class="ai-result-section"
        >
          <!-- 通用诊断结果 -->
          <template v-if="mode !== 'targeted'">
            <!-- 总体分数 -->
            <div class="overall-score-card">
              <span class="overall-score-label">总体评分</span>
              <span
                class="overall-score-value"
                :style="{ color: getScoreBadgeColor(aiResult.overallScore ?? aiResult.overall_score) }"
              >
                {{ aiResult.overallScore ?? aiResult.overall_score }}
              </span>
              <span class="overall-score-unit">/ 100</span>
            </div>

            <!-- 模块卡片列表 -->
            <div class="module-cards-list">
              <div
                v-for="mod in aiResult.modules"
                :key="mod.name"
                class="module-card"
              >
                <div class="module-card-header">
                  <span class="module-card-name">{{ mod.label }}</span>
                  <span
                    class="module-score-badge"
                    :class="getScoreBadgeClass(mod.score)"
                  >
                    {{ mod.score }}
                  </span>
                </div>
                <div
                  v-if="mod.issues && mod.issues.length > 0"
                  class="module-issues-list"
                >
                  <div
                    v-for="(issue, idx) in mod.issues"
                    :key="idx"
                    class="issue-item"
                  >
                    <el-tag
                      :type="getIssueTypeTag(issue.type)"
                      size="small"
                      effect="plain"
                      class="issue-type-tag"
                    >
                      {{ getIssueTypeLabel(issue.type) }}
                    </el-tag>
                    <span class="issue-message">{{ issue.message }}</span>
                    <el-button
                      class="issue-copy-btn"
                      size="small"
                      link
                      :title="isIssueCopied(mod.name, idx) ? '已复制' : '复制建议'"
                      @click="handleCopyIssue(mod.name, idx, issue.message)"
                    >
                      <el-icon :size="14">
                        <Check v-if="isIssueCopied(mod.name, idx)" />
                        <CopyDocument v-else />
                      </el-icon>
                    </el-button>
                  </div>
                </div>
                <div
                  v-else
                  class="module-no-issues"
                >
                  <el-icon
                    :size="14"
                    class="no-issues-icon"
                  >
                    <CircleCheck />
                  </el-icon>
                  <span>暂无问题</span>
                </div>
              </div>
            </div>
          </template>

          <!-- 定向优化结果 -->
          <template v-else>
            <!-- 定向优化：短板 -->
            <div
              v-if="aiResult.weaknesses?.length"
              class="targeted-result-group"
            >
              <div class="targeted-result-title">
                匹配短板
              </div>
              <div class="targeted-weakness-cards">
                <div
                  v-for="(w, idx) in aiResult.weaknesses"
                  :key="'w-' + idx"
                  class="targeted-weakness-card"
                >
                  <div class="targeted-weakness-card-header">
                    <el-tag
                      size="small"
                      :type="w.type === 'missing_skill' ? 'danger' : 'warning'"
                    >
                      {{ w.type === 'missing_skill' ? '缺失技能' : w.type }}
                    </el-tag>
                    <span class="weakness-skill-name">{{ w.skill }}</span>
                  </div>
                  <div class="targeted-weakness-card-body">
                    <p class="weakness-suggestion">
                      {{ w.suggestion }}
                    </p>
                    <el-button
                      class="weakness-copy-btn"
                      size="small"
                      link
                      :title="isIssueCopied('weakness', idx) ? '已复制' : '复制建议'"
                      @click="handleCopyIssue('weakness', idx, w.suggestion)"
                    >
                      <el-icon :size="14">
                        <Check v-if="isIssueCopied('weakness', idx)" />
                        <CopyDocument v-else />
                      </el-icon>
                    </el-button>
                  </div>
                </div>
              </div>
            </div>

            <!-- 定向优化：模块建议 -->
            <div
              v-if="aiResult.moduleSuggestions?.length"
              class="targeted-result-group"
            >
              <div class="targeted-result-title">
                模块优化建议
              </div>
              <div class="targeted-module-suggestions">
                <div
                  v-for="(mod, mIdx) in aiResult.moduleSuggestions"
                  :key="'mod-' + mIdx"
                  class="targeted-module-suggestion-card"
                >
                  <div class="tmod-header">
                    <span class="tmod-label">{{ mod.label || moduleNavList.find(m => m.key === mod.module)?.label || mod.module }}</span>
                    <el-button
                      size="small"
                      link
                      @click="handleNavigate(mod.module)"
                    >
                      去编辑
                    </el-button>
                  </div>
                  <div
                    v-for="(sug, sidx) in mod.suggestions"
                    :key="'sug-' + sidx"
                    class="tmod-suggestion-item"
                  >
                    <div class="tmod-suggestion-header">
                      <el-tag
                        size="small"
                        effect="plain"
                        :type="sug.type === 'reorganize' ? 'primary' : sug.type === 'reorder' ? 'warning' : 'info'"
                      >
                        {{ sug.type === 'reorganize' ? '重组建议' : sug.type === 'reorder' ? '排序建议' : sug.type }}
                      </el-tag>
                      <el-button
                        class="tmod-copy-btn"
                        size="small"
                        link
                        :title="isIssueCopied('mod-' + mIdx + '-' + sidx) ? '已复制' : '复制建议'"
                        @click="handleCopyIssue('mod-' + mIdx + '-' + sidx, 0, buildSuggestionCopyText(sug))"
                      >
                        <el-icon :size="14">
                          <Check v-if="isIssueCopied('mod-' + mIdx + '-' + sidx)" />
                          <CopyDocument v-else />
                        </el-icon>
                      </el-button>
                    </div>
                    <div
                      v-if="sug.original"
                      class="tmod-original"
                    >
                      <span class="tmod-original-label">原文</span>
                      <span class="tmod-original-text">{{ sug.original }}</span>
                    </div>
                    <div class="tmod-suggestion-text">
                      {{ sug.suggestion }}
                    </div>
                    <p
                      v-if="sug.reason"
                      class="tmod-suggestion-reason"
                    >
                      {{ sug.reason }}
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </template>
        </div>

        <!-- 空闲/就绪占位 -->
        <div
          v-else-if="mode === 'idle'"
          class="ai-idle-placeholder"
        >
          <el-icon
            :size="24"
            class="ai-idle-icon"
          >
            <MagicStick />
          </el-icon>
          <p>保存简历后可使用 AI 诊断</p>
        </div>
        <div
          v-else
          class="ai-ready-placeholder"
        >
          <el-icon
            :size="24"
            class="ai-ready-icon"
          >
            <Aim />
          </el-icon>
          <p>点击下方按钮开始 {{ mode === 'targeted' ? '定向优化' : '简历诊断' }}</p>
        </div>
      </div>

      <div
        v-if="mode !== 'idle'"
        class="sidebar-footer"
      >
        <el-button
          v-if="canUseAi"
          type="primary"
          class="ai-action-button"
          :loading="aiLoading"
          :disabled="isAiButtonDisabled"
          @click="handleAiAction"
        >
          <el-icon class="mr-2">
            <MagicStick />
          </el-icon>
          {{ aiActionLabel }}
        </el-button>
        <div
          v-if="canUseAi && isAiButtonDisabled"
          class="ai-disabled-tip"
        >
          {{ aiButtonDisabledTip }}
        </div>
        <div
          v-else-if="!canUseAi"
          class="ai-disabled-tip"
        >
          保存简历后可使用 AI 诊断
        </div>
      </div>
    </div><!-- .sidebar-content-wrapper -->

    <!-- Mobile floating toggle button (visible only when collapsed on mobile) -->
    <button
      v-show="mobileCollapsed"
      class="mobile-fab-toggle"
      @click="handleMobileToggle"
    >
      <el-icon :size="20">
        <MagicStick />
      </el-icon>
      <span>助手</span>
    </button>
  </div>
</template>

<style lang="scss" scoped>
.resume-assistant-sidebar {
  width: 320px;
  min-width: 320px;
  display: flex;
  flex-direction: column;
  gap: $space-lg;
  padding: $space-lg;
  background: $color-white;
  border-radius: $radius-lg;
  box-shadow: $shadow-md;
  overflow-y: auto;

  @media (max-width: $breakpoint-md) {
    width: 100%;
    min-width: auto;
    position: relative;
    padding: 0;
    gap: 0;
    border-radius: $radius-lg;
    overflow: visible;
  }
}

// Mobile toggle header (visible only on mobile)
.mobile-toggle-header {
  display: none;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  padding: $space-md $space-lg;
  background: $color-white;
  border: 1px solid $color-border;
  border-radius: $radius-lg;
  cursor: pointer;
  transition: all $transition-fast;

  @media (max-width: $breakpoint-md) {
    display: flex;
  }

  &:hover {
    border-color: $color-primary;
    box-shadow: $shadow-sm;
  }
}

.mobile-toggle-title {
  display: flex;
  align-items: center;
  gap: $space-xs;
  font-size: $font-size-base;
  font-weight: $font-weight-semibold;
  color: $color-text;
  background: none;
  border: none;
  cursor: pointer;
}

.mobile-toggle-arrow {
  color: $color-text-muted;
  transition: transform $transition-fast;
}

// Sidebar content wrapper (collapsible on mobile)
.sidebar-content-wrapper {
  display: flex;
  flex-direction: column;
  gap: $space-lg;
  padding: $space-lg;

  // Desktop: always visible regardless of mobileCollapsed state
  @media (min-width: $breakpoint-md + 1px) {
    display: flex !important;
  }

  @media (max-width: $breakpoint-md) {
    max-height: 60vh;
    overflow-y: auto;
    padding: $space-md $space-lg $space-lg;
    border: 1px solid $color-border;
    border-top: none;
    border-radius: 0 0 $radius-lg $radius-lg;
    background: $color-white;
  }
}

// Mobile floating action button
.mobile-fab-toggle {
  display: none;

  @media (max-width: $breakpoint-md) {
    display: flex;
    align-items: center;
    gap: $space-xs;
    position: fixed;
    bottom: $space-xl;
    right: $space-lg;
    z-index: $z-fixed;
    padding: $space-sm $space-md;
    background: $color-primary;
    color: $color-white;
    border: none;
    border-radius: $radius-full;
    box-shadow: $shadow-lg;
    cursor: pointer;
    font-size: $font-size-sm;
    font-weight: $font-weight-medium;
    transition: all $transition-fast;

    &:hover {
      background: $color-secondary;
      transform: scale(1.05);
    }

    &:active {
      transform: scale(0.95);
    }
  }
}

.sidebar-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: $space-sm;
}

.sidebar-title {
  font-size: $font-size-lg;
  font-weight: $font-weight-semibold;
  color: $color-text;
  margin: 0;
}

.sidebar-section {
  display: flex;
  flex-direction: column;
  gap: $space-md;

  & + .sidebar-section {
    padding-top: $space-lg;
    border-top: 1px solid $color-border;
  }
}

.section-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.section-title {
  font-size: $font-size-sm;
  font-weight: $font-weight-semibold;
  color: $color-text-muted;
}

.completion-value {
  font-size: $font-size-xl;
  font-weight: $font-weight-bold;
  color: $color-primary;
}

.module-status-list {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: $space-sm;
}

.module-status-item {
  display: flex;
  align-items: center;
  gap: $space-xs;
  font-size: $font-size-sm;
  color: $color-text;
}

.status-completed {
  color: $color-success;
}

.status-pending {
  color: $color-danger;
}

.pending-count {
  font-size: $font-size-sm;
  color: $color-text-muted;
}

.pending-list {
  display: flex;
  flex-direction: column;
  gap: $space-sm;
}

.pending-item {
  padding: $space-sm $space-md;
  background: rgba($color-danger, 0.04);
  border-radius: $radius-md;
  border: 1px dashed rgba($color-danger, 0.2);
}

.pending-item-label {
  font-size: $font-size-sm;
  font-weight: $font-weight-medium;
  color: $color-text;
}

.pending-item-fields {
  font-size: $font-size-xs;
  color: $color-text-muted;
  margin-top: $space-xs;
}

.nav-list {
  display: flex;
  flex-direction: column;
  gap: $space-xs;
}

.nav-button {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: $space-sm $space-md;
  background: transparent;
  border: 1px solid $color-border;
  border-radius: $radius-md;
  cursor: pointer;
  font-size: $font-size-sm;
  color: $color-text;
  transition: all $transition-fast;

  &:hover {
    background: rgba($color-primary, 0.04);
    border-color: $color-primary;
    color: $color-primary;
  }
}

.ai-idle-placeholder,
.ai-ready-placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: $space-sm;
  padding: $space-xl $space-lg;
  text-align: center;
  color: $color-text-muted;
  font-size: $font-size-sm;
  background: rgba($color-text, 0.02);
  border-radius: $radius-md;
}

.ai-idle-icon {
  color: $color-text-muted;
  opacity: 0.5;
}

.ai-ready-icon {
  color: $color-primary;
}

// 脏数据提示条
.dirty-tip-bar {
  display: flex;
  align-items: center;
  gap: $space-xs;
  padding: $space-sm $space-md;
  background: rgba($color-warning, 0.08);
  border: 1px solid rgba($color-warning, 0.2);
  border-radius: $radius-md;
  margin-bottom: $space-md;
}

.dirty-tip-icon {
  color: $color-warning;
  flex-shrink: 0;
}

.dirty-tip-text {
  flex: 1;
  font-size: $font-size-sm;
  color: $color-text;
  line-height: $line-height-normal;
}

// 加载态骨架屏
.ai-loading-skeleton {
  padding: $space-md 0;
}

// 错误状态
.ai-error-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: $space-md;
  padding: $space-xl $space-lg;
  text-align: center;
  background: rgba($color-danger, 0.04);
  border: 1px solid rgba($color-danger, 0.15);
  border-radius: $radius-md;
}

.ai-error-icon {
  color: $color-danger;
}

.ai-error-text {
  font-size: $font-size-sm;
  color: $color-text;
  margin: 0;
  line-height: $line-height-normal;
}

// 诊断结果区
.ai-result-section {
  display: flex;
  flex-direction: column;
  gap: $space-md;
}

// 总体分数卡片
.overall-score-card {
  display: flex;
  align-items: baseline;
  justify-content: center;
  gap: $space-xs;
  padding: $space-lg $space-md;
  background: linear-gradient(135deg, rgba($color-primary, 0.06), rgba($color-primary, 0.02));
  border: 1px solid rgba($color-primary, 0.12);
  border-radius: $radius-lg;
}

.overall-score-label {
  font-size: $font-size-sm;
  color: $color-text-muted;
}

.overall-score-value {
  font-size: $font-size-3xl;
  font-weight: $font-weight-bold;
  line-height: 1;
}

.overall-score-unit {
  font-size: $font-size-sm;
  color: $color-text-muted;
}

// 模块卡片列表
.module-cards-list {
  display: flex;
  flex-direction: column;
  gap: $space-md;
}

.module-card {
  padding: $space-md;
  background: $color-white;
  border: 1px solid $color-border;
  border-radius: $radius-md;
  transition: box-shadow $transition-fast;

  &:hover {
    box-shadow: $shadow-sm;
  }
}

.module-card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: $space-sm;
}

.module-card-name {
  font-size: $font-size-sm;
  font-weight: $font-weight-semibold;
  color: $color-text;
}

.module-score-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 32px;
  height: 22px;
  padding: 0 $space-xs;
  font-size: $font-size-xs;
  font-weight: $font-weight-bold;
  border-radius: $radius-full;
  color: $color-white;
}

.badge-success {
  background: $color-success;
}

.badge-warning {
  background: $color-warning;
}

.badge-danger {
  background: $color-danger;
}

// 问题列表
.module-issues-list {
  display: flex;
  flex-direction: column;
  gap: $space-sm;
}

.issue-item {
  display: flex;
  align-items: flex-start;
  gap: $space-xs;
  padding: $space-xs 0;
}

.issue-type-tag {
  flex-shrink: 0;
  font-size: $font-size-xs;
}

.issue-message {
  flex: 1;
  font-size: $font-size-xs;
  color: $color-text-muted;
  line-height: $line-height-normal;
}

.issue-copy-btn {
  flex-shrink: 0;
  color: $color-text-muted;
  padding: 0;
  min-height: auto;

  &:hover {
    color: $color-primary;
  }
}

// 无问题提示
.module-no-issues {
  display: flex;
  align-items: center;
  gap: $space-xs;
  padding: $space-xs 0;
  font-size: $font-size-xs;
  color: $color-success;
}

.no-issues-icon {
  color: $color-success;
}

.ai-action-button {
  width: 100%;
}

.ai-disabled-tip {
  padding: $space-md;
  text-align: center;
  font-size: $font-size-sm;
  color: $color-text-muted;
  background: rgba($color-text, 0.02);
  border-radius: $radius-md;
}

// 返回匹配结果链接
.back-link-section {
  padding-bottom: $space-md;
}

.back-to-match-link {
  display: inline-flex;
  align-items: center;
  gap: $space-xs;
  font-size: $font-size-sm;
  color: $color-primary;
  text-decoration: none;

  &:hover {
    text-decoration: underline;
  }
}

// 岗位定向信息区
.targeted-info-section {
  gap: $space-md;
}

.targeted-job-card {
  padding: $space-md;
  background: linear-gradient(135deg, rgba($color-primary, 0.06), rgba($color-primary, 0.02));
  border: 1px solid rgba($color-primary, 0.12);
  border-radius: $radius-lg;
}

.targeted-job-title {
  font-size: $font-size-base;
  font-weight: $font-weight-semibold;
  color: $color-text;
  line-height: $line-height-tight;
}

.targeted-job-company {
  display: flex;
  align-items: center;
  gap: $space-xs;
  font-size: $font-size-sm;
  color: $color-text-muted;
  margin-top: $space-xs;
}

.subsection-title {
  font-size: $font-size-sm;
  font-weight: $font-weight-semibold;
  color: $color-text-muted;
  margin-bottom: $space-sm;
}

.weakness-list {
  display: flex;
  flex-direction: column;
  gap: $space-sm;
}

// 定向优化结果
.targeted-result-group {
  display: flex;
  flex-direction: column;
  gap: $space-sm;
}

.targeted-result-title {
  font-size: $font-size-sm;
  font-weight: $font-weight-semibold;
  color: $color-text-muted;
}

.targeted-weakness-cards {
  display: flex;
  flex-direction: column;
  gap: $space-sm;
}

.targeted-weakness-card {
  padding: $space-sm $space-md;
  background: rgba($color-danger, 0.04);
  border: 1px dashed rgba($color-danger, 0.2);
  border-radius: $radius-md;
  display: flex;
  flex-direction: column;
  gap: $space-xs;
}

.targeted-weakness-card-header {
  display: flex;
  align-items: center;
  gap: $space-xs;
}

.targeted-weakness-card-body {
  display: flex;
  align-items: flex-start;
  gap: $space-xs;
}

.weakness-copy-btn {
  flex-shrink: 0;
  color: $color-text-muted;
  padding: 0;
  min-height: auto;

  &:hover {
    color: $color-primary;
  }
}

.weakness-skill-name {
  font-weight: $font-weight-medium;
  color: $color-text;
}

.weakness-suggestion {
  font-size: $font-size-xs;
  color: $color-text-muted;
  margin: 0;
  line-height: $line-height-normal;
}

.targeted-module-suggestions {
  display: flex;
  flex-direction: column;
  gap: $space-md;
}

.targeted-module-suggestion-card {
  padding: $space-md;
  background: $color-white;
  border: 1px solid $color-border;
  border-radius: $radius-md;
}

.tmod-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: $space-sm;
}

.tmod-label {
  font-size: $font-size-sm;
  font-weight: $font-weight-semibold;
  color: $color-text;
}

.tmod-suggestion-item {
  display: flex;
  flex-direction: column;
  gap: $space-xs;
  padding: $space-xs 0;
}

.tmod-suggestion-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.tmod-copy-btn {
  flex-shrink: 0;
  color: $color-text-muted;
  padding: 0;
  min-height: auto;

  &:hover {
    color: $color-primary;
  }
}

.tmod-original {
  display: flex;
  flex-direction: column;
  gap: $space-xs;
  padding: $space-xs $space-sm;
  background: rgba($color-text, 0.02);
  border-radius: $radius-sm;
  border-left: 2px solid $color-border;
}

.tmod-original-label {
  font-size: $font-size-xs;
  font-weight: $font-weight-medium;
  color: $color-text-muted;
}

.tmod-original-text {
  font-size: $font-size-xs;
  color: $color-text;
  line-height: $line-height-normal;
}

.tmod-suggestion-text {
  font-size: $font-size-xs;
  color: $color-text;
  margin: 0;
  line-height: $line-height-normal;
}

.tmod-suggestion-reason {
  font-size: $font-size-xs;
  color: $color-text-muted;
  margin: 0;
  line-height: $line-height-normal;
}

.mr-2 {
  margin-right: $space-xs;
}

// Mode transition fade
.fade-mode-enter-active,
.fade-mode-leave-active {
  transition: opacity $transition-normal;
}

.fade-mode-enter-from,
.fade-mode-leave-to {
  opacity: 0;
}

// Targeted job card enhanced
.targeted-job-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: $space-sm;
}

.targeted-match-badge {
  display: flex;
  flex-direction: column;
  align-items: center;
  flex-shrink: 0;
}

.match-badge-label {
  font-size: $font-size-xs;
  color: $color-text-muted;
  line-height: 1;
  margin-bottom: 2px;
}

.match-badge-value {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 36px;
  height: 24px;
  padding: 0 $space-xs;
  font-size: $font-size-sm;
  font-weight: $font-weight-bold;
  border-radius: $radius-full;
  color: $color-white;
  line-height: 1;
}

.company-icon {
  color: $color-text-muted;
  flex-shrink: 0;
}

// Weakness cards styled like issue cards
.weakness-card {
  padding: $space-sm $space-md;
  background: $color-white;
  border: 1px solid $color-border;
  border-radius: $radius-md;
  transition: box-shadow $transition-fast;

  &:hover {
    box-shadow: $shadow-sm;
  }
}

.weakness-card-header {
  display: flex;
  align-items: center;
  gap: $space-xs;
  margin-bottom: $space-xs;
}

.weakness-type-tag {
  flex-shrink: 0;
  font-size: $font-size-xs;
}

.weakness-skill {
  font-size: $font-size-sm;
  font-weight: $font-weight-medium;
  color: $color-text;
}

.weakness-hint {
  font-size: $font-size-xs;
  color: $color-text-muted;
  margin: 0;
  line-height: $line-height-normal;
  padding-left: calc(#{$space-xs} + 28px); // tag width + gap
}

// Recommended module buttons enhanced
.recommended-module-btn {
  display: inline-flex;
  align-items: center;
  gap: $space-xs;
  padding: $space-xs $space-sm;
  background: rgba($color-primary, 0.06);
  border: 1px solid rgba($color-primary, 0.15);
  border-radius: $radius-md;
  color: $color-primary;
  font-size: $font-size-sm;
  font-weight: $font-weight-medium;
  cursor: pointer;
  transition: all $transition-fast;

  &:hover {
    background: rgba($color-primary, 0.12);
    border-color: rgba($color-primary, 0.3);
    transform: translateY(-1px);
    box-shadow: $shadow-sm;
  }

  &:active {
    transform: translateY(0);
  }
}
</style>
