<script setup>
/**
 * SkillRadar.vue - 通用技能雷达图组件
 * 
 * 功能：
 * - 可配置的技能维度
 * - 支持多数据源（简历数据、JD匹配数据等）
 * - 技能分类算法（技术/软技能/经验等）
 * - 响应式设计
 * 
 * @component
 */

import { ref, computed, watch, onMounted, onUnmounted, shallowRef } from 'vue'
import * as echarts from 'echarts/core'
import { RadarChart } from 'echarts/charts'
import { TitleComponent, TooltipComponent, LegendComponent, RadarComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'

echarts.use([TitleComponent, TooltipComponent, LegendComponent, RadarComponent, RadarChart, CanvasRenderer])

// ==========================================
// Props 定义
// ==========================================

const props = defineProps({
  /**
   * 技能数据数组
   * 格式: { name: string, value: number, category?: string }[]
   */
  skills: {
    type: Array,
    required: true
  },
  
  /**
   * 岗位类型
   * 用于动态加载岗位相关的技能分类关键词
   * 可选值: 'technology' | 'finance' | 'sales'
   */
  category: {
    type: String,
    default: 'technology',
    validator: (value) => ['technology', 'finance', 'sales'].includes(value)
  },
  
  /**
   * 图表标题
   */
  title: {
    type: String,
    default: '技能分析'
  },
  
  /**
   * 是否显示图例
   */
  showLegend: {
    type: Boolean,
    default: true
  },
  
  /**
   * 图表尺寸
   */
  size: {
    type: Object,
    default: () => ({
      width: '100%',
      height: '400px'
    })
  },
  
  /**
   * 自定义维度配置
   * 格式: { name: string, max: number }[]
   */
  customDimensions: {
    type: Array,
    default: null
  },
  
  /**
   * 主题模式: light | dark
   */
  theme: {
    type: String,
    default: 'light'
  },
  
  /**
   * 是否显示技能分类
   */
  showCategory: {
    type: Boolean,
    default: true
  }
})

// ==========================================
// Emits 定义
// ==========================================

const emit = defineEmits(['skill-click', 'chart-ready'])

// ==========================================
// 技能分类算法
// ==========================================

/**
 * 岗位相关的技能分类映射配置
 * 每个岗位包含不同的技能维度关键词
 */
const CATEGORY_SKILL_MAPPING = {
  technology: {
    technical: {
      label: '技术能力',
      keywords: [
        'JavaScript', 'TypeScript', 'Python', 'Java', 'Go', 'Rust', 'C++', 'C#',
        'Vue', 'React', 'Angular', 'Node.js', 'Express', 'Django', 'Spring',
        'MySQL', 'PostgreSQL', 'MongoDB', 'Redis', 'Elasticsearch',
        'Docker', 'Kubernetes', 'AWS', 'Azure', 'GCP', 'CI/CD',
        'Git', 'Linux', 'Nginx', 'REST API', 'GraphQL', 'WebSocket',
        'HTML', 'CSS', 'Sass', 'Tailwind', 'Webpack', 'Vite',
        'TensorFlow', 'PyTorch', 'Machine Learning', 'AI', '算法',
        '数据结构', '数据库', '前端', '后端', '全栈', '架构', '微服务'
      ]
    },
    soft: {
      label: '软技能',
      keywords: [
        '沟通', '团队协作', '领导力', '问题解决', '时间管理',
        '项目管理', '创意思维', '批判性思维', '适应能力', '学习能力',
        'presentation', 'negotiation', 'collaboration', 'leadership',
        'communication', 'teamwork', 'problem-solving', 'creativity'
      ]
    },
    experience: {
      label: '项目经验',
      keywords: [
        '项目经验', '工作经验', '实习', '创业', '开源', '个人项目',
        '项目', '产品', '运营', '营销', '设计', '测试', '运维',
        '项目管理', '敏捷', 'Scrum', 'DevOps'
      ]
    },
    domain: {
      label: '领域知识',
      keywords: [
        '金融', '电商', '教育', '医疗', '游戏', '社交', '媒体',
        '物联网', '区块链', '安全', '大数据', '云计算', '移动互联网',
        'enterprise', 'fintech', 'healthcare', 'education', 'gaming'
      ]
    }
  },
  
  finance: {
    financial_analysis: {
      label: '财务分析',
      keywords: [
        '财务报表分析', '财务建模', '现金流分析', '盈利能力分析', '杜邦分析',
        '偿债能力分析', '比率分析', '运营资本管理', '预算分析', '业务盈利能力分析',
        '财务分析', '报表分析', 'Financial Statement Analysis', '估值建模',
        '财务预测模型', 'Cash Flow Analysis', 'ROE分析', '利润率分析'
      ]
    },
    accounting: {
      label: '会计核算',
      keywords: [
        '管理会计', '总账会计', '应收应付会计', '固定资产会计', '存货核算',
        '费用报销审核', '出纳管理', '银行对账', '账务处理', '成本核算',
        '总账核算', 'AP/AR Accounting', '资产管理', '记账', '凭证录入'
      ]
    },
    tax_audit: {
      label: '税务与审计',
      keywords: [
        '税务筹划', '企业所得税', '增值税', '个人所得税', '税务合规',
        '税务申报', '内部审计', '外部审计', '财务审计', '合规审计',
        '税务风险', '转让定价', 'Tax Planning', '审计报告'
      ]
    },
    financial_management: {
      label: '财务管理',
      keywords: [
        '预算管理', '成本控制', '资金管理', '财务规划', '投资分析',
        '融资管理', '风险管理', '内部控制', '财务制度', '资金预算',
        '全面预算', 'Cost Control', '资金调度', '财务决策'
      ]
    }
  },
  
  sales: {
    market_research: {
      label: '市场调研',
      keywords: [
        '市场调研', '用户调研', '竞品分析', '市场分析', '数据分析',
        '用户画像', '市场规模', '市场趋势', '行业分析', '调研报告',
        'Market Research', '问卷调查', '访谈', '数据收集', '市场洞察'
      ]
    },
    brand_marketing: {
      label: '品牌推广',
      keywords: [
        '品牌策略', '品牌定位', '品牌传播', '内容营销', '社交媒体',
        '公关传播', '品牌形象', '广告投放', '品牌管理', '数字营销',
        'Brand Strategy', '营销策划', '推广方案', '品牌建设'
      ]
    },
    event_planning: {
      label: '活动策划',
      keywords: [
        '活动策划', '活动执行', '线下活动', '线上活动', '促销活动',
        '发布会', '展会策划', '营销活动', '活动运营', 'Event Planning',
        '活动方案', '活动效果', '活动预算', '执行管理'
      ]
    },
    channel_expansion: {
      label: '渠道拓展',
      keywords: [
        '渠道拓展', '渠道管理', '合作伙伴', '代理商管理', '分销渠道',
        '销售渠道', '渠道运营', '渠道策略', '商务拓展', 'Channel Development',
        '合作伙伴关系', '渠道维护', 'BD', '渠道建设'
      ]
    },
    customer_operations: {
      label: '客户运营',
      keywords: [
        '客户关系', '客户维护', '客户服务', '客户管理', 'CRM',
        '用户运营', '会员运营', '客户满意度', '客户回访', '售后支持',
        'Customer Service', '客户维系', '客户洞察', '服务优化'
      ]
    }
  }
}

/**
 * 获取指定岗位的技能分类配置
 * @param {string} category - 岗位类型
 * @returns {Object} 技能分类配置
 */
function getSkillCategories(category) {
  return CATEGORY_SKILL_MAPPING[category] || CATEGORY_SKILL_MAPPING.technology
}

/**
 * 技能分类函数
 * @param {string} skillName - 技能名称
 * @param {string} category - 岗位类型
 * @returns {string} 分类标识
 */
function classifySkill(skillName, category = 'technology') {
  const name = skillName.toLowerCase()
  const skillCategories = getSkillCategories(category)
  
  for (const [categoryKey, config] of Object.entries(skillCategories)) {
    if (config.keywords.some(keyword => 
      name.includes(keyword.toLowerCase()) || 
      keyword.toLowerCase().includes(name)
    )) {
      return categoryKey
    }
  }
  
  return 'other'
}

// ==========================================
// 数据处理
// ==========================================

/**
 * 处理后的雷达图数据
 */
const radarData = computed(() => {
  if (!props.skills || props.skills.length === 0) {
    return {
      dimensions: [],
      values: [],
      categories: []
    }
  }
  
  // 如果提供了自定义维度，直接使用
  if (props.customDimensions) {
    return {
      dimensions: props.customDimensions,
      values: props.skills.map(s => s.value),
      categories: props.skills.map(s => s.category || classifySkill(s.name, props.category))
    }
  }
  
  // 自动生成维度配置
  const dimensions = props.skills.map(skill => ({
    name: skill.name,
    max: skill.max || 100
  }))
  
  const values = props.skills.map(skill => skill.value)
  const categories = props.skills.map(skill => 
    skill.category || classifySkill(skill.name, props.category)
  )
  
  return { dimensions, values, categories }
})

/**
 * 按分类聚合数据（用于多系列雷达图）
 */
const categorySeries = computed(() => {
  if (!props.showCategory) {
    return null
  }
  
  const skillCategories = getSkillCategories(props.category)
  const categoryMap = new Map()
  
  props.skills.forEach((skill, index) => {
    const category = radarData.value.categories[index]
    
    if (!categoryMap.has(category)) {
      categoryMap.set(category, {
        name: skillCategories[category]?.label || '其他',
        values: new Array(props.skills.length).fill(0)
      })
    }
    
    categoryMap.get(category).values[index] = skill.value
  })
  
  return Array.from(categoryMap.entries()).map(([key, data]) => ({
    category: key,
    name: data.name,
    values: data.values
  }))
})

// ==========================================
// 主题颜色
// ==========================================

const themeColors = computed(() => {
  const isDark = props.theme === 'dark'
  
  return {
    // 基础色
    background: isDark ? '#1e293b' : '#f8fafc',
    text: isDark ? '#f1f5f9' : '#1e293b',
    textMuted: isDark ? '#94a3b8' : '#64748b',
    border: isDark ? 'rgba(255,255,255,0.1)' : 'rgba(0,0,0,0.05)',
    
    // 系列色（基于设计系统）
    series: [
      '#2563EB', // primary
      '#F97316', // cta
      '#10B981', // success
      '#3B82F6', // secondary
      '#8B5CF6', // purple
      '#EC4899'  // pink
    ],
    
    // 雷达图样式
    radar: {
      axisLine: isDark ? 'rgba(255,255,255,0.15)' : 'rgba(0,0,0,0.1)',
      splitLine: isDark ? 'rgba(255,255,255,0.1)' : 'rgba(0,0,0,0.08)',
      splitArea: isDark 
        ? ['rgba(255,255,255,0.02)', 'rgba(255,255,255,0.04)']
        : ['rgba(255,255,255,0.8)', 'rgba(255,255,255,0.95)']
    }
  }
})

// ==========================================
// ECharts 配置
// ==========================================

const chartOption = computed(() => {
  const colors = themeColors.value
  
  const baseOption = {
    backgroundColor: 'transparent',
    
    title: {
      text: props.title,
      left: 'center',
      top: 10,
      textStyle: {
        color: colors.text,
        fontSize: 16,
        fontWeight: 600,
        fontFamily: 'Inter, sans-serif'
      }
    },
    
    tooltip: {
      trigger: 'item',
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
        if (!params.data || !radarData.value.dimensions.length) return ''
        const seriesColor = colors.series[params.seriesIndex % colors.series.length]

        const items = params.data.value.map((val, idx) => {
          const dim = radarData.value.dimensions[idx]
          return `<div style="display:flex;justify-content:space-between;gap:16px;margin-bottom:4px;">
            <span style="color:#64748B;">${dim?.name || ''}</span>
            <span style="font-weight:600;color:${seriesColor};">${val}</span>
          </div>`
        }).join('')

        return `<div>
          <div style="font-weight:600;margin-bottom:8px;color:#1E293B;">${params.seriesName}</div>
          ${items}
        </div>`
      }
    },
    
    legend: {
      show: props.showLegend && categorySeries.value && categorySeries.value.length > 1,
      bottom: 10,
      textStyle: {
        color: colors.textMuted,
        fontFamily: 'Inter, sans-serif'
      },
      itemWidth: 16,
      itemHeight: 10,
      itemGap: 16
    },
    
    radar: {
      center: ['50%', '55%'],
      radius: '62%',
      startAngle: 90,
      splitNumber: 5,

      shape: 'polygon',

      axisName: {
        color: colors.textMuted,
        fontSize: 12,
        fontFamily: 'Inter, sans-serif',
        fontWeight: 500
      },

      axisLine: {
        lineStyle: {
          color: colors.radar.axisLine,
          width: 1.2
        }
      },

      splitLine: {
        lineStyle: {
          color: colors.radar.splitLine,
          width: 1
        }
      },

      splitArea: {
        show: true,
        areaStyle: {
          color: colors.radar.splitArea
        }
      },

      indicator: radarData.value.dimensions
    },
    
    series: []
  }
  
  // 单系列数据
  if (!categorySeries.value || categorySeries.value.length <= 1) {
    baseOption.series = [{
      type: 'radar',
      name: props.title,
      data: [{
        value: radarData.value.values,
        name: props.title,
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: colors.series[0] + '45' },
            { offset: 1, color: colors.series[0] + '10' }
 ])
        },
        lineStyle: {
          color: colors.series[0],
          width: 2.5,
          shadowColor: colors.series[0] + '40',
          shadowBlur: 8,
          shadowOffsetY: 3
        },
        itemStyle: {
          color: colors.series[0],
          borderWidth: 2,
          borderColor: '#fff'
        }
      }],

      emphasis: {
        lineStyle: {
          width: 3.5
        },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: colors.series[0] + '60' },
            { offset: 1, color: colors.series[0] + '18' }
 ])
        },
        itemStyle: {
          shadowBlur: 10,
          shadowColor: colors.series[0] + '60'
        }
      },
      animationDuration: 1000,
      animationEasing: 'cubicOut'
    }]
  } else {
    // 多系列数据（按分类显示）
    baseOption.series = categorySeries.value.map((series, index) => {
      const seriesColor = colors.series[index % colors.series.length]
      return {
        type: 'radar',
        name: series.name,
        data: [{
          value: series.values,
          name: series.name,
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: seriesColor + '40' },
              { offset: 1, color: seriesColor + '0C' }
    ])
          },
          lineStyle: {
            color: seriesColor,
            width: 2.5,
            shadowColor: seriesColor + '35',
            shadowBlur: 6,
            shadowOffsetY: 2
          },
          itemStyle: {
            color: seriesColor,
            borderWidth: 2,
            borderColor: '#fff'
          }
        }],

        emphasis: {
          lineStyle: {
            width: 3.5
          },
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: seriesColor + '55' },
              { offset: 1, color: seriesColor + '15' }
    ])
          },
          itemStyle: {
            shadowBlur: 10,
            shadowColor: seriesColor + '60'
          }
        },
        animationDuration: 1000,
        animationEasing: 'cubicOut'
      }
    })
  }
  
  return baseOption
})

