---
title: "Conditions Analyzer Skill"
summary: "Analyze privatization prerequisites, legal conditions, and shareholder voting results"
---

# Conditions Analyzer

**Purpose:** Analyze the pre-conditions required for a successful HK privatization, covering regulatory, shareholder, and legal requirements. Also determine whether a failed privatization was due to shareholder vote rejection or other causes.

## Three Voting Thresholds (HK Takeovers Code)

For **Scheme of Arrangement**:
1. **75% Approval**: At least 75% of votes cast by independent shareholders must approve
2. **10% Opposition**: No more than 10% of votes cast by independent shareholders may oppose (HK CO 673 cases only; Cayman/Bermuda have no fixed cap)
3. **Court Sanction**: The court must approve the scheme as fair and reasonable

For **Voluntary Offer** (H股回购要约):
- 90% acceptance threshold for compulsory acquisition
- H股类别股东大会: ≥75% approval, opposition ≤10%

## Detecting Vote Failure from Announcements

When analyzing a failed privatization case, check the **last announcement** and **second-to-last announcement** for voting-related keywords:

### Step 1: Check announcement titles

Search for these keywords in the title of the last 2-3 announcements:

| Keyword | Meaning |
|---------|---------|
| `投票結果` / `表決結果` | Shareholder voting result announced |
| `法院會議結果` / `股東大會結果` | Court meeting / EGM result |
| `反對` / `否決` / `不獲批准` | Plan was rejected/voted down |
| `失效` / `終止` | Plan lapsed / terminated |
| `合併終止` | Merger terminated (often due to vote failure) |

### Step 2: Identify failure mode

After finding a voting-related announcement, determine the specific failure reason:

| Title Pattern | Likely Cause |
|---------------|-------------|
| `法院會議結果` + `失效` | Plan passed court meeting but conditions not met, OR plan rejected and lapsed |
| `投票結果` + `合併終止` | Shareholder vote failed → merger terminated |
| `H股類別股東大會` + `投票結果` | H股 shareholder class meeting voted (check if ≥75% threshold was met) |
| `失效` (alone) | Conditions not satisfied within deadline |

### Step 3: Extract actual vote percentage from PDF

When a voting result announcement is found, download the PDF and extract the actual vote percentage using PyMuPDF:

```python
import fitz, re
doc = fitz.open(pdf_path)
text = ''
for page in doc:
    text += page.get_text() + '\n'
doc.close()
t = re.sub(r'\s+', ' ', text)

# Pattern 1: "XX.XX% 赞成的票数"
vote_match = re.search(r'(\d+\.\d{2})\s*%\s*.*?(?:贊成|通過|批准)', t)

# Pattern 2: "XX.XX% 反对"
oppose_match = re.search(r'反對.*?(\d+\.\d{2})\s*%', t)

# Pattern 3: "计划/建议不获批准" (plan was not approved)
rejected_match = re.search(r'計劃.*不獲批准|建議.*不獲批准|議案.*不獲通過', t)
```

### Step 4: Cross-reference with known thresholds

| Scenario | Threshold | Vote Failed If |
|----------|-----------|----------------|
| Cayman 86 Scheme | ≥75% votes at court meeting | Yes% < 75% |
| Bermuda 99 Scheme | ≥75% votes at court meeting | Yes% < 75% |
| HK CO 673 Scheme | ≥75% + ≤10% oppose | Yes% < 75% OR No% > 10% |
| H股回购要约 | ≥75% H股类别股东 | Yes% < 75% |

## Commands

```bash
# Analyze conditions for a single case
python scripts/conditions_analyzer.py --stock 01880 --output ./output/reports

# Check voting failure for a failed case
python scripts/vote_analyzer.py --stock 00533

# Batch-check all failed cases for voting results
python scripts/conditions_analyzer.py --check-failed-votes
```

## Legal Framework

- Cayman Islands companies: Section 86, Companies Act — no fixed opposition cap
- Bermuda companies: Section 99, Companies Act — no fixed opposition cap
- Hong Kong companies: Section 673/674, Companies Ordinance — opposition ≤10% of disinterested shares
- PRC companies (A+H absorption): Article 172, PRC Company Law — ≥2/3 shareholder approval

## Notes

- Always check the last 2 announcements, not just the last one — the voting result may be the second-to-last, followed by a "lapsed" announcement
- In some cases (e.g., 复宏汉霖 02696), the vote result and termination are in the SAME announcement
- For 利福中国 (02136), the meeting result announcement showed 60.15% yes < 75% and 17.25% no > 10% — both thresholds failed
- For 亚洲水泥 (00743), the meeting result showed 45.47% yes < 75% and 30.58% no > 10%
