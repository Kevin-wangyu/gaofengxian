/* 全局设置组件：三页共用左下角入口 + 弹窗（主题/亮暗/股池默认展示/龙虎榜开关/双数据增量更新）
 * 依赖：theme.js（GFXTheme）。持久化：localStorage；变更派发 gfx-settingschange（detail.html 监听）。
 */
(function () {
  const KEY_POOL = 'gfx_pool_default_v1';
  const KEY_LHB = 'gfx_show_lhb_v1';
  const KEY_READOUT = 'gfx_show_readout_v1';
  const KEY_LHB1 = 'gfx_show_lhb1_v1';
  const KEY_LHB2 = 'gfx_show_lhb2_v1';
  const POOL_OPTIONS = [
    ['both', '简称 + 代码'], ['name', '仅简称'], ['code', '仅代码'], ['collapsed', '完全收起']
  ];

  function getPoolMode() {
    try { const v = localStorage.getItem(KEY_POOL); return ['both','name','code','collapsed'].includes(v) ? v : 'both'; }
    catch (e) { return 'both'; }
  }
  function hasCustomPoolMode() {
    try { return !!localStorage.getItem(KEY_POOL); } catch (e) { return false; }
  }
  function getShowLhb() {
    try { const v = localStorage.getItem(KEY_LHB); return v === null ? true : v === '1'; }
    catch (e) { return true; }
  }
  function _flag(key) {
    try { const v = localStorage.getItem(key); return v === null ? true : v === '1'; }
    catch (e) { return true; }
  }
  function getShowReadout() { return _flag(KEY_READOUT); }
  function getShowLhb1() { return _flag(KEY_LHB1); }
  function getShowLhb2() { return _flag(KEY_LHB2); }
  function emit() {
    window.dispatchEvent(new CustomEvent('gfx-settingschange', {
      detail: { poolMode: getPoolMode(), showLhb: getShowLhb(),
                showReadout: getShowReadout(), showLhb1: getShowLhb1(), showLhb2: getShowLhb2() }
    }));
  }

  let inited = false, mask = null, msgEl = null;
  const $ = id => document.getElementById(id);

  function html() {
    const poolOpts = POOL_OPTIONS.map(([v,t]) => `<option value="${v}">${t}</option>`).join('');
    return `
<button class="gset-fab" id="gset-fab" title="全局设置">⚙</button>
<div class="gset-mask" id="gset-mask">
  <div class="gset-modal">
    <h2>⚙ 设置</h2>
    <div class="sub">主题、显示、数据与项目信息 · 全局生效</div>
    <div class="gset-module"><h3>① 主题风格</h3>
      <div class="gset-themes" id="gset-themes">
        <button data-theme="blue-black">蓝黑深海</button><button data-theme="black-gold">黑金</button>
        <button data-theme="cyber">赛博</button><button data-theme="pure">纯净</button><button data-theme="silver">银灰</button>
      </div>
    </div>
    <div class="gset-module"><h3>② 亮暗模式</h3>
      <div class="gset-row"><span>当前：<b id="gset-mode-label">暗色</b></span>
        <button class="gset-act" id="gset-mode-toggle">切换亮/暗</button></div>
    </div>
    <div class="gset-module"><h3>③ 股票池默认展示</h3>
      <div class="gset-row"><span>新打开页面时股票池默认样式</span>
        <select id="gset-pool-mode">${poolOpts}</select></div>
    </div>
    <div class="gset-module"><h3>④ 信息框显示</h3>
      <div class="gset-row"><label class="chk"><input type="checkbox" id="gset-readout-chk"> 左上角「当日信息框」</label></div>
      <div class="gset-row"><label class="chk"><input type="checkbox" id="gset-lhb-chk"> 显示龙虎榜标注与悬浮信息（总开关）</label></div>
      <div class="gset-row"><label class="chk"><input type="checkbox" id="gset-lhb1-chk"> 「龙虎榜信息框1」汇总/上榜原因</label></div>
      <div class="gset-row"><label class="chk"><input type="checkbox" id="gset-lhb2-chk"> 「龙虎榜信息框2」买卖席位表</label></div>
    </div>
    <div class="gset-module"><h3>⑤ 数据更新</h3>
      <div class="gset-row"><span id="gset-data-range">quantdb：加载中…</span>
        <button class="gset-act" id="gset-quantdb-btn">更新 quantdb</button></div>
      <div class="gset-path-row"><span>数据源路径</span>
        <select class="gset-path" id="gset-path-quantdb" data-key="quantdb" title="切换后 quantdb 更新读取此路径"></select></div>
      <div class="gset-row"><span id="gset-lhb-range">龙虎榜：加载中…</span>
        <button class="gset-act" id="gset-lhb-btn">更新龙虎榜</button></div>
      <div class="gset-path-row"><span>数据源路径</span>
        <select class="gset-path" id="gset-path-lhb" data-key="lhb" title="切换后龙虎榜更新读取此路径"></select></div>
      <div class="gset-row"><span id="gset-ml-range">总龙头：加载中…</span>
        <button class="gset-act" id="gset-ml-btn">更新总龙头</button></div>
      <div class="gset-path-row"><span>数据源路径</span>
        <select class="gset-path" id="gset-path-mainline" data-key="mainline" title="切换后总龙头更新读取此路径"></select></div>
      <div class="gset-msg" id="gset-update-msg"></div>
    </div>
    <div class="gset-module"><h3>⑥ 关于</h3>
      <div class="gset-about">投研可视化系统 · gaofengxian<br>
        仅主板股票 · 后复权研究展示，前复权仅用于 K 线切换 · 自由换手率取 instrument_detail.fHSL<br>
        龙虎榜来自 lhb-scraper/lhb_data，按日期 + 六位代码精确匹配；总龙头来自 mainline-scraper/mainline_data，按日期精确匹配。增量只检测目录新/变文件，不调用过时爬虫。</div>
    </div>
  </div>
</div>`;
  }

  function applyThemeUI() {
    const light = GFXTheme.isLight(), theme = GFXTheme.getTheme();
    const lab = $('gset-mode-label'); if (lab) lab.textContent = light ? '亮色' : '暗色';
    document.querySelectorAll('#gset-themes button').forEach(b => b.classList.toggle('sel', b.dataset.theme === theme));
  }

  async function loadSources() {
    try {
      const cfg = await fetch('/api/sources').then(r => r.json());
      Object.keys(cfg).forEach(key => {
        const sel = $('gset-path-' + key);
        if (!sel) return;
        const opts = (cfg[key].options || []).slice();
        if (cfg[key].current && !opts.includes(cfg[key].current)) opts.unshift(cfg[key].current);
        sel.innerHTML = opts.map(p => `<option value="${p.replace(/"/g, '&quot;')}">${p}${cfg[key].exists && p === cfg[key].current ? ' ✓' : ''}</option>`).join('');
        sel.value = cfg[key].current;
        sel.title = '切换后「' + LABEL[key] + '」更新读取此路径（当前：' + cfg[key].current + '）';
      });
    } catch (e) { /* 路径配置加载失败不影响其它设置 */ }
  }

  function bindPathSelects() {
    ['quantdb', 'lhb', 'mainline'].forEach(key => {
      const sel = $('gset-path-' + key);
      if (!sel) return;
      sel.onchange = e => {
        const val = e.target.value;
        msgEl.textContent = '正在切换 ' + LABEL[key] + ' 数据源路径…';
        fetch('/api/sources', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ key, path: val }),
        }).then(r => r.json()).then(r => {
          msgEl.textContent = r.message || '数据源路径已切换';
          loadSources();
        }).catch(err => { msgEl.textContent = '路径切换失败：' + err.message; });
      };
    });
  }

  async function loadMeta() {
    loadSources();
    try {
      const m = await fetch('/api/meta').then(r => r.json());
      const el = $('gset-data-range');
      if (el) el.textContent = `quantdb：${m.date_min} ~ ${m.date_max}`;
    } catch (e) { const el = $('gset-data-range'); if (el) el.textContent = 'quantdb：加载失败'; }
    try {
      const m = await fetch('/api/lhb/meta').then(r => r.json());
      const el = $('gset-lhb-range');
      if (el) el.textContent = `龙虎榜：${m.built ? (m.date_min + ' ~ ' + m.date_max) : '未构建'}`
        + (m.has_increment ? ' · 有增量' : '');
    } catch (e) { const el = $('gset-lhb-range'); if (el) el.textContent = '龙虎榜：加载失败'; }
    try {
      const m = await fetch('/api/mainline/meta').then(r => r.json());
      const el = $('gset-ml-range');
      if (el) el.textContent = `总龙头：${m.built ? (m.date_min + ' ~ ' + m.date_max + '（末月 ' + (m.last_source_month || '-') + '）') : '未构建'}`
        + (m.has_increment ? ' · 有增量' : '');
    } catch (e) { const el = $('gset-ml-range'); if (el) el.textContent = '总龙头：加载失败'; }
  }

  const STATUS_URL = { quantdb: '/api/build/status', lhb: '/api/lhb/status', mainline: '/api/mainline/status' };
  const BTN_ID = { quantdb: 'gset-quantdb-btn', lhb: 'gset-lhb-btn', mainline: 'gset-ml-btn' };
  const LABEL = { quantdb: 'quantdb', lhb: '龙虎榜', mainline: '总龙头' };
  function poll(which) {
    const url = STATUS_URL[which] || '/api/build/status';
    fetch(url).then(r => r.json()).then(s => {
      if (s.running) { msgEl.textContent = LABEL[which] + ' 正在重建 Parquet…'; setTimeout(() => poll(which), 1500); return; }
      const btn = $(BTN_ID[which]);
      if (btn) btn.disabled = false;
      msgEl.textContent = s.last_ok
        ? (LABEL[which] + ' 更新完成：' + ((s.log || []).slice(-1)[0] || '数据已刷新'))
        : (LABEL[which] + ' 更新失败：' + (s.last_error || '未知错误'));
      loadMeta();
    }).catch(e => { msgEl.textContent = '轮询失败：' + e.message; });
  }

  const REFRESH_URL = { quantdb: '/api/build/refresh', lhb: '/api/lhb/refresh', mainline: '/api/mainline/refresh' };
  function startUpdate(which) {
    const btn = $(BTN_ID[which]);
    if (btn) btn.disabled = true;
    msgEl.textContent = '正在检查 ' + LABEL[which] + ' 增量…';
    fetch(REFRESH_URL[which], { method: 'POST' })
      .then(r => r.json()).then(r => {
        msgEl.textContent = r.message || r.msg || '更新已启动';
        // 增量短路（skipped）时无需轮询状态，直接展示“已是最新”
        if (r.skipped) { if (btn) btn.disabled = false; loadMeta(); }
        else if (r.ok || r.started || r.running) poll(which);
        else if (btn) btn.disabled = false;
      }).catch(e => { msgEl.textContent = '启动失败：' + e.message; if (btn) btn.disabled = false; });
  }

  function init() {
    if (inited) return;
    inited = true;
    document.body.insertAdjacentHTML('beforeend', html());
    msgEl = $('gset-update-msg');
    $('gset-fab').onclick = () => { mask.classList.add('show'); applyThemeUI(); loadMeta(); };
    mask = $('gset-mask');
    mask.onclick = e => { if (e.target === mask) mask.classList.remove('show'); };
    $('gset-themes').onclick = e => {
      const b = e.target.closest('button[data-theme]'); if (!b) return;
      GFXTheme.setTheme(b.dataset.theme);
    };
    $('gset-mode-toggle').onclick = () => GFXTheme.toggleLight();
    window.addEventListener('gfx-themechange', applyThemeUI);
    $('gset-pool-mode').value = getPoolMode();
    $('gset-pool-mode').onchange = e => {
      try { localStorage.setItem(KEY_POOL, e.target.value); } catch (err) {}
      emit();
    };
    $('gset-lhb-chk').checked = getShowLhb();
    $('gset-lhb-chk').onchange = e => {
      try { localStorage.setItem(KEY_LHB, e.target.checked ? '1' : '0'); } catch (err) {}
      emit();
    };
    const bindFlag = (id, key) => {
      const el = $(id); if (!el) return;
      el.checked = _flag(key);
      el.onchange = e => { try { localStorage.setItem(key, e.target.checked ? '1' : '0'); } catch (err) {} emit(); };
    };
    bindFlag('gset-readout-chk', KEY_READOUT);
    bindFlag('gset-lhb1-chk', KEY_LHB1);
    bindFlag('gset-lhb2-chk', KEY_LHB2);
    $('gset-quantdb-btn').onclick = () => startUpdate('quantdb');
    $('gset-lhb-btn').onclick = () => startUpdate('lhb');
    $('gset-ml-btn').onclick = () => startUpdate('mainline');
    bindPathSelects();
    applyThemeUI();
  }

  window.GSettings = { init, getPoolMode, hasCustomPoolMode, getShowLhb, getShowReadout, getShowLhb1, getShowLhb2, emit,
    open: () => { const m = $('gset-mask'); if (m) { m.classList.add('show'); applyThemeUI(); loadMeta(); } } };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
