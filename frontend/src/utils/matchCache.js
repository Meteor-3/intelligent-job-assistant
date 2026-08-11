/**
 * 共享的最近匹配结果缓存 key 生成器
 * 用于 localStorage 中存储/读取某岗位的最新匹配结果 ID
 * @param {number|string} jobId - 岗位 ID
 * @returns {string} localStorage key
 */
export function getStoredMatchResultKey(jobId) {
  return `job-match:last-result:${jobId}`
}
