# -*- coding: utf-8 -*-
"""一窑青花 · 独立复算（oracle）。

只读 input/data/{kilns.json, firings.csv, meta.json} 原始字段，独立实现 brief.md §4 的全部口径：
派生率、加权值、R type-7 分位与 1.5×IQR 离群、高斯核密度（带宽 5℃）、
平方化树图、窑火堆叠、窑期时间轴、成色箱线、五视图×十二月看点、CSV 行与窑榜。

不 import reference/、不读 reference/data.js；与页面实现是两套代码。
"""
from __future__ import annotations

import csv
import json
import math
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "input" / "data"

VIEWS = ["kiln", "smoke", "cycle", "heat", "grade"]
VIEW_LABELS = {"kiln": "窑膛", "smoke": "窑火", "cycle": "窑期", "heat": "窑温", "grade": "成色"}
MONTH_NAMES = ["一月", "二月", "三月", "四月", "五月", "六月", "七月", "八月", "九月", "十月", "十一月", "十二月"]
MONTH_STARTS = [1, 32, 60, 91, 121, 152, 182, 213, 244, 274, 305, 335, 366]
T_MIN, T_MAX = 1250, 1350
T_TICKS = [1250, 1270, 1290, 1310, 1330, 1350]
Y_MIN, Y_MAX = 65, 100
Y_TICKS = [65, 70, 75, 80, 85, 90, 95, 100]
TEMP_BW = 5.0
KDE_STEP = 2
DURATION = 600
DURATION_MONTH = 420
DURATION_KILN = 260
COMPACT_BREAKPOINT = 700
H_DESKTOP = 470
H_COMPACT = 400
EXPORT_W = 1200
EXPORT_H = 840
BAND_FILL = "rgba(31,62,140,0.07)"

CSV_HEADER = ["窑口", "窑型", "窑次", "开窑日", "烧成天数", "最高火温(℃)", "松柴(kg)", "装烧件数",
              "成品件数", "成品率(%)", "窑变精品件", "精品率(%)", "单件柴耗(kg/件)", "是否离群"]


