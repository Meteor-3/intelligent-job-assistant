<script setup>
/**
 * 简历预览组件
 * 展示AI生成的简历内容
 */
import { computed } from 'vue'
import {
  Document,
  DocumentCopy,
  User,
  School,
  Briefcase,
  Medal,
  FolderOpened
} from '@element-plus/icons-vue'

const props = defineProps({
  // 已收集的数据
  collectedData: {
    type: Object,
    default: () => ({})
  },
  // 生成的简历内容
  generatedResume: {
    type: Object,
    default: null
  },
  // 当前状态
  status: {
    type: String,
    default: 'init'
  },
  // 进度信息
  progress: {
    type: Object,
    default: () => ({})
  }
})

// 是否有内容可展示
const hasContent = computed(() => {
  return props.generatedResume || 
    Object.keys(props.collectedData).length > 0
})

const previewResume = computed(() => {
  if (props.generatedResume) {
    return {
      basicInfo: props.generatedResume.personal_info || {},
      education: props.generatedResume.education || [],
      workExperience: props.generatedResume.work_experience || [],
      skills: Array.isArray(props.generatedResume.skills) ? props.generatedResume.skills : [],
      projects: props.generatedResume.projects || []
    }
  }

  return {
    basicInfo: props.collectedData?.basic_info || {},
    education: props.collectedData?.education || [],
    workExperience: props.collectedData?.work_experience || [],
    skills: props.collectedData?.skills || [],
    projects: props.collectedData?.projects || []
  }
})

// 基本信息
const basicInfo = computed(() => previewResume.value.basicInfo)

// 教育经历
const education = computed(() => previewResume.value.education)

// 工作经历
const workExperience = computed(() => previewResume.value.workExperience)

// 技能列表
const skills = computed(() => previewResume.value.skills)

// 项目经验
const projects = computed(() => previewResume.value.projects)

// 进度百分比
const progressPercent = computed(() => props.progress?.progress_percent || 0)
</script>

<template>
  <div class="resume-preview">
    <!-- 标题栏 -->
    <div class="preview-header">
      <h3>
        <el-icon><Document /></el-icon>
        简历预览
      </h3>
      
      <!-- 进度指示器 -->
      <div class="progress-indicator">
        <el-progress 
          :percentage="progressPercent" 
          :stroke-width="6"
          :show-text="false"
        />
        <span class="progress-text">{{ progressPercent }}%</span>
      </div>
    </div>
    
    <!-- 无内容占位 -->
    <div
      v-if="!hasContent"
      class="empty-state"
    >
      <el-icon
        :size="64"
        class="empty-icon"
      >
        <DocumentCopy />
      </el-icon>
      <p>开始对话后，简历内容将在此处实时显示</p>
    </div>
    
    <!-- 简历内容 -->
    <div
      v-else
      class="preview-content"
    >
      <!-- 基本信息 -->
      <div
        v-if="Object.keys(basicInfo).length > 0"
        class="resume-section"
      >
        <h4 class="section-title">
          <el-icon><User /></el-icon>
          基本信息
        </h4>
        <div class="info-grid">
          <div
            v-if="basicInfo.name"
            class="info-item"
          >
            <span class="label">姓名:</span>
            <span class="value">{{ basicInfo.name }}</span>
          </div>
          <div
            v-if="basicInfo.phone"
            class="info-item"
          >
            <span class="label">电话:</span>
            <span class="value">{{ basicInfo.phone }}</span>
          </div>
          <div
            v-if="basicInfo.email"
            class="info-item"
          >
            <span class="label">邮箱:</span>
            <span class="value">{{ basicInfo.email }}</span>
          </div>
          <div
            v-if="basicInfo.target_position"
            class="info-item full-width"
          >
            <span class="label">求职意向:</span>
            <span class="value highlight">{{ basicInfo.target_position }}</span>
          </div>
        </div>
      </div>
      
      <!-- 教育背景 -->
      <div
        v-if="education.length > 0"
        class="resume-section"
      >
        <h4 class="section-title">
          <el-icon><School /></el-icon>
          教育背景
        </h4>
        <div 
          v-for="(edu, index) in education" 
          :key="index"
          class="timeline-item"
        >
          <div class="timeline-dot" />
          <div class="timeline-content">
            <div class="timeline-header">
              <span class="school-name">{{ edu.school }}</span>
              <span
                v-if="edu.duration || edu.time"
                class="duration"
              >{{ edu.duration || edu.time }}</span>
            </div>
            <div class="timeline-detail">
              {{ edu.degree }} · {{ edu.major }}
            </div>
          </div>
        </div>
      </div>
      
      <!-- 工作经历 -->
      <div
        v-if="workExperience.length > 0"
        class="resume-section"
      >
        <h4 class="section-title">
          <el-icon><Briefcase /></el-icon>
          工作经历
        </h4>
        <div 
          v-for="(work, index) in workExperience" 
          :key="index"
          class="timeline-item"
        >
          <div class="timeline-dot work" />
          <div class="timeline-content">
            <div class="timeline-header">
              <span class="company-name">{{ work.company }}</span>
              <span
                v-if="work.duration || work.time"
                class="duration"
              >{{ work.duration || work.time }}</span>
            </div>
            <div class="timeline-detail position">
              {{ work.position }}
            </div>
            <div
              v-if="work.description"
              class="timeline-desc"
            >
              {{ work.description }}
            </div>
          </div>
        </div>
      </div>
      
      <!-- 技能 -->
      <div
        v-if="skills.length > 0"
        class="resume-section"
      >
        <h4 class="section-title">
          <el-icon><Medal /></el-icon>
          专业技能
        </h4>
        <div class="skills-list">
          <el-tag 
            v-for="(skill, index) in skills" 
            :key="index"
            class="skill-tag"
            effect="plain"
          >
            {{ skill }}
          </el-tag>
        </div>
      </div>
      
      <!-- 项目经验 -->
      <div
        v-if="projects.length > 0"
        class="resume-section"
      >
        <h4 class="section-title">
          <el-icon><FolderOpened /></el-icon>
          项目经验
        </h4>
        <div 
          v-for="(project, index) in projects" 
          :key="index"
          class="project-item"
        >
          <div class="project-name">
            {{ project.name }}
          </div>
          <div
            v-if="project.description"
            class="project-desc"
          >
            {{ project.description }}
          </div>
          <div
            v-if="project.technologies?.length || project.tech_stack?.length"
            class="project-tech"
          >
            <el-tag 
              v-for="(tech, i) in (project.technologies || project.tech_stack)" 
              :key="i"
              size="small"
              type="info"
            >
              {{ tech }}
            </el-tag>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style lang="scss" scoped>
