#!/usr/bin/env python3
"""Generate interactive HTML timeline report with clickable announcement detail."""
import json, re, os
from datetime import datetime

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_PATH = os.path.join(BASE, 'output', 'reports', 'timeline_report.html')

# ---- Load all data sources ----
with open(os.path.join(BASE, 'data', 'case_timelines.json'), 'r', encoding='utf-8') as f:
    timeline_data = json.load(f)

with open(os.path.join(BASE, 'data', 'all_privatization_cases.json'), 'r', encoding='utf-8') as f:
    raw_data = json.load(f)
announcements_by_code = {}
for c in raw_data['cases']:
    code = c.get('stock_code','')
    anns = []
    for a in sorted(c.get('announcements',[]), key=lambda x: x.get('date','')):
        t = re.sub(r'[\r\n]+', ' ', a.get('title',''))
        t = re.sub(r'\s{2,}', ' ', t).strip()
        anns.append({'date': a.get('date',''), 'title': t[:200]})
    if code:
        announcements_by_code[code] = anns

import sqlite3
conn = sqlite3.connect(os.path.join(BASE, 'data', 'privatization.db'))
c = conn.cursor()
c.execute("SELECT stock_code, company_name, status, offer_price_hkd, premium_pct FROM cases")
db_data = {r[0]: r for r in c.fetchall()}
conn.close()

# ---- Build case list ----
cases = []
for code, td in timeline_data.items():
    db = db_data.get(code)
    if not db: continue
    status = db[2]
    if status not in ('Completed', 'In Progress', 'Failed/Withdrawn'): continue
    name = (db[1] or td.get('name','?')).replace('<br/>', ' ').replace('\n','')[:35]
    a = td.get('announcement',''); dl = td.get('delisting_date',''); eff = td.get('effective_date','')
    dur = 0
    if a and (dl or eff):
        try:
            d1 = datetime.strptime(a[:10], '%Y-%m-%d')
            d2 = datetime.strptime((dl or eff)[:10], '%Y-%m-%d')
            dur = (d2-d1).days
        except: pass
    cases.append({
        'code': code, 'name': name, 'status': status,
        'announcement': a[:10] if a else '',
        'suspension': td.get('suspension_date','')[:10],
        'conditions_met': td.get('conditions_met_date','')[:10],
        'scheme_doc': td.get('scheme_doc_date','')[:10],
        'court_meeting': td.get('court_meeting_date','')[:10],
        'effective': eff[:10] if eff else '',
        'delisting': dl[:10] if dl else '',
        'duration': dur, 'price': db[3], 'premium': db[4],
        'anns': announcements_by_code.get(code, [])
    })

cases.sort(key=lambda x: x['announcement'])
cases_json = json.dumps(cases, ensure_ascii=False)
print(f"Cases with announcement data: {sum(1 for c in cases if c['anns'])}/{len(cases)}")