# ---------------------------------------------------------------- 基础口径
def _dec_r1(dec: Decimal) -> float:
    return float(dec.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def round1_ratio(num, den, factor=100):
    """round( num*factor/den , 1) 的精确十进制半入；用于率与单耗。"""
    v = _dec_r1(Decimal(num) * Decimal(factor) / Decimal(den))
    return 0.0 if v == 0 else v


def fmt_int(n):
    return f"{int(n):,}"


def fmt_pct(x):
    return f"{float(x):.1f}%"


def fmt_temp(t):
    """与 JS `Number(x) + '℃'` 一致：整数不带小数，非整数保留有效位。"""
    return f"{float(t):g}℃"


def date_cn(iso):
    p = iso.split("-")
    return f"{int(p[1])} 月 {int(p[2])} 日"


def day_of_year(iso):
    p = iso.split("-")
    return (date(int(p[0]), int(p[1]), int(p[2])) - date(2026, 1, 1)).days + 1


def month_of_day(day):
    for i in range(12):
        if MONTH_STARTS[i] <= day < MONTH_STARTS[i + 1]:
            return i + 1
    return 12


def quantile7(sorted_vals, p):
    h = (len(sorted_vals) - 1) * p
    lo = int(math.floor(h))
    hi = int(math.ceil(h))
    return sorted_vals[lo] + (h - lo) * (sorted_vals[hi] - sorted_vals[lo])


def box_stats(values):
    xs = sorted(values)
    q1 = quantile7(xs, 0.25)
    med = quantile7(xs, 0.5)
    q3 = quantile7(xs, 0.75)
    iqr = q3 - q1
    lo_f = q1 - 1.5 * iqr
    hi_f = q3 + 1.5 * iqr
    within = [v for v in xs if v >= lo_f]
    within_hi = [v for v in xs if v <= hi_f]
    return {
        "n": len(xs), "q1": q1, "med": med, "q3": q3, "iqr": iqr, "loF": lo_f, "hiF": hi_f,
        "low": within[0] if within else xs[0],
        "high": within_hi[-1] if within_hi else xs[-1],
        "outliers": [v for v in xs if v < lo_f or v > hi_f],
    }


def kde(values, t, bw=TEMP_BW):
    """高斯核密度（略去归一化常数）；形状与峰值归一与引擎一致。"""
    return sum(math.exp(-0.5 * ((t - v) / bw) ** 2) for v in values) / len(values)


# ---------------------------------------------------------------- 模型
def load_raw():
    kilns = json.loads((DATA / "kilns.json").read_text(encoding="utf-8"))["kilns"]
    meta = json.loads((DATA / "meta.json").read_text(encoding="utf-8"))
    rows = []
    with (DATA / "firings.csv").open("r", encoding="utf-8", newline="") as fh:
        rd = csv.DictReader(fh)
        for raw in rd:
            rows.append({
                "kiln_id": raw["kiln_id"], "firing_no": int(raw["firing_no"]),
                "start_date": raw["start_date"], "fire_days": int(raw["fire_days"]),
                "peak_temp_c": int(raw["peak_temp_c"]), "firewood_kg": int(raw["firewood_kg"]),
                "loaded_pieces": int(raw["loaded_pieces"]),
                "good_pieces": int(raw["good_pieces"]),
                "special_pieces": int(raw["special_pieces"]),
            })
    return kilns, rows, meta


def build_model():
    kilns, raw_rows, meta = load_raw()
    order = {k["id"]: i for i, k in enumerate(kilns)}
    kby = {k["id"]: k for k in kilns}
    rows = []
    for raw in raw_rows:
        g, l, s, fw = raw["good_pieces"], raw["loaded_pieces"], raw["special_pieces"], raw["firewood_kg"]
        start_day = day_of_year(raw["start_date"])
        row = dict(raw)
        row.update({
            "key": f"{raw['kiln_id']}-m{raw['firing_no']}",
            "kiln": kby[raw["kiln_id"]],
            "kiln_idx": order[raw["kiln_id"]],
            "start_day": start_day,
            "start_month": month_of_day(start_day),
            "yield_pct": round1_ratio(g, l, 100),
            "special_pct": 0.0 if s == 0 else round1_ratio(s, g, 100),
            "wood_per_piece": round1_ratio(fw, g, 1),
            "outlier": False,
        })
        rows.append(row)
    rows.sort(key=lambda r: (r["kiln_idx"], r["firing_no"]))
    row_by_key = {r["key"]: r for r in rows}
    by_kiln = {k["id"]: [] for k in kilns}
    by_month = {m: [] for m in range(1, 13)}
    for r in rows:
        by_kiln[r["kiln_id"]].append(r)
        by_month[r["firing_no"]].append(r)

    box_by_kiln = {}
    for k in kilns:
        rs = by_kiln[k["id"]]
        b = box_stats([r["yield_pct"] for r in rs])
        box_by_kiln[k["id"]] = b
        for r in rs:
            r["outlier"] = r["yield_pct"] < b["loF"] or r["yield_pct"] > b["hiF"]

    total_good = sum(r["good_pieces"] for r in rows)
    total_loaded = sum(r["loaded_pieces"] for r in rows)
    total_special = sum(r["special_pieces"] for r in rows)
    total_firewood = sum(r["firewood_kg"] for r in rows)

    kiln_stats = {}
    for k in kilns:
        rs = by_kiln[k["id"]]
        g = sum(r["good_pieces"] for r in rs)
        l = sum(r["loaded_pieces"] for r in rs)
        s = sum(r["special_pieces"] for r in rs)
        f = sum(r["firewood_kg"] for r in rs)
        yields = [r["yield_pct"] for r in rs]
        temps = [r["peak_temp_c"] for r in rs]
        best = sorted(rs, key=lambda r: (-r["yield_pct"], r["firing_no"]))[0]
        kiln_stats[k["id"]] = {
            "kiln": k, "rows": rs, "total_good": g, "total_loaded": l, "total_special": s, "total_firewood": f,
            "weighted_yield": _dec_r1(Decimal(g) * 100 / Decimal(l)),
            "weighted_special": _dec_r1(Decimal(s) * 100 / Decimal(g)),
            "weighted_wood": _dec_r1(Decimal(f) / Decimal(g)),
            "yield_min": min(yields), "yield_max": max(yields),
            "temp_min": min(temps), "temp_max": max(temps),
            "temp_avg": _dec_r1(Decimal(sum(temps)) / Decimal(len(temps))),
            "box": box_by_kiln[k["id"]],
            "outlier_count": sum(1 for r in rs if r["outlier"]),
            "best_firing": best, "rank": 0, "tied": False,
        }
    ranked = sorted(kilns, key=lambda k: (-kiln_stats[k["id"]]["total_good"], order[k["id"]]))
    prev_val, prev_rank = None, 0
    for i, k in enumerate(ranked):
        val = kiln_stats[k["id"]]["total_good"]
        if prev_val is not None and val == prev_val:
            kiln_stats[k["id"]]["rank"] = prev_rank
        else:
            kiln_stats[k["id"]]["rank"] = i + 1
            prev_val, prev_rank = val, i + 1
    for k in kilns:
        rk = kiln_stats[k["id"]]["rank"]
        kiln_stats[k["id"]]["tied"] = sum(1 for x in kilns if kiln_stats[x["id"]]["rank"] == rk) > 1

    month_stats = {}
    peak_month, peak_total, low_month, low_total = 1, -1, 1, 10 ** 9
    for m in range(1, 13):
        lst = by_month[m]
        mg = sum(r["good_pieces"] for r in lst)
        ml = sum(r["loaded_pieces"] for r in lst)
        ms = sum(r["special_pieces"] for r in lst)
        best_good = sorted(lst, key=lambda r: (-r["good_pieces"], r["kiln_idx"]))[0]
        worst_good = sorted(lst, key=lambda r: (r["good_pieces"], r["kiln_idx"]))[0]
        best_load = sorted(lst, key=lambda r: (-r["loaded_pieces"], r["kiln_idx"]))[0]
        worst_load = sorted(lst, key=lambda r: (r["loaded_pieces"], r["kiln_idx"]))[0]
        top3 = sorted(lst, key=lambda r: (-r["good_pieces"], r["kiln_idx"]))[:3]
        max_t = max(r["peak_temp_c"] for r in lst)
        min_t = min(r["peak_temp_c"] for r in lst)
        max_t_rows = [r for r in lst if r["peak_temp_c"] == max_t]
        min_t_rows = [r for r in lst if r["peak_temp_c"] == min_t]
        avg_t = _dec_r1(Decimal(sum(r["peak_temp_c"] for r in lst)) / Decimal(len(lst)))
        best_y = sorted(lst, key=lambda r: (-r["yield_pct"], r["kiln_idx"]))[0]
        worst_y = sorted(lst, key=lambda r: (r["yield_pct"], r["kiln_idx"]))[0]
        start_rows = sorted(lst, key=lambda r: (r["start_day"], r["kiln_idx"]))
        longest = sorted(lst, key=lambda r: (-r["fire_days"], r["start_day"], r["kiln_idx"]))[0]
        outliers = sorted([r for r in lst if r["outlier"]], key=lambda r: (r["yield_pct"], r["kiln_idx"]))
        month_stats[m] = {
            "month": m, "name": MONTH_NAMES[m - 1], "rows": lst,
            "total_good": mg, "total_loaded": ml, "total_special": ms,
            "weighted_yield": _dec_r1(Decimal(mg) * 100 / Decimal(ml)),
            "share_pct": _dec_r1(Decimal(mg) * 100 / Decimal(total_good)),
            "best_good": best_good, "worst_good": worst_good,
            "best_load": best_load, "worst_load": worst_load, "top3": top3,
            "max_temp": max_t, "min_temp": min_t,
            "max_temp_rows": max_t_rows, "min_temp_rows": min_t_rows, "avg_temp": avg_t,
            "best_yield": best_y, "worst_yield": worst_y,
            "first_start": start_rows[0], "last_start": start_rows[-1],
            "min_days": min(r["fire_days"] for r in lst),
            "max_days": max(r["fire_days"] for r in lst),
            "longest": longest, "outliers": outliers,
        }
        if mg > peak_total:
            peak_month, peak_total = m, mg
        if mg < low_total:
            low_month, low_total = m, mg

    max_temp = max(r["peak_temp_c"] for r in rows)
    min_temp = min(r["peak_temp_c"] for r in rows)
    totals = {
        "good": total_good, "loaded": total_loaded, "special": total_special, "firewood": total_firewood,
        "weighted_yield": _dec_r1(Decimal(total_good) * 100 / Decimal(total_loaded)),
        "weighted_special": _dec_r1(Decimal(total_special) * 100 / Decimal(total_good)),
        "weighted_wood": _dec_r1(Decimal(total_firewood) / Decimal(total_good)),
        "max_temp": max_temp, "min_temp": min_temp,
        "max_temp_rows": [r for r in rows if r["peak_temp_c"] == max_temp],
        "min_temp_rows": [r for r in rows if r["peak_temp_c"] == min_temp],
        "peak_month": peak_month, "peak_month_total": peak_total,
        "low_month": low_month, "low_month_total": low_total,
        "champion": ranked[0],
    }
    return {
        "meta": meta, "kilns": kilns, "kiln_by_id": kby, "kiln_order": [k["id"] for k in kilns],
        "rows": rows, "row_by_key": row_by_key, "by_kiln": by_kiln, "by_month": by_month,
        "box_by_kiln": box_by_kiln, "kiln_stats": kiln_stats, "month_stats": month_stats, "totals": totals,
    }


# ---------------------------------------------------------------- 看点文案
def insight(model, view, month):
    ms = model["month_stats"][month]
    name = ms["name"]
    if view == "kiln":
        return (f"{name}窑膛：{ms['best_load']['kiln']['name']} 装烧最多（{fmt_int(ms['best_load']['loaded_pieces'])} 件），"
                f"{ms['worst_load']['kiln']['name']} 最少（{fmt_int(ms['worst_load']['loaded_pieces'])} 件）；"
                f"当月装烧 {fmt_int(ms['total_loaded'])} 件，成品 {fmt_int(ms['total_good'])} 件，加权成品率 {fmt_pct(ms['weighted_yield'])}。")
    if view == "smoke":
        top = "、".join(f"{r['kiln']['name']} {fmt_int(r['good_pieces'])} 件" for r in ms["top3"])
        pk = model["totals"]["peak_month"]
        return (f"{name}窑火：八窑成品 {fmt_int(ms['total_good'])} 件，占全年 {fmt_pct(ms['share_pct'])}；{top} 居前。"
                f"全年单月峰值在{MONTH_NAMES[pk - 1]}（{fmt_int(model['totals']['peak_month_total'])} 件）。")
    if view == "cycle":
        lg = ms["longest"]
        return (f"{name}窑期：8 窑自 {date_cn(ms['first_start']['start_date'])} 至 {date_cn(ms['last_start']['start_date'])} 陆续开窑，"
                f"烧成 {ms['min_days']}–{ms['max_days']} 天；{lg['kiln']['name']} {date_cn(lg['start_date'])} 开窑最长（{lg['fire_days']} 天）。")
    if view == "heat":
        maxt = "、".join(r["kiln"]["name"] for r in ms["max_temp_rows"])
        mint = "、".join(r["kiln"]["name"] for r in ms["min_temp_rows"])
        tie = "与".join(r["kiln"]["name"] + MONTH_NAMES[r["firing_no"] - 1] for r in model["totals"]["max_temp_rows"])
        return (f"{name}窑温：最高 {fmt_temp(ms['max_temp'])}（{maxt}），最低 {fmt_temp(ms['min_temp'])}（{mint}），"
                f"均温 {fmt_temp(ms['avg_temp'])}；全年最高 {fmt_temp(model['totals']['max_temp'])} 为{tie}并列。")
    if view == "grade":
        if not ms["outliers"]:
            out = "当月无离群窑次。"
        else:
            items = "、".join(f"{r['kiln']['name']} {fmt_pct(r['yield_pct'])}" for r in ms["outliers"])
            out = f"当月离群 {len(ms['outliers'])} 次：{items}。"
        return (f"{name}成色：成品率最高 {fmt_pct(ms['best_yield']['yield_pct'])}（{ms['best_yield']['kiln']['name']}），"
                f"最低 {fmt_pct(ms['worst_yield']['yield_pct'])}（{ms['worst_yield']['kiln']['name']}），"
                f"加权 {fmt_pct(ms['weighted_yield'])}；{out}")
    raise ValueError(view)


# ---------------------------------------------------------------- 几何：平方化树图
def _sum(a):
    return sum(a)


def _strip_rects(areas, x, y, w, h):
    """短边成行：w>=h → 左侧竖条带；否则顶部横条带。与引擎同构。"""
    rects = []
    if w >= h:
        if not h > 0:
            return [dict(x=x, y=y, w=0.0, h=0.0) for _ in areas], dict(x=x, y=y, w=0.0, h=0.0)
        area = _sum(areas)
        sw = area / h
        cy = y
        for a in areas:
            ih = a / sw if sw > 0 else 0.0
            rects.append(dict(x=x, y=cy, w=sw, h=ih))
            cy += ih
        return rects, dict(x=x + sw, y=y, w=max(0.0, w - sw), h=h)
    if not w > 0:
        return [dict(x=x, y=y, w=0.0, h=0.0) for _ in areas], dict(x=x, y=y, w=0.0, h=0.0)
    area = _sum(areas)
    sh = area / w
    cx = x
    for a in areas:
        iw = a / sh if sh > 0 else 0.0
        rects.append(dict(x=cx, y=y, w=iw, h=sh))
        cx += iw
    return rects, dict(x=x, y=y + sh, w=w, h=max(0.0, h - sh))


def _worst_ratio(areas, x, y, w, h):
    laid, _ = _strip_rects(areas, x, y, w, h)
    worst = 0.0
    for r in laid:
        if not (r["w"] > 0) or not (r["h"] > 0):
            return float("inf")
        worst = max(worst, r["w"] / r["h"], r["h"] / r["w"])
    return worst


def squarify(values, x, y, w, h):
    n = len(values)
    if n == 0:
        return []
    total = _sum(values)
    if not (total > 0) or not (w > 0) or not (h > 0):
        return [dict(x=x, y=y, w=0.0, h=0.0) for _ in values]
    areas = [v * w * h / total for v in values]
    out = []
    pos = 0
    rx, ry, rw, rh = x, y, w, h
    while pos < n:
        rem = areas[pos:]
        if len(rem) == 1:
            laid, _ = _strip_rects(rem, rx, ry, rw, rh)
            out.extend(laid)
            break
        run = [rem[0]]
        best = _worst_ratio(run, rx, ry, rw, rh)
        k = 1
        while k < len(rem):
            cand = run + [rem[k]]
            wr = _worst_ratio(cand, rx, ry, rw, rh)
            if wr > best + 1e-9:
                break
            run = cand
            best = wr
            k += 1
        laid, left = _strip_rects(run, rx, ry, rw, rh)
        out.extend(laid)
        rx, ry, rw, rh = left["x"], left["y"], left["w"], left["h"]
        pos += len(run)
        if not (rw > 1e-9) or not (rh > 1e-9):
            while pos < n:
                out.append(dict(x=rx, y=ry, w=0.0, h=0.0))
                pos += 1
    return out


# ---------------------------------------------------------------- 几何：五视图
def layout(model, view, month=1, kiln="", W=1216, H=H_DESKTOP, compact=False, export=False):
    """返回指定视图的全部标记与静态层几何（与 reference/engine.js 规格一致）。"""
    marks = {}
    for r in model["rows"]:
        marks[r["key"]] = {"x": 0.0, "y": 0.0, "w": 0.0, "h": 0.0, "r": 0.0,
                           "opacity": 0.18 if (kiln and r["kiln_id"] != kiln) else 1.0}
    out = {"view": view, "W": W, "H": H, "compact": compact, "marks": marks,
           "band": {"x": 0.0, "y": 0.0, "w": 0.0, "h": 0.0, "opacity": 0.0},
           "ribbon_opacity": {k["id"]: 0.0 for k in model["kilns"]}}

    if view == "kiln":
        x0 = 6 if compact else 12
        x1 = W - (6 if compact else 12)
        y0 = 28 if compact else 34
        y1 = H - (12 if compact else 16)
        row_gap = 22 if compact else 28
        col_gap = 6 if compact else 10
        gw = (x1 - x0 - 3 * col_gap) / 4
        gh = (y1 - y0 - row_gap) / 2
        inset = 1 if compact else 1.5
        panels = []
        for i, k in enumerate(model["kilns"]):
            px = x0 + (i % 4) * (gw + col_gap)
            py = y0 + (i // 4) * (gh + row_gap)
            rs = model["by_kiln"][k["id"]]
            cells = squarify([r["loaded_pieces"] for r in rs], px, py, gw, gh)
            for r, c in zip(rs, cells):
                m = marks[r["key"]]
                m["x"] = c["x"] + inset
                m["y"] = c["y"] + inset
                m["w"] = max(1.2, c["w"] - 2 * inset)
                m["h"] = max(1.2, c["h"] - 2 * inset)
                m["r"] = 2.6 if compact else 4.0
            total = model["kiln_stats"][k["id"]]["total_loaded"]
            panels.append({"kiln": k["id"], "x": px, "y": py, "w": gw, "h": gh, "total": total})
        out["axes"] = {"view": "kiln", "plot": {"x0": x0, "y0": y0, "x1": x1, "y1": y1}, "panels": panels}
        return out

    if view == "smoke":
        x0 = 44 if compact else 60
        x1 = W - (12 if compact else 22)
        y0 = 36 if compact else 44
        y1 = H - (36 if compact else 44)
        mid = (y0 + y1) / 2
        month_x = lambda mm: x0 + (mm - 1) / 11 * (x1 - x0)
        max_total = max(model["month_stats"][m]["total_good"] for m in range(1, 13))
        unit = (y1 - y0) * 0.84 / max_total
        sel_w = 8 if compact else 9
        norm_w = 5.2 if compact else 6
        months = []
        for mm in range(1, 13):
            lst = model["by_month"][mm]
            total = model["month_stats"][mm]["total_good"]
            total_h = total * unit
            cum = 0.0
            for r in lst:
                th = r["good_pieces"] * unit
                cy = mid + (cum + th / 2 - total_h / 2)
                w = sel_w if r["firing_no"] == month else norm_w
                m = marks[r["key"]]
                m["x"] = month_x(mm) - w / 2
                m["y"] = cy - th / 2
                m["w"] = w
                m["h"] = th
                m["r"] = w / 2
                cum += th
            months.append({"m": mm, "x": month_x(mm), "total": total, "topY": mid - total * unit / 2})
        for k in model["kilns"]:
            out["ribbon_opacity"][k["id"]] = (0.62 if k["id"] == kiln else 0.10) if kiln else 0.38
        out["band"] = {"x": month_x(month) - (12 if compact else 16), "y": y0,
                       "w": 24 if compact else 32, "h": y1 - y0, "opacity": 1.0}
        out["axes"] = {"view": "smoke", "plot": {"x0": x0, "y0": y0, "x1": x1, "y1": y1}, "months": months}
        return out

    if view == "cycle":
        x0 = 48 if compact else 62
        x1 = W - (10 if compact else 20)
        y0 = 34 if compact else 42
        y1 = H - (34 if compact else 42)
        row_h = (y1 - y0) / 8
        bar_h = min(11 if compact else 15, row_h * 0.46)
        x_day = lambda d: x0 + (d - 1) / 365 * (x1 - x0)
        for r in model["rows"]:
            row_y = y0 + (r["kiln_idx"] + 0.5) * row_h
            m = marks[r["key"]]
            m["x"] = x_day(r["start_day"])
            m["y"] = row_y - bar_h / 2
            m["w"] = max(0.8, x_day(r["start_day"] + r["fire_days"]) - m["x"])
            m["h"] = bar_h
            m["r"] = min(bar_h / 2, 5)
        bs, be = MONTH_STARTS[month - 1], MONTH_STARTS[month]
        out["band"] = {"x": x_day(bs), "y": y0, "w": x_day(be) - x_day(bs), "h": y1 - y0, "opacity": 1.0}
        boundaries = [x_day(MONTH_STARTS[m - 1]) for m in range(1, 13)] + [x_day(366)]
        month_ticks = [{"m": m, "x": (x_day(MONTH_STARTS[m - 1]) + x_day(MONTH_STARTS[m])) / 2} for m in range(1, 13)]
        rows = [{"kiln": k["id"], "y": y0 + (i + 0.5) * row_h} for i, k in enumerate(model["kilns"])]
        out["axes"] = {"view": "cycle", "plot": {"x0": x0, "y0": y0, "x1": x1, "y1": y1},
                       "boundaries": boundaries, "months": month_ticks, "rows": rows}
        return out

    if view == "heat":
        x0 = 48 if compact else 62
        x1 = W - (12 if compact else 22)
        y0 = 36 if compact else 44
        y1 = H - (30 if compact else 38)
        row_h = (y1 - y0) / 8
        ridge_h = row_h * 0.68
        x_t = lambda t: x0 + (t - T_MIN) / (T_MAX - T_MIN) * (x1 - x0)
        samples = max(2, round((x1 - x0) / KDE_STEP))
        r_norm = 3.1 if compact else 3.8
        r_sel = 4.5 if compact else 5.3
        ridges = []
        for i, k in enumerate(model["kilns"]):
            base_y = y0 + (i + 0.86) * row_h
            temps = [r["peak_temp_c"] for r in model["by_kiln"][k["id"]]]
            vals = []
            for j in range(samples + 1):
                x = x0 + j * (x1 - x0) / samples
                t = T_MIN + (x - x0) / (x1 - x0) * (T_MAX - T_MIN)
                vals.append({"x": x, "t": t, "s": kde(temps, t)})
            smax = max(v["s"] for v in vals)
            peak = vals[0]
            for v in vals:
                if v["s"] > peak["s"]:
                    peak = v
            ridges.append({"kiln": k["id"], "baseY": base_y, "topY": base_y - ridge_h, "ridgeH": ridge_h,
                           "peakT": peak["t"], "peakX": peak["x"], "samples": len(vals),
                           "heights": [v["s"] / smax * ridge_h for v in vals]})
            for r in model["by_kiln"][k["id"]]:
                rr = r_sel if r["firing_no"] == month else r_norm
                cxp = x_t(r["peak_temp_c"])
                m = marks[r["key"]]
                m["x"] = cxp - rr
                m["y"] = base_y - rr
                m["w"] = 2 * rr
                m["h"] = 2 * rr
                m["r"] = rr
        out["axes"] = {"view": "heat", "plot": {"x0": x0, "y0": y0, "x1": x1, "y1": y1},
                       "ticks": [{"t": t, "x": x_t(t)} for t in T_TICKS],
                       "rows": [{"kiln": k["id"], "y": y0 + (i + 0.86) * row_h} for i, k in enumerate(model["kilns"])],
                       "ridges": ridges}
        return out

    if view == "grade":
        x0 = 48 if compact else 62
        x1 = W - (12 if compact else 22)
        y0 = 34 if compact else 42
        y1 = H - (30 if compact else 38)
        row_h = (y1 - y0) / 8
        box_h = row_h * 0.28
        x_y = lambda v: x0 + (v - Y_MIN) / (Y_MAX - Y_MIN) * (x1 - x0)
        r_norm = 2.9 if compact else 3.7
        r_sel = 4.2 if compact else 5.1
        boxes = []
        for i, k in enumerate(model["kilns"]):
            box_cy = y0 + (i + 0.40) * row_h
            strip_cy = y0 + (i + 0.84) * row_h
            b = model["kiln_stats"][k["id"]]["box"]
            boxes.append({"kiln": k["id"], "boxCy": box_cy, "stripCy": strip_cy, "boxH": box_h,
                          "q1": b["q1"], "med": b["med"], "q3": b["q3"], "low": b["low"], "high": b["high"],
                          "outliers": len(b["outliers"]),
                          "xQ1": x_y(b["q1"]), "xQ3": x_y(b["q3"]), "xMed": x_y(b["med"]),
                          "xLow": x_y(b["low"]), "xHigh": x_y(b["high"])})
            for r in model["by_kiln"][k["id"]]:
                rr = r_sel if r["firing_no"] == month else r_norm
                cxp = x_y(r["yield_pct"])
                m = marks[r["key"]]
                m["x"] = cxp - rr
                m["y"] = strip_cy - rr
                m["w"] = 2 * rr
                m["h"] = 2 * rr
                m["r"] = rr
        out["axes"] = {"view": "grade", "plot": {"x0": x0, "y0": y0, "x1": x1, "y1": y1},
                       "ticks": [{"v": v, "x": x_y(v)} for v in Y_TICKS], "boxes": boxes}
        return out

    raise ValueError(view)


# ---------------------------------------------------------------- CSV / 表
def csv_rows(model):
    out = []
    for k in model["kilns"]:
        for r in model["by_kiln"][k["id"]]:
            out.append([
                r["kiln"]["name"], r["kiln"]["type"], str(r["firing_no"]), r["start_date"],
                str(r["fire_days"]), str(r["peak_temp_c"]), str(r["firewood_kg"]),
                str(r["loaded_pieces"]), str(r["good_pieces"]), f"{r['yield_pct']:.1f}",
                str(r["special_pieces"]), f"{r['special_pct']:.1f}", f"{r['wood_per_piece']:.1f}",
                "是" if r["outlier"] else "否",
            ])
    return out


def table_rows(model):
    """数据表 13 列（不含窑型），行序 K1→K8 × 窑次 1→12。"""
    out = []
    for k in model["kilns"]:
        for r in model["by_kiln"][k["id"]]:
            out.append([
                r["kiln"]["name"], f"第 {r['firing_no']} 窑", r["start_date"],
                str(r["fire_days"]), str(r["peak_temp_c"]), fmt_int(r["firewood_kg"]),
                fmt_int(r["loaded_pieces"]), fmt_int(r["good_pieces"]), f"{r['yield_pct']:.1f}",
                fmt_int(r["special_pieces"]), f"{r['special_pct']:.1f}", f"{r['wood_per_piece']:.1f}",
                "是" if r["outlier"] else "否",
            ])
    return out


def build_csv_text(model):
    def cell(v):
        return '"' + str(v).replace('"', '""') + '"'
    lines = [",".join(cell(c) for c in CSV_HEADER)]
    for row in csv_rows(model):
        lines.append(",".join(cell(c) for c in row))
    return "\ufeff" + "\r\n".join(lines) + "\r\n"


if __name__ == "__main__":
    m = build_model()
    t = m["totals"]
    print("rows", len(m["rows"]), "good", t["good"], "loaded", t["loaded"],
          "wy", t["weighted_yield"], "special", t["special"], "ws", t["weighted_special"],
          "wood", t["weighted_wood"], "champ", t["champion"]["name"], "maxT", t["max_temp"])
    for k in m["kilns"]:
        s = m["kiln_stats"][k["id"]]
        print(k["id"], k["name"], s["total_good"], "rank", s["rank"], "tied", s["tied"],
              "outliers", s["outlier_count"])
    for mm in range(1, 13):
        print(mm, insight(m, "smoke", mm))
