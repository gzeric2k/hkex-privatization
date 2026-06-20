# 港股私有化分析系统
## HK Privatization Analysis System

基于 WorkBuddy Agent 架构的多 Agent 协作系统，对港交所（HKEX）2016-2026 年间的港股私有化案例进行全量扫描、数据提取和结构化分析。

---

## 系统架构

```
privatization-analysis/
├── main.py                         # 主协调器
├── README.md                       # 本文档
│
├── scripts/                        # Sub-agent 脚本
│   ├── case_hunter.py              # 案例发现
│   ├── timeline_analyzer.py        # 时间线分析
│   ├── conditions_analyzer.py      # 前提条件分析
│   ├── pricing_analyzer.py         # 定价与溢价分析
│   ├── price_performance.py        # 股价表现分析
│   ├── qa_checker.py               # QA 验证
│   ├── db_manager.py               # SQLite 数据库管理
│   ├── report_generator.py         # 报告生成
│   ├── run_log.py                  # 活动日志
│   ├── hkex_privatization_downloader.py  # HKEX 公告下载器
│   ├── scan_10_years.py            # 10年全量扫描
│   ├── enrich_cases.py             # 案例清洗分类
│   ├── analyze_titles.py           # 公告标题分析
│   ├── download_earliest.py        # 初始公告下载
│   ├── download_and_extract_v3.py  # 批量下载+提取v3
│   ├── extract_pdf_data.py         # PDF 数据提取
│   ├── extract_pdf_v2.py           # PDF 提取 v2
│   ├── extract_voting.py           # 投票数据提取
│   └── compare_pdf_libs.py         # PDF 库对比测试
│
├── skills/                         # Skill 定义
│   ├── case-hunter/SKILL.md
│   ├── timeline-analyzer/SKILL.md
│   ├── conditions-analyzer/SKILL.md
│   ├── pricing-analyzer/SKILL.md
│   ├── price-performance/SKILL.md
│   ├── qa-checker/SKILL.md
│   ├── db-manager/SKILL.md
│   └── report-generator/SKILL.md
│
├── data/                           # 数据文件
│   ├── privatization.db            # SQLite 主数据库 (461 cases)
│   ├── case_index.json             # 案例索引
│   ├── all_privatization_cases.json # 10年扫描原始数据 (2581条公告)
│   ├── best_announcements.json     # 最佳公告选择
│   ├── pdf_extraction_v2.json      # PDF 提取结果 v2
│   ├── pdf_extraction_v3.json      # PDF 提取结果 v3
│   ├── voting_extraction.json      # 投票提取结果
│   ├── enriched_cases.json         # 清洗后案例
│   ├── HKEX_HeadlineCategories_c.pdf     # 港交所头条类别官方PDF
│   ├── HKEX_HeadlineCategories_text.txt  # 官方PDF全文文本
│   ├── announcements_pdf/          # 第一版PDF (129份)
│   ├── announcements_pdf_v2/       # 初始版PDF (118份)
│   ├── announcements_pdf_v3/       # 修正初始版PDF (126份)
│   └── announcements_vote_pdf/     # 投票公告PDF (124份)
│
└── output/                         # 输出报告
    ├── reports/
    │   ├── 00751/                  # 创维集团 (进行中)
    │   │   └── 00751_full_report.md
    │   ├── 01169/                  # 海尔电器
    │   │   └── 01169_full_report.md
    │   ├── 01337/                  # 雷蛇
    │   │   └── 01337_full_report.md
    │   ├── 01880/                  # 百丽国际
    │   │   ├── 01880_full_report.md
    │   │   └── 01880_export.json
    │   ├── in_progress_announcements.md   # 进行中案例公告列表
    │   ├── failed_cases_final.md          # 失败案例汇总
    │   ├── conditions_summary.md          # 条件要求汇总
    │   ├── precedent_conditions.md        # 先决条件类型统计
    │   ├── final_verification_report.md   # 最终验证报告
    │   └── timeline_report.html           # 交互式时间线
    ├── comparison/
    │   └── cases_comparison.md     # 跨案例对比
    └── logs/                       # 活动日志
```

---

## 工作流程

### 第一阶段：数据扫描
```
scan_10_years.py
├── 逐年扫描 2016-2026 (12个月/次)
├── 每个年份搜索两个分类:
│   ├── category=0 (当前上市证券)
│   └── category=1 (已除牌证券)
├── 使用私有化分类码: t1code=10000, t2Gcode=7, t2code=17600
└── 结果: 2,581 条公告, 510 家上市公司
```

### 第二阶段：数据清洗
```
enrich_cases.py
├── 排除非私有化条目 (银行优先股赎回、债务证券等)
├── 按标题关键词分类 (私有化/收购/重组)
├── 按状态分类 (Completed/Failed/In Progress)
└── 导入 SQLite 数据库
```

