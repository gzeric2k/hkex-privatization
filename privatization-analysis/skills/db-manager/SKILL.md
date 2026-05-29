---
title: "Database Manager Skill"
summary: "SQLite本地持久化层，管理案例、公告、分析结果的结构化存储"
---

# Database Manager

**Purpose:** 统一的本地持久化层。所有案例、公告、分析运行记录、价格数据通过 SQLite 数据库管理，替代松散 JSON 文件。

## 数据库表结构

| 表 | 用途 | 关键字段 |
|-----|------|---------|
| `cases` | 案例主表 | stock_code, company, dates, prices, status |
| `announcements` | 已下载/发现的公告 | stock_code, date, title, link, pdf_path |
| `analysis_runs` | 每次sub-agent运行记录 | stock_code, agent, status, result_json, qa_passed |
| `price_history` | 历史股价数据 | stock_code, date, price_hkd |

## 命令

```bash
# 初始化数据库
python scripts/db_manager.py --init

# 从 JSON 索引导入已有案例
python scripts/db_manager.py --import-json data/case_index.json

# 查看统计
python scripts/db_manager.py --stats

# 列出案例
python scripts/db_manager.py --list all

# 查看案例详情
python scripts/db_manager.py --show 01880
```

## 集成

Coordinator 在所有 sub-agent 完成后调用 `save_analysis_run()` 持久化结果。
Report Generator 从数据库读取数据生成报告。
