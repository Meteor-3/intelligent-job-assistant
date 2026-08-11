<template>
  <div class="login-page">
    <!-- 背景层 -->
    <div class="bg-layer">
      <div class="bg-noise" />
      <div class="bg-grid" />
      <div class="bg-blob blob-1" />
      <div class="bg-blob blob-2" />
      <div class="bg-blob blob-3" />
    </div>

    <!-- 左侧品牌区 -->
    <div class="brand-side">
      <div class="brand-content">
        <div
          class="brand-logo entrance"
          style="animation-delay: 0.1s"
        >
          <el-icon
            :size="36"
            color="#4F46E5"
          >
            <Briefcase />
          </el-icon>
        </div>

        <h1
          class="brand-title entrance"
          style="animation-delay: 0.2s"
        >
          智能求职辅助
        </h1>
        <p
          class="brand-desc entrance"
          style="animation-delay: 0.3s"
        >
          AI 驱动的求职准备全流程，从简历到面试一站搞定
        </p>

        <div class="feature-cards">
          <div
            v-for="(card, index) in featureCards"
            :key="card.title"
            class="feature-card entrance"
            :style="{ animationDelay: `${0.4 + index * 0.1}s` }"
            @mousemove="(e) => handleCardTilt(e, index)"
            @mouseleave="() => resetCardTilt(index)"
          >
            <div
              class="feature-card-inner"
              :style="cardTransforms[index]"
            >
              <div class="card-icon">
                <el-icon
                  :size="22"
                  color="white"
                >
                  <component :is="card.icon" />
                </el-icon>
              </div>
              <div class="card-title">
                {{ card.title }}
              </div>
              <div class="card-desc">
                {{ card.desc }}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 右侧登录区 -->
    <div class="form-side">
      <div
        class="login-card entrance"
        style="animation-delay: 0.5s"
      >
        <div class="card-inner-glow" />
        <div class="login-header">
          <h2 class="login-title">
            欢迎回来
          </h2>
          <p class="login-subtitle">
            登录后继续你的求职准备
          </p>
        </div>

        <el-form
          ref="loginFormRef"
          :model="loginForm"
          :rules="loginRules"
          class="login-form"
          @submit.prevent="handleLogin"
        >
          <!-- 邮箱输入 -->
          <div class="input-group">
            <label class="input-label">邮箱地址</label>
            <el-form-item prop="email">
              <el-input
                v-model="loginForm.email"
                name="email"
                type="email"
                autocomplete="email"
                inputmode="email"
                :spellcheck="false"
                placeholder="请输入邮箱"
                size="large"
                :prefix-icon="Message"
              />
            </el-form-item>
          </div>

          <!-- 密码输入 -->
          <div class="input-group">
            <label class="input-label">登录密码</label>
            <el-form-item prop="password">
              <el-input
                v-model="loginForm.password"
                name="password"
                type="password"
                autocomplete="current-password"
                placeholder="请输入密码"
                size="large"
                :prefix-icon="Lock"
                show-password
              />
            </el-form-item>
          </div>

          <div class="forgot-password-row">
            <router-link
              to="/forgot-password"
              class="forgot-password-link"
            >
              忘记密码？
            </router-link>
          </div>

          <el-form-item>
            <button
              type="submit"
              class="login-button"
              :disabled="loading"
            >
              <span
                v-if="loading"
                class="btn-loading"
              />
              <span>{{ loading ? '登录中…' : '登录' }}</span>
            </button>
          </el-form-item>
        </el-form>

        <div class="login-footer">
          <span class="text-muted">还没有账号？</span>
          <router-link
            to="/register"
            class="register-link"
          >
            立即注册
          </router-link>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  Message,
  Lock,
  Briefcase,
  Document,
  ChatDotRound,
  TrendCharts
} from '@element-plus/icons-vue'
import { useUserStore } from '@/stores/user'
import { getSafeRedirect } from '@/utils/auth-redirect'

const router = useRouter()
const route = useRoute()
const userStore = useUserStore()

onMounted(() => {
  if (userStore.isLoggedIn) {
    const redirect = getSafeRedirect(route.query.redirect)
    router.push(redirect)
  }
})

const loginFormRef = ref(null)

const loginForm = reactive({
  email: '',
  password: ''
})

const loading = ref(false)

