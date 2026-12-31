

(function(){
  var D=JSON.parse(document.getElementById('ep-data').textContent), T4=D.t4, T3=D.t3;
  var HEAT_BINS=T4.heat_bins, NH=HEAT_BINS.length, FBINS=T4.impact_bins, ABINS=T4.impact_agg_bins, N=T4.anchor_n;
  var PC=['#b83227','#1b5e9e','#c59a43','#1e7d43','#7b5ea7','#0f8b8d'];
  var PCROSS={'大阳板':'#1b5e9e','T字板':'#c59a43','一字板':'#b83227'};
  var PLAB={open:'开盘价',high:'最高价',low:'最低价'};
  function fmt(v,d){ return v==null?'—':Number(v).toFixed(d==null?2:d); }
  function catalog(pkey){
    var c=[{k:'ALL',label:'全部 r≥12% 股票锚点 (n='+N.toLocaleString()+')',o:T4.prices[pkey].ALL}], g=T3.max20_groups, p=T3.patterns;
    p.forEach(function(x){ c.push({k:'P|'+x,label:x+' (n='+T4.prices[pkey]['P|'+x].n.toLocaleString()+')',o:T4.prices[pkey]['P|'+x]}); });
    g.forEach(function(x){ c.push({k:'G|'+x,label:x+' (n='+T4.prices[pkey]['G|'+x].n.toLocaleString()+')',o:T4.prices[pkey]['G|'+x]}); });
    p.forEach(function(x){ g.forEach(function(y){ var k='C|'+x+' × '+y, o=T4.prices[pkey][k];
      if(o && o.n>0) c.push({k:k,label:x+' × '+y+' (n='+o.n.toLocaleString()+')',o:o}); }); });
    return c;
  }
  var CAT={}; ['open','high','low'].forEach(function(p){CAT[p]=catalog(p);});
  var CH={}, V={}, PAT={}, HEAT_KEY={};
  [18,19,20,21,22,23,24,25,26].forEach(function(i){ CH[i]=echarts.init(document.getElementById('u4-fig'+i)); });
  ['open','high','low'].forEach(function(p){ V[p]='pattern'; PAT[p]='ALL'; HEAT_KEY[p]='ALL'; });
  var impPrice='open', impD=1, impMetric='median', cmpPrice='open', triD=1, triM=10, triStat='median';
  var tbPrice='open', tbD=1, tbM=2, gran='fine';   // 'fine' 精细箱 / 'agg' 聚合箱
  var u5X='m', u5Metric='mean', u5LastD='tb';      // 图25：横轴随 m/随 d、指标、固定 d 来源(图24/表17)
  function IB(){ return gran==='fine'?FBINS:ABINS; }
  function ID(){ return gran==='fine'?'impact':'impact_agg'; }
  function IC(){ return 'bin_counts'; }

  function groups(pkey){
    var out=[], p=T3.patterns, g=T3.max20_groups, P=T4.prices[pkey];
    if(V[pkey]==='pattern'){ p.forEach(function(x){out.push({label:x,obj:P['P|'+x],color:PCROSS[x]});}); }
    else if(V[pkey]==='group'){ g.forEach(function(x,i){out.push({label:x,obj:P['G|'+x],color:PC[i]});}); }
    else { p.forEach(function(x){ if(PAT[pkey]!=='ALL'&&PAT[pkey]!==x) return;
      g.forEach(function(y,i){ var o=P['C|'+x+' × '+y]; if(o && o.n>0)
        out.push({label:x+' × '+y,obj:o,color:PCROSS[x],dash:i>=4?'dashed':'solid'}); }); }); }
    return out;
  }
  function renderTrend(fig,pkey){
    var items=groups(pkey), ser=[];
    items.forEach(function(x){ ser.push({name:x.label+' · 中位数',type:'line',data:x.obj.median_curve,showSymbol:false,smooth:.2,
        lineStyle:{width:2.3,color:x.color,type:x.dash||'solid'},itemStyle:{color:x.color}});
      ser.push({name:x.label+' · 均值',type:'line',data:x.obj.mean_curve,showSymbol:false,smooth:.2,
        lineStyle:{width:1.4,color:x.color,type:'dashed',opacity:.8},itemStyle:{color:x.color}}); });
    CH[fig].setOption({animation:false,
      tooltip:{trigger:'axis',axisPointer:{type:'cross',label:{backgroundColor:'#1b5e9e'}},confine:true,
        formatter:function(ps){ if(!ps.length) return ''; var s='<b>涨停后第 '+ps[0].axisValue+' 根 K 线</b><br/>';
          ps.forEach(function(p){if(p.value!=null) s+=p.marker+p.seriesName+'：<b>'+fmt(p.value)+'%</b><br/>';}); return s; }},
      legend:{top:4,left:10,type:'scroll',textStyle:{fontSize:10.5,color:'#3b4d63'}},
      grid:{left:58,right:22,top:54,bottom:48},
      xAxis:{type:'category',data:Array.from({length:21},function(_,i){return i;}),boundaryGap:false,
        name:'后续 K 线序号（0=涨停当日）',nameLocation:'middle',nameGap:24,nameTextStyle:{color:'#5c6b7e',fontSize:11},
        axisLabel:{color:'#5c6b7e',fontSize:10.5},axisTick:{show:false}},
      yAxis:{type:'value',name:PLAB[pkey]+'相对涨停价涨跌幅（%）',nameLocation:'middle',nameGap:46,
        nameTextStyle:{color:'#5c6b7e',fontSize:11},axisLabel:{color:'#5c6b7e',fontSize:10.5,formatter:'{value}%'},
        splitLine:{lineStyle:{color:'#edf1f6',type:'dashed'}}},
      series:ser.concat([{name:'0% 基准',type:'line',data:Array(21).fill(0),showSymbol:false,silent:true,
        lineStyle:{color:'#8aa2bb',type:'dashed',width:1}}])},true);
  }
  function renderHeat(fig,pkey){
    var o=null; CAT[pkey].forEach(function(c){if(c.k===HEAT_KEY[pkey]) o=c.o;});
    o=o||T4.prices[pkey].ALL;
    var labs=HEAT_BINS.slice().reverse(), data=[], mx=0;
    for(var k=1;k<=20;k++) for(var bi=0;bi<NH;bi++){
      var v=o.heat[k-1][bi]; if(v>mx) mx=v; data.push([k-1,NH-1-bi,v]); }
    CH[fig].setOption({animation:false,
      tooltip:{position:'top',confine:true,formatter:function(p){
        return '<b>涨停后第 '+(p.value[0]+1)+' 根 K 线</b> · '+PLAB[pkey]+'<br/>归一化涨幅 '+labs[p.value[1]]+
          '<br/>样本占比：<b>'+fmt(p.value[2])+'%</b>'; }},
      grid:{left:74,right:72,top:18,bottom:48},
      xAxis:{type:'category',data:Array.from({length:20},function(_,i){return i+1;}),
        name:'后续 K 线序号 k',nameLocation:'middle',nameGap:24,nameTextStyle:{color:'#5c6b7e',fontSize:11},
        axisLabel:{color:'#5c6b7e',fontSize:10.5},axisTick:{show:false}},
      yAxis:{type:'category',data:labs,axisLabel:{color:'#3b4d63',fontSize:10.5},axisTick:{show:false}},
      visualMap:{min:0,max:Math.max(10,Math.ceil(mx/10)*10),calculable:true,orient:'vertical',right:6,top:'middle',
        text:['占比高','0%'],textStyle:{fontSize:10,color:'#5c6b7e'},inRange:{color:['#f5f9fc','#b6d4ec','#5a9bd0','#1b5e9e','#b83227']}},
      series:[{name:'点占比',type:'heatmap',data:data,itemStyle:{borderColor:'#fff',borderWidth:.4},
        emphasis:{itemStyle:{shadowBlur:8,shadowColor:'rgba(27,94,158,.35)'}}}]},true);
  }
  [['open',18,19],['high',20,21],['low',22,23]].forEach(function(t){
    var p=t[0];
    CAT[p].forEach(function(c){ var opt=document.createElement('option'); opt.value=c.k; opt.textContent=c.label;
      document.getElementById('u4-sel-'+p+'-heat').appendChild(opt); });
    document.getElementById('u4-sel-'+p+'-heat').addEventListener('change',function(e){HEAT_KEY[p]=e.target.value;renderHeat(t[2],p);});
    renderTrend(t[1],p); renderHeat(t[2],p);
  });
  function on(sel,ev,fn){ document.querySelectorAll(sel).forEach(function(b){b.addEventListener(ev,function(){fn(b);});}); }
  function tabs(sel,fn){ on(sel,'click',function(b){ document.querySelectorAll(sel).forEach(function(x){x.classList.remove('on');});
    b.classList.add('on'); fn(b); }); }
  tabs('.u4-vbtn',function(b){
    var p=b.dataset.price; V[p]=b.dataset.view;
    document.getElementById('u4-patgrp-'+p).style.display=V[p]==='cross'?'':'none';
    renderTrend(p==='open'?18:(p==='high'?20:22),p); });
  on('.u4-patsel','change',function(sel){ var p=sel.id.split('-')[2]; PAT[p]=sel.value;
    renderTrend(p==='open'?18:(p==='high'?20:22),p); });

  function cell(price,d,m,bin){ var t=T4[ID()][price][String(d)]['targets']; return t[String(m)]?t[String(m)][bin]:null; }
  function bcnt(price,d,bin){ return T4[ID()][price][String(d)][IC()][bin]; }
  var METRIC_LAB={median:'目标收盘中位数（%）',mean:'目标收盘均值（%）',pos_pct:'正收益占比（%）',
                  ge30_pct:'≥30%占比（%）',n:'样本数（个）'};
  function emptyOpt(chart,msg){ chart.setOption({animation:false,graphic:[{type:'text',left:'center',top:'middle',
    style:{text:msg,fill:'#5c6b7e',font:'15px sans-serif',textAlign:'center'}}],series:[]},true); }
  function render24(){
    if(impD===20){ emptyOpt(CH[24],'d=20 在既有 20 根后续 K 线内无未来目标日\n仅保留价格分箱样本统计（见下表 17）'); return; }
    var bins=IB(), ms=[]; for(var m=impD+1;m<=20;m++) ms.push(m);
    var data=[], mx=-1e9, mn=1e9;
    ms.forEach(function(m,mi){ bins.forEach(function(b,bi){ var c=cell(impPrice,impD,m,b), v=c&&c.n>0?c[impMetric]:null;
      if(v!=null){ if(v>mx)mx=v; if(v<mn)mn=v; } data.push([bi,mi,v]); }); });
    if(mx<mn){mx=1;mn=0;}
    CH[24].setOption({animation:false,graphic:[],
      tooltip:{position:'top',confine:true,formatter:function(p){ var b=bins[p.value[0]], m=ms[p.value[1]], c=cell(impPrice,impD,m,b);
        if(!c||!c.n) return '<b>'+PLAB[impPrice]+' d='+impD+' → m='+m+'</b><br/>'+b+'：无样本';
        return '<b>'+PLAB[impPrice]+' d='+impD+' → m='+m+'</b><br/>价格分箱：<b>'+b+'</b> · n='+c.n.toLocaleString()+
          '（'+fmt(c.share_pct)+'%）<br/>目标均值：<b>'+fmt(c.mean)+'%</b> · 中位数：<b>'+fmt(c.median)+'%</b><br/>'+
          'P10 / P25：<b>'+fmt(c.p10)+'% / '+fmt(c.p25)+'%</b><br/>P75 / P90：<b>'+fmt(c.p75)+'% / '+fmt(c.p90)+'%</b><br/>'+
          '正收益：<b>'+fmt(c.pos_pct)+'%</b> · ≥30%：<b>'+fmt(c.ge30_pct)+'%</b>'; }},
      grid:{left:74,right:78,top:22,bottom:64},
      xAxis:{type:'category',data:bins,axisLabel:{color:'#3b4d63',fontSize:9.5,interval:0,rotate:42},axisTick:{show:false}},
      yAxis:{type:'category',data:ms.map(function(x){return 'm='+x;}),axisLabel:{color:'#3b4d63',fontSize:10.5},axisTick:{show:false}},
      visualMap:{min:Math.min(0,mn),max:Math.max(0,mx),calculable:true,orient:'vertical',right:6,top:'middle',
        text:[METRIC_LAB[impMetric],'低'],textStyle:{fontSize:10,color:'#5c6b7e'},
        inRange:{color:impMetric==='n'?['#f5f9fc','#b6d4ec','#5a9bd0','#1b5e9e']:['#cfe8f3','#eef5fa','#f7f7f7','#fde3d8','#f3b199','#d9624d','#a8201a']}},
      series:[{type:'heatmap',data:data,itemStyle:{borderColor:'#fff',borderWidth:.5},
        emphasis:{itemStyle:{shadowBlur:8,shadowColor:'rgba(27,94,158,.35)'}}}]},true);
  }
  var U5_MLAB={mean:'目标未来收盘均值（%）',pos_pct:'正收益占比（%）',ge30_pct:'≥30%占比（%）'};
  var U5_COL=['#1b5e9e','#2464a5','#2f6dab','#3c76b0','#4a80b4','#598ab7','#6895ba','#779fbc',
              '#86a9bd','#95b2bd','#a4babc','#b3c2b9','#c0c9b4','#cccfad','#d5d3a3','#dcd597',
              '#e1d48a','#e5d07c','#e8c96e','#eac060','#ebb552','#eaa845','#e79a3a','#e38c31',
              '#de7d2a','#d86d25','#d15c22','#c94b20','#bf3a1e','#b32b1c','#a4201a','#8f1818'];
  function u5Color(i,n){ return U5_COL[Math.round(i*(U5_COL.length-1)/Math.max(1,n-1))]; }
  function u5FixedD(){ return u5LastD==='24'?impD:tbD; }
  function u5Draw(xs,xLab,desc,getCell,xName){
    var bins=IB();
    var ser=bins.map(function(b,bi){ var col=u5Color(bi,bins.length);
      return {name:b,type:'line',data:xs.map(function(v){var c=getCell(v,b);return c&&c.n?c[u5Metric]:null;}),
        showSymbol:xs.length===1,symbolSize:6,smooth:.15,connectNulls:false,lineStyle:{width:1.9,color:col},itemStyle:{color:col},
        emphasis:{focus:'series',lineStyle:{width:3.4}}}; });
    CH[25].setOption({animation:false,graphic:[],
      tooltip:{trigger:'axis',axisPointer:{type:'cross',label:{backgroundColor:'#1b5e9e'}},confine:true,
        extraCssText:'max-height:350px;overflow:auto;font-size:11.5px;',
        formatter:function(ps){ if(!ps.length) return '';
          var xv=xs[ps[0].dataIndex], s='<b>'+PLAB[cmpPrice]+' '+desc(xv)+'</b><br/>';
          ps.slice().sort(function(a,b){return a.dataIndex-b.dataIndex;}).forEach(function(p){
            var c=getCell(xv,bins[p.seriesIndex]); if(!c||!c.n) return;
            s+=p.marker+bins[p.seriesIndex]+'：<b>'+fmt(c[u5Metric])+'%</b> <span style="color:#68778a">n='+c.n.toLocaleString()+'</span><br/>';
          }); return s; }},
      legend:{top:4,left:10,type:'scroll',textStyle:{fontSize:10,color:'#3b4d63'},pageTextStyle:{fontSize:10}},
      grid:{left:62,right:24,top:62,bottom:48},
      xAxis:{type:'category',data:xs.map(xLab),boundaryGap:false,name:xName,
        nameLocation:'middle',nameGap:24,nameTextStyle:{color:'#5c6b7e',fontSize:11},
        axisLabel:{color:'#5c6b7e',fontSize:10.5},axisTick:{show:false}},
      yAxis:{type:'value',name:U5_MLAB[u5Metric],nameLocation:'middle',nameGap:46,
        nameTextStyle:{color:'#5c6b7e',fontSize:11},axisLabel:{color:'#5c6b7e',fontSize:10.5,formatter:'{value}%'},
        splitLine:{lineStyle:{color:'#edf1f6',type:'dashed'}}},
      series:ser},true);
  }
  function render25(){
    var bins=IB(), fEl=document.getElementById('u5-fixed');
    if(u5X==='m'){
      var fd=u5FixedD();
      if(fEl) fEl.textContent='固定 d='+fd+'（图24/表17）';
      if(fd===20){
        var bc=bins.map(function(b){return bcnt(cmpPrice,20,b);});
        CH[25].setOption({animation:false,
          graphic:[{type:'text',left:'center',top:'middle',style:{text:'仅显示分箱样本数\n在既有 20 根后续 K 线内无未来目标日',
            fill:'#5c6b7e',font:'15px sans-serif',textAlign:'center',lineHeight:24}}],
          tooltip:{trigger:'axis',axisPointer:{type:'shadow'},confine:true,formatter:function(ps){
            if(!ps.length) return ''; var b=bins[ps[0].dataIndex], c=bc[ps[0].dataIndex];
            return '<b>'+PLAB[cmpPrice]+' d=20 · '+b+'</b><br/>分箱样本数 n=<b>'+c.n.toLocaleString()+'</b>（'+fmt(c.share_pct)+'%）'+
              '<br/>在既有 20 根后续 K 线内无未来目标日'; }},
          legend:{show:false},grid:{left:62,right:24,top:34,bottom:92},
          xAxis:{type:'category',data:bins,axisLabel:{color:'#3b4d63',fontSize:9.5,interval:0,rotate:42},axisTick:{show:false}},
          yAxis:{type:'value',name:'分箱样本数 n',nameLocation:'middle',nameGap:46,
            nameTextStyle:{color:'#5c6b7e',fontSize:11},axisLabel:{color:'#5c6b7e',fontSize:10.5},
            splitLine:{lineStyle:{color:'#edf1f6',type:'dashed'}}},
          series:[{name:'分箱样本数',type:'line',data:bc.map(function(c){return c.n;}),showSymbol:true,symbolSize:5,
            lineStyle:{width:2,color:'#1b5e9e'},itemStyle:{color:'#1b5e9e'}}]},true);
        return;
      }
      var ms=[]; for(var m=fd+1;m<=20;m++) ms.push(m);
      u5Draw(ms,function(x){return 'm='+x;},function(m){return '固定 d='+fd+' → m='+m+'（间隔 '+(m-fd)+' 个交易日）';},
        function(m,b){return cell(cmpPrice,fd,m,b);},'目标日 m（固定 d='+fd+'，m=d+1..20）');
    } else {
      var fm=u5FixedM();
      if(fEl) fEl.textContent='固定 m='+fm+'（表17）';
      var ds=[]; for(var d=1;d<=fm-1;d++) ds.push(d);
      u5Draw(ds,function(x){return 'd='+x;},function(d){return 'd='+d+' → 固定 m='+fm+'（间隔 '+(fm-d)+' 个交易日）';},
        function(d,b){return cell(cmpPrice,d,fm,b);},'预测日 d（固定 m='+fm+'，d=1..m−1）');
    }
  }
  function u5FixedM(){ return tbM; }
  function render26(){
    if(triD===20){ emptyOpt(CH[26],'d=20 在既有 20 根后续 K 线内无未来目标日\n不产生 (d,m) 预测单元'); return; }
    var ps=['open','low','high'], cols=['#1b5e9e','#1e7d43','#b83227'], bins=IB();
    CH[26].setOption({animation:false,graphic:[],
      tooltip:{trigger:'axis',axisPointer:{type:'shadow'},confine:true,formatter:function(pp){
        if(!pp.length) return ''; var s='<b>d='+triD+' → m='+triM+' · '+bins[pp[0].dataIndex]+'</b><br/>';
        pp.forEach(function(x){ if(x.value!=null) s+=x.marker+x.seriesName+'：<b>'+fmt(x.value)+'%</b><br/>'; }); return s; }},
      legend:{top:4,left:10,textStyle:{fontSize:11,color:'#3b4d63'}},
      grid:{left:58,right:22,top:40,bottom:92},
      xAxis:{type:'category',data:bins,axisLabel:{color:'#3b4d63',fontSize:9.5,interval:0,rotate:42},axisTick:{show:false}},
      yAxis:{type:'value',name:(triStat==='median'?'中位数':(triStat==='mean'?'均值':(triStat==='ge30_pct'?'≥30%占比':'正收益占比')))+'（%）',
        nameLocation:'middle',nameGap:46,nameTextStyle:{color:'#5c6b7e',fontSize:11},
        axisLabel:{color:'#5c6b7e',fontSize:10.5,formatter:'{value}%'},splitLine:{lineStyle:{color:'#edf1f6',type:'dashed'}}},
      series:ps.map(function(p,i){return {name:PLAB[p],type:'bar',barMaxWidth:12,itemStyle:{color:cols[i],opacity:.88},
        data:bins.map(function(b){var c=cell(p,triD,triM,b);return c&&c.n?c[triStat]:null;})};})},true);
  }
  function fillDM(selD,selM,d,m,onChange){
    for(var i=1;i<=20;i++){var o=document.createElement('option');o.value=i;o.textContent='d='+i;selD.appendChild(o);}
    function fillM(nd,prefer){ selM.innerHTML='';
      if(nd>=20){ var o0=document.createElement('option');o0.value='';o0.textContent='无目标日 (d=20)';selM.appendChild(o0);selM.disabled=true;return; }
      selM.disabled=false; for(var j=nd+1;j<=20;j++){var o=document.createElement('option');o.value=j;o.textContent='m='+j;selM.appendChild(o);}
      selM.value=(prefer>nd?prefer:nd+1); }
    fillM(d,m); selD.value=d;
    selD.addEventListener('change',function(){ var nd=Number(selD.value), cur=Number(selM.value)||nd+1;
      fillM(nd,cur); onChange(nd,Number(selM.value)||null); });
    selM.addEventListener('change',function(){onChange(Number(selD.value),Number(selM.value)||null);});
  }
  tabs('.u5-mbtn',function(b){u5Metric=b.dataset.metric;render25();});
  tabs('.u5-xbtn',function(b){u5X=b.dataset.axis;render25();});
  var selTD=document.getElementById('u4-tri-d'),selTM=document.getElementById('u4-tri-m');
  fillDM(selTD,selTM,triD,triM,function(d,m){triD=d;triM=m;render26();});
  var selBD=document.getElementById('u4-tb-d'),selBM=document.getElementById('u4-tb-m');
  fillDM(selBD,selBM,tbD,tbM,function(d,m){tbD=d;tbM=m;u5LastD='tb';renderDetail();render25();});

  function renderDetail(){
    var bins=IB(), h='<tr><th>价格日分箱</th><th class="num">样本数</th><th class="num">占比</th><th class="num">均值</th><th class="num">中位数</th>'+
      '<th class="num">P5</th><th class="num">P10</th><th class="num">P25</th><th class="num">P75</th><th class="num">P90</th><th class="num">P95</th>'+
      '<th class="num">IQR</th><th class="num">正收益</th><th class="num">≥30%</th><th class="num">≥50%</th><th class="num">区间回撤≤−10%</th></tr>';
    bins.forEach(function(b){
      var bc=bcnt(tbPrice,tbD,b), c=(tbD<20)?cell(tbPrice,tbD,tbM,b):null;
      if(!bc.n){ h+='<tr><td><b>'+b+'</b></td><td class="num">0</td>'+'<td class="num">—</td>'.repeat(14)+'</tr>'; return; }
      if(tbD===20||!c||!c.n){ h+='<tr><td><b>'+b+'</b></td><td class="num">'+bc.n.toLocaleString()+'</td><td class="num">'+fmt(bc.share_pct)+'%</td>'+
        '<td class="num">—</td>'.repeat(13)+'</tr>'; return; }
      h+='<tr><td><b>'+b+'</b></td><td class="num">'+c.n.toLocaleString()+'</td><td class="num">'+fmt(c.share_pct)+'%</td>'+
        '<td class="num">'+fmt(c.mean)+'%</td><td class="num"><b>'+fmt(c.median)+'%</b></td>'+
        '<td class="num">'+fmt(c.p05)+'%</td><td class="num">'+fmt(c.p10)+'%</td><td class="num">'+fmt(c.p25)+'%</td>'+
        '<td class="num">'+fmt(c.p75)+'%</td><td class="num">'+fmt(c.p90)+'%</td><td class="num">'+fmt(c.p95)+'%</td>'+
        '<td class="num">'+fmt(c.iqr)+'pp</td><td class="num">'+fmt(c.pos_pct)+'%</td>'+
        '<td class="num">'+fmt(c.ge30_pct)+'%</td><td class="num">'+fmt(c.ge50_pct)+'%</td>'+
        '<td class="num">'+fmt(c.mdd_le10_pct)+'%</td></tr>'; });
    document.getElementById('u4-detail').innerHTML=h;
  }
  tabs('.u4-impbtn',function(b){impPrice=b.dataset.price;render24();});
  tabs('.u4-dbtn',function(b){impD=Number(b.dataset.d);u5LastD='24';render24();render25();});
  tabs('.u4-metric',function(b){impMetric=b.dataset.metric;render24();});
  tabs('.u4-selbtn',function(b){cmpPrice=b.dataset.price;render25();});
  tabs('.u4-stat',function(b){triStat=b.dataset.stat;render26();});
  tabs('.u4-tbbtn',function(b){tbPrice=b.dataset.price;renderDetail();});
  tabs('.u4-grbtn',function(b){
    gran=b.dataset.gran;
    var other=gran==='fine'?'agg':'fine';
    document.querySelectorAll('.u4-grbtn[data-gran="'+other+'"]').forEach(function(x){x.classList.remove('on');});
    document.querySelectorAll('.u4-grbtn[data-gran="'+gran+'"]').forEach(function(x){x.classList.add('on');});
    render24(); render25(); render26(); renderDetail();
  });
  render24(); render25(); render26(); renderDetail();
  window.addEventListener('resize',function(){ Object.keys(CH).forEach(function(k){CH[k].resize();}); });
})();

