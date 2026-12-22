/* 一窑青花 · 2026 青岚八窑柴烧档案 — 口径、布局与文案引擎（纯函数，无 DOM / 无外部依赖）
 *
 * 口径（与 brief.md §4 一致）：
 *   成品率      = round1(good_pieces ÷ loaded_pieces × 100)
 *   精品率      = round1(special_pieces ÷ good_pieces × 100)（special=0 → 0.0）
 *   单件柴耗    = round1(firewood_kg ÷ good_pieces)（kg/件）
 *   加权成品率  = round1(Σgood ÷ Σloaded × 100)；加权精品率 = round1(Σspecial ÷ Σgood × 100)
 *   窑内分位    = R type-7 线性插值分位（12 个成品率观测）
 *   离群        = 观测 < Q1 − 1.5×IQR 或 > Q3 + 1.5×IQR；须线端 = 围栏内最极端观测
 *   窑温山脊    = 每窑 12 个最高火温的高斯核密度估计，带宽 5℃，逐窑按峰值归一
 *   窑膛树图    = 2×4 固定窑口格；格内 12 窑次按窑次 1→12 输入顺序做平方化树图，
 *                 面积 ∝ 装烧件数（Bruls 等 squarified treemap；短边成行）
 *   窑火流图    = 每窑每月成品件数成带，带序 K1→K8 自下而上；逐月叠加后以中线居中
 *
 * 布局：layout(model, state, W, H, opts) 返回 96 个「窑×窑次」标记的目标几何、
 * 当前窑次色带、各视图静态层参数（axes）、视图/飘带透明度，供 live 渲染与导出共用。
 */
