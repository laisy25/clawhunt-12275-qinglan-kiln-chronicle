/* 一窑青花 · 2026 青岚八窑柴烧档案 — 交互、连续变形过渡、导出与无障碍
 *
 * 设计要点：
 *   - 96 个「窑×窑次」标记是唯一图元；五种视图只改变目标几何（树图格 / 流带竖签 / 期条 / 温点 / 成色点）。
 *   - 切换视图、窑次或窑口时，从当前插值状态连续过渡到目标布局（600 / 420 / 260ms，easeOutCubic）；
 *     过渡中途再次切换从当前帧重入；窑火飘带的 d 每帧由当前标记上下沿重建。
 *   - 所有 96 枚标记在五视图恒可见：窑口选中时非选中窑压到 0.18；当前窑次以墨线描边。
 *   - prefers-reduced-motion: reduce 时切换瞬时（0ms）；播放仍按 1200ms 推进。
 */
(function () {
  'use strict';

  var E = window.StoryEngine;
  var SVGNS = 'http://www.w3.org/2000/svg';
  var $ = function (sel, root) { return (root || document).querySelector(sel); };
  var $$ = function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };

  var C = {
    ink: '#221F1B',
    muted: '#7C7363',
    grid: 'rgba(27,42,74,0.10)',
    gridSoft: 'rgba(27,42,74,0.07)',
    cobalt: '#1B2F5E',
    seal: '#B23A2B',
    bandFill: 'rgba(31,62,140,0.07)',
    bandStroke: 'rgba(31,62,140,0.16)',
    paper: '#FBF8F1',
    card: '#FFFDF8',
    ring: '#1F1D1A'
  };
  var FONT_BODY = "'Noto Sans SC','Microsoft YaHei','PingFang SC','Hiragino Sans GB','Segoe UI',sans-serif";
  var FONT_DISPLAY = "'Noto Serif SC','Songti SC','STSong','SimSun','Source Han Serif SC',serif";
  var FONT_NUM = "'Bahnschrift','DIN Alternate','Segoe UI',system-ui,sans-serif";
  var TABLE_HEADERS = ['窑口', '窑次', '开窑日', '烧成(天)', '火温(℃)', '松柴(kg)', '装烧(件)', '成品(件)', '成品率(%)', '精品(件)', '精品率(%)', '单件柴耗', '离群'];

  var model = null;
  var state = { view: 'kiln', month: 1, kiln: '' };
  var reduced = false;
  var playing = false;
  var speed = 1;
  var timer = null;
  var W = 960;
  var H = 470;
  var compact = false;
  var layoutsByView = {};
  var cur = null;
  var anim = null;
  var animating = false;
  var toastTimer = null;
  var markEls = {};
  var ribbonEls = {};
  var legendEls = {};
  var tabEls = {};
  var monthEls = {};
  var dom = {};

  function f(n) { return (Math.round(n * 100) / 100).toString(); }
  function f3(n) { return (Math.round(n * 1000) / 1000).toString(); }
  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }
  function lerp(a, b, t) { return a + (b - a) * t; }

  /* ------------------------------ 初始化 ------------------------------ */

  function init() {
    model = E.buildModel(window.STORY_DATA);
    state = E.parseHash(location.hash, model);
    reduced = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
    cacheDom();
    buildBand();
    buildRibbons();
    buildMarks();
    buildLegend();
    buildTable();
    fillKpis();
    measureAndRebuild();
    bindEvents();
    applyStateChrome();
    updatePlayButton();
    updateLive();
    document.body.dataset.ready = 'true';
  }

  function cacheDom() {
    dom.wrap = $('[data-testid="chart-wrap"]');
    dom.svg = $('#chart');
    dom.staticHost = $('#static-layers');
    dom.bandLayer = $('#band-layer');
    dom.ribbonLayer = $('#ribbon-layer');
    dom.markLayer = $('#mark-layer');
    dom.labelLayer = $('#label-layer');
    dom.tooltip = $('[data-testid="tooltip"]');
    dom.title = $('[data-testid="chart-title"]');
    dom.eyebrow = $('[data-testid="view-eyebrow"]');
    dom.subtitle = $('[data-testid="view-subtitle"]');
    dom.hint = $('[data-testid="view-hint"]');
    dom.insight = $('[data-testid="insight"]');
    dom.live = $('[data-testid="live-status"]');
    dom.legend = $('[data-testid="legend"]');
    dom.kilnDetail = $('[data-testid="kiln-detail"]');
    dom.kilnChip = $('[data-testid="kiln-chip"]');
    dom.play = $('[data-testid="play-toggle"]');
    dom.speed = $('[data-testid="speed-select"]');
    dom.linkStatus = $('[data-testid="link-status"]');
    dom.toast = $('[data-testid="toast"]');
    dom.tableToggle = $('[data-testid="table-toggle"]');
    dom.tableWrap = $('[data-testid="data-table-wrap"]');
    dom.tableBody = $('[data-testid="table-body"]');
    dom.chartDesc = $('#chart-desc');
    dom.staticLayers = {};
    $$('[data-testid="view-tab"]').forEach(function (el) { tabEls[el.dataset.view] = el; });
    $$('[data-testid="month-btn"]').forEach(function (el) { monthEls[Number(el.dataset.month)] = el; });
  }

  /* ------------------------------ 静态层与图元 ------------------------------ */

  function staticMarkup(view, axes, opts) {
    opts = opts || {};
    var isCompact = !!opts.compact;
    var exp = !!opts.exportMode;
    var fsCap = exp ? 13 : (isCompact ? 9.5 : 11);
    var fsTick = exp ? 12 : (isCompact ? 9 : 10.5);
    var fsRow = exp ? 13 : (isCompact ? 10 : 11.5);
    var fsNote = exp ? 12 : (isCompact ? 9 : 10.5);
    var fsGroup = exp ? 14 : (isCompact ? 9.5 : 12.5);
    var p = axes.plot;
    var out = [];
    function line(x1, y1, x2, y2, stroke, dash, extra) {
      out.push('<line x1="' + f(x1) + '" y1="' + f(y1) + '" x2="' + f(x2) + '" y2="' + f(y2) + '" stroke="' + (stroke || C.grid) + '" stroke-width="1"' + (dash ? ' stroke-dasharray="' + dash + '"' : '') + (extra || '') + '/>');
    }
    function text(x, y, s, o) {
      o = o || {};
      out.push('<text x="' + f(x) + '" y="' + f(y) + '" fill="' + (o.fill || C.muted) + '" font-size="' + (o.size || fsTick) + '"' +
        (o.anchor ? ' text-anchor="' + o.anchor + '"' : '') + (o.weight ? ' font-weight="' + o.weight + '"' : '') +
        (o.opacity ? ' opacity="' + o.opacity + '"' : '') +
        (o.testid ? ' data-testid="' + o.testid + '"' : '') + (o.attrs || '') + '>' + esc(s) + '</text>');
    }
    if (view === 'kiln') {
      axes.panels.forEach(function (panel) {
        var k = model.kilnById[panel.kiln];
        out.push('<circle cx="' + f(panel.x + (isCompact ? 3 : 4)) + '" cy="' + f(panel.y - (isCompact ? 9 : 11)) + '" r="' + (isCompact ? 2.2 : 3) + '" fill="' + k.color + '"/>');
        text(panel.x + (isCompact ? 8 : 11), panel.y - (isCompact ? 6 : 7), panel.label,
          { size: fsGroup, weight: 700, fill: C.ink, testid: 'group-label', attrs: ' data-kiln="' + panel.kiln + '"' });
      });
    } else if (view === 'smoke') {
      text(p.x0, p.y0 - 12, '成品件数（件）· 带序 K1→K8 自下而上 · 中线居中', { size: fsCap, fill: C.muted });
      axes.months.forEach(function (mo) {
        if (!isCompact) text(mo.x, mo.topY - 7, E.fmtInt(mo.total), { size: fsNote, fill: C.muted, anchor: 'middle', testid: 'month-total', attrs: ' data-month="' + mo.m + '"' });
        text(mo.x, p.y1 + (isCompact ? 15 : 19), isCompact ? String(mo.m) : (mo.m + '月'), { size: fsTick, fill: C.muted, anchor: 'middle', testid: 'month-tick', attrs: ' data-month="' + mo.m + '"' });
      });
    } else if (view === 'cycle') {
      axes.boundaries.forEach(function (bx, i) {
        line(bx, p.y0 - 3, bx, p.y1, C.grid, '', ' data-testid="cycle-boundary" data-index="' + i + '"');
      });
      axes.months.forEach(function (mo) {
        text(mo.x, p.y0 - 8, isCompact ? String(mo.m) : (mo.m + '月'), { size: fsTick, fill: C.muted, anchor: 'middle', testid: 'month-tick', attrs: ' data-month="' + mo.m + '"' });
      });
      axes.rows.forEach(function (r) {
        var k = model.kilnById[r.kiln];
        text(p.x0 - 8, r.y + 4, isCompact ? k.short : (k.short + '窑'), { size: fsRow, fill: C.ink, anchor: 'end', weight: 600, testid: 'row-label', attrs: ' data-kiln="' + r.kiln + '"' });
      });
    } else if (view === 'heat') {
      axes.ridges.forEach(function (rd) {
        var k = model.kilnById[rd.kiln];
        var d = 'M' + f(p.x0) + ' ' + f(rd.baseY);
        rd.pts.forEach(function (pt) { d += ' L' + f(pt.x) + ' ' + f(rd.baseY - pt.h); });
        d += ' L' + f(p.x1) + ' ' + f(rd.baseY) + ' Z';
        out.push('<path d="' + d + '" fill="' + k.color + '" fill-opacity="0.21" stroke="' + k.color + '" stroke-opacity="0.78" stroke-width="' + (exp ? 1.5 : 1.2) + '" stroke-linejoin="round" data-testid="ridge" data-kiln="' + rd.kiln + '" data-samples="' + rd.pts.length + '" data-peak-t="' + f(rd.peakT) + '" data-peak-x="' + f(rd.peakX) + '" data-top="' + f(rd.topY) + '" data-base="' + f(rd.baseY) + '"/>');
      });
      axes.ticks.forEach(function (t) {
        line(t.x, p.y0, t.x, p.y1, C.grid);
        text(t.x, p.y1 + (isCompact ? 15 : 18), t.label, { size: fsTick, fill: C.muted, anchor: 'middle', testid: 'temp-tick' });
      });
      text(p.x0, p.y0 - 12, isCompact ? '最高火温（℃）· 核密度带宽 5℃' : '最高火温（℃）· 山脊 = 12 窑次高斯核密度（带宽 5℃）', { size: fsCap, fill: C.muted });
      text(p.x1, p.y0 - 12, isCompact ? ('最高 ' + E.fmtTemp(model.totals.maxTemp) + ' 并列') : axes.note, { size: fsNote, fill: C.seal, anchor: 'end', weight: 600, testid: 'heat-note' });
      axes.rows.forEach(function (r) {
        var k = model.kilnById[r.kiln];
        text(p.x0 - 8, r.y + 4, k.short, { size: fsRow, fill: C.ink, anchor: 'end', weight: 600, testid: 'row-label', attrs: ' data-kiln="' + r.kiln + '"' });
      });
    } else if (view === 'grade') {
      axes.ticks.forEach(function (t) {
        line(t.x, p.y0, t.x, p.y1, C.grid);
        text(t.x, p.y1 + (isCompact ? 15 : 18), t.label, { size: fsTick, fill: C.muted, anchor: 'middle', testid: 'yield-tick' });
      });
      axes.boxes.forEach(function (b) {
        var k = model.kilnById[b.kiln];
        var top = b.boxCy - b.boxH / 2;
        var bot = b.boxCy + b.boxH / 2;
        var sw = exp ? 1.8 : 1.5;
        out.push('<g data-testid="box" data-kiln="' + b.kiln + '" data-q1="' + f(b.q1) + '" data-med="' + f(b.med) + '" data-q3="' + f(b.q3) + '" data-low="' + f(b.low) + '" data-high="' + f(b.high) + '" data-outliers="' + b.outliers + '">');
        out.push('<line x1="' + f(b.xLow) + '" y1="' + f(b.boxCy) + '" x2="' + f(b.xHigh) + '" y2="' + f(b.boxCy) + '" stroke="' + k.color + '" stroke-width="' + sw + '" stroke-opacity="0.82"/>');
        out.push('<line x1="' + f(b.xLow) + '" y1="' + f(top) + '" x2="' + f(b.xLow) + '" y2="' + f(bot) + '" stroke="' + k.color + '" stroke-width="' + sw + '" stroke-opacity="0.82"/>');
        out.push('<line x1="' + f(b.xHigh) + '" y1="' + f(top) + '" x2="' + f(b.xHigh) + '" y2="' + f(bot) + '" stroke="' + k.color + '" stroke-width="' + sw + '" stroke-opacity="0.82"/>');
        out.push('<rect data-testid="box-rect" x="' + f(b.xQ1) + '" y="' + f(top) + '" width="' + f(Math.max(0.5, b.xQ3 - b.xQ1)) + '" height="' + f(b.boxH) + '" rx="2" fill="' + k.color + '" fill-opacity="0.18" stroke="' + k.color + '" stroke-width="' + (exp ? 1.5 : 1.3) + '"/>');
        out.push('<line data-testid="box-median" x1="' + f(b.xMed) + '" y1="' + f(top - 2) + '" x2="' + f(b.xMed) + '" y2="' + f(bot + 2) + '" stroke="' + k.color + '" stroke-width="' + (exp ? 2.6 : 2.2) + '"/>');
        out.push('</g>');
      });
      text(p.x0, p.y0 - 12, isCompact ? '成品率（%）· 箱体 Q1–Q3 · 须线 1.5×IQR' : '成品率（%）· 箱体 Q1–Q3 · 竖线中位数 · 须线 1.5×IQR · 墨圈为离群窑次', { size: fsCap, fill: C.muted });
      axes.boxes.forEach(function (b) {
        var k = model.kilnById[b.kiln];
        text(p.x0 - 8, (b.boxCy + b.stripCy) / 2 + 4, k.short, { size: fsRow, fill: C.ink, anchor: 'end', weight: 600, testid: 'row-label', attrs: ' data-kiln="' + b.kiln + '"' });
      });
    }
    return out.join('');
  }

  function buildStaticLayers() {
    dom.staticHost.innerHTML = '';
    dom.staticLayers = {};
    E.VIEWS.forEach(function (v) {
      var g = document.createElementNS(SVGNS, 'g');
      g.setAttribute('class', 'static-layer');
      g.setAttribute('data-view', v);
      g.setAttribute('data-testid', 'static-' + v);
      g.innerHTML = staticMarkup(v, layoutsByView[v].axes, { compact: compact, exportMode: false });
      dom.staticHost.appendChild(g);
      dom.staticLayers[v] = g;
    });
  }

  function buildBand() {
    dom.bandLayer.innerHTML = '';
    var rect = document.createElementNS(SVGNS, 'rect');
    rect.setAttribute('class', 'month-band');
    rect.setAttribute('data-testid', 'month-band');
    rect.setAttribute('rx', '10');
    rect.setAttribute('fill', C.bandFill);
    rect.setAttribute('stroke', 'none');
    rect.setAttribute('aria-hidden', 'true');
    dom.bandLayer.appendChild(rect);
    dom.band = rect;
  }

  function buildRibbons() {
    dom.ribbonLayer.innerHTML = '';
    ribbonEls = {};
    model.kilns.forEach(function (k) {
      var el = document.createElementNS(SVGNS, 'path');
      el.setAttribute('class', 'kiln-ribbon');
      el.setAttribute('data-testid', 'kiln-ribbon');
      el.setAttribute('data-kiln', k.id);
      el.setAttribute('fill', k.color);
      el.setAttribute('stroke', 'none');
      el.setAttribute('aria-hidden', 'true');
      dom.ribbonLayer.appendChild(el);
      ribbonEls[k.id] = el;
    });
  }

  function buildMarks() {
    dom.markLayer.innerHTML = '';
    markEls = {};
    model.rows.forEach(function (row) {
      var el = document.createElementNS(SVGNS, 'path');
      el.setAttribute('class', 'mark');
      el.setAttribute('data-testid', 'mark');
      el.setAttribute('data-key', row.key);
      el.setAttribute('data-kiln', row.kiln_id);
      el.setAttribute('data-month', String(row.firing_no));
      el.setAttribute('fill', row.kiln.color);
      el.setAttribute('stroke', 'none');
      el.setAttribute('stroke-width', '0');
      el.setAttribute('aria-hidden', 'true');
      el.addEventListener('pointerenter', onMarkEnter);
      el.addEventListener('pointermove', onMarkMove);
      el.addEventListener('pointerleave', onMarkLeave);
      el.addEventListener('click', onMarkClick);
      dom.markLayer.appendChild(el);
      markEls[row.key] = el;
    });
  }

  function buildLegend() {
    dom.legend.innerHTML = '';
    legendEls = {};
    model.kilns.forEach(function (k) {
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'legend-item';
      btn.setAttribute('data-testid', 'legend-item');
      btn.setAttribute('data-kiln', k.id);
      btn.setAttribute('aria-pressed', 'false');
      btn.innerHTML = '<span class="swatch c-' + k.id + '" aria-hidden="true"></span><span class="legend-name">' + esc(k.name) + '</span>';
      btn.title = k.name + ' · ' + k.type + ' · 成品 ' + E.fmtInt(model.kilnStats[k.id].totalGood) + ' 件 · 窑榜第 ' + model.kilnStats[k.id].rank + ' 名';
      btn.addEventListener('click', function () { toggleKiln(k.id); });
      dom.legend.appendChild(btn);
      legendEls[k.id] = btn;
    });
  }

  function tableRowHtml(r) {
    return '<tr data-key="' + r.key + '" data-kiln="' + r.kiln_id + '" data-month="' + r.firing_no + '">' +
      '<td>' + esc(r.kiln.name) + '</td><td>第 ' + r.firing_no + ' 窑</td><td>' + r.start_date + '</td>' +
      '<td class="num">' + r.fire_days + '</td><td class="num">' + r.peak_temp_c + '</td><td class="num">' + E.fmtInt(r.firewood_kg) + '</td>' +
      '<td class="num">' + E.fmtInt(r.loaded_pieces) + '</td><td class="num">' + E.fmtInt(r.good_pieces) + '</td>' +
      '<td class="num">' + r.yield_pct.toFixed(1) + '</td><td class="num">' + E.fmtInt(r.special_pieces) + '</td>' +
      '<td class="num">' + r.special_pct.toFixed(1) + '</td><td class="num">' + r.wood_per_piece.toFixed(1) + '</td>' +
      '<td class="' + (r.outlier ? 'is-outlier' : '') + '">' + (r.outlier ? '是' : '否') + '</td></tr>';
  }

  function buildTable() {
    var thead = dom.tableBody.parentNode.querySelector('thead tr');
    thead.innerHTML = TABLE_HEADERS.map(function (h) { return '<th scope="col">' + esc(h) + '</th>'; }).join('');
    var rows = [];
    model.kilns.forEach(function (k) {
      model.byKiln[k.id].forEach(function (r) { rows.push(tableRowHtml(r)); });
    });
    dom.tableBody.innerHTML = rows.join('');
  }

  function fillKpis() {
    var t = model.totals;
    var zeroSpecial = model.rows.filter(function (r) { return r.special_pieces === 0; }).length;
    $('[data-testid="kpi-good"]').textContent = E.fmtInt(t.good) + ' 件';
    $('[data-testid="kpi-good-sub"]').textContent = '8 窑 × 12 窑次 · 装烧 ' + E.fmtInt(t.loaded) + ' 件';
    $('[data-testid="kpi-yield"]').textContent = E.fmtPct(t.weightedYield);
    $('[data-testid="kpi-yield-sub"]').textContent = '加权：成品 ' + E.fmtInt(t.good) + ' ÷ 装烧 ' + E.fmtInt(t.loaded);
    $('[data-testid="kpi-special"]').textContent = E.fmtInt(t.special) + ' 件';
    $('[data-testid="kpi-special-sub"]').textContent = '精品率 ' + E.fmtPct(t.weightedSpecial) + ' · ' + zeroSpecial + ' 窑次无精品';
    $('[data-testid="kpi-wood"]').textContent = t.weightedWood.toFixed(1) + ' kg';
    $('[data-testid="kpi-wood-sub"]').textContent = '单件柴耗 · 松柴 ' + E.fmtInt(t.firewood) + ' kg';
    $('[data-testid="kpi-temp"]').textContent = E.fmtTemp(t.maxTemp);
    $('[data-testid="kpi-temp-sub"]').textContent = t.maxTempRows.map(function (r) {
      return r.kiln.name + ' ' + E.MONTH_NAMES[r.firing_no - 1];
    }).join(' · ') + ' 并列';
    $('[data-testid="kpi-champ"]').textContent = t.champion.name;
    $('[data-testid="kpi-champ-sub"]').textContent = '成品 ' + E.fmtInt(model.kilnStats[t.champion.id].totalGood) + ' 件 · 窑榜第 1';
  }

  /* ------------------------------ 布局与动画 ------------------------------ */

  function measureAndRebuild() {
    if (anim && anim.raf) cancelAnimationFrame(anim.raf);
    anim = null;
    animating = false;
    document.body.dataset.animating = 'false';
    var w = Math.round(dom.wrap.clientWidth || 960);
    if (w < 280) w = 280;
    W = w;
    compact = W < E.COMPACT_BREAKPOINT;
    H = compact ? E.H_COMPACT : E.H_DESKTOP;
    dom.svg.setAttribute('width', W);
    dom.svg.setAttribute('height', H);
    dom.svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H);
    layoutsByView = {};
    E.VIEWS.forEach(function (v) {
      layoutsByView[v] = E.layout(model, { view: v, month: state.month, kiln: state.kiln }, W, H, { compact: compact });
    });
    buildStaticLayers();
    var target = computeLayout();
    cur = cloneAnim(target);
    document.body.dataset.animT = '1';
    applyCur();
  }

  function computeLayout() {
    return E.layout(model, state, W, H, { compact: compact });
  }

  function cloneAnim(layout) {
    var out = { marks: {}, band: {}, viewOpacity: {}, ribbonOpacity: {} };
    Object.keys(layout.marks).forEach(function (k) {
      var m = layout.marks[k];
      out.marks[k] = { x: m.x, y: m.y, w: m.w, h: m.h, r: m.r, opacity: m.opacity };
    });
    ['x', 'y', 'w', 'h', 'opacity'].forEach(function (k) { out.band[k] = layout.band[k]; });
    E.VIEWS.forEach(function (v) { out.viewOpacity[v] = layout.viewOpacity[v]; });
    model.kilns.forEach(function (k) { out.ribbonOpacity[k.id] = layout.ribbonOpacity[k.id] || 0; });
    return out;
  }

  function lerpAnim(a, b, t) {
    var out = { marks: {}, band: {}, viewOpacity: {}, ribbonOpacity: {} };
    Object.keys(b.marks).forEach(function (k) {
      var m0 = a.marks[k] || b.marks[k];
      var m1 = b.marks[k];
      out.marks[k] = {
        x: lerp(m0.x, m1.x, t), y: lerp(m0.y, m1.y, t), w: lerp(m0.w, m1.w, t),
        h: lerp(m0.h, m1.h, t), r: lerp(m0.r, m1.r, t), opacity: lerp(m0.opacity, m1.opacity, t)
      };
    });
    ['x', 'y', 'w', 'h', 'opacity'].forEach(function (k) { out.band[k] = lerp(a.band[k], b.band[k], t); });
    E.VIEWS.forEach(function (v) { out.viewOpacity[v] = lerp(a.viewOpacity[v], b.viewOpacity[v], t); });
    model.kilns.forEach(function (k) { out.ribbonOpacity[k.id] = lerp(a.ribbonOpacity[k.id], b.ribbonOpacity[k.id], t); });
    return out;
  }

  function markStrokeStyle(row) {
    var st = 'none';
    var sw = 0;
    if (state.view === 'grade' && row.outlier) { st = C.ring; sw = 1.3; }
    if (row.firing_no === state.month) { st = C.ring; sw = state.view === 'kiln' ? 1.8 : 2; }
    return { stroke: st, width: sw };
  }

  function applyCur() {
    var c = cur;
    if (!c) return;
    E.VIEWS.forEach(function (v) {
      var g = dom.staticLayers[v];
      if (g) {
        g.setAttribute('opacity', f(c.viewOpacity[v]));
        g.setAttribute('data-visible', c.viewOpacity[v] > 0.5 ? 'true' : 'false');
      }
    });
    model.rows.forEach(function (row) {
      var el = markEls[row.key];
      var m = c.marks[row.key];
      if (!el || !m) return;
      var st = markStrokeStyle(row);
      var sel = state.kiln === row.kiln_id;
      el.setAttribute('d', E.markPath(m.x, m.y, m.w, m.h, m.r));
      el.setAttribute('opacity', f(m.opacity));
      el.setAttribute('stroke', st.stroke);
      el.setAttribute('stroke-width', String(st.width));
      el.setAttribute('data-x', f(m.x));
      el.setAttribute('data-y', f(m.y));
      el.setAttribute('data-w', f(m.w));
      el.setAttribute('data-h', f(m.h));
      el.setAttribute('data-r', f(m.r));
      el.setAttribute('data-cx', f(m.x + m.w / 2));
      el.setAttribute('data-cy', f(m.y + m.h / 2));
      el.setAttribute('data-opacity', f(m.opacity));
      el.setAttribute('data-visible', m.opacity > 0.01 ? 'true' : 'false');
      el.setAttribute('data-selected', sel ? 'true' : 'false');
      el.setAttribute('data-month-active', row.firing_no === state.month ? 'true' : 'false');
      el.setAttribute('data-outlier', row.outlier ? 'true' : 'false');
      el.setAttribute('data-outlined', st.stroke !== 'none' ? 'true' : 'false');
    });
    model.kilns.forEach(function (k) {
      var el = ribbonEls[k.id];
      if (!el) return;
      var op = c.ribbonOpacity[k.id] || 0;
      el.setAttribute('d', op > 0.004 ? E.ribbonPath(model, c.marks, k.id) : '');
      el.setAttribute('opacity', f(op));
      el.setAttribute('data-visible', op > 0.02 ? 'true' : 'false');
      el.setAttribute('data-points', '12');
    });
    if (dom.band) {
      dom.band.setAttribute('x', f(c.band.x));
      dom.band.setAttribute('y', f(c.band.y));
      dom.band.setAttribute('width', f(c.band.w));
      dom.band.setAttribute('height', f(c.band.h));
      dom.band.setAttribute('opacity', f(c.band.opacity));
      dom.band.setAttribute('data-opacity', f(c.band.opacity));
      dom.band.setAttribute('data-visible', c.band.opacity > 0.5 ? 'true' : 'false');
    }
  }

  function startAnim(from, to, duration) {
    if (anim && anim.raf) cancelAnimationFrame(anim.raf);
    anim = null;
    if (duration <= 0) {
      cur = to;
      animating = false;
      document.body.dataset.animating = 'false';
      document.body.dataset.animT = '1';
      applyCur();
      updateLive();
      return;
    }
    animating = true;
    document.body.dataset.animating = 'true';
    document.body.dataset.animT = '0';
    applyCur();
    var t0 = (window.performance && performance.now) ? performance.now() : Date.now();
    function frame(now) {
      var t = Math.min(1, Math.max(0, (now - t0) / duration));
      var e = 1 - Math.pow(1 - t, 3);
      document.body.dataset.animT = String(Math.round(e * 10000) / 10000);
      cur = lerpAnim(from, to, e);
      applyCur();
      if (t < 1) {
        anim.raf = requestAnimationFrame(frame);
      } else {
        cur = to;
        anim = null;
        animating = false;
        document.body.dataset.animating = 'false';
        document.body.dataset.animT = '1';
        applyCur();
        updateLive();
      }
    }
    anim = { raf: requestAnimationFrame(frame) };
  }

  function setState(patch, opts) {
    opts = opts || {};
    var prev = state;
    var next = Object.assign({}, state, patch);
    if (next.view === prev.view && next.month === prev.month && next.kiln === prev.kiln) return;
    state = next;
    applyStateChrome();
    if (playing && !opts.fromPlay && (next.month !== prev.month || next.view !== prev.view)) rescheduleTick();
    var target = computeLayout();
    var targetAnim = cloneAnim(target);
    var fromAnim = cloneAnim(cur);
    var duration;
    if (reduced) duration = 0;
    else if (opts.duration != null) duration = opts.duration;
    else if (next.view !== prev.view) duration = E.DURATION;
    else if (next.month !== prev.month) duration = E.DURATION_MONTH;
    else duration = E.DURATION_KILN;
    startAnim(fromAnim, targetAnim, duration);
  }

  /* ------------------------------ 文案与状态 ------------------------------ */

  function applyStateChrome() {
    document.body.dataset.view = state.view;
    document.body.dataset.month = String(state.month);
    document.body.dataset.kiln = state.kiln || '';
    E.VIEWS.forEach(function (v) {
      var el = tabEls[v];
      if (!el) return;
      var on = v === state.view;
      el.setAttribute('aria-selected', on ? 'true' : 'false');
      el.setAttribute('tabindex', on ? '0' : '-1');
      el.classList.toggle('is-active', on);
    });
    for (var m = 1; m <= 12; m += 1) {
      var el2 = monthEls[m];
      if (!el2) continue;
      var on2 = m === state.month;
      el2.setAttribute('aria-checked', on2 ? 'true' : 'false');
      el2.setAttribute('tabindex', on2 ? '0' : '-1');
      el2.classList.toggle('is-active', on2);
    }
    updateLegend();
    updateReadouts();
    updateLive();
    updateHash();
  }

  function updateLegend() {
    model.kilns.forEach(function (k) {
      var el = legendEls[k.id];
      if (!el) return;
      var on = state.kiln === k.id;
      el.setAttribute('aria-pressed', on ? 'true' : 'false');
      el.classList.toggle('is-active', on);
    });
  }

  function updateReadouts() {
    var m = state.month;
    var idx = E.VIEWS.indexOf(state.view);
    var mName = E.MONTH_NAMES[m - 1];
    dom.eyebrow.textContent = '视图 ' + (idx + 1) + ' / 5';
    dom.title.textContent = E.VIEW_LABELS[state.view] + ' · ' + mName + '（第 ' + m + ' 窑）';
    dom.subtitle.textContent = E.VIEW_SUBTITLES[state.view];
    dom.hint.textContent = E.VIEW_HINTS[state.view];
    var text = E.insight(model, state);
    dom.insight.textContent = text;
    if (dom.chartDesc) {
      dom.chartDesc.textContent = '当前：' + E.VIEW_LABELS[state.view] + '，' + mName + '（第 ' + m + ' 窑）' +
        (state.kiln ? '，已选 ' + model.kilnById[state.kiln].name : '，八窑全览') + '。' + text;
    }
    updateKilnDetail();
  }

  function updateKilnDetail() {
    var id = state.kiln || model.totals.champion.id;
    var s = E.kilnSummary(model, id);
    if (!s) return;
    var k = s.kiln;
    var best = s.bestFiring;
    dom.kilnDetail.dataset.kiln = id;
    dom.kilnChip.textContent = state.kiln ? '已选中' : '窑魁';
    dom.kilnChip.classList.toggle('is-selected', !!state.kiln);
    var rankText = '窑榜第 ' + s.rank + (s.tied ? '（并列）' : '');
    dom.kilnDetail.innerHTML =
      '<div class="kiln-head"><span class="swatch-lg c-' + k.id + '" aria-hidden="true"></span>' +
      '<span class="kiln-name">' + esc(k.name) + '</span>' +
      '<span class="kiln-type">' + esc(k.type) + ' · 始烧 ' + k.since + '</span>' +
      '<span class="kiln-rank">' + rankText + '</span></div>' +
      '<p class="kiln-line">窑主 <b>' + esc(k.master) + '</b> · 擅 <b>' + esc(k.specialty) + '</b> · 十二窑次成品 <b>' +
      E.fmtInt(s.totalGood) + '</b> 件（装烧 ' + E.fmtInt(s.totalLoaded) + ' 件）</p>' +
      '<dl class="kiln-stats">' +
      '<div><dt>加权成品率</dt><dd>' + E.fmtPct(s.weightedYield) + '</dd></div>' +
      '<div><dt>窑变精品</dt><dd>' + E.fmtInt(s.totalSpecial) + ' 件<em>' + E.fmtPct(s.weightedSpecial) + '</em></dd></div>' +
      '<div><dt>单件柴耗</dt><dd>' + s.weightedWood.toFixed(1) + ' kg<em>/件</em></dd></div>' +
      '<div><dt>最高火温</dt><dd>' + E.fmtTemp(s.tempMax) + '</dd></div>' +
      '<div><dt>成品率区间</dt><dd>' + s.yieldMin.toFixed(1) + '–' + s.yieldMax.toFixed(1) + '%</dd></div>' +
      '<div><dt>最佳窑次</dt><dd>' + E.MONTH_NAMES[best.firing_no - 1] + ' ' + best.yield_pct.toFixed(1) + '%</dd></div>' +
      '<div><dt>离群窑次</dt><dd>' + s.outlierCount + ' 次</dd></div>' +
      '<div><dt>成品件数</dt><dd>' + E.fmtInt(s.totalGood) + ' 件</dd></div>' +
      '<div><dt>松柴合计</dt><dd>' + E.fmtInt(s.totalFirewood) + ' kg</dd></div>' +
      '</dl>';
  }

  function updateLive() {
    if (!dom.live) return;
    var mName = E.MONTH_NAMES[state.month - 1];
    dom.live.textContent = '当前：' + E.VIEW_LABELS[state.view] + ' · ' + mName + '（第 ' + state.month + ' 窑）' +
      (state.kiln ? ' · 已选 ' + model.kilnById[state.kiln].name : ' · 八窑全览');
  }

  function updateHash() {
    var h = E.buildHash(state);
    if (location.hash !== h) {
      try { history.replaceState(null, '', h); } catch (e) { location.hash = h; }
    }
  }

  function setStatus(msg) {
    if (dom.linkStatus) dom.linkStatus.textContent = msg;
  }

  function showToast(msg) {
    if (!dom.toast) return;
    dom.toast.textContent = msg;
    dom.toast.hidden = false;
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { dom.toast.hidden = true; toastTimer = null; }, 2200);
  }

  /* ------------------------------ 交互 ------------------------------ */

  function toggleKiln(kid) {
    setState({ kiln: state.kiln === kid ? '' : kid });
  }

  function setMonth(month) {
    var n = ((month - 1 + 12) % 12) + 1;
    if (n === state.month) return;
    setState({ month: n });
  }

  function setView(view) {
    if (view === state.view) return;
    setState({ view: view });
  }

  function updatePlayButton() {
    if (!dom.play) return;
    dom.play.textContent = playing ? '⏸ 暂停' : '▶ 播放';
    dom.play.setAttribute('aria-pressed', playing ? 'true' : 'false');
    dom.play.classList.toggle('is-playing', playing);
    document.body.dataset.playing = playing ? 'true' : 'false';
  }

  function clearTick() {
    if (timer) { clearTimeout(timer); timer = null; }
  }

  function scheduleTick() {
    clearTick();
    if (!playing) return;
    var interval = reduced ? 1200 : Math.round(1400 / speed);
    timer = setTimeout(function () {
      timer = null;
      if (!playing) return;
      var next = (state.month % 12) + 1;
      setState({ month: next }, { fromPlay: true });
      scheduleTick();
    }, interval);
  }

  function rescheduleTick() {
    if (playing) scheduleTick();
  }

  function togglePlay() {
    playing = !playing;
    updatePlayButton();
    if (playing) scheduleTick(); else clearTick();
  }

  function onMarkEnter(ev) { showTooltip(ev.currentTarget.dataset.key, ev); }
  function onMarkMove(ev) { positionTooltip(ev); }
  function onMarkLeave() { hideTooltip(); }
  function onMarkClick(ev) {
    ev.stopPropagation();
    var key = ev.currentTarget.dataset.key;
    var row = model.rowByKey[key];
    if (!row) return;
    hideTooltip();
    if (state.kiln === row.kiln_id && state.month === row.firing_no) {
      setState({ kiln: '' });
    } else {
      setState({ kiln: row.kiln_id, month: row.firing_no });
    }
  }

  function tooltipHtml(key) {
    var r = model.rowByKey[key];
    if (!r) return '';
    return '<b>' + esc(r.kiln.name) + '</b> · ' + E.MONTH_NAMES[r.firing_no - 1] + '（第 ' + r.firing_no + ' 窑）<br>' +
      '开窑 ' + r.start_date + ' · 烧成 ' + r.fire_days + ' 天<br>' +
      '成品率 <b>' + E.fmtPct(r.yield_pct) + '</b> · 成品 ' + E.fmtInt(r.good_pieces) + ' / 装烧 ' + E.fmtInt(r.loaded_pieces) + ' 件<br>' +
      '最高火温 ' + E.fmtTemp(r.peak_temp_c) + ' · 松柴 ' + E.fmtInt(r.firewood_kg) + ' kg · 单件柴耗 ' + r.wood_per_piece.toFixed(1) + ' kg<br>' +
      '窑变精品 ' + E.fmtInt(r.special_pieces) + ' 件（精品率 ' + E.fmtPct(r.special_pct) + '）';
  }

  function showTooltip(key, ev) {
    if (!dom.tooltip) return;
    var html = tooltipHtml(key);
    if (!html) return;
    dom.tooltip.innerHTML = html;
    dom.tooltip.hidden = false;
    positionTooltip(ev);
  }

  function positionTooltip(ev) {
    if (!dom.tooltip || dom.tooltip.hidden) return;
    var rect = dom.wrap.getBoundingClientRect();
    var tw = dom.tooltip.offsetWidth || 240;
    var th = dom.tooltip.offsetHeight || 90;
    var x = ev.clientX - rect.left + 14;
    var y = ev.clientY - rect.top + 14;
    x = Math.max(6, Math.min(x, rect.width - tw - 6));
    y = Math.max(6, Math.min(y, rect.height - th - 6));
    dom.tooltip.style.left = x + 'px';
    dom.tooltip.style.top = y + 'px';
  }

  function hideTooltip() {
    if (dom.tooltip) dom.tooltip.hidden = true;
  }

  function copyLink() {
    var url = location.href;
    function ok() { setStatus('链接已复制：' + url); showToast('链接已复制'); }
    function fail() { setStatus('复制失败，请手动复制地址栏链接'); showToast('复制失败，请手动复制地址栏链接'); }
    function fallback() {
      try {
        var ta = document.createElement('textarea');
        ta.value = url;
        ta.setAttribute('readonly', '');
        ta.style.position = 'fixed';
        ta.style.left = '-9999px';
        ta.style.top = '0';
        document.body.appendChild(ta);
        ta.select();
        var okc = false;
        try { okc = document.execCommand('copy'); } catch (e) { okc = false; }
        document.body.removeChild(ta);
        if (okc) ok(); else fail();
      } catch (e) { fail(); }
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(url).then(ok, fallback);
    } else {
      fallback();
    }
  }

  function download(filename, text, mime) {
    var blob = new Blob([text], { type: mime });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.style.display = 'none';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(url); }, 2000);
  }

  function exportRing(row) {
    if (row.firing_no === state.month) return { stroke: C.ring, width: state.view === 'kiln' ? 1.8 : 2 };
    if (state.view === 'grade' && row.outlier) return { stroke: C.ring, width: 1.3 };
    return { stroke: 'none', width: 0 };
  }

  function buildExportSvg() {
    var EW = E.EXPORT_W;
    var EH = E.EXPORT_H;
    var chartH = 620;
    var lay = E.layout(model, state, EW, chartH, { compact: false });
    var mName = E.MONTH_NAMES[state.month - 1];
    var out = [];
    out.push('<?xml version="1.0" encoding="UTF-8"?>');
    out.push('<svg xmlns="http://www.w3.org/2000/svg" width="' + EW + '" height="' + EH + '" viewBox="0 0 ' + EW + ' ' + EH + '" role="img" aria-labelledby="exp-title exp-desc" data-view="' + state.view + '" data-month="' + state.month + '" data-kiln="' + (state.kiln || '') + '">');
    out.push('<title id="exp-title">' + esc(E.STORY_TITLE + ' · ' + E.VIEW_LABELS[state.view] + ' · ' + mName + '（第 ' + state.month + ' 窑）') + '</title>');
    out.push('<desc id="exp-desc">' + esc('2026 青岚八窑虚构柴烧档案：8 窑 × 12 窑次。' + E.VIEW_SUBTITLES[state.view] + '。' + E.insight(model, state)) + '</desc>');
    out.push('<rect width="' + EW + '" height="' + EH + '" fill="' + C.paper + '"/>');
    out.push('<rect x="0" y="0" width="' + EW + '" height="8" fill="' + C.cobalt + '"/>');
    out.push('<g font-family="' + FONT_BODY + '" fill="' + C.ink + '">');
    // 卷首
    out.push('<text x="48" y="48" fill="' + C.cobalt + '" font-size="12" letter-spacing="2.4" font-family="' + FONT_NUM + '" font-weight="700">' + esc(E.STORY_BRAND) + '</text>');
    out.push('<text x="48" y="92" fill="' + C.ink + '" font-size="36" font-family="' + FONT_DISPLAY + '" font-weight="700" letter-spacing="1.5">' + esc(E.STORY_TITLE) + '</text>');
    out.push('<text x="1152" y="48" fill="' + C.muted + '" font-size="12" text-anchor="end">2026 · 青岚八窑 · 96 窑次</text>');
    out.push('<text x="48" y="116" fill="' + C.muted + '" font-size="13">' + esc(E.VIEW_LABELS[state.view] + ' · ' + mName + '（第 ' + state.month + ' 窑）｜' + E.VIEW_SUBTITLES[state.view] + '｜' + E.VIEW_HINTS[state.view]) + '</text>');
    out.push('<rect x="1124" y="60" width="44" height="44" rx="5" fill="' + C.seal + '"/>');
    out.push('<text x="1146" y="78" fill="#FFF7EA" font-size="17" font-family="' + FONT_DISPLAY + '" font-weight="700" text-anchor="middle">丙</text>');
    out.push('<text x="1146" y="97" fill="#FFF7EA" font-size="17" font-family="' + FONT_DISPLAY + '" font-weight="700" text-anchor="middle">午</text>');
    out.push('<line x1="48" y1="132" x2="1152" y2="132" stroke="rgba(27,42,74,0.20)" stroke-width="1"/>');
    out.push('</g>');
    // 图表区
    out.push('<g transform="translate(0,142)" font-family="' + FONT_BODY + '">');
    // 色带
    if (lay.band.opacity > 0.001) {
      out.push('<rect x="' + f(lay.band.x) + '" y="' + f(lay.band.y) + '" width="' + f(lay.band.w) + '" height="' + f(lay.band.h) + '" rx="10" fill="' + C.bandFill + '" opacity="' + f(lay.band.opacity) + '"/>');
    }
    // 静态层
    out.push(staticMarkup(state.view, lay.axes, { compact: false, exportMode: true }));
    // 飘带
    model.kilns.forEach(function (k) {
      var op = lay.ribbonOpacity[k.id] || 0;
      if (op <= 0.004) return;
      out.push('<path d="' + E.ribbonPath(model, lay.marks, k.id) + '" fill="' + k.color + '" opacity="' + f(op) + '" data-testid="kiln-ribbon" data-kiln="' + k.id + '" data-points="12"/>');
    });
    // 标记
    model.rows.forEach(function (row) {
      var m = lay.marks[row.key];
      if (!m || m.opacity <= 0.004) return;
      var st = exportRing(row);
      out.push('<path d="' + E.markPath(m.x, m.y, m.w, m.h, m.r) + '" fill="' + row.kiln.color + '" opacity="' + f(m.opacity) + '"' +
        (st.stroke !== 'none' ? ' stroke="' + st.stroke + '" stroke-width="' + st.width + '"' : '') +
        ' data-testid="mark" data-key="' + row.key + '" data-kiln="' + row.kiln_id + '" data-month="' + row.firing_no + '"' +
        ' data-x="' + f(m.x) + '" data-y="' + f(m.y) + '" data-w="' + f(m.w) + '" data-h="' + f(m.h) + '" data-r="' + f(m.r) + '"' +
        ' data-outlier="' + (row.outlier ? 'true' : 'false') + '"/>');
    });
    out.push('</g>');
    // 图例
    out.push('<g font-family="' + FONT_BODY + '" font-size="12.5">');
    model.kilns.forEach(function (k, i) {
      var x = 48 + i * 138;
      out.push('<circle cx="' + x + '" cy="786" r="5" fill="' + k.color + '"/><text x="' + (x + 11) + '" y="790" fill="' + C.ink + '">' + esc(k.name) + '</text>');
    });
    out.push('</g>');
    out.push('<line x1="48" y1="806" x2="1152" y2="806" stroke="rgba(27,42,74,0.14)" stroke-width="1"/>');
    out.push('<text x="48" y="824" fill="' + C.muted + '" font-size="10.5">' + esc('数据：虚构合成 · 2026 青岚八窑 96 窑次 · 单位：件 / ℃ / kg · 仅用于出题与评测') + '</text>');
    out.push('<text x="1152" y="824" fill="' + C.muted + '" font-size="10.5" text-anchor="end">' + esc('MIT · 陶烟录 KILN CHRONICLE · 青岚陶社（虚构）') + '</text>');
    out.push('</svg>');
    return out.join('\n');
  }

  function exportSvg() {
    var name = 'qinglan-kiln-2026-' + state.view + '-m' + state.month + '.svg';
    download(name, buildExportSvg(), 'image/svg+xml;charset=utf-8');
    setStatus('已导出当前视图：' + name);
    showToast('已导出 ' + name);
  }

  function exportCsv() {
    var name = 'qinglan-kiln-2026-firings.csv';
    download(name, E.buildCsv(model), 'text/csv;charset=utf-8');
    setStatus('已导出数据表：' + name);
    showToast('已导出 ' + name);
  }

  function bindEvents() {
    Object.keys(tabEls).forEach(function (v) {
      tabEls[v].addEventListener('click', function () { setView(v); });
    });
    var tabsEl = $('[data-testid="view-tabs"]');
    tabsEl.addEventListener('keydown', function (ev) {
      var t = ev.target.closest ? ev.target.closest('[role="tab"]') : null;
      if (!t) return;
      var idx = E.VIEWS.indexOf(t.dataset.view);
      var next = null;
      if (ev.key === 'ArrowRight' || ev.key === 'ArrowDown') next = (idx + 1) % E.VIEWS.length;
      else if (ev.key === 'ArrowLeft' || ev.key === 'ArrowUp') next = (idx - 1 + E.VIEWS.length) % E.VIEWS.length;
      else if (ev.key === 'Home') next = 0;
      else if (ev.key === 'End') next = E.VIEWS.length - 1;
      if (next == null) return;
      ev.preventDefault();
      var v = E.VIEWS[next];
      setView(v);
      if (tabEls[v]) tabEls[v].focus();
    });

    for (var m = 1; m <= 12; m += 1) {
      (function (mm) {
        if (monthEls[mm]) monthEls[mm].addEventListener('click', function () { setMonth(mm); });
      })(m);
    }
    var monthGroup = $('[data-testid="month-group"]');
    monthGroup.addEventListener('keydown', function (ev) {
      var t = ev.target.closest ? ev.target.closest('[role="radio"]') : null;
      if (!t) return;
      var curM = Number(t.dataset.month);
      var next = null;
      if (ev.key === 'ArrowRight' || ev.key === 'ArrowDown') next = (curM % 12) + 1;
      else if (ev.key === 'ArrowLeft' || ev.key === 'ArrowUp') next = ((curM - 2 + 12) % 12) + 1;
      else if (ev.key === 'Home') next = 1;
      else if (ev.key === 'End') next = 12;
      if (next == null) return;
      ev.preventDefault();
      setMonth(next);
      if (monthEls[next]) monthEls[next].focus();
    });

    dom.play.addEventListener('click', togglePlay);
    dom.speed.addEventListener('change', function () {
      speed = Number(dom.speed.value) || 1;
      if (playing) scheduleTick();
    });

    dom.tableToggle.addEventListener('click', function () {
      var open = dom.tableWrap.hidden;
      dom.tableWrap.hidden = !open;
      dom.tableToggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      dom.tableToggle.textContent = open ? '收起数据表' : '展开数据表';
    });

    $('[data-testid="export-svg"]').addEventListener('click', exportSvg);
    $('[data-testid="export-csv"]').addEventListener('click', exportCsv);
    $('[data-testid="copy-link"]').addEventListener('click', copyLink);

    document.addEventListener('keydown', onGlobalKey);

    window.addEventListener('hashchange', function () {
      var parsed = E.parseHash(location.hash, model);
      if (parsed.view !== state.view || parsed.month !== state.month || parsed.kiln !== state.kiln) {
        setState(parsed, { fromHash: true });
      } else {
        updateHash();
      }
    });

    var resizeRaf = null;
    function onResize() {
      if (resizeRaf) cancelAnimationFrame(resizeRaf);
      resizeRaf = requestAnimationFrame(function () {
        resizeRaf = null;
        var w = Math.round(dom.wrap.clientWidth || 960);
        if (w < 280) w = 280;
        var c = w < E.COMPACT_BREAKPOINT;
        if (w === W && c === compact) return;
        measureAndRebuild();
      });
    }
    if (window.ResizeObserver) {
      var ro = new ResizeObserver(onResize);
      ro.observe(dom.wrap);
    }
    window.addEventListener('resize', onResize);

    if (window.matchMedia) {
      var mq = window.matchMedia('(prefers-reduced-motion: reduce)');
      var onChange = function (ev) { reduced = ev.matches; };
      if (mq.addEventListener) mq.addEventListener('change', onChange);
      else if (mq.addListener) mq.addListener(onChange);
    }
  }

  function onGlobalKey(ev) {
    if (ev.defaultPrevented || ev.metaKey || ev.ctrlKey || ev.altKey) return;
    var t = ev.target;
    if (ev.key === 'Escape') {
      hideTooltip();
      if (state.kiln) setState({ kiln: '' });
      return;
    }
    if (t && t.closest && t.closest('button, a, input, select, textarea, [role="tab"], [role="radio"], [contenteditable="true"]')) return;
    var k = ev.key;
    if (k === ' ' || k === 'Spacebar') {
      ev.preventDefault();
      togglePlay();
      return;
    }
    if (k === 'ArrowLeft') { ev.preventDefault(); setMonth(state.month - 1); return; }
    if (k === 'ArrowRight') { ev.preventDefault(); setMonth(state.month + 1); return; }
    if (k === 'p' || k === 'P') { ev.preventDefault(); togglePlay(); return; }
    if (k >= '1' && k <= '5') {
      ev.preventDefault();
      setView(E.VIEWS[Number(k) - 1]);
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
