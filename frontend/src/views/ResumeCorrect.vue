<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ArrowLeft, Check, Loading, Delete, Document } from '@element-plus/icons-vue'
import { getResume, getResumeContent, correctResume } from '@/api/resume'
import { loadResumeCorrectionData } from '@/views/resume-correct-loader'

const route = useRoute()
const router = useRouter()

// 简历ID
const resumeId = computed(() => Number(route.params.id))

// 状态
const loading = ref(true)
const saving = ref(false)
const resume = ref(null)
const rawContent = ref('')

// 编辑表单 - 对应 ParsedData 结构
const form = reactive({
  name: '',
  email: '',
  phone: '',
  location: '',
  summary: '',
  skills: [],
  workExperience: [],
  education: [],
  projects: [],
  certifications: [],
  languages: [],
  links: {
    linkedin: '',
    github: ''
  }
})

// 新技能输入
const newSkill = ref('')

// 新工作经历
const newWork = reactive({
  company: '',
  position: '',
  duration: '',
  description: ''
})

// 新教育经历
const newEducation = reactive({
  school: '',
  degree: '',
  major: '',
  duration: ''
})

// 新项目
const newProject = reactive({
  name: '',
  description: '',
  technologies: []
})

// 新项目技术输入
const newTech = ref('')

// 标签页
const activeTab = ref('basic')

// 获取简历详情
async function fetchResume() {
  loading.value = true
  try {
    const { resume: result, rawContent: loadedRawContent } = await loadResumeCorrectionData({
      resumeId: resumeId.value,
      getResume,
      getResumeContent
    })

    resume.value = result
    rawContent.value = loadedRawContent
    
    // 填充表单
    if (result.correctedData || result.parsedData) {
      const data = result.correctedData || result.parsedData
      fillForm(data)
    }
  } catch (error) {
    console.error('获取简历失败:', error)
    ElMessage.error('获取简历失败')
    router.push('/resume')
  } finally {
    loading.value = false
  }
}

// 填充表单
function fillForm(data) {
  if (!data) return
  
  form.name = data.name || ''
  form.email = data.email || ''
  form.phone = data.phone || ''
  form.location = data.location || ''
  form.summary = data.summary || ''
  form.skills = data.skills || []
  form.workExperience = data.workExperience || []
  form.education = data.education || []
  form.projects = data.projects || []
  form.certifications = data.certifications || []
  form.languages = data.languages || []
  form.links = data.links || { linkedin: '', github: '' }
}

// 添加技能
function addSkill() {
  if (newSkill.value.trim()) {
    form.skills.push(newSkill.value.trim())
    newSkill.value = ''
  }
}

// 移除技能
function removeSkill(index) {
  form.skills.splice(index, 1)
}

// 添加工作经历
function addWork() {
  if (newWork.company && newWork.position) {
    form.workExperience.push({ ...newWork })
    newWork.company = ''
    newWork.position = ''
    newWork.duration = ''
    newWork.description = ''
  }
}

// 移除工作经历
function removeWork(index) {
  form.workExperience.splice(index, 1)
}

// 添加教育经历
function addEducation() {
  if (newEducation.school && newEducation.degree) {
    form.education.push({ ...newEducation })
    newEducation.school = ''
    newEducation.degree = ''
    newEducation.major = ''
    newEducation.duration = ''
  }
}

// 移除教育经历
function removeEducation(index) {
  form.education.splice(index, 1)
}

// 添加项目技术
function addTech() {
  if (newTech.value.trim()) {
    newProject.technologies.push(newTech.value.trim())
    newTech.value = ''
  }
}

// 移除项目技术
function removeTech(index) {
  newProject.technologies.splice(index, 1)
}

// 添加项目
function addProject() {
  if (newProject.name) {
    form.projects.push({
      name: newProject.name,
      description: newProject.description,
      technologies: [...newProject.technologies]
    })
    newProject.name = ''
    newProject.description = ''
    newProject.technologies = []
  }
}

// 移除项目
function removeProject(index) {
  form.projects.splice(index, 1)
}

// 移除证书
function removeCertification(index) {
  form.certifications.splice(index, 1)
}

// 移除语言
function removeLanguage(index) {
  form.languages.splice(index, 1)
}

// 保存校正
async function handleSave() {
  saving.value = true
  try {
    await correctResume(resumeId.value, {
      name: form.name,
      email: form.email,
      phone: form.phone,
      location: form.location,
      summary: form.summary,
      skills: form.skills,
      workExperience: form.workExperience,
      education: form.education,
      projects: form.projects,
      certifications: form.certifications,
      languages: form.languages,
      links: form.links
    })
    ElMessage.success('保存成功')
    router.push('/resume')
  } catch (error) {
    console.error('保存失败:', error)
    ElMessage.error('保存失败')
  } finally {
    saving.value = false
  }
}

