# -*- coding: utf-8 -*-
"""生成 2020-2026 模拟实盘可交互 HTML 收益曲线报告（自包含，无外部依赖）。"""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "gene_analysis"
DATA = json.loads((OUT / "backtest_r12_2020_2026.json").read_text(encoding="utf-8"))
HTML = OUT / "backtest_r12_2020_2026.html"

TMPL = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>低热大阳板 · 隔夜打板模拟实盘 | 2020–2026</title>
<style>
:root{
  --bg:#0d1014; --bg2:#141920; --panel:#171d25; --panel2:#1c232c;
  --ink:#eae5d9; --muted:#98a0ab; --dim:#646d7a; --line:#2b3440;
  --gold:#e3b45c; --gold-dim:#8a6d38; --up:#f05a4f; --down:#39b58a;
  --serif:"Songti SC","Noto Serif SC","Source Han Serif SC",Georgia,serif;
  --mono:"JetBrains Mono","SFMono-Regular",Consolas,"Liberation Mono",monospace;
  --sans:"PingFang SC","Microsoft YaHei","Hiragino Sans GB",sans-serif;
}
*{box-sizing:border-box}
html,body{margin:0;padding:0;background:var(--bg);color:var(--ink);font-family:var(--sans);font-size:13px;line-height:1.55}
body{background-image:radial-gradient(ellipse 900px 500px at 12% -8%,rgba(227,180,92,.09),transparent 65%),
  radial-gradient(ellipse 700px 400px at 95% 5%,rgba(240,90,79,.05),transparent 60%),
  linear-gradient(rgba(255,255,255,.016) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.016) 1px,transparent 1px);
  background-size:auto,auto,44px 44px,44px 44px;background-attachment:fixed}
