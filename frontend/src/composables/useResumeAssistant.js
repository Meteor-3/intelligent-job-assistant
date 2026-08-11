import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import { healthCheck, targetedOptimize } from '@/api/resume'
import { getJob, getMatchResult } from '@/api/jobs'
import { ElMessageBox } from 'element-plus'

const MODULE_CONFIG = [
  {
    key: 'basic',
    label: '基本信息',
    weight: 12.5,
    check: (form) => !!(form?.name?.trim() || form?.phone?.trim()),
    missingFields: ['姓名', '电话']
  },
  {
    key: 'target',
    label: '求职意向',
    weight: 12.5,
    check: (form) => !!(form?.jobTarget?.position?.trim()),
    missingFields: ['期望职位']
  },
  {
    key: 'advantage',
    label: '个人优势',
    weight: 12.5,
    check: (form) => !!(form?.summary?.trim()),
    missingFields: ['优势摘要']
  },
  {
    key: 'education',
    label: '教育背景',
    weight: 12.5,
    check: (form) => Array.isArray(form?.education) && form.education.length > 0,
    missingFields: ['教育背景']
  },
  {
    key: 'work',
    label: '工作/实习经历',
    weight: 12.5,
    check: (form) => Array.isArray(form?.workExperience) && form.workExperience.length > 0,
    missingFields: ['工作/实习经历']
  },
  {
    key: 'projects',
    label: '项目经历',
    weight: 12.5,
    check: (form) => Array.isArray(form?.projects) && form.projects.length > 0,
    missingFields: ['项目经历']
  },
  {
    key: 'skills',
    label: '专业技能',
    weight: 12.5,
    check: (form) => Array.isArray(form?.skills) && form.skills.length > 0,
    missingFields: ['专业技能']
  },
  {
    key: 'extra',
    label: '证书与语言',
    weight: 12.5,
    check: (form) =>
      (Array.isArray(form?.certifications) && form.certifications.length > 0) ||
      (Array.isArray(form?.languages) && form.languages.length > 0),
    missingFields: ['证书或语言能力']
  }
]

/**
 * 计算简历各模块完成度
 * @param {object} form - 简历表单数据
 * @returns {{ total: number, modules: Record<string, { completed: boolean, weight: number, label: string }> }}
 */
export function computeCompletion(form) {
  if (!form) {
    return { total: 0, modules: {} }
  }

  const modules = {}
  let total = 0

  for (const mod of MODULE_CONFIG) {
    const completed = mod.check(form)
    modules[mod.key] = {
      completed,
      weight: mod.weight,
      label: mod.label
    }
    if (completed) {
      total += mod.weight
    }
  }

  return { total, modules }
}

/**
 * 提取待完善项列表
 * @param {object} form - 简历表单数据
 * @returns {Array<{ module: string, label: string, missing: string[] }>}
 */
export function getPendingItems(form) {
  if (!form) {
    return []
  }

  const items = []
  for (const mod of MODULE_CONFIG) {
    if (!mod.check(form)) {
      items.push({
        module: mod.key,
        label: mod.label,
        missing: mod.missingFields
      })
    }
  }
  return items
}

/**
 * 简历助手 composable
 * @param {import('vue').Ref<object>} formRef - 表单响应式引用
 * @param {import('vue').Ref<object>} [resumeRef] - 简历对象响应式引用
 */
const DIRTY_CHECK_KEYS = [
  'name',
  'email',
  'phone',
  'location',
  'jobTarget',
  'summary',
  'skills',
  'workExperience',
  'education',
  'projects',
  'certifications',
  'languages',
  'awards'
]

function pickFormFields(form) {
  const result = {}
  for (const key of DIRTY_CHECK_KEYS) {
    result[key] = form?.[key]
  }
  return result
}

