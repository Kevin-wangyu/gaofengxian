# -*- coding: utf-8 -*-
"""生成《交易策略.txt》修订版回测交互式 HTML 报告（自包含单文件）。

特性：
- 亮/暗双主题切换
- 独立可开关「交易明细窗口」：日期选择器 + 上一日/下一日 + 左中右三栏（买入/持有/卖出）
- 卡片标题格式：「股票代码 股票简称 连板数 score值」
- 净值曲线（收益率%/收益金额元、对数/线性、年份缩放、框选、悬浮）、成交记录表、参数与校验
"""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "gene_analysis"
RES = json.loads((OUT / "strategy_txt_result.json").read_text(encoding="utf-8"))
CHK = json.loads((OUT / "strategy_txt_engine_check.json").read_text(encoding="utf-8"))
HTML = OUT / "strategy_txt_backtest.html"

TMPL = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>交易策略.txt（修订版）· 模拟实盘回测 | 2022–2026</title>
<style>
:root{
  --bg:#0d1014;--bg2:#141920;--panel:#171d25;--panel2:#1c232c;--ink:#eae5d9;--muted:#98a0ab;--dim:#646d7a;--line:#2b3440;
  --gold:#e3b45c;--gold-dim:#8a6d38;--up:#f05a4f;--down:#39b58a;--grid:rgba(255,255,255,.055);--vgrid:rgba(255,255,255,.04);
  --shadow:0 24px 70px rgba(0,0,0,.62);--backdrop:rgba(5,8,12,.68);
  --serif:"Songti SC","Noto Serif SC","Source Han Serif SC",Georgia,serif;
  --mono:"JetBrains Mono","SFMono-Regular",Consolas,"Liberation Mono",monospace;
  --sans:"PingFang SC","Microsoft YaHei","Hiragino Sans GB",sans-serif;
}
body.light{
  --bg:#f4f1ea;--bg2:#ebe6dc;--panel:#ffffff;--panel2:#faf8f3;--ink:#202731;--muted:#5c6673;--dim:#8a929e;--line:#d9d3c7;
  --gold:#b47c24;--gold-dim:#d6b677;--up:#d63a30;--down:#0f8761;--grid:rgba(32,39,49,.07);--vgrid:rgba(32,39,49,.045);
  --shadow:0 24px 70px rgba(40,35,24,.22);--backdrop:rgba(32,39,49,.42);
}
*{box-sizing:border-box}
html,body{margin:0;padding:0;background:var(--bg);color:var(--ink);font-family:var(--sans);font-size:13px;line-height:1.55;
  transition:background .22s,color .22s}
body{background-image:radial-gradient(ellipse 900px 500px at 12% -8%,rgba(227,180,92,.08),transparent 65%),
  radial-gradient(ellipse 700px 400px at 95% 5%,rgba(240,90,79,.04),transparent 60%),
  linear-gradient(var(--vgrid) 1px,transparent 1px),linear-gradient(90deg,var(--vgrid) 1px,transparent 1px);
  background-size:auto,auto,44px 44px,44px 44px;background-attachment:fixed}
