#!/usr/bin/env python3
"""Generate interactive HTML timeline report for HK privatization cases."""
import json, sys, os
from datetime import datetime

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JSON_PATH = os.path.join(BASE, 'data', 'case_timelines.json')
DB_PATH = os.path.join(BASE, 'data', 'privatization.db')
OUT_PATH = os.path.join(BASE, 'output', 'reports', 'timeline_report.html')

# Load data
with open(JSON_PATH, 'r', encoding='utf-8') as f:
    timeline_data = json.load(f)

import sqlite3
conn = sqlite3.connect(DB_PATH)
c = conn.cursor()
c.execute("SELECT stock_code, company_name, status, offer_price_hkd, premium_pct FROM cases")
db_data = {r[0]: r for r in c.fetchall()}
conn.close()

cases = []
for code, td in timeline_data.items():
    db = db_data.get(code)
    if not db:
        continue
    status = db[2]
    if status not in ('Completed', 'In Progress', 'Failed/Withdrawn'):
        continue
    
    name = (db[1] or td.get('name','?')).replace('<br/>', ' ').replace('\n','')[:35]
    a = td.get('announcement','')
    dl = td.get('delisting_date','')
    eff = td.get('effective_date','')
    
    dur = 0
    if a and (dl or eff):
        try:
            d1 = datetime.strptime(a[:10], '%Y-%m-%d')
            d2 = datetime.strptime((dl or eff)[:10], '%Y-%m-%d')
            dur = (d2-d1).days
        except:
            pass
    
    cases.append({
        'code': code, 'name': name, 'status': status,
        'announcement': a[:10] if a else '',
        'suspension': td.get('suspension_date','')[:10],
        'conditions_met': td.get('conditions_met_date','')[:10],
        'scheme_doc': td.get('scheme_doc_date','')[:10],
        'court_meeting': td.get('court_meeting_date','')[:10],
        'effective': eff[:10] if eff else '',
        'delisting': dl[:10] if dl else '',
        'duration': dur, 'price': db[3], 'premium': db[4]
    })

cases.sort(key=lambda x: x['announcement'])
cases_json = json.dumps(cases, ensure_ascii=False)

CSS = """
* { margin: 0; padding: 0; box-sizing: border-box; }
body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei", sans-serif; background: #0d1117; color: #c9d1d9; }
.header { background: #161b22; border-bottom: 1px solid #30363d; padding: 16px 24px; position: sticky; top: 0; z-index: 100; }
.header h1 { font-size: 20px; color: #f0f6fc; }
.stats { display: flex; gap: 14px; margin-top: 8px; flex-wrap: wrap; }
.stat { background: #21262d; padding: 5px 12px; border-radius: 6px; font-size: 13px; }
.stat b { color: #58a6ff; }
.controls { padding: 10px 24px; display: flex; gap: 8px; flex-wrap: wrap; align-items: center; border-bottom: 1px solid #30363d; background: #0d1117; position: sticky; top: 82px; z-index: 99; }
.controls input, .controls select { background: #21262d; color: #c9d1d9; border: 1px solid #30363d; padding: 5px 10px; border-radius: 6px; font-size: 13px; }
.container { max-width: 1500px; margin: 0 auto; padding: 12px 16px; }
table { width: 100%; border-collapse: collapse; font-size: 12px; }
th { background: #21262d; padding: 7px 5px; text-align: left; font-weight: 600; color: #8b949e; border-bottom: 2px solid #30363d; }
td { padding: 5px 5px; border-bottom: 1px solid #21262d; }
tr:hover { background: #161b22; }
tr.c-ok { border-left: 3px solid #238636; }
tr.c-fail { border-left: 3px solid #da3633; }
tr.c-wip { border-left: 3px solid #d29922; }
.code { font-family: "SF Mono", "Cascadia Code", monospace; color: #58a6ff; font-size: 12px; }
.name { color: #f0f6fc; max-width: 170px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.badge { display: inline-block; padding: 1px 7px; border-radius: 4px; font-size: 11px; font-weight: 600; }
.b-ok { background: #23863622; color: #3fb950; }
.b-fail { background: #da363322; color: #f85149; }
.b-wip { background: #d2992222; color: #d29922; }
.tl-bar { display: inline-block; height: 7px; border-radius: 3px; min-width: 3px; }
.dur { text-align: right; color: #8b949e; font-variant-numeric: tabular-nums; }
.price { text-align: right; color: #f0f6fc; }
.prem { text-align: right; }
.p-up { color: #3fb950; }
.yr td { background: #21262d; color: #f0f6fc; font-weight: bold; padding: 9px 5px; font-size: 13px; }
.empty { text-align: center; padding: 40px; color: #8b949e; }
.leg { display: flex; gap: 12px; font-size: 11px; color: #8b949e; padding: 6px 24px; flex-wrap: wrap; }
.leg i { width: 8px; height: 8px; border-radius: 50%; display: inline-block; margin-right: 3px; }
.btn { background: #238636; color: white; border: none; padding: 5px 12px; border-radius: 6px; cursor: pointer; font-size: 12px; }
.btn:hover { background: #2ea043; }
"""

