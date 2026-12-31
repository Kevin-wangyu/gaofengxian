/* 全局设置组件：三页共用左下角入口 + 弹窗（主题/亮暗/股池默认展示/龙虎榜开关/双数据增量更新）
 * 依赖：theme.js（GFXTheme）。持久化：localStorage；变更派发 gfx-settingschange（detail.html 监听）。
 */
(function () {
  const KEY_POOL = 'gfx_pool_default_v1';
  const KEY_POOL_WIDTHS = 'gfx_pool_widths_v1';
  const KEY_LHB = 'gfx_show_lhb_v1';
  const KEY_LHB_WIN = 'gfx_lhb_win_v1';
  const KEY_TOOL = 'gfx_tool_toggle_v1';
  const KEY_READOUT = 'gfx_show_readout_v1';
  const KEY_LHB1 = 'gfx_show_lhb1_v1';
  const KEY_LHB2 = 'gfx_show_lhb2_v1';
  const KEY_MAX20_NUM = 'gfx_show_max20_num_v1';
  const KEY_LU_TYPE = 'gfx_show_limitup_type_v1';
  const KEY_SCORE_TOP3 = 'gfx_show_score_top3_v1';
  const KEY_KLINE_THEME = 'gfx_kline_theme_v1';
  const KEY_KLINE_COLOR = 'gfx_kline_color_v1';
  const KEY_KLINE_COUNT = 'gfx_kline_count_v1';
  const KLINE_COUNT_OPTIONS = [120, 360, 540, 720, 960];
  const KEY_KLINE_ADJ = 'gfx_kline_adj_v1';
  const KEY_FAB_POS = 'gfx_gset_fab_pos_v1';
  const KEY_AI = 'gfx_ai_config_v1';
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
  // 各展示模式的默认宽度（px）：按模式独立存储，null/缺省表示沿用按内容自动测量。
  function getPoolWidths() {
    let o = null;
    try { o = JSON.parse(localStorage.getItem(KEY_POOL_WIDTHS) || 'null'); } catch (e) {}
    if (!o || typeof o !== 'object') o = {};
    const out = {};
    POOL_OPTIONS.forEach(([m]) => {
      const v = o[m];
      out[m] = (typeof v === 'number' && isFinite(v) && v >= 84 && v <= 600) ? Math.round(v) : null;
    });
    return out;
  }
  function savePoolWidth(mode, val) {
    const all = getPoolWidths();
    all[mode] = val;
    try { localStorage.setItem(KEY_POOL_WIDTHS, JSON.stringify(all)); } catch (e) {}
  }
  function getPoolWidth(mode) { return getPoolWidths()[mode] || null; }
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
  // 第64轮：股池 max20 档位数字开关（默认开启，仅控制数字显隐，不改排序与筛选口径）
  function getShowMax20Num() { return _flag(KEY_MAX20_NUM); }
  // 第74轮/第81轮：股池涨停类别标注开关（默认开启，仅控制六类涨停板标签显隐）
  function getShowLimitupType() { return _flag(KEY_LU_TYPE); }
  // 第76轮：股池当日 score 前三标记开关（默认开启，仅控制 ①②③ 显隐）
  function getShowScoreTop3() { return _flag(KEY_SCORE_TOP3); }
  function getToolEnabled() { return _flag(KEY_TOOL); }
  // 龙虎榜独立窗口默认关闭（原顶部按钮需点击才打开）
  function getLhbWin() {
    try { return localStorage.getItem(KEY_LHB_WIN) === '1'; } catch (e) { return false; }
  }
  function setFlag(key, on) {
    try { localStorage.setItem(key, on ? '1' : '0'); } catch (e) {}
  }
  function setToolEnabled(on) { setFlag(KEY_TOOL, on); emit(); }
  function setLhbWin(on) { setFlag(KEY_LHB_WIN, on); emit(); }
  // K 线颜色主题：orig=原有红涨绿跌，rb=红涨蓝跌
  function getKlineTheme() {
    try { const v = localStorage.getItem(KEY_KLINE_THEME); return v === 'rb' ? 'rb' : 'orig'; }
    catch (e) { return 'orig'; }
  }
  // K 线颜色：three=现有三层次（亮/中亮/暗），single=单层次（仅有亮）
  function getKlineColorMode() {
    try { const v = localStorage.getItem(KEY_KLINE_COLOR); return v === 'single' ? 'single' : 'three'; }
    catch (e) { return 'three'; }
  }
  // 默认显示 K 线数量：仅允许 120/360/540/720/960；未手动设置返回 null（沿用现有默认，不改口径）
  function getKlineCount() {
    try {
      const v = Number(localStorage.getItem(KEY_KLINE_COUNT));
      return KLINE_COUNT_OPTIONS.includes(v) ? v : null;
    } catch (e) { return null; }
  }
  // 默认 K 线复权：仅 forward/backward；未手动设置返回 null（沿用页面现有默认复权）
  function getKlineAdj() {
    try { const v = localStorage.getItem(KEY_KLINE_ADJ); return v === 'forward' || v === 'backward' ? v : null; }
    catch (e) { return null; }
  }
  function getAiConfig() {
    try {
      const c = JSON.parse(localStorage.getItem(KEY_AI) || 'null');
      if (c && typeof c === 'object') return {
        provider: String(c.provider || 'custom'),
        baseUrl: String(c.baseUrl || ''),
        apiKey: String(c.apiKey || ''),
        model: String(c.model || '')
      };
    } catch (e) {}
    return { provider: 'custom', baseUrl: '', apiKey: '', model: '' };
  }
  function saveAiConfig(cfg) {
    try { localStorage.setItem(KEY_AI, JSON.stringify(cfg)); } catch (e) {}
  }
  function syncAiConfig() {
    const cfg = getAiConfig();
    if (!cfg.baseUrl || !cfg.apiKey) return;
    fetch('/api/ai/config', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cfg)
    }).catch(() => {});
  }

  function emit() {
    window.dispatchEvent(new CustomEvent('gfx-settingschange', {
      detail: { poolMode: getPoolMode(), showLhb: getShowLhb(),
                showReadout: getShowReadout(), showLhb1: getShowLhb1(), showLhb2: getShowLhb2(),
                showMax20Num: getShowMax20Num(), showLimitupType: getShowLimitupType(),
                showScoreTop3: getShowScoreTop3(),
                toolEnabled: getToolEnabled(), showLhbWin: getLhbWin(),
                klineTheme: getKlineTheme(), klineColorMode: getKlineColorMode(), poolWidths: getPoolWidths(),
                klineCount: getKlineCount(), klineAdj: getKlineAdj() }
    }));
  }

  let inited = false, mask = null, msgEl = null;
  const $ = id => document.getElementById(id);

  function html() {
    const poolOpts = POOL_OPTIONS.map(([v,t]) => `<option value="${v}">${t}</option>`).join('');
    const poolWidthRows = POOL_OPTIONS.map(([v,t]) =>
      `<div class="gset-row"><span>${t} 默认宽度（px）</span><input type="number" class="gset-pool-w" data-mode="${v}" min="84" max="600" step="1" placeholder="自动"></div>`).join('');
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
      <div class="gset-note">各模式默认宽度（84–600px，留空=按内容自动测量；互不串扰）</div>
      ${poolWidthRows}
    </div>
    <div class="gset-module"><h3>④ K 线颜色</h3>
      <div class="gset-row"><span>颜色主题</span>
        <select id="gset-kline-theme">
          <option value="orig">原有主题（红涨绿跌）</option>
          <option value="rb">红涨蓝跌</option>
        </select></div>
      <div class="gset-row"><span>颜色层次</span>
        <select id="gset-kline-color">
          <option value="three">三层次（亮 / 中亮 / 暗）</option>
          <option value="single">单层次（仅有亮）</option>
        </select></div>
      <div class="gset-row"><span style="color:var(--dim);font-size:11px">两种主题均支持三层次（沿用现有涨跌强度 2/1/0 档）与单层次（全部使用最亮颜色）。</span></div>
      <div class="gset-row"><span>默认显示 K 线数量</span>
        <select id="gset-kline-count">
          ${KLINE_COUNT_OPTIONS.map(n=>`<option value="${n}">${n}</option>`).join('')}
        </select></div>
      <div class="gset-row"><span style="color:var(--dim);font-size:11px">仅 120 / 360 / 540 / 720 / 960 五档；未选择时沿用现有默认显示数量。</span></div>
      <div class="gset-row"><span>默认 K 线复权</span>
        <select id="gset-kline-adj">
          <option value="forward">前复权</option>
          <option value="backward">后复权</option>
        </select></div>
      <div class="gset-row"><span style="color:var(--dim);font-size:11px">仅前复权 / 后复权两档；未选择时沿用页面现有默认复权（后复权）。</span></div>
    </div>
    <div class="gset-module"><h3>⑤ 显示开关</h3>
      <div class="gset-row"><label class="chk"><input type="checkbox" id="gset-tool-chk"> 「工具」画线工具栏（悬停显示）</label></div>
      <div class="gset-row"><label class="chk"><input type="checkbox" id="gset-readout-chk"> 「当日信息框」（K线左上角）</label></div>
      <div class="gset-row"><label class="chk"><input type="checkbox" id="gset-lhb-win-chk"> 「龙虎榜」独立信息窗口</label></div>
      <div class="gset-row"><label class="chk"><input type="checkbox" id="gset-lhb-chk"> 显示龙虎榜标注与悬浮信息（总开关）</label></div>
      <div class="gset-row"><label class="chk"><input type="checkbox" id="gset-lhb1-chk"> 「龙虎榜信息框1」汇总/上榜原因</label></div>
      <div class="gset-row"><label class="chk"><input type="checkbox" id="gset-lhb2-chk"> 「龙虎榜信息框2」买卖席位表</label></div>
      <div class="gset-row"><label class="chk"><input type="checkbox" id="gset-max20-num-chk"> 显示 max20 档位数字</label></div>
      <div class="gset-row"><label class="chk"><input type="checkbox" id="gset-limitup-type-chk"> 显示涨停类别标注（一字/T/地天/长下影/大阳/普通实体）</label></div>
      <div class="gset-row"><label class="chk"><input type="checkbox" id="gset-score-top3-chk"> 显示当日 score 前三标记（①②③）</label></div>
    </div>
    <div class="gset-module"><h3>⑥ 数据更新</h3>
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
      <div class="gset-row"><span id="gset-eltdx-range">eltdx：加载中…</span>
        <button class="gset-act" id="gset-eltdx-btn">更新 eltdx</button>
        <button class="gset-act" id="gset-integrity-btn">检查数据的完整性</button></div>
      <div class="gset-path-row"><span>增量目录</span>
        <select class="gset-path" id="gset-path-eltdx" data-key="eltdx" title="eltdx 增量 Parquet 落地目录"></select></div>
      <div class="gset-msg" id="gset-eltdx-plan"></div>
      <div class="gset-msg" id="gset-integrity-msg"></div>
      <div class="gset-msg" id="gset-update-msg"></div>
    </div>
    <div class="gset-module"><h3>⑦ AI 配置（OpenAI 兼容）</h3>
      <div class="gset-row"><span>提供商</span>
        <input class="gset-input" id="gset-ai-provider" placeholder="自定义，例如 xdpool" autocomplete="off"></div>
      <div class="gset-row"><span>基础 URL</span>
        <input class="gset-input" id="gset-ai-base" placeholder="http://127.0.0.1:8383/v1" autocomplete="off"></div>
      <div class="gset-row"><span>API 密钥</span>
        <input class="gset-input" id="gset-ai-key" type="password" placeholder="Bearer Key" autocomplete="off"></div>
      <div class="gset-row"><span>可用模型</span>
        <select id="gset-ai-model"><option value="">请先获取模型</option></select>
        <button class="gset-act" id="gset-ai-models">获取模型</button></div>
      <div class="gset-row"><button class="gset-act" id="gset-ai-save">保存配置</button>
        <span id="gset-ai-status" class="gset-ai-status"></span></div>
      <div class="gset-note">配置仅保存在本浏览器 localStorage 与当前服务进程内存；密钥不会写入文件或日志。模型列表只来自网关 /models 实时返回。</div>
    </div>
    <div class="gset-module"><h3>⑧ 关于</h3>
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
    ['quantdb', 'lhb', 'mainline', 'eltdx'].forEach(key => {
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
      if (el) el.textContent = `quantdb：${m.date_min} ~ ${m.date_max}`
        + (m.eltdx_last_date && m.eltdx_last_date !== m.base_date_max ? `（eltdx 增量至 ${m.date_max}）` : '');
    } catch (e) { const el = $('gset-data-range'); if (el) el.textContent = 'quantdb：加载失败'; }
    try {
      const m = await fetch('/api/eltdx/meta').then(r => r.json());
      const el = $('gset-eltdx-range');
      if (el) el.textContent = `eltdx：${m.built ? (m.last_date ? '已更新至 ' + m.last_date + ' · 补 ' + (m.dates || []).length + ' 日' : '无增量') : '未更新'}`
        + `（基线 ${m.base_max_date}）`;
    } catch (e) { const el = $('gset-eltdx-range'); if (el) el.textContent = 'eltdx：加载失败'; }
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

  function clampFab(el, x, y) {
    const r = el.getBoundingClientRect();
    const maxX = Math.max(4, window.innerWidth - r.width - 4);
    const maxY = Math.max(4, window.innerHeight - r.height - 4);
    return [Math.min(Math.max(4, x), maxX), Math.min(Math.max(4, y), maxY)];
  }
  function restoreFabPos(el) {
    try {
      const p = JSON.parse(localStorage.getItem(KEY_FAB_POS) || 'null');
      if (p && isFinite(p.x) && isFinite(p.y)) {
        const [x, y] = clampFab(el, p.x, p.y);
        el.style.left = x + 'px'; el.style.top = y + 'px';
        el.style.right = 'auto'; el.style.bottom = 'auto';
      }
    } catch (e) {}
  }
  function bindFabDrag(el) {
    let dragging = false, moved = false, sx = 0, sy = 0, ox = 0, oy = 0;
    el.addEventListener('pointerdown', e => {
      if (e.pointerType === 'mouse' && e.button !== 0) return;
      dragging = true; moved = false; el._dragMoved = false;
      sx = e.clientX; sy = e.clientY;
      const r = el.getBoundingClientRect(); ox = r.left; oy = r.top;
      try { el.setPointerCapture(e.pointerId); } catch (err) {}
    });
    el.addEventListener('pointermove', e => {
      if (!dragging) return;
      const dx = e.clientX - sx, dy = e.clientY - sy;
      if (!moved && Math.abs(dx) + Math.abs(dy) < 5) return;
      moved = true;
      const [x, y] = clampFab(el, ox + dx, oy + dy);
      el.style.left = x + 'px'; el.style.top = y + 'px';
      el.style.right = 'auto'; el.style.bottom = 'auto';
    });
    const end = e => {
      if (!dragging) return;
      dragging = false;
      try { el.releasePointerCapture(e.pointerId); } catch (err) {}
      if (moved) {
        el._dragMoved = true;
        const r = el.getBoundingClientRect();
        try { localStorage.setItem(KEY_FAB_POS, JSON.stringify({ x: Math.round(r.left), y: Math.round(r.top) })); } catch (err) {}
      }
    };
    el.addEventListener('pointerup', end);
    el.addEventListener('pointercancel', end);
    // 拖动结束的 click 不应触发打开设置
    el.addEventListener('click', e => {
      if (el._dragMoved) { e.preventDefault(); e.stopImmediatePropagation(); el._dragMoved = false; }
    }, true);
    window.addEventListener('resize', () => {
      const r = el.getBoundingClientRect();
      if (el.style.top) {
        const [x, y] = clampFab(el, r.left, r.top);
        el.style.left = x + 'px'; el.style.top = y + 'px';
      }
    });
  }

  function aiPayload() {
    return {
      provider: ($('gset-ai-provider').value || '').trim() || 'custom',
      baseUrl: ($('gset-ai-base').value || '').trim(),
      apiKey: ($('gset-ai-key').value || '').trim(),
      model: ($('gset-ai-model').value || '').trim()
    };
  }
  function aiStatus(text, bad) {
    const el = $('gset-ai-status'); if (!el) return;
    el.textContent = text || '';
    el.style.color = bad ? 'var(--bad, #ff7a7a)' : 'var(--dim)';
  }
  function setModelOptions(models, selected) {
    const sel = $('gset-ai-model'); if (!sel) return;
    const opts = ['<option value="">请选择模型</option>'];
    models.forEach(m => opts.push(`<option value="${String(m).replace(/"/g, '&quot;')}">${String(m)}</option>`));
    sel.innerHTML = opts.join('');
    if (selected && models.includes(selected)) sel.value = selected;
  }
  function loadAiConfigUI() {
    const cfg = getAiConfig();
    $('gset-ai-provider').value = cfg.provider;
    $('gset-ai-base').value = cfg.baseUrl;
    $('gset-ai-key').value = cfg.apiKey;
    const models = cfg.model ? [cfg.model] : [];
    setModelOptions(models, cfg.model);
    aiStatus(cfg.baseUrl ? (cfg.model ? '已保存配置' : '已保存地址与密钥；请获取并选择模型') : '');
    return cfg;
  }
  async function persistAiConfig(cfg) {
    if (!cfg.baseUrl || !cfg.apiKey) { aiStatus('请先填写基础 URL 与 API 密钥', true); return false; }
    saveAiConfig(cfg);
    try {
      const r = await fetch('/api/ai/config', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cfg)
      }).then(x => x.json());
      if (r && r.ok === false) throw new Error(r.message || '保存失败');
      aiStatus(cfg.model ? '已保存；条件选股将使用此配置' : '已保存；请获取并选择模型');
      return true;
    } catch (e) {
      aiStatus('保存失败：' + (e.message || '接口错误'), true);
      return false;
    }
  }
  function bindAiConfig() {
    loadAiConfigUI();
    $('gset-ai-models').onclick = async () => {
      const cfg = aiPayload();
      if (!cfg.baseUrl || !cfg.apiKey) { aiStatus('请先填写基础 URL 与 API 密钥', true); return; }
      aiStatus('正在从网关获取模型…');
      setModelOptions([], '');
      try {
        const r = await fetch('/api/ai/models', {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cfg)
        }).then(x => x.json());
        if (!r.ok) throw new Error(r.message || '获取模型失败');
        const models = Array.isArray(r.models) ? r.models : [];
        setModelOptions(models, cfg.model);
        aiStatus(`获取到 ${models.length} 个模型，请选择`);
      } catch (e) {
        setModelOptions(cfg.model ? [cfg.model] : [], cfg.model);
        aiStatus('获取模型失败：' + (e.message || '接口错误'), true);
      }
    };
    $('gset-ai-model').onchange = () => {
      const cfg = aiPayload();
      if (cfg.model) persistAiConfig(cfg);
    };
    $('gset-ai-save').onclick = () => persistAiConfig(aiPayload());
  }

  function isEmbedded() {
    try { return window.self !== window.top; } catch (e) { return true; }
  }

  function init() {
    if (inited) return;
    inited = true;
    // 模拟看板 iframe 内嵌态：全局设置入口由外壳页面唯一提供，
    // 不在 iframe 内重复渲染悬浮按钮/弹窗，避免左下角出现两个设置按钮。
    // GSettings 的读取型 API 仍然可用（localStorage 同源共享）。
    if (isEmbedded()) return;
    document.body.insertAdjacentHTML('beforeend', html());
    msgEl = $('gset-update-msg');
    restoreFabPos($('gset-fab'));
    bindFabDrag($('gset-fab'));
    $('gset-fab').onclick = () => {
      if ($('gset-fab')._dragMoved) { $('gset-fab')._dragMoved = false; return; }
      mask.classList.add('show'); applyThemeUI(); loadMeta();
    };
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
    const widths = getPoolWidths();
    document.querySelectorAll('.gset-pool-w').forEach(inp => {
      const mode = inp.dataset.mode;
      inp.value = widths[mode] == null ? '' : widths[mode];
      inp.onchange = e => {
        const raw = e.target.value.trim();
        if (raw === '') { savePoolWidth(mode, null); return emit(); }
        const v = Number(raw);
        if (!isFinite(v) || v < 84 || v > 600) { const cur = getPoolWidths()[mode]; e.target.value = cur == null ? '' : cur; return; }
        savePoolWidth(mode, Math.round(v));
        emit();
      };
    });
    $('gset-kline-theme').value = getKlineTheme();
    $('gset-kline-theme').onchange = e => {
      try { localStorage.setItem(KEY_KLINE_THEME, e.target.value); } catch (err) {}
      emit();
    };
    $('gset-kline-color').value = getKlineColorMode();
    $('gset-kline-color').onchange = e => {
      try { localStorage.setItem(KEY_KLINE_COLOR, e.target.value); } catch (err) {}
      emit();
    };
    // 未手动设置时保持空选（严格只列 5 档，不额外加“保持默认”选项），沿用现有默认显示数量
    const kc = getKlineCount();
    $('gset-kline-count').selectedIndex = kc == null ? -1 : KLINE_COUNT_OPTIONS.indexOf(kc);
    $('gset-kline-count').onchange = e => {
      const v = Number(e.target.value);
      if (KLINE_COUNT_OPTIONS.includes(v)) {
        try { localStorage.setItem(KEY_KLINE_COUNT, String(v)); } catch (err) {}
      } else {
        try { localStorage.removeItem(KEY_KLINE_COUNT); } catch (err) {}
      }
      emit();
    };
    // 未手动设置时保持空选（严格只列两档，不额外加“保持默认”选项），沿用页面现有默认复权
    const ka = getKlineAdj();
    $('gset-kline-adj').selectedIndex = ka == null ? -1 : (ka === 'forward' ? 0 : 1);
    $('gset-kline-adj').onchange = e => {
      const v = e.target.value;
      if (v === 'forward' || v === 'backward') {
        try { localStorage.setItem(KEY_KLINE_ADJ, v); } catch (err) {}
      } else {
        try { localStorage.removeItem(KEY_KLINE_ADJ); } catch (err) {}
      }
      emit();
    };
    $('gset-lhb-chk').checked = getShowLhb();
    $('gset-lhb-chk').onchange = e => {
      try { localStorage.setItem(KEY_LHB, e.target.checked ? '1' : '0'); } catch (err) {}
      emit();
    };
    const bindFlag = (id, key, getter) => {
      const el = $(id); if (!el) return;
      el.checked = getter ? getter() : _flag(key);
      el.onchange = e => { setFlag(key, e.target.checked); emit(); };
    };
    bindFlag('gset-tool-chk', KEY_TOOL, getToolEnabled);
    bindFlag('gset-readout-chk', KEY_READOUT, getShowReadout);
    bindFlag('gset-lhb-win-chk', KEY_LHB_WIN, getLhbWin);
    bindFlag('gset-lhb1-chk', KEY_LHB1, getShowLhb1);
    bindFlag('gset-lhb2-chk', KEY_LHB2, getShowLhb2);
    bindFlag('gset-max20-num-chk', KEY_MAX20_NUM, getShowMax20Num);
    bindFlag('gset-limitup-type-chk', KEY_LU_TYPE, getShowLimitupType);
    bindFlag('gset-score-top3-chk', KEY_SCORE_TOP3, getShowScoreTop3);
    // 同源 iframe 改动开关时同步设置弹窗复选框（storage 事件跨窗口，emit 仅本窗口）
    window.addEventListener('storage', e => {
      if (!e.key || !e.key.startsWith('gfx_')) return;
      const map = {
        [KEY_TOOL]: ['gset-tool-chk', getToolEnabled],
        [KEY_READOUT]: ['gset-readout-chk', getShowReadout],
        [KEY_LHB_WIN]: ['gset-lhb-win-chk', getLhbWin],
        [KEY_LHB]: ['gset-lhb-chk', getShowLhb],
        [KEY_LHB1]: ['gset-lhb1-chk', getShowLhb1],
        [KEY_LHB2]: ['gset-lhb2-chk', getShowLhb2],
        [KEY_MAX20_NUM]: ['gset-max20-num-chk', getShowMax20Num],
        [KEY_LU_TYPE]: ['gset-limitup-type-chk', getShowLimitupType],
        [KEY_SCORE_TOP3]: ['gset-score-top3-chk', getShowScoreTop3],
        [KEY_KLINE_ADJ]: ['gset-kline-adj', getKlineAdj],
      };
      const hit = map[e.key];
      if (!hit) return;
      const el = $(hit[0]);
      if (el && el.type === 'checkbox') el.checked = hit[1]();
      else if (hit[0] === 'gset-kline-adj' && el) {
        const ka = getKlineAdj(); el.selectedIndex = ka == null ? -1 : (ka === 'forward' ? 0 : 1);
      }
    });
    $('gset-quantdb-btn').onclick = () => startUpdate('quantdb');
    $('gset-lhb-btn').onclick = () => startUpdate('lhb');
    $('gset-ml-btn').onclick = () => startUpdate('mainline');
    $('gset-eltdx-btn').onclick = async () => {
      const planBox = $('gset-eltdx-plan'), btn = $('gset-eltdx-btn');
      btn.disabled = true;
      planBox.textContent = '正在探查 eltdx 待补信息…';
      try {
        const p = await fetch('/api/eltdx/plan').then(r => r.json());
        if (p.ok === false) { planBox.textContent = '探查失败：' + (p.message || '未知错误'); btn.disabled = false; return; }
        const dates = p.dates || [];
        const range = dates.length ? `${dates[0]} ~ ${dates[dates.length - 1]}` : '无待补日期';
        planBox.innerHTML = '';
        const info = document.createElement('div');
        info.textContent = `待补日期：${range}（${dates.length} 日）${p.refresh_date ? `｜刷新当前最新日期：${p.refresh_date}（按当日收盘重算）` : ''}｜涉及标的：${p.symbol_count} 只｜数据项：${(p.items || []).join('、')}｜预计待补记录：${p.pending_cells}｜跳过已有：${p.skipped_cells}｜基线最新：${p.base_max_date}｜eltdx 最新：${p.eltdx_max_date}`;
        const row = document.createElement('div'); row.className = 'gset-row';
        const ok = document.createElement('button'); ok.className = 'gset-act'; ok.textContent = '确认更新';
        const cancel = document.createElement('button'); cancel.className = 'gset-act'; cancel.textContent = '取消';
        row.append(ok, cancel); planBox.append(info, row);
        cancel.onclick = () => { planBox.textContent = '已取消更新'; btn.disabled = false; };
        ok.onclick = async () => {
          ok.disabled = true; cancel.disabled = true;
          planBox.textContent = '已确认，正在增量更新…';
          try {
            const r = await fetch('/api/eltdx/apply', {
              method: 'POST', headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ confirm: true })
            }).then(r => r.json());
            if (!r.ok) { planBox.textContent = r.message || '启动失败'; btn.disabled = false; return; }
            const tick = async () => {
              const s = await fetch('/api/eltdx/status').then(r => r.json());
              if (s.running) {
                const last = (s.log || []).slice(-1)[0] || '';
                planBox.textContent = '正在增量更新…' + (last ? '（' + last + '）' : '');
                setTimeout(tick, 1000); return;
              }
              planBox.textContent = s.last_ok ? 'eltdx 增量更新完成' : ('更新失败：' + (s.last_error || '未知错误'));
              const lr = s.last_result || {};
              if (lr.written) planBox.textContent += `｜写入 ${JSON.stringify(lr.written)}｜跳过 ${lr.skipped_rows || 0} 行`;
              btn.disabled = false; loadMeta();
            };
            tick();
          } catch (e) { planBox.textContent = '启动失败：' + e; btn.disabled = false; }
        };
      } catch (e) { planBox.textContent = '探查失败：' + e; btn.disabled = false; }
    };
    $('gset-integrity-btn').onclick = async () => {
      const box = $('gset-integrity-msg'); box.textContent = '正在检查数据完整性…';
      try {
        const r = await fetch('/api/eltdx/integrity', { method: 'POST' }).then(r => r.json());
        const issues = r.issues || [];
        const lines = [`检查范围：${r.latest_date || '-'}（基线 ${r.base_max_date || '-'}，总行数 ${r.total_rows || 0}）｜问题 ${issues.length} 项`];
        issues.slice(0, 30).forEach(x => {
          const extra = Object.entries(x).filter(([k]) => !['level', 'type'].includes(k))
            .map(([k, v]) => `${k}=${Array.isArray(v) ? v.slice(0, 5).join(',') : v}`).join(' ');
          lines.push(`[${x.level}] ${x.type} ${extra}`);
        });
        if (issues.length > 30) lines.push(`…其余 ${issues.length - 30} 项省略`);
        box.textContent = lines.join('\n');
      } catch (e) { box.textContent = '检查失败：' + e; }
    };
    bindPathSelects();
    bindAiConfig();
    syncAiConfig();
    applyThemeUI();
  }

  // 已保存的条件选股：用户命名 + 自然语言 + 编译后的结构化计划 + AI分析后的具体数据库查询公式
  // （同源 iframe 共享 localStorage）。快捷执行只 POST /api/sim/filter/run，不调用 AI、
  // 不重新解析自然语言，日期由调用方按当前 D 传入。
  // 展示层（已保存条件与股票池）统一只显示 name，不显示 query/formula/explain/id。
  const KEY_SAVED_FILTERS = 'gfx_saved_filters_v1';
  const MAX_SAVED_FILTERS = 30;
  function getSavedFilters() {
    let list = null;
    try { list = JSON.parse(localStorage.getItem(KEY_SAVED_FILTERS) || '[]'); } catch (e) {}
    if (!Array.isArray(list)) return [];
    return list.filter(x => x && typeof x.name === 'string' && x.name.trim()
      && typeof x.query === 'string' && x.query.trim() && x.plan && typeof x.plan === 'object')
      .map(x => ({ id: String(x.id || ''), name: x.name.trim(), query: x.query.trim(), plan: x.plan,
        explain: String(x.explain || ''), formula: String(x.formula || '') }));
  }
  function addSavedFilter(name, query, plan, explain) {
    const formula = arguments.length > 4 ? arguments[4] : '';
    const n = String(name || '').trim(), q = String(query || '').trim();
    if (!n || !q || !plan || typeof plan !== 'object') return null;
    const list = getSavedFilters().filter(x => x.name !== n && x.query !== q);
    const id = 'sf-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 7);
    const entry = { id, name: n, query: q, plan, explain: String(explain || ''),
      formula: String(formula || '') };
    list.unshift(entry);
    while (list.length > MAX_SAVED_FILTERS) list.pop();
    try { localStorage.setItem(KEY_SAVED_FILTERS, JSON.stringify(list)); } catch (e) {}
    return entry;
  }
  function getSavedFilter(id) { return getSavedFilters().find(x => x.id === id) || null; }
  function renameSavedFilter(id, name) {
    const n = String(name || '').trim();
    if (!n) return null;
    const list = getSavedFilters();
    const entry = list.find(x => x.id === id);
    if (!entry) return null;
    entry.name = n;
    try { localStorage.setItem(KEY_SAVED_FILTERS, JSON.stringify(list)); } catch (e) {}
    return entry;
  }
  function patchSavedFilter(id, patch) {
    const list = getSavedFilters();
    const entry = list.find(x => x.id === id);
    if (!entry) return null;
    if (patch && typeof patch === 'object') {
      if (typeof patch.plan === 'object' && patch.plan) entry.plan = patch.plan;
      if (typeof patch.formula === 'string' && patch.formula.trim()) entry.formula = patch.formula.trim();
      if (typeof patch.query === 'string' && patch.query.trim()) entry.query = patch.query.trim();
    }
    try { localStorage.setItem(KEY_SAVED_FILTERS, JSON.stringify(list)); } catch (e) {}
    return entry;
  }
  function removeSavedFilter(id) {
    const list = getSavedFilters().filter(x => x.id !== id);
    try { localStorage.setItem(KEY_SAVED_FILTERS, JSON.stringify(list)); } catch (e) {}
  }
  // 内联改名编辑器：两页「已保存条件」共用，编辑后由回调同步刷新股票池标题与所有条目。
  function makeRenameEditor(entry, onDone) {
    const wrap = document.createElement('span');
    const input = document.createElement('input');
    input.type = 'text'; input.maxLength = 40; input.value = entry.name; input.title = '编辑条件名称';
    input.style.cssText = 'width:110px;font-size:11px;padding:1px 4px;border:1px solid var(--accent,#22d3ee);border-radius:4px;background:var(--select-bg,#0b2140);color:var(--txt,#d7e9ff)';
    const ok = document.createElement('button'); ok.type = 'button'; ok.textContent = '✓'; ok.title = '保存名称';
    const cancel = document.createElement('button'); cancel.type = 'button'; cancel.textContent = '✕'; cancel.title = '取消';
    const btnCss = 'border:0;background:transparent;color:var(--accent,#22d3ee);cursor:pointer;padding:0 2px;font-size:11px;line-height:1';
    ok.style.cssText = btnCss; cancel.style.cssText = btnCss;
    const commit = () => {
      const n = input.value.trim();
      if (!n) { input.focus(); return; }
      onDone(renameSavedFilter(entry.id, n) || null);
    };
    ok.onclick = commit;
    cancel.onclick = () => onDone(null);
    input.onkeydown = e => {
      e.stopPropagation();
      if (e.key === 'Enter') { e.preventDefault(); commit(); }
      else if (e.key === 'Escape') { e.preventDefault(); onDone(null); }
    };
    wrap.append(input, ok, cancel);
    setTimeout(() => { input.focus(); input.select(); }, 0);
    return wrap;
  }
  // 读取该保存条件已有的分析记录；未持久化具体数据库查询公式时，
  // 优先由已保存 plan 渲染，缺失 plan 才复用现有条件选股 AI 分析链路生成后回填，绝不替换近似字段。
  async function ensureSavedFormula(entry, dt) {
    if (!entry) return '';
    // 已保存条件点击 chip 按当前查看日期重筛；对应的数据库公式也须锚定同一日期，
    // 否则公式会一直查保存当天的旧股票，与 chip 结果不一致。仅重绑锚点日，
    // 不改动条件表达式/字段/排序/上限，也不改写 localStorage 中的原保存记录；
    // 用户手动编辑公式里的日期后直接执行编辑后的公式，仍以手写日期为准。
    const rebind = f => String(f || '').replace(/CAST\('\d{4}-\d{2}-\d{2}' AS DATE\)/g,
      "CAST('" + dt + "' AS DATE)");
    if (entry.formula) return dt ? rebind(entry.formula) : entry.formula;
    const post = async (url, body) => {
      const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body) });
      const j = await r.json().catch(() => ({}));
      if (!r.ok || !j.ok) throw new Error(j.message || ('请求失败：HTTP ' + r.status));
      return j;
    };
    let data;
    if (entry.plan && typeof entry.plan === 'object') {
      data = await post('/api/sim/filter/formula', {
        plan: entry.plan, dt: dt || ''
      });
    } else {
      data = await post('/api/sim/filter/plan', { query: entry.query, dt: dt || '' });
    }
    const patch = { formula: data.formula || '' };
    if (!entry.plan && data.plan && typeof data.plan === 'object') patch.plan = data.plan;
    const updated = patchSavedFilter(entry.id, patch);
    const base = (updated && updated.formula) || patch.formula;
    return dt ? rebind(base) : base;
  }
  window.GSavedFilters = { all: getSavedFilters, add: addSavedFilter, get: getSavedFilter,
    rename: renameSavedFilter, patch: patchSavedFilter, remove: removeSavedFilter,
    ensureFormula: ensureSavedFormula, makeRenameEditor, KEY: KEY_SAVED_FILTERS };

  window.GSettings = { init, getPoolMode, hasCustomPoolMode, getPoolWidths, getPoolWidth, getShowLhb, getShowReadout, getShowLhb1, getShowLhb2, getShowMax20Num, getShowLimitupType, getShowScoreTop3,
    getToolEnabled, setToolEnabled, getLhbWin, setLhbWin,
    getKlineTheme, getKlineColorMode, getKlineCount, getKlineAdj, getAiConfig, emit,
    open: () => { const m = $('gset-mask'); if (m) { m.classList.add('show'); applyThemeUI(); loadMeta(); } } };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
