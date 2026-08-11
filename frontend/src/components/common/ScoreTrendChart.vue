<script setup>
/**
 * ScoreTrendChart.vue - 得分趋势折线图组件
 *
 * 功能：
 * - 展示按答题顺序的得分变化趋势
 * - 支持平滑曲线与面积渐变填充
 * - 响应式自适应
 */

import { ref, computed, watch, onMounted, onUnmounted, shallowRef } from 'vue'
import * as echarts from 'echarts/core'
import { LineChart } from 'echarts/charts'
import { TitleComponent, TooltipComponent, GridComponent, MarkLineComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'

echarts.use([TitleComponent, TooltipComponent, GridComponent, MarkLineComponent, LineChart, CanvasRenderer])

// ==========================================
// Props 定义
// ==========================================

const props = defineProps({
  /**
   * 趋势数据数组
   * 格式: { label: string, value: number }[]
   */
  data: {
    type: Array,
    required: true
  },

  /**
   * 图表标题
   */
  title: {
    type: String,
    default: '得分趋势'
  },

  /**
   * 图表高度
   */
  height: {
    type: String,
    default: '300px'
  },

  /**
   * 主色调
   */
  color: {
    type: String,
    default: '#2563EB'
  },

  /**
   * 是否显示平均线
   */
  showAverage: {
    type: Boolean,
    default: true
  }
})

// ==========================================
// 数据处理
// ==========================================

const chartData = computed(() => {
  if (!props.data || props.data.length === 0) {
    return { labels: [], values: [], average: 0 }
  }

  const labels = props.data.map((item, index) => item.label || `第${index + 1}题`)
  const values = props.data.map(item => Number(item.value) || 0)
  const average = values.length > 0 ? values.reduce((a, b) => a + b, 0) / values.length : 0

  return { labels, values, average }
})

const hasData = computed(() => chartData.value.values.length > 0)

// ==========================================
// ECharts 配置
// ==========================================

const chartOption = computed(() => {
  const { labels, values, average } = chartData.value
  const primaryColor = props.color

  const baseOption = {
    backgroundColor: 'transparent',

    title: {
      text: props.title,
      left: 'center',
      top: 8,
      textStyle: {
        color: '#1E293B',
        fontSize: 15,
        fontWeight: 600,
        fontFamily: 'Inter, sans-serif'
      }
    },

    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(255, 255, 255, 0.95)',
      borderColor: 'rgba(0, 0, 0, 0.05)',
      borderWidth: 1,
      padding: [12, 16],
      textStyle: {
        color: '#1E293B',
        fontFamily: 'Inter, sans-serif',
        fontSize: 13
      },
      extraCssText: 'box-shadow: 0 4px 12px rgba(0,0,0,0.1); border-radius: 8px;',
      formatter: (params) => {
        const p = params[0]
        if (!p) return ''
        return `
          <div style="font-weight:600;margin-bottom:6px;">${p.name}</div>
          <div style="display:flex;align-items:center;gap:8px;">
            <span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:${primaryColor};"></span>
            <span>得分: <strong>${p.value}分</strong></span>
          </div>
        `
      }
    },

    grid: {
      left: '3%',
      right: '4%',
      bottom: '3%',
      top: '18%',
      containLabel: true
    },

    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: labels,
      axisLine: {
        lineStyle: { color: 'rgba(0,0,0,0.08)' }
      },
      axisTick: { show: false },
      axisLabel: {
        color: '#64748B',
        fontSize: 11,
        fontFamily: 'Inter, sans-serif',
        interval: labels.length > 12 ? Math.floor(labels.length / 6) : 0,
        rotate: labels.length > 12 ? 30 : 0
      }
    },

    yAxis: {
      type: 'value',
      min: 0,
      max: 100,
      splitLine: {
        lineStyle: {
          color: 'rgba(0,0,0,0.04)',
          type: 'dashed'
        }
      },
      axisLabel: {
        color: '#64748B',
        fontSize: 11,
        fontFamily: 'Inter, sans-serif',
        formatter: '{value}分'
      }
    },

    series: [
      {
        type: 'line',
        name: '得分',
        data: values,
        smooth: 0.4,
        symbol: 'circle',
        symbolSize: 6,
        showSymbol: values.length <= 20,
        lineStyle: {
          color: primaryColor,
          width: 3,
          shadowColor: primaryColor + '40',
          shadowBlur: 8,
          shadowOffsetY: 4
        },
        itemStyle: {
          color: primaryColor,
          borderWidth: 2,
          borderColor: '#fff'
        },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: primaryColor + '30' },
            { offset: 0.6, color: primaryColor + '10' },
            { offset: 1, color: primaryColor + '00' }
          ])
        },
        emphasis: {
          scale: 1.5,
          itemStyle: {
            shadowBlur: 10,
            shadowColor: primaryColor + '60'
          }
        },
        animationDuration: 1200,
        animationEasing: 'cubicOut'
      }
    ]
  }

  if (props.showAverage && values.length > 1) {
    baseOption.series[0].markLine = {
      silent: true,
      symbol: 'none',
      lineStyle: {
        color: '#F97316',
        type: 'dashed',
        width: 1.5
      },
      label: {
        position: 'insideEndTop',
        formatter: '平均 {c}分',
        color: '#F97316',
        fontSize: 11,
        fontFamily: 'Inter, sans-serif'
      },
      data: [{ yAxis: average }]
    }
  }

  return baseOption
})

