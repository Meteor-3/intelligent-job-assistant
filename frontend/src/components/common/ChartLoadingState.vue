<template>
  <div class="chart-async-state loading">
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
        <path d="M21 12a9 9 0 1 1-6.219-8.56" />
      </svg>
    </div>
    <span class="state-text">图表加载中...</span>
  </div>
</template>

<style scoped>
.chart-async-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 240px;
  gap: 12px;
  color: var(--color-text-muted, #64748B);
  font-size: 14px;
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
  background: rgba(37, 99, 235, 0.08);
  color: var(--color-primary, #2563EB);
}

.state-icon svg {
  animation: spin 1s linear infinite;
}

@keyframes spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

.state-text {
  font-weight: 500;
}
</style>