// 返回列表
function goBack() {
  router.push('/resume')
}

onMounted(() => {
  fetchResume()
})
</script>

<template>
  <div class="resume-correct-view">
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
      <div class="header-content">
        <h1>校正简历</h1>
        <span
          v-if="resume"
          class="file-name"
        >{{ resume.originalFilename || resume.filename }}</span>
      </div>
      <div class="header-actions">
        <el-button @click="goBack">
          取消
        </el-button>
        <el-button
          type="primary"
          :loading="saving"
          @click="handleSave"
        >
          <el-icon class="mr-2">
            <Check />
          </el-icon>
          保存校正
        </el-button>
      </div>
    </div>

    <!-- 加载中 -->
    <div
      v-if="loading"
      class="loading-container"
    >
      <el-icon
        class="is-loading"
        :size="48"
      >
        <Loading />
      </el-icon>
      <p>加载中...</p>
    </div>

    <!-- 编辑区域 -->
    <div
      v-else
      class="edit-container"
    >
      <!-- 左侧表单 -->
      <div class="form-section card">
        <el-tabs v-model="activeTab">
          <!-- 基本信息 -->
          <el-tab-pane
            label="基本信息"
            name="basic"
          >
            <el-form label-position="top">
              <el-row :gutter="16">
                <el-col :span="12">
                  <el-form-item label="姓名">
                    <el-input
                      v-model="form.name"
                      placeholder="请输入姓名"
                    />
                  </el-form-item>
                </el-col>
                <el-col :span="12">
                  <el-form-item label="电话">
                    <el-input
                      v-model="form.phone"
                      placeholder="请输入电话"
                    />
                  </el-form-item>
                </el-col>
              </el-row>
              <el-row :gutter="16">
                <el-col :span="12">
                  <el-form-item label="邮箱">
                    <el-input
                      v-model="form.email"
                      placeholder="请输入邮箱"
                    />
                  </el-form-item>
                </el-col>
                <el-col :span="12">
                  <el-form-item label="所在地">
                    <el-input
                      v-model="form.location"
                      placeholder="请输入所在地"
                    />
                  </el-form-item>
                </el-col>
              </el-row>
              <el-form-item label="个人简介">
                <el-input
                  v-model="form.summary"
                  type="textarea"
                  :rows="4"
                  placeholder="请输入个人简介"
                />
              </el-form-item>
              <el-row :gutter="16">
                <el-col :span="12">
                  <el-form-item label="LinkedIn">
                    <el-input
                      v-model="form.links.linkedin"
                      placeholder="LinkedIn 链接"
                    />
                  </el-form-item>
                </el-col>
                <el-col :span="12">
                  <el-form-item label="GitHub">
                    <el-input
                      v-model="form.links.github"
                      placeholder="GitHub 链接"
                    />
                  </el-form-item>
                </el-col>
              </el-row>
            </el-form>
          </el-tab-pane>

          <!-- 技能 -->
          <el-tab-pane
            label="技能"
            name="skills"
          >
            <div class="section-content">
              <div class="tag-list">
                <el-tag
                  v-for="(skill, index) in form.skills"
                  :key="index"
                  closable
                  @close="removeSkill(index)"
                >
                  {{ skill }}
                </el-tag>
              </div>
              <div class="add-input">
                <el-input
                  v-model="newSkill"
                  placeholder="输入技能后按回车添加"
                  @keyup.enter="addSkill"
                />
                <el-button @click="addSkill">
                  添加
                </el-button>
              </div>
            </div>
          </el-tab-pane>

          <!-- 工作经历 -->
          <el-tab-pane
            label="工作经历"
            name="work"
          >
            <div class="section-content">
              <div class="item-list">
                <div
                  v-for="(work, index) in form.workExperience"
                  :key="index"
                  class="item-card"
                >
                  <div class="item-header">
                    <h4>{{ work.company }} - {{ work.position }}</h4>
                    <el-button
                      type="danger"
                      text
                      @click="removeWork(index)"
                    >
                      <el-icon><Delete /></el-icon>
                    </el-button>
                  </div>
                  <p class="item-duration">
                    {{ work.duration }}
                  </p>
                  <p class="item-desc">
                    {{ work.description }}
                  </p>
                </div>
              </div>
              
              <div class="add-section">
                <h4>添加工作经历</h4>
                <el-form label-position="top">
                  <el-row :gutter="16">
                    <el-col :span="12">
                      <el-form-item label="公司名称">
                        <el-input v-model="newWork.company" />
                      </el-form-item>
                    </el-col>
                    <el-col :span="12">
                      <el-form-item label="职位">
                        <el-input v-model="newWork.position" />
                      </el-form-item>
                    </el-col>
                  </el-row>
                  <el-form-item label="时间段">
                    <el-input
                      v-model="newWork.duration"
                      placeholder="如：2020.06 - 2023.08"
                    />
                  </el-form-item>
                  <el-form-item label="工作内容">
                    <el-input
                      v-model="newWork.description"
                      type="textarea"
                      :rows="3"
                    />
                  </el-form-item>
                  <el-button
                    type="primary"
                    @click="addWork"
                  >
                    添加工作经历
                  </el-button>
                </el-form>
              </div>
            </div>
          </el-tab-pane>

          <!-- 教育背景 -->
          <el-tab-pane
            label="教育背景"
            name="education"
          >
            <div class="section-content">
              <div class="item-list">
                <div
                  v-for="(edu, index) in form.education"
                  :key="index"
                  class="item-card"
                >
                  <div class="item-header">
                    <h4>{{ edu.school }} - {{ edu.degree }}</h4>
                    <el-button
                      type="danger"
                      text
                      @click="removeEducation(index)"
                    >
                      <el-icon><Delete /></el-icon>
                    </el-button>
                  </div>
                  <p class="item-duration">
                    {{ edu.major }} | {{ edu.duration }}
                  </p>
                </div>
              </div>
              
              <div class="add-section">
                <h4>添加教育经历</h4>
                <el-form label-position="top">
                  <el-row :gutter="16">
                    <el-col :span="12">
                      <el-form-item label="学校">
                        <el-input v-model="newEducation.school" />
                      </el-form-item>
                    </el-col>
                    <el-col :span="12">
                      <el-form-item label="学位">
                        <el-input v-model="newEducation.degree" />
                      </el-form-item>
                    </el-col>
                  </el-row>
                  <el-row :gutter="16">
                    <el-col :span="12">
                      <el-form-item label="专业">
                        <el-input v-model="newEducation.major" />
                      </el-form-item>
                    </el-col>
                    <el-col :span="12">
                      <el-form-item label="时间段">
                        <el-input
                          v-model="newEducation.duration"
                          placeholder="如：2016.09 - 2020.06"
                        />
                      </el-form-item>
                    </el-col>
                  </el-row>
                  <el-button
                    type="primary"
                    @click="addEducation"
                  >
                    添加教育经历
                  </el-button>
                </el-form>
              </div>
            </div>
          </el-tab-pane>

          <!-- 项目经验 -->
          <el-tab-pane
            label="项目经验"
            name="projects"
          >
            <div class="section-content">
              <div class="item-list">
                <div
                  v-for="(project, index) in form.projects"
                  :key="index"
                  class="item-card"
                >
                  <div class="item-header">
                    <h4>{{ project.name }}</h4>
                    <el-button
                      type="danger"
                      text
                      @click="removeProject(index)"
                    >
                      <el-icon><Delete /></el-icon>
                    </el-button>
                  </div>
                  <p class="item-desc">
                    {{ project.description }}
                  </p>
                  <div class="tech-tags">
                    <el-tag
                      v-for="(tech, i) in project.technologies"
                      :key="i"
                      size="small"
                      type="info"
                    >
                      {{ tech }}
                    </el-tag>
                  </div>
                </div>
              </div>
              
              <div class="add-section">
                <h4>添加项目</h4>
                <el-form label-position="top">
                  <el-form-item label="项目名称">
                    <el-input v-model="newProject.name" />
                  </el-form-item>
                  <el-form-item label="项目描述">
                    <el-input
                      v-model="newProject.description"
                      type="textarea"
                      :rows="3"
                    />
                  </el-form-item>
                  <el-form-item label="使用技术">
                    <div class="tech-input">
                      <el-tag
                        v-for="(tech, i) in newProject.technologies"
                        :key="i"
                        closable
                        size="small"
                        @close="removeTech(i)"
                      >
                        {{ tech }}
                      </el-tag>
                      <el-input
                        v-model="newTech"
                        placeholder="输入技术后按回车"
                        @keyup.enter="addTech"
                      />
                    </div>
                  </el-form-item>
                  <el-button
                    type="primary"
                    @click="addProject"
                  >
                    添加项目
                  </el-button>
                </el-form>
              </div>
            </div>
          </el-tab-pane>

          <!-- 其他 -->
          <el-tab-pane
            label="其他"
            name="other"
          >
            <div class="section-content">
              <h4>证书</h4>
              <div class="tag-list">
                <el-tag
                  v-for="(cert, index) in form.certifications"
                  :key="index"
                  closable
                  @close="removeCertification(index)"
                >
                  {{ cert }}
                </el-tag>
              </div>
              
              <h4 style="margin-top: var(--space-xl)">
                语言能力
              </h4>
              <div class="tag-list">
                <el-tag
                  v-for="(lang, index) in form.languages"
                  :key="index"
                  closable
                  @close="removeLanguage(index)"
                >
                  {{ lang }}
                </el-tag>
              </div>
            </div>
          </el-tab-pane>
        </el-tabs>
      </div>

      <!-- 右侧原始内容 -->
      <div class="raw-content-section card">
        <div class="section-header">
          <h3>
            <el-icon><Document /></el-icon>
            原始识别内容
          </h3>
          <span
            class="status-tag"
            :class="resume?.status"
          >
            {{ resume?.status === 'parsed' ? '已解析' : '处理中' }}
          </span>
        </div>
        <div class="raw-content">
          <pre>{{ rawContent || '暂无原始内容' }}</pre>
        </div>
      </div>
    </div>
  </div>