### 第三阶段：PDF 下载与提取
```
download_earliest.py     → 下载初始提案PDF
extract_pdf_v2.py         → 用 PyMuPDF 提取价格/溢价/法律基础
extract_voting.py         → 从投票结果公告提取投票通过率
```

### 第四阶段：质量验证
```
qa_checker.py
├── 数据完整性检查
├── 逻辑一致性检查 (Premium 计算校验)
├── 投票门槛校验 (75% 通过 / 10% 反对)
└── 交叉验证: 联网搜索 vs HKEX公告
```

---

## 数据源

### HKEX API
- **端点**: `https://www1.hkexnews.hk/search/titleSearchServlet.do`
- **私有化分类码**: `t1code=10000, t2Gcode=7, t2code=17600`
- **关键参数**:
  - `category=0`: 当前上市证券
  - `category=1`: 已除牌证券 (必须使用!)
  - `stockId=-1`: 全市场搜索

### HKEX 头条类别 (Headline Categories)
官方 PDF: `data/HKEX_HeadlineCategories_c.pdf`

私有化相关头条类别:
| 头条类别 (第3级) | 文档类型 | 说明 |
|---|---|---|
| 私有化/撤销或取消证券上市 | 公告及通告 | 私有化提案/进展/结果 |
| 私有化/撤销证券上市 | 通函 | 私有化计划文件 |
| 《收购守则》所指的受要约公司刊发的公告 | 公告及通告 | 被收购方公告 |
| 《收购守则》所指的要约公司刊发的公告 | 公告及通告 | 收购方公告 |
| 集团重组或协议安排 | 公告及通告 | 重组/协议安排 |

### 分类判断逻辑

**Completed = 私有化成功**
- 最后公告含: `生效` / `完成` / `实施合并` / `完成强制收购`
- 排除: `失效` / `终止` 同时出现

**Failed/Withdrawn = 私有化失败**
- 最后公告含: `失效` / `终止` / `撤回`(且无`完成`前置)
- 投票未通过: 赞成<75% 或反对>10%

**Excluded = 非私有化**
- ETF/DR/二次上市退市
- 新加坡等非港交所退市

---

## 最终数据状态

```
privatization.db — 461 total cases
├── Completed:        183  ✅ 私有化成功完成
├── Failed/Withdrawn:  21  ❌ 真实私有化失败（投票未达标/先决条件未满足/接纳不足等）
├── In Progress:        6  ⏳ 进行中/待确认
└── Excluded:         251  ⛔ 非私有化（强制除牌、自愿退市、收购终止、吸收合并等）
```

### Completed 案例数据覆盖率 (183个)

| 字段 | 覆盖率 | 提取方式 |
|------|:------:|----------|
| 要约价格 | 142/183 (78%) | PyMuPDF + 正则提取 |
| 溢价率 | 107/183 (58%) | PyMuPDF + 正则提取 |
| 投票通过率 | 95/183 (52%) | 投票公告PDF提取 |
| 法律基础 | 133/183 (73%) | 标题+正文分析 |
| 私有化周期 | 179/183 (98%) | 公告时间线计算 |
| 先决条件 | 120/183 (66%) | 条款公告PDF提取 |

### 私有化周期统计 (179个有数据)

| 指标 | 天数 |
|:----:|:----:|
| 中位数 | 124天 |
| 平均 | 154天 |
| 最短 | 6天 |
| 最长 | 2,694天 |

**典型区间: 3-6个月** (61-180天占70%+)

---

## 命令行速查

```bash
# 数据库
python scripts/db_manager.py --init          # 初始化
python scripts/db_manager.py --stats          # 统计
python scripts/db_manager.py --list Completed # 列出已完成
python scripts/db_manager.py --list Failed/Withdrawn # 列出失败

# 分析
python main.py --init                         # 初始化案例库
python main.py --list                         # 列出所有案例
python main.py --analyze 01880                # 单案例完整分析
python main.py --compare 01880 01169 01337    # 多案例对比

# 扫描
python scripts/scan_10_years.py               # 10年全量扫描

# 报告
python scripts/report_generator.py --report 01880          # 生成报告
python scripts/report_generator.py --compare 01880 01169   # 对比报告
python scripts/report_generator.py --export 01880          # JSON导出

# QA & 日志
python scripts/qa_checker.py --stock 01880                # QA验证
python scripts/run_log.py --summary                       # 活动汇总
python scripts/run_log.py --recent 10                     # 最近活动
```

---

## 项目根目录

本项目运行于 `G:\Investment_Portfolio\Privitisation-HKEX\privatization-analysis`。

构建日期: 2026-05-29
