<script setup>
import {
  ArrowRight,
  Bell,
  CircleCheck,
  CircleCheckFilled,
  Download,
  Edit,
  Key,
  Lock,
  Monitor,
  Refresh,
  Setting,
  User
} from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { changePassword, getCurrentUser } from '@/api/auth'
import CategorySelectionModal from '@/components/common/CategorySelectionModal.vue'
import { formatShanghaiDateTime } from '@/utils/datetime'
import { useUserStore } from '@/stores/user'
import { getSafeRedirect } from '@/utils/auth-redirect'

const router = useRouter()
const userStore = useUserStore()

defineOptions({ name: 'ProfileView' })

const loading = ref(false)
const errorMessage = ref('')
const user = ref(null)
const showCategoryModal = ref(false)
const categoryModalRef = ref(null)
const passwordFormRef = ref(null)
const showPasswordDialog = ref(false)
const changingPassword = ref(false)
const passwordForm = reactive({
  currentPassword: '',
  newPassword: '',
  confirmPassword: ''
})

const newPasswordHasLower = computed(() => /[a-z]/.test(passwordForm.newPassword))
const newPasswordHasUpper = computed(() => /[A-Z]/.test(passwordForm.newPassword))
const newPasswordHasNumber = computed(() => /[0-9]/.test(passwordForm.newPassword))
const newPasswordHasSpecial = computed(() => /[!@#$%^&*(),.?":{}|<>]/.test(passwordForm.newPassword))
const newPasswordHasMinLength = computed(() => passwordForm.newPassword.length >= 6)
const newPasswordHasMaxLength = computed(() => passwordForm.newPassword.length <= 64)
const newPasswordTypeCount = computed(() => {
  return [
    newPasswordHasLower.value,
    newPasswordHasUpper.value,
    newPasswordHasNumber.value,
    newPasswordHasSpecial.value
  ].filter(Boolean).length
})

const passwordRules = {
  currentPassword: [
    { required: true, message: '请输入当前密码', trigger: 'blur' }
  ],
  newPassword: [
    { required: true, validator: validateNewPassword, trigger: 'blur' }
  ],
  confirmPassword: [
    { required: true, validator: validateConfirmPassword, trigger: 'blur' }
  ]
}


const userDisplayName = computed(() => {
  return user.value?.fullName || user.value?.username || user.value?.email || '未登录用户'
})

const roleLabel = computed(() => {
  const roleMap = {
    candidate: '求职者',
    interviewer: '面试官',
    system: '系统管理员'
  }

  return roleMap[user.value?.role] || '用户'
})

const categoryLabel = computed(() => {
  const categoryMap = {
    technology: '技术开发',
    finance: '财务会计',
    sales: '市场销售'
  }
  return categoryMap[user.value?.category] || '未设置'
})

const avatarUrl = computed(() => {
  const seed = encodeURIComponent(user.value?.username || user.value?.email || 'user')
  return `https://api.dicebear.com/7.x/avataaars/svg?seed=${seed}`
})

const profileFields = computed(() => [
  { label: '用户名', value: user.value?.username || '-' },
  { label: '邮箱', value: user.value?.email || '-' },
  { label: '姓名', value: user.value?.fullName || '未填写' },
  { label: '角色', value: roleLabel.value },
  { label: '职业方向', value: categoryLabel.value, isCategory: true },
  { label: '账号状态', value: user.value?.isActive ? '正常' : '已禁用' },
  { label: '注册时间', value: formatDateTime(user.value?.createdAt, true) }
])

const completenessItems = computed(() => [
  { label: '用户名与邮箱', done: true },
  { label: '真实姓名', done: !!user.value?.fullName },
  { label: '职业方向', done: !!user.value?.category },
  { label: '角色确认', done: !!user.value?.role }
])

const completenessPercent = computed(() => {
  const done = completenessItems.value.filter(i => i.done).length
  return Math.round((done / completenessItems.value.length) * 100)
})

const careerDescription = computed(() => {
  const map = {
    technology: '技术开发方向涵盖前后端开发、算法工程、测试、运维、数据分析等岗位。系统会优先推荐技术类岗位并围绕编程、系统设计、项目经验等维度生成面试题。',
    finance: '财务会计方向涵盖会计核算、审计、税务、财务分析、投融资等岗位。系统会优先推荐财务类岗位并围绕会计准则、财务分析、合规风控等维度生成面试题。',
    sales: '市场销售方向涵盖销售管理、市场营销、商务拓展、客户运营、品牌策划等岗位。系统会优先推荐市场类岗位并围绕销售技巧、客户洞察、市场策略等维度生成面试题。'
  }
  return map[user.value?.category] || '职业方向决定了系统为你推荐的岗位类型和面试题库。设置后，你可以在岗位探索与模拟面试中获得更精准的内容匹配。'
})

const securityItems = [
  { title: '登录密码', description: '建议定期更换密码以保障账号安全', icon: Lock, status: 'active' },
  { title: '两步验证', description: '开启后登录时需额外验证，提升安全性（后续支持）', icon: Key, status: 'upcoming' },
  { title: '登录设备管理', description: '查看并管理当前登录的设备列表（后续支持）', icon: Monitor, status: 'upcoming' },
  { title: '数据导出', description: '导出你的简历、面试记录等个人数据（后续支持）', icon: Download, status: 'upcoming' }
]

async function loadProfile() {
  if (!userStore.isLoggedIn) {
    return
  }

  loading.value = true
  errorMessage.value = ''

  try {
    const userInfo = await getCurrentUser()
    user.value = userInfo
  } catch (error) {
    console.error('加载个人中心失败:', error)
    errorMessage.value = '个人中心加载失败，请稍后重试'
    ElMessage.error(errorMessage.value)
  } finally {
    loading.value = false
  }
}

function formatDateTime(dateStr, showYear = false) {
  if (!dateStr) return '-'
  return formatShanghaiDateTime(dateStr, {
    year: showYear ? 'numeric' : undefined,
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit'
  })
}

function validateNewPassword(rule, value, callback) {
  if (!value) {
    callback(new Error('请输入新密码'))
  } else if (value.length < 6) {
    callback(new Error('密码长度不能少于6位'))
  } else if (value.length > 64) {
    callback(new Error('密码长度不能超过64位'))
  } else if (newPasswordTypeCount.value < 2) {
    callback(new Error('密码需至少包含两种字符类型'))
  } else {
    callback()
  }
}

function validateConfirmPassword(rule, value, callback) {
  if (!value) {
    callback(new Error('请再次输入新密码'))
  } else if (value !== passwordForm.newPassword) {
    callback(new Error('两次输入的密码不一致'))
  } else {
    callback()
  }
}

function resetPasswordForm() {
  passwordForm.currentPassword = ''
  passwordForm.newPassword = ''
  passwordForm.confirmPassword = ''
  passwordFormRef.value?.clearValidate()
}

function openPasswordDialog() {
  resetPasswordForm()
  showPasswordDialog.value = true
}

function handlePasswordDialogClosed() {
  resetPasswordForm()
}

async function submitPasswordChange() {
  if (!passwordFormRef.value) return

  await passwordFormRef.value.validate()
  changingPassword.value = true

  try {
    const response = await changePassword({
      current_password: passwordForm.currentPassword,
      new_password: passwordForm.newPassword,
      confirm_password: passwordForm.confirmPassword
    })
    ElMessage.success(response.message || '密码修改成功，请重新登录。')
    showPasswordDialog.value = false
    userStore.logout()
    router.push({ path: '/login', query: { redirect: getSafeRedirect('/profile') } })
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '密码修改失败，请稍后重试')
  } finally {
    changingPassword.value = false
  }
}

function openCategoryModal() {
  if (categoryModalRef.value) {
    categoryModalRef.value.reset()
  }
  showCategoryModal.value = true
}

async function handleCategorySelected() {
  await loadProfile()
}

onMounted(() => {
  loadProfile()
})
</script>

<template>
  <div
    v-loading="loading"
    class="profile-view"
  >
    <template v-if="userStore.isLoggedIn">
      <section class="profile-header glass-card">
        <div class="profile-summary">
          <el-avatar
            :size="88"
            :src="avatarUrl"
          />

          <div class="profile-copy">
            <div class="profile-badge">
              <el-icon><User /></el-icon>
              <span>{{ roleLabel }}</span>
            </div>
            <h1>{{ userDisplayName }}</h1>
            <p>管理你的账号资料、职业方向与偏好设置。</p>
          </div>
        </div>

        <el-button
          :icon="Refresh"
          @click="loadProfile"
        >
          刷新数据
        </el-button>
      </section>

      <el-alert
        v-if="errorMessage"
        :title="errorMessage"
        type="error"
        show-icon
        :closable="false"
      />

      <section class="content-grid">
        <article class="info-panel glass-card">
          <div class="section-header">
            <div>
              <h2>账户信息</h2>
              <p>当前登录账号的真实资料信息。</p>
            </div>
          </div>

          <div class="info-list">
            <div
              v-for="field in profileFields"
              :key="field.label"
              class="info-row"
            >
              <span class="info-label">{{ field.label }}</span>
              <div class="info-value-wrapper">
                <strong class="info-value">{{ field.value }}</strong>
                <el-button
                  v-if="field.isCategory"
                  type="primary"
                  text
                  size="small"
                  @click="openCategoryModal"
                >
                  <el-icon><Edit /></el-icon>
                  修改
                </el-button>
              </div>
            </div>
          </div>
        </article>

        <article class="settings-panel glass-card">
          <div class="section-header">
            <div>
              <h2>偏好与设置</h2>
              <p>管理账号偏好、通知与隐私相关选项。</p>
            </div>
          </div>

          <div class="settings-list">
            <div class="settings-row">
              <div class="settings-main">
                <div class="settings-icon">
                  <el-icon :size="20">
                    <Edit />
                  </el-icon>
                </div>
                <div>
                  <strong>职业方向</strong>
                  <span>当前方向：{{ categoryLabel }}</span>
                </div>
              </div>
              <el-button
                type="primary"
                text
                size="small"
                @click="openCategoryModal"
              >
                修改
              </el-button>
            </div>

            <div class="settings-row">
              <div class="settings-main">
                <div class="settings-icon">
                  <el-icon :size="20">
                    <Bell />
                  </el-icon>
                </div>
                <div>
                  <strong>通知偏好</strong>
                  <span>面试提醒与系统通知（后续支持）</span>
                </div>
              </div>
              <el-tag
                type="info"
                size="small"
              >
                即将上线
              </el-tag>
            </div>

            <div class="settings-row">
              <div class="settings-main">
                <div class="settings-icon">
                  <el-icon :size="20">
                    <Lock />
                  </el-icon>
                </div>
                <div>
                  <strong>隐私与安全</strong>
                  <span>数据可见性与隐私选项（后续支持）</span>
                </div>
              </div>
              <el-tag
                type="info"
                size="small"
              >
                即将上线
              </el-tag>
            </div>

            <div class="settings-row">
              <div class="settings-main">
                <div class="settings-icon">
                  <el-icon :size="20">
                    <Setting />
                  </el-icon>
                </div>
                <div>
                  <strong>账号安全</strong>
                  <span>修改登录密码，需要输入当前密码</span>
                </div>
              </div>
              <el-button
                type="primary"
                text
                size="small"
                @click="openPasswordDialog"
              >
                修改密码
              </el-button>
            </div>
          </div>
        </article>

        <article class="completeness-panel glass-card">
          <div class="section-header">
            <div>
              <h2>资料完整度</h2>
              <p>完善资料有助于系统提供更精准的推荐。</p>
            </div>
          </div>
          <div class="completeness-summary">
            <el-progress
              :percentage="completenessPercent"
              :stroke-width="10"
              status="success"
              class="completeness-progress"
            />
            <span class="completeness-percent">{{ completenessPercent }}%</span>
          </div>
          <div class="completeness-list">
            <div
              v-for="item in completenessItems"
              :key="item.label"
              class="completeness-row"
              :class="{ 'is-done': item.done }"
            >
              <el-icon
                :size="16"
                class="completeness-check"
              >
                <CircleCheckFilled v-if="item.done" />
                <CircleCheck v-else />
              </el-icon>
              <span class="completeness-name">{{ item.label }}</span>
            </div>
          </div>
        </article>

        <article class="career-panel glass-card">
          <div class="section-header">
            <div>
              <h2>职业方向说明</h2>
              <p>当前选择的职业方向及其对应的能力侧重。</p>
            </div>
          </div>
          <div class="career-body">
            <div class="career-badge">
              <el-icon :size="20">
                <User />
              </el-icon>
              <span>{{ categoryLabel }}</span>
            </div>
            <p class="career-description">
              {{ careerDescription }}
            </p>
            <el-button
              type="primary"
              text
              size="small"
              @click="openCategoryModal"
            >
              <el-icon><Edit /></el-icon>
              修改职业方向
            </el-button>
          </div>
        </article>
      </section>

      <section class="security-section glass-card">
        <div class="section-header">
          <div>
            <h2>安全与隐私</h2>
            <p>管理账号安全选项与数据隐私设置。</p>
          </div>
        </div>
        <div class="security-grid">
          <div
            v-for="item in securityItems"
            :key="item.title"
            class="security-card"
            :class="{ 'is-upcoming': item.status === 'upcoming' }"
          >
            <div class="security-icon">
              <el-icon :size="20">
                <component :is="item.icon" />
              </el-icon>
            </div>
            <div class="security-body">
              <strong>{{ item.title }}</strong>
              <p>{{ item.description }}</p>
            </div>
            <el-tag
              v-if="item.status === 'upcoming'"
              type="info"
              size="small"
            >
              即将上线
            </el-tag>
            <el-button
              v-else
              type="primary"
              text
              size="small"
              @click="openPasswordDialog"
            >
              管理
              <el-icon><ArrowRight /></el-icon>
            </el-button>
          </div>
        </div>
      </section>


      <el-dialog
        v-model="showPasswordDialog"
        title="修改密码"
        width="420px"
        class="password-dialog"
        @closed="handlePasswordDialogClosed"
      >
        <el-form
          ref="passwordFormRef"
          :model="passwordForm"
          :rules="passwordRules"
          label-position="top"
          @submit.prevent="submitPasswordChange"
        >
          <el-form-item
            label="当前密码"
            prop="currentPassword"
          >
            <el-input
              v-model="passwordForm.currentPassword"
              name="current_password"
              type="password"
              autocomplete="current-password"
              show-password
            />
          </el-form-item>

          <el-form-item
            label="新密码"
            prop="newPassword"
          >
            <el-input
              v-model="passwordForm.newPassword"
              name="new_password"
              type="password"
              autocomplete="new-password"
              show-password
            />
          </el-form-item>

          <p class="password-requirement-note">
            密码要求：6-64位，至少包含小写字母、大写字母、数字、特殊字符中的两种。
          </p>

          <div
            v-if="passwordForm.newPassword"
            class="password-rules-hints"
          >
            <span>{{ newPasswordHasLower ? '✓' : '○' }} 小写字母</span>
            <span>{{ newPasswordHasUpper ? '✓' : '○' }} 大写字母</span>
            <span>{{ newPasswordHasNumber ? '✓' : '○' }} 数字</span>
            <span>{{ newPasswordHasSpecial ? '✓' : '○' }} 特殊字符</span>
            <span>{{ newPasswordHasMinLength ? '✓' : '○' }} 至少6位</span>
            <span>{{ newPasswordHasMaxLength ? '✓' : '○' }} 最多64位</span>
          </div>

          <el-form-item
            label="确认新密码"
            prop="confirmPassword"
          >
            <el-input
              v-model="passwordForm.confirmPassword"
              name="confirm_password"
              type="password"
              autocomplete="new-password"
              show-password
            />
          </el-form-item>
        </el-form>

        <template #footer>
          <el-button @click="showPasswordDialog = false">
            取消
          </el-button>
          <el-button
            type="primary"
            :loading="changingPassword"
            @click="submitPasswordChange"
          >
            确认修改
          </el-button>
        </template>
      </el-dialog>

      <CategorySelectionModal
        ref="categoryModalRef"
        v-model:visible="showCategoryModal"
        :current-category="user?.category"
        @category-selected="handleCategorySelected"
      />
    </template>

    <template v-else>
      <section class="guest-card glass-card">
        <div class="guest-icon">
          <el-icon :size="48">
            <User />
          </el-icon>
        </div>
        <h2>登录查看个人资料和偏好设置</h2>
        <p>登录后可管理账号信息、职业方向与安全选项。</p>
        <div class="guest-actions">
          <el-button
            type="primary"
            size="large"
            @click="router.push({ path: '/login', query: { redirect: getSafeRedirect('/profile') } })"
          >
            登录
          </el-button>
          <el-button
            size="large"
            @click="router.push('/register')"
          >
            注册
          </el-button>
        </div>
      </section>
    </template>
  </div>
</template>

<style lang="scss" scoped>
.profile-view {
  display: flex;
  flex-direction: column;
  gap: var(--space-xl);
}

.profile-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-lg);
  padding: var(--space-xl);

  @media (max-width: $breakpoint-md) {
    flex-direction: column;
    align-items: flex-start;
  }
}