</template>

<style lang="scss" scoped>
.resume-correct-view {
  display: flex;
  flex-direction: column;
  gap: var(--space-xl);
  height: 100%;
}

.page-header {
  display: flex;
  align-items: center;
  gap: var(--space-lg);
}

.header-content {
  flex: 1;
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

.file-name {
  font-size: $font-size-sm;
  color: var(--color-text-muted);
}

.header-actions {
  display: flex;
  gap: var(--space-md);
}

.loading-container {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: var(--space-3xl);
  color: var(--color-primary);
}

.edit-container {
  display: grid;
  grid-template-columns: 1fr 400px;
  gap: var(--space-xl);
  flex: 1;
  min-height: 0;
}

.form-section {
  padding: var(--space-lg);
  overflow: hidden;

  :deep(.el-tabs) {
    height: 100%;
    display: flex;
    flex-direction: column;
  }

  :deep(.el-tabs__content) {
    flex: 1;
    overflow-y: auto;
    padding: var(--space-md) 0;
  }
}

.section-content {
  padding: var(--space-md) 0;
}

.tag-list {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-sm);
  margin-bottom: var(--space-lg);
}

.add-input {
  display: flex;
  gap: var(--space-sm);
  max-width: 400px;
}

.item-list {
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
  margin-bottom: var(--space-xl);
}

