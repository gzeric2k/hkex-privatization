#!/usr/bin/env python3
"""
补全ODI审批类型数据 - 从所有数据源（JSON公告标题 + PDF + DB notes）提取
发改委、商务厅、外管局等审批条件
"""
import json, re, sys, os
import sqlite3

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding='utf-8')

# ============ 定义所有审批类型关键词 ============
CONDITION_CATEGORIES = {
    "发改委审批": [
        r'发改', r'發改', r'NDRC',
    ],
    "商务部审批": [  # 商务部/商务厅 (both simplified & traditional)
        r'商务[部厅]', r'商務[部廳]', r'MOFCOM',
    ],
    "国资委审批": [
        r'国资', r'國資', r'SASAC',
    ],
    "外管局审批": [
        r'外汇', r'外匯', r'外管', r'SAFE',
    ],
    "境外直接投资(ODI)审批": [
        r'境外直接', r'ODI',
    ],
    "证监会审批": [
        r'证监', r'SFC',
    ],
    "反垄断审批(市场监管总局)": [
        r'反垄断', r'市场监督', r'市场監管', r'SAMR', r'市监总局',
    ],
    "外商投资审批": [
        r'外商投资', r'外商直接', r'FDI',
    ],
    "银保监会审批": [
        r'银保监', r'银监', r'保监', r'CBIRC',
    ],
    "香港高等法院批准": [
        r'香港.*高等法院', r'Hong Kong.*High Court', r'法院.*批准',
    ],
    "开曼/百慕大大法院批准": [
        r'开曼.*大法院', r'百慕大.*大法院', r'Grand Court', r'Supreme Court.*Bermuda', r'Supreme Court.*Cayman',
    ],
}

def extract_conditions_from_text(text):
    """Extract condition types from a text block."""
    found = set()
    for category, patterns in CONDITION_CATEGORIES.items():
        for pattern in patterns:
            if re.search(pattern, text, re.IGNORECASE):
                found.add(category)
                break
    return found

def scan_json_announcements():
    """Scan all announcement titles in JSON for ODI-related conditions."""
    json_path = os.path.join(BASE_DIR, 'data', 'all_privatization_cases.json')
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    results = {}
    for c in data['cases']:
        code = c.get('stock_code', '')
        name = c.get('stock_name', '') or c.get('company_name', '')
        status = c.get('status', '')
        anns = c.get('announcements', [])
        
        all_conditions = set()
        condition_sources = {}  # category -> [source snippets]
        
        for a in anns:
            title = a.get('title', '')
            title_clean = re.sub(r'[\r\n]+', ' ', title)
            conditions = extract_conditions_from_text(title_clean)
            
            for cond in conditions:
                all_conditions.add(cond)
                if cond not in condition_sources:
                    condition_sources[cond] = []
                snippet = title_clean[:120]
                condition_sources[cond].append(snippet)
        
        if all_conditions:
            results[code] = {
                'name': name,
                'status': status,
                'conditions': sorted(all_conditions),
                'sources': condition_sources,
            }
    
    return results

def scan_db_notes():
    """Scan database notes for ODI-related conditions."""
    db_path = os.path.join(BASE_DIR, 'data', 'privatization.db')
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    
    c.execute("SELECT stock_code, company_name, status, notes FROM cases WHERE notes IS NOT NULL AND notes != ''")
    rows = c.fetchall()
    
    results = {}
    for code, name, status, notes in rows:
        conditions = extract_conditions_from_text(notes)
        if conditions:
            results[code] = {
                'name': name,
                'status': status,
                'conditions': sorted(conditions),
                'sources': {cond: [notes[:200]] for cond in conditions},
            }
    
    conn.close()
    return results

def merge_results(*result_dicts):
    """Merge multiple result dictionaries."""
    merged = {}
    for rdict in result_dicts:
        for code, info in rdict.items():
            if code not in merged:
                merged[code] = {'name': info['name'], 'status': info['status'], 'conditions': set(), 'sources': {}}
            merged[code]['conditions'].update(info.get('conditions', []))
            # Prefer JSON sources over DB notes
            for cond, srcs in info.get('sources', {}).items():
                if cond not in merged[code]['sources']:
                    merged[code]['sources'][cond] = []
                merged[code]['sources'][cond].extend(srcs)
    
    # Convert sets to sorted lists
    for code in merged:
        merged[code]['conditions'] = sorted(merged[code]['conditions'])
    
    return merged

