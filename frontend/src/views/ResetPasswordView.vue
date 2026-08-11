<template>
  <div class="auth-container">
    <div class="background-decoration">
      <div class="glass-blob blob-1"></div>
      <div class="glass-blob blob-2"></div>
      <div class="glass-blob blob-3"></div>
    </div>

    <div class="auth-card">
      <div class="auth-header">
        <div class="logo-wrapper">
          <el-icon
            class="logo-icon"
            :size="40"
          >
            <Briefcase />
          </el-icon>
        </div>
        <h1 class="title">
          重置密码
        </h1>
        <p class="subtitle">
          请设置您的新密码
        </p>
      </div>

      <el-alert
        v-if="tokenMissing"
        title="重置链接缺少 token，请重新生成。"
        type="error"
        show-icon
        :closable="false"
        class="status-alert"
      />

      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        class="auth-form"
        @submit.prevent="handleSubmit"
      >
        <el-form-item prop="password">
          <el-input
            v-model="form.password"
            name="password"
            type="password"
            autocomplete="new-password"
            placeholder="请输入新密码"
            size="large"
            :prefix-icon="Lock"
            show-password
            @input="updatePasswordStrength"
          />
        </el-form-item>

        <el-form-item v-if="form.password">
          <div class="password-strength-panel">
            <div class="password-strength-header">
              <span>密码强度</span>
              <span :style="{ color: passwordStrength.color, fontWeight: 600 }">{{ strengthText }}</span>
            </div>

            <el-progress
              :percentage="passwordStrength.percentage"
              :color="passwordStrength.color"
              :show-text="false"
              :stroke-width="6"
            />
            <div class="password-rules-hints">
              <span :class="{ 'rule-met': hasMinLength }">
                <span class="rule-icon">{{ hasMinLength ? '✓' : '✕' }}</span>
                至少6位
              </span>
              <span :class="{ 'rule-met': passwordTypeCount >= 2 }">
                <span class="rule-icon">{{ passwordTypeCount >= 2 ? '✓' : '✕' }}</span>
                至少包含两种字符类型
              </span>
            </div>
          </div>
        </el-form-item>

        <el-form-item prop="confirmPassword">
          <el-input
            v-model="form.confirmPassword"
            name="confirm_password"
            type="password"
            autocomplete="new-password"
            placeholder="确认新密码"
            size="large"
            :prefix-icon="Lock"
            show-password
          />
        </el-form-item>

        <el-form-item>
          <el-button
            type="primary"
            size="large"
            :loading="loading"
            :disabled="tokenMissing"
            class="primary-button"
            native-type="submit"
          >
            {{ loading ? '重置中…' : '确认重置密码' }}
          </el-button>
        </el-form-item>
      </el-form>

      <div class="auth-footer">
        <router-link
          to="/login"
          class="footer-link"
        >
          返回登录
        </router-link>
        <span class="footer-divider"> · </span>
        <router-link
          to="/register"
          class="footer-link"
        >
          创建账号
        </router-link>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Lock, Briefcase } from '@element-plus/icons-vue'
import { resetPassword } from '@/api/auth'

const route = useRoute()
const router = useRouter()
const formRef = ref(null)
const loading = ref(false)

const form = reactive({
  password: '',
  confirmPassword: ''
})

const passwordStrength = reactive({
  score: 0,
  percentage: 0,
  color: '#D1D5DB'
})

const token = computed(() => {
  const value = route.query.token
  return typeof value === 'string' ? value : ''
})

const tokenMissing = computed(() => !token.value)