JS_TEMPLATE = """
function fd(d) { return d || '—'; }
function fp(p) { return p != null ? 'HKD ' + p.toFixed(2) : '—'; }
function fpm(p) { return p != null ? p.toFixed(1) + '%' : '—'; }

function render() {
  var s = document.getElementById('search').value.toLowerCase();
  var sf = document.getElementById('sf').value;
  var yf = document.getElementById('yf').value;
  var sort = document.getElementById('sort').value;
  
  var f = CASES.filter(function(c) {
    if (s && c.code.indexOf(s) < 0 && c.name.toLowerCase().indexOf(s) < 0) return false;
    if (sf !== 'all' && c.status !== sf) return false;
    if (yf !== 'all' && !c.announcement.startsWith(yf)) return false;
    return true;
  });
  
  if (sort === 'dur') f.sort(function(a,b) { return b.duration - a.duration; });
  else if (sort === 'code') f.sort(function(a,b) { return a.code.localeCompare(b.code); });
  
  var ok = f.filter(function(c) { return c.status === 'Completed'; });
  var fl = f.filter(function(c) { return c.status === 'Failed/Withdrawn'; });
  var wp = f.filter(function(c) { return c.status === 'In Progress'; });
  
  document.getElementById('total').textContent = f.length;
  document.getElementById('cnt-ok').textContent = ok.length;
  document.getElementById('cnt-fail').textContent = fl.length;
  document.getElementById('cnt-wip').textContent = wp.length;
  
  var ds = ok.map(function(c) { return c.duration; }).filter(function(d) { return d > 0; }).sort(function(a,b) { return a-b; });
  if (ds.length > 0) {
    document.getElementById('med').textContent = ds[Math.floor(ds.length/2)] + '天';
    document.getElementById('avg').textContent = Math.round(ds.reduce(function(a,b) { return a+b; }, 0) / ds.length) + '天';
  }
  
  var ctr = document.getElementById('main');
  if (f.length === 0) { ctr.innerHTML = '<div class="empty">没有匹配的案例</div>'; return; }
  
  var h = '<table><thead><tr><th>代码</th><th>公司</th><th>状态</th><th>首次公告</th><th>条件达成</th><th>法院会议</th><th>生效</th><th>退市</th><th>时间线</th><th>天数</th><th>要约价</th><th>溢价</th></tr></thead><tbody>';
  var ly = '', mx = 700;
  
  for (var i = 0; i < f.length; i++) {
    var c = f[i], y = c.announcement.slice(0,4);
    if (y !== ly) {
      var n = f.filter(function(x) { return x.announcement.startsWith(y); }).length;
      h += '<tr class="yr"><td colspan="12">' + y + ' 年 (' + n + ' 个案例)</td></tr>';
      ly = y;
    }
    var rc = c.status === 'Completed' ? 'c-ok' : c.status === 'Failed/Withdrawn' ? 'c-fail' : 'c-wip';
    var lb = c.status === 'Completed' ? '完成' : c.status === 'Failed/Withdrawn' ? '失败' : '进行中';
    var bc = c.status === 'Completed' ? 'b-ok' : c.status === 'Failed/Withdrawn' ? 'b-fail' : 'b-wip';
    var bw = Math.max(c.duration / mx * 100, 2);
    var bclr = c.status === 'Completed' ? '#3fb950' : c.status === 'Failed/Withdrawn' ? '#f85149' : '#d29922';
    var ds = c.duration > 0 ? c.duration + '天' : (c.status === 'In Progress' ? '进行中' : '—');
    var pc = c.premium && c.premium > 0 ? 'p-up' : '';
    h += '<tr class="' + rc + '"><td class="code">' + c.code + '</td>';
    h += '<td class="name" title="' + c.name.replace(/"/g,'&quot;') + '">' + c.name + '</td>';
    h += '<td><span class="badge ' + bc + '">' + lb + '</span></td>';
    h += '<td>' + fd(c.announcement) + '</td><td>' + fd(c.conditions_met) + '</td>';
    h += '<td>' + fd(c.court_meeting) + '</td><td>' + fd(c.effective) + '</td>';
    h += '<td>' + fd(c.delisting) + '</td>';
    h += '<td><span class="tl-bar" style="width:' + bw + 'px;background:' + bclr + '"></span></td>';
    h += '<td class="dur">' + ds + '</td><td class="price">' + fp(c.price) + '</td>';
    h += '<td class="prem ' + pc + '">' + fpm(c.premium) + '</td></tr>';
  }
  h += '</tbody></table>';
  ctr.innerHTML = h;
}

function expCSV() {
  var csv = '\\uFEFF代码,公司,状态,首次公告,停牌,条件达成,寄发文件,法院会议,生效,退市,天数,要约价,溢价\\n';
  for (var i = 0; i < CASES.length; i++) {
    var c = CASES[i];
    csv += [c.code,c.name,c.status,c.announcement,c.suspension,c.conditions_met,c.scheme_doc,c.court_meeting,c.effective,c.delisting,c.duration,c.price||'',c.premium||''].join(',') + '\\n';
  }
  var b = new Blob([csv], {type:'text/csv;charset=utf-8'});
  var u = URL.createObjectURL(b);
  var a = document.createElement('a');
  a.href = u; a.download = 'hk_privatization_timelines.csv'; a.click();
}

(function() {
  var ys = [], yf = document.getElementById('yf');
  for (var i = 0; i < CASES.length; i++) {
    var y = CASES[i].announcement.slice(0,4);
    if (ys.indexOf(y) < 0) ys.push(y);
  }
  ys.sort();
  for (var j = 0; j < ys.length; j++) {
    var o = document.createElement('option');
    o.value = ys[j]; o.textContent = ys[j]; yf.appendChild(o);
  }
  render();
})();
"""

