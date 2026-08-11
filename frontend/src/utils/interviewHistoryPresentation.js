export function shouldShowInterviewStatusTag(status) {
  return status !== 'pending'
}

export function getInterviewStatusOptions() {
  return [
    { label: '全部状态', value: '' },
    { label: '进行中', value: 'in_progress' },
    { label: '已完成', value: 'completed' },
    { label: '已取消', value: 'cancelled' }
  ]
}
