<template>
  <div class="auth-page">
    <!-- 背景层 -->
    <div class="bg-layer">
      <div class="bg-noise" />
      <div class="bg-grid" />
      <div class="bg-blob blob-1" />
      <div class="bg-blob blob-2" />
      <div class="bg-blob blob-3" />
    </div>

    <div class="auth-card-wrapper">
      <div class="auth-card entrance" style="animation-delay: 0.3s">
        <div class="card-inner-glow" />
        <div class="auth-header">
          <div
            class="logo-wrapper entrance"
            style="animation-delay: 0.4s"
          >
            <el-icon
              class="logo-icon"
              :size="36"
              color="#4F46E5"
            >
              <Briefcase />
            </el-icon>
          </div>
          <h1
            class="title entrance"
            style="animation-delay: 0.5s"
          >
            找回密码
          </h1>
          <p
            class="subtitle entrance"
            style="animation-delay: 0.6s"
          >
            输入注册邮箱，我们会发送密码重置邮件。
          </p>
        </div>

        <el-alert
          v-if="successMessage"
          :title="successMessage"
          type="success"
          show-icon
          :closable="false"
          class="status-alert entrance"
          style="animation-delay: 0.7s"
        />

        <el-alert
          v-else-if="errorMessage"
          :title="errorMessage"
          type="error"
          show-icon
          :closable="false"
          class="status-alert entrance"
          style="animation-delay: 0.7s"
        />

        <el-form
          ref="formRef"
          :model="form"
          :rules="rules"
          class="auth-form"
          @submit.prevent="handleSubmit"
        >
          <div class="input-group">
            <label class="input-label">邮箱地址</label>
            <el-form-item prop="email">
              <el-input
                v-model="form.email"
                name="email"
                type="email"
                autocomplete="email"
                inputmode="email"
                :spellcheck="false"
                placeholder="请输入邮箱"
                size="large"
                :prefix-icon="Message"
                clearable
              />
            </el-form-item>
          </div>

          <el-form-item>
            <button
              type="submit"
              class="submit-button"
              :disabled="loading"
            >
              <span
                v-if="loading"
                class="btn-loading"
              />
              <span>{{ loading ? '发送中…' : '发送重置邮件' }}</span>
            </button>
          </el-form-item>
        </el-form>

        <div
          v-if="isDevMode && resetUrl"
          class="dev-link-panel entrance"
          style="animation-delay: 0.8s"
        >
          <p class="dev-link-title">
            开发环境重置链接
          </p>
          <el-input
            :model-value="resetUrl"
            readonly
          >
            <template #append>
              <el-button @click="copyResetUrl">
                复制
              </el-button>
            </template>
          </el-input>
          <el-button
            type="success"
            plain
            class="open-link-button"
            @click="openResetUrl"
          >
            打开重置页面
          </el-button>
        </div>

        <div class="auth-footer entrance" style="animation-delay: 0.9s">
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
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Message, Briefcase } from '@element-plus/icons-vue'
import { forgotPassword } from '@/api/auth'

const formRef = ref(null)
const loading = ref(false)
const successMessage = ref('')
const errorMessage = ref('')
const resetUrl = ref('')
const isDevMode = import.meta.env.DEV

const form = reactive({
  email: ''
})

const validateEmail = (rule, value, callback) => {
  if (!value) {
    callback(new Error('请输入邮箱'))
  } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)) {
    callback(new Error('请输入有效的邮箱地址'))
  } else {
    callback()
  }
}

const rules = {
  email: [
    { required: true, validator: validateEmail, trigger: 'blur' }
  ]
}

async function handleSubmit() {
  if (!formRef.value) return

  try {
    await formRef.value.validate()
  } catch {
    return
  }

  loading.value = true
  successMessage.value = ''
  errorMessage.value = ''
  resetUrl.value = ''

  try {
    const data = await forgotPassword(form.email)
    successMessage.value = data.message
    resetUrl.value = data.reset_url || ''
  } catch (error) {
    errorMessage.value = error.response?.data?.detail || '发送重置邮件失败，请稍后重试'
  } finally {
    loading.value = false
  }
}

async function copyResetUrl() {
  if (!resetUrl.value) return

  await navigator.clipboard.writeText(resetUrl.value)
  ElMessage.success('重置链接已复制')
}

function openResetUrl() {
  if (!resetUrl.value) return
  window.open(resetUrl.value, '_self')
}
</script>

<style lang="scss" scoped>
/* ========== 全局变量 ========== */
$text-dark: #0f172a;
$text-muted: #64748b;

/* ========== 页面容器 ========== */
.auth-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;
  overflow: hidden;
  background: linear-gradient(135deg, #f8fafc 0%, #f0f4f8 50%, #f5f3ff 100%);
}

/* ========== 背景层 ========== */
.bg-layer {
  position: absolute;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  overflow: hidden;
}

/* 噪点纹理 */
.bg-noise {
  position: absolute;
  inset: 0;
  background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
  background-size: 128px 128px;
  opacity: 0.03;
  pointer-events: none;
  mix-blend-mode: overlay;
}