def generate_report(merged, output_path):
    """Generate the updated conditions report with new categories."""
    lines = []
    lines.append("# 港股私有化先决条件汇总（已补全发改委等ODI审批类型）")
    lines.append(f"\n生成时间: 2026-06-16")
    
    # Count statistics
    condition_counts = {}
    cases_by_condition = {}
    for cond_cat in CONDITION_CATEGORIES:
        condition_counts[cond_cat] = 0
        cases_by_condition[cond_cat] = []
    
    total = len(merged)
    lines.append(f"\n总计: {total} 个案例")
    
    # Count
    for code, info in merged.items():
        for cond in info['conditions']:
            if cond in condition_counts:
                condition_counts[cond] += 1
                cases_by_condition[cond].append(code)
    
    # Distribution table
    lines.append("\n## 先决条件类型分布\n")
    lines.append("| 条件类型 | 涉及案例数 | 占比 |")
    lines.append("|----------|:--------:|:---:|")
    
    # Sort by count descending
    sorted_conds = sorted(condition_counts.items(), key=lambda x: -x[1])
    for cond, count in sorted_conds:
        if count > 0:
            pct = count * 100.0 / total if total > 0 else 0
            lines.append(f"| {cond} | {count}/{total} | {pct:.0f}% |")
    
    # NEW: ODI-related detail section
    odi_related = ['发改委审批', '商务部审批', '国资委审批', '外管局审批', '境外直接投资(ODI)审批']
    lines.append("\n## ODI/中国政府部门审批详情\n")
    
    for cond in odi_related:
        codes_list = cases_by_condition.get(cond, [])
        if codes_list:
            lines.append(f"\n### {cond} ({len(codes_list)}个案例)\n")
            lines.append("| 代码 | 公司 | 状态 |")
            lines.append("|:----:|------|:----:|")
            for code in sorted(codes_list):
                info = merged.get(code, {})
                name = info.get('name', '?')
                status = info.get('status', '')
                lines.append(f"| {code} | {name} | {status} |")
    
    # Combined ODI analysis
    lines.append("\n## 组合审批分析\n")
    
    # NDRC + MOFCOM
    ndrc_cases = set(cases_by_condition.get('发改委审批', []))
    mofcom_cases = set(cases_by_condition.get('商务部审批', []))
    sasac_cases = set(cases_by_condition.get('国资委审批', []))
    safe_cases = set(cases_by_condition.get('外管局审批', []))
    odi_cases = set(cases_by_condition.get('境外直接投资(ODI)审批', []))
    
    # Full ODI: NDRC + MOFCOM + SAFE
    full_odi = ndrc_cases & mofcom_cases & safe_cases
    ndrc_mofcom = ndrc_cases & mofcom_cases
    mofcom_sasac = mofcom_cases & sasac_cases
    
    if full_odi:
        lines.append(f"### 全套ODI审批（发改委+商务部+外管局）: {len(full_odi)}个\n")
        for code in sorted(full_odi):
            info = merged.get(code, {})
            lines.append(f"- **{code}** — {info.get('name', '?')} ({info.get('status', '')})")
    
    if ndrc_mofcom - full_odi:
        remaining = ndrc_mofcom - full_odi
        lines.append(f"\n### 发改委+商务部（无外管局）: {len(remaining)}个\n")
        for code in sorted(remaining):
            info = merged.get(code, {})
            lines.append(f"- **{code}** — {info.get('name', '?')} ({info.get('status', '')})")
    
    if mofcom_sasac:
        lines.append(f"\n### 商务部+国资委: {len(mofcom_sasac)}个\n")
        for code in sorted(mofcom_sasac):
            info = merged.get(code, {})
            lines.append(f"- **{code}** — {info.get('name', '?')} ({info.get('status', '')})")
    
    # Full case listing
    lines.append("\n## 各案例先决条件\n")
    lines.append("| 代码 | 公司 | 法律基础 | 先决条件 |")
    lines.append("|:----:|------|:--------:|----------|")
    
    for code in sorted(merged.keys()):
        info = merged[code]
        name = info.get('name', '?')
        conds_str = ', '.join(info['conditions'])
        lines.append(f"| {code} | {name} | 未识别 | {conds_str} |")
    
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    
    print(f"Report saved to {output_path}")
    return lines