(function (global) {
  'use strict';

  var VIEWS = ['kiln', 'smoke', 'cycle', 'heat', 'grade'];
  var VIEW_LABELS = { kiln: '窑膛', smoke: '窑火', cycle: '窑期', heat: '窑温', grade: '成色' };
  var VIEW_SUBTITLES = {
    kiln: '八窑十二次 · 面积 ∝ 装烧件数',
    smoke: '十二个月的成品流',
    cycle: '开窑日与烧成天数',
    heat: '最高火温分布 · 核密度山脊',
    grade: '成品率箱线 · 离群窑次'
  };
  var VIEW_HINTS = {
    kiln: '2×4 窑口格；每格内 12 个窑次按装烧件数做平方化树图；点任一格看窑次与窑口',
    smoke: '成品件数沿月份成流，带序 K1→K8 自下而上、中线居中；染墨描边为当前窑次',
    cycle: '横轴为 2026 开窑日（1–365），条长 ∝ 烧成天数；每行一窑',
    heat: '横轴为最高火温 1250–1350℃；山脊为 12 窑次的核密度（带宽 5℃），圆点即各窑次',
    grade: '横轴为成品率 65–100%；箱体 Q1–Q3，中线为中位数，须线 1.5×IQR；墨圈为离群窑次'
  };
  var KILN_COLORS = {
    k1: '#1F3E8C', k2: '#2E6E8E', k3: '#2F7F6F', k4: '#8A6A2F',
    k5: '#B5532A', k6: '#7A3E6B', k7: '#4B5B63', k8: '#B8862E'
  };
  var MONTH_NAMES = ['一月', '二月', '三月', '四月', '五月', '六月', '七月', '八月', '九月', '十月', '十一月', '十二月'];
  var MONTH_STARTS = [1, 32, 60, 91, 121, 152, 182, 213, 244, 274, 305, 335, 366];
  var T_MIN = 1250;
  var T_MAX = 1350;
  var T_TICKS = [1250, 1270, 1290, 1310, 1330, 1350];
  var Y_MIN = 65;
  var Y_MAX = 100;
  var Y_TICKS = [65, 70, 75, 80, 85, 90, 95, 100];
  var TEMP_BW = 5;
  var KDE_STEP = 2;
  var DURATION = 600;
  var DURATION_MONTH = 420;
  var DURATION_KILN = 260;
  var COMPACT_BREAKPOINT = 700;
  var H_DESKTOP = 470;
  var H_COMPACT = 400;
  var EXPORT_W = 1200;
  var EXPORT_H = 840;
  var STORY_TITLE = '一窑青花';
  var STORY_SUBTITLE = '2026 · 青岚八窑 · 九十六次窑火';
  var STORY_BRAND = '陶烟录 · KILN CHRONICLE';
  var STORY_Q = '青岚陶社（虚构）';

  function round1(x) {
    return Math.round((x + Number.EPSILON) * 10) / 10;
  }
  function fmtInt(n) {
    return Number(n).toLocaleString('en-US');
  }
  function fmt1(x) {
    return Number(x).toFixed(1);
  }
  function fmtPct(x) {
    return Number(x).toFixed(1) + '%';
  }
  function fmtTemp(t) {
    return Number(t) + '℃';
  }
  function fmtDateCN(iso) {
    var p = String(iso).split('-');
    return Number(p[1]) + ' 月 ' + Number(p[2]) + ' 日';
  }
  function dayOfYear(iso) {
    var p = String(iso).split('-');
    var y = Number(p[0]), m = Number(p[1]), d = Number(p[2]);
    return Math.round((Date.UTC(y, m - 1, d) - Date.UTC(2026, 0, 1)) / 86400000) + 1;
  }
  function monthOfDay(day) {
    for (var i = 0; i < 12; i += 1) {
      if (day >= MONTH_STARTS[i] && day < MONTH_STARTS[i + 1]) return i + 1;
    }
    return 12;
  }

  /* ------------------------------ 统计口径 ------------------------------ */

  function quantile7(sorted, p) {
    var h = (sorted.length - 1) * p;
    var lo = Math.floor(h);
    var hi = Math.ceil(h);
    return sorted[lo] + (h - lo) * (sorted[hi] - sorted[lo]);
  }

  function boxStats(values) {
    var xs = values.slice().sort(function (a, b) { return a - b; });
    var q1 = quantile7(xs, 0.25);
    var med = quantile7(xs, 0.5);
    var q3 = quantile7(xs, 0.75);
    var iqr = q3 - q1;
    var loF = q1 - 1.5 * iqr;
    var hiF = q3 + 1.5 * iqr;
    var withinLo = xs.filter(function (v) { return v >= loF; });
    var withinHi = xs.filter(function (v) { return v <= hiF; });
    return {
      n: xs.length,
      q1: q1,
      med: med,
      q3: q3,
      iqr: iqr,
      loF: loF,
      hiF: hiF,
      low: withinLo.length ? withinLo[0] : xs[0],
      high: withinHi.length ? withinHi[withinHi.length - 1] : xs[xs.length - 1],
      outliers: xs.filter(function (v) { return v < loF || v > hiF; })
    };
  }

  /* 高斯核密度（略去归一化常数，形状与峰值归一一致；带宽 5℃） */
  function kde(values, t, bw) {
    var s = 0;
    for (var i = 0; i < values.length; i += 1) {
      var z = (t - values[i]) / bw;
      s += Math.exp(-0.5 * z * z);
    }
    return s / values.length;
  }

  /* ------------------------------ 模型 ------------------------------ */

  function buildModel(data) {
    var kilns = (data.kilns || []).map(function (k, i) {
      return {
        id: k.id, name: k.name, short: k.short, type: k.type,
        master: k.master || '', specialty: k.specialty || '', since: k.since || null,
        color: KILN_COLORS[k.id] || '#555555', index: i
      };
    });
    var kilnById = {};
    var kilnOrder = [];
    kilns.forEach(function (k) { kilnById[k.id] = k; kilnOrder.push(k.id); });

    var rows = (data.rows || []).map(function (raw) {
      var k = kilnById[raw.kiln_id];
      var day = dayOfYear(raw.start_date);
      var yieldPct = round1(raw.good_pieces * 100 / raw.loaded_pieces);
      var specialRaw = raw.special_pieces || 0;
      var specialPct = specialRaw > 0 ? round1(specialRaw * 100 / raw.good_pieces) : 0;
      var wood = round1(raw.firewood_kg / raw.good_pieces);
      return {
        key: raw.kiln_id + '-m' + raw.firing_no,
        kiln_id: raw.kiln_id,
        firing_no: raw.firing_no,
        kiln: k,
        kilnIdx: k.index,
        start_date: raw.start_date,
        fire_days: raw.fire_days,
        peak_temp_c: raw.peak_temp_c,
        firewood_kg: raw.firewood_kg,
        loaded_pieces: raw.loaded_pieces,
        good_pieces: raw.good_pieces,
        special_pieces: specialRaw,
        start_day: day,
        start_month: monthOfDay(day),
        yield_pct: yieldPct,
        special_pct: specialPct,
        wood_per_piece: wood,
        outlier: false
      };
    }).sort(function (a, b) {
      return a.kilnIdx - b.kilnIdx || a.firing_no - b.firing_no;
    });
    var rowByKey = {};
    var byKiln = {};
    var byMonth = {};
    kilns.forEach(function (k) { byKiln[k.id] = []; });
    for (var m = 1; m <= 12; m += 1) byMonth[m] = [];
    rows.forEach(function (r) {
      rowByKey[r.key] = r;
      byKiln[r.kiln_id].push(r);
      byMonth[r.firing_no].push(r);
    });

    // 每窑成品率箱线 + 离群
    var boxByKiln = {};
    kilns.forEach(function (k) {
      var rs = byKiln[k.id];
      var b = boxStats(rs.map(function (r) { return r.yield_pct; }));
      boxByKiln[k.id] = b;
      rs.forEach(function (r) {
        r.outlier = r.yield_pct < b.loF || r.yield_pct > b.hiF;
      });
    });

    // 窑级汇总
    var totalGood = 0, totalLoaded = 0, totalSpecial = 0, totalFirewood = 0;
    rows.forEach(function (r) {
      totalGood += r.good_pieces;
      totalLoaded += r.loaded_pieces;
      totalSpecial += r.special_pieces;
      totalFirewood += r.firewood_kg;
    });
    var kilnStats = {};
    kilns.forEach(function (k) {
      var rs = byKiln[k.id];
      var g = 0, l = 0, s = 0, f = 0;
      var yMin = Infinity, yMax = -Infinity, tMin = Infinity, tMax = -Infinity, tSum = 0;
      rs.forEach(function (r) {
        g += r.good_pieces; l += r.loaded_pieces; s += r.special_pieces; f += r.firewood_kg;
        yMin = Math.min(yMin, r.yield_pct); yMax = Math.max(yMax, r.yield_pct);
        tMin = Math.min(tMin, r.peak_temp_c); tMax = Math.max(tMax, r.peak_temp_c); tSum += r.peak_temp_c;
      });
      var best = rs.slice().sort(function (a, b) {
        return b.yield_pct - a.yield_pct || a.firing_no - b.firing_no;
      })[0];
      kilnStats[k.id] = {
        kiln: k, rows: rs,
        totalGood: g, totalLoaded: l, totalSpecial: s, totalFirewood: f,
        weightedYield: round1(g * 100 / l),
        weightedSpecial: round1(s * 100 / g),
        weightedWood: round1(f / g),
        yieldMin: yMin, yieldMax: yMax,
        tempMin: tMin, tempMax: tMax, tempAvg: round1(tSum / rs.length),
        box: boxByKiln[k.id],
        outlierCount: rs.filter(function (r) { return r.outlier; }).length,
        bestFiring: best,
        rank: 0, tied: false
      };
    });
    // 窑榜：按成品件数降序，并列同名次、后续跳号
    var ranked = kilns.slice().sort(function (a, b) {
      return kilnStats[b.id].totalGood - kilnStats[a.id].totalGood || a.index - b.index;
    });
    var prevVal = null, prevRank = 0;
    ranked.forEach(function (k, i) {
      var val = kilnStats[k.id].totalGood;
      if (prevVal !== null && val === prevVal) {
        kilnStats[k.id].rank = prevRank;
      } else {
        kilnStats[k.id].rank = i + 1;
        prevVal = val;
        prevRank = i + 1;
      }
    });
    kilns.forEach(function (k) {
      var rank = kilnStats[k.id].rank;
      kilnStats[k.id].tied = kilns.filter(function (x) { return kilnStats[x.id].rank === rank; }).length > 1;
    });

    // 月级汇总
    var monthStats = {};
    var peakMonth = 1, peakMonthTotal = -1, lowMonth = 1, lowMonthTotal = Infinity;
    for (var mm = 1; mm <= 12; mm += 1) {
      var list = byMonth[mm];
      var mg = 0, ml = 0, msp = 0;
      var bestGood = null, worstGood = null, maxT = -Infinity, minT = Infinity;
      var bestLoad = null, worstLoad = null;
      var maxYs = null, minYs = null;
      list.forEach(function (r) {
        mg += r.good_pieces; ml += r.loaded_pieces; msp += r.special_pieces;
        if (!bestGood || r.good_pieces > bestGood.good_pieces || (r.good_pieces === bestGood.good_pieces && r.kilnIdx < bestGood.kilnIdx)) bestGood = r;
        if (!worstGood || r.good_pieces < worstGood.good_pieces || (r.good_pieces === worstGood.good_pieces && r.kilnIdx < worstGood.kilnIdx)) worstGood = r;
        if (!bestLoad || r.loaded_pieces > bestLoad.loaded_pieces || (r.loaded_pieces === bestLoad.loaded_pieces && r.kilnIdx < bestLoad.kilnIdx)) bestLoad = r;
        if (!worstLoad || r.loaded_pieces < worstLoad.loaded_pieces || (r.loaded_pieces === worstLoad.loaded_pieces && r.kilnIdx < worstLoad.kilnIdx)) worstLoad = r;
        if (r.peak_temp_c > maxT) maxT = r.peak_temp_c;
        if (r.peak_temp_c < minT) minT = r.peak_temp_c;
        if (!maxYs || r.yield_pct > maxYs.yield_pct || (r.yield_pct === maxYs.yield_pct && r.kilnIdx < maxYs.kilnIdx)) maxYs = r;
        if (!minYs || r.yield_pct < minYs.yield_pct || (r.yield_pct === minYs.yield_pct && r.kilnIdx < minYs.kilnIdx)) minYs = r;
      });
      var top = list.slice().sort(function (a, b) {
        return b.good_pieces - a.good_pieces || a.kilnIdx - b.kilnIdx;
      }).slice(0, 3);
      var maxTRows = list.filter(function (r) { return r.peak_temp_c === maxT; });
      var minTRows = list.filter(function (r) { return r.peak_temp_c === minT; });
      var avgT = round1(list.reduce(function (s, r) { return s + r.peak_temp_c; }, 0) / list.length);
      var startRows = list.slice().sort(function (a, b) {
        return a.start_day - b.start_day || a.kilnIdx - b.kilnIdx;
      });
      var longest = list.slice().sort(function (a, b) {
        return b.fire_days - a.fire_days || a.start_day - b.start_day || a.kilnIdx - b.kilnIdx;
      })[0];
      var outliers = list.filter(function (r) { return r.outlier; }).sort(function (a, b) {
        return a.yield_pct - b.yield_pct || a.kilnIdx - b.kilnIdx;
      });
      monthStats[mm] = {
        month: mm,
        name: MONTH_NAMES[mm - 1],
        rows: list,
        totalGood: mg, totalLoaded: ml, totalSpecial: msp,
        weightedYield: round1(mg * 100 / ml),
        sharePct: round1(mg * 100 / totalGood),
        bestGood: bestGood, worstGood: worstGood,
        bestLoad: bestLoad, worstLoad: worstLoad,
        top3: top,
        maxTemp: maxT, minTemp: minT,
        maxTempRows: maxTRows, minTempRows: minTRows,
        avgTemp: avgT,
        bestYield: maxYs, worstYield: minYs,
        firstStart: startRows[0], lastStart: startRows[startRows.length - 1],
        minDays: Math.min.apply(null, list.map(function (r) { return r.fire_days; })),
        maxDays: Math.max.apply(null, list.map(function (r) { return r.fire_days; })),
        longest: longest,
        outliers: outliers
      };
      if (mg > peakMonthTotal) { peakMonthTotal = mg; peakMonth = mm; }
      if (mg < lowMonthTotal) { lowMonthTotal = mg; lowMonth = mm; }
    }

    var maxTemp = -Infinity, minTemp = Infinity;
    rows.forEach(function (r) {
      if (r.peak_temp_c > maxTemp) maxTemp = r.peak_temp_c;
      if (r.peak_temp_c < minTemp) minTemp = r.peak_temp_c;
    });
    var maxTempRows = rows.filter(function (r) { return r.peak_temp_c === maxTemp; });
    var minTempRows = rows.filter(function (r) { return r.peak_temp_c === minTemp; });
    var champ = ranked[0];

    return {
      meta: data.meta || {},
      kilns: kilns,
      kilnById: kilnById,
      kilnOrder: kilnOrder,
      rows: rows,
      rowByKey: rowByKey,
      byKiln: byKiln,
      byMonth: byMonth,
      boxByKiln: boxByKiln,
      kilnStats: kilnStats,
      monthStats: monthStats,
      totals: {
        good: totalGood,
        loaded: totalLoaded,
        special: totalSpecial,
        firewood: totalFirewood,
        weightedYield: round1(totalGood * 100 / totalLoaded),
        weightedSpecial: round1(totalSpecial * 100 / totalGood),
        weightedWood: round1(totalFirewood / totalGood),
        maxTemp: maxTemp,
        maxTempRows: maxTempRows,
        minTemp: minTemp,
        minTempRows: minTempRows,
        peakMonth: peakMonth,
        peakMonthTotal: peakMonthTotal,
        lowMonth: lowMonth,
        lowMonthTotal: lowMonthTotal,
        champion: champ
      }
    };
  }

  /* 窑口档案（选中显示所选；未选中显示窑魁） */
  function kilnSummary(model, kilnId) {
    var st = model.kilnStats[kilnId];
    if (!st) return null;
    return st;
  }

  /* 当前视图 × 当前窑次的看点：全部数字来自 model，可被 oracle 复算。 */
  function insight(model, state) {
    var m = state.month || 1;
    var ms = model.monthStats[m];
    var name = ms.name;
    var view = state.view || 'kiln';
    if (view === 'kiln') {
      return name + '窑膛：' + ms.bestLoad.kiln.name + ' 装烧最多（' + fmtInt(ms.bestLoad.loaded_pieces) + ' 件），' +
        ms.worstLoad.kiln.name + ' 最少（' + fmtInt(ms.worstLoad.loaded_pieces) + ' 件）；当月装烧 ' + fmtInt(ms.totalLoaded) +
        ' 件，成品 ' + fmtInt(ms.totalGood) + ' 件，加权成品率 ' + fmtPct(ms.weightedYield) + '。';
    }
    if (view === 'smoke') {
      var t = ms.top3;
      var topText = t.map(function (r) { return r.kiln.name + ' ' + fmtInt(r.good_pieces) + ' 件'; }).join('、');
      return name + '窑火：八窑成品 ' + fmtInt(ms.totalGood) + ' 件，占全年 ' + fmtPct(ms.sharePct) + '；' +
        topText + ' 居前。全年单月峰值在' + model.monthStats[model.totals.peakMonth].name + '（' +
        fmtInt(model.totals.peakMonthTotal) + ' 件）。';
    }
    if (view === 'cycle') {
      var lg = ms.longest;
      return name + '窑期：8 窑自 ' + fmtDateCN(ms.firstStart.start_date) + ' 至 ' + fmtDateCN(ms.lastStart.start_date) +
        ' 陆续开窑，烧成 ' + ms.minDays + '–' + ms.maxDays + ' 天；' + lg.kiln.name + ' ' +
        fmtDateCN(lg.start_date) + ' 开窑最长（' + lg.fire_days + ' 天）。';
    }
    if (view === 'heat') {
      var maxt = ms.maxTempRows.map(function (r) { return r.kiln.name; }).join('、');
      var mint = ms.minTempRows.map(function (r) { return r.kiln.name; }).join('、');
      return name + '窑温：最高 ' + fmtTemp(ms.maxTemp) + '（' + maxt + '），最低 ' + fmtTemp(ms.minTemp) + '（' + mint +
        '），均温 ' + fmtTemp(ms.avgTemp) + '；全年最高 ' + fmtTemp(model.totals.maxTemp) + ' 为' +
        model.totals.maxTempRows.map(function (r) {
          return r.kiln.name + MONTH_NAMES[r.firing_no - 1];
        }).join('与') + '并列。';
    }
    if (view === 'grade') {
      var outText;
      if (!ms.outliers.length) {
        outText = '当月无离群窑次。';
      } else {
        outText = '当月离群 ' + ms.outliers.length + ' 次：' + ms.outliers.map(function (r) {
          return r.kiln.name + ' ' + fmtPct(r.yield_pct);
        }).join('、') + '。';
      }
      return name + '成色：成品率最高 ' + fmtPct(ms.bestYield.yield_pct) + '（' + ms.bestYield.kiln.name + '），最低 ' +
        fmtPct(ms.worstYield.yield_pct) + '（' + ms.worstYield.kiln.name + '），加权 ' + fmtPct(ms.weightedYield) + '；' + outText;
    }
    return '';
  }

  /* ------------------------------ 深链 ------------------------------ */

  function buildHash(state) {
    return '#view=' + state.view + '&month=' + state.month + (state.kiln ? '&kiln=' + state.kiln : '');
  }

  function parseHash(hash, model) {
    var out = { view: 'kiln', month: 1, kiln: '' };
    var h = String(hash || '').replace(/^#/, '');
    if (!h) return out;
    var params = {};
    h.split('&').forEach(function (p) {
      var i = p.indexOf('=');
      if (i > 0) {
        try {
          params[decodeURIComponent(p.slice(0, i))] = decodeURIComponent(p.slice(i + 1));
        } catch (e) { /* 忽略非法编码 */ }
      }
    });
    if (VIEWS.indexOf(params.view) >= 0) out.view = params.view;
    var n = Number(params.month);
    if (Number.isInteger(n) && n >= 1 && n <= 12) out.month = n;
    if (params.kiln && model && model.kilnById[params.kiln]) out.kiln = params.kiln;
    return out;
  }

  /* ------------------------------ 几何助手 ------------------------------ */

  function f(n) {
    return (Math.round(n * 100) / 100).toString();
  }

  /* 圆角矩形 / 圆的统一路径：四个三次贝塞尔角；圆 = w=h=2r 的特例。 */
  function markPath(x, y, w, h, r) {
    if (!(w > 0) || !(h > 0)) return 'M0 0';
    var rr = Math.max(0, Math.min(r || 0, w / 2, h / 2));
    if (rr <= 0.01) {
      return 'M' + f(x) + ' ' + f(y) + 'H' + f(x + w) + 'V' + f(y + h) + 'H' + f(x) + 'Z';
    }
    var k = 0.5522847498307936 * rr;
    return 'M' + f(x + rr) + ' ' + f(y) +
      'H' + f(x + w - rr) +
      'C' + f(x + w - rr + k) + ' ' + f(y) + ' ' + f(x + w) + ' ' + f(y + rr - k) + ' ' + f(x + w) + ' ' + f(y + rr) +
      'V' + f(y + h - rr) +
      'C' + f(x + w) + ' ' + f(y + h - rr + k) + ' ' + f(x + w - rr + k) + ' ' + f(y + h) + ' ' + f(x + w - rr) + ' ' + f(y + h) +
      'H' + f(x + rr) +
      'C' + f(x + rr - k) + ' ' + f(y + h) + ' ' + f(x) + ' ' + f(y + h - rr + k) + ' ' + f(x) + ' ' + f(y + h - rr) +
      'V' + f(y + rr) +
      'C' + f(x) + ' ' + f(y + rr - k) + ' ' + f(x + rr - k) + ' ' + f(y) + ' ' + f(x + rr) + ' ' + f(y) + 'Z';
  }

  /* 平方化树图：按输入顺序，短边成行；加入下一项不使最差长宽比变差则继续。 */
  function sumArr(a) {
    var s = 0;
    for (var i = 0; i < a.length; i += 1) s += a[i];
    return s;
  }
  function stripRects(areas, x, y, w, h) {
    var rects = [];
    if (w >= h) {
      // 竖向条带贴左：条带高 = h，宽 = 面积 / h；项自上而下
      var area = sumArr(areas);
      if (!(h > 0)) return { rects: areas.map(function () { return { x: x, y: y, w: 0, h: 0 }; }), leftover: { x: x, y: y, w: 0, h: 0 } };
      var sw = area / h;
      var cy = y;
      areas.forEach(function (a) {
        var ih = sw > 0 ? a / sw : 0;
        rects.push({ x: x, y: cy, w: sw, h: ih });
        cy += ih;
      });
      return { rects: rects, leftover: { x: x + sw, y: y, w: Math.max(0, w - sw), h: h } };
    }
    // 横向条带贴顶：条带宽 = w，高 = 面积 / w；项自左而右
    var area2 = sumArr(areas);
    if (!(w > 0)) return { rects: areas.map(function () { return { x: x, y: y, w: 0, h: 0 }; }), leftover: { x: x, y: y, w: 0, h: 0 } };
    var sh = area2 / w;
    var cx = x;
    areas.forEach(function (a) {
      var iw = sh > 0 ? a / sh : 0;
      rects.push({ x: cx, y: y, w: iw, h: sh });
      cx += iw;
    });
    return { rects: rects, leftover: { x: x, y: y + sh, w: w, h: Math.max(0, h - sh) } };
  }
  function worstRatio(areas, x, y, w, h) {
    var laid = stripRects(areas, x, y, w, h).rects;
    var worst = 0;
    for (var i = 0; i < laid.length; i += 1) {
      var r = laid[i];
      if (!(r.w > 0) || !(r.h > 0)) return Infinity;
      worst = Math.max(worst, r.w / r.h, r.h / r.w);
    }
    return worst;
  }
  function squarify(values, x, y, w, h) {
    var n = values.length;
    if (!n) return [];
    var total = sumArr(values);
    if (!(total > 0) || !(w > 0) || !(h > 0)) {
      return values.map(function () { return { x: x, y: y, w: 0, h: 0 }; });
    }
    var areas = values.map(function (v) { return v * w * h / total; });
    var out = [];
    var pos = 0, rx = x, ry = y, rw = w, rh = h;
    while (pos < n) {
      var rem = areas.slice(pos);
      if (rem.length === 1) {
        var laidOne = stripRects(rem, rx, ry, rw, rh);
        out = out.concat(laidOne.rects);
        break;
      }
      var run = [rem[0]];
      var best = worstRatio(run, rx, ry, rw, rh);
      var k = 1;
      while (k < rem.length) {
        var cand = run.concat([rem[k]]);
        var wr = worstRatio(cand, rx, ry, rw, rh);
        if (wr > best + 1e-9) break;
        run = cand;
        best = wr;
        k += 1;
      }
      var laid = stripRects(run, rx, ry, rw, rh);
      out = out.concat(laid.rects);
      rx = laid.leftover.x; ry = laid.leftover.y; rw = laid.leftover.w; rh = laid.leftover.h;
      pos += run.length;
      if (!(rw > 1e-9) || !(rh > 1e-9)) {
        while (pos < n) { out.push({ x: rx, y: ry, w: 0, h: 0 }); pos += 1; }
      }
    }
    return out;
  }

  function defaultGeom() {
    return {
      marks: {},
      band: { x: 0, y: 0, w: 0, h: 0, opacity: 0 },
      axes: { view: 'kiln', plot: { x0: 0, y0: 0, x1: 0, y1: 0 } },
      viewOpacity: {},
      ribbonOpacity: {}
    };
  }

  /* 指定视图的几何（全部 96 标记）。 */
  function layout(model, state, W, H, opts) {
    opts = opts || {};
    var compact = !!opts.compact;
    var view = state.view || 'kiln';
    var month = state.month || 1;
    var kilnSel = state.kiln || '';
    var g = defaultGeom();
    g.axes.view = view;
    VIEWS.forEach(function (v) { g.viewOpacity[v] = v === view ? 1 : 0; });
    model.kilns.forEach(function (k) { g.ribbonOpacity[k.id] = 0; });
    model.rows.forEach(function (row) {
      g.marks[row.key] = {
        x: 0, y: 0, w: 0, h: 0, r: 0,
        opacity: (kilnSel && row.kiln_id !== kilnSel) ? 0.18 : 1
      };
    });

    if (view === 'kiln') {
      var kx0 = compact ? 6 : 12;
      var kx1 = W - (compact ? 6 : 12);
      var ky0 = compact ? 28 : 34;
      var ky1 = H - (compact ? 12 : 16);
      var rowGap = compact ? 22 : 28;
      var colGap = compact ? 6 : 10;
      var gw = (kx1 - kx0 - 3 * colGap) / 4;
      var gh = (ky1 - ky0 - rowGap) / 2;
      var inset = compact ? 1 : 1.5;
      var panels = [];
      model.kilns.forEach(function (k, i) {
        var px = kx0 + (i % 4) * (gw + colGap);
        var py = ky0 + Math.floor(i / 4) * (gh + rowGap);
        var rs = model.byKiln[k.id];
        var cells = squarify(rs.map(function (r) { return r.loaded_pieces; }), px, py, gw, gh);
        rs.forEach(function (r, j) {
          var c = cells[j];
          var mw = Math.max(1.2, c.w - 2 * inset);
          var mh = Math.max(1.2, c.h - 2 * inset);
          var m = g.marks[r.key];
          m.x = c.x + inset; m.y = c.y + inset; m.w = mw; m.h = mh;
          m.r = compact ? 2.6 : 4;
        });
        var total = model.kilnStats[k.id].totalLoaded;
        panels.push({
          kiln: k.id, x: px, y: py, w: gw, h: gh, total: total,
          label: compact ? (k.short + ' ' + fmtInt(total)) : (k.name + ' · ' + fmtInt(total) + ' 件')
        });
      });
      g.axes = { view: 'kiln', plot: { x0: kx0, y0: ky0, x1: kx1, y1: ky1 }, panels: panels };
      return g;
    }

    if (view === 'smoke') {
      var sx0 = compact ? 44 : 60;
      var sx1 = W - (compact ? 12 : 22);
      var sy0 = compact ? 36 : 44;
      var sy1 = H - (compact ? 36 : 44);
      var midY = (sy0 + sy1) / 2;
      var monthX = function (mm) { return sx0 + (mm - 1) / 11 * (sx1 - sx0); };
      var maxTotal = 0;
      for (var mm1 = 1; mm1 <= 12; mm1 += 1) maxTotal = Math.max(maxTotal, model.monthStats[mm1].totalGood);
      var avail = (sy1 - sy0) * 0.84;
      var unit = avail / maxTotal;
      var selW = compact ? 8 : 9;
      var normW = compact ? 5.2 : 6;
      var months = [];
      for (var m2 = 1; m2 <= 12; m2 += 1) {
        var list = model.byMonth[m2];
        var total = model.monthStats[m2].totalGood;
        var totalH = total * unit;
        var cum = 0;
        list.forEach(function (r) {
          var th = r.good_pieces * unit;
          var cy = midY + (cum + th / 2 - totalH / 2);
          var w = r.firing_no === month ? selW : normW;
          var m = g.marks[r.key];
          m.x = monthX(m2) - w / 2;
          m.y = cy - th / 2;
          m.w = w;
          m.h = th;
          m.r = w / 2;
          cum += th;
        });
        months.push({ m: m2, x: monthX(m2), label: compact ? String(m2) : (m2 + '月'), total: total, topY: midY - total * unit / 2 });
      }
      g.ribbonOpacity = {};
      model.kilns.forEach(function (k) {
        g.ribbonOpacity[k.id] = kilnSel ? (k.id === kilnSel ? 0.62 : 0.10) : 0.38;
      });
      g.band = {
        x: monthX(month) - (compact ? 12 : 16), y: sy0,
        w: compact ? 24 : 32, h: sy1 - sy0, opacity: 1
      };
      g.axes = { view: 'smoke', plot: { x0: sx0, y0: sy0, x1: sx1, y1: sy1 }, months: months };
      return g;
    }

    if (view === 'cycle') {
      var cx0 = compact ? 48 : 62;
      var cx1 = W - (compact ? 10 : 20);
      var cy0 = compact ? 34 : 42;
      var cy1 = H - (compact ? 34 : 42);
      var rowH = (cy1 - cy0) / 8;
      var barH = Math.min(compact ? 11 : 15, rowH * 0.46);
      var xDay = function (d) { return cx0 + (d - 1) / 365 * (cx1 - cx0); };
      model.rows.forEach(function (r) {
        var rowY = cy0 + (r.kilnIdx + 0.5) * rowH;
        var x1 = xDay(r.start_day + r.fire_days);
        var m = g.marks[r.key];
        m.x = xDay(r.start_day);
        m.y = rowY - barH / 2;
        m.w = Math.max(0.8, x1 - m.x);
        m.h = barH;
        m.r = Math.min(barH / 2, 5);
      });
      var bStart = MONTH_STARTS[month - 1];
      var bEnd = MONTH_STARTS[month];
      g.band = { x: xDay(bStart), y: cy0, w: xDay(bEnd) - xDay(bStart), h: cy1 - cy0, opacity: 1 };
      var boundaries = [];
      var monthTicks = [];
      for (var m3 = 1; m3 <= 12; m3 += 1) {
        var s = MONTH_STARTS[m3 - 1];
        var e = MONTH_STARTS[m3];
        boundaries.push(xDay(s));
        monthTicks.push({
          m: m3,
          x: (xDay(s) + xDay(e)) / 2,
          label: compact ? String(m3) : (m3 + '月')
        });
      }
      boundaries.push(xDay(366));
      var rowsC = model.kilns.map(function (k, i) {
        return { kiln: k.id, short: k.short, y: cy0 + (i + 0.5) * rowH };
      });
      g.axes = {
        view: 'cycle', plot: { x0: cx0, y0: cy0, x1: cx1, y1: cy1 },
        boundaries: boundaries, months: monthTicks, rows: rowsC
      };
      return g;
    }

    if (view === 'heat') {
      var hx0 = compact ? 48 : 62;
      var hx1 = W - (compact ? 12 : 22);
      var hy0 = compact ? 36 : 44;
      var hy1 = H - (compact ? 30 : 38);
      var hRowH = (hy1 - hy0) / 8;
      var ridgeH = hRowH * 0.68;
      var xT = function (t) { return hx0 + (t - T_MIN) / (T_MAX - T_MIN) * (hx1 - hx0); };
      var samples = Math.max(2, Math.round((hx1 - hx0) / KDE_STEP));
      var rNormal = compact ? 3.1 : 3.8;
      var rSel = compact ? 4.5 : 5.3;
      var ridges = [];
      model.kilns.forEach(function (k, i) {
        var baseY = hy0 + (i + 0.86) * hRowH;
        var temps = model.byKiln[k.id].map(function (r) { return r.peak_temp_c; });
        var vals = [];
        var smax = 0;
        for (var j = 0; j <= samples; j += 1) {
          var x = hx0 + j * (hx1 - hx0) / samples;
          var t = T_MIN + (x - hx0) / (hx1 - hx0) * (T_MAX - T_MIN);
          var s = kde(temps, t, TEMP_BW);
          vals.push({ x: x, t: t, s: s });
          if (s > smax) smax = s;
        }
        var peak = vals[0];
        vals.forEach(function (v) { if (v.s > peak.s) peak = v; });
        ridges.push({
          kiln: k.id, baseY: baseY, topY: baseY - ridgeH, ridgeH: ridgeH,
          peakT: peak.t, peakX: peak.x, samples: vals.length,
          pts: vals.map(function (v) { return { x: v.x, h: smax > 0 ? v.s / smax * ridgeH : 0 }; })
        });
        model.byKiln[k.id].forEach(function (r) {
          var rr = r.firing_no === month ? rSel : rNormal;
          var cxp = xT(r.peak_temp_c);
          var m = g.marks[r.key];
          m.x = cxp - rr; m.y = baseY - rr; m.w = 2 * rr; m.h = 2 * rr; m.r = rr;
        });
      });
      g.axes = {
        view: 'heat', plot: { x0: hx0, y0: hy0, x1: hx1, y1: hy1 },
        ticks: T_TICKS.map(function (t) { return { t: t, x: xT(t), label: String(t) }; }),
        rows: model.kilns.map(function (k, i) { return { kiln: k.id, short: k.short, y: hy0 + (i + 0.86) * hRowH }; }),
        ridges: ridges,
        note: '最高 ' + fmtTemp(model.totals.maxTemp) + '：' + model.totals.maxTempRows.map(function (r) {
          return r.kiln.name + ' ' + MONTH_NAMES[r.firing_no - 1];
        }).join(' · ') + ' 并列'
      };
      return g;
    }

    if (view === 'grade') {
      var gx0 = compact ? 48 : 62;
      var gx1 = W - (compact ? 12 : 22);
      var gy0 = compact ? 34 : 42;
      var gy1 = H - (compact ? 30 : 38);
      var gRowH = (gy1 - gy0) / 8;
      var boxH = gRowH * 0.28;
      var xY = function (v) { return gx0 + (v - Y_MIN) / (Y_MAX - Y_MIN) * (gx1 - gx0); };
      var grNormal = compact ? 2.9 : 3.7;
      var grSel = compact ? 4.2 : 5.1;
      var boxes = [];
      model.kilns.forEach(function (k, i) {
        var boxCy = gy0 + (i + 0.40) * gRowH;
        var stripCy = gy0 + (i + 0.84) * gRowH;
        var b = model.kilnStats[k.id].box;
        boxes.push({
          kiln: k.id, boxCy: boxCy, stripCy: stripCy, boxH: boxH,
          q1: b.q1, med: b.med, q3: b.q3, low: b.low, high: b.high,
          outliers: b.outliers.length, xQ1: xY(b.q1), xQ3: xY(b.q3), xMed: xY(b.med),
          xLow: xY(b.low), xHigh: xY(b.high)
        });
        model.byKiln[k.id].forEach(function (r) {
          var rr = r.firing_no === month ? grSel : grNormal;
          var cxp = xY(r.yield_pct);
          var m = g.marks[r.key];
          m.x = cxp - rr; m.y = stripCy - rr; m.w = 2 * rr; m.h = 2 * rr; m.r = rr;
        });
      });
      g.axes = {
        view: 'grade', plot: { x0: gx0, y0: gy0, x1: gx1, y1: gy1 },
        ticks: Y_TICKS.map(function (v) { return { v: v, x: xY(v), label: String(v) }; }),
        boxes: boxes
      };
      return g;
    }

    return g;
  }

  /* 窑火飘带：由当前标记几何（中心 x、上沿 y、下沿 y+h）重建平滑带；每窑 12 点。 */
  function ribbonPath(model, marks, kilnId) {
    var pts = model.byKiln[kilnId].map(function (r) {
      var m = marks[r.key];
      return { x: m.x + m.w / 2, top: m.y, bot: m.y + m.h };
    });
    if (!pts.length) return '';
    function smooth(points) {
      var d = 'M' + f(points[0].x) + ' ' + f(points[0].y);
      for (var i = 0; i < points.length - 1; i += 1) {
        var p0 = points[Math.max(0, i - 1)];
        var p1 = points[i];
        var p2 = points[i + 1];
        var p3 = points[Math.min(points.length - 1, i + 2)];
        var c1x = p1.x + (p2.x - p0.x) / 6;
        var c1y = p1.y + (p2.y - p0.y) / 6;
        var c2x = p2.x - (p3.x - p1.x) / 6;
        var c2y = p2.y - (p3.y - p1.y) / 6;
        d += ' C' + f(c1x) + ' ' + f(c1y) + ' ' + f(c2x) + ' ' + f(c2y) + ' ' + f(p2.x) + ' ' + f(p2.y);
      }
      return d;
    }
    var tops = pts.map(function (p) { return { x: p.x, y: p.top }; });
    var bots = pts.map(function (p) { return { x: p.x, y: p.bot }; }).reverse();
    return smooth(tops) + ' L' + f(bots[0].x) + ' ' + f(bots[0].y) + smooth(bots).replace(/^M[^C]+/, '') + ' Z';
  }

  /* CSV：96 行 × 14 列，UTF-8 BOM + CRLF + 全字段引号；与视图/窑次/选中无关。 */
  function csvCell(v) {
    return '"' + String(v).replace(/"/g, '""') + '"';
  }
  var CSV_HEADER = ['窑口', '窑型', '窑次', '开窑日', '烧成天数', '最高火温(℃)', '松柴(kg)', '装烧件数', '成品件数', '成品率(%)', '窑变精品件', '精品率(%)', '单件柴耗(kg/件)', '是否离群'];
  function csvRow(model, r) {
    return [
      r.kiln.name, r.kiln.type, String(r.firing_no), r.start_date, String(r.fire_days),
      String(r.peak_temp_c), String(r.firewood_kg), String(r.loaded_pieces), String(r.good_pieces),
      r.yield_pct.toFixed(1), String(r.special_pieces), r.special_pct.toFixed(1),
      r.wood_per_piece.toFixed(1), r.outlier ? '是' : '否'
    ];
  }
  function buildCsv(model) {
    var lines = [CSV_HEADER.map(csvCell).join(',')];
    model.kilns.forEach(function (k) {
      model.byKiln[k.id].forEach(function (r) {
        lines.push(csvRow(model, r).map(csvCell).join(','));
      });
    });
    return '\uFEFF' + lines.join('\r\n') + '\r\n';
  }

  var api = {
    VIEWS: VIEWS,
    VIEW_LABELS: VIEW_LABELS,
    VIEW_SUBTITLES: VIEW_SUBTITLES,
    VIEW_HINTS: VIEW_HINTS,
    KILN_COLORS: KILN_COLORS,
    MONTH_NAMES: MONTH_NAMES,
    MONTH_STARTS: MONTH_STARTS,
    T_MIN: T_MIN, T_MAX: T_MAX, T_TICKS: T_TICKS,
    Y_MIN: Y_MIN, Y_MAX: Y_MAX, Y_TICKS: Y_TICKS,
    TEMP_BW: TEMP_BW,
    DURATION: DURATION,
    DURATION_MONTH: DURATION_MONTH,
    DURATION_KILN: DURATION_KILN,
    COMPACT_BREAKPOINT: COMPACT_BREAKPOINT,
    H_DESKTOP: H_DESKTOP,
    H_COMPACT: H_COMPACT,
    EXPORT_W: EXPORT_W,
    EXPORT_H: EXPORT_H,
    STORY_TITLE: STORY_TITLE,
    STORY_SUBTITLE: STORY_SUBTITLE,
    STORY_BRAND: STORY_BRAND,
    STORY_Q: STORY_Q,
    CSV_HEADER: CSV_HEADER,
    buildModel: buildModel,
    kilnSummary: kilnSummary,
    insight: insight,
    buildHash: buildHash,
    parseHash: parseHash,
    layout: layout,
    ribbonPath: ribbonPath,
    markPath: markPath,
    squarify: squarify,
    boxStats: boxStats,
    kde: kde,
    quantile7: quantile7,
    round1: round1,
    fmtInt: fmtInt,
    fmt1: fmt1,
    fmtPct: fmtPct,
    fmtTemp: fmtTemp,
    fmtDateCN: fmtDateCN,
    csvRow: csvRow,
    buildCsv: buildCsv
  };

  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  global.StoryEngine = api;
})(typeof window !== 'undefined' ? window : globalThis);