# ---- HTML Template ----
CSS = """
* { margin:0; padding:0; box-sizing:border-box; }
body { font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","Microsoft YaHei",sans-serif; background:#0d1117; color:#c9d1d9; }
.header { background:#161b22; border-bottom:1px solid #30363d; padding:16px 24px; position:sticky; top:0; z-index:100; }
.header h1 { font-size:20px; color:#f0f6fc; }
.stats { display:flex; gap:14px; margin-top:8px; flex-wrap:wrap; }
.stat { background:#21262d; padding:5px 12px; border-radius:6px; font-size:13px; }
.stat b { color:#58a6ff; }
.controls { padding:10px 24px; display:flex; gap:8px; flex-wrap:wrap; align-items:center; border-bottom:1px solid #30363d; background:#0d1117; position:sticky; top:82px; z-index:99; }
.controls input,.controls select { background:#21262d; color:#c9d1d9; border:1px solid #30363d; padding:5px 10px; border-radius:6px; font-size:13px; }
.container { max-width:1500px; margin:0 auto; padding:12px 16px; }
table { width:100%; border-collapse:collapse; font-size:12px; }
th { background:#21262d; padding:7px 5px; text-align:left; font-weight:600; color:#8b949e; border-bottom:2px solid #30363d; }
td { padding:5px 5px; border-bottom:1px solid #21262d; }
tr.row { cursor:pointer; transition: background .15s; }
tr.row:hover { background:#1c2430; }
tr.c-ok { border-left:3px solid #238636; }
tr.c-fail { border-left:3px solid #da3633; }
tr.c-wip { border-left:3px solid #d29922; }
.code { font-family:"SF Mono","Cascadia Code",monospace; color:#58a6ff; font-size:12px; }
.name { color:#f0f6fc; max-width:170px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.badge { display:inline-block; padding:1px 7px; border-radius:4px; font-size:11px; font-weight:600; }
.b-ok { background:#23863622; color:#3fb950; }
.b-fail { background:#da363322; color:#f85149; }
.b-wip { background:#d2992222; color:#d29922; }
.tl-bar { display:inline-block; height:7px; border-radius:3px; min-width:3px; }
.dur { text-align:right; color:#8b949e; }
.price { text-align:right; color:#f0f6fc; }
.prem { text-align:right; }
.p-up { color:#3fb950; }
.yr td { background:#21262d; color:#f0f6fc; font-weight:bold; padding:9px 5px; font-size:13px; }
.empty { text-align:center; padding:40px; color:#8b949e; }
.leg { display:flex; gap:12px; font-size:11px; color:#8b949e; padding:6px 24px; flex-wrap:wrap; }
.leg i { width:8px; height:8px; border-radius:50%; display:inline-block; margin-right:3px; }
.btn { background:#238636; color:white; border:none; padding:5px 12px; border-radius:6px; cursor:pointer; font-size:12px; }
.btn:hover { background:#2ea043; }
/* Modal */
.modal-overlay { display:none; position:fixed; top:0; left:0; width:100%; height:100%; background:rgba(0,0,0,0.7); z-index:999; justify-content:center; align-items:center; }
.modal-overlay.show { display:flex; }
.modal { background:#161b22; border:1px solid #30363d; border-radius:12px; max-width:750px; width:90%; max-height:85vh; display:flex; flex-direction:column; box-shadow:0 8px 40px rgba(0,0,0,0.5); }
.modal-header { padding:16px 20px; border-bottom:1px solid #30363d; display:flex; justify-content:space-between; align-items:center; }
.modal-header h2 { font-size:16px; color:#f0f6fc; }
.modal-close { background:none; border:none; color:#8b949e; font-size:22px; cursor:pointer; padding:0 4px; }
.modal-close:hover { color:#f0f6fc; }
.modal-body { padding:16px 20px; overflow-y:auto; flex:1; }
.modal-body table { font-size:12px; }
.modal-body td { padding:6px 8px; }
.modal-body td.date { color:#8b949e; white-space:nowrap; width:85px; font-family:monospace; }
.modal-body td.title { color:#c9d1d9; }
.modal-body tr.milestone td { background:#1a2332; }
.modal-body tr.milestone td.date { color:#58a6ff; font-weight:bold; }
.modal-body tr.milestone td.title { color:#f0f6fc; font-weight:500; }
.click-hint { color:#58a6ff; font-size:11px; margin-left:6px; opacity:0.6; }
"""