/* 网格点阵 */
.bg-grid {
  position: absolute;
  inset: 0;
  background-image:
    radial-gradient(circle at center, rgba(99, 102, 241, 0.12) 1px, transparent 1px);
  background-size: 40px 40px;
  mask-image: radial-gradient(ellipse at center, black 30%, transparent 80%);
  -webkit-mask-image: radial-gradient(ellipse at center, black 30%, transparent 80%);
}

/* 漂移色块 */
.bg-blob {
  position: absolute;
  border-radius: 50%;
  filter: blur(80px);
  opacity: 0.45;
  will-change: transform;

  &.blob-1 {
    width: 600px;
    height: 600px;
    background: linear-gradient(135deg, #818cf8, #c084fc);
    top: -15%;
    left: -10%;
    animation: blob-float-1 20s ease-in-out infinite;
  }

  &.blob-2 {
    width: 500px;
    height: 500px;
    background: linear-gradient(135deg, #67e8f9, #3b82f6);
    top: 20%;
    right: -10%;
    animation: blob-float-2 25s ease-in-out infinite;
  }

  &.blob-3 {
    width: 450px;
    height: 450px;
    background: linear-gradient(135deg, #a78bfa, #f472b6);
    bottom: -15%;
    left: 30%;
    animation: blob-float-3 22s ease-in-out infinite;
  }
}

@keyframes blob-float-1 {
  0%, 100% { transform: translate(0, 0) scale(1); }
  33% { transform: translate(60px, 40px) scale(1.05); }
  66% { transform: translate(-30px, 60px) scale(0.95); }
}

@keyframes blob-float-2 {
  0%, 100% { transform: translate(0, 0) scale(1); }
  33% { transform: translate(-50px, -30px) scale(1.08); }
  66% { transform: translate(40px, -50px) scale(0.92); }
}

@keyframes blob-float-3 {
  0%, 100% { transform: translate(0, 0) scale(1); }
  50% { transform: translate(30px, -40px) scale(1.06); }
}

/* ========== 入场动画 ========== */
.entrance {
  opacity: 0;
  transform: translateY(24px);
  animation: entrance-anim 0.7s cubic-bezier(0.16, 1, 0.3, 1) forwards;
}

@keyframes entrance-anim {
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

/* ========== 卡片容器 ========== */
.auth-card-wrapper {
  width: 100%;
  max-width: 460px;
  padding: 48px 24px;
  position: relative;
  z-index: 1;
}

.auth-card {
  width: 100%;
  padding: 44px 40px;
  background: linear-gradient(
    180deg,
    rgba(245, 248, 255, 0.45) 0%,
    rgba(240, 245, 255, 0.25) 100%
  );
  backdrop-filter: blur(48px) saturate(160%);
  -webkit-backdrop-filter: blur(48px) saturate(160%);
  border: 1.5px solid rgba(255, 255, 255, 0.7);
  border-top: 2.5px solid rgba(255, 255, 255, 0.98);
  border-bottom: 1px solid rgba(255, 255, 255, 0.4);
  border-radius: 24px;
  box-shadow:
    inset 0 1px 2px rgba(255, 255, 255, 0.9),
    inset 0 -2px 4px rgba(0, 0, 0, 0.04),
    0 8px 16px rgba(0, 0, 0, 0.04),
    0 24px 48px rgba(0, 0, 0, 0.06),
    0 48px 80px rgba(0, 0, 0, 0.1);
  position: relative;
  overflow: hidden;

  /* 玻璃边缘高光 + 厚度折射 */
  &::after {
    content: '';
    position: absolute;
    inset: 0;
    border-radius: 24px;
    pointer-events: none;
    box-shadow:
      inset 0 2px 0 rgba(255, 255, 255, 0.98),
      inset 0 -1.5px 0 rgba(0, 0, 0, 0.06),
      inset 0 0 12px rgba(255, 255, 255, 0.3);
  }

  /* 玻璃内发光 */
  .card-inner-glow {
    position: absolute;
    inset: 1px;
    border-radius: 23px;
    background: radial-gradient(
      ellipse at 50% 0%,
      rgba(255, 255, 255, 0.25) 0%,
      transparent 60%
    );
    pointer-events: none;
    mix-blend-mode: overlay;
  }
}

/* ========== 头部区域 ========== */
.auth-header {
  text-align: center;
  margin-bottom: 32px;
}

.logo-wrapper {
  width: 56px;
  height: 56px;
  margin: 0 auto 28px;
  background: linear-gradient(135deg, rgba(255, 255, 255, 0.9), rgba(255, 255, 255, 0.6));
  border-radius: 16px;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow:
    0 2px 4px rgba(0, 0, 0, 0.04),
    0 8px 16px rgba(79, 70, 229, 0.1);
  border: 1px solid rgba(255, 255, 255, 0.6);
  backdrop-filter: blur(10px);
}

.logo-icon {
  color: #4F46E5;
}

.title {
  font-size: 26px;
  font-weight: 700;
  color: $text-dark;
  margin: 0 0 8px;
  letter-spacing: -0.3px;
}

.subtitle {
  font-size: 14px;
  color: $text-muted;
  margin: 0;
}

/* ========== 状态提示 ========== */
.status-alert {
  margin-bottom: 20px;
}

/* ========== 输入框组 ========== */
.input-group {
  margin-bottom: 20px;

  :deep(.el-form-item) {
    margin-bottom: 0;
  }
}

.input-label {
  display: block;
  font-size: 13px;
  font-weight: 500;
  color: #475569;
  margin-bottom: 6px;
  padding-left: 2px;
}

.auth-form {
  :deep(.el-input__wrapper) {
    padding: 8px 16px 8px 20px;
    border-radius: 12px;
    background: rgba(255, 255, 255, 0.7);
    border: 1px solid rgba(148, 163, 184, 0.25);
    box-shadow: inset 0 1px 2px rgba(0, 0, 0, 0.02);
    transition: all 0.25s cubic-bezier(0.16, 1, 0.3, 1);

    &:hover {
      border-color: rgba(99, 102, 241, 0.4);
      background: rgba(255, 255, 255, 0.85);
    }

    &.is-focus {
      border-color: #6366f1;
      background: rgba(255, 255, 255, 0.95);
      box-shadow:
        inset 0 1px 2px rgba(0, 0, 0, 0.02),
        0 0 0 4px rgba(99, 102, 241, 0.08);
    }
  }

  :deep(.el-input__inner) {
    height: 44px;
    font-size: 15px;
    color: $text-dark;
    background: transparent;

    &::placeholder {
      color: #94a3b8;
    }
  }

  :deep(.el-input__prefix) {
    color: #94a3b8;
    transition: color 0.25s ease;
  }

  :deep(.el-input__wrapper.is-focus .el-input__prefix) {
    color: #6366f1;
  }
}

/* ========== 提交按钮 ========== */
.submit-button {
  width: 100%;
  height: 50px;
  font-size: 15px;
  font-weight: 600;
  border-radius: 12px;
  border: none;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  position: relative;
  overflow: hidden;
  color: white;
  letter-spacing: 3px;
  background: linear-gradient(
    135deg,
    #2563eb 0%,
    #4f46e5 25%,
    #7c3aed 50%,
    #4f46e5 75%,
    #2563eb 100%
  );
  background-size: 300% 300%;
  box-shadow:
    0 4px 14px rgba(79, 70, 229, 0.35),
    inset 0 1px 1px rgba(255, 255, 255, 0.2);
  transition: all 0.3s cubic-bezier(0.16, 1, 0.3, 1);
  will-change: transform, background-position;

  &:hover:not(:disabled) {
    transform: translateY(-2px);
    box-shadow:
      0 8px 24px rgba(79, 70, 229, 0.45),
      inset 0 1px 1px rgba(255, 255, 255, 0.25);
    background-position: 100% 50%;
  }

  &:active:not(:disabled) {
    transform: translateY(0) scale(0.98);
    box-shadow:
      0 2px 8px rgba(79, 70, 229, 0.3),
      inset 0 1px 1px rgba(255, 255, 255, 0.15);
  }

  &:disabled {
    opacity: 0.7;
    cursor: not-allowed;
  }
}

/* 加载动画 */
.btn-loading {
  display: inline-block;
  width: 20px;
  height: 20px;
  border: 2px solid rgba(255, 255, 255, 0.3);
  border-top-color: white;
  border-radius: 50%;
  animation: btn-spin 0.8s linear infinite;
}

@keyframes btn-spin {
  to { transform: rotate(360deg); }
}

/* ========== 开发环境面板 ========== */
.dev-link-panel {
  margin-top: 8px;
  padding: 16px;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.5);
  border: 1px solid rgba(148, 163, 184, 0.15);
  backdrop-filter: blur(12px);
}

.dev-link-title {
  margin: 0 0 12px;
  font-size: 14px;
  color: #475569;
  font-weight: 600;
}

.open-link-button {
  margin-top: 12px;
  width: 100%;
}

/* ========== 底部链接 ========== */
.auth-footer {
  margin-top: 28px;
  padding-top: 24px;
  border-top: 1px solid rgba(148, 163, 184, 0.2);
  text-align: center;
}

.footer-link {
  color: #6366f1;
  text-decoration: none;
  font-size: 14px;
  font-weight: 600;
  transition: all 0.2s ease;
  position: relative;

  &::after {
    content: '';
    position: absolute;
    bottom: -2px;
    left: 0;
    width: 0;
    height: 1.5px;
    background: linear-gradient(90deg, #6366f1, #8b5cf6);
    transition: width 0.3s ease;
  }

  &:hover {
    color: #4f46e5;

    &::after {
      width: 100%;
    }
  }
}

.footer-divider {
  color: #cbd5e1;
  margin: 0 6px;
}

/* ========== 响应式 ========== */
@media (max-width: 900px) {
  .auth-card-wrapper {
    padding: 24px;
  }

  .auth-card {
    max-width: 100%;
    padding: 32px 24px;
  }

  .bg-blob {
    opacity: 0.2;
  }
}

@media (max-width: 480px) {
  .title {
    font-size: 22px;
  }

  .auth-card {
    border-radius: 20px;
  }
}
</style>