.profile-summary {
  display: flex;
  align-items: center;
  gap: var(--space-lg);

  @media (max-width: $breakpoint-sm) {
    flex-direction: column;
    align-items: flex-start;
  }
}

.profile-copy {
  display: flex;
  flex-direction: column;
  gap: var(--space-xs);

  h1 {
    margin: 0;
    font-size: $font-size-2xl;
    color: var(--color-text);
  }

  p {
    margin: 0;
    color: var(--color-text-muted);
    line-height: $line-height-relaxed;
    max-width: 720px;
  }
}

.profile-badge {
  display: inline-flex;
  align-items: center;
  gap: var(--space-xs);
  width: fit-content;
  padding: 6px 12px;
  border-radius: 999px;
  background: rgba(37, 99, 235, 0.12);
  color: var(--color-primary);
  font-size: $font-size-sm;
  font-weight: $font-weight-medium;
}



.content-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.2fr);
  gap: var(--space-lg);

  @media (max-width: $breakpoint-lg) {
    grid-template-columns: 1fr;
  }
}

.info-panel,
.settings-panel {
  padding: var(--space-xl);
}

.section-header {
  margin-bottom: var(--space-lg);

  h2 {
    margin: 0 0 4px;
    font-size: $font-size-xl;
    color: var(--color-text);
  }

  p {
    margin: 0;
    color: var(--color-text-muted);
    font-size: $font-size-sm;
  }
}

