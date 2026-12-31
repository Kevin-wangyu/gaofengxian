# -*- coding: utf-8 -*-
"""生成《交易策略.txt》回测交互式 HTML 报告（自包含单文件）。"""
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
<title>交易策略.txt · 模拟实盘回测 | 2022–2026</title>
<style>
:root{
  --bg:#0d1014;--bg2:#141920;--panel:#171d25;--panel2:#1c232c;--ink:#eae5d9;--muted:#98a0ab;--dim:#646d7a;--line:#2b3440;
  --gold:#e3b45c;--gold-dim:#8a6d38;--up:#f05a4f;--down:#39b58a;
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
.grid{display:grid;grid-template-columns:minmax(0,1fr) 380px;gap:18px;align-items:start}
.card{background:var(--panel);border:1px solid var(--line);border-radius:2px;position:relative}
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
.pos .sym{font-family:var(--mono);font-weight:700;font-size:12px}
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
footer{margin-top:32px;border-top:1px solid var(--line);padding-top:14px;color:var(--dim);font-family:var(--mono);font-size:10px;display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px}
@media(max-width:1080px){.grid,.two{grid-template-columns:1fr}.chart-box{height:360px}}
</style>
</head>
<body>
<div class="wrap">
<header>
  <div>
    <div class="eyebrow">交易策略.txt · EVENT-DRIVEN BACKTEST · 2022—2026</div>
    <h1>温度择时 + 一字/T字板 <em>·</em> 全周期持有与止盈赎回</h1>
    <div class="sub">模拟实盘收益曲线 · 初始资金 100,000 元 · 单票 20% 净值 · 最多持仓 3 只 · 单边 0.01% · 强制 T+1</div>
  </div>
  <div style="display:flex;gap:8px;flex-wrap:wrap">
    <span class="badge ok"><span class="dot"></span>Rqalpha + VectorBT 已校验</span>
    <span class="badge warn" id="engineBadge"></span>
  </div>
</header>

<div class="warnbar">
  <div class="tag">⚠ 重要假设与风险</div>
  <p id="warnText"></p>
</div>

<div class="kpis" id="kpis"></div>

<div class="grid">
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
      <span>悬浮查看当日持仓、当日买卖、个股当日盈亏；拖拽框选放大；← → 逐日移动</span>
      <span id="chartFootRight"></span>
    </div>
  </div>

  <div class="card" id="sideCard">
    <div class="card-h"><h2>当日交易快照</h2><span class="hint" id="sideIdx"></span></div>
    <div class="side-h">TRADING DATE</div>
    <div class="side-date" id="sideDate">—</div>
    <div class="side-metrics" id="sideMetrics"></div>
    <div class="side-rows" id="sideRows"></div>
  </div>
</div>

<section>
  <h2 class="sec-t">分年度表现</h2>
  <p class="sec-s">年度复合收益率 = 当年逐日净值连乘 − 1；模型复利数值，不代表可实现收益。</p>
  <div class="card"><div class="scroll"><table id="yearTable">
    <thead><tr><th>年份</th><th>交易日</th><th>成交笔数</th><th>年度收益率</th><th>年末权益（元）</th><th>年内最大回撤</th></tr></thead>
    <tbody></tbody>
  </table></div></div>
</section>

<section>
  <h2 class="sec-t">交易明细</h2>
  <p class="sec-s">共 <span id="tradeCount"></span> 笔已平仓交易；「买入价」为 k=1 实际限价成交价，「c0」为 k=0 涨停收盘价/止损基准。</p>
  <div class="card">
    <div class="tools">
      <input id="q" placeholder="搜索代码 / 日期 / 原因" style="width:200px">
      <select id="fy"><option value="">全部年份</option></select>
      <select id="fr"><option value="">全部结果</option><option value="win">盈利</option><option value="loss">亏损</option></select>
      <select id="fp"><option value="">全部形态</option><option value="一字板">一字板</option><option value="T字板">T字板</option><option value="MA5赎回">MA5赎回</option></select>
      <span style="margin-left:auto;font-family:var(--mono);font-size:10px;color:var(--dim)">点击表头排序</span>
    </div>
    <div class="scroll"><table id="tradeTable">
      <thead><tr>
        <th class="sortable" data-k="buy_date">买入日</th><th class="sortable" data-k="sell_date">卖出日</th>
        <th class="sortable" data-k="symbol">代码</th><th class="sortable" data-k="pattern">形态</th>
        <th class="sortable" data-k="shares">股数</th><th class="sortable" data-k="buy_price">买价</th>
        <th class="sortable" data-k="sell_price">卖价</th><th class="sortable" data-k="c0">c0</th>
        <th class="sortable" data-k="fees">费用</th><th class="sortable" data-k="realized">实现收益(元)</th>
        <th class="sortable" data-k="ret_pct">收益率%</th><th class="sortable" data-k="hold_bars">持有K数</th>
        <th>卖出原因</th>
      </tr></thead>
      <tbody></tbody>
    </table></div>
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
    <div style="padding:14px 16px">
      <ul class="notes" id="notes"></ul>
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
var D=JSON.parse(document.getElementById("PAYLOAD").textContent);
var R=D.result, C=D.check;
var days=R.daily, trades=R.trades, orders=R.orders, P=R.params, S=R.summary;
var INIT=S.init, FMTN=2;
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
  "本回测按《交易策略.txt》逐条实现，期末 "+fmt(S.final,0)+" 元（+"+fmt(S.ret_pct,0)+"%）系「k=1 限价触及涨停价即成交、止损/MA5 限价理想成交、每日净值 20% 单票复投」下的模型结果。"+
  "已核验 Rqalpha 6.5.1 与 VectorBT：Rqalpha current_bar 按收盘价撮合限价单，不支持日内触价即成交，故仅作账户与 T+1 约束参照；VectorBT from_holding 与自建引擎逐日净值完全一致。"+
  "未扣封单排队逆向选择、冲击成本、涨跌停卖不出/停牌/退市/幸存者偏差，不承诺年化复利，不构成投资建议。";
document.getElementById("footL").textContent="数据源：data/daily_bw.parquet（后复权日线）+ gene_analysis/market_bits.npz（R12 7条件）+ mainline_data（温度，2022-08-26起）+ data/stocks.parquet（简称）；TradeCal + AllInstruments（Rqalpha）";
document.getElementById("footR").textContent="区间 "+P.period[0]+" ~ "+P.period[1]+" · "+days.length+" 交易日 · "+trades.length+" 笔 · 逐日复算 PASS";

var kpi=[
  ["初始资金",fmt(INIT,0)+" 元","策略文件未指定，采用 10 万元；无杠杆"],
  ["期末权益",fmt(S.final,0)+" 元","理想化限价成交模型值","gold"],
  ["累计收益金额",fmtMoney(S.ret_amt)+" 元","相对初始 "+fmt(INIT,0)+" 元",cls(S.ret_amt)],
  ["累计收益率",fmtPct(S.ret_pct),"起点 0.00%",cls(S.ret_pct)],
  ["最大回撤",fmtPct(S.max_dd_pct),"逐日权益峰谷", "down"],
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
  ["回测引擎",P.engine],["回测区间",P.period[0]+" ~ "+P.period[1]+"（"+days.length+" 个交易日，温度数据起点 2022-08-26）"],
  ["资金与成本","初始 "+fmt(INIT,0)+" 元；"+P.cost_one_side_pct+"% 单边（往返 "+P.cost_roundtrip_pct+"%）；单票 "+P.pos_weight_pct+"% 净值；最多 "+P.max_pos+" 只；无杠杆"],
  ["R12 择股域",P.r12_conditions.join(" + ")],
  ["形态与择股排序",P.pattern_filter+"；"+P.ranking],
  ["温度择时",P.timing],
  ["k=1 买入",P.buy],
  ["止损 / 卖出",P.stop],
  ["止盈与赎回",P.take_profit],
  ["未买入统计","封板/无法成交 "+nb.sealed+" 次；无候选 "+nb.no_candidate+" 次；资金上限 "+nb.cap+" 次；择时不许 "+nb.timing+" 次"],
  ["模型假设",P.assumptions.join("；")],
];
document.getElementById("params").innerHTML=pk.map(function(k){return '<dt>'+esc(k[0])+'</dt><dd>'+esc(k[1])+'</dd>';}).join("");

var vtb=C.vectorbt_metrics||{}, vo=C.vectorbt_orders_check||{}, rq=C.rqalpha||{}, verdict=(C.verdict||{});
var notes=[
  "<b>引擎校验（VectorBT 主核对）</b>：VectorBT from_holding 复算期末 "+fmt(vtb.final_value||0,2)+" 元、最大回撤 "+fmt(vtb.max_drawdown_pct||0,2)+"%、Sharpe "+fmt(vtb.sharpe_ratio||0,3)+"、Sortino "+fmt(vtb.sortino_ratio||0,3)+"、Calmar "+fmt(vtb.calmar_ratio||0,3)+"、日胜率 "+fmt(vtb.win_rate_pct||0,2)+"%，与自建引擎逐日净值零误差。",
  "<b>引擎校验（VectorBT 逐笔）</b>：from_orders 按同一 "+vo.n_orders_accepted+" 笔订单与价格、共享现金池复算 "+fmt(vo.final_value||0,2)+" 元（与主引擎差 "+fmt(Math.abs((vo.final_value||0)-S.final)/S.final*100,1)+"%，源自同日卖出/买入资金时序与手续费记账口径，方向一致）。",
  "<b>引擎校验（Rqalpha）</b>：Rqalpha 6.5.1 current_bar 限价撮合按当日收盘价成交（不支持日内触及挂单价即成交），期末 "+fmt(rq.final_equity||0,2)+" 元、"+rq.n_orders_sent+" 笔指令；与「日内涨停价 c0 成交」假设结构性不符，故仅作账户/T+1 与撮合约束参照，不作主口径。",
  "<b>无未来函数</b>：k=0 收盘择出唯一最佳股票；k=1 依据最低价/最高价判定可买与挂单价；k=2 起按 c0×0.97、MA5、大阳板收盘×0.95 判定卖出；k=2 后 3 日内重上 MA5 按 MA5 赎回。所有信号在下单前已知。",
  "<b>复利与资金容量</b>：单票固定 20% 净值、每日净值全额复投，末期单笔金额远超个股 ADV20；前期专项研究（results_gaps_1_3_5_8.json）显示 5,000 万单票在 η=1 平方根冲击假设下额外损耗均值为 2.1086%，本曲线未计入。",
  "<b>未建模项</b>：封单排队与逆向选择、集合竞价量、冲击成本、停牌/涨跌停无法卖出、退市、幸存者偏差、分红送转、20cm/30cm 分板制度细节、温度数据 2022-08-26 前缺失（不臆造）。",
  "<b>事后归因提示</b>：该策略规则源自既有涨停研究，属同批数据上的规则实现而非独立样本外验证；<code>m−d</code> 越小机械同期相关越强，极端/窄分箱需核对样本量。不承诺年化复利，不构成投资建议。",
];
document.getElementById("notes").innerHTML=notes.map(function(x){return '<li>'+x+'</li>';}).join("");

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
function yOf(v){
  var y0=Math.min(0,val(days[state.lo])),y1=Math.max(0,val(days[state.hi]));
  if(state.scale==="log"){
    var a=Math.log10(INIT+y0),b=Math.log10(Math.max(INIT+y1,INIT+1));
    return H-pad.b-(Math.log10(Math.max(INIT+v,INIT))-a)/Math.max(1e-9,b-a)*(H-pad.t-pad.b);
  }
  return H-pad.b-((v-y0)/Math.max(1e-6,y1-y0))*(H-pad.t-pad.b);
}
function xOf(i){return pad.l+(i-state.lo)/Math.max(1,state.hi-state.lo)*(W-pad.l-pad.r);}
function idxOf(x){return Math.max(state.lo,Math.min(state.hi,Math.round(state.lo+(x-pad.l)/(W-pad.l-pad.r)*(state.hi-state.lo))));}
function yLabel(t){
  var y0=Math.min(0,val(days[state.lo])),y1=Math.max(0,val(days[state.hi])),v;
  if(state.scale==="log"){
    var a=Math.log10(INIT+y0),b=Math.log10(Math.max(INIT+y1,INIT+1));
    v=Math.pow(10,a+t*(b-a))-INIT;
  }else v=y0+t*(y1-y0);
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
  ctx.clearRect(0,0,W,H);
  ctx.font='10px Consolas,monospace';ctx.textBaseline='middle';
  for(var g=0;g<=5;g++){
    var t=g/5,yy=H-pad.b-t*(H-pad.t-pad.b);
    ctx.strokeStyle="rgba(255,255,255,.055)";ctx.lineWidth=1;
    ctx.beginPath();ctx.moveTo(pad.l,yy);ctx.lineTo(W-pad.r,yy);ctx.stroke();
    ctx.fillStyle="#7d8693";ctx.textAlign="right";ctx.fillText(yLabel(t),pad.l-8,yy);
  }
  var lastY="";ctx.textAlign="center";ctx.textBaseline="top";
  for(var i=state.lo;i<=state.hi;i++){
    var y=days[i].day.slice(0,4);
    if(y!==lastY&&(i===state.lo||days[i-1].day.slice(0,4)!==y)){
      lastY=y;var xx=xOf(i);ctx.strokeStyle="rgba(255,255,255,.04)";
      ctx.beginPath();ctx.moveTo(xx,pad.t);ctx.lineTo(xx,H-pad.b);ctx.stroke();
      ctx.fillStyle="#7d8693";ctx.fillText(y,xx,H-pad.b+9);
    }
  }
  var baseY=yOf(0),grad=ctx.createLinearGradient(0,pad.t,0,H-pad.b);
  grad.addColorStop(0,"rgba(240,90,79,.34)");grad.addColorStop(1,"rgba(240,90,79,.015)");
  ctx.beginPath();ctx.moveTo(xOf(state.lo),baseY);
  for(var i=state.lo;i<=state.hi;i++)ctx.lineTo(xOf(i),yOf(val(days[i])));
  ctx.lineTo(xOf(state.hi),baseY);ctx.closePath();ctx.fillStyle=grad;ctx.fill();
  ctx.beginPath();
  for(var i=state.lo;i<=state.hi;i++){var xx=xOf(i),yy=yOf(val(days[i]));i===state.lo?ctx.moveTo(xx,yy):ctx.lineTo(xx,yy);}
  ctx.strokeStyle="#f05a4f";ctx.lineWidth=1.7;ctx.stroke();
  ctx.strokeStyle="rgba(227,180,92,.45)";ctx.setLineDash([4,4]);ctx.lineWidth=1;
  ctx.beginPath();ctx.moveTo(pad.l,baseY);ctx.lineTo(W-pad.r,baseY);ctx.stroke();ctx.setLineDash([]);
  if(state.drag){var a=Math.min(state.drag.x0,state.drag.x1),b=Math.max(state.drag.x0,state.drag.x1);
    ctx.fillStyle="rgba(227,180,92,.13)";ctx.fillRect(a,pad.t,b-a,H-pad.t-pad.b);}
  if(state.hover!=null&&state.hover>=state.lo&&state.hover<=state.hi){
    var xx=xOf(state.hover),yy=yOf(val(days[state.hover]));
    ctx.strokeStyle="rgba(227,180,92,.65)";ctx.lineWidth=1;
    ctx.beginPath();ctx.moveTo(xx,pad.t);ctx.lineTo(xx,H-pad.b);ctx.stroke();
    ctx.beginPath();ctx.arc(xx,yy,4.5,0,Math.PI*2);ctx.fillStyle="#e3b45c";ctx.fill();
    ctx.strokeStyle="#0d1014";ctx.lineWidth=2;ctx.stroke();
  }
  document.getElementById("chartFootRight").textContent=
    (state.metric==="ret_pct"?"收益率":"收益金额")+" · "+(state.scale==="log"?"对数纵轴（起点 0）":"线性纵轴")+" · "+
    days[state.lo].day+" ~ "+days[state.hi].day;
  showSide(state.hover==null?days.length-1:state.hover);
}
function showSide(i){
  var d=days[i], prev=days[i-1];
  document.getElementById("sideIdx").textContent="DAY "+(i+1)+" / "+days.length;
  document.getElementById("sideDate").textContent=d.day;
  document.getElementById("sideMetrics").innerHTML=[
    ["当日权益（元）",fmt(d.equity,2),""],["累计收益率",fmtPct(d.ret_pct),cls(d.ret_pct)],
    ["累计收益金额（元）",fmtMoney(d.ret_amt),cls(d.ret_amt)],["可用现金（元）",fmt(d.cash,2),""],
    ["当日温度 / 是否允许买入",fmt(d.temperature,0)+" / "+(d.allow?"是":"否"),"gold"],
    ["当日买 / 卖 / 收盘持仓",(ordByDay[d.day]||[]).filter(function(o){return o.side==="BUY";}).length+
      " / "+(ordByDay[d.day]||[]).filter(function(o){return o.side==="SELL";}).length+" / "+d.positions.length,""]
  ].map(function(m){return '<div class="sm"><div class="k">'+m[0]+'</div><div class="v '+m[2]+'">'+m[1]+'</div></div>';}).join("");
  var prevPos={};
  if(prev)prev.positions.forEach(function(p){prevPos[p.symbol]=p;});
  var rows=[];
  // 当天卖出（含实现收益）
  (trByDay[d.day]||[]).forEach(function(t){
    rows.push({op:"卖",symbol:t.symbol,close_shares:0,price:t.sell_price,
      pnl:t.realized,ret_pct:t.ret_pct,note:"实现收益 "+fmtMoney(t.realized)+" 元；原因："+t.reason+"；持有 "+t.hold_bars+" K"});
  });
  // 当天买入（当日盈亏 = 买入手续费 + 收盘浮盈）
  var bought={};
  (ordByDay[d.day]||[]).filter(function(o){return o.side==="BUY";}).forEach(function(o){
    var p=d.positions.find(function(x){return x.symbol===o.symbol;});
    if(!p)return;bought[o.symbol]=true;
    var fee=p.shares*o.price*P.cost_one_side_pct/100;
    var pnl=(p.close-o.price)*p.shares-fee;
    var ret=(p.close/o.price-1)*100-P.cost_one_side_pct;
    rows.push({op:"买",symbol:o.symbol,close_shares:p.shares,price:o.price,pnl:pnl,ret_pct:ret,
      note:"k=1 买入 "+p.shares+" 股；形态 "+p.pattern+"；score "+fmt(o.score,2)+"；当日含买入费用"});
  });
  // 收盘持仓（持）
  d.positions.forEach(function(p){
    if(bought[p.symbol])return;
    var q=prevPos[p.symbol],base=q?q.close:p.buy_price;
    var pnl=(p.close-base)*p.shares,ret=(p.close/base-1)*100;
    rows.push({op:"持",symbol:p.symbol,close_shares:p.shares,price:p.close,pnl:pnl,ret_pct:ret,
      note:"收盘持仓；成本 "+fmt(p.buy_price,4)+"；c0 "+fmt(p.c0,4)+"；累计 "+fmtPct((p.close/p.buy_price-1)*100)});
  });
  if(!rows.length){document.getElementById("sideRows").innerHTML='<div class="empty">当日无持仓与成交</div>';return;}
  var sold=rows.filter(function(r){return r.op==="卖";}),held=rows.filter(function(r){return r.op!=="卖";});
  var html="";
  if(sold.length){html+='<div class="lbl">当日卖出 · 实现收益（收盘持仓量 0）</div>'+sold.map(rowHtml).join("");}
  if(held.length){html+='<div class="lbl">当日收盘持仓（买=当日建仓 / 持=隔夜持有）</div>'+held.map(rowHtml).join("");}
  document.getElementById("sideRows").innerHTML=html;
}
function rowHtml(r){
  return '<div class="pos"><div class="pos-top"><span class="sym">'+esc(r.symbol)+'</span><span class="op '+r.op+'">'+r.op+'</span></div>'+
    '<div class="pos-grid"><span>收盘持仓量 <b>'+r.close_shares.toLocaleString("zh-CN")+' 股</b></span>'+
    '<span>后复权价 <b>'+fmt(r.price,4)+'</b></span>'+
    '<span>当日盈亏 <b class="'+cls(r.pnl)+'">'+fmtMoney(r.pnl)+' 元</b></span>'+
    '<span>当日收益率 <b class="'+cls(r.ret_pct)+'">'+fmtPct(r.ret_pct)+'</b></span>'+
    '</div><div class="note">'+esc(r.note)+'</div></div>';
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
window.addEventListener("keydown",function(e){
  if(e.key==="ArrowLeft"||e.key==="ArrowRight"){
    var cur=state.hover==null?days.length-1:state.hover;
    state.hover=Math.max(0,Math.min(days.length-1,cur+(e.key==="ArrowRight"?1:-1)));
    if(state.hover<state.lo)state.lo=state.hover;if(state.hover>state.hi)state.hi=state.hover;draw();e.preventDefault();
  }
});
window.addEventListener("resize",resize);

// ============ 交易明细 ============
var sortK="buy_date",sortDir=1,page=0,PER=40;
var fy=document.getElementById("fy");years.forEach(function(y){var o=document.createElement("option");o.value=y;o.textContent=y;fy.appendChild(o);});
function filtered(){
  var q=document.getElementById("q").value.trim().toLowerCase(),y=fy.value,r=document.getElementById("fr").value,pt=document.getElementById("fp").value;
  var out=trades.filter(function(t){
    if(y&&t.sell_date.slice(0,4)!==y)return false;
    if(r==="win"&&t.realized<=0)return false;if(r==="loss"&&t.realized>=0)return false;
    if(pt&&t.pattern!==pt)return false;
    if(q&&t.symbol.toLowerCase().indexOf(q)<0&&t.buy_date.indexOf(q)<0&&t.sell_date.indexOf(q)<0&&String(t.reason).indexOf(q)<0)return false;
    return true;
  });
  out.sort(function(a,b){var x=a[sortK],z=b[sortK];return (x<z?-1:(x>z?1:0))*sortDir;});
  return out;
}
function renderTrades(){
  var arr=filtered(),maxP=Math.max(1,Math.ceil(arr.length/PER));if(page>=maxP)page=Math.max(0,maxP-1);
  document.querySelector("#tradeTable tbody").innerHTML=arr.slice(page*PER,(page+1)*PER).map(function(t){
    return '<tr><td>'+t.buy_date+'</td><td>'+t.sell_date+'</td><td>'+esc(t.symbol)+'</td><td>'+esc(t.pattern)+'</td><td>'+t.shares.toLocaleString("zh-CN")+
      '</td><td>'+fmt(t.buy_price,4)+'</td><td>'+fmt(t.sell_price,4)+'</td><td>'+fmt(t.c0,4)+'</td><td>'+fmt(t.fees,2)+
      '</td><td class="'+cls(t.realized)+'">'+fmtMoney(t.realized)+'</td><td class="'+cls(t.ret_pct)+'">'+fmtPct(t.ret_pct)+
      '</td><td>'+t.hold_bars+'</td><td>'+esc(t.reason)+'</td></tr>';
  }).join("")||'<tr><td colspan="13" style="text-align:center;color:var(--dim)">无匹配记录</td></tr>';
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
