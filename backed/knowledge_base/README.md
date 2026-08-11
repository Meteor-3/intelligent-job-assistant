# Knowledge Base

本目录用于存放多岗位簇扩展所需的知识库文件。

## 目录用途

支持技术开发、财务会计、市场销售三大岗位簇（Category）的求职辅助功能：
- 技能提取（skills）
- JD匹配建议
- 面试题目选择

## 文件命名规范

| 文件 | 用途 | 说明 |
|------|------|------|
| `categories.json` | 岗位簇定义 | 包含3个岗位簇及其子岗位列表 |
| `skills_technology.json` | 技术开发技能词典 | 50+技能，含名称、同义词、子岗位分类 |
| `skills_finance.json` | 财务会计技能词典 | 50+技能，含名称、同义词、子岗位分类 |
| `skills_sales.json` | 市场销售技能词典 | 50+技能，含名称、同义词、子岗位分类 |
| `skills_common.json` | 通用技能词典 | 跨岗位共享技能，加载时与category-specific叠加 |
| `questions_technology.json` | 技术题库 | 技术开发面试题目，按子岗位分类 |
| `questions_finance.json` | 财务题库 | 财务会计面试题目，按子岗位分类 |
| `questions_sales.json` | 市场题库 | 市场销售面试题目，按子岗位分类 |

## 加载策略

- 技能词典采用 **common + category-specific** 叠加加载策略
- 通用技能（skills_common.json）与岗位特定技能合并使用
- 面试题目按 `job_category`（Interview字段）过滤后再按题库分类过滤

## 数据模型对应

| 模型 | 字段 | 说明 |
|------|------|------|
| User | `category` | 用户岗位偏好（technology/finance/sales） |
| JobDescription | `category` | JD岗位字段 |
| Interview | `job_category` | 面试岗位（避免与题库categories混淆） |

## API

- `GET /api/v1/job-categories` - 岗位簇列表（独立router，非questions.py）

## 状态说明

当前阶段仅创建目录结构和岗位簇定义。后续任务逐步补充：
- Task 3-5: 技能词典编写（并行）
- Task 6: 岗位定义配置（已部分完成）
- Task 7-9: 题库生成与迁移（并行）

## QA验证

```bash
python -c "import os; path='backend/knowledge_base'; print('Directory exists:', os.path.exists(path)); print('Files:', os.listdir(path) if os.path.exists(path) else 'N/A')"
```