.resume-preview {
  background: white;
  border-radius: $radius-lg;
  box-shadow: $shadow-md;
  overflow: hidden;
  height: 100%;
  display: flex;
  flex-direction: column;
}

.preview-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: var(--space-md) var(--space-lg);
  border-bottom: 1px solid var(--color-border);
  background: linear-gradient(135deg, rgba($color-primary, 0.05), rgba($color-secondary, 0.05));
  
  h3 {
    display: flex;
    align-items: center;
    gap: var(--space-sm);
    font-size: $font-size-lg;
    font-weight: $font-weight-semibold;
    margin: 0;
    
    .el-icon {
      color: var(--color-primary);
    }
  }
}

.progress-indicator {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  width: 120px;
  
  .el-progress {
    flex: 1;
  }
  
  .progress-text {
    font-size: $font-size-sm;
    font-weight: $font-weight-medium;
    color: var(--color-primary);
    min-width: 36px;
    text-align: right;
  }
}

.empty-state {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: var(--space-2xl);
  color: var(--color-text-muted);
  
  .empty-icon {
    opacity: 0.3;
    margin-bottom: var(--space-md);
  }
  
  p {
    font-size: $font-size-base;
  }
}

.preview-content {
  flex: 1;
  overflow-y: auto;
  padding: var(--space-lg);
}

.resume-section {
  margin-bottom: var(--space-xl);
  
  &:last-child {
    margin-bottom: 0;
  }
}

.section-title {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  font-size: $font-size-base;
  font-weight: $font-weight-semibold;
  color: var(--color-text);
  margin-bottom: var(--space-md);
  padding-bottom: var(--space-sm);
  border-bottom: 2px solid var(--color-primary);
  
  .el-icon {
    color: var(--color-primary);
  }
}

.info-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: var(--space-sm);
  
  @media (max-width: $breakpoint-sm) {
    grid-template-columns: 1fr;
  }
}

.info-item {
  display: flex;
  gap: var(--space-sm);
  
  &.full-width {
    grid-column: 1 / -1;
  }
  
  .label {
    color: var(--color-text-muted);
    font-size: $font-size-sm;
    white-space: nowrap;
  }
  
  .value {
    font-size: $font-size-sm;
    font-weight: $font-weight-medium;
    
    &.highlight {
      color: var(--color-primary);
    }
  }
}

.timeline-item {
  position: relative;
  padding-left: var(--space-lg);
  margin-bottom: var(--space-md);
  
  &:last-child {
    margin-bottom: 0;
  }
}

.timeline-dot {
  position: absolute;
  left: 0;
  top: 6px;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: var(--color-primary);
  
  &.work {
    background: var(--color-cta);
  }
}

.timeline-content {
  padding-left: var(--space-sm);
}

.timeline-header {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--space-md);
}

.school-name,
.company-name {
  font-weight: $font-weight-semibold;
  font-size: $font-size-base;
}

.duration {
  font-size: $font-size-xs;
  color: var(--color-text-muted);
  white-space: nowrap;
}

.timeline-detail {
  font-size: $font-size-sm;
  color: var(--color-text-muted);
  
  &.position {
    font-weight: $font-weight-medium;
    color: var(--color-text);
  }
}

.timeline-desc {
  font-size: $font-size-sm;
  color: var(--color-text-muted);
  margin-top: var(--space-xs);
  line-height: $line-height-relaxed;
}

.skills-list {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-sm);
}

.skill-tag {
  font-size: $font-size-sm;
}

.project-item {
  padding: var(--space-md);
  background: rgba($color-primary, 0.03);
  border-radius: $radius-md;
  margin-bottom: var(--space-md);
  
  &:last-child {
    margin-bottom: 0;
  }
}

.project-name {
  font-weight: $font-weight-semibold;
  font-size: $font-size-base;
  margin-bottom: var(--space-xs);
}

.project-desc {
  font-size: $font-size-sm;
  color: var(--color-text-muted);
  margin-bottom: var(--space-sm);
  line-height: $line-height-relaxed;
}

.project-tech {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-xs);
}

.generated-content {
  font-size: $font-size-base;
  line-height: $line-height-relaxed;
  
  :deep(h1), :deep(h2), :deep(h3) {
    margin-top: var(--space-md);
    margin-bottom: var(--space-sm);
    color: var(--color-text);
  }
  
  :deep(p) {
    margin-bottom: var(--space-sm);
  }
  
  :deep(ul), :deep(ol) {
    padding-left: var(--space-lg);
    margin-bottom: var(--space-sm);
  }
  
  :deep(li) {
    margin-bottom: var(--space-xs);
  }
}
</style>