// ==========================================
// ECharts 实例管理
// ==========================================

const chartRef = ref(null)
const chartInstance = shallowRef(null)

function initChart() {
  if (!chartRef.value || !hasData.value) return

  if (chartInstance.value) {
    chartInstance.value.dispose()
  }

  chartInstance.value = echarts.init(chartRef.value)
  chartInstance.value.setOption(chartOption.value)
}

function updateChart() {
  if (!hasData.value) {
    chartInstance.value?.dispose()
    chartInstance.value = null
    return
  }

  if (chartInstance.value) {
    chartInstance.value.setOption(chartOption.value, { notMerge: true })
  } else {
    initChart()
  }
}

function handleResize() {
  chartInstance.value?.resize()
}

onMounted(() => {
  initChart()
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  chartInstance.value?.dispose()
  chartInstance.value = null
})

watch(() => [props.data, props.title, props.color, props.showAverage], () => {
  updateChart()
}, { deep: true })

// ==========================================
// 公开方法
// ==========================================

defineExpose({
  getChartInstance: () => chartInstance.value,
  refresh: () => updateChart(),
  resize: () => handleResize(),
  exportImage: (options = {}) => {
    if (chartInstance.value) {
      return chartInstance.value.getDataURL({
        type: 'png',
        pixelRatio: 2,
        ...options
      })
    }
    return null
  }
})
</script>

<template>
  <div class="score-trend-chart">
    <div
      v-if="!hasData"
      class="empty-state"
    >
      <svg
        xmlns="http://www.w3.org/2000/svg"
        width="40"
        height="40"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="1.5"
        stroke-linecap="round"
        stroke-linejoin="round"
      >
        <path d="M3 3v18h18" />
        <path d="m19 9-5 5-4-4-3 3" />
      </svg>
      <span>暂无趋势数据</span>
    </div>
    <div
      v-show="hasData"
      ref="chartRef"
      class="chart-container"
      :style="{ height }"
    />
  </div>
</template>

<style scoped lang="scss">
@use '@/styles/variables.scss' as *;

.score-trend-chart {
  width: 100%;
  min-height: 200px;
}

.chart-container {
  width: 100%;
}

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 200px;
  gap: $space-md;
  color: $color-text-muted;
  font-size: $font-size-sm;
  background: rgba($color-white, 0.6);
  border-radius: $radius-lg;
  border: 1px dashed rgba($color-text-muted, 0.2);

  svg {
    opacity: 0.4;
  }
}
</style>
