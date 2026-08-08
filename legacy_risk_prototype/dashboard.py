"""Generates a single self-contained HTML dashboard (no server, no deps):
open dashboard.html in any browser. Deliberately simple: a triage queue,
and for each shipment the full per-criterion breakdown, revision log, and
any attached agent dossiers.
"""
import json

CSS = """
:root{--bg:#F2F4F6;--panel:#fff;--ink:#1B2733;--mut:#5B6B7A;--line:#D9DFE5;
--red:#B3261E;--amber:#9A6700;--green:#1F7A46;--blue:#2C5F8A;--redbg:#FBEAE9;
--amberbg:#FBF3E2;--greenbg:#E9F4EE;}
*{box-sizing:border-box;margin:0}
body{background:var(--bg);color:var(--ink);font:14px/1.45 system-ui,Segoe UI,Roboto,sans-serif;padding:22px}
.mono{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-variant-numeric:tabular-nums}
header{display:flex;flex-wrap:wrap;align-items:baseline;gap:14px;margin-bottom:6px}
h1{font-size:19px;letter-spacing:.2px}
h1 span{color:var(--mut);font-weight:400}
.stats{color:var(--mut);font-size:13px}
.filters{margin:12px 0 16px;display:flex;gap:8px;flex-wrap:wrap}
.filters button{border:1px solid var(--line);background:var(--panel);color:var(--ink);
padding:5px 12px;border-radius:999px;cursor:pointer;font-size:13px}
.filters button.on{background:var(--ink);color:#fff;border-color:var(--ink)}
.filters button:focus-visible{outline:2px solid var(--blue);outline-offset:2px}
.row{background:var(--panel);border:1px solid var(--line);border-radius:8px;margin-bottom:8px;overflow:hidden}
.row.flagged{border-left:4px solid var(--red)}
.head{display:grid;grid-template-columns:130px 1fr 1fr 220px;gap:14px;padding:11px 14px;
cursor:pointer;align-items:center}
.head:hover{background:#F7F9FA}
.head:focus-visible{outline:2px solid var(--blue);outline-offset:-2px}
.id{font-size:12.5px}.id .dt{color:var(--mut)}
.who{font-size:13px}.who .to{color:var(--mut)}
.what{font-size:13px;color:var(--mut)}.what b{color:var(--ink);font-weight:600}
.chips{display:flex;gap:6px;justify-content:flex-end}
.chip{min-width:62px;text-align:center;padding:3px 7px;border-radius:6px;font-size:12px;font-weight:600}
.chip small{display:block;font-weight:400;font-size:10px;letter-spacing:.4px;text-transform:uppercase;opacity:.75}
.lo{background:var(--greenbg);color:var(--green)}.md{background:var(--amberbg);color:var(--amber)}
.hi{background:var(--redbg);color:var(--red)}
.detail{display:none;border-top:1px solid var(--line);padding:16px;background:#FBFCFD}
.row.open .detail{display:block}
.cols{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}
@media(max-width:900px){.head{grid-template-columns:1fr 1fr}.cols{grid-template-columns:1fr}}
.cat{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:12px}
.cat h3{font-size:12px;letter-spacing:.6px;text-transform:uppercase;color:var(--mut);
display:flex;justify-content:space-between;margin-bottom:10px}
.cat h3 .tot{font-size:15px}
.crit{margin-bottom:10px}
.crit .l1{display:flex;justify-content:space-between;font-size:12.5px;font-weight:600}
.bar{height:5px;background:#EDF0F3;border-radius:3px;margin:3px 0 4px}
.bar i{display:block;height:100%;border-radius:3px;background:var(--blue)}
.crit.neg i{background:#C9D2DA}
.exp{font-size:12px;color:var(--mut)}
.src{font-size:11px;color:#8494A3;font-style:italic}
.section{margin-top:16px}
.section h4{font-size:12px;letter-spacing:.6px;text-transform:uppercase;color:var(--mut);margin-bottom:8px}
.rev{font-size:12.5px;padding:6px 10px;border-left:2px solid var(--line);margin-bottom:6px}
.dossier{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:12px;margin-bottom:10px}
.dossier h5{font-size:13px;margin-bottom:6px}
.dossier .sum{font-size:12.5px;margin-bottom:10px}
.step{display:grid;grid-template-columns:14px 1fr;gap:8px;font-size:12px;margin-bottom:7px}
.dot{width:8px;height:8px;border-radius:50%;margin-top:4px;background:var(--green)}
.dot.warn{background:var(--amber)}.dot.high{background:var(--red)}
.step b{font-weight:600}
.note{font-size:11.5px;color:var(--mut);font-style:italic;margin-top:6px}
footer{color:var(--mut);font-size:12px;margin-top:18px}
"""

