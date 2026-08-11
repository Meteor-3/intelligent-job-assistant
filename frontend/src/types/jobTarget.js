/**
 * @typedef {Object} JobTarget
 * @description 标准化匹配目标岗位接口。
 * 这是JobMatch接收的统一输入格式，无论是模板岗位还是真实岗位，
 * 都会先转换为这个标准形状再传入匹配流程。
 * 未来接入真实岗位数据时，只需添加新的adapter函数。
 * @property {string} id - 岗位标识（模板ID或真实岗位ID）
 * @property {string} title - 岗位名称
 * @property {string} category - 岗位类别（technology/finance/sales等）
 * @property {string[]} requiredSkills - 必需技能列表
 * @property {string[]} preferredSkills - 优先技能列表
 * @property {number|null} minExperienceYears - 最低经验年限
 * @property {number|null} maxExperienceYears - 最高经验年限
 * @property {string} educationLevel - 学历要求
 * @property {string} description - 岗位描述
 * @property {string[]} responsibilities - 典型职责列表
 * @property {string} [company] - 公司名称（真实岗位可能有，模板为空）
 * @property {string} [location] - 工作地点（真实岗位可能有，模板为空）
 * @property {string} [salaryRange] - 薪资范围（真实岗位可能有，模板为空）
 * @property {string} sourceType - 来源类型 ('template' | 'real')
 * @property {string} sourceId - 来源原始ID
 */

/**
 * 将模板岗位数据转换为标准JobTarget格式
 * @param {Object} template - 从useJobTemplates获取的模板数据
 * @returns {JobTarget} 标准化匹配目标
 */
export function templateToJobTarget(template) {
  return {
    id: `template-${template.id}`,
    title: template.title || '',
    category: template.category || '',
    requiredSkills: [...(template.requiredSkills || [])],
    preferredSkills: [...(template.preferredSkills || [])],
    minExperienceYears: template.experienceRange?.minYears ?? null,
    maxExperienceYears: template.experienceRange?.maxYears ?? null,
    educationLevel: template.educationLevel || 'any',
    description: template.description || '',
    responsibilities: [...(template.typicalResponsibilities || [])],
    company: '',
    location: '',
    salaryRange: '',
    sourceType: 'template',
    sourceId: template.id
  }
}