JS = r"""
function fd(d){return d||'—';}
function fp(p){return p!=null?'HKD '+p.toFixed(2):'—';}
function fpm(p){return p!=null?p.toFixed(1)+'%':'—';}

var MILESTONE_KW = [
  {kw:'先決條件.*達成|前提條件.*達成|條件.*悉數達成', icon:'✅', label:'条件达成'},
  {kw:'法院會議.*結果|投票表決.*結果|股東特別大會.*結果|法院.*批准.*計劃|法院命令', icon:'⚖️', label:'法院/投票'},
  {kw:'計劃生效|协议安排生效|合併.*生效|实施合并', icon:'📜', label:'计划生效'},
  {kw:'撤[銷销].*上市|撤回.*上市|取消上市|除牌|退市', icon:'🏁', label:'撤销上市'},
  {kw:'寄發.*計劃文件|寄发.*综合文件', icon:'📨', label:'寄发文件'},
  {kw:'恢復買賣|恢复买卖', icon:'🔄', label:'恢复买卖'},
  {kw:'每月更新|最新進展|進展情況', icon:'📋', label:'月度更新'},
];

function isMilestone(title) {
  for (var i=0; i<MILESTONE_KW.length; i++) {
    if (new RegExp(MILESTONE_KW[i].kw).test(title)) return MILESTONE_KW[i];
  }
  return null;
}

function showModal(code) {
  var cs = CASES.filter(function(c){return c.code===code;});
  if (!cs.length || !cs[0].anns.length) return;
  var c = cs[0];
  var anns = c.anns;
  
  var h = '<div class="modal-header"><h2>'+c.code+' — '+c.name+'</h2>';
  h += '<div><span class="badge '+(c.status==='Completed'?'b-ok':c.status==='Failed/Withdrawn'?'b-fail':'b-wip')+'">'+(c.status==='Completed'?'完成':c.status==='Failed/Withdrawn'?'失败':'进行中')+'</span>';
  h += ' <span style="color:#8b949e;font-size:12px;margin-left:8px">'+anns.length+' 条公告</span></div>';
  h += '<button class="modal-close" onclick="hideModal()">&times;</button></div>';
  h += '<div class="modal-body"><table>';
  
  for (var i=0; i<anns.length; i++) {
    var a = anns[i];
    var ms = isMilestone(a.title);
    var cls = ms ? 'milestone' : '';
    var icon = ms ? ms.icon+' ' : '';
    h += '<tr class="'+cls+'"><td class="date">'+a.date+'</td>';
    h += '<td class="title">'+icon+a.title+'</td></tr>';
  }
  
  h += '</table></div>';
  document.getElementById('modal-content').innerHTML = h;
  document.getElementById('modal').classList.add('show');
}

function hideModal() {
  document.getElementById('modal').classList.remove('show');
}

document.addEventListener('keydown', function(e) { if (e.key==='Escape') hideModal(); });
document.getElementById('modal').addEventListener('click', function(e) { if (e.target===this) hideModal(); });

function render() {
  var s=document.getElementById('search').value.toLowerCase();
  var sf=document.getElementById('sf').value;
  var yf=document.getElementById('yf').value;
  var sort=document.getElementById('sort').value;
  var f=CASES.filter(function(c){
    if(s&&c.code.indexOf(s)<0&&c.name.toLowerCase().indexOf(s)<0)return false;
    if(sf!=='all'&&c.status!==sf)return false;
    if(yf!=='all'&&!c.announcement.startsWith(yf))return false;
    return true;
  });
  if(sort==='dur')f.sort(function(a,b){return b.duration-a.duration;});
  else if(sort==='code')f.sort(function(a,b){return a.code.localeCompare(b.code);});
  
  var ok=f.filter(function(c){return c.status==='Completed';});
  var fl=f.filter(function(c){return c.status==='Failed/Withdrawn';});
  var wp=f.filter(function(c){return c.status==='In Progress';});
  document.getElementById('total').textContent=f.length;
  document.getElementById('cnt-ok').textContent=ok.length;
  document.getElementById('cnt-fail').textContent=fl.length;
  document.getElementById('cnt-wip').textContent=wp.length;
  var ds=ok.map(function(c){return c.duration;}).filter(function(d){return d>0;}).sort(function(a,b){return a-b;});
  if(ds.length>0){
    document.getElementById('med').textContent=ds[Math.floor(ds.length/2)]+'天';
    document.getElementById('avg').textContent=Math.round(ds.reduce(function(a,b){return a+b;},0)/ds.length)+'天';
  }
  
  var ctr=document.getElementById('main');
  if(f.length===0){ctr.innerHTML='<div class="empty">没有匹配的案例</div>';return;}
  var h='<table><thead><tr><th>代码</th><th>公司</th><th>状态</th><th>首次公告</th><th>条件达成</th><th>法院会议</th><th>生效</th><th>退市</th><th>时间线</th><th>天数</th><th>要约价</th><th>溢价</th></tr></thead><tbody>';
  var ly='',mx=700;
  for(var i=0;i<f.length;i++){
    var c=f[i],y=c.announcement.slice(0,4);
    if(y!==ly){
      var n=f.filter(function(x){return x.announcement.startsWith(y);}).length;
      h+='<tr class="yr"><td colspan="12">'+y+' 年 ('+n+' 个案例) <span class="click-hint">🔍 点击行查看公告时间线</span></td></tr>';
      ly=y;
    }
    var rc='c-'+(c.status==='Completed'?'ok':c.status==='Failed/Withdrawn'?'fail':'wip');
    var lb=c.status==='Completed'?'完成':c.status==='Failed/Withdrawn'?'失败':'进行中';
    var bc='b-'+(c.status==='Completed'?'ok':c.status==='Failed/Withdrawn'?'fail':'wip');
    var bw=Math.max(c.duration/mx*100,2);
    var bclr=c.status==='Completed'?'#3fb950':c.status==='Failed/Withdrawn'?'#f85149':'#d29922';
    var ds=c.duration>0?c.duration+'天':(c.status==='In Progress'?'进行中':'—');
    var pc=c.premium&&c.premium>0?'p-up':'';
    var hasAnns=c.anns&&c.anns.length?'':' style="opacity:0.5;cursor:default"';
    h+='<tr class="row '+rc+'" onclick="showModal(\''+c.code+'\')" title="点击查看'+c.anns.length+'条公告时间线">';
    h+='<td class="code">'+c.code+'</td>';
    h+='<td class="name" title="'+c.name.replace(/"/g,'&quot;')+'">'+c.name+'</td>';
    h+='<td><span class="badge '+bc+'">'+lb+'</span></td>';
    h+='<td>'+fd(c.announcement)+'</td><td>'+fd(c.conditions_met)+'</td>';
    h+='<td>'+fd(c.court_meeting)+'</td><td>'+fd(c.effective)+'</td>';
    h+='<td>'+fd(c.delisting)+'</td>';
    h+='<td><span class="tl-bar" style="width:'+bw+'px;background:'+bclr+'"></span></td>';
    h+='<td class="dur">'+ds+'</td><td class="price">'+fp(c.price)+'</td>';
    h+='<td class="prem '+pc+'">'+fpm(c.premium)+'</td></tr>';
  }
  h+='</tbody></table>';
  ctr.innerHTML=h;
}

function expCSV(){
  var csv='\\uFEFF代码,公司,状态,首次公告,停牌,条件达成,寄发文件,法院会议,生效,退市,天数,要约价,溢价\\n';
  for(var i=0;i<CASES.length;i++){
    var c=CASES[i];
    csv+=[c.code,c.name,c.status,c.announcement,c.suspension,c.conditions_met,c.scheme_doc,c.court_meeting,c.effective,c.delisting,c.duration,c.price||'',c.premium||''].join(',')+'\\n';
  }
  var b=new Blob([csv],{type:'text/csv;charset=utf-8'});
  var u=URL.createObjectURL(b);
  var a=document.createElement('a');a.href=u;a.download='hk_privatization_timelines.csv';a.click();
}

(function(){
  var ys=[],yf=document.getElementById('yf');
  for(var i=0;i<CASES.length;i++){var y=CASES[i].announcement.slice(0,4);if(ys.indexOf(y)<0)ys.push(y);}
  ys.sort();
  for(var j=0;j<ys.length;j++){var o=document.createElement('option');o.value=ys[j];o.textContent=ys[j];yf.appendChild(o);}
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
  <span style="margin-left:20px">🔍 点击任意行查看该案例完整公告时间线</span>
</div>
<div class="container" id="main"></div>

<div class="modal-overlay" id="modal">
  <div class="modal" id="modal-content"></div>
</div>

<script>var CASES = {cases_json};{JS}</script>
</body>
</html>"""

with open(OUT_PATH, 'w', encoding='utf-8') as f:
    f.write(HTML)

print(f"Generated: {OUT_PATH}")
print(f"Cases: {len(cases)}")
