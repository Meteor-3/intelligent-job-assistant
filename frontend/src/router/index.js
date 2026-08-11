import { createRouter, createWebHistory } from 'vue-router'
import { clearStoredTokenIfInvalid, hasUsableStoredToken } from '@/utils/auth-state'

const routes = [
  {
    path: '/',
    name: 'Home',
    component: () => import('@/views/HomeView.vue'),
    meta: { title: '首页', auth: 'optional' }
  },
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/LoginView.vue'),
    meta: { title: '登录', auth: 'public', noLayout: true }
  },
  {
    path: '/register',
    name: 'Register',
    component: () => import('@/views/RegisterView.vue'),
    meta: { title: '注册', auth: 'public', noLayout: true }
  },
  {
    path: '/forgot-password',
    name: 'ForgotPassword',
    component: () => import('@/views/ForgotPasswordView.vue'),
    meta: { title: '找回密码', auth: 'public', noLayout: true }
  },
  {
    path: '/reset-password',
    name: 'ResetPassword',
    component: () => import('@/views/ResetPasswordView.vue'),
    meta: { title: '重置密码', auth: 'public', noLayout: true }
  },
  {
    path: '/resume',
    name: 'Resume',
    component: () => import('@/views/ResumeView.vue'),
    meta: { title: '简历管理', auth: 'optional', keepAlive: true, cacheName: 'ResumeView' }
  },
  {
    path: '/resume/upload',
    name: 'ResumeUpload',
    component: () => import('@/views/ResumeUpload.vue'),
    meta: { title: '上传简历', auth: 'required' }
  },
  {
    path: '/resume/create',
    name: 'ResumeCreate',
    component: () => import('@/views/ResumeEditorView.vue'),
    meta: { title: '新建简历', auth: 'required' }
  },
  {
    path: '/resume/:id/edit',
    name: 'ResumeEdit',
    component: () => import('@/views/ResumeEditorView.vue'),
    meta: { title: '编辑简历', auth: 'required' }
  },
  {
    path: '/resume/:id/correct',
    name: 'ResumeCorrect',
    redirect: to => ({ path: `/resume/${to.params.id}/edit` }),
    meta: { title: '编辑简历', auth: 'required' }
  },
  // DEPRECATED: 简历生成功能已弃用，前端无入口
  {
    path: '/resume-generator',
    name: 'ResumeGenerator',
    component: () => import('@/views/ResumeGeneratorView.vue'),
    meta: { title: 'AI简历生成', auth: 'required' }
  },
  {
    path: '/resume-generator/:id',
    name: 'ResumeGeneratorSession',
    component: () => import('@/views/ResumeGeneratorView.vue'),
    meta: { title: '继续生成', auth: 'required' }
  },
  {
    path: '/interview',
    name: 'Interview',
    component: () => import('@/views/InterviewView.vue'),
    meta: { title: '面试', auth: 'optional' }
  },
  {
    path: '/interview/:id',
    name: 'InterviewSession',
    component: () => import('@/views/InterviewView.vue'),
    meta: { title: '面试进行中', auth: 'required' }
  },
  {
    path: '/reports/:id',
    name: 'Report',
    component: () => import('@/views/ReportView.vue'),
    meta: { title: '复盘报告', auth: 'required' }
  },
  {
    path: '/interview-history',
    name: 'InterviewHistory',
    component: () => import('@/views/InterviewHistory.vue'),
    meta: { title: '面试历史', auth: 'required' }
  },
  {
    path: '/jobs',
    name: 'Jobs',
    component: () => import('@/views/JobsView.vue'),
    meta: { title: '岗位探索', auth: 'optional', keepAlive: true, cacheName: 'JobsView' }
  },
  {
    path: '/jobs/history',
    name: 'JobMatchHistory',
    component: () => import('@/views/JobMatchHistoryView.vue'),
    meta: { title: '匹配历史', auth: 'required' }
  },
  {
    path: '/jobs/favorites',
    name: 'JobFavorites',
    component: () => import('@/views/JobFavoritesView.vue'),
    meta: { title: '我的收藏', auth: 'required' }
  },
  {
    path: '/jobs/:id',
    name: 'JobDetail',
    component: () => import('@/views/JobDetailView.vue'),
    meta: { title: '岗位详情', auth: 'optional' }
  },
  {
    path: '/jobs/:id/match',
    name: 'JobMatchResult',
    component: () => import('@/views/MatchResultView.vue'),
    meta: { title: '匹配结果', auth: 'required' }
  },
  {
    path: '/job-match',
    name: 'JobMatch',
    component: () => import('@/views/JobMatch.vue'),
    meta: { title: '自定义JD（高级）', auth: 'required' }
  },
  {
    path: '/profile',
    name: 'Profile',
    component: () => import('@/views/ProfileView.vue'),
    meta: { title: '个人中心', auth: 'optional', keepAlive: true, cacheName: 'ProfileView' }
  },
  {
    path: '/job-match/:id',
    name: 'JobMatchDetail',
    component: () => import('@/views/JobMatch.vue'),
    meta: { title: '自定义JD详情（高级）', auth: 'required' }
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'NotFound',
    component: () => import('@/views/NotFoundView.vue'),
    meta: { title: '页面不存在', auth: 'public' }
  },
]

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
  scrollBehavior(to, from, savedPosition) {
    if (savedPosition) {
      return savedPosition
    } else {
      return { top: 0 }
    }
  }
})

router.beforeEach((to, from, next) => {
  // 设置页面标题
  document.title = to.meta.title
    ? `${to.meta.title} - 智能求职辅助`
    : '智能求职辅助'

  const authLevel = to.meta.auth || 'required'
  clearStoredTokenIfInvalid()
  const hasToken = hasUsableStoredToken()

  if (authLevel === 'required' && !hasToken) {
    next({ path: '/login', query: { redirect: to.fullPath } })
  } else {
    next()
  }
})

export default router
