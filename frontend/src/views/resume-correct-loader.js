export async function loadResumeCorrectionData({
  resumeId,
  getResume,
  getResumeContent
}) {
  const resume = await getResume(resumeId)
  const content = await getResumeContent(resumeId)

  return {
    resume,
    rawContent: content?.rawContent || ''
  }
}
