const SHANGHAI_TIME_ZONE = 'Asia/Shanghai'

const DATE_TIME_OPTIONS = {
  timeZone: SHANGHAI_TIME_ZONE,
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  hour: '2-digit',
  minute: '2-digit'
}

const DATE_OPTIONS = {
  timeZone: SHANGHAI_TIME_ZONE,
  year: 'numeric',
  month: '2-digit',
  day: '2-digit'
}

const TIME_OPTIONS = {
  timeZone: SHANGHAI_TIME_ZONE,
  hour: '2-digit',
  minute: '2-digit'
}

function parseDate(value) {
  if (!value) return null
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? null : date
}

export function formatShanghaiDateTime(value, options = {}) {
  const date = parseDate(value)
  if (!date) return '-'
  return date.toLocaleString('zh-CN', { ...DATE_TIME_OPTIONS, ...options })
}

export function formatShanghaiDate(value, options = {}) {
  const date = parseDate(value)
  if (!date) return '-'
  return date.toLocaleString('zh-CN', { ...DATE_OPTIONS, ...options })
}

export function formatShanghaiTime(value, options = {}) {
  const date = parseDate(value)
  if (!date) return '-'
  return date.toLocaleTimeString('zh-CN', { ...TIME_OPTIONS, ...options })
}

export function getShanghaiDateKey(value) {
  const date = parseDate(value)
  if (!date) return ''
  return new Intl.DateTimeFormat('en-CA', DATE_OPTIONS).format(date)
}

export function getShanghaiTodayCompact() {
  return getShanghaiDateKey(new Date()).replaceAll('-', '')
}

export function isWithinShanghaiDateRange(value, range) {
  if (!Array.isArray(range) || range.length !== 2) return true
  const [start, end] = range
  const key = getShanghaiDateKey(value)
  return !!key && key >= start && key <= end
}