// 功能卡片数据 —— 使用组件引用而非字符串
const featureCards = [
  { icon: Document, title: '简历解析', desc: 'AI 自动提取关键信息' },
  { icon: Briefcase, title: '岗位匹配', desc: '智能推荐合适职位' },
  { icon: ChatDotRound, title: '模拟面试', desc: '真实场景实战演练' },
  { icon: TrendCharts, title: '数据复盘', desc: '可视化成长报告' }
]

// 3D 卡片倾斜
const cardTransforms = ref(featureCards.map(() => ({})))

function handleCardTilt(event, index) {
  const card = event.currentTarget
  const rect = card.getBoundingClientRect()
  const x = event.clientX - rect.left
  const y = event.clientY - rect.top
  const centerX = rect.width / 2
  const centerY = rect.height / 2
  const rotateX = ((y - centerY) / centerY) * -8
  const rotateY = ((x - centerX) / centerX) * 8

  cardTransforms.value[index] = {
    transform: `perspective(600px) rotateX(${rotateX}deg) rotateY(${rotateY}deg) scale3d(1.02, 1.02, 1.02)`,
    transition: 'transform 0.1s ease-out'
  }
}

function resetCardTilt(index) {
  cardTransforms.value[index] = {
    transform: 'perspective(600px) rotateX(0deg) rotateY(0deg) scale3d(1, 1, 1)',
    transition: 'transform 0.4s cubic-bezier(0.16, 1, 0.3, 1)'
  }
}

// 表单验证
const validateEmail = (rule, value, callback) => {
  if (!value) {
    callback(new Error('请输入邮箱'))
  } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)) {
    callback(new Error('请输入有效的邮箱地址'))
  } else {
    callback()
  }
}

const loginRules = {
  email: [
    { required: true, validator: validateEmail, trigger: 'blur' }
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 6, message: '密码长度不能少于6位', trigger: 'blur' }
  ]
}

// 登录处理
async function handleLogin() {
  if (!loginFormRef.value) return

  try {
    await loginFormRef.value.validate()
  } catch {
    return
  }

  loading.value = true

  try {
    const result = await userStore.login(loginForm.email, loginForm.password)

    if (result.success) {
      ElMessage.success('登录成功')
      const redirect = getSafeRedirect(route.query.redirect)
      router.push(redirect)
    } else {
      ElMessage.error(result.message)
    }
  } finally {
    loading.value = false
  }
}
</script>

<style lang="scss" scoped>
/* ========== 全局变量 ========== */
$brand-blue: #2563eb;
$brand-purple: #7c3aed;
$brand-cyan: #06b6d4;
$text-dark: #0f172a;
$text-muted: #64748b;
$glass-bg: rgba(255, 255, 255, 0.65);
$glass-border: rgba(255, 255, 255, 0.5);
$shadow-layer1: 0 1px 2px rgba(0, 0, 0, 0.02);
$shadow-layer2: 0 4px 8px rgba(0, 0, 0, 0.03);
$shadow-layer3: 0 12px 24px rgba(0, 0, 0, 0.04);
$shadow-layer4: 0 24px 48px rgba(0, 0, 0, 0.05);