.info-list,
.settings-list {
  display: flex;
  flex-direction: column;
  gap: var(--space-sm);
}

.info-row,
.settings-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-md);
  padding: var(--space-md) var(--space-lg);
  border: 1px solid var(--color-border);
  border-radius: $radius-xl;
  background: rgba(255, 255, 255, 0.72);
}

.info-label {
  color: var(--color-text-muted);
  font-size: $font-size-sm;
}

.info-value-wrapper {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
}

.info-value {
  color: var(--color-text);
  text-align: right;
}

.settings-main {
  display: flex;
  align-items: center;
  gap: var(--space-md);

  .settings-icon {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 40px;
    height: 40px;
    border-radius: $radius-lg;
    background: rgba(37, 99, 235, 0.1);
    color: var(--color-primary);
    flex-shrink: 0;
  }

  strong {
    display: block;
    color: var(--color-text);
    margin-bottom: 2px;
  }

  span {
    color: var(--color-text-muted);
    font-size: $font-size-sm;
  }
}

.completeness-panel,
.career-panel,
.security-section {
  padding: var(--space-xl);
}

.completeness-summary {
  display: flex;
  align-items: center;
  gap: var(--space-md);
  margin-bottom: var(--space-lg);
}

.completeness-progress {
  flex: 1;
}