const hasLower = computed(() => /[a-z]/.test(form.password))
const hasUpper = computed(() => /[A-Z]/.test(form.password))
const hasNumber = computed(() => /[0-9]/.test(form.password))
const hasSpecial = computed(() => /[!@#$%^&*(),.?":{}|<>]/.test(form.password))
const hasMinLength = computed(() => form.password.length >= 6)
const hasMaxLength = computed(() => form.password.length <= 64)
const passwordTypeCount = computed(() => {
  return [hasLower.value, hasUpper.value, hasNumber.value, hasSpecial.value].filter(Boolean).length
})

const strengthText = computed(() => {
  if (!form.password) return ''
  if (passwordStrength.score <= 2) return '弱'
  if (passwordStrength.score <= 4) return '中'
  return '强'
})

function updatePasswordStrength() {
  const password = form.password
  let score = 0

  if (!password) {
    passwordStrength.score = 0
    passwordStrength.percentage = 0
    passwordStrength.color = '#D1D5DB'
    return
  }

  if (password.length >= 6) score++
  if (password.length >= 8) score++
  if (password.length >= 12) score++
  if (hasLower.value) score++
  if (hasUpper.value) score++
  if (hasNumber.value) score++
  if (hasSpecial.value) score++

  passwordStrength.score = score

  if (score <= 2) {
    passwordStrength.percentage = 33
    passwordStrength.color = '#EF4444'
  } else if (score <= 4) {
    passwordStrength.percentage = 66
    passwordStrength.color = '#F59E0B'
  } else {
    passwordStrength.percentage = 100
    passwordStrength.color = '#22C55E'
  }
}

const validatePassword = (rule, value, callback) => {
  if (!value) {
    callback(new Error('请输入新密码'))
  } else if (value.length < 6) {
    callback(new Error('密码长度不能少于6位'))
  } else if (value.length > 64) {
    callback(new Error('密码长度不能超过100位'))
  } else if (passwordTypeCount.value < 2) {
    callback(new Error('密码需至少包含两种字符类型'))
  } else {
    callback()
  }
}

const validateConfirmPassword = (rule, value, callback) => {
  if (!value) {
    callback(new Error('请再次输入新密码'))
  } else if (value !== form.password) {
    callback(new Error('两次输入的密码不一致'))
  } else {
    callback()
  }
}

const rules = {
  password: [
    { required: true, validator: validatePassword, trigger: 'blur' }
  ],
  confirmPassword: [
    { required: true, validator: validateConfirmPassword, trigger: 'blur' }
  ]
}

async function handleSubmit() {
  if (tokenMissing.value || !formRef.value) return

  try {
    await formRef.value.validate()
  } catch {
    return
  }

  loading.value = true

  try {
    const data = await resetPassword({
      token: token.value,
      password: form.password,
      confirm_password: form.confirmPassword
    })

    ElMessage.success(data.message)
    router.push('/login')
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '密码重置失败，请稍后重试')
  } finally {
    loading.value = false
  }
}
</script>

<style lang="scss" scoped>
.auth-container {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  position: relative;
  overflow: hidden;
}

.background-decoration {
  position: absolute;
  inset: 0;
  pointer-events: none;
}

.glass-blob {
  position: absolute;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.1);
  backdrop-filter: blur(40px);

  &.blob-1 {
    width: 400px;
    height: 400px;
    top: -100px;
    right: -100px;
    animation: float 8s ease-in-out infinite;
  }

  &.blob-2 {
    width: 300px;
    height: 300px;
    bottom: -50px;
    left: -50px;
    animation: float 6s ease-in-out infinite reverse;
  }

  &.blob-3 {
    width: 200px;
    height: 200px;
    top: 50%;
    left: 20%;
    animation: float 10s ease-in-out infinite;
  }
}

@keyframes float {
  0%, 100% {
    transform: translate(0, 0) scale(1);
  }
  50% {
    transform: translate(20px, -20px) scale(1.1);
  }
}

.auth-card {
  width: 100%;
  max-width: 460px;
  padding: 48px 40px;
  background: rgba(255, 255, 255, 0.92);
  backdrop-filter: blur(12px);
  border-radius: 24px;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.15);
  border: 1px solid rgba(255, 255, 255, 0.3);
  position: relative;
  z-index: 1;
}

.auth-header {
  text-align: center;
  margin-bottom: 32px;
}

.logo-wrapper {
  width: 72px;
  height: 72px;
  margin: 0 auto 16px;
  background: linear-gradient(135deg, #2563EB 0%, #3B82F6 100%);
  border-radius: 20px;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 8px 24px rgba(37, 99, 235, 0.3);
}

.logo-icon {
  color: #fff;
}

.title {
  font-size: 28px;
  font-weight: 700;
  color: #1E293B;
  margin: 0 0 8px;
}

.subtitle {
  font-size: 15px;
  color: #64748B;
  margin: 0;
}

.status-alert {
  margin-bottom: 20px;
}

.auth-form :deep(.el-form-item) {
  margin-bottom: 24px;
}

.password-strength-panel {
  width: 100%;
  padding: 12px;
  border-radius: 14px;
  background: #F8FAFC;
  border: 1px solid #E2E8F0;
}

.password-strength-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
  font-size: 13px;
  color: #64748B;
}

.password-rules-hints {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 10px;
  font-size: 12px;
  color: #94A3B8;

  > span {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 2px 8px;
    border-radius: 6px;
    background: rgba(148, 163, 184, 0.08);
    transition: all 0.25s ease;

    &.rule-met {
      color: #10B981;
      background: rgba(16, 185, 129, 0.08);

      .rule-icon {
        color: #10B981;
      }
    }
  }

  .rule-icon {
    font-size: 11px;
    transition: color 0.25s ease;
  }

  > span:not(.rule-met) .rule-icon {
    color: #EF4444;
  }
}

.auth-form :deep(.el-input__wrapper) {
  padding: 4px 16px;
  border-radius: 12px;
  border: 1px solid #E2E8F0;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
}

.auth-form :deep(.el-input__inner) {
  height: 44px;
  font-size: 15px;
}

.primary-button {
  width: 100%;
  height: 50px;
  font-size: 16px;
  font-weight: 600;
  border-radius: 12px;
  background: linear-gradient(135deg, #2563EB 0%, #3B82F6 100%);
  border: none;
}

.auth-footer {
  margin-top: 24px;
  text-align: center;
}

.footer-link {
  color: #2563EB;
  text-decoration: none;
  font-size: 14px;
}

.footer-divider {
  color: #CBD5E1;
  margin: 0 6px;
}
</style>