export function useResumeAssistant(formRef, resumeRef = ref(null)) {
  const route = useRoute()

  const canUseAi = computed(() => {
    return resumeRef?.value?.status === 'ready'
  })

  const mode = computed(() => {
    if (!canUseAi.value) return 'idle'
    if (route.query?.matchId) return 'targeted'
    return 'general'
  })

  const completionData = computed(() => computeCompletion(formRef?.value))
  const pendingItems = computed(() => getPendingItems(formRef?.value))

  const aiLoading = ref(false)
  const aiResult = ref(null)
  const aiError = ref(null)

  const targetedContext = ref(null)
  const isTargetedContextLoading = ref(false)
  const targetedContextError = ref(null)

  const isDirty = computed(() => {
    const formData = pickFormFields(formRef?.value)
    const savedData = pickFormFields(resumeRef?.value?.correctedData)
    return JSON.stringify(formData) !== JSON.stringify(savedData)
  })

  const showDirtyTip = computed(() => {
    return isDirty.value && aiResult.value !== null
  })

  function resetAiState() {
    aiLoading.value = false
    aiResult.value = null
    aiError.value = null
  }

  async function loadTargetedContext(jobId, matchId) {
    if (!jobId || !matchId) {
      targetedContext.value = null
      return
    }
    isTargetedContextLoading.value = true
    targetedContextError.value = null
    try {
      const [job, match] = await Promise.all([
        getJob(Number(jobId)),
        getMatchResult(Number(matchId))
      ])
      targetedContext.value = {
        job,
        match,
        jobId: Number(jobId),
        matchId: Number(matchId)
      }
    } catch (error) {
      console.error('加载岗位上下文失败:', error)
      targetedContextError.value = error?.message || '加载岗位上下文失败'
      targetedContext.value = null
    } finally {
      isTargetedContextLoading.value = false
    }
  }

  async function runTargetedOptimize(resumeId, handleSave) {
    if (!resumeId || !targetedContext.value?.jobId || !targetedContext.value?.matchId) return

    if (isDirty.value && handleSave) {
      try {
        await ElMessageBox.confirm(
          '简历有未保存的修改，建议先保存再优化',
          '提示',
          {
            confirmButtonText: '保存并优化',
            cancelButtonText: '取消',
            type: 'warning'
          }
        )
        const saved = await handleSave()
        if (!saved) return
      } catch (e) {
        // 用户点击取消或关闭弹窗
        return
      }
    }

    aiLoading.value = true
    aiResult.value = null
    aiError.value = null

    try {
      const timeout = new Promise((_, reject) => {
        setTimeout(() => reject(new Error('TIMEOUT')), 20000)
      })

      const result = await Promise.race([
        targetedOptimize(resumeId, targetedContext.value.jobId, targetedContext.value.matchId),
        timeout
      ])
      aiResult.value = result
    } catch (error) {
      console.error('定向优化失败:', error)
      if (error?.message === 'TIMEOUT') {
        aiError.value = '优化超时，请稍后重试'
      } else {
        aiError.value = error?.message || '定向优化失败，请稍后重试'
      }
    } finally {
      aiLoading.value = false
    }
  }

  async function runHealthCheck(resumeId, handleSave) {
    if (!resumeId) return

    if (isDirty.value && handleSave) {
      try {
        await ElMessageBox.confirm(
          '简历有未保存的修改，建议先保存再诊断',
          '提示',
          {
            confirmButtonText: '保存并诊断',
            cancelButtonText: '取消',
            type: 'warning'
          }
        )
        const saved = await handleSave()
        if (!saved) return
      } catch (e) {
        // 用户点击取消或关闭弹窗
        return
      }
    }

    aiLoading.value = true
    aiResult.value = null
    aiError.value = null

    try {
      const timeout = new Promise((_, reject) => {
        setTimeout(() => reject(new Error('TIMEOUT')), 20000)
      })

      const result = await Promise.race([healthCheck(resumeId), timeout])
      aiResult.value = result
    } catch (error) {
      console.error('诊断失败:', error)
      if (error?.message === 'TIMEOUT') {
        aiError.value = '诊断超时，请稍后重试'
      } else {
        aiError.value = error?.message || '诊断失败，请稍后重试'
      }
    } finally {
      aiLoading.value = false
    }
  }

  return {
    mode,
    canUseAi,
    completionData,
    pendingItems,
    aiLoading,
    aiResult,
    aiError,
    isDirty,
    showDirtyTip,
    resetAiState,
    runHealthCheck,
    targetedContext,
    isTargetedContextLoading,
    targetedContextError,
    loadTargetedContext,
    runTargetedOptimize
  }
}