def update_database(merged):
    """Update database with new condition data."""
    db_path = os.path.join(BASE_DIR, 'data', 'privatization.db')
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    
    updated = 0
    for code, info in merged.items():
        conds = info['conditions']
        # Build condition note
        odi_conds = [c for c in conds if c in ['发改委审批', '商务部审批', '国资委审批', '外管局审批', '境外直接投资(ODI)审批']]
        if odi_conds:
            condition_note = f"ODI先决条件: {', '.join(odi_conds)}"
            try:
                c.execute("""
                    UPDATE cases SET 
                        notes = CASE 
                            WHEN notes IS NULL OR notes = '' THEN ?
                            ELSE notes || '; ' || ?
                        END
                    WHERE stock_code = ?
                """, (condition_note, condition_note, code))
                updated += 1
            except Exception as e:
                print(f"  Error updating {code}: {e}")
    
    conn.commit()
    conn.close()
    print(f"Database: updated {updated} records with ODI condition data")

if __name__ == "__main__":
    print("=" * 60)
    print("补全ODI审批类型数据")
    print("=" * 60)
    
    # 1. Scan JSON announcements
    print("\n[1/5] Scanning announcement titles...")
    json_results = scan_json_announcements()
    print(f"  Found conditions in {len(json_results)} cases from titles")
    
    # 2. Scan DB notes
    print("\n[2/5] Scanning database notes...")
    db_results = scan_db_notes()
    print(f"  Found conditions in {len(db_results)} cases from notes")
    
    # 3. Merge title + DB results
    print("\n[3/5] Merging title + DB results...")
    merged = merge_results(json_results, db_results)
    
    # 4. Merge with v1 precedent_conditions data
    print("\n[4/5] Merging with v1 precedent conditions (PDF-extracted data)...")
    v1_path = os.path.join(BASE_DIR, 'output', 'reports', 'precedent_conditions.md')
    if os.path.exists(v1_path):
        with open(v1_path, 'r', encoding='utf-8') as f:
            v1_content = f.read()
        
        v1_results = {}
        for line in v1_content.split('\n'):
            m = re.match(r'\|\s*(\d{5})\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|', line)
            if m:
                code = m.group(1)
                name = m.group(2).strip()
                conds_raw = m.group(4).strip()
                if conds_raw != '未提取':
                    conds = [c.strip() for c in conds_raw.split(',')]
                    v1_results[code] = {'name': name, 'status': '', 'conditions': conds, 'sources': {}}
        
        merged = merge_results(merged, v1_results)
        print(f"  Merged v1: {len(v1_results)} cases from PDF extraction")
    
    # 5. Scan PDFs for NDRC/商务厅 specifically 
    print("\n[5/5] Scanning PDFs for NDRC/商务厅 (provincial level)...")
    import fitz
    pdf_dirs = [
        'data/failed_pdfs', 'data/announcements_pdf_v3', 'data/announcements_pdf', 
        'data/announcements_pdf_v2', 'data/announcements_extract', 'data/pdfs_initial'
    ]
    
    # Prioritize cases that have 商务部+国资委 or ODI
    priority_codes = set()
    for code, info in merged.items():
        conds_str = ' '.join(info.get('conditions', []))
        if '商务部' in conds_str or 'ODI' in conds_str or '发改委' in conds_str :
            priority_codes.add(code)
    
    pdf_ndrc_added = 0
    for code in sorted(priority_codes):
        if code in merged and '发改委审批' in merged[code].get('conditions', []):
            continue  # already has NDRC
        
        found_pdfs = []
        for pdf_dir in pdf_dirs:
            if os.path.isdir(pdf_dir):
                for f in os.listdir(pdf_dir):
                    if f.startswith(code + '_') and f.endswith('.pdf'):
                        found_pdfs.append(os.path.join(pdf_dir, f))
        
        if not found_pdfs:
            continue
        
        has_ndrc = False
        for pdf_path in found_pdfs[:2]:
            try:
                doc = fitz.open(pdf_path)
                text = ''
                for p in doc:
                    text += p.get_text()[:3000]
                
                if re.search(r'(发改|發改|NDRC|發展和改革)', text[:15000]):
                    has_ndrc = True
                    break
                doc.close()
            except:
                pass
        
        if has_ndrc:
            if code not in merged:
                merged[code] = {'name': '', 'status': '', 'conditions': set(), 'sources': {}}
            if isinstance(merged[code]['conditions'], list):
                merged[code]['conditions'] = set(merged[code]['conditions'])
            merged[code]['conditions'].add('发改委审批')
            pdf_ndrc_added += 1
    
    # Convert sets back to lists
    for code in merged:
        if isinstance(merged[code]['conditions'], set):
            merged[code]['conditions'] = sorted(merged[code]['conditions'])
    
    print(f"  PDF scan: added NDRC to {pdf_ndrc_added} cases")
    
    # Final stats
    ndrc_count = sum(1 for info in merged.values() if '发改委审批' in info.get('conditions', []))
    mofcom_count = sum(1 for info in merged.values() if '商务部审批' in info.get('conditions', []))
    safe_count = sum(1 for info in merged.values() if '外管局审批' in info.get('conditions', []))
    odi_count = sum(1 for info in merged.values() if '境外直接投资(ODI)审批' in info.get('conditions', []))
    sasac_count = sum(1 for info in merged.values() if '国资委审批' in info.get('conditions', []))
    
    print(f"\n  === 最终审批类型统计 ===")
    print(f"  总案例数: {len(merged)}")
    print(f"  发改委审批: {ndrc_count} (原缺失)")
    print(f"  商务部审批: {mofcom_count}")
    print(f"  国资委审批: {sasac_count}")
    print(f"  外管局审批: {safe_count}")
    print(f"  境外直接投资(ODI): {odi_count}")
    
    # 6. Generate report and update DB
    output_path = os.path.join(BASE_DIR, 'output', 'reports', 'precedent_conditions.md')
    generate_report(merged, output_path)
    update_database(merged)
    
    # Also output a comparison summary
    summary_path = os.path.join(BASE_DIR, 'output', 'reports', 'odi_conditions_summary.md')
    with open(summary_path, 'w', encoding='utf-8') as f:
        f.write("# ODI审批类型补全总结\n\n")
        f.write(f"生成时间: 2026-06-16\n\n")
        f.write("## 原有数据类型 (v1)\n\n")
        f.write("| 审批类型 | 涉及案例数 |\n")
        f.write("|----------|:---:|\n")
        f.write("| 商务部审批 | 20 |\n")
        f.write("| 国资委审批 | 21 |\n")
        f.write("| 境外直接投资(ODI)审批 | 6 |\n")
        f.write("| 外管局审批 | 5 |\n")
        f.write("| **发改委审批** | **0 (缺失)** |\n\n")
        f.write("## 补全后 (v2)\n\n")
        f.write(f"| 审批类型 | 涉及案例数 |\n")
        f.write(f"|----------|:---:|\n")
        f.write(f"| 发改委审批 | {ndrc_count} |\n")
        f.write(f"| 商务部审批 | {mofcom_count} |\n")
        f.write(f"| 国资委审批 | {sasac_count} |\n")
        f.write(f"| 外管局审批 | {safe_count} |\n")
        f.write(f"| 境外直接投资(ODI) | {odi_count} |\n\n")
        f.write("## 发改委相关案例\n\n")
        f.write("| 代码 | 公司 | 状态 | 同时具备商务部 |\n")
        f.write("|:----:|------|:----:|:----------:|\n")
        for code in sorted(merged.keys()):
            info = merged[code]
            if '发改委审批' in info.get('conditions', []):
                has_mofcom = '商务部审批' in info.get('conditions', [])
                f.write(f"| {code} | {info.get('name', '?')} | {info.get('status', '')} | {'✅' if has_mofcom else '—'} |\n")
        f.write(f"\n## 商务厅(省级)相关案例\n\n")
        for code in sorted(merged.keys()):
            info = merged[code]
            if '商务厅审批' in info.get('conditions', []):
                f.write(f"- **{code}** — {info.get('name', '?')} ({info.get('status', '')})\n")
    
    print(f"\nDone!")
    print(f"Main report: {output_path}")
    print(f"Summary: {summary_path}")