// ==========================================
// ECharts 实例管理
// ==========================================

const chartRef = ref(null)
const chartInstance = shallowRef(null)

/**
 * 初始化图表
 */
function initChart() {
  if (!chartRef.value) return
  
  // 销毁旧实例
  if (chartInstance.value) {
    chartInstance.value.dispose()
  }
  
  // 创建新实例
  chartInstance.value = echarts.init(chartRef.value)
  
  // 设置配置
  chartInstance.value.setOption(chartOption.value)
  
  // 绑定事件
  chartInstance.value.on('click', (params) => {
    const skillIndex = params.data?.value?.findIndex((_, i) => 
      radarData.value.dimensions[i]?.name === params.name
    )
    
    if (skillIndex !== -1 && props.skills[skillIndex]) {
      emit('skill-click', {
        skill: props.skills[skillIndex],
        index: skillIndex,
        category: radarData.value.categories[skillIndex]
      })
    }
  })
  
  emit('chart-ready', chartInstance.value)
}

/**
 * 更新图表
 */
function updateChart() {
  if (chartInstance.value) {
    chartInstance.value.setOption(chartOption.value, { notMerge: true })
  } else {
    initChart()
  }
}

/**
 * 处理窗口大小变化
 */
function handleResize() {
  chartInstance.value?.resize()
}