/* ========== 页面容器 ========== */
.login-page {
  min-height: 100vh;
  display: flex;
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

/* ========== 左侧品牌区 ========== */
.brand-side {
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 48px;
  position: relative;
  z-index: 1;
}

.brand-content {
  max-width: 440px;
}

.brand-logo {
  width: 56px;
  height: 56px;
  background: linear-gradient(135deg, rgba(255, 255, 255, 0.9), rgba(255, 255, 255, 0.6));
  border-radius: 16px;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 28px;
  box-shadow:
    0 2px 4px rgba(0, 0, 0, 0.04),
    0 8px 16px rgba(79, 70, 229, 0.1);
  border: 1px solid rgba(255, 255, 255, 0.6);
  backdrop-filter: blur(10px);
}

.brand-title {
  font-size: 40px;
  font-weight: 800;
  margin: 0 0 14px;
  letter-spacing: -0.5px;
  line-height: 1.15;
  background: linear-gradient(135deg, #1e40af 0%, #4f46e5 50%, #7c3aed 100%);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
}

.brand-desc {
  font-size: 16px;
  color: $text-muted;
  margin: 0 0 40px;
  line-height: 1.7;
  letter-spacing: 0.3px;
}

/* ========== 功能卡片阵列 ========== */
.feature-cards {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.feature-card {
  perspective: 600px;
  cursor: default;
}

.feature-card-inner {
  padding: 20px;
  background: linear-gradient(
    180deg,
    rgba(255, 255, 255, 0.6) 0%,
    rgba(255, 255, 255, 0.4) 100%
  );
  backdrop-filter: blur(28px) saturate(140%);
  -webkit-backdrop-filter: blur(28px) saturate(140%);
  border: 1.5px solid rgba(255, 255, 255, 0.55);
  border-top: 2px solid rgba(255, 255, 255, 0.92);
  border-bottom: 1px solid rgba(255, 255, 255, 0.3);
  border-radius: 16px;
  box-shadow:
    inset 0 1px 1px rgba(255, 255, 255, 0.7),
    inset 0 -1px 2px rgba(0, 0, 0, 0.02),
    $shadow-layer1,
    $shadow-layer2,
    $shadow-layer3;
  transition: box-shadow 0.3s ease;
  will-change: transform;

  &:hover {
    box-shadow:
      inset 0 1px 1px rgba(255, 255, 255, 0.8),
      inset 0 -1px 2px rgba(0, 0, 0, 0.02),
      $shadow-layer1,
      $shadow-layer2,
      $shadow-layer3,
      $shadow-layer4,
      0 0 0 1px rgba(79, 70, 229, 0.08);
  }
}

.card-icon {
  width: 40px;
  height: 40px;
  background: linear-gradient(135deg, #6366f1, #8b5cf6);
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 12px;
  box-shadow: 0 4px 12px rgba(99, 102, 241, 0.25);
}

.card-title {
  font-size: 14px;
  font-weight: 600;
  color: $text-dark;
  margin-bottom: 4px;
}

.card-desc {
  font-size: 12px;
  color: $text-muted;
  line-height: 1.5;
}

/* 卡片浮动动画 */
.feature-card:nth-child(1) .feature-card-inner {
  animation: card-float 6s ease-in-out infinite;
}
.feature-card:nth-child(2) .feature-card-inner {
  animation: card-float 6s ease-in-out infinite 0.5s;
}
.feature-card:nth-child(3) .feature-card-inner {
  animation: card-float 6s ease-in-out infinite 1s;
}
.feature-card:nth-child(4) .feature-card-inner {
  animation: card-float 6s ease-in-out infinite 1.5s;
}

@keyframes card-float {
  0%, 100% { transform: translateY(0); }
  50% { transform: translateY(-6px); }
}

/* ========== 右侧登录区 ========== */
.form-side {
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 48px;
  position: relative;
  z-index: 1;
}

.login-card {
  width: 100%;
  max-width: 420px;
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

.login-header {
  margin-bottom: 32px;
}

.login-title {
  font-size: 26px;
  font-weight: 700;
  color: $text-dark;
  margin: 0 0 8px;
  letter-spacing: -0.3px;
}

.login-subtitle {
  font-size: 14px;
  color: $text-muted;
  margin: 0;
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

.login-form {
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

/* ========== 忘记密码 ========== */
.forgot-password-row {
  display: flex;
  justify-content: flex-end;
  margin: -4px 0 20px;
}

.forgot-password-link {
  font-size: 13px;
  color: #6366f1;
  text-decoration: none;
  font-weight: 500;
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

/* ========== 登录按钮 ========== */
.login-button {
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

/* ========== 底部注册链接 ========== */
.login-footer {
  text-align: center;
  margin-top: 28px;
  padding-top: 24px;
  border-top: 1px solid rgba(148, 163, 184, 0.2);
}

.text-muted {
  color: $text-muted;
  font-size: 14px;
}

.register-link {
  color: #6366f1;
  font-weight: 600;
  text-decoration: none;
  margin-left: 6px;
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

/* ========== 响应式 ========== */
@media (max-width: 900px) {
  .brand-side {
    display: none;
  }

  .form-side {
    width: 100%;
    padding: 24px;
  }

  .login-card {
    max-width: 100%;
    padding: 32px 24px;
  }

  .bg-blob {
    opacity: 0.2;
  }
}

@media (max-width: 480px) {
  .login-title {
    font-size: 22px;
  }

  .login-card {
    border-radius: 20px;
  }
}
</style>