JS = """
const cls=s=>s>=70?'hi':s>=50?'md':'lo';
const esc=t=>String(t).replace(/&/g,'&amp;').replace(/</g,'&lt;');
function chip(l,s){return `<div class="chip mono ${cls(s)}"><small>${l}</small>${s}</div>`}
function critHtml(c){const w=c.max_points?Math.round(100*c.points/c.max_points):0;
 return `<div class="crit ${c.points===0?'neg':''}">
  <div class="l1"><span>${esc(c.criterion)}</span><span class="mono">${c.points>0?'+':''}${c.points} / ${c.max_points}</span></div>
  <div class="bar"><i style="width:${w}%"></i></div>
  <div class="exp">${esc(c.explanation)}</div><div class="src">source: ${esc(c.source)}</div></div>`}
function catHtml(s){return `<div class="cat"><h3><span>${s.category} risk</span>
 <span class="tot mono ${s.total>=s.threshold?'hi':''}" style="background:none">${s.total} / 100</span></h3>
 ${s.components.map(critHtml).join('')}
 <div class="src">flag threshold: ${s.threshold}</div></div>`}
function dossierHtml(d){return `<div class="dossier"><h5>Agent dossier: ${esc(d.entity)} <span class="mono" style="color:var(--mut)">(${d.entity_id})</span></h5>
 <div class="sum">${esc(d.summary)}</div>
 <div class="src" style="margin-bottom:8px">triggered by: ${d.triggered_by.map(esc).join('; ')}</div>
 ${d.steps.map(s=>`<div class="step"><span class="dot ${s.severity}"></span><span><b>${esc(s.step)}.</b> ${esc(s.finding)}<br><span class="src">source: ${esc(s.source)}</span></span></div>`).join('')}
 <div class="note">${esc(d.note)}</div></div>`}
function detail(r){const sh=r.shipment;
 let h=`<div class="cols">${['drug','arms','fraud'].map(k=>catHtml(r.scores[k])).join('')}</div>`;
 h+=`<div class="section"><h4>Score revisions (immutable log)</h4>${r.revisions.map(v=>
   `<div class="rev"><b>rev ${v.rev}</b> — ${esc(v.reason)} <span class="mono">[drug ${v.scores.drug} · arms ${v.scores.arms} · fraud ${v.scores.fraud}]</span><br><span class="src">${esc(v.engine)}</span></div>`).join('')}</div>`;
 if(r.dossiers.length)h+=`<div class="section"><h4>Attached research</h4>${r.dossiers.map(id=>dossierHtml(DOSSIERS[id])).join('')}</div>`;
 h+=`<div class="section"><h4>Entry data</h4><div class="exp mono">${esc(sh.hs_code)} · ${esc(sh.description)} · $${sh.declared_value_usd.toLocaleString()} · ${sh.weight_kg.toLocaleString()} kg · ${sh.volume_m3} m³ · end use: ${esc(sh.end_use)}${sh.related_party?' · related-party transaction':''}</div></div>`;
 return h}
function row(r,i){const sh=r.shipment;
 const route=[sh.origin,...sh.transit,'US'].join(' → ');
 return `<div class="row ${r.flagged?'flagged':''}" data-i="${i}">
  <div class="head" tabindex="0" role="button" aria-expanded="false">
   <div class="id mono">${sh.shipment_id}<br><span class="dt">${sh.filed} · ${esc(sh.port_of_entry)}</span></div>
   <div class="who">${esc(sh.shipper.name)}<br><span class="to">→ ${esc(sh.consignee.name)}</span></div>
   <div class="what"><b>${esc(sh.description)}</b><br>${esc(sh.hs_code)} · ${route}</div>
   <div class="chips">${chip('drug',r.scores.drug.total)}${chip('arms',r.scores.arms.total)}${chip('fraud',r.scores.fraud.total)}</div>
  </div><div class="detail" data-d="${i}"></div></div>`}
let mode='flagged';
function render(){const list=document.getElementById('list');
 const rs=DATA.map((r,i)=>[r,i]).filter(([r])=>mode==='all'?true:mode==='flagged'?r.flagged:r.flag_reasons.includes(mode));
 rs.sort((a,b)=>Math.max(b[0].scores.drug.total,b[0].scores.arms.total,b[0].scores.fraud.total)-Math.max(a[0].scores.drug.total,a[0].scores.arms.total,a[0].scores.fraud.total));
 list.innerHTML=rs.map(([r,i])=>row(r,i)).join('')||'<div class="stats">Nothing in this view.</div>';
 list.querySelectorAll('.head').forEach(h=>{const open=()=>{const rowEl=h.parentElement;
   const d=rowEl.querySelector('.detail');const i=+rowEl.dataset.i;
   if(!d.innerHTML)d.innerHTML=detail(DATA[i]);
   rowEl.classList.toggle('open');h.setAttribute('aria-expanded',rowEl.classList.contains('open'))};
  h.addEventListener('click',open);
  h.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();open()}})});
 document.querySelectorAll('.filters button').forEach(b=>b.classList.toggle('on',b.dataset.m===mode));}
document.querySelectorAll('.filters button').forEach(b=>b.addEventListener('click',()=>{mode=b.dataset.m;render()}));
render();
"""

TEMPLATE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Cargo Risk Triage — prototype</title><style>{css}</style></head><body>
<header><h1>Cargo Risk Triage <span>· scoring engine prototype</span></h1>
<div class="stats mono">{n} shipments · {nf} flagged · thresholds: category ≥ 70, composite avg ≥ 55</div></header>
<div class="stats">Synthetic data. Every score is a sum of visible criteria; expand a row for the full breakdown,
revision log, and any attached agent dossiers. The system narrows attention and explains why — dispositions stay with the officer.</div>
<div class="filters">
<button data-m="flagged">Flagged</button><button data-m="all">All shipments</button>
<button data-m="drug">Drug flags</button><button data-m="arms">Arms flags</button><button data-m="fraud">Fraud flags</button>
</div>
<div id="list"></div>
<footer>Engine {engine} · CV layer stubbed · prototype, not for operational use</footer>
<script>const DATA={data};const DOSSIERS={dossiers};{js}</script>
</body></html>"""


def _safe(obj):
    return json.dumps(obj, separators=(",", ":")).replace("</", "<\\/")


def build(results, dossiers, engine, out_path="dashboard.html"):
    html = TEMPLATE.format(
        css=CSS, js=JS,
        n=len(results), nf=sum(1 for r in results if r["flagged"]),
        engine=engine,
        data=_safe(results), dossiers=_safe(dossiers))
    with open(out_path, "w") as f:
        f.write(html)
    return out_path