// ==========================================
// 生命周期
// ==========================================

onMounted(() => {
  initChart()
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  chartInstance.value?.dispose()
  chartInstance.value = null
})

// 监听数据和主题变化
watch(() => [props.skills, props.theme, props.title], () => {
  updateChart()
}, { deep: true })

// ==========================================
// 公开方法
// ==========================================

defineExpose({
  /**
   * 获取图表实例
   */
  getChartInstance: () => chartInstance.value,
  
  /**
   * 刷新图表
   */
  refresh: () => updateChart(),
  
  /**
   * 调整大小
   */
  resize: () => handleResize(),
  
  /**
   * 导出图片
   */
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
  <div 
    ref="chartRef" 
    class="skill-radar"
    :style="{
      width: size.width,
      height: size.height
    }"
  />
</template>

<style scoped lang="scss">
.skill-radar {
  min-height: 300px;
  min-width: 300px;
  transition: opacity 200ms ease;
  
  &:empty {
    display: flex;
    align-items: center;
    justify-content: center;
    background: var(--glass-background, rgba(255, 255, 255, 0.8));
    border-radius: 12px;
    
    &::after {
      content: '加载中...';
      color: var(--color-text-muted, #64748b);
      font-family: 'Inter', sans-serif;
    }
  }
}
</style>
