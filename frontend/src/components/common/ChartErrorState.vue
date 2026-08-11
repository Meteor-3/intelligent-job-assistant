<template>
  <div class="chart-async-state error">
    <div class="state-icon">
      <svg
        xmlns="http://www.w3.org/2000/svg"
        width="32"
        height="32"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="2"
        stroke-linecap="round"
        stroke-linejoin="round"
      >
        <circle
          cx="12"
          cy="12"
          r="10"
        />
        <line
          x1="12"
          x2="12"
          y1="8"
          y2="12"
        />
        <line
          x1="12"
          x2="12.01"
          y1="16"
          y2="16"
        />
      </svg>
    </div>
    <span class="state-text">图表加载失败</span>
    <span class="state-hint">请刷新页面后重试</span>
  </div>
</template>

<style scoped>
.chart-async-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 240px;
  gap: 8px;
  font-family: 'Inter', sans-serif;
  background: rgba(255, 255, 255, 0.6);
  border-radius: 12px;
  border: 1px dashed rgba(148, 163, 184, 0.25);
}

.state-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 48px;
  height: 48px;
  border-radius: 12px;
  background: rgba(239, 68, 68, 0.08);
  color: var(--color-danger, #EF4444);
}

.state-text {
  font-size: 14px;
  font-weight: 600;
  color: var(--color-danger, #EF4444);
}

.state-hint {
  font-size: 13px;
  color: var(--color-text-muted, #64748B);
  font-weight: 400;
}
</style>