.completeness-percent {
  font-size: $font-size-xl;
  font-weight: $font-weight-bold;
  color: var(--color-primary);
  white-space: nowrap;
}

.completeness-list {
  display: flex;
  flex-direction: column;
  gap: var(--space-sm);
}

.completeness-row {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  padding: var(--space-sm) var(--space-md);
  border-radius: $radius-lg;
  background: rgba(255, 255, 255, 0.72);
  border: 1px solid var(--color-border);

  &.is-done {
    border-color: rgba(16, 185, 129, 0.25);
    background: rgba(16, 185, 129, 0.04);
  }
}

.completeness-check {
  color: var(--color-text-muted);
  flex-shrink: 0;

  .is-done & {
    color: $color-success;
  }
}

.completeness-name {
  color: var(--color-text);
  font-size: $font-size-sm;

  .is-done & {
    color: var(--color-text-muted);
  }
}

.career-body {
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
}

.career-badge {
  display: inline-flex;
  align-items: center;
  gap: var(--space-xs);
  width: fit-content;
  padding: 6px 12px;
  border-radius: 999px;
  background: rgba(37, 99, 235, 0.12);
  color: var(--color-primary);
  font-size: $font-size-sm;
  font-weight: $font-weight-medium;
}

.career-description {
  margin: 0;
  color: var(--color-text-muted);
  font-size: $font-size-sm;
  line-height: $line-height-relaxed;
}