.item-card {
  padding: var(--space-md);
  background: var(--color-bg-secondary);
  border-radius: $radius-md;
}

.item-header {
  display: flex;
  justify-content: space-between;
  align-items: center;

  h4 {
    font-size: $font-size-base;
    font-weight: $font-weight-semibold;
    color: var(--color-text);
    margin: 0;
  }
}

.item-duration {
  font-size: $font-size-sm;
  color: var(--color-text-muted);
  margin: var(--space-xs) 0;
}

.item-desc {
  font-size: $font-size-sm;
  color: var(--color-text);
  line-height: 1.6;
  margin: 0;
}

.tech-tags {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-xs);
  margin-top: var(--space-sm);
}

.tech-input {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-sm);
  align-items: center;

  .el-input {
    width: 150px;
  }
}

.add-section {
  padding: var(--space-lg);
  background: var(--color-bg-secondary);
  border-radius: $radius-md;

  h4 {
    font-size: $font-size-base;
    font-weight: $font-weight-semibold;
    color: var(--color-text);
    margin: 0 0 var(--space-md);
  }
}

.raw-content-section {
  display: flex;
  flex-direction: column;
  max-height: calc(100vh - 200px);
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding-bottom: var(--space-md);
  border-bottom: 1px solid var(--color-border);

  h3 {
    display: flex;
    align-items: center;
    gap: var(--space-sm);
    font-size: $font-size-lg;
    font-weight: $font-weight-semibold;
    color: var(--color-text);
    margin: 0;
  }
}

.status-tag {
  padding: var(--space-xs) var(--space-sm);
  font-size: $font-size-xs;
  border-radius: $radius-sm;
  
  &.parsed {
    background: rgba(16, 185, 129, 0.1);
    color: var(--color-success);
  }
  
  &.processing {
    background: rgba(249, 115, 22, 0.1);
    color: var(--color-warning);
  }
}

.raw-content {
  flex: 1;
  overflow: auto;
  padding: var(--space-md) 0;

  pre {
    margin: 0;
    padding: var(--space-md);
    background: var(--color-bg-secondary);
    border-radius: $radius-md;
    font-size: $font-size-sm;
    line-height: 1.6;
    white-space: pre-wrap;
    word-break: break-all;
    color: var(--color-text-muted);
  }
}

.mr-2 {
  margin-right: var(--space-xs);
}
</style>