.wrap{max-width:1520px;margin:0 auto;padding:28px 30px 70px}
header{display:flex;flex-wrap:wrap;align-items:flex-end;justify-content:space-between;gap:18px;border-bottom:1px solid var(--line);padding-bottom:20px;margin-bottom:20px}
.eyebrow{font-family:var(--mono);font-size:10px;letter-spacing:.22em;color:var(--gold);text-transform:uppercase;margin-bottom:8px}
h1{font-family:var(--serif);font-size:30px;line-height:1.2;margin:0;font-weight:700;letter-spacing:.02em}
h1 em{font-style:normal;color:var(--gold)}
.sub{color:var(--muted);margin-top:8px;font-size:12px}
.badge{display:inline-flex;align-items:center;gap:7px;font-family:var(--mono);font-size:10px;letter-spacing:.06em;padding:5px 10px;border:1px solid var(--line);border-radius:2px;color:var(--muted);background:var(--panel)}
.badge.ok{border-color:#2f6b55;color:#7fdcba}.badge.warn{border-color:#7a5324;color:var(--gold)}
.dot{width:6px;height:6px;border-radius:50%;background:currentColor;box-shadow:0 0 8px currentColor}
.warnbar{display:flex;gap:14px;align-items:flex-start;border:1px solid #6b4520;border-left:3px solid var(--gold);background:linear-gradient(90deg,rgba(227,180,92,.12),rgba(227,180,92,.03));padding:13px 16px;margin-bottom:22px;border-radius:2px}
.warnbar .tag{font-family:var(--mono);font-size:10px;letter-spacing:.14em;color:var(--gold);white-space:nowrap;padding-top:2px}
.warnbar p{margin:0;color:#d9cfb8;font-size:12px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(196px,1fr));gap:1px;background:var(--line);border:1px solid var(--line);margin-bottom:22px}
.kpi{background:var(--panel);padding:14px 16px;min-width:0}
.kpi .k{font-size:11px;color:var(--muted);letter-spacing:.04em}
.kpi .v{font-family:var(--mono);font-size:18px;font-weight:600;margin-top:6px;letter-spacing:-.02em;font-variant-numeric:tabular-nums;white-space:nowrap}
.kpi .s{font-size:10px;color:var(--dim);margin-top:3px;font-family:var(--mono)}
.up{color:var(--up)}.down{color:var(--down)}.gold{color:var(--gold)}
.grid{display:block}
.card{background:var(--panel);border:1px solid var(--line);border-radius:2px;position:relative}
.snapwin{position:fixed;right:24px;top:24px;width:720px;max-width:calc(100vw - 32px);max-height:calc(100vh - 48px);z-index:100;display:flex;flex-direction:column;background:var(--panel);border:1px solid var(--gold-dim);box-shadow:0 26px 70px rgba(0,0,0,.72),0 0 0 1px rgba(227,180,92,.10);border-radius:2px}
.snapwin.hidden{display:none}
.snapbar{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:10px 14px;background:linear-gradient(90deg,rgba(227,180,92,.16),rgba(227,180,92,.04));border-bottom:1px solid var(--line);cursor:move;user-select:none}
.snapbar h2{font-family:var(--serif);font-size:15px;margin:0;font-weight:700;letter-spacing:.03em}
.snapbar .ops{display:flex;gap:8px;align-items:center}
.snap-ctl{display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding:9px 14px;border-bottom:1px solid var(--line);background:var(--bg2)}
.snap-ctl select{min-width:138px}
.snap-cols{display:grid;grid-template-columns:1fr 1fr;gap:1px;background:var(--line);overflow:auto}
.snap-col{background:var(--panel);padding:10px 12px;min-height:120px}
.snap-col h3{font-family:var(--mono);font-size:10px;letter-spacing:.1em;color:var(--up);margin:0 0 8px;padding-bottom:6px;border-bottom:1px solid var(--line);display:flex;justify-content:space-between}
.snap-col.sell h3{color:var(--down)}
.hovertip{position:fixed;z-index:90;pointer-events:none;background:rgba(13,16,20,.94);border:1px solid var(--gold-dim);padding:5px 9px;font-family:var(--mono);font-size:10px;color:var(--ink);white-space:nowrap;display:none}
.card-h{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px;padding:13px 16px;border-bottom:1px solid var(--line)}
.card-h h2{font-family:var(--serif);font-size:16px;margin:0;font-weight:700;letter-spacing:.03em}
.card-h .hint{font-size:10px;color:var(--dim);font-family:var(--mono)}
.tabs{display:inline-flex;border:1px solid var(--line);border-radius:2px;overflow:hidden;background:var(--bg2)}
.tabs button{background:none;border:0;color:var(--muted);font-family:var(--mono);font-size:11px;padding:6px 11px;cursor:pointer;transition:.15s}
.tabs button+button{border-left:1px solid var(--line)}
.tabs button:hover{color:var(--ink)}
.tabs button.active{background:var(--gold);color:#12151a;font-weight:700}
.chart-tools{display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding:10px 16px;border-bottom:1px solid var(--line);background:var(--bg2)}
.chip{background:var(--panel);border:1px solid var(--line);color:var(--muted);font-family:var(--mono);font-size:10px;padding:4px 9px;cursor:pointer;border-radius:2px;transition:.15s}
.chip:hover{border-color:var(--gold-dim);color:var(--ink)}
.chip.active{border-color:var(--gold);color:var(--gold);background:rgba(227,180,92,.08)}
.chart-box{position:relative;height:430px;padding:8px 8px 0}
canvas{display:block;width:100%;height:100%;cursor:crosshair}
.chart-foot{display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;padding:9px 16px;border-top:1px solid var(--line);font-family:var(--mono);font-size:10px;color:var(--dim)}
.side-h{font-family:var(--mono);font-size:10px;letter-spacing:.14em;color:var(--gold);padding:12px 16px 6px}
.side-date{font-family:var(--mono);font-size:21px;font-weight:700;padding:0 16px 10px;border-bottom:1px solid var(--line)}
.side-metrics{display:grid;grid-template-columns:1fr 1fr;gap:1px;background:var(--line);border-bottom:1px solid var(--line)}
.sm{background:var(--panel2);padding:10px 14px}
.sm .k{font-size:10px;color:var(--muted)}.sm .v{font-family:var(--mono);font-size:14px;margin-top:3px;font-weight:600}
.side-rows{padding:10px 12px 14px;max-height:430px;overflow:auto}
.side-rows .lbl{font-size:10px;color:var(--dim);font-family:var(--mono);letter-spacing:.08em;margin:6px 4px 8px}
.pos{border:1px solid var(--line);background:var(--bg2);padding:9px 10px;margin-bottom:7px;border-radius:2px}
.pos-top{display:flex;justify-content:space-between;align-items:center;gap:8px}
.pos .sym{font-family:var(--mono);font-weight:700;font-size:12px;display:flex;align-items:baseline;gap:7px;flex-wrap:wrap}
.pos .sym .nm{font-family:var(--sans);font-size:12px;color:var(--ink);font-weight:700}
.pos .sym .cd{color:var(--gold);font-size:11px}
.pos .sym .sc{font-size:10px;color:var(--muted);font-weight:500;border:1px solid var(--line);padding:0 5px;border-radius:2px;background:var(--panel)}
.snap-note{padding:7px 14px;font-size:10px;color:var(--dim);border-bottom:1px solid var(--line);background:var(--panel2)}
.op{font-family:var(--mono);font-size:10px;padding:1px 6px;border:1px solid;border-radius:2px}
.op.买{border-color:#8c4b44;color:#ff8b80;background:rgba(240,90,79,.12)}
.op.卖{border-color:#3c7760;color:#6ed9af;background:rgba(57,181,138,.12)}
.op.持{border-color:#6b5a38;color:var(--gold);background:rgba(227,180,92,.08)}
.pos-grid{display:grid;grid-template-columns:1fr 1fr;gap:3px 10px;margin-top:7px;font-family:var(--mono);font-size:10px;color:var(--muted)}
.pos-grid b{color:var(--ink);font-weight:600}
.pos .note{margin-top:6px;font-size:10px;color:var(--dim);border-top:1px dashed var(--line);padding-top:5px}
.empty{color:var(--dim);font-size:11px;padding:12px 4px;font-family:var(--mono)}
section{margin-top:24px}
.sec-t{font-family:var(--serif);font-size:18px;font-weight:700;margin:0 0 4px;letter-spacing:.03em}
.sec-s{color:var(--muted);font-size:11px;margin:0 0 12px}
.two{display:grid;grid-template-columns:1fr 1fr;gap:18px}
table{width:100%;border-collapse:collapse;font-family:var(--mono);font-size:11px;font-variant-numeric:tabular-nums}
th,td{padding:8px 10px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}
th:first-child,td:first-child{text-align:left}
th{color:var(--muted);font-weight:500;background:var(--bg2);position:sticky;top:0;z-index:1;font-size:10px;letter-spacing:.04em}
th.sortable{cursor:pointer}th.sortable:hover{color:var(--gold)}
tbody tr:hover{background:rgba(227,180,92,.05)}
.scroll{max-height:330px;overflow:auto}
.bar-wrap{display:inline-block;width:64px;height:6px;background:var(--bg2);vertical-align:middle;margin-left:8px;border-radius:1px}
.bar{height:100%;background:var(--up);border-radius:1px}
.tools{display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding:12px 16px;border-bottom:1px solid var(--line);background:var(--bg2)}
input,select{background:var(--bg);border:1px solid var(--line);color:var(--ink);font-family:var(--mono);font-size:11px;padding:6px 8px;border-radius:2px;outline:none}
input:focus,select:focus{border-color:var(--gold)}
.pager{display:flex;justify-content:space-between;align-items:center;padding:10px 16px;font-family:var(--mono);font-size:10px;color:var(--dim)}
.pager button{background:var(--bg2);border:1px solid var(--line);color:var(--ink);font-family:var(--mono);font-size:10px;padding:4px 9px;cursor:pointer;border-radius:2px}
.pager button:hover{border-color:var(--gold)}
.kv{display:grid;grid-template-columns:150px 1fr;gap:0;border-top:1px solid var(--line)}
.kv dt,.kv dd{margin:0;padding:9px 12px;border-bottom:1px solid var(--line);font-size:11px}
.kv dt{color:var(--muted);background:var(--bg2);font-family:var(--mono);font-size:10px}
.kv dd{color:var(--ink)}
ul.notes{margin:8px 0 0;padding-left:18px;color:var(--muted);font-size:11px}
ul.notes li{margin:6px 0}
footer{margin-top:32px;border-top:1px solid var(--line);padding-top:14px;color:var(--dim);font-family:var(--mono);font-size:10px;display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px}
@media(max-width:1080px){.two{grid-template-columns:1fr}.chart-box{height:360px}.snap-cols{grid-template-columns:1fr}}
</style>
</head>
<body>
<div class="wrap">
<header>
  <div>
    <div class="eyebrow">R12 · OVERNIGHT LIMIT-UP SIMULATION · 2020—2026</div>
    <h1>低热大阳板 <em>·</em> 涨停价打板 → 次日开盘兑现</h1>
    <div class="sub">模拟实盘收益曲线 · 初始资金 50,000 元 · 强制 A 股 T+1 · 往返 0.3% 成本 · 数据源截至 2026-12-18</div>
  </div>
  <div style="display:flex;gap:8px;flex-wrap:wrap">
    <span class="badge ok"><span class="dot"></span>逐日权益 × 逐笔买卖复算一致</span>
    <span class="badge warn" id="engineBadge"></span>
  </div>
</header>

<div class="warnbar">
  <div class="tag">⚠ 模型结果警示</div>
  <p id="warnText"></p>
</div>

<div class="kpis" id="kpis"></div>

<div class="grid">
  <div class="card">
    <div class="card-h">
      <h2>净值曲线</h2>
      <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
        <div class="tabs" id="metricTabs">
          <button data-m="ret_pct" class="active">收益率 %</button>
          <button data-m="ret_amt">收益金额 元</button>
        </div>
        <button class="chip" id="toggleSnap">隐藏交易快照</button>
      </div>
    </div>
    <div class="chart-tools">
      <span style="font-family:var(--mono);font-size:10px;color:var(--muted)">纵轴</span>
      <div class="tabs" id="scaleTabs">
        <button data-s="log" class="active">对数（推荐）</button>
        <button data-s="linear">线性</button>
      </div>
      <span style="width:8px"></span>
      <span style="font-family:var(--mono);font-size:10px;color:var(--muted)">区间</span>
      <span id="yearChips" style="display:inline-flex;gap:5px;flex-wrap:wrap"></span>
      <button class="chip" id="resetZoom">重置缩放</button>
    </div>
    <div class="chart-box"><canvas id="chart"></canvas></div>
    <div class="chart-foot">
      <span>悬浮查看日期与数值；点击曲线跳转交易快照至该日期；拖拽框选放大；← → 逐日移动</span>
      <span id="chartFootRight"></span>
    </div>
  </div>
</div>

<div class="snapwin" id="snapWin">
  <div class="snapbar" id="snapBar">
    <h2>当日交易快照 · 独立窗口</h2>
    <div class="ops">
      <span class="hint" id="sideIdx" style="font-family:var(--mono);font-size:10px;color:var(--muted)"></span>
      <button class="chip" id="snapClose">关闭 ×</button>
    </div>
  </div>
  <div class="snap-ctl">
    <button class="chip" id="snapPrev">◀ 上一交易日</button>
    <select id="snapDate" aria-label="选择交易日"></select>
    <button class="chip" id="snapNext">下一交易日 ▶</button>
    <button class="chip" id="snapToday">末日</button>
  </div>
  <div class="side-metrics" id="sideMetrics"></div>
  <div class="snap-note">卡片显示「股票简称 股票代码 当日score值」；score 为该笔建仓当日选股评分（卖出卡片沿用建仓日评分）。简称取自 data/stocks.parquet 最新快照，未回溯历史时点简称。</div>
  <div class="snap-cols" id="sideRows">
    <div class="snap-col buy"><h3>买入 / 收盘持仓（买 · 持）<span id="buyCnt"></span></h3><div id="colBuy"></div></div>
    <div class="snap-col sell"><h3>卖出 · 实现收益<span id="sellCnt"></span></h3><div id="colSell"></div></div>
  </div>
</div>
<div class="hovertip" id="hoverTip"></div>

<section>
  <h2 class="sec-t">分年度表现</h2>
  <p class="sec-s">年度复合收益率 = 当年逐日净值连乘 − 1；下方为模拟复利口径，不代表可实现收益。</p>
  <div class="card"><div class="scroll"><table id="yearTable">
    <thead><tr><th>年份</th><th>交易日</th><th>成交笔数</th><th>年度收益率</th><th>年末权益（元）</th><th>年内最大回撤</th></tr></thead>
    <tbody></tbody>
  </table></div></div>
</section>

<section>
  <h2 class="sec-t">交易明细</h2>
  <p class="sec-s">共 <span id="tradeCount"></span> 笔已平仓交易；每笔为「t 日涨停价 c0 买入 → t+1 开盘卖出」，已扣双边 0.3% 费用。</p>
  <div class="card">
    <div class="tools">
      <input id="q" placeholder="搜索代码 / 日期，如 603178 或 2024-03" style="width:190px">
      <select id="fy"><option value="">全部年份</option></select>
      <select id="fr"><option value="">全部结果</option><option value="win">盈利</option><option value="loss">亏损</option></select>
      <span class="hint" style="margin-left:auto;font-family:var(--mono);font-size:10px;color:var(--dim)">点击表头排序</span>
    </div>
    <div class="scroll"><table id="tradeTable">
      <thead><tr>
        <th class="sortable" data-k="buy_date">买入日</th><th class="sortable" data-k="sell_date">卖出日</th>
        <th class="sortable" data-k="symbol">代码</th><th class="sortable" data-k="shares">股数</th>
        <th class="sortable" data-k="buy_price">买价</th><th class="sortable" data-k="sell_price">卖价</th>
        <th class="sortable" data-k="fees">费用</th><th class="sortable" data-k="realized">实现收益(元)</th>
        <th class="sortable" data-k="ret_pct">收益率%</th><th class="sortable" data-k="score">score</th>
        <th>低热严格</th>
      </tr></thead>
      <tbody></tbody>
    </table></div>
    <div class="pager"><span id="pageInfo"></span><span><button id="prev">上一页</button> <button id="next">下一页</button></span></div>
  </div>
</section>

<section class="two">
  <div class="card">
    <div class="card-h"><h2>参数与口径摘要</h2></div>
    <dl class="kv" id="params"></dl>
  </div>
  <div class="card">
    <div class="card-h"><h2>结论、提示与局限性</h2></div>
    <div style="padding:14px 16px">
      <ul class="notes">
        <li><b>无未来函数</b>：t 日收盘用 t 日及之前价格/均线/连板/振幅与 t−2 情绪选出前 3；t 日涨停价 c0 买入；t+1 开盘卖出。所有事前条件在下单时已知。</li>
        <li><b>事后归因</b>：本报告是对已确认 R12 统计规律的模拟复算，不是独立样本外验证；<code>m−d</code> 越小机械同期相关越强，历史统计不可直接外推。</li>
        <li><b>极端/窄分箱需核对样本量</b>：分层结论受小样本与 Off-by-one 边界影响，参考原始 33,234 锚点研究与 R12 精细 32 箱统计。</li>
        <li><b>未扣封单逆向选择</b>：模型将「触及涨停价 c0」视为「按 c0 100% 成交」，无逐笔委托/封单/开板时间数据，实际打板成交率与排队劣势会显著削弱收益。</li>
        <li><b>资金容量限制</b>：满仓日复投使末期单票下单量达数千万股、单笔数亿元，远超个股流动性，实盘无法按此规模成交。</li>
        <li><b>未建模项</b>：停牌/涨跌停无法卖出、退市、幸存者偏差、冲击成本、分红送转、交易制度变更；一字跌停顺延规则已实现但样本极少。</li>
        <li><b>不承诺年化复利</b>：曲线为理想化模型数值，仅用于展示规则在历史数据上的机械演化，不构成收益承诺或投资建议。</li>
      </ul>
    </div>
  </div>
</section>

<footer>
  <span id="footL"></span><span id="footR"></span>
</footer>
</div>

<script id="PAYLOAD" type="application/json">__PAYLOAD__</script>
<script>
(function(){
"use strict";
var D = JSON.parse(document.getElementById("PAYLOAD").textContent);
var days = D.daily, trades = D.trades, P = D.params, S = D.summary;
var INIT = S.init;
var fmt = function(x,n){ n=(n===undefined)?2:n; return (x<0?"-":"")+Math.abs(x).toLocaleString("zh-CN",{minimumFractionDigits:n,maximumFractionDigits:n}); };
var fmtPct = function(x){ return (x>=0?"+":"")+fmt(x,2)+"%"; };
var fmtMoney = function(x){ return (x>=0?"+":"")+fmt(x,2); };
var esc = function(s){ return String(s==null?"":s).replace(/[&<>"']/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];}); };
var cls = function(x){ return x>0?"up":(x<0?"down":""); };

document.getElementById("engineBadge").innerHTML = '<span class="dot"></span>'+esc(P.engine);
document.getElementById("warnText").textContent =
  "该曲线在「大阳板触及涨停价即 100% 按 c0 成交 + 每日净值全额复投」的理想化假设下，由 "+
  trades.length.toLocaleString("zh-CN")+" 笔隔夜交易机械复利至 "+fmt(S.final,0)+
  " 元（累计 "+fmt(S.ret_pct,0)+"%）。未扣封单逆向选择、排队失败、冲击成本与资金容量限制；末期单票下单量达数千万股，实盘不可复现。本页仅作规则一致性的模型模拟，不承诺年化复利，不构成投资建议。";
document.getElementById("footL").textContent = "数据来源："+P.data.join(" | ");
document.getElementById("footR").textContent = "回测区间 "+P.period[0]+" ~ "+P.period[1]+" · 复算校验 PASS";

var kpi = [
  ["初始资金", fmt(INIT,0)+" 元", "无杠杆 · 单票≤20%净值 · 单日≤3只"],
  ["期末权益", fmt(S.final,0)+" 元", "理想化满仓日复投模型值", "gold"],
  ["累计收益金额", fmtMoney(S.ret_amt)+" 元", "相对初始 "+fmt(INIT,0)+" 元", cls(S.ret_amt)],
  ["累计收益率", fmtPct(S.ret_pct), "起点 0.00%", cls(S.ret_pct)],
  ["最大回撤", fmtPct(S.max_dd_pct), fmt(S.max_dd_amt,0)+" 元", "down"],
  ["成交笔数", S.n_trades.toLocaleString("zh-CN"), "胜率 "+fmt(S.win_rate,2)+"%"],
  ["单笔平均收益", fmtMoney(S.avg_trade)+" 元", "平均收益率 "+fmtPct(S.avg_ret_pct)],
  ["严格低热占比", fmt(S.strict_lowheat_pick_pct,1)+"%", "1板 · 20日涨幅<40% · 偏离MA5<8%"],
];
document.getElementById("kpis").innerHTML = kpi.map(function(k){
  return '<div class="kpi"><div class="k">'+esc(k[0])+'</div><div class="v '+(k[3]||"")+'">'+esc(k[1])+'</div><div class="s">'+esc(k[2])+'</div></div>';
}).join("");

// 年度表
var years = Object.keys(S.by_year).sort();
var ybody = years.map(function(y){
  var ds = days.filter(function(d){return d.day.slice(0,4)===y;});
  var ts = trades.filter(function(t){return t.sell_date.slice(0,4)===y;});
  var e0 = ds[0].equity - ds[0].ret_amt;
  var peak = e0, mdd = 0;
  ds.forEach(function(d){ peak=Math.max(peak,d.equity); mdd=Math.min(mdd,d.equity/peak-1); });
  return '<tr><td>'+y+'</td><td>'+ds.length+'</td><td>'+ts.length+'</td><td class="'+cls(S.by_year[y])+'">'+fmtPct(S.by_year[y])+
    '<span class="bar-wrap"><span class="bar" style="width:'+Math.min(100,Math.max(4,S.by_year[y]/5))+'%"></span></span></td><td>'+fmt(ds[ds.length-1].equity,0)+'</td><td class="down">'+fmtPct(mdd*100)+'</td></tr>';
});
document.querySelector("#yearTable tbody").innerHTML = ybody.join("");

// 参数表
var pk = [
  ["回测引擎", P.engine],["回测区间", P.period[0]+" ~ "+P.period[1]+"（"+days.length+" 个交易日）"],
  ["初始资金 / 成本", fmt(INIT,0)+" 元；买入 "+P.cost_side_pct+"% + 卖出 "+P.cost_side_pct+"% = 往返 "+P.cost_roundtrip_pct+"%"],
  ["择股域", "R12 7条件 r≥12% 涨停锚点（33,234 个）；C>MA10/MA20/MA120/MA250；自由流通市值<300亿；近1月涨停≥3次（含当日）"],
  ["形态过滤", "仅大阳板（开盘涨幅<7%），排除一字板（开盘>9%且最低≥9%）与 T 字板（开盘≥7%非一字）；振幅 5~12%"],
  ["低热与排序", "低热优先 1 板、20日涨幅<40%、close/MA5−1<8%；score = 20日涨幅×100 + (close/MA5−1)×100 + 10×连板数，升序取前 3"],
  ["成交与卖出", "t 日触及涨停价 c0 按 c0 限价打板，仅成交才建仓；t+1 集合竞价以开盘价全部卖出，强制 A 股 T+1"],
  ["仓位与情绪", "等权，单日最多 3 只，单票≤"+P.cap_pos_pct+"% 净值，无杠杆；t−2 情绪系数 "+JSON.stringify(P.emotion_coef)+
    "；mainline 情绪仅覆盖 2022-08-26 起，此前 "+S.emotion_missing_days+" 个交易日按「其余 70%」处理"],
  ["成交假设", P.fill_assumption],
  ["复算校验", "逐日权益变化 = 当日已实现平仓盈亏 + 持仓市值变化 − 买入费用；期末权益 = 初始资金 + 全部 "+trades.length+" 笔已实现收益（断言通过）"],
];
document.getElementById("params").innerHTML = pk.map(function(k){return '<dt>'+esc(k[0])+'</dt><dd>'+esc(k[1])+'</dd>';}).join("");

// ============ 主图 ============
var canvas = document.getElementById("chart"), ctx = canvas.getContext("2d");
var state = {metric:"ret_pct", scale:"log", lo:0, hi:days.length-1, hover:null, drag:null,
             snapIdx:days.length-1, snapOpen:true};
var snapWin=document.getElementById("snapWin"), hoverTip=document.getElementById("hoverTip");
document.getElementById("snapDate").innerHTML = days.map(function(d,i){
  return '<option value="'+i+'">'+d.day+'</option>';
}).join("");
var W=0,H=0,pad={l:74,r:18,t:18,b:30};
var yearsAll = ["全部"].concat(years);
document.getElementById("yearChips").innerHTML = yearsAll.map(function(y,i){
  return '<button class="chip'+(i===0?" active":"")+'" data-y="'+y+'">'+y+'</button>';
}).join("");
document.getElementById("yearChips").addEventListener("click",function(e){
  var b=e.target.closest("button"); if(!b)return;
  var y=b.dataset.y;
  if(y==="全部"){state.lo=0;state.hi=days.length-1;}
  else{var idx=[];days.forEach(function(d,i){if(d.day.slice(0,4)===y)idx.push(i);});state.lo=idx[0];state.hi=idx[idx.length-1];}
  document.querySelectorAll("#yearChips .chip").forEach(function(x){x.classList.toggle("active",x===b);});
  draw();
});
document.getElementById("resetZoom").onclick=function(){state.lo=0;state.hi=days.length-1;
  document.querySelectorAll("#yearChips .chip").forEach(function(x,i){x.classList.toggle("active",i===0);});draw();};
document.getElementById("metricTabs").addEventListener("click",function(e){
  var b=e.target.closest("button"); if(!b)return;
  state.metric=b.dataset.m;
  document.querySelectorAll("#metricTabs button").forEach(function(x){x.classList.toggle("active",x===b);});
  draw();
});
document.getElementById("scaleTabs").addEventListener("click",function(e){
  var b=e.target.closest("button"); if(!b)return;
  state.scale=b.dataset.s;
  document.querySelectorAll("#scaleTabs button").forEach(function(x){x.classList.toggle("active",x===b);});
  draw();
});

function val(d){ return state.metric==="ret_pct" ? d.ret_pct : d.ret_amt; }
function yOf(v){
  var lo=val(days[state.lo]), hi=val(days[state.hi]);
  var y0=Math.min(0,lo), y1=Math.max(0,hi);
  if(state.scale==="log"){
    var a=Math.log10(INIT+y0), b=Math.log10(Math.max(INIT+y1,INIT+1));
    var t=(Math.log10(Math.max(INIT+v,INIT))-a)/Math.max(1e-9,b-a);
    return H-pad.b-t*(H-pad.t-pad.b);
  }
  var span=Math.max(1e-6,y1-y0);
  return H-pad.b-((v-y0)/span)*(H-pad.t-pad.b);
}
function xOf(i){ return pad.l+(i-state.lo)/Math.max(1,state.hi-state.lo)*(W-pad.l-pad.r); }
function idxOf(x){ return Math.max(state.lo,Math.min(state.hi,Math.round(state.lo+(x-pad.l)/(W-pad.l-pad.r)*(state.hi-state.lo)))); }
function yLabel(t){
  var lo=val(days[state.lo]), hi=val(days[state.hi]);
  var y0=Math.min(0,lo), y1=Math.max(0,hi);
  var v;
  if(state.scale==="log"){
    var a=Math.log10(INIT+y0), b=Math.log10(Math.max(INIT+y1,INIT+1));
    v=Math.pow(10,a+t*(b-a))-INIT;
  } else v=y0+t*(y1-y0);
  var s=v>=0?"+":"-", a0=Math.abs(v), txt;
  if(a0>=1e8)txt=(a0/1e8).toFixed(1)+"亿";
  else if(a0>=1e4)txt=(a0/1e4).toFixed(0)+"万";
  else txt=fmt(a0,0);
  return s+txt+(state.metric==="ret_pct"?"%":"");
}
function resize(){
  var box=canvas.parentElement, r=box.getBoundingClientRect();
  W=Math.max(320,Math.floor(r.width-16)); H=Math.max(260,Math.floor(r.height-8));
  var dpr=window.devicePixelRatio||1;
  canvas.width=W*dpr; canvas.height=H*dpr; canvas.style.width=W+"px"; canvas.style.height=H+"px";
  ctx.setTransform(dpr,0,0,dpr,0,0);
  draw();
}
function draw(){
  ctx.clearRect(0,0,W,H);
  var n=state.hi-state.lo;
  // 网格与纵轴
  ctx.font='10px Consolas,monospace'; ctx.textBaseline='middle';
  for(var g=0;g<=5;g++){
    var t=g/5, yy=H-pad.b-t*(H-pad.t-pad.b);
    ctx.strokeStyle="rgba(255,255,255,.055)"; ctx.lineWidth=1;
    ctx.beginPath();ctx.moveTo(pad.l,yy);ctx.lineTo(W-pad.r,yy);ctx.stroke();
    ctx.fillStyle="#7d8693";ctx.textAlign="right";
    ctx.fillText(yLabel(t),pad.l-8,yy);
  }
  // 横轴年份刻度
  var lastY="";
  ctx.textAlign="center";ctx.textBaseline="top";
  for(var i=state.lo;i<=state.hi;i++){
    var y=days[i].day.slice(0,4);
    if(y!==lastY && (i===state.lo || days[i-1].day.slice(0,4)!==y)){
      lastY=y;var xx=xOf(i);
      ctx.strokeStyle="rgba(255,255,255,.04)";ctx.beginPath();ctx.moveTo(xx,pad.t);ctx.lineTo(xx,H-pad.b);ctx.stroke();
      ctx.fillStyle="#7d8693";ctx.fillText(y,xx,H-pad.b+9);
    }
  }
  // 面积 + 曲线
  var baseY=yOf(0);
  var grad=ctx.createLinearGradient(0,pad.t,0,H-pad.b);
  grad.addColorStop(0,"rgba(240,90,79,.34)");grad.addColorStop(1,"rgba(240,90,79,.015)");
  ctx.beginPath();ctx.moveTo(xOf(state.lo),baseY);
  for(var i=state.lo;i<=state.hi;i++)ctx.lineTo(xOf(i),yOf(val(days[i])));
  ctx.lineTo(xOf(state.hi),baseY);ctx.closePath();ctx.fillStyle=grad;ctx.fill();
  ctx.beginPath();
  for(var i=state.lo;i<=state.hi;i++){var xx=xOf(i),yy=yOf(val(days[i]));i===state.lo?ctx.moveTo(xx,yy):ctx.lineTo(xx,yy);}
  ctx.strokeStyle="#f05a4f";ctx.lineWidth=1.7;ctx.stroke();
  // 基准 0 线
  ctx.strokeStyle="rgba(227,180,92,.45)";ctx.setLineDash([4,4]);ctx.lineWidth=1;
  ctx.beginPath();ctx.moveTo(pad.l,baseY);ctx.lineTo(W-pad.r,baseY);ctx.stroke();ctx.setLineDash([]);
  // 拖拽选区
  if(state.drag){
    var a=Math.min(state.drag.x0,state.drag.x1),b=Math.max(state.drag.x0,state.drag.x1);
    ctx.fillStyle="rgba(227,180,92,.13)";ctx.fillRect(a,pad.t,b-a,H-pad.t-pad.b);
  }
  // 快照锚定线（点击曲线或选择日期跳转）
  var si=state.snapIdx;
  if(si>=state.lo && si<=state.hi){
    var sx=xOf(si),sy=yOf(val(days[si]));
    ctx.strokeStyle="rgba(227,180,92,.38)";ctx.lineWidth=1;ctx.setLineDash([3,3]);
    ctx.beginPath();ctx.moveTo(sx,pad.t);ctx.lineTo(sx,H-pad.b);ctx.stroke();ctx.setLineDash([]);
    ctx.beginPath();ctx.arc(sx,sy,3.5,0,Math.PI*2);ctx.fillStyle="#e3b45c";ctx.fill();
    ctx.strokeStyle="#0d1014";ctx.lineWidth=1.5;ctx.stroke();
  }
  // 悬浮十字线
  if(state.hover!=null && state.hover>=state.lo && state.hover<=state.hi){
    var xx=xOf(state.hover),yy=yOf(val(days[state.hover]));
    ctx.strokeStyle="rgba(227,180,92,.75)";ctx.lineWidth=1;
    ctx.beginPath();ctx.moveTo(xx,pad.t);ctx.lineTo(xx,H-pad.b);ctx.stroke();
    ctx.beginPath();ctx.arc(xx,yy,4.5,0,Math.PI*2);ctx.fillStyle="#e3b45c";ctx.fill();
    ctx.strokeStyle="#0d1014";ctx.lineWidth=2;ctx.stroke();
    var hd=days[state.hover], hv=val(hd);
    hoverTip.textContent=hd.day+" · "+(state.metric==="ret_pct"?fmtPct(hv):fmtMoney(hv)+" 元")+" · 点击查看快照";
    hoverTip.style.display="block";
    var cr=canvas.getBoundingClientRect();
    hoverTip.style.left=Math.min(window.innerWidth-260,Math.max(8,cr.left+xx+14))+"px";
    hoverTip.style.top=Math.max(8,cr.top+yy-34)+"px";
  } else hoverTip.style.display="none";
  document.getElementById("chartFootRight").textContent =
    (state.metric==="ret_pct"?"收益率":"收益金额")+" · "+(state.scale==="log"?"对数纵轴（起点 0）":"线性纵轴")+" · "+
    days[state.lo].day+" ~ "+days[state.hi].day;
}
function setSnapVisible(v){
  state.snapOpen=!!v;
  snapWin.classList.toggle("hidden",!state.snapOpen);
  document.getElementById("toggleSnap").textContent=state.snapOpen?"隐藏交易快照":"显示交易快照";
}
function setSnap(i,open){
  state.snapIdx=Math.max(0,Math.min(days.length-1,i));
  document.getElementById("snapDate").value=String(state.snapIdx);
  if(open)setSnapVisible(true);
  renderSnap(state.snapIdx);
  draw();
}
function renderSnap(i){
  var d=days[i];
  document.getElementById("sideIdx").textContent="DAY "+(i+1)+" / "+days.length;
  document.getElementById("sideMetrics").innerHTML=[
    ["交易日期",d.day,"gold"],["当日权益（元）",fmt(d.equity,2),""],
    ["累计收益率",fmtPct(d.ret_pct),cls(d.ret_pct)],["累计收益金额（元）",fmtMoney(d.ret_amt),cls(d.ret_amt)],
    ["可用现金（元）",fmt(d.cash,2),""],["t−2 情绪 / 仓位系数",esc(d.emotion)+" · "+fmt(d.coef*100,0)+"%","gold"]
  ].map(function(m){return '<div class="sm"><div class="k">'+m[0]+'</div><div class="v '+m[2]+'">'+m[1]+'</div></div>';}).join("");
  var rows=d.rows||[];
  var buy=rows.filter(function(r){return r.op!=="卖";});
  var sell=rows.filter(function(r){return r.op==="卖";});
  document.getElementById("buyCnt").textContent=buy.length+" 条";
  document.getElementById("sellCnt").textContent=sell.length+" 条";
  document.getElementById("colBuy").innerHTML=buy.length?buy.map(rowHtml).join(""):'<div class="empty">当日无买入 / 收盘持仓</div>';
  document.getElementById("colSell").innerHTML=sell.length?sell.map(rowHtml).join(""):'<div class="empty">当日无卖出</div>';
}
var NAME = D.names || {};
function rowHtml(r){
  var nm = r.name || NAME[r.symbol] || "";
  var sc = (r.score!==undefined && r.score!==null && isFinite(r.score)) ? fmt(r.score,2) : "—";
  return '<div class="pos"><div class="pos-top"><span class="sym">'+
    '<span class="nm">'+esc(nm)+'</span><span class="cd">'+esc(r.symbol)+'</span><span class="sc">score '+esc(sc)+'</span>'+
    '</span><span class="op '+r.op+'">'+r.op+'</span></div>'+
    '<div class="pos-grid"><span>收盘持仓量 <b>'+r.close_shares.toLocaleString("zh-CN")+' 股</b></span>'+
    '<span>成交/持仓股数 <b>'+r.trade_shares.toLocaleString("zh-CN")+'</b></span>'+
    '<span>当日盈亏 <b class="'+cls(r.pnl)+'">'+fmtMoney(r.pnl)+' 元</b></span>'+
    '<span>当日收益率 <b class="'+cls(r.ret_pct)+'">'+fmtPct(r.ret_pct)+'</b></span>'+
    '<span>后复权价 <b>'+fmt(r.price,4)+'</b></span>'+
    (r.hold_ret_pct!==undefined?'<span>持仓累计 <b class="'+cls(r.hold_ret_pct)+'">'+fmtPct(r.hold_ret_pct)+'</b></span>':'<span></span>')+
    '</div><div class="note">'+esc(r.note)+'</div></div>';
}
function localX(e){var r=canvas.getBoundingClientRect();return e.clientX-r.left;}
canvas.addEventListener("mousemove",function(e){
  var x=localX(e);
  if(state.drag){state.drag.x1=x;draw();return;}
  if(x<pad.l-10||x>W-pad.r+10){state.hover=null;}else{state.hover=idxOf(x);}
  draw();
});
canvas.addEventListener("mouseleave",function(){state.hover=null;state.drag=null;hoverTip.style.display="none";draw();});
canvas.addEventListener("mousedown",function(e){state.drag={x0:localX(e),x1:localX(e)};});
window.addEventListener("mouseup",function(e){
  if(!state.drag)return;
  var x0=state.drag.x0,x1=localX(e);
  var a=Math.min(x0,x1),b=Math.max(x0,x1);
  state.drag=null;
  if(b-a<=5){
    setSnap(idxOf(x1),true);   // 点击曲线：交易快照跳转至该日期
    return;
  }
  if(b-a>24){
    var i0=idxOf(a),i1=idxOf(b);
    if(i1>i0){state.lo=i0;state.hi=i1;
      document.querySelectorAll("#yearChips .chip").forEach(function(x){x.classList.remove("active");});}
  }
  draw();
});
document.getElementById("toggleSnap").onclick=function(){setSnapVisible(!state.snapOpen);};
document.getElementById("snapClose").onclick=function(){setSnapVisible(false);};
document.getElementById("snapPrev").onclick=function(){setSnap(state.snapIdx-1,true);};
document.getElementById("snapNext").onclick=function(){setSnap(state.snapIdx+1,true);};
document.getElementById("snapToday").onclick=function(){setSnap(days.length-1,true);};
document.getElementById("snapDate").addEventListener("change",function(e){setSnap(Number(e.target.value),true);});
// 独立窗口拖动
var dragWin=null;
document.getElementById("snapBar").addEventListener("mousedown",function(e){
  if(e.target.closest("button"))return;
  var r=snapWin.getBoundingClientRect();
  dragWin={dx:e.clientX-r.left,dy:e.clientY-r.top};
  snapWin.style.right="auto";snapWin.style.left=r.left+"px";snapWin.style.top=r.top+"px";
  e.preventDefault();
});
window.addEventListener("mousemove",function(e){
  if(!dragWin)return;
  var w=snapWin.offsetWidth,h=snapWin.offsetHeight;
  snapWin.style.left=Math.max(0,Math.min(window.innerWidth-w,e.clientX-dragWin.dx))+"px";
  snapWin.style.top=Math.max(0,Math.min(window.innerHeight-h,e.clientY-dragWin.dy))+"px";
});
window.addEventListener("mouseup",function(){dragWin=null;});
window.addEventListener("keydown",function(e){
  if(e.key==="ArrowLeft"||e.key==="ArrowRight"){
    var cur=state.hover==null?days.length-1:state.hover;
    state.hover=Math.max(0,Math.min(days.length-1,cur+(e.key==="ArrowRight"?1:-1)));
    if(state.hover<state.lo)state.lo=state.hover;if(state.hover>state.hi)state.hi=state.hover;
    draw();e.preventDefault();
  }
});
window.addEventListener("resize",resize);

// ============ 交易明细表 ============
var sortK="buy_date", sortDir=1, page=0, PER=40;
var fy=document.getElementById("fy");
years.forEach(function(y){var o=document.createElement("option");o.value=y;o.textContent=y;fy.appendChild(o);});
function filtered(){
  var q=document.getElementById("q").value.trim().toLowerCase(), y=fy.value, r=document.getElementById("fr").value;
  var out=trades.filter(function(t){
    if(y && t.sell_date.slice(0,4)!==y)return false;
    if(r==="win" && t.realized<=0)return false;
    if(r==="loss" && t.realized>=0)return false;
    if(q && t.symbol.toLowerCase().indexOf(q)<0 && t.buy_date.indexOf(q)<0 && t.sell_date.indexOf(q)<0)return false;
    return true;
  });
  out.sort(function(a,b){var x=a[sortK],z=b[sortK];return (x<z?-1:(x>z?1:0))*sortDir;});
  return out;
}
function renderTrades(){
  var arr=filtered(), maxP=Math.max(1,Math.ceil(arr.length/PER));
  if(page>=maxP)page=Math.max(0,maxP-1);
  var rows=arr.slice(page*PER,(page+1)*PER).map(function(t){
    return '<tr><td>'+t.buy_date+'</td><td>'+t.sell_date+'</td><td>'+esc(t.symbol)+'</td><td>'+t.shares.toLocaleString("zh-CN")+
      '</td><td>'+fmt(t.buy_price,4)+'</td><td>'+fmt(t.sell_price,4)+'</td><td>'+fmt(t.fees,2)+
      '</td><td class="'+cls(t.realized)+'">'+fmtMoney(t.realized)+'</td><td class="'+cls(t.ret_pct)+'">'+fmtPct(t.ret_pct)+
      '</td><td>'+fmt(t.score,2)+'</td><td>'+(t.strict_lowheat?"是":"—")+'</td></tr>';
  });
  document.querySelector("#tradeTable tbody").innerHTML=rows.join("")||'<tr><td colspan="11" style="text-align:center;color:var(--dim)">无匹配记录</td></tr>';
  document.getElementById("tradeCount").textContent=trades.length.toLocaleString("zh-CN");
  document.getElementById("pageInfo").textContent="筛选 "+arr.length.toLocaleString("zh-CN")+" 笔 · 第 "+(page+1)+" / "+maxP+" 页";
}
document.querySelector("#tradeTable thead").addEventListener("click",function(e){
  var th=e.target.closest("th.sortable"); if(!th)return;
  if(sortK===th.dataset.k)sortDir*=-1;else{sortK=th.dataset.k;sortDir=1;}
  page=0;renderTrades();
});
["q","fy","fr"].forEach(function(id){document.getElementById(id).addEventListener("input",function(){page=0;renderTrades();});});
document.getElementById("prev").onclick=function(){if(page>0){page--;renderTrades();}};
document.getElementById("next").onclick=function(){page++;renderTrades();};

renderTrades();
setSnap(state.snapIdx, true);
resize();
})();
</script>
</body>
</html>
"""

html = TMPL.replace("__PAYLOAD__", json.dumps(DATA, ensure_ascii=False, separators=(",", ":")))
HTML.write_text(html, encoding="utf-8")
print(f"written {HTML} ({HTML.stat().st_size/1024/1024:.2f} MB)")
