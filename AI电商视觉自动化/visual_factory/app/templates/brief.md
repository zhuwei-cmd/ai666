# {{ project.name }} · 视觉 Brief

## 1. 项目目标
{{ project.goal or '提升货架点击与详情页转化' }}

## 2. 产品事实
{% for key, value in project.product_facts.items() -%}
- **{{ key }}**：{{ value }}
{% endfor %}

## 3. 竞品与用户洞察
{{ competitor_summary }}

## 4. 核心定位
{{ positioning }}

## 5. 视觉主题
{{ theme }}

## 6. 双受众表达
- {{ '孩子' if children_cup else '使用者' }}视角：{{ child_message }}
- {{ '父母' if children_cup else '采购者' }}视角：{{ parent_message }}

## 7. 设计规则
{{ design_rules }}

## 8. 图片角色
{% for spec in specs -%}
{{ loop.index }}. **{{ spec.role }}**：{{ spec.message }}（回答：{{ spec.question }}）
{% endfor %}

## 9. 风险与待确认
{{ risks }}