.security-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--space-lg);

  @media (max-width: $breakpoint-lg) {
    grid-template-columns: 1fr;
  }
}

.security-card {
  display: flex;
  align-items: flex-start;
  gap: var(--space-md);
  padding: var(--space-lg);
  border: 1px solid var(--color-border);
  border-radius: $radius-xl;
  background: rgba(255, 255, 255, 0.72);

  &.is-upcoming {
    opacity: 0.8;
  }
}

.security-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  border-radius: $radius-lg;
  background: rgba(37, 99, 235, 0.1);
  color: var(--color-primary);
  flex-shrink: 0;
}

.security-body {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 4px;

  strong {
    color: var(--color-text);
  }

  p {
    margin: 0;
    color: var(--color-text-muted);
    font-size: $font-size-sm;
    line-height: $line-height-relaxed;
  }
}


.password-requirement-note {
  margin: -4px 0 var(--space-md);
  color: var(--color-text-muted);
  font-size: $font-size-sm;
  line-height: $line-height-relaxed;
}

.password-rules-hints {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-xs) var(--space-sm);
  margin: 0 0 var(--space-md);

  span {
    padding: 4px 8px;
    border-radius: 999px;
    background: rgba(37, 99, 235, 0.08);
    color: var(--color-text-muted);
    font-size: $font-size-xs;
  }
}

.guest-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: var(--space-lg);
  padding: var(--space-3xl) var(--space-xl);
  text-align: center;
  min-height: 400px;

  h2 {
    margin: 0;
    font-size: $font-size-2xl;
    color: var(--color-text);
  }

  p {
    margin: 0;
    color: var(--color-text-muted);
    font-size: $font-size-base;
    line-height: $line-height-relaxed;
    max-width: 420px;
  }
}

.guest-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 80px;
  height: 80px;
  border-radius: 50%;
  background: rgba(37, 99, 235, 0.1);
  color: var(--color-primary);
}

.guest-actions {
  display: flex;
  align-items: center;
  gap: var(--space-md);
  margin-top: var(--space-sm);
}
</style>
