---
title: "Report Generator Skill"
summary: "从数据库读取数据，生成结构化分析报告"
---

# Report Generator

**Purpose:** 从数据库或 JSON 索引读取案例数据，生成结构化的分析报告（Markdown）和 JSON 导出。

## 输出格式

- **单案例报告**: Markdown with 案例概览/时间线/定价/条件/股价表现/QA验证
- **多案例对比**: Markdown comparison table
- **JSON导出**: 完整结构化数据 + 子分析结果

## 命令

```bash
# 单案例报告
python scripts/report_generator.py --report 01880

# 多案例对比
python scripts/report_generator.py --compare 01880 01169 01337

# JSON 导出
python scripts/report_generator.py --export 01880
```

## 输出目录

- `output/reports/{stock_code}/` — 单案例报告
- `output/comparison/` — 多案例对比
