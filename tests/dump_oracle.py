#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""重建 evidence/oracle.txt：只读 input/data/ 的独立复算全文（口径 / 窑榜 / 箱线 / 月度 / 60 条看点 / 几何抽检 / CSV 抽检）。

用法（包根）：
    python tests/dump_oracle.py
"""
from __future__ import annotations

import sys
from pathlib import Path

TESTS = Path(__file__).resolve().parent
ROOT = TESTS.parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))
import oracle as O  # noqa: E402

OUT = ROOT / "evidence" / "oracle.txt"


def main() -> int:
    m = O.build_model()
    t = m["totals"]
    L = []
    A = L.append
    A("一窑青花 · 2026 青岚八窑柴烧档案 — 独立复算（oracle）")
    A("=" * 72)
    A("来源：只读 input/data/{kilns.json, firings.csv, meta.json}；不引用 reference/ 代码与 reference/data.js。")
    A("重建：python tests/dump_oracle.py")
    A("")
    A("## 1. 年度总览（KPI）")
    A("- 装烧件数 = %d；成品件数 = %s；成品率（加权）= %s" % (t["loaded"], O.fmt_int(t["good"]), O.fmt_pct(t["weighted_yield"])))
    A("- 窑变精品 = %s 件（%s）；松柴 = %s kg；单件柴耗（加权）= %.1f kg" % (
        O.fmt_int(t["special"]), O.fmt_pct(t["weighted_special"]), O.fmt_int(t["firewood"]), t["weighted_wood"]))
    A("- 最高火温 = %s：%s 并列；最低火温 = %s：%s" % (
        O.fmt_temp(t["max_temp"]), " 与 ".join(r["kiln"]["name"] + O.MONTH_NAMES[r["firing_no"] - 1] for r in t["max_temp_rows"]),
        O.fmt_temp(t["min_temp"]), "、".join(r["kiln"]["name"] + O.MONTH_NAMES[r["firing_no"] - 1] for r in t["min_temp_rows"])))
    A("- 窑魁 = %s（成品 %s 件，窑榜第 1）" % (t["champion"]["name"], O.fmt_int(m["kiln_stats"][t["champion"]["id"]]["total_good"])))
    A("- 单月成品峰 = %s %s 件；谷 = %s %s 件" % (
        O.MONTH_NAMES[t["peak_month"] - 1], O.fmt_int(t["peak_month_total"]),
        O.MONTH_NAMES[t["low_month"] - 1], O.fmt_int(t["low_month_total"])))
    A("- 无窑变精品（special_pieces=0）的窑次 = %d 个：%s" % (
        sum(1 for r in m["rows"] if r["special_pieces"] == 0),
        "、".join(r["key"] for r in m["rows"] if r["special_pieces"] == 0)))
    A("")
    A("## 2. 窑榜（成品件数降序；并列同名次、后续跳号）")
    for k in sorted(m["kilns"], key=lambda k: (m["kiln_stats"][k["id"]]["rank"], k["id"])):
        s = m["kiln_stats"][k["id"]]
        A("- %s %s｜窑榜第 %d%s｜成品 %s / 装烧 %s（%s）｜精品 %s 件（%s）｜松柴 %s kg（%.1f kg/件）｜火温 %d–%d℃｜成品率 %.1f–%.1f%%" % (
            k["id"], k["name"], s["rank"], "（并列）" if s["tied"] else "",
            O.fmt_int(s["total_good"]), O.fmt_int(s["total_loaded"]), O.fmt_pct(s["weighted_yield"]),
            O.fmt_int(s["total_special"]), O.fmt_pct(s["weighted_special"]), O.fmt_int(s["total_firewood"]),
            s["weighted_wood"], s["temp_min"], s["temp_max"], s["yield_min"], s["yield_max"]))
    A("")
    A("## 3. 箱线（R type-7 分位；须线 = 1.5×IQR 围栏内最极端观测；离群 = 围栏外）")
    for k in m["kilns"]:
        s = m["kiln_stats"][k["id"]]
        b = s["box"]
        A("- %s %s：Q1=%.4f 中位=%.4f Q3=%.4f IQR=%.4f｜下围栏=%.4f 上围栏=%.4f｜须线 %.1f–%.1f｜离群 %s｜离群窑次 %d" % (
            k["id"], k["name"], b["q1"], b["med"], b["q3"], b["iqr"], b["loF"], b["hiF"], b["low"], b["high"],
            ("、".join("%.1f" % v for v in b["outliers"]) if b["outliers"] else "无"), s["outlier_count"]))
    A("- 边界：赤石窑七月 68.5%（165/241）< 79.3750 → 低离群；松烟窑十一月 98.1%（255/260）> 94.1750 → 高离群。")
    A("- 边界：青岚窑 Q1 89.9750 / Q3 91.5250 / IQR 1.5500；听泉窑与竹坞窑成品合计同为 3,180 → 并列第 3，下一名陶然窑第 5。")
    A("")
    A("## 4. 月度汇总（加权成品率 = Σgood ÷ Σloaded；占比 = 月成品 ÷ 24,500）")
    for mm in range(1, 13):
        s = m["month_stats"][mm]
        A("- %s（第 %d 窑）：成品 %s / 装烧 %s（%s，占 %s）｜精品 %s｜火温最高 %d（%s）最低 %d（%s），均温 %.1f℃｜成品率最高 %.1f%%（%s）最低 %.1f%%（%s）｜开窑 %s—%s｜烧成 %d–%d 天，最长 %s %d 天｜离群 %s" % (
            s["name"], mm, O.fmt_int(s["total_good"]), O.fmt_int(s["total_loaded"]), O.fmt_pct(s["weighted_yield"]), O.fmt_pct(s["share_pct"]),
            O.fmt_int(s["total_special"]),
            s["max_temp"], "、".join(r["kiln"]["name"] for r in s["max_temp_rows"]),
            s["min_temp"], "、".join(r["kiln"]["name"] for r in s["min_temp_rows"]), s["avg_temp"],
            s["best_yield"]["yield_pct"], s["best_yield"]["kiln"]["name"], s["worst_yield"]["yield_pct"], s["worst_yield"]["kiln"]["name"],
            s["first_start"]["start_date"], s["last_start"]["start_date"],
            s["min_days"], s["max_days"], s["longest"]["kiln"]["name"], s["longest"]["fire_days"],
            ("、".join(r["key"] for r in s["outliers"]) if s["outliers"] else "无")))
    A("")
    A("## 5. 五视图 × 十二窑次看点（60 条；页面与测试共用 oracle.insight）")
    for v in O.VIEWS:
        A("### %s（%s）" % (O.VIEW_LABELS[v], v))
        for mm in range(1, 13):
            A("- %02d｜%s" % (mm, O.insight(m, v, mm)))
    A("")
    A("## 6. 几何抽检（oracle.layout；W=1216 / H=470 / 非紧凑；实际页面以实测 W 为准）")
    for v in O.VIEWS:
        lay = O.layout(m, v, 9, "", 1216, 470, False)
        keys = ["k1-m1", "k5-m7", "k2-m11", "k8-m12"]
        parts = []
        for key in keys:
            mm = lay["marks"][key]
            parts.append("%s(x=%.2f,y=%.2f,w=%.2f,h=%.2f,r=%.2f,op=%.2f)" % (key, mm["x"], mm["y"], mm["w"], mm["h"], mm["r"], mm["opacity"]))
        A("- %s · 九月：%s" % (v, "；".join(parts)))
    km = O.layout(m, "kiln", 1, "", 1216, 470, False)
    A("- 窑膛面板（装烧合计）：" + "；".join("%s %.0f×%.0f total=%d" % (p["kiln"], p["w"], p["h"], p["total"]) for p in km["axes"]["panels"]))
    sm = O.layout(m, "smoke", 1, "", 1216, 470, False)
    A("- 窑火月合计（topY）：" + "；".join("%d月 %d topY=%.1f" % (x["m"], x["total"], x["topY"]) for x in sm["axes"]["months"]))
    hm = O.layout(m, "heat", 1, "", 1216, 470, False)
    A("- 窑温山脊峰位：" + "；".join("%s peakT=%.1f℃ peakX=%.1f" % (r["kiln"], r["peakT"], r["peakX"]) for r in hm["axes"]["ridges"]))
    gm = O.layout(m, "grade", 1, "", 1216, 470, False)
    A("- 成色箱体：" + "；".join("%s Q1=%.2f med=%.2f Q3=%.2f low=%.2f high=%.2f" % (b["kiln"], b["q1"], b["med"], b["q3"], b["low"], b["high"]) for b in gm["axes"]["boxes"]))
    A("")
    A("## 7. CSV / 数据表抽检")
    rows = O.csv_rows(m)
    A("- CSV：表头 + %d 行 × %d 列；UTF-8 BOM + CRLF + 全字段引号；离群列「是」%d 行；与视图/窑次/窑口无关。" % (
        len(rows), len(O.CSV_HEADER), sum(1 for r in rows if r[-1] == "是")))
    A("- CSV 首行：" + " | ".join(rows[0]))
    A("- CSV 赤石窑七月（第 55 行数据）：" + " | ".join(rows[4 * 12 + 6]))
    A("- CSV 松烟窑十一月（第 23 行数据）：" + " | ".join(rows[1 * 12 + 10]))
    trows = O.table_rows(m)
    A("- 数据表：13 列 × %d 行（不含窑型）；首行：%s" % (len(trows), " | ".join(trows[0])))
    A("- 数据表 赤石窑七月：" + " | ".join(trows[4 * 12 + 6]))
    A("")
    A("## 8. 派生逐行（关键行）")
    for key in ["k1-m1", "k1-m9", "k2-m11", "k5-m7", "k6-m5", "k7-m1", "k7-m12", "k8-m11"]:
        r = m["row_by_key"][key]
        A("- %s %s 第 %d 窑｜开窑 %s 烧成 %d 天｜火温 %d℃｜松柴 %d kg｜装烧 %d 成品 %d｜成品率 %.1f%%｜精品 %d（%.1f%%）｜单件柴耗 %.1f kg｜离群=%s" % (
            r["kiln"]["name"], r["key"], r["firing_no"], r["start_date"], r["fire_days"], r["peak_temp_c"], r["firewood_kg"],
            r["loaded_pieces"], r["good_pieces"], r["yield_pct"], r["special_pieces"], r["special_pct"], r["wood_per_piece"],
            "是" if r["outlier"] else "否"))
    A("")
    A("（全部数值为虚构合成；仅用于出题与评测。）")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(("\n".join(L) + "\n").encode("utf-8"))
    print("wrote evidence/oracle.txt (%d lines)" % len(L))
    return 0


if __name__ == "__main__":
    sys.exit(main())
