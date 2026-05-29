#!/usr/bin/env python3
"""Step 1: Find best announcement + extract price from title for 126 cases."""
import re
import json
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))
from db_manager import get_conn

SCAN_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "all_privatization_cases.json")

with open(SCAN_FILE, "r", encoding="utf-8") as f:
    data = json.load(f)

conn = get_conn()
completed = {
    r["stock_code"]: r["company_name"]
    for r in conn.execute("SELECT stock_code, company_name FROM cases WHERE status = ?", ("Completed",)).fetchall()
}
conn.close()

print(f"Completed cases: {len(completed)}\n")

results = []
for c in data.get("cases", []):
    code = c["stock_code"].split("<br/>")[0]
    if code not in completed:
        continue

    anns = c.get("announcements", [])
    if not anns:
        continue

    scored = []
    for a in anns:
        t = a.get("title", "")
        s = 0
        if re.search(r'HK\s*\$[\d.]+', t): s += 5
        if re.search(r'每股.*作價', t): s += 5
        if "私有化" in t and "聯合公告" in t: s += 3
        if "私有化" in t: s += 2
        if "建議" in t: s += 1
        if "延遲" in t: s -= 2
        if "寄發" in t: s -= 1
        scored.append((s, a))

    scored.sort(key=lambda x: -x[0])
    best = scored[0][1]

    title = best.get("title", "")
    price = None
    for pat in [r'HK\s*\$[\s]*([\d,]+\.?\d*)', r'每股[\s]*作價[\s]*HK\s*\$[\s]*([\d,]+\.?\d*)', r'([\d,]+\.?\d*)\s*港元']:
        m = re.search(pat, title)
        if m:
            try:
                price = float(m.group(1).replace(",", ""))
            except:
                pass
            break

    results.append({
        "code": code,
        "company": completed[code][:30],
        "title": title.replace("\n", " ")[:100],
        "link": best.get("link", ""),
        "date": best.get("date", ""),
        "price": price,
        "score": scored[0][0],
    })

with_price = [r for r in results if r["price"]]
no_price = [r for r in results if not r["price"]]

print(f"Price in title: {len(with_price)} / {len(results)} ({len(with_price)/len(results)*100:.0f}%)")
print()

print("=== PRICE FOUND IN TITLE ===")
for r in with_price:
    print(f"  {r['code']:>6} | HK${r['price']:<7.2f} | {r['company'][:25]:<25} | {r['title'][:65]}")

print(f"\n=== NEED PDF DOWNLOAD ({len(no_price)} cases) ===")
for r in no_price:
    print(f"  {r['code']:>6} | {r['company'][:25]:<25} | score={r['score']} | {r['title'][:70]}")

# Save for next step
out = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "best_announcements.json")
with open(out, "w", encoding="utf-8") as f:
    json.dump({"results": results, "with_price": len(with_price), "no_price": len(no_price)}, f, ensure_ascii=False, indent=2)
print(f"\nSaved: {out}")