.wrap{max-width:1520px;margin:0 auto;padding:26px 30px 70px}
header{display:flex;flex-wrap:wrap;align-items:flex-end;justify-content:space-between;gap:16px;border-bottom:1px solid var(--line);padding-bottom:18px;margin-bottom:18px}
.eyebrow{font-family:var(--mono);font-size:10px;letter-spacing:.22em;color:var(--gold);text-transform:uppercase;margin-bottom:8px}
h1{font-family:var(--serif);font-size:29px;line-height:1.2;margin:0;font-weight:700;letter-spacing:.02em}
h1 em{font-style:normal;color:var(--gold)}
.sub{color:var(--muted);margin-top:8px;font-size:12px}
.hdr-actions{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.badge{display:inline-flex;align-items:center;gap:7px;font-family:var(--mono);font-size:10px;letter-spacing:.06em;padding:5px 10px;border:1px solid var(--line);border-radius:2px;color:var(--muted);background:var(--panel)}
.badge.ok{border-color:#2f6b55;color:#7fdcba}body.light .badge.ok{border-color:#a8d7c5;color:#0f8761}
.dot{width:6px;height:6px;border-radius:50%;background:currentColor;box-shadow:0 0 8px currentColor}
.btn{font-family:var(--mono);font-size:11px;padding:7px 13px;border:1px solid var(--gold-dim);background:var(--panel);color:var(--ink);border-radius:2px;cursor:pointer;transition:.16s;display:inline-flex;align-items:center;gap:7px}
.btn:hover{border-color:var(--gold);color:var(--gold);transform:translateY(-1px)}
.btn.primary{background:var(--gold);border-color:var(--gold);color:#12151a;font-weight:700}
body.light .btn.primary{color:#fff}
.btn.primary:hover{opacity:.9;color:#12151a}
.warnbar{display:flex;gap:14px;align-items:flex-start;border:1px solid var(--gold-dim);border-left:3px solid var(--gold);background:linear-gradient(90deg,rgba(227,180,92,.12),rgba(227,180,92,.03));padding:12px 16px;margin-bottom:20px;border-radius:2px}
.warnbar .tag{font-family:var(--mono);font-size:10px;letter-spacing:.14em;color:var(--gold);white-space:nowrap;padding-top:2px}
.warnbar p{margin:0;color:var(--muted);font-size:12px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:1px;background:var(--line);border:1px solid var(--line);margin-bottom:20px}
.kpi{background:var(--panel);padding:13px 16px;min-width:0}
.kpi .k{font-size:11px;color:var(--muted);letter-spacing:.04em}
.kpi .v{font-family:var(--mono);font-size:18px;font-weight:600;margin-top:6px;letter-spacing:-.02em;font-variant-numeric:tabular-nums;white-space:nowrap}
.kpi .s{font-size:10px;color:var(--dim);margin-top:3px;font-family:var(--mono)}
.up{color:var(--up)}.down{color:var(--down)}.gold{color:var(--gold)}
.card{background:var(--panel);border:1px solid var(--line);border-radius:2px;position:relative}
.card-h{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px;padding:12px 16px;border-bottom:1px solid var(--line)}
.card-h h2{font-family:var(--serif);font-size:16px;margin:0;font-weight:700;letter-spacing:.03em}
.card-h .hint{font-size:10px;color:var(--dim);font-family:var(--mono)}
.tabs{display:inline-flex;border:1px solid var(--line);border-radius:2px;overflow:hidden;background:var(--bg2)}
.tabs button{background:none;border:0;color:var(--muted);font-family:var(--mono);font-size:11px;padding:6px 11px;cursor:pointer;transition:.15s}
.tabs button+button{border-left:1px solid var(--line)}
.tabs button:hover{color:var(--ink)}
.tabs button.active{background:var(--gold);color:#12151a;font-weight:700}
body.light .tabs button.active{color:#fff}
.chart-tools{display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding:10px 16px;border-bottom:1px solid var(--line);background:var(--bg2)}
.chip{background:var(--panel);border:1px solid var(--line);color:var(--muted);font-family:var(--mono);font-size:10px;padding:4px 9px;cursor:pointer;border-radius:2px;transition:.15s}
.chip:hover{border-color:var(--gold-dim);color:var(--ink)}
.chip.active{border-color:var(--gold);color:var(--gold);background:rgba(227,180,92,.08)}
.chart-box{position:relative;height:430px;padding:8px 8px 0}
canvas{display:block;width:100%;height:100%;cursor:crosshair}
.chart-foot{display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;padding:9px 16px;border-top:1px solid var(--line);font-family:var(--mono);font-size:10px;color:var(--dim)}
section{margin-top:22px}
.sec-t{font-family:var(--serif);font-size:18px;font-weight:700;margin:0 0 4px;letter-spacing:.03em}
.sec-s{color:var(--muted);font-size:11px;margin:0 0 12px}
.two{display:grid;grid-template-columns:1fr 1fr;gap:18px}
table{width:100%;border-collapse:collapse;font-family:var(--mono);font-size:11px;font-variant-numeric:tabular-nums}
th,td{padding:8px 10px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}
th:first-child,td:first-child{text-align:left}
th{color:var(--muted);font-weight:500;background:var(--bg2);position:sticky;top:0;z-index:1;font-size:10px;letter-spacing:.04em}
th.sortable{cursor:pointer}th.sortable:hover{color:var(--gold)}
tbody tr:hover{background:rgba(227,180,92,.05)}
.bar-wrap{display:inline-block;width:54px;height:6px;background:var(--bg2);vertical-align:middle;margin-left:8px;border-radius:1px}
.bar{height:100%;background:var(--up);border-radius:1px}
.tools{display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding:12px 16px;border-bottom:1px solid var(--line);background:var(--bg2)}
input,select{background:var(--bg);border:1px solid var(--line);color:var(--ink);font-family:var(--mono);font-size:11px;padding:6px 8px;border-radius:2px;outline:none}
input:focus,select:focus{border-color:var(--gold)}
.pager{display:flex;justify-content:space-between;align-items:center;padding:10px 16px;font-family:var(--mono);font-size:10px;color:var(--dim)}
.pager button{background:var(--bg2);border:1px solid var(--line);color:var(--ink);font-family:var(--mono);font-size:10px;padding:4px 9px;cursor:pointer;border-radius:2px}
.pager button:hover{border-color:var(--gold)}
.kv{display:grid;grid-template-columns:160px 1fr;gap:0;border-top:1px solid var(--line)}
.kv dt,.kv dd{margin:0;padding:9px 12px;border-bottom:1px solid var(--line);font-size:11px}
.kv dt{color:var(--muted);background:var(--bg2);font-family:var(--mono);font-size:10px}
.kv dd{color:var(--ink)}
ul.notes{margin:8px 0 0;padding-left:18px;color:var(--muted);font-size:11px}
ul.notes li{margin:6px 0}
footer{margin-top:30px;border-top:1px solid var(--line);padding-top:14px;color:var(--dim);font-family:var(--mono);font-size:10px;display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px}

/* ===== 独立可开关「交易明细窗口」 ===== */
.win-mask{position:fixed;inset:0;background:var(--backdrop);backdrop-filter:blur(4px);z-index:90;display:none}
.win-mask.open{display:block;animation:fade .18s ease}
@keyframes fade{from{opacity:0}to{opacity:1}}
.trade-win{position:fixed;left:50%;top:50%;transform:translate(-50%,-50%);width:min(1380px,96vw);height:min(86vh,880px);
  background:var(--panel);border:1px solid var(--gold-dim);box-shadow:var(--shadow);border-radius:4px;z-index:100;
  display:none;flex-direction:column;overflow:hidden}
.trade-win.open{display:flex;animation:pop .2s ease}
@keyframes pop{from{opacity:0;transform:translate(-50%,-48%) scale(.985)}to{opacity:1;transform:translate(-50%,-50%) scale(1)}}
.win-h{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:13px 18px;border-bottom:1px solid var(--line);background:var(--bg2)}
.win-title{display:flex;align-items:baseline;gap:11px;flex-wrap:wrap}
.win-title h2{font-family:var(--serif);font-size:17px;margin:0;font-weight:700}
.win-title .hint{font-family:var(--mono);font-size:10px;color:var(--dim)}
.win-x{background:none;border:1px solid var(--line);color:var(--muted);width:28px;height:28px;border-radius:2px;cursor:pointer;font-size:15px;line-height:1}
.win-x:hover{color:var(--gold);border-color:var(--gold)}
.win-bar{display:flex;align-items:center;flex-wrap:wrap;gap:10px;padding:10px 18px;border-bottom:1px solid var(--line);background:var(--panel2)}
.win-bar label{font-family:var(--mono);font-size:10px;color:var(--muted);letter-spacing:.08em}
.win-bar select{min-width:150px}
.win-bar .nav-btn{background:var(--bg2);border:1px solid var(--line);color:var(--ink);font-family:var(--mono);font-size:11px;padding:6px 11px;cursor:pointer;border-radius:2px}
.win-bar .nav-btn:hover{border-color:var(--gold);color:var(--gold)}
.win-bar .nav-btn:disabled{opacity:.35;cursor:not-allowed}
.win-bar .sep{width:1px;height:20px;background:var(--line);margin:0 4px}
.win-meta{margin-left:auto;font-family:var(--mono);font-size:10px;color:var(--muted);display:flex;gap:14px;flex-wrap:wrap}
.win-meta b{color:var(--ink);font-weight:600}
.win-body{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:1px;background:var(--line);flex:1;min-height:0}
.col{background:var(--panel2);display:flex;flex-direction:column;min-height:0}
.col-h{padding:11px 15px;border-bottom:1px solid var(--line);display:flex;align-items:center;justify-content:space-between;font-family:var(--mono);font-size:11px;letter-spacing:.1em;font-weight:700}
.col-h .cnt{font-size:10px;color:var(--dim);font-weight:400}
.col.buy .col-h{border-top:2px solid var(--up);color:var(--up)}
.col.hold .col-h{border-top:2px solid var(--gold);color:var(--gold)}
.col.sell .col-h{border-top:2px solid var(--down);color:var(--down)}
.col-body{padding:12px;overflow:auto;flex:1}
.tcard{background:var(--panel);border:1px solid var(--line);border-left:3px solid var(--line);border-radius:2px;padding:11px 12px;margin-bottom:10px}
.col.buy .tcard{border-left-color:var(--up)}.col.hold .tcard{border-left-color:var(--gold)}.col.sell .tcard{border-left-color:var(--down)}
.tcard .sym{font-family:var(--mono);font-size:12px;font-weight:700;letter-spacing:-.01em;display:flex;flex-wrap:wrap;align-items:baseline;gap:6px}
.tcard .sym .code{color:var(--ink)}
.tcard .sym .nm{color:var(--gold);font-family:var(--sans);font-weight:600}
.tcard .sym .lb{font-family:var(--mono);font-size:10px;padding:1px 5px;border:1px solid var(--gold-dim);color:var(--gold);border-radius:2px;font-weight:500}
.tcard .sym .sc{font-family:var(--mono);font-size:10px;color:var(--muted);font-weight:400;margin-left:auto}
.tcard .grid2{display:grid;grid-template-columns:1fr 1fr;gap:4px 10px;margin-top:9px;font-family:var(--mono);font-size:10px;color:var(--muted)}
.tcard .grid2 b{color:var(--ink);font-weight:600}
.tcard .note{margin-top:8px;padding-top:6px;border-top:1px dashed var(--line);font-size:10px;color:var(--dim);line-height:1.5}
.col-empty{color:var(--dim);font-family:var(--mono);font-size:11px;text-align:center;padding:30px 10px;border:1px dashed var(--line);border-radius:2px}
.win-foot{padding:8px 18px;border-top:1px solid var(--line);font-family:var(--mono);font-size:10px;color:var(--dim);display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px}
@media(max-width:900px){.win-body{grid-template-columns:1fr;overflow:auto}.col-body{overflow:visible}}
@media(max-width:1080px){.two{grid-template-columns:1fr}.chart-box{height:360px}}
</style>
</head>
<body>
<div class="wrap">
<header>
  <div>
    <div class="eyebrow">交易策略.txt · REVISED · EVENT-DRIVEN BACKTEST · 2022—2026</div>
    <h1>温度择时 + 一字/T字板 <em>·</em> 修订版模拟实盘回测</h1>
    <div class="sub">初始资金 100,000 元 · 单票 20% 净值 · 最多持仓 3 只 · 单边 0.01% · 强制 T+1 · k=1 涨停按 high/c0−1&gt;0.098 判定，开板打板价 c0×1.095</div>
  </div>
  <div class="hdr-actions">
    <span class="badge ok" id="engineBadge"></span>
    <button class="btn" id="themeBtn" title="切换亮暗模式">☀ 亮色模式</button>
    <button class="btn primary" id="openWinBtn">▤ 打开交易明细窗口</button>
  </div>
</header>

<div class="warnbar">
  <div class="tag">⚠ 重要假设与风险</div>
  <p id="warnText"></p>
</div>

<div class="kpis" id="kpis"></div>

<div class="card">
  <div class="card-h">
    <h2>净值曲线</h2>
    <div class="tabs" id="metricTabs">
      <button data-m="ret_pct" class="active">收益率 %</button>
      <button data-m="ret_amt">收益金额 元</button>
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
    <span>悬浮逐日查看；点击曲线可打开「交易明细窗口」并定位该日；拖拽框选放大；← → 逐日移动</span>
    <span id="chartFootRight"></span>
  </div>
</div>

<section>
  <h2 class="sec-t">分年度表现</h2>
  <p class="sec-s">年度复合收益率 = 当年逐日净值连乘 − 1；模型复利数值，不代表可实现收益。</p>
  <div class="card"><table id="yearTable">
    <thead><tr><th>年份</th><th>交易日</th><th>成交笔数</th><th>年度收益率</th><th>年末权益（元）</th><th>年内最大回撤</th></tr></thead>
    <tbody></tbody>
  </table></div>
</section>

<section>
  <h2 class="sec-t">成交记录表</h2>
  <p class="sec-s">共 <span id="tradeCount"></span> 笔已平仓交易；「买价」为 k=1 实际成交价（其余按开盘价、开板打板按 c0×1.095），「c0」为 k=0 涨停收盘价/止损基准。</p>
  <div class="card">
    <div class="tools">
      <input id="q" placeholder="搜索代码 / 简称 / 日期 / 原因" style="width:220px">
      <select id="fy"><option value="">全部年份</option></select>
      <select id="fr"><option value="">全部结果</option><option value="win">盈利</option><option value="loss">亏损</option></select>
      <select id="fp"><option value="">全部形态</option><option value="一字板">一字板</option><option value="T字板">T字板</option><option value="MA5赎回">MA5赎回</option></select>
      <span style="margin-left:auto;font-family:var(--mono);font-size:10px;color:var(--dim)">点击表头排序</span>
    </div>
    <table id="tradeTable">
      <thead><tr>
        <th class="sortable" data-k="buy_date">买入日</th><th class="sortable" data-k="sell_date">卖出日</th>
        <th class="sortable" data-k="symbol">代码</th><th class="sortable" data-k="name">简称</th>
        <th class="sortable" data-k="lb">连板</th><th class="sortable" data-k="pattern">形态</th>
        <th class="sortable" data-k="shares">股数</th><th class="sortable" data-k="buy_price">买价</th>
        <th class="sortable" data-k="sell_price">卖价</th><th class="sortable" data-k="c0">c0</th>
        <th class="sortable" data-k="realized">实现收益(元)</th><th class="sortable" data-k="ret_pct">收益率%</th>
        <th class="sortable" data-k="hold_bars">持有K数</th><th>卖出原因</th>
      </tr></thead>
      <tbody></tbody>
    </table>
    <div class="pager"><span id="pageInfo"></span><span><button id="prev">上一页</button> <button id="next">下一页</button></span></div>
  </div>
</section>

<section class="two">
  <div class="card">
    <div class="card-h"><h2>策略与参数摘要</h2></div>
    <dl class="kv" id="params"></dl>
  </div>
  <div class="card">
    <div class="card-h"><h2>引擎校验、假设与局限性</h2></div>
    <div style="padding:14px 16px"><ul class="notes" id="notes"></ul></div>
  </div>
</section>

<footer><span id="footL"></span><span id="footR"></span></footer>
</div>

<!-- ============ 独立可开关「交易明细窗口」 ============ -->
<div class="win-mask" id="winMask"></div>
<div class="trade-win" id="tradeWin" role="dialog" aria-modal="true" aria-label="交易明细窗口">
  <div class="win-h">
    <div class="win-title"><h2>交易明细窗口</h2><span class="hint">左：买入 · 中：持有 · 右：卖出</span></div>
    <button class="win-x" id="closeWinBtn" title="关闭 (Esc)">✕</button>
  </div>
  <div class="win-bar">
    <label for="snapDate">选择日期</label>
    <select id="snapDate"></select>
    <button class="nav-btn" id="prevDay">◀ 上一日</button>
    <button class="nav-btn" id="nextDay">下一日 ▶</button>
    <div class="sep"></div>
    <button class="nav-btn" id="todayBtn">最新一日</button>
    <div class="win-meta" id="winMeta"></div>
  </div>
  <div class="win-body">
    <div class="col buy"><div class="col-h"><span>买入 · BUY</span><span class="cnt" id="cntBuy">0</span></div><div class="col-body" id="colBuy"></div></div>
    <div class="col hold"><div class="col-h"><span>持有 · HOLD</span><span class="cnt" id="cntHold">0</span></div><div class="col-body" id="colHold"></div></div>
    <div class="col sell"><div class="col-h"><span>卖出 · SELL</span><span class="cnt" id="cntSell">0</span></div><div class="col-body" id="colSell"></div></div>
  </div>
  <div class="win-foot"><span id="winFootL"></span><span id="winFootR"></span></div>
</div>

<script id="PAYLOAD" type="application/json">__PAYLOAD__</script>
<script>
(function(){
"use strict";
var D=JSON.parse(document.getElementById("PAYLOAD").textContent);
var R=D.result, C=D.check;
var days=R.daily, trades=R.trades, orders=R.orders, P=R.params, S=R.summary;
var INIT=S.init;
var fmt=function(x,n){n=(n===undefined)?2:n;return (x<0?"-":"")+Math.abs(x).toLocaleString("zh-CN",{minimumFractionDigits:n,maximumFractionDigits:n});};
var fmtPct=function(x){return (x>=0?"+":"")+fmt(x,2)+"%";};
var fmtMoney=function(x){return (x>=0?"+":"")+fmt(x,2);};
var esc=function(s){return String(s==null?"":s).replace(/[&<>"']/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];});};
var cls=function(x){return x>0?"up":(x<0?"down":"");};
var ordByDay={}, trByDay={};
orders.forEach(function(o){(ordByDay[o.date]=ordByDay[o.date]||[]).push(o);});
trades.forEach(function(t){(trByDay[t.sell_date]=trByDay[t.sell_date]||[]).push(t);});

document.getElementById("engineBadge").innerHTML='<span class="dot"></span>'+esc(P.engine);
document.getElementById("warnText").textContent=
  "本回测按最终修订 C2 口径逐条实现，期末 "+fmt(S.final,0)+" 元（"+fmtPct(S.ret_pct)+"）系「k=1 一字封死不可买、开板打板按 c0×1.095、其余按开盘价、止损/MA5 限价理想成交、每日净值 20% 单票复投」下的模型结果。"+
  "未扣封单排队逆向选择、集合竞价量、冲击成本、涨跌停卖不出/停牌/退市/幸存者偏差，不承诺年化复利，不构成投资建议。";
document.getElementById("footL").textContent="数据源：data/daily_bw.parquet（后复权日线）+ market_bits.npz（R12 7条件）+ mainline.parquet（温度）+ stocks.parquet（简称）";
document.getElementById("footR").textContent="区间 "+P.period[0]+" ~ "+P.period[1]+" · "+days.length+" 交易日 · "+trades.length+" 笔";

var kpi=[
  ["初始资金",fmt(INIT,0)+" 元","策略文件指定 10 万元；无杠杆"],
  ["期末权益",fmt(S.final,0)+" 元","理想化限价成交模型值","gold"],
  ["累计收益金额",fmtMoney(S.ret_amt)+" 元","相对初始 "+fmt(INIT,0)+" 元",cls(S.ret_amt)],
  ["累计收益率",fmtPct(S.ret_pct),"起点 0.00%",cls(S.ret_pct)],
  ["最大回撤",fmtPct(S.max_dd_pct),"逐日权益峰谷","down"],
  ["成交笔数 / 胜率",S.n_trades.toLocaleString("zh-CN"),"胜率 "+fmt(S.win_rate,2)+"%"],
  ["单笔平均收益",fmtMoney(S.avg_trade)+" 元","平均收益率 "+fmtPct(S.avg_ret_pct)],
  ["买价相对 c0",fmtPct(S.avg_buy_vs_c0_pct),"k=1 成交价相对 k=0 涨停收盘价均值"],
];
document.getElementById("kpis").innerHTML=kpi.map(function(k){
  return '<div class="kpi"><div class="k">'+esc(k[0])+'</div><div class="v '+(k[3]||"")+'">'+esc(k[1])+'</div><div class="s">'+esc(k[2])+'</div></div>';
}).join("");

var years=Object.keys(S.by_year).sort();
document.querySelector("#yearTable tbody").innerHTML=years.map(function(y){
  var ds=days.filter(function(d){return d.day.slice(0,4)===y;});
  var ts=trades.filter(function(t){return t.sell_date.slice(0,4)===y;});
  var e0=ds[0].equity-ds[0].ret_amt, peak=e0, mdd=0;
  ds.forEach(function(d){peak=Math.max(peak,d.equity);mdd=Math.min(mdd,d.equity/peak-1);});
  return '<tr><td>'+y+'</td><td>'+ds.length+'</td><td>'+ts.length+'</td><td class="'+cls(S.by_year[y])+'">'+fmtPct(S.by_year[y])+
    '<span class="bar-wrap"><span class="bar" style="width:'+Math.min(100,Math.max(4,S.by_year[y]/16))+'%"></span></span></td><td>'+fmt(ds[ds.length-1].equity,0)+'</td><td class="down">'+fmtPct(mdd*100)+'</td></tr>';
}).join("");

var nb=P.no_buy_stats||{};
var pk=[
  ["回测引擎",P.engine],
  ["回测区间",P.period[0]+" ~ "+P.period[1]+"（"+days.length+" 个交易日，温度数据起点 2022-08-26）"],
  ["资金与成本","初始 "+fmt(INIT,0)+" 元；"+P.cost_one_side_pct+"% 单边（往返 "+P.cost_roundtrip_pct+"%）；单票 "+P.pos_weight_pct+"% 净值；最多 "+P.max_pos+" 只；无杠杆"],
  ["R12 择股域",P.r12_conditions.join(" + ")],
  ["形态与择股排序",P.pattern_filter+"；"+P.ranking],
  ["温度择时",P.timing],
  ["k=1 买入",P.buy],
  ["止损 / 卖出",P.stop],
  ["止盈与赎回",P.take_profit],
  ["未买入统计","k=1 一字封死 "+nb.sealed+" 次；开板打板成交 "+nb.open_at_lim+" 次；无候选 "+nb.no_candidate+" 次；资金上限 "+nb.cap+" 次；择时不许 "+nb.timing+" 次"],
  ["模型假设",P.assumptions.join("；")],
];
document.getElementById("params").innerHTML=pk.map(function(k){return '<dt>'+esc(k[0])+'</dt><dd>'+esc(k[1])+'</dd>';}).join("");

var vtb=C.vectorbt_metrics||{}, vo=C.vectorbt_orders_check||{}, rq=C.rqalpha||{};
var notes=[
  "<b>引擎校验（VectorBT 主核对）</b>：from_holding 复算期末 "+fmt(vtb.final_value||0,2)+" 元、最大回撤 "+fmt(vtb.max_drawdown_pct||0,2)+"%、Sharpe "+fmt(vtb.sharpe_ratio||0,3)+"、Sortino "+fmt(vtb.sortino_ratio||0,3)+"、Calmar "+fmt(vtb.calmar_ratio||0,3)+"、日胜率 "+fmt(vtb.win_rate_pct||0,2)+"%，与自建引擎逐日净值一致。",
  "<b>引擎校验（VectorBT 逐笔）</b>：from_orders 按 "+vo.n_orders_accepted+" 笔订单的无现金约束简化现金池复算 "+fmt(vo.final_value||0,2)+" 元（"+fmtPct(vo.total_return_pct||0)+"），因不受账户可用资金/持仓约束，仅用于订单序列核对，不作为净值口径。",
  "<b>引擎校验（Rqalpha）</b>：Rqalpha 6.5.1 current_bar 限价撮合按当日收盘价成交（不支持日内触及 +9.5% 挂单价即成交），期末 "+fmt(rq.final_equity||0,2)+" 元、"+rq.n_orders_sent+" 笔指令、与自建净值相关 "+fmt(rq.corr_vs_self||0,3)+"；仅作账户/T+1 与撮合约束参照，不作主口径。",
  "<b>修订口径</b>：择时 40-80 滞后1日改为 0-80 可买；C2 按用户最终口径：k=1 涨停 high/c0−1>0.098，一字封死不可买，开板打板按 c0×1.095、其余按开盘价买入；止损1加「后二十日内」窗口；新增一字跌停顺延成交；补仓严格按昨日「后」判定；优先条件改为 20日涨幅<40%、close/MA5−1<8%、振幅<12%。",
  "<b>口径敏感性（重要）</b>：k=1 买价假设对结果具决定性影响——本版 C2 最终口径期末 "+fmt(S.final,0)+" 元（"+fmtPct(S.ret_pct)+"）；同一择股排序下若非一字板一律按 c0×1.095 挂单则为 65,238.85 元（−34.76%）；若沿用旧优先条件（1板优先、振幅5~8%）则为 70,109.25 元（−29.89%）；若按 c0×0.95 则为 11,782.45 元（−88.22%）；v1「仅当触及 +9.5% 后按 c0 成交」为 904,807,075.28 元（+904,707.08%）。五者共用同一套 R12 锚点与温度数据，收益差异完全由执行价假设驱动。",
  "<b>复利与资金容量</b>：单票固定 20% 净值、每日净值全额复投，末期单笔金额远超个股 ADV20；未计冲击成本。",
  "<b>未建模项</b>：封单排队与逆向选择、集合竞价量、冲击成本、停牌/退市、幸存者偏差、20cm/30cm 分板制度细节、温度数据 2022-08-26 前缺失。不承诺年化复利，不构成投资建议。",
];
document.getElementById("notes").innerHTML=notes.map(function(x){return '<li>'+x+'</li>';}).join("");

// ============ 主题切换 ============
function cssVar(n){return getComputedStyle(document.body).getPropertyValue(n).trim();}
var themeBtn=document.getElementById("themeBtn");
themeBtn.onclick=function(){
  var light=document.body.classList.toggle("light");
  themeBtn.textContent=light?"☾ 暗色模式":"☀ 亮色模式";
  draw();
};

// ============ 主图 ============
var canvas=document.getElementById("chart"),ctx=canvas.getContext("2d");
var state={metric:"ret_pct",scale:"log",lo:0,hi:days.length-1,hover:null,drag:null};
var W=0,H=0,pad={l:74,r:18,t:18,b:30};
document.getElementById("yearChips").innerHTML=["全部"].concat(years).map(function(y,i){
  return '<button class="chip'+(i===0?" active":"")+'" data-y="'+y+'">'+y+'</button>';
}).join("");
document.getElementById("yearChips").addEventListener("click",function(e){
  var b=e.target.closest("button");if(!b)return;var y=b.dataset.y;
  if(y==="全部"){state.lo=0;state.hi=days.length-1;}
  else{var ids=[];days.forEach(function(d,i){if(d.day.slice(0,4)===y)ids.push(i);});state.lo=ids[0];state.hi=ids[ids.length-1];}
  document.querySelectorAll("#yearChips .chip").forEach(function(x){x.classList.toggle("active",x===b);});draw();
});
document.getElementById("resetZoom").onclick=function(){state.lo=0;state.hi=days.length-1;
  document.querySelectorAll("#yearChips .chip").forEach(function(x,i){x.classList.toggle("active",i===0);});draw();};
document.getElementById("metricTabs").addEventListener("click",function(e){
  var b=e.target.closest("button");if(!b)return;state.metric=b.dataset.m;
  document.querySelectorAll("#metricTabs button").forEach(function(x){x.classList.toggle("active",x===b);});draw();
});
document.getElementById("scaleTabs").addEventListener("click",function(e){
  var b=e.target.closest("button");if(!b)return;state.scale=b.dataset.s;
  document.querySelectorAll("#scaleTabs button").forEach(function(x){x.classList.toggle("active",x===b);});draw();
});
function val(d){return state.metric==="ret_pct"?d.ret_pct:d.ret_amt;}
// 纵轴范围取当前可见区间的真实最小/最大值（含 0），而非仅取首尾两点，另留 4% 上下余量
var B={lo:0,hi:1};
function calcBounds(){
  var mn=0,mx=0;
  for(var i=state.lo;i<=state.hi;i++){var v=val(days[i]);if(v<mn)mn=v;if(v>mx)mx=v;}
  var padV=(mx-mn)*0.04;
  B.lo=mn-padV;B.hi=mx+padV;
  if(B.lo<0&&INIT+B.lo<=1)B.lo=Math.max(mn,1-INIT);
}
function yOf(v){
  if(state.scale==="log"){
    var a=Math.log10(Math.max(INIT+B.lo,1)),b=Math.log10(Math.max(INIT+B.hi,INIT+1));
    return H-pad.b-(Math.log10(Math.max(INIT+v,1))-a)/Math.max(1e-9,b-a)*(H-pad.t-pad.b);
  }
  return H-pad.b-((v-B.lo)/Math.max(1e-6,B.hi-B.lo))*(H-pad.t-pad.b);
}
function xOf(i){return pad.l+(i-state.lo)/Math.max(1,state.hi-state.lo)*(W-pad.l-pad.r);}
function idxOf(x){return Math.max(state.lo,Math.min(state.hi,Math.round(state.lo+(x-pad.l)/(W-pad.l-pad.r)*(state.hi-state.lo))));}
function yLabel(t){
  var v;
  if(state.scale==="log"){
    var a=Math.log10(Math.max(INIT+B.lo,1)),b=Math.log10(Math.max(INIT+B.hi,INIT+1));
    v=Math.pow(10,a+t*(b-a))-INIT;
  }else v=B.lo+t*(B.hi-B.lo);
  var s=v>=0?"+":"-",a0=Math.abs(v),txt;
  if(a0>=1e8)txt=(a0/1e8).toFixed(1)+"亿";
  else if(a0>=1e4)txt=(a0/1e4).toFixed(0)+"万";
  else txt=fmt(a0,0);
  return s+txt+(state.metric==="ret_pct"?"%":"");
}
function resize(){
  var r=canvas.parentElement.getBoundingClientRect();
  W=Math.max(320,Math.floor(r.width-16));H=Math.max(260,Math.floor(r.height-8));
  var dpr=window.devicePixelRatio||1;canvas.width=W*dpr;canvas.height=H*dpr;
  canvas.style.width=W+"px";canvas.style.height=H+"px";ctx.setTransform(dpr,0,0,dpr,0,0);draw();
}
function draw(){
  calcBounds();
  ctx.clearRect(0,0,W,H);
  var up=cssVar("--up"),gold=cssVar("--gold"),txt=cssVar("--muted"),bg=cssVar("--panel");
  ctx.font='10px Consolas,monospace';ctx.textBaseline='middle';
  for(var g=0;g<=5;g++){
    var t=g/5,yy=H-pad.b-t*(H-pad.t-pad.b);
    ctx.strokeStyle=cssVar("--grid");ctx.lineWidth=1;
    ctx.beginPath();ctx.moveTo(pad.l,yy);ctx.lineTo(W-pad.r,yy);ctx.stroke();
    ctx.fillStyle=txt;ctx.textAlign="right";ctx.fillText(yLabel(t),pad.l-8,yy);
  }
  var lastY="";ctx.textAlign="center";ctx.textBaseline="top";
  for(var i=state.lo;i<=state.hi;i++){
    var y=days[i].day.slice(0,4);
    if(y!==lastY&&(i===state.lo||days[i-1].day.slice(0,4)!==y)){
      lastY=y;var xx=xOf(i);ctx.strokeStyle=cssVar("--vgrid");
      ctx.beginPath();ctx.moveTo(xx,pad.t);ctx.lineTo(xx,H-pad.b);ctx.stroke();
      ctx.fillStyle=txt;ctx.fillText(y,xx,H-pad.b+9);
    }
  }
  var baseY=yOf(0),grad=ctx.createLinearGradient(0,pad.t,0,H-pad.b);
  grad.addColorStop(0,document.body.classList.contains("light")?"rgba(214,58,48,.19)":"rgba(240,90,79,.34)");
  grad.addColorStop(1,document.body.classList.contains("light")?"rgba(214,58,48,.01)":"rgba(240,90,79,.015)");
  ctx.beginPath();ctx.moveTo(xOf(state.lo),baseY);
  for(var i=state.lo;i<=state.hi;i++)ctx.lineTo(xOf(i),yOf(val(days[i])));
  ctx.lineTo(xOf(state.hi),baseY);ctx.closePath();ctx.fillStyle=grad;ctx.fill();
  ctx.beginPath();
  for(var i=state.lo;i<=state.hi;i++){var xx=xOf(i),yy=yOf(val(days[i]));i===state.lo?ctx.moveTo(xx,yy):ctx.lineTo(xx,yy);}
  ctx.strokeStyle=up;ctx.lineWidth=1.7;ctx.stroke();
  ctx.strokeStyle=gold;ctx.globalAlpha=.5;ctx.setLineDash([4,4]);ctx.lineWidth=1;
  ctx.beginPath();ctx.moveTo(pad.l,baseY);ctx.lineTo(W-pad.r,baseY);ctx.stroke();ctx.setLineDash([]);ctx.globalAlpha=1;
  if(state.drag){var a=Math.min(state.drag.x0,state.drag.x1),b=Math.max(state.drag.x0,state.drag.x1);
    ctx.fillStyle="rgba(227,180,92,.13)";ctx.fillRect(a,pad.t,b-a,H-pad.t-pad.b);}
  if(state.hover!=null&&state.hover>=state.lo&&state.hover<=state.hi){
    var xx=xOf(state.hover),yy=yOf(val(days[state.hover]));
    ctx.strokeStyle=gold;ctx.globalAlpha=.7;ctx.lineWidth=1;
    ctx.beginPath();ctx.moveTo(xx,pad.t);ctx.lineTo(xx,H-pad.b);ctx.stroke();ctx.globalAlpha=1;
    ctx.beginPath();ctx.arc(xx,yy,4.5,0,Math.PI*2);ctx.fillStyle=gold;ctx.fill();
    ctx.strokeStyle=bg;ctx.lineWidth=2;ctx.stroke();
  }
  document.getElementById("chartFootRight").textContent=
    (state.metric==="ret_pct"?"收益率":"收益金额")+" · "+(state.scale==="log"?"对数纵轴（起点 0）":"线性纵轴")+" · "+
    days[state.lo].day+" ~ "+days[state.hi].day+
    (state.hover!=null?" · 悬浮 "+days[state.hover].day+" 权益 "+fmt(days[state.hover].equity,0)+" 元":"");
}
function localX(e){var r=canvas.getBoundingClientRect();return e.clientX-r.left;}
canvas.addEventListener("mousemove",function(e){var x=localX(e);
  if(state.drag){state.drag.x1=x;draw();return;}
  state.hover=(x<pad.l-10||x>W-pad.r+10)?null:idxOf(x);draw();});
canvas.addEventListener("mouseleave",function(){state.hover=null;state.drag=null;draw();});
canvas.addEventListener("mousedown",function(e){state.drag={x0:localX(e),x1:localX(e)};});
window.addEventListener("mouseup",function(){
  if(!state.drag)return;
  var a=Math.min(state.drag.x0,state.drag.x1),b=Math.max(state.drag.x0,state.drag.x1);state.drag=null;
  if(b-a>24){var i0=idxOf(a),i1=idxOf(b);if(i1>i0){state.lo=i0;state.hi=i1;
    document.querySelectorAll("#yearChips .chip").forEach(function(x){x.classList.remove("active");});}}
  draw();
});
canvas.addEventListener("click",function(){
  if(state.drag)return;
  var i=state.hover==null?days.length-1:state.hover;
  openWin(i);
});
window.addEventListener("keydown",function(e){
  if(e.key==="Escape"&&document.getElementById("tradeWin").classList.contains("open")){closeWin();return;}
  if(e.key==="ArrowLeft"||e.key==="ArrowRight"){
    var cur=state.hover==null?days.length-1:state.hover;
    state.hover=Math.max(0,Math.min(days.length-1,cur+(e.key==="ArrowRight"?1:-1)));
    if(state.hover<state.lo)state.lo=state.hover;if(state.hover>state.hi)state.hi=state.hover;draw();e.preventDefault();
  }
});
window.addEventListener("resize",resize);

// ============ 独立交易明细窗口 ============
var win=document.getElementById("tradeWin"), mask=document.getElementById("winMask");
var sel=document.getElementById("snapDate");
sel.innerHTML=days.map(function(d,i){return '<option value="'+i+'">'+d.day+'</option>';}).join("");
var winIdx=days.length-1;
function openWin(i){
  winIdx=(i==null)?days.length-1:Math.max(0,Math.min(days.length-1,i));
  sel.value=String(winIdx);
  win.classList.add("open");mask.classList.add("open");
  renderWin();
}
function closeWin(){win.classList.remove("open");mask.classList.remove("open");}
document.getElementById("openWinBtn").onclick=function(){openWin(state.hover==null?winIdx:state.hover);};
document.getElementById("closeWinBtn").onclick=closeWin;
mask.onclick=closeWin;
sel.onchange=function(){winIdx=Number(sel.value);renderWin();};
document.getElementById("prevDay").onclick=function(){if(winIdx>0){winIdx--;sel.value=String(winIdx);renderWin();}};
document.getElementById("nextDay").onclick=function(){if(winIdx<days.length-1){winIdx++;sel.value=String(winIdx);renderWin();}};
document.getElementById("todayBtn").onclick=function(){winIdx=days.length-1;sel.value=String(winIdx);renderWin();};

function symHtml(o){
  var code=esc(o.symbol||""),nm=esc(o.name||"—"),lb=(o.lb==null||isNaN(o.lb))?"—":(o.lb+"板");
  var sc=(o.score==null||isNaN(o.score)||!isFinite(o.score))?"—":fmt(o.score,2);
  return '<div class="sym"><span class="code">'+code+'</span><span class="nm">'+nm+
    '</span><span class="lb">'+esc(lb)+'</span><span class="sc">score '+esc(sc)+'</span></div>';
}
function cardHtml(o){return '<div class="tcard">'+symHtml(o)+o.body+'</div>';}
function renderWin(){
  var d=days[winIdx], prev=days[winIdx-1], prevPos={};
  if(prev)prev.positions.forEach(function(p){prevPos[p.symbol]=p;});
  document.getElementById("winMeta").innerHTML=
    "<span>当日权益 <b>"+fmt(d.equity,2)+" 元</b></span>"+
    "<span>累计收益率 <b class='"+cls(d.ret_pct)+"'>"+fmtPct(d.ret_pct)+"</b></span>"+
    "<span>温度 <b>"+fmt(d.temperature,0)+"</b></span>"+
    "<span>允许择股 <b>"+(d.allow?"是":"否")+"</b></span>"+
    "<span>第 <b>"+(winIdx+1)+"</b> / "+days.length+" 日</span>";
  var buyCards=[], holdCards=[], sellCards=[];
  // 卖出卡片（当日平仓）
  (trByDay[d.day]||[]).forEach(function(t){
    sellCards.push(cardHtml({symbol:t.symbol,name:t.name,lb:t.lb,score:t.score,
      body:'<div class="grid2"><span>卖出价 <b>'+fmt(t.sell_price,4)+'</b></span>'+
        '<span>股数 <b>'+t.shares.toLocaleString("zh-CN")+'</b></span>'+
        '<span>实现收益 <b class="'+cls(t.realized)+'">'+fmtMoney(t.realized)+' 元</b></span>'+
        '<span>收益率 <b class="'+cls(t.ret_pct)+'">'+fmtPct(t.ret_pct)+'</b></span>'+
        '</div><div class="note">'+esc(t.reason)+'；买价 '+fmt(t.buy_price,4)+'；c0 '+fmt(t.c0,4)+'；持有 '+t.hold_bars+' K'+
        (t.note?'；'+esc(t.note):'')+'</div>'}));
  });
  var bought={};
  (ordByDay[d.day]||[]).filter(function(o){return o.side==="BUY";}).forEach(function(o){
    var p=d.positions.find(function(x){return x.symbol===o.symbol;});
    bought[o.symbol]=true;
    var fill=(o.fill_price!=null)?o.fill_price:(p?p.buy_price:o.price);
    var name=o.name||(p?p.name:""),lb=o.lb!=null?o.lb:(p?p.lb:null),sc=o.score!=null?o.score:(p?p.score:null);
    var pnl=p?(p.close-fill)*p.shares - p.shares*fill*P.cost_one_side_pct/100:0;
    var ret=p?(p.close/fill-1)*100-P.cost_one_side_pct:0;
    buyCards.push(cardHtml({symbol:o.symbol,name:name,lb:lb,score:sc,
      body:'<div class="grid2"><span>挂单价 <b>'+fmt(o.price,4)+'</b></span>'+
        '<span>成交价 <b>'+fmt(fill,4)+'</b></span>'+
        '<span>股数 <b>'+o.shares.toLocaleString("zh-CN")+'</b></span>'+
        '<span>当日盈亏 <b class="'+cls(pnl)+'">'+fmtMoney(pnl)+' 元</b></span>'+
        '</div><div class="note">'+(o.pattern?'形态 '+esc(o.pattern)+'；':'')+'当日含买入费用；'+esc(o.reason||"")+'</div>'}));
  });
  // 收盘持仓（排除当日新建仓）
  d.positions.forEach(function(p){
    if(bought[p.symbol])return;
    var q=prevPos[p.symbol],base=q?q.close:p.buy_price;
    var pnl=(p.close-base)*p.shares,ret=(p.close/base-1)*100;
    holdCards.push(cardHtml({symbol:p.symbol,name:p.name,lb:p.lb,score:p.score,
      body:'<div class="grid2"><span>收盘价 <b>'+fmt(p.close,4)+'</b></span>'+
        '<span>股数 <b>'+p.shares.toLocaleString("zh-CN")+'</b></span>'+
        '<span>当日盈亏 <b class="'+cls(pnl)+'">'+fmtMoney(pnl)+' 元</b></span>'+
        '<span>当日收益率 <b class="'+cls(ret)+'">'+fmtPct(ret)+'</b></span>'+
        '</div><div class="note">买入日 '+esc(p.buy_date||"")+'；成本 '+fmt(p.buy_price,4)+'；c0 '+fmt(p.c0,4)+'；形态 '+esc(p.pattern||"")+
        '；累计 '+fmtPct((p.close/p.buy_price-1)*100)+'</div>'}));
  });
  function fillCol(id,cntId,arr,empty){
    document.getElementById(cntId).textContent=arr.length;
    document.getElementById(id).innerHTML=arr.length?arr.join(""):'<div class="col-empty">'+empty+'</div>';
  }
  fillCol("colBuy","cntBuy",buyCards,"当日无买入");
  fillCol("colHold","cntHold",holdCards,"当日无隔夜持有");
  fillCol("colSell","cntSell",sellCards,"当日无卖出");
  document.getElementById("winFootL").textContent="卡片格式：股票代码 股票简称 连板数 score值；简称取自 data/stocks.parquet 最新快照，未回溯历史时点简称";
  document.getElementById("winFootR").textContent=d.day+" · 买 "+buyCards.length+" / 持 "+holdCards.length+" / 卖 "+sellCards.length;
}

// ============ 成交记录表 ============
var sortK="buy_date",sortDir=1,page=0,PER=40;
var fy=document.getElementById("fy");years.forEach(function(y){var o=document.createElement("option");o.value=y;o.textContent=y;fy.appendChild(o);});
function filtered(){
  var q=document.getElementById("q").value.trim().toLowerCase(),y=fy.value,r=document.getElementById("fr").value,pt=document.getElementById("fp").value;
  return trades.filter(function(t){
    if(y&&t.sell_date.slice(0,4)!==y)return false;
    if(r==="win"&&t.realized<=0)return false;if(r==="loss"&&t.realized>=0)return false;
    if(pt&&t.pattern!==pt)return false;
    if(q&&String(t.symbol).toLowerCase().indexOf(q)<0&&String(t.name||"").toLowerCase().indexOf(q)<0&&
       t.buy_date.indexOf(q)<0&&t.sell_date.indexOf(q)<0&&String(t.reason).indexOf(q)<0)return false;
    return true;
  }).sort(function(a,b){var x=a[sortK],z=b[sortK];if(x==null)x=-1e18;if(z==null)z=-1e18;
    return (x<z?-1:(x>z?1:0))*sortDir;});
}
function renderTrades(){
  var arr=filtered(),maxP=Math.max(1,Math.ceil(arr.length/PER));if(page>=maxP)page=Math.max(0,maxP-1);
  document.querySelector("#tradeTable tbody").innerHTML=arr.slice(page*PER,(page+1)*PER).map(function(t){
    return '<tr><td>'+t.buy_date+'</td><td>'+t.sell_date+'</td><td>'+esc(t.symbol)+'</td><td>'+esc(t.name||"")+
      '</td><td>'+(t.lb==null?"—":t.lb)+'</td><td>'+esc(t.pattern)+'</td><td>'+t.shares.toLocaleString("zh-CN")+
      '</td><td>'+fmt(t.buy_price,4)+'</td><td>'+fmt(t.sell_price,4)+'</td><td>'+fmt(t.c0,4)+
      '</td><td class="'+cls(t.realized)+'">'+fmtMoney(t.realized)+'</td><td class="'+cls(t.ret_pct)+'">'+fmtPct(t.ret_pct)+
      '</td><td>'+t.hold_bars+'</td><td>'+esc(t.reason)+'</td></tr>';
  }).join("")||'<tr><td colspan="14" style="text-align:center;color:var(--dim)">无匹配记录</td></tr>';
  document.getElementById("tradeCount").textContent=trades.length.toLocaleString("zh-CN");
  document.getElementById("pageInfo").textContent="筛选 "+arr.length.toLocaleString("zh-CN")+" 笔 · 第 "+(page+1)+" / "+maxP+" 页";
}
document.querySelector("#tradeTable thead").addEventListener("click",function(e){
  var th=e.target.closest("th.sortable");if(!th)return;
  if(sortK===th.dataset.k)sortDir*=-1;else{sortK=th.dataset.k;sortDir=1;}page=0;renderTrades();
});
["q","fy","fr","fp"].forEach(function(id){document.getElementById(id).addEventListener("input",function(){page=0;renderTrades();});});
document.getElementById("prev").onclick=function(){if(page>0){page--;renderTrades();}};
document.getElementById("next").onclick=function(){page++;renderTrades();};
renderTrades();resize();
})();
</script>
</body>
</html>
"""

payload = {"result": RES, "check": CHK}
html = TMPL.replace("__PAYLOAD__", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
HTML.write_text(html, encoding="utf-8")
print(f"written {HTML} ({HTML.stat().st_size/1024/1024:.2f} MB)")
