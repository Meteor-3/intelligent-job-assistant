import { computed, ref } from 'vue'
import { createProgressListener, getParseResult, uploadResume } from '@/api/resume'

export const acceptedTypes = ['pdf', 'doc', 'docx', 'txt', 'png', 'jpg', 'jpeg']
export const maxFileSize = 10 * 1024 * 1024

export function useResumeUpload(options = {}) {
  const uploading = ref(false)
  const uploadProgress = ref(0)
  const processingProgress = ref(0)
  const processingMessage = ref('')
  const processingStatus = ref('')
  const currentResumeId = ref(null)
  const acceptString = computed(() => acceptedTypes.map(type => `.${type}`).join(','))

  const onSuccess = options.onSuccess || (() => {})
  const onError = options.onError || (() => {})

  function reset() {
    uploading.value = false
    uploadProgress.value = 0
    processingProgress.value = 0
    processingMessage.value = ''
    processingStatus.value = ''
    currentResumeId.value = null
  }

  function validateFile(file) {
    if (!file) return false

    const ext = file.name.split('.').pop().toLowerCase()
    if (!acceptedTypes.includes(ext)) {
      const error = new Error(`不支持的文件类型: .${ext}`)
      error.code = 'INVALID_FILE_TYPE'
      error.ext = ext
      throw error
    }

    if (file.size > maxFileSize) {
      const error = new Error('文件大小超过限制')
      error.code = 'FILE_TOO_LARGE'
      throw error
    }

    return true
  }

  async function startUpload(file) {
    if (!file) return

    try {
      validateFile(file)
    } catch (error) {
      onError(error)
      return
    }

    uploading.value = true
    uploadProgress.value = 0
    processingProgress.value = 0
    processingMessage.value = '准备上传...'
    processingStatus.value = 'uploading'

    try {
      const result = await uploadResume(file, null, (progress) => {
        uploadProgress.value = progress
        processingMessage.value = `上传中 ${progress}%`
      })

      currentResumeId.value = result.id
      processingStatus.value = 'processing'
      processingMessage.value = '上传完成，开始解析...'
      uploadProgress.value = 100

      startProcessingProgress(result.id)
    } catch (error) {
      console.error('上传失败:', error)
      processingStatus.value = 'error'
      processingMessage.value = '上传失败，请重试'
      uploading.value = false
      onError(error)
    }
  }

  function completeWithSuccess(resumeId) {
    processingProgress.value = 100
    processingStatus.value = 'success'
    processingMessage.value = '解析完成！'
    uploading.value = false
    onSuccess(resumeId)
  }

  function completeWithError(errorMessage) {
    processingStatus.value = 'error'
    processingMessage.value = errorMessage || '解析失败'
    uploading.value = false
    onError(new Error(processingMessage.value))
  }

  function startProcessingProgress(resumeId) {
    const eventSource = createProgressListener(
      resumeId,
      (data) => {
        processingProgress.value = data.progress || 0
        processingMessage.value = data.progressMessage || '处理中...'

        if (data.status === 'ready') {
          eventSource.close()
          completeWithSuccess(resumeId)
        } else if (data.status === 'error' || data.status === 'failed') {
          eventSource.close()
          completeWithError(data.errorMessage || '解析失败')
        }
      },
      async (error) => {
        console.error('进度监听错误:', error)

        try {
          const result = await getParseResult(resumeId)
          if (result.status === 'ready') {
            completeWithSuccess(resumeId)
            return
          }

          if (result.status === 'error' || result.status === 'failed') {
            completeWithError(result.errorMessage || '解析失败')
            return
          }
        } catch (parseError) {
          console.error('兜底查询解析状态失败:', parseError)
        }

        processingStatus.value = 'processing'
        processingMessage.value = '连接中断，正在重试获取进度...'
        setTimeout(() => startProcessingProgress(resumeId), 800)
      },
      () => {}
    )
  }

  return {
    uploading,
    uploadProgress,
    processingProgress,
    processingMessage,
    processingStatus,
    currentResumeId,
    acceptString,
    validateFile,
    startUpload,
    reset
  }
}