HTML = f"""<!DOCTYPE html>
<html lang="zh-HK">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>港股私有化案例时间线 (2016-2026)</title>
<style>{CSS}</style>
</head>
<body>
<div class="header">
  <h1>港股私有化案例时间线 (2016-2026)</h1>
  <div class="stats">
    <div class="stat">总案例: <b id="total">-</b></div>
    <div class="stat">完成: <b id="cnt-ok" style="color:#3fb950">-</b></div>
    <div class="stat">失败: <b id="cnt-fail" style="color:#f85149">-</b></div>
    <div class="stat">进行中: <b id="cnt-wip" style="color:#d29922">-</b></div>
    <div class="stat">中位耗时: <b id="med">-</b></div>
    <div class="stat">平均耗时: <b id="avg">-</b></div>
  </div>
</div>
<div class="controls">
  <input type="text" id="search" placeholder="搜索代码或公司..." oninput="render()">
  <select id="sf" onchange="render()">
    <option value="all">全部状态</option>
    <option value="Completed">已完成</option>
    <option value="Failed/Withdrawn">失败/撤回</option>
    <option value="In Progress">进行中</option>
  </select>
  <select id="yf" onchange="render()"><option value="all">全部年份</option></select>
  <select id="sort" onchange="render()">
    <option value="date">按日期</option>
    <option value="dur">按时长</option>
    <option value="code">按代码</option>
  </select>
  <button class="btn" onclick="expCSV()">导出 CSV</button>
</div>
<div class="leg">
  <span><i style="background:#58a6ff"></i>首次公告</span>
  <span><i style="background:#d29922"></i>条件达成</span>
  <span><i style="background:#bc8cff"></i>法院会议</span>
  <span><i style="background:#3fb950"></i>生效</span>
  <span><i style="background:#f85149"></i>退市</span>
  <span style="margin-left:12px">← 时间线条 = 最长700天参考</span>
</div>
<div class="container" id="main"></div>
<script>var CASES = {cases_json};{JS_TEMPLATE}</script>
</body>
</html>"""

with open(OUT_PATH, 'w', encoding='utf-8') as f:
    f.write(HTML)

print(f"Generated: {OUT_PATH}")
print(f"Cases: {len(cases)}")
