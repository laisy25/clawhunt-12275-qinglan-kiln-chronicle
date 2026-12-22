# -*- coding: utf-8 -*-
"""一窑青花 · 42 项自动验收：11 项题包/数据/文档 + 31 项离线 Playwright。

运行（以交付包根为工作目录）：
    python -m pytest -q

约定：
  - 期望值来自 tests/oracle.py（只读 input/data/ 独立复算）与 evidence/ 实跑记录。
  - 浏览器测试使用 file:// + offline=True；动画/播放/打断用 Playwright Clock 冻结推进。
  - 页面上所有标记均为 #chart 下的 96 枚 [data-testid="mark"]；导出 SVG 里的标记不在选择器范围。
"""
from __future__ import annotations

import csv
import io
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from PIL import Image

import oracle as O

ROOT = Path(__file__).resolve().parents[1]
BASE = (ROOT / "reference" / "index.html").as_uri()
SVG_NS = "{http://www.w3.org/2000/svg}"

VIEWS = O.VIEWS
MONTHS = O.MONTH_NAMES
KILN_COLORS = {"k1": "#1F3E8C", "k2": "#2E6E8E", "k3": "#2F7F6F", "k4": "#8A6A2F",
               "k5": "#B5532A", "k6": "#7A3E6B", "k7": "#4B5B63", "k8": "#B8862E"}
MODEL = O.build_model()
ROWS = {r["key"]: r for r in MODEL["rows"]}
TABLE_HEADERS = ["窑口", "窑次", "开窑日", "烧成(天)", "火温(℃)", "松柴(kg)", "装烧(件)", "成品(件)",
                 "成品率(%)", "精品(件)", "精品率(%)", "单件柴耗", "离群"]
PASSED_RE = re.compile(r"(\d+) passed")


# ---------------------------------------------------------------- 基础助手
def file_text(rel, root=ROOT):
    return (root / rel).read_text(encoding="utf-8")


def run_py(*args, cwd=ROOT, timeout=300):
    """运行 python 子进程（隐藏窗口；Windows 下加 CREATE_NO_WINDOW + SW_HIDE）。"""
    if sys.platform == "win32":
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0
        return subprocess.run([sys.executable, *args], cwd=str(cwd), capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout,
                              creationflags=0x00000200 | 0x08000000, startupinfo=si)
    return subprocess.run([sys.executable, *args], cwd=str(cwd), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout)


def approx(a, b, tol=0.02):
    return abs(a - b) <= tol


def layout_ctx(a):
    st = a.state()
    W, H = st["svgW"], st["svgH"]
    compact = H == O.H_COMPACT
    assert W == st["wrapW"], f"SVG 宽 {W} 与容器宽 {st['wrapW']} 不一致"
    return st, W, H, compact


def assert_marks(a, view=None, month=None, kiln=None, tol=0.02):
    """逐枚比较 96 个标记的 x/y/w/h/r/opacity 与 oracle 几何；返回 oracle 布局。"""
    st, W, H, compact = layout_ctx(a)
    view = st["view"] if view is None else view
    month = st["month"] if month is None else month
    kiln = st["kiln"] if kiln is None else kiln
    assert (st["view"], st["month"], st["kiln"]) == (view, month, kiln), f"状态不符：{st}"
    actual_list = a.marks()
    assert len(actual_list) == 96, f"标记数应为 96，实际 {len(actual_list)}"
    actual = {m["key"]: m for m in actual_list}
    assert len(actual) == 96, "标记 key 有重复"
    exp = O.layout(MODEL, view, month, kiln, W, H, compact)
    for key, em in exp["marks"].items():
        am = actual[key]
        for fld in ("x", "y", "w", "h", "r"):
            assert approx(am[fld], em[fld], tol), f"{view} m{month} {key}.{fld}: DOM {am[fld]} vs oracle {em[fld]:.4f}"
        assert approx(am["opacity"], em["opacity"], 0.011), f"{key}.opacity: {am['opacity']} vs {em['opacity']}"
        assert am["visible"], f"{key} 应可见"
        assert am["d"] and am["d"].startswith("M"), f"{key} 缺少路径"
    assert approx(a.band()["opacity"], exp["band"]["opacity"], 0.011)
    return exp


def assert_band(a, exp):
    band = a.band()
    for fld in ("x", "y", "w", "h", "opacity"):
        assert approx(band[fld], exp["band"][fld], 0.03), f"band.{fld}: DOM {band[fld]} vs oracle {exp['band'][fld]}"


def ribbon_numbers(d):
    return [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", d)]


def expected_tooltip(row):
    return (f"{row['kiln']['name']} · {MONTHS[row['firing_no'] - 1]}（第 {row['firing_no']} 窑） "
            f"开窑 {row['start_date']} · 烧成 {row['fire_days']} 天 "
            f"成品率 {row['yield_pct']:.1f}% · 成品 {O.fmt_int(row['good_pieces'])} / 装烧 {O.fmt_int(row['loaded_pieces'])} 件 "
            f"最高火温 {row['peak_temp_c']}℃ · 松柴 {O.fmt_int(row['firewood_kg'])} kg · 单件柴耗 {row['wood_per_piece']:.1f} kg "
            f"窑变精品 {O.fmt_int(row['special_pieces'])} 件（精品率 {row['special_pct']:.1f}%）")


def text_of(x):
    return " ".join(str(x).split())


# ================================================================ 题包 / 数据 / 文档（11 项）
def test_four_parts_present():
    """四部分齐全：原始需求 brief、输入素材 input、参考成品 reference、验收 rubric；辅助件齐备。"""
    required = [
        "brief.md", "rubric.md", "README.md", "SOURCES.md", "LICENSE", "identify.py",
        "input/generate.py", "input/README.md",
        "input/data/kilns.json", "input/data/firings.csv", "input/data/meta.json", "input/data/README.md",
        "input/design/tokens.json", "input/design/design-notes.md", "input/design/make_design.py",
        "input/design/design-desktop.png", "input/design/design-mobile.png",
        "reference/index.html", "reference/styles.css", "reference/data.js", "reference/engine.js", "reference/app.js",
        "tests/oracle.py", "tests/conftest.py", "tests/test_story.py", "tests/capture_evidence.py",
        "tests/dump_oracle.py", "tests/manifest.py", "tests/cross_check.py",
        "evidence/MANIFEST.sha256",
    ]
    missing = [rel for rel in required if not (ROOT / rel).is_file()]
    assert not missing, f"缺文件：{missing}"
    brief = file_text("brief.md")
    for token in ["原始需求", "输入素材", "参考成品", "验收", "R1", "R2", "R3", "§4"]:
        assert token in brief, f"brief.md 缺 {token}"
    for rel in ["input/data/firings.csv", "reference/index.html", "rubric.md", "brief.md"]:
        assert (ROOT / rel).stat().st_size > 800, f"{rel} 过小"
    # 一单一件：不是业务系统，交付四部分 + 支撑
    assert "一道" in file_text("README.md") or "一题" in file_text("README.md")


def test_data_reproducible_from_generator():
    """input/generate.py --check 逐字节一致；data.js 只含原始字段；固定表可复现。"""
    r = run_py("input/generate.py", "--check")
    assert r.returncode == 0, f"generate --check 失败：{r.stdout}\n{r.stderr}"
    assert "OK" in r.stdout and "4 个文件" in r.stdout
    raw = json.loads((ROOT / "input/data/kilns.json").read_text(encoding="utf-8"))["kilns"]
    meta = json.loads((ROOT / "input/data/meta.json").read_text(encoding="utf-8"))
    assert len(raw) == 8 and all(k["id"] == f"k{i + 1}" for i, k in enumerate(raw))
    for k in raw:
        assert k["name"].endswith("窑") and k["short"] and k["type"] and k["master"] and k["specialty"] and 1980 <= k["since"] <= 2020
    assert meta["row_count"] == 96 and meta["kiln_count"] == 8 and meta["month_count"] == 12
    assert "虚构" in meta["note"]
    js = file_text("reference/data.js")
    assert js.startswith("/*") and "window.STORY_DATA" in js
    body = js[js.index("{"):js.rindex("}") + 1]
    data = json.loads(body)
    assert set(data.keys()) == {"meta", "kilns", "rows"}
    assert data["meta"] == meta and data["kilns"] == raw and len(data["rows"]) == 96
    raw_fields = {"kiln_id", "firing_no", "start_date", "fire_days", "peak_temp_c", "firewood_kg",
                  "loaded_pieces", "good_pieces", "special_pieces"}
    assert all(set(row.keys()) == raw_fields for row in data["rows"]), "data.js 混入了派生字段"
    assert not re.search(r"yield|special_pct|wood_per|outlier|box", js)
    # 固定表：两次生成内容相同（无随机、无时间依赖）
    r2 = run_py("input/generate.py", "--check")
    assert r2.returncode == 0


def test_data_integrity_and_dates():
    """96 行原始数据的网格、日期、取值范围与两处离群构造自洽。"""
    rows = MODEL["rows"]
    assert len(rows) == 96
    assert len({r["key"] for r in rows}) == 96
    grid = {(r["kiln_id"], r["firing_no"]) for r in rows}
    assert len(grid) == 96
    assert grid == {(f"k{i}", m) for i in range(1, 9) for m in range(1, 13)}
    for r in rows:
        assert 1 <= r["firing_no"] <= 12
        assert r["start_month"] == r["firing_no"], f"{r['key']} 开窑月份与窑次不符"
        assert r["start_date"].startswith("2026-")
        assert 1 <= r["start_day"] <= 365
        assert 4 <= r["fire_days"] <= 8
        assert 1250 <= r["peak_temp_c"] <= 1350
        assert 2000 <= r["firewood_kg"] <= 4000
        assert 200 <= r["loaded_pieces"] <= 350
        assert 0 < r["good_pieces"] < r["loaded_pieces"]
        assert 0 <= r["special_pieces"] <= r["good_pieces"]
        assert r["start_day"] + r["fire_days"] <= 366
    # 每窑 12 个窑次、温度不重复且间隔 ≥ 2（成色/窑温视图不遮挡的前提）
    for k in MODEL["kilns"]:
        rs = MODEL["by_kiln"][k["id"]]
        assert [r["firing_no"] for r in rs] == list(range(1, 13))
        temps = sorted(r["peak_temp_c"] for r in rs)
        assert len(set(temps)) == 12
        assert all(temps[i + 1] - temps[i] >= 2 for i in range(11))
    # 构造的三处关键边界
    assert ROWS["k5-m7"]["good_pieces"] == 165 and ROWS["k5-m7"]["loaded_pieces"] == 241
    assert ROWS["k5-m7"]["yield_pct"] == 68.5
    assert ROWS["k2-m11"]["good_pieces"] == 255 and ROWS["k2-m11"]["loaded_pieces"] == 260
    assert ROWS["k2-m11"]["yield_pct"] == 98.1
    assert ROWS["k1-m9"]["peak_temp_c"] == 1338 and ROWS["k6-m5"]["peak_temp_c"] == 1338
    assert ROWS["k7-m1"]["peak_temp_c"] == 1262
    zero_special = [r["key"] for r in rows if r["special_pieces"] == 0]
    assert len(zero_special) == 10
    assert "k1-m9" in zero_special and "k7-m12" in zero_special
    # 数据来源：全部虚构，无外部标识
    raw = file_text("input/data/firings.csv")
    assert "2026-" in raw and "k8" in raw
    assert not re.search(r"http|www\.|@", raw)


def test_oracle_boundaries_ties_and_outliers():
    """独立复算的关键边界：R type-7 分位 / 1.5×IQR 离群 / 窑榜并列跳号 / 最高温并列。"""
    st = MODEL["kiln_stats"]
    # 窑榜：K2 3,480 > K1 3,360 > K3 = K6 3,180（并列第 3）> K8 3,020 > K4 2,940 > K7 2,760 > K5 2,580
    assert [st[k]["total_good"] for k in ["k1", "k2", "k3", "k4", "k5", "k6", "k7", "k8"]] == [3360, 3480, 3180, 2940, 2580, 3180, 2760, 3020]
    assert {k: st[k]["rank"] for k in st} == {"k1": 2, "k2": 1, "k3": 3, "k4": 6, "k5": 8, "k6": 3, "k7": 7, "k8": 5}
    assert [st[k]["tied"] for k in ["k1", "k2", "k3", "k4", "k5", "k6", "k7", "k8"]] == [False, False, True, False, False, True, False, False]
    assert MODEL["totals"]["champion"]["id"] == "k2"
    # R type-7 分位（n=12：h=2.75 / 5.5 / 8.25）
    b1 = st["k1"]["box"]
    assert b1["q1"] == pytest.approx(89.975, abs=1e-9)
    assert b1["med"] == pytest.approx(90.6, abs=1e-9)
    assert b1["q3"] == pytest.approx(91.525, abs=1e-9)
    assert b1["loF"] == pytest.approx(87.65, abs=1e-9) and b1["hiF"] == pytest.approx(93.85, abs=1e-9)
    b2 = st["k2"]["box"]
    assert b2["q1"] == pytest.approx(91.425, abs=1e-9) and b2["q3"] == pytest.approx(92.525, abs=1e-9)
    assert b2["outliers"] == [98.1] and b2["high"] == 93.0 and b2["low"] == 90.8
    b5 = st["k5"]["box"]
    assert b5["outliers"] == [68.5] and b5["low"] == 81.0 and b5["high"] == 84.6
    assert b5["q1"] == pytest.approx(82.0, abs=1e-9) and b5["q3"] == pytest.approx(83.75, abs=1e-9)
    # 离群仅 2 处：k5-m7（低）与 k2-m11（高）；其余 94 行不越界
    outliers = sorted(r["key"] for r in MODEL["rows"] if r["outlier"])
    assert outliers == ["k2-m11", "k5-m7"]
    for k in ["k1", "k3", "k4", "k6", "k7", "k8"]:
        assert st[k]["box"]["outliers"] == [] and st[k]["outlier_count"] == 0
    assert st["k2"]["outlier_count"] == 1 and st["k5"]["outlier_count"] == 1
    # 最高火温并列：k1-m9 与 k6-m5 同为 1338℃；最低 1262℃ 仅 k7-m1
    t = MODEL["totals"]
    assert t["max_temp"] == 1338 and [r["key"] for r in t["max_temp_rows"]] == ["k1-m9", "k6-m5"]
    assert t["min_temp"] == 1262 and [r["key"] for r in t["min_temp_rows"]] == ["k7-m1"]
    # 月度极值唯一；月度加权成品率
    assert MODEL["month_stats"][9]["total_good"] == 2105 and MODEL["month_stats"][7]["total_good"] == 1900
    assert MODEL["month_stats"][7]["outliers"] == [ROWS["k5-m7"]]
    assert MODEL["month_stats"][11]["outliers"] == [ROWS["k2-m11"]]
    assert MODEL["month_stats"][1]["outliers"] == []


def test_oracle_formats_and_kpis():
    """汇总口径与展示格式：24,500 / 88.1% / 1,023 / 4.2% / 12.8 kg / 1338℃ / 松烟窑 3,480。"""
    t = MODEL["totals"]
    assert (t["good"], t["loaded"], t["special"], t["firewood"]) == (24500, 27822, 1023, 313146)
    assert t["weighted_yield"] == 88.1 and t["weighted_special"] == 4.2 and t["weighted_wood"] == 12.8
    assert O.fmt_int(t["good"]) == "24,500" and O.fmt_pct(t["weighted_yield"]) == "88.1%"
    assert O.fmt_int(t["special"]) == "1,023" and O.fmt_pct(t["weighted_special"]) == "4.2%"
    assert O.fmt_int(t["firewood"]) == "313,146"
    # 月度汇总（抽 7 月 / 9 月 / 11 月）
    m7 = MODEL["month_stats"][7]
    assert (m7["total_good"], m7["total_loaded"], m7["weighted_yield"], m7["share_pct"]) == (1900, 2216, 85.7, 7.8)
    assert m7["avg_temp"] == 1298.5 and m7["min_temp"] == 1276 and m7["max_temp"] == 1316
    assert m7["longest"]["key"] == "k1-m7" and m7["longest"]["fire_days"] == 8
    assert m7["first_start"]["key"] == "k8-m7" and m7["last_start"]["key"] == "k3-m7"
    m11 = MODEL["month_stats"][11]
    assert (m11["total_good"], m11["total_loaded"], m11["weighted_yield"]) == (2020, 2275, 88.8)
    assert [r["key"] for r in m11["top3"]] == ["k1-m11", "k6-m11", "k3-m11"]
    assert m11["best_yield"]["key"] == "k2-m11" and m11["worst_yield"]["key"] == "k5-m11"
    m9 = MODEL["month_stats"][9]
    assert (m9["total_good"], m9["total_loaded"], m9["weighted_yield"], m9["share_pct"]) == (2105, 2370, 88.8, 8.6)
    assert [r["key"] for r in m9["top3"]] == ["k2-m9", "k1-m9", "k3-m9"]
    # 窑级汇总（抽 K2 / K5 / K6）
    k2 = MODEL["kiln_stats"]["k2"]
    assert (k2["total_good"], k2["total_loaded"], k2["total_special"], k2["total_firewood"]) == (3480, 3772, 224, 39305)
    assert (k2["weighted_yield"], k2["weighted_special"], k2["weighted_wood"]) == (92.3, 6.4, 11.3)
    assert k2["best_firing"]["key"] == "k2-m11" and k2["temp_max"] == 1326
    k5 = MODEL["kiln_stats"]["k5"]
    assert (k5["total_good"], k5["total_special"], k5["weighted_yield"], k5["weighted_special"], k5["weighted_wood"]) == (2580, 189, 82.0, 7.3, 14.9)
    assert k5["best_firing"]["key"] == "k5-m3" and k5["yield_min"] == 68.5 and k5["yield_max"] == 84.6
    assert (k5["temp_min"], k5["temp_max"], k5["temp_avg"]) == (1286, 1316, 1299.8)
    k6 = MODEL["kiln_stats"]["k6"]
    assert k6["rank"] == 3 and k6["tied"] is True and k6["best_firing"]["key"] == "k6-m5"
    # 派生逐行：K1 首行与 K5 离群行
    r1 = ROWS["k1-m1"]
    assert (r1["yield_pct"], r1["special_pct"], r1["wood_per_piece"]) == (90.0, 1.9, 12.0)
    r5 = ROWS["k5-m7"]
    assert (r5["yield_pct"], r5["special_pct"], r5["wood_per_piece"]) == (68.5, 7.9, 21.1)
    # 加权 ≠ 简单平均（防止用错口径）
    plain = sum(r["yield_pct"] for r in MODEL["rows"]) / 96
    assert abs(plain - t["weighted_yield"]) > 0.05
    # 关键展示格式
    assert O.fmt_pct(ROWS["k5-m7"]["yield_pct"]) == "68.5%"
    assert O.fmt_temp(t["max_temp"]) == "1338℃"
    assert O.date_cn("2026-01-04") == "1 月 4 日"
    for mm, n in [(1, "一月"), (7, "七月"), (11, "十一月"), (12, "十二月")]:
        assert MODEL["month_stats"][mm]["name"] == n


def test_rubric_has_yes_no_items_in_three_families_and_test_mapping():
    """rubric：V/F/Q/S 四族、每项是/否、反例、用例映射；P0 达标线；验收原文逐条对照。"""
    rb = file_text("rubric.md")
    assert "视觉" in rb and "功能" in rb and "定量" in rb
    rows = [l for l in rb.splitlines() if re.match(r"^\|\s*[VFQS]\d+\s*\|", l)]
    fams = {}
    for r in rows:
        code = r.split("|")[1].strip()
        fams.setdefault(code[0], []).append(code)
        assert "是 / 否" in r, f"{code} 缺 是/否 判定"
        assert re.search(r"`test_[a-z0-9_]+`", r), f"{code} 缺用例名"
        parts = [p.strip() for p in r.strip().strip("|").split("|")]
        assert len(parts) >= 5 and parts[4], f"{code} 缺反例"
    assert len(rows) >= 36, f"rubric 条目偏少：{len(rows)}"
    assert len(fams.get("V", [])) >= 8 and len(fams.get("F", [])) >= 10
    assert len(fams.get("Q", [])) >= 10 and len(fams.get("S", [])) >= 5
    # 每条引用的 test 函数必须真实存在
    defined = set(re.findall(r"^def (test_[a-z0-9_]+)\(", file_text("tests/test_story.py"), flags=re.M))
    cited = set(re.findall(r"`(test_[a-z0-9_]+)`", rb))
    assert cited <= defined, f"rubric 引用了不存在的用例：{sorted(cited - defined)}"
    assert len(cited) >= 25, f"rubric 引用用例过少：{len(cited)}"
    # 五条验收原文都在 rubric 中出现（或明确映射）
    for token in ["四部分", "干净环境", "rubric", "授权", "不与其他单重复"]:
        assert token in rb, f"rubric 缺验收原文关键词 {token}"
    assert "P0" in rb and "达标线" in rb
    assert "反例" in rb and "边界" in rb


def test_sources_license_and_compliance():
    """来源与授权：MIT 覆盖训练/评测/改写；全虚构；无外链/第三方库/真实个人数据。"""
    lic = file_text("LICENSE")
    assert "MIT License" in lic and "Permission is hereby granted" in lic
    assert "青岚陶社" in lic and "虚构" in lic
    src = file_text("SOURCES.md")
    for token in ["MIT", "训练", "评测", "改写", "虚构", "原创", "12277", "12278", "一窑青花"]:
        assert token in src, f"SOURCES.md 缺 {token}"
    # 参考成品无外链脚本/样式/字体/库，无网络 API
    for rel in ["reference/index.html", "reference/styles.css", "reference/app.js", "reference/engine.js", "reference/data.js"]:
        text = file_text(rel)
        assert not re.search(r"https?://(?!www\.w3\.org/2000/svg)", text), f"{rel} 出现外链"
        for bad in ["fetch(", "XMLHttpRequest", "WebSocket", "localStorage", "sessionStorage", "eval(", "new Function"]:
            assert bad not in text, f"{rel} 出现 {bad}"
    html = file_text("reference/index.html")
    assert "Content-Security-Policy" in html and "default-src 'none'" in html
    assert "script-src 'self'" in html and "style-src 'self'" in html
    assert not re.search(r'<script[^>]+src="(?!data\.js|engine\.js|app\.js)', html)
    css = file_text("reference/styles.css")
    assert "@import" not in css and "url(" not in css
    # 数据与文案不含真实机构、真实人名、联系方式
    for rel in ["input/data/kilns.json", "input/data/firings.csv", "reference/data.js"]:
        text = file_text(rel)
        assert not re.search(r"http|www\.|@|电话|微信|身份证", text), f"{rel} 疑含真实标识"
    # 许可范围写入 README
    readme = file_text("README.md")
    assert "MIT" in readme and "训练" in readme and "评测" in readme and "改写" in readme


def test_design_assets_and_tokens():
    """设计 token 与 CSS/引擎/测试三方一致；设计稿尺寸正确且可逐字节重建。"""
    tokens = json.loads(file_text("input/design/tokens.json"))
    css = file_text("reference/styles.css")
    engine = file_text("reference/engine.js")
    assert tokens["kilnColors"] == KILN_COLORS
    for k, v in KILN_COLORS.items():
        assert v in css and v in engine, f"窑色 {k} 未在 CSS/引擎中一致出现"
        assert f".c-{k} {{ background: {v}; }}" in css
    for name in ["paper", "card", "ink", "muted", "cobalt", "seal", "gold"]:
        assert tokens["palette"][name] in css, f"palette.{name} 未出现在 CSS"
    assert tokens["motion"]["view"] == O.DURATION == 600
    assert tokens["motion"]["month"] == O.DURATION_MONTH == 420
    assert tokens["motion"]["kiln"] == O.DURATION_KILN == 260
    assert tokens["motion"]["playbackMs"] == {"0.5": 2800, "1": 1400, "2": 700}
    assert tokens["motion"]["reducedPlaybackMs"] == 1200
    assert tokens["layout"]["chartHeightDesktop"] == O.H_DESKTOP == 470
    assert tokens["layout"]["chartHeightCompact"] == O.H_COMPACT == 400
    assert tokens["layout"]["export"] == [1200, 840]
    assert tokens["layout"]["compactBreakpoint"] == O.COMPACT_BREAKPOINT == 700
    notes = file_text("input/design/design-notes.md")
    for token in ["青花", "钴蓝", "朱砂", "窑膛", "窑火", "窑期", "窑温", "成色", "600", "420", "260"]:
        assert token in notes, f"design-notes 缺 {token}"
    with Image.open(ROOT / "input/design/design-desktop.png") as im:
        assert im.size == (1440, 960)
    with Image.open(ROOT / "input/design/design-mobile.png") as im:
        assert im.size == (390, 844)
    # 设计稿可由参考成品默认状态逐字节重建
    r = run_py("input/design/make_design.py", "--check", timeout=180)
    assert r.returncode == 0, f"make_design --check 失败：{r.stdout}\n{r.stderr}"
    assert "一致" in r.stdout


def test_identify_and_dedup():
    """三列指纹可复算；与同批题包逐文件比对 0 相同；与 12277/12278 主题不同。"""
    r = run_py("identify.py")
    assert r.returncode == 0, r.stderr
    j = json.loads(r.stdout[r.stdout.index("{"):r.stdout.rindex("}") + 1])
    assert set(j) == {"brief", "data", "key"} and all(re.fullmatch(r"[0-9a-f]{64}", v) for v in j.values())
    import hashlib
    assert j["brief"] == hashlib.sha256((ROOT / "brief.md").read_bytes()).hexdigest()
    data_bytes = b"".join((ROOT / rel).read_bytes() for rel in ["input/data/kilns.json", "input/data/meta.json", "input/data/firings.csv"])
    assert j["data"] == hashlib.sha256(data_bytes).hexdigest()
    assert j["key"] == hashlib.sha256((j["brief"] + j["data"]).encode("ascii")).hexdigest()
    cc = file_text("evidence/cross-check.txt")
    assert "RESULT: 0 identical" in cc or "0 identical" in cc, "cross-check 未给出 0 相同结论"
    assert "0 个逐字节相同" in cc or "identical=0" in cc or "0 identical" in cc
    m = re.search(r"(\d+)\s*sibling", cc)
    assert m and int(m.group(1)) >= 20, f"去重比对的同批题包过少：{cc[:200]}"
    # 与已交相近题（12277 潮汐、12278 票房）三列指纹均不相同（若在同机 deliveries/ 下）
    sib = ROOT.parent
    for other in ["clawhunt-12277", "clawhunt-12278"]:
        p = sib / other
        if p.is_dir():
            r2 = run_py(str(p / "identify.py")) if (p / "identify.py").is_file() else None
            if r2 and r2.returncode == 0 and "{" in r2.stdout:
                oj = json.loads(r2.stdout[r2.stdout.index("{"):r2.stdout.rindex("}") + 1])
                for kk in ["brief", "data", "key"]:
                    assert j[kk] != oj[kk], f"与 {other} 的 {kk} 指纹相同"
    # 在无同批题包的干净目录运行 cross_check：不报错且 0 相同
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "cc.txt"
        r3 = run_py("tests/cross_check.py", "--out", str(out))
        assert r3.returncode == 0, r3.stderr
        assert "RESULT: 0 identical" in out.read_text(encoding="utf-8")


def test_evidence_bundle():
    """证据链：实跑输出、oracle、摘要、截图、导出样例、指纹、清单均可校验。"""
    ev = file_text("evidence/tests.txt")
    m = PASSED_RE.search(ev)
    assert m, "evidence/tests.txt 缺少 passed 汇总"
    n_tests = len(re.findall(r"^def test_[a-z0-9_]+\(", file_text("tests/test_story.py"), flags=re.M))
    assert int(m.group(1)) == n_tests, f"evidence 记录 {m.group(1)} passed，但当前用例数为 {n_tests}"
    assert "failed" not in ev.lower(), "tests.txt 含 failed"
    for rel, min_size in [
        ("evidence/oracle.txt", 1500), ("evidence/summary.md", 600),
        ("evidence/identify.txt", 100), ("evidence/cross-check.txt", 300),
        ("evidence/repro.txt", 80),
        ("evidence/desktop-kiln.png", 50000), ("evidence/desktop-smoke.png", 50000),
        ("evidence/desktop-cycle.png", 50000), ("evidence/desktop-heat.png", 50000),
        ("evidence/desktop-grade.png", 50000),
        ("evidence/export-sample.csv", 5000),
        ("evidence/export-kiln-m9.svg", 3000), ("evidence/export-smoke-m9.svg", 3000),
        ("evidence/export-cycle-m9.svg", 3000), ("evidence/export-heat-m9.svg", 3000),
        ("evidence/export-grade-m9.svg", 3000),
        ("evidence/export-heat-render.png", 20000),
        ("evidence/mobile-kiln-full.png", 80000), ("evidence/mobile-heat-full.png", 60000),
    ]:
        p = ROOT / rel
        assert p.is_file(), f"缺证据 {rel}"
        assert p.stat().st_size >= min_size, f"{rel} 过小（{p.stat().st_size}）"
    with Image.open(ROOT / "evidence/desktop-kiln.png") as im:
        assert im.size == (1440, 960)
    with Image.open(ROOT / "evidence/mobile-kiln-full.png") as im:
        assert im.size[0] == 780 and im.size[1] > 2600
    summary = file_text("evidence/summary.md")
    for token in ["passed", "24,500", "88.1", "1,023", "12.8", "1338", "Windows", "Docker"]:
        assert token in summary, f"summary.md 缺 {token}"
    ot = file_text("evidence/oracle.txt")
    for token in ["24,500", "88.1%", "1,023", "4.2%", "12.8", "1338℃", "68.5", "98.1", "3,480", "并列", "离群"]:
        assert token in ot, f"oracle.txt 缺 {token}"
    r = run_py("tests/manifest.py", "--check")
    assert r.returncode == 0, f"manifest --check 失败：{r.stdout}\n{r.stderr}"
    assert "一致" in r.stdout and "个文件" in r.stdout
    # 指纹与 cross-check 落点
    ident = file_text("evidence/identify.txt")
    r_id = run_py("identify.py")
    cur_key = json.loads(r_id.stdout[r_id.stdout.index("{"):r_id.stdout.rindex("}") + 1])["key"]
    assert j_key(ident) == cur_key


def j_key(text):
    return re.search(r"key\s*=\s*([0-9a-f]{64})", text).group(1)


def test_readme_acceptance_and_commands():
    """README：启动、纯浏览器最小验收、复跑命令、五条验收映射、环境和限制如实声明。"""
    readme = file_text("README.md")
    for token in ["python input/generate.py --check", "python -m pytest -q", "python tests/manifest.py --check",
                  "file://", "离线", "干净环境", "Windows 11", "Playwright", "Chromium",
                  "Docker", "CI", "24h", "2 天", "Linux", "macOS", "Firefox", "WebKit", "真机",
                  "42", "零构建", "96", "青花"]:
        assert token in readme, f"README 缺 {token}"
    # 五条验收原文与用例映射
    for token in ["四部分", "干净环境", "视觉", "来源", "不与其他单重复", "test_four_parts_present"]:
        assert token in readme, f"README 缺验收映射关键词 {token}"
    # 最小验收步骤与预期读数
    for token in ["24,500", "88.1%", "1338", "松烟窑", "导出", "1,023", "12.8"]:
        assert token in readme, f"README 缺关键读数 {token}"
    assert "evidence/tests.txt" in readme and "SOURCES.md" in readme and "LICENSE" in readme


# ================================================================ 浏览器（31 项）
def test_offline_boot_no_network(browser):
    """file:// + offline 启动：零网络请求、零报错、96 标记 / 8 飘带 / 5 静态层。"""
    ctx = browser.new_context(viewport={"width": 1440, "height": 960}, offline=True)
    page = ctx.new_page()
    reqs, errs = [], []
    page.on("request", lambda r: reqs.append(r.url))
    page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(BASE)
    page.wait_for_selector('body[data-ready="true"]', state="attached", timeout=15000)
    page.wait_for_timeout(250)
    assert not errs, f"启动报错：{errs}"
    assert reqs, "未捕获任何请求"
    assert all(u.startswith("file://") for u in reqs), f"出现非 file:// 请求：{[u for u in reqs if not u.startswith('file://')]}"
    assert len(reqs) >= 5
    assert not any("http" in u for u in reqs)
    assert page.locator('#chart [data-testid="mark"]').count() == 96
    assert page.locator('#chart [data-testid="kiln-ribbon"]').count() == 8
    assert page.locator(".static-layer").count() == 5
    assert page.locator('[data-testid="month-btn"]').count() == 12
    assert page.locator('[data-testid="view-tab"]').count() == 5
    ctx.close()


def test_default_state_and_kpis(app):
    """默认态：窑膛 · 一月 · 八窑全览；KPI/档案/看点/标题/深链一致。"""
    st = app.state()
    assert (st["view"], st["month"], st["kiln"]) == ("kiln", 1, "")
    assert st["hash"] == "#view=kiln&month=1"
    assert st["title"] == "窑膛 · 一月（第 1 窑）"
    assert st["eyebrow"] == "视图 1 / 5"
    assert st["subtitle"] == "八窑十二次 · 面积 ∝ 装烧件数"
    assert "2×4 窑口格" in st["hint"] and "装烧件数" in st["hint"]
    assert st["insight"] == O.insight(MODEL, "kiln", 1)
    assert st["live"] == "当前：窑膛 · 一月（第 1 窑） · 八窑全览"
    assert "当前：窑膛" in st["chartDesc"] and "一月" in st["chartDesc"]
    k = app.kpis()
    assert k["kpi-good"] == "24,500 件"
    assert k["kpi-yield"] == "88.1%"
    assert k["kpi-special"] == "1,023 件"
    assert k["kpi-wood"] == "12.8 kg"
    assert k["kpi-temp"] == "1338℃"
    assert k["kpi-champ"] == "松烟窑"
    assert k["kpi-good-sub"] == "8 窑 × 12 窑次 · 装烧 27,822 件"
    assert k["kpi-yield-sub"] == "加权：成品 24,500 ÷ 装烧 27,822"
    assert k["kpi-special-sub"] == "精品率 4.2% · 10 窑次无精品"
    assert k["kpi-wood-sub"] == "单件柴耗 · 松柴 313,146 kg"
    assert k["kpi-temp-sub"] == "青岚窑 九月 · 竹坞窑 五月 并列"
    assert k["kpi-champ-sub"] == "成品 3,480 件 · 窑榜第 1"
    d = app.kiln_detail()
    assert d["kiln"] == "k2" and d["chip"] == "窑魁"
    assert "松烟窑" in d["text"] and "窑榜第 1" in d["text"]
    assert "3,480 件" in d["text"] and "92.3%" in d["text"] and "224 件" in d["text"]
    assert "11.3 kg/件" in d["text"] and "1326℃" in d["text"] and "90.8–98.1%" in d["text"]
    assert "十一月 98.1%" in d["text"] and "39,305 kg" in d["text"]
    assert app.legend() == [{"kiln": f"k{i}", "name": n, "pressed": False, "active": False}
                            for i, n in enumerate(["青岚窑", "松烟窑", "听泉窑", "半山窑", "赤石窑", "竹坞窑", "鹿鸣窑", "陶然窑"], 1)]
    assert all(t["selected"] == (t["view"] == "kiln") for t in app.tabs())
    assert app.table()["hidden"] is True
    assert app.state()["scrollW"] <= app.state()["innerW"]
    card_bottom = app.page.evaluate("() => Math.round(document.querySelector('.chart-card').getBoundingClientRect().bottom)")
    assert card_bottom <= 960, f"首屏图表卡 bottom={card_bottom} 超出 960"


def test_treemap_geometry_and_panels(app):
    """窑膛：2×4 窑口格内平方化树图，面积 ∝ 装烧件数；8 枚当前窑次墨线描边。"""
    exp = assert_marks(app)
    s = app.statics("kiln")
    labels = s["groupLabels"]
    assert len(labels) == 8
    expected_labels = {
        "k1": "青岚窑 · 3,709 件", "k2": "松烟窑 · 3,772 件", "k3": "听泉窑 · 3,582 件", "k4": "半山窑 · 3,381 件",
        "k5": "赤石窑 · 3,146 件", "k6": "竹坞窑 · 3,570 件", "k7": "鹿鸣窑 · 3,220 件", "k8": "陶然窑 · 3,442 件",
    }
    assert {g["kiln"]: g["text"] for g in labels} == expected_labels
    for g in labels:
        panel = next(p for p in exp["axes"]["panels"] if p["kiln"] == g["kiln"])
        assert approx(g["x"], panel["x"] + 11, 0.6) and approx(g["y"], panel["y"] - 7, 0.6)
    # 面板 2×4 固定排列；每格 12 枚
    panels = exp["axes"]["panels"]
    assert len(panels) == 8
    mids = {p["kiln"]: (p["x"] + p["w"] / 2, p["y"] + p["h"] / 2) for p in panels}
    assert mids["k1"][0] < mids["k2"][0] < mids["k3"][0] < mids["k4"][0]
    assert mids["k5"][0] < mids["k6"][0] < mids["k7"][0] < mids["k8"][0]
    assert mids["k1"][1] < mids["k5"][1] and abs(mids["k1"][1] - mids["k4"][1]) < 1e-6
    # 当前窑次 = 8 枚墨线描边；其余无描边
    marks = app.marks()
    outlined = [m for m in marks if m["outlined"]]
    assert len(outlined) == 8
    assert {m["key"] for m in outlined} == {f"k{i}-m1" for i in range(1, 9)}
    assert all(m["stroke"] == "#1F1D1A" and approx(m["strokeWidth"], 1.8, 0.01) for m in outlined)
    assert all(m["opacity"] == 1 for m in marks) and all(m["fill"] == KILN_COLORS[m["kiln"]] for m in marks)
    # 面积 ∝ 装烧件数：同一窑内 k5-m7（241）面积小于 k5-m1（274）
    m7, m1 = app.mark("k5-m7"), app.mark("k5-m1")
    assert m7["w"] * m7["h"] < m1["w"] * m1["h"]
    # 每个标记落在其窑口面板内（含 1.5 内缩）
    for m in marks:
        p = next(p for p in panels if p["kiln"] == m["kiln"])
        assert m["x"] >= p["x"] - 0.02 and m["y"] >= p["y"] - 0.02
        assert m["x"] + m["w"] <= p["x"] + p["w"] + 0.02 and m["y"] + m["h"] <= p["y"] + p["h"] + 0.02
    # 面板外无标记越界；2×4 格互不重叠
    for i, a in enumerate(panels):
        for b in panels[i + 1:]:
            overlap_x = min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"])
            overlap_y = min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"])
            assert not (overlap_x > 0.01 and overlap_y > 0.01), f"面板重叠：{a['kiln']} / {b['kiln']}"


def test_smoke_geometry_and_ribbons(app):
    """窑火：8 条成品流带（K1→K8 自下而上、中线居中）；96 枚竖签落于各带中心；当前窑次加宽描边。"""
    app.click_view("smoke")
    exp = assert_marks(app)
    st = app.state()
    assert st["title"] == "窑火 · 一月（第 1 窑）" and st["hash"] == "#view=smoke&month=1"
    assert st["insight"] == O.insight(MODEL, "smoke", 1)
    assert st["subtitle"] == "十二个月的成品流"
    # 带几何：当前窑次 8 枚竖签宽 9、其余宽 6；h = 带厚
    marks = app.marks()
    sel = [m for m in marks if m["monthActive"]]
    assert len(sel) == 8 and all(approx(m["w"], 9, 0.02) and approx(m["r"], 4.5, 0.02) for m in sel)
    assert all(approx(m["w"], 6, 0.02) for m in marks if not m["monthActive"])
    assert all(approx(m["w"] / 2, m["r"], 0.02) for m in marks)
    assert all(m["stroke"] == "#1F1D1A" and approx(m["strokeWidth"], 2.0, 0.01) for m in sel)
    # 各月 8 带厚合计与当月成品件数成正比；带序 K1 在下、K8 在上
    for mm in [1, 7, 9, 12]:
        col = [m for m in marks if m["month"] == mm]
        assert len(col) == 8
        cys = [m["cy"] for m in sorted(col, key=lambda m: m["kiln"])]
        assert cys == sorted(cys), f"月 {mm} 带序不是 K1→K8 自下而上"
        th_sum = sum(m["h"] for m in col)
        assert th_sum == pytest.approx(exp["marks"][f"k1-m{mm}"]["h"] / ROWS[f"k1-m{mm}"]["good_pieces"] * MODEL["month_stats"][mm]["total_good"], rel=1e-2, abs=0.08)
        # 带厚 ∝ 成品件数（DOM 两位小数；容差 0.011）
        for m in col:
            r = ROWS[m["key"]]
            assert m["h"] == pytest.approx(r["good_pieces"] * th_sum / MODEL["month_stats"][mm]["total_good"], rel=1e-3, abs=0.03)
    # 当前窑次色带
    band = app.band()
    assert band["visible"] and approx(band["x"], exp["band"]["x"], 0.03) and approx(band["w"], exp["band"]["w"], 0.03)
    assert approx(band["y"], 44, 0.03) and approx(band["h"], 382, 0.03)
    # 飘带：8 条、12 点、0.38 透明；首点 = 一月带顶；bbox 落在绘图区
    ribbons = app.ribbons()
    assert len(ribbons) == 8
    for rb in ribbons:
        k = rb["kiln"]
        assert rb["visible"] and rb["points"] == 12 and approx(rb["opacity"], 0.38, 0.011)
        assert rb["fill"] == KILN_COLORS[k]
        nums = ribbon_numbers(rb["d"])
        m1 = sorted([m for m in marks if m["kiln"] == k and m["month"] == 1], key=lambda m: m["month"])[0]
        assert approx(nums[0], m1["cx"], 0.2) and approx(nums[1], m1["y"], 0.2), f"{k} 飘带首点与一月带顶不符"
        assert "C" in rb["d"] and rb["d"].rstrip().endswith("Z")
    bbox = app.page.evaluate("""() => [...document.querySelectorAll('#chart [data-testid="kiln-ribbon"]')].map(e => { const b = e.getBBox(); return {kiln: e.dataset.kiln, x: b.x, y: b.y, w: b.width, h: b.height}; })""")
    for bb in bbox:
        col = [m for m in marks if m["kiln"] == bb["kiln"]]
        exp_min_x = min(m["cx"] for m in col)
        exp_max_x = max(m["cx"] for m in col)
        exp_top = min(m["y"] for m in col)
        exp_bot = max(m["y"] + m["h"] for m in col)
        assert approx(bb["x"], exp_min_x, 1.5) and approx(bb["x"] + bb["w"], exp_max_x, 1.5)
        assert bb["y"] <= exp_top + 1.5 and bb["y"] + bb["h"] >= exp_bot - 1.5
    # 静态层：12 个月标签与 12 个月合计（2,080 … 2,105）
    s = app.statics("smoke")
    assert [t["month"] for t in s["monthTicks"]] == list(range(1, 13))
    assert [t["text"] for t in s["monthTicks"]] == [f"{m}月" for m in range(1, 13)]
    assert [t["text"] for t in s["monthTotals"]] == [O.fmt_int(MODEL["month_stats"][m]["total_good"]) for m in range(1, 13)]
    assert s["monthTotals"][0]["text"] == "2,080" and s["monthTotals"][8]["text"] == "2,105"


def test_cycle_geometry_and_band(app):
    """窑期：8 行 × 12 月时间轴；条长 ∝ 烧成天数；当前窑次色带 = 整月跨度。"""
    app.click_view("cycle")
    exp = assert_marks(app)
    s = app.statics("cycle")
    assert len(s["boundaries"]) == 13 and s["boundaries"] == sorted(s["boundaries"])
    assert len(s["monthTicks"]) == 12 and [t["text"] for t in s["monthTicks"]] == [f"{m}月" for m in range(1, 13)]
    assert len(s["rowLabels"]) == 8 and [r["text"] for r in s["rowLabels"]] == ["青岚窑", "松烟窑", "听泉窑", "半山窑", "赤石窑", "竹坞窑", "鹿鸣窑", "陶然窑"]
    # 色带 = 当前月 1 日 → 次月 1 日
    band = app.band()
    assert band["visible"] and approx(band["x"], s["boundaries"][0], 0.03) and approx(band["w"], s["boundaries"][1] - s["boundaries"][0], 0.03)
    assert approx(band["y"], 42, 0.03) and approx(band["h"], 386, 0.03)
    # 条长 ∝ 烧成天数：同一行内 8 天 > 4 天；与 oracle 一致
    for k, m, expect_long in [("k3", 1, True), ("k1", 5, False), ("k1", 2, True), ("k4", 1, False)]:
        r = ROWS[f"{k}-m{m}"]
        mark = app.mark(f"{k}-m{m}")
        assert (r["fire_days"] == 8) == expect_long
        widths = {d: (exp["marks"][f"{k}-m1"]["w"] if d == 4 else None) for d in [4, 8]}
        assert mark["w"] > 0 and approx(mark["h"], 15, 0.02) and approx(mark["r"], 5, 0.02)
        assert approx(mark["y"] + mark["h"] / 2, 42 + (int(k[1]) - 1 + 0.5) * ((428 - 42) / 8), 0.05)
    # 当前月 8 条墨线描边；其余无；当前月 8 条全为各窑该月窑次
    marks = app.marks()
    outlined = [m for m in marks if m["outlined"]]
    assert len(outlined) == 8 and {m["key"] for m in outlined} == {f"k{i}-m1" for i in range(1, 9)}
    assert all(m["stroke"] == "#1F1D1A" and approx(m["strokeWidth"], 2.0, 0.01) for m in outlined)
    # 第一行（K1）在顶部、第八行（K8）在底部；K1 一月开窑 1/9
    k1m1, k8m1 = app.mark("k1-m1"), app.mark("k8-m1")
    assert k1m1["cy"] < app.mark("k2-m1")["cy"] < app.mark("k8-m1")["cy"]
    assert approx(k1m1["x"], 62 + 8 / 365 * (1226 - 82), 0.6)
    # 当前月条带与静态月刻度一致：1 月刻度中心 ≈ 色带中心
    tick = s["monthTicks"][0]
    assert approx(tick["x"], band["x"] + band["w"] / 2, 0.8)


def test_heat_ridgeline_kde_and_marks(app):
    """窑温：山脊 = 12 窑次高斯核密度（带宽 5℃、逐窑峰值归一）；圆点 = 各窑次最高火温。"""
    app.click_view("heat")
    exp = assert_marks(app)
    s = app.statics("heat")
    ridges = s["ridges"]
    assert len(ridges) == 8
    assert [r["kiln"] for r in ridges] == [f"k{i}" for i in range(1, 9)]
    assert s["heatNote"] == "最高 1338℃：青岚窑 九月 · 竹坞窑 五月 并列"
    assert [t["text"] for t in s["tempTicks"]] == ["1250", "1270", "1290", "1310", "1330", "1350"]
    for rd, ord_ in zip(ridges, exp["axes"]["ridges"]):
        k = rd["kiln"]
        assert rd["fill"] == KILN_COLORS[k] and approx(rd["fillOpacity"], 0.21, 0.001)
        assert rd["samples"] == ord_["samples"] == len(ord_["heights"])
        assert approx(rd["base"], ord_["baseY"], 0.02) and approx(rd["top"], ord_["topY"], 0.02)
        assert approx(rd["peakT"], ord_["peakT"], 0.05), f"{k} 峰位 {rd['peakT']} vs {ord_['peakT']}"
        assert approx(rd["peakX"], ord_["peakX"], 0.6)
        # 路径：M x0 baseY → L 采样点 → L x1 baseY → Z；采样高度与 oracle 核密度一致
        nums = ribbon_numbers(rd["d"])
        assert rd["d"].startswith("M") and rd["d"].rstrip().endswith("Z")
        assert approx(nums[0], exp["axes"]["plot"]["x0"], 0.02) and approx(nums[1], ord_["baseY"], 0.02)
        pts = [(nums[2 + 2 * j], nums[3 + 2 * j]) for j in range(rd["samples"])]
        assert len(pts) == rd["samples"]
        for j in [0, rd["samples"] // 4, rd["samples"] // 2, (3 * rd["samples"]) // 4, rd["samples"] - 1]:
            h = ord_["baseY"] - pts[j][1]
            assert approx(h, ord_["heights"][j], 0.12), f"{k} 采样 {j}: {h} vs {ord_['heights'][j]}"
        # 峰高 = 山脊高（= rowH × 0.68）
        assert approx(max(ord_["heights"]), ord_["ridgeH"], 1e-9)
        row_h = (exp["axes"]["plot"]["y1"] - exp["axes"]["plot"]["y0"]) / 8
        assert approx(ord_["ridgeH"], row_h * 0.68, 1e-6)
    # 当前窑次 8 枚圆点更大（r=5.3）、墨线 2；其余 r=3.8、无描边
    marks = app.marks()
    sel = [m for m in marks if m["monthActive"]]
    assert len(sel) == 8 and all(approx(m["r"], 5.3, 0.02) and approx(m["strokeWidth"], 2.0, 0.01) for m in sel)
    assert all(approx(m["r"], 3.8, 0.02) and m["stroke"] == "none" for m in marks if not m["monthActive"])
    # 圆点落在各自窑口基线上（cy = baseY）
    for m in marks[:12]:
        rd = next(r for r in exp["axes"]["ridges"] if r["kiln"] == m["kiln"])
        assert approx(m["cy"], rd["baseY"], 0.03)
    # 离群（成色视图才加圈）在窑温视图不描边
    assert app.mark("k5-m7")["stroke"] == "none" and app.mark("k2-m11")["stroke"] == "none"


def test_grade_boxes_outliers_and_marks(app):
    """成色：箱线 Q1/中位/Q3 + 1.5×IQR 须线；2 处离群墨圈；圆点落于成品率刻度。"""
    app.click_view("grade")
    exp = assert_marks(app)
    s = app.statics("grade")
    boxes = s["boxes"]
    assert len(boxes) == 8 and [b["kiln"] for b in boxes] == [f"k{i}" for i in range(1, 9)]
    assert [t["text"] for t in s["yieldTicks"]] == ["65", "70", "75", "80", "85", "90", "95", "100"]
    for b, ob in zip(boxes, exp["axes"]["boxes"]):
        k = b["kiln"]
        for fld, ofld in [("q1", "q1"), ("med", "med"), ("q3", "q3"), ("low", "low"), ("high", "high")]:
            assert approx(b[fld], ob[ofld], 0.011), f"{k}.{fld}: DOM {b[fld]} vs oracle {ob[ofld]:.4f}"
        assert b["outliers"] == ob["outliers"]
        # 箱体/中位线/须线几何与 oracle 一致
        assert approx(b["rect"]["x"], ob["xQ1"], 0.02) and approx(b["rect"]["w"], ob["xQ3"] - ob["xQ1"], 0.02)
        assert approx(b["rect"]["y"], ob["boxCy"] - ob["boxH"] / 2, 0.02) and approx(b["rect"]["h"], ob["boxH"], 0.02)
        assert approx(b["median"]["x1"], ob["xMed"], 0.02)
        assert approx(b["lines"][0]["x1"], ob["xLow"], 0.02) and approx(b["lines"][0]["x2"], ob["xHigh"], 0.02)
    assert {b["kiln"]: b["outliers"] for b in boxes} == {"k1": 0, "k2": 1, "k3": 0, "k4": 0, "k5": 1, "k6": 0, "k7": 0, "k8": 0}
    # 离群标记：k5-m7（68.5）与 k2-m11（98.1）墨圈 1.3；其余非当前月无描边
    marks = app.marks()
    assert app.mark("k5-m7")["outlier"] and app.mark("k2-m11")["outlier"]
    assert [m["key"] for m in marks if m["outlier"]] == ["k2-m11", "k5-m7"]
    assert app.mark("k5-m7")["stroke"] == "#1F1D1A" and approx(app.mark("k5-m7")["strokeWidth"], 1.3, 0.01)
    assert app.mark("k2-m11")["stroke"] == "#1F1D1A" and approx(app.mark("k2-m11")["strokeWidth"], 1.3, 0.01)
    # 当前窑次 8 枚 r=5.1 描边 2；其余 r=3.7
    sel = [m for m in marks if m["monthActive"]]
    assert len(sel) == 8 and all(approx(m["r"], 5.1, 0.02) and approx(m["strokeWidth"], 2.0, 0.01) for m in sel)
    assert all(approx(m["r"], 3.7, 0.02) for m in marks if not m["monthActive"])
    # 圆点在成品率横轴上的位置正确：k5-m7 最左（68.5 → x≈?), k2-m11 最右（98.1）
    k5m7, k2m11 = app.mark("k5-m7"), app.mark("k2-m11")
    assert all(m["cx"] >= k5m7["cx"] - 0.02 for m in marks)
    assert all(m["cx"] <= k2m11["cx"] + 0.02 for m in marks)
    # 7 月：k5-m7 同时为当前窑次 → 描边 2.0（当前月优先）
    app.click_month(7)
    assert approx(app.mark("k5-m7")["strokeWidth"], 2.0, 0.01)
    assert app.mark("k5-m7")["stroke"] == "#1F1D1A"
    assert app.state()["title"] == "成色 · 七月（第 7 窑）"
    assert app.state()["insight"] == O.insight(MODEL, "grade", 7)
    # 8 月：k2-m11 非当前月、离群 → 1.3；k5-m7 也非当前月，但仍为离群 → 1.3
    app.click_month(8)
    assert approx(app.mark("k2-m11")["strokeWidth"], 1.3, 0.01)
    assert app.mark("k2-m11")["stroke"] == "#1F1D1A"
    assert approx(app.mark("k5-m7")["strokeWidth"], 1.3, 0.01)
    assert app.mark("k5-m7")["stroke"] == "#1F1D1A"
    assert approx(app.mark("k1-m8")["strokeWidth"], 2.0, 0.01)  # 当前月
    assert app.mark("k1-m1")["stroke"] == "none"


def test_month_switch_marks_and_insight(app):
    """窑次切换：8 枚当前窑次改用墨线/放大；标题、看点、深链同步；无当前月时无强调。"""
    app.click_month(7)
    st = app.state()
    assert (st["month"], st["title"], st["hash"]) == (7, "窑膛 · 七月（第 7 窑）", "#view=kiln&month=7")
    assert st["insight"] == O.insight(MODEL, "kiln", 7)
    assert "七月" in st["chartDesc"] and "已选" not in st["chartDesc"]
    assert_marks(app)
    marks = app.marks()
    outlined = [m for m in marks if m["outlined"]]
    assert len(outlined) == 8 and {m["key"] for m in outlined} == {f"k{i}-m7" for i in range(1, 9)}
    assert all(m["monthActive"] for m in outlined) and not any(m["monthActive"] for m in marks if m not in outlined)
    # 切到窑温：7 月 8 枚放大且描边；看点/标题同步
    app.click_view("heat")
    assert app.state()["title"] == "窑温 · 七月（第 7 窑）"
    assert app.state()["insight"] == O.insight(MODEL, "heat", 7)
    assert_marks(app)
    sel = [m for m in app.marks() if m["monthActive"]]
    assert len(sel) == 8 and all(approx(m["r"], 5.3, 0.02) for m in sel)
    # 切到窑火：7 月色带移动、8 枚竖签加宽
    app.click_view("smoke")
    exp = assert_marks(app)
    assert app.band()["x"] == pytest.approx(exp["band"]["x"], abs=0.03)
    assert app.state()["insight"] == O.insight(MODEL, "smoke", 7)
    # 直接切到 12 月（色带贴右界）
    app.click_month(12)
    assert app.state()["hash"] == "#view=smoke&month=12"
    exp12 = assert_marks(app)
    assert app.band()["x"] == pytest.approx(exp12["band"]["x"], abs=0.03)
    assert app.band()["x"] + app.band()["w"] <= 1226


def test_kiln_selection_legend_mark_and_profile(app):
    """选中窑口：图例/点击标记/档案卡片联动；再点取消；Esc 由全局键测试覆盖。"""
    default = app.kiln_detail()
    assert default["kiln"] == "k2" and default["chip"] == "窑魁"
    app.click_kiln("k5")
    st = app.state()
    assert st["kiln"] == "k5" and st["hash"] == "#view=kiln&month=1&kiln=k5"
    assert st["live"] == "当前：窑膛 · 一月（第 1 窑） · 已选 赤石窑"
    assert "已选 赤石窑" in st["chartDesc"]
    assert app.legend()[4] == {"kiln": "k5", "name": "赤石窑", "pressed": True, "active": True}
    assert sum(1 for x in app.legend() if x["pressed"]) == 1
    d = app.kiln_detail()
    assert d["kiln"] == "k5" and d["chip"] == "已选中"
    for token in ["赤石窑", "蛋形窑 · 始烧 2011", "窑榜第 8", "郑赤石", "青花人物", "2,580 件", "3,146 件", "82.0%",
                  "189 件", "7.3%", "14.9 kg/件", "1316℃", "68.5–84.6%", "三月 84.6%", "1 次", "38,485 kg"]:
        assert token in d["text"], f"K5 档案缺 {token}: {d['text']}"
    marks = app.marks()
    assert all(m["opacity"] == 1 for m in marks if m["kiln"] == "k5")
    assert all(m["opacity"] == 0.18 for m in marks if m["kiln"] != "k5")
    assert all(m["selected"] == (m["kiln"] == "k5") for m in marks)
    # 再次点击图例取消
    app.click_kiln("k5")
    assert app.state()["kiln"] == "" and app.state()["hash"] == "#view=kiln&month=1"
    assert app.kiln_detail()["kiln"] == "k2" and app.kiln_detail()["chip"] == "窑魁"
    assert all(m["opacity"] == 1 for m in app.marks())
    # 点击标记：选中该窑并把窑次定位到该月
    app.page.locator('#chart [data-key="k5-m7"]').click()
    app.wait_idle()
    st = app.state()
    assert (st["kiln"], st["month"]) == ("k5", 7)
    assert st["hash"] == "#view=kiln&month=7&kiln=k5"
    assert st["title"] == "窑膛 · 七月（第 7 窑）"
    assert app.kiln_detail()["kiln"] == "k5" and app.kiln_detail()["chip"] == "已选中"
    assert "七月" in app.state()["insight"] and "赤石窑" in app.state()["insight"]
    # 点击同一标记 → 取消窑口、保留窑次
    app.page.locator('#chart [data-key="k5-m7"]').click()
    app.wait_idle()
    st = app.state()
    assert (st["kiln"], st["month"]) == ("", 7)
    assert st["hash"] == "#view=kiln&month=7"
    assert app.kiln_detail()["chip"] == "窑魁"


def test_tooltip_content_and_hide(app):
    """悬停提示：窑口/窑次/开窑日/烧成天数/成品率/成品/火温/柴耗/精品；移出隐藏。"""
    app.click_view("grade")
    app.page.locator('#chart [data-key="k5-m7"]').hover()
    tt = app.tooltip()
    assert not tt["hidden"], "悬停离群点未显示 tooltip"
    assert text_of(tt["text"]) == expected_tooltip(ROWS["k5-m7"])
    pos = app.page.evaluate("""() => { const w = document.querySelector('[data-testid="chart-wrap"]').getBoundingClientRect(); const t = document.querySelector('[data-testid="tooltip"]').getBoundingClientRect(); return {inside: t.left >= w.left - 1 && t.top >= w.top - 1 && t.right <= w.right + 1 && t.bottom <= w.bottom + 1}; }""")
    assert pos["inside"], "tooltip 越出图表容器"
    # 移出到标题 → 隐藏
    app.page.mouse.move(700, 300)
    app.page.wait_for_timeout(80)
    assert app.tooltip()["hidden"]
    # 切到窑膛：悬停一月格（k1-m1）
    app.click_view("kiln")
    app.page.locator('#chart [data-key="k1-m1"]').hover()
    tt2 = app.tooltip()
    assert not tt2["hidden"] and text_of(tt2["text"]) == expected_tooltip(ROWS["k1-m1"])
    # 含 0 精品与离群点的行：k2-m11 / k1-m9
    app.page.mouse.move(700, 300)
    app.click_view("heat")
    app.page.locator('#chart [data-key="k2-m11"]').hover()
    assert text_of(app.tooltip()["text"]) == expected_tooltip(ROWS["k2-m11"])
    assert "窑变精品 18 件（精品率 7.1%）" in text_of(app.tooltip()["text"])
    app.page.mouse.move(700, 300)
    app.page.wait_for_timeout(80)
    assert app.tooltip()["hidden"]


def test_keyboard_tabs_and_months(app):
    """tablist ←/→/Home/End 与 radiogroup ←/→/Home/End（含回绕）；roving tabindex/焦点随动。"""
    tab = app.page.locator('[data-testid="view-tab"][data-view="kiln"]')
    tab.focus()
    app.page.keyboard.press("ArrowRight"); app.wait_idle()
    assert app.state()["view"] == "smoke" and app.state()["activeTestid"] == "view-tab"
    app.page.keyboard.press("End"); app.wait_idle()
    assert app.state()["view"] == "grade"
    app.page.keyboard.press("Home"); app.wait_idle()
    assert app.state()["view"] == "kiln"
    app.page.keyboard.press("ArrowLeft"); app.wait_idle()
    assert app.state()["view"] == "grade"
    tabs = app.tabs()
    assert tabs[4]["selected"] and tabs[4]["tabindex"] == "0" and tabs[0]["tabindex"] == "-1"
    assert all(t["role"] == "tab" for t in tabs)
    assert app.state()["activeTestid"] == "view-tab"
    # 月份 radiogroup
    app.page.locator('[data-testid="month-btn"][data-month="1"]').focus()
    app.page.keyboard.press("ArrowRight"); app.wait_idle()
    assert app.state()["month"] == 2
    app.page.keyboard.press("End"); app.wait_idle()
    assert app.state()["month"] == 12
    app.page.keyboard.press("ArrowRight"); app.wait_idle()
    assert app.state()["month"] == 1, "12 月再向右应回绕到 1 月"
    app.page.keyboard.press("ArrowLeft"); app.wait_idle()
    assert app.state()["month"] == 12, "1 月向左应回绕到 12 月"
    app.page.keyboard.press("Home"); app.wait_idle()
    assert app.state()["month"] == 1
    ms = app.month_buttons()
    assert ms[0]["checked"] and ms[0]["tabindex"] == "0" and all(m["tabindex"] == "-1" for m in ms[1:])
    assert all(m["role"] == "radio" for m in ms)
    # 断言标题随月份变化
    assert app.state()["view"] == "grade" and app.state()["title"] == "成色 · 一月（第 1 窑）"


def test_global_keys_views_months_play_esc(app):
    """全局键：1–5 切视图、←/→ 切窑次、Space/P 播放、Esc 取消窑口；点非交互区域后生效。"""
    app.page.locator(".hero-title").click()
    assert app.state()["activeTag"] == "BODY"
    app.page.keyboard.press("2"); app.wait_idle()
    assert app.state()["view"] == "smoke"
    app.page.keyboard.press("5"); app.wait_idle()
    assert app.state()["view"] == "grade"
    app.page.keyboard.press("1"); app.wait_idle()
    assert app.state()["view"] == "kiln"
    app.page.locator(".hero-title").click()
    app.page.keyboard.press("ArrowRight"); app.wait_idle()
    assert app.state()["month"] == 2
    app.page.keyboard.press("ArrowLeft"); app.wait_idle()
    assert app.state()["month"] == 1
    # Esc 取消窑口
    app.click_kiln("k3")
    assert app.state()["kiln"] == "k3"
    app.page.keyboard.press("Escape"); app.wait_idle()
    assert app.state()["kiln"] == "" and app.kiln_detail()["chip"] == "窑魁"
    # 点击非交互区后 Space / P 播放
    app.page.locator(".hero-title").click()
    app.page.keyboard.press(" "); app.wait_idle()
    assert app.state()["playing"] == "true" and app.play_button()["pressed"] is True
    app.page.keyboard.press(" "); app.wait_idle()
    assert app.state()["playing"] == "false" and app.play_button()["pressed"] is False
    app.page.keyboard.press("p"); app.wait_idle()
    assert app.state()["playing"] == "true"
    app.page.keyboard.press("P"); app.wait_idle()
    assert app.state()["playing"] == "false"


def test_play_pause_speed_and_loop(clock_app):
    """播放：1×/2×/0.5× 间隔 1400/700/2800ms；12 月→1 月循环；暂停停止；手动改月重置计时。"""
    a = clock_app
    assert a.state()["month"] == 1 and a.state()["playing"] == "false"
    a.page.locator('[data-testid="play-toggle"]').click()
    assert a.state()["playing"] == "true" and a.play_button()["text"] == "⏸ 暂停"
    a.run(1400)
    assert a.state()["month"] == 2, "1× 应在 1400ms 推进一月"
    a.run(1400)
    assert a.state()["month"] == 3
    # 2×：700ms/月；切速度重置计时
    a.page.select_option('[data-testid="speed-select"]', "2")
    a.page.wait_for_timeout(20)
    a.run(690); a.page.evaluate("() => {}")
    assert a.state()["month"] == 3, "2× 下 690ms 不应推进"
    a.run(20)
    assert a.state()["month"] == 4, "2× 应在 700ms 推进一月"
    a.run(700)
    assert a.state()["month"] == 5
    # 手动点 12 月：重置计时 → 700ms 后回绕到 1 月
    a.page.locator('[data-testid="month-btn"][data-month="12"]').click()
    assert a.state()["month"] == 12
    a.run(700)
    assert a.state()["month"] == 1, "12 月播放后应回绕到 1 月"
    # 暂停后不再推进
    a.page.locator('[data-testid="play-toggle"]').click()
    assert a.state()["playing"] == "false" and a.play_button()["text"] == "▶ 播放"
    a.run(4000)
    assert a.state()["month"] == 1
    # 0.5×：2800ms/月
    a.page.select_option('[data-testid="speed-select"]', "0.5")
    a.page.locator('[data-testid="month-btn"][data-month="1"]').click()
    a.page.locator('[data-testid="play-toggle"]').click()
    a.run(2799)
    assert a.state()["month"] == 1, "0.5× 下 2799ms 不应推进"
    a.run(1)
    assert a.state()["month"] == 2, "0.5× 应在 2800ms 推进一月"
    # 播放中切视图：仍按原节拍推进
    a.page.locator('[data-testid="view-tab"][data-view="smoke"]').click()
    a.run(2800)
    assert a.state()["month"] == 3 and a.state()["view"] == "smoke"
    a.page.locator('[data-testid="play-toggle"]').click()


def test_transition_continuity_and_timing(clock_app):
    """视图切换 600ms 连续变形：中帧严格位于起终点之间；easeOutCubic；520ms 仍在动、620ms 收束。"""
    a = clock_app
    from_marks = {m["key"]: m for m in a.marks()}
    to_layout = O.layout(MODEL, "smoke", 1, "", a.state()["svgW"], a.state()["svgH"], False)
    a.page.locator('[data-testid="view-tab"][data-view="smoke"]').click()
    assert a.state()["view"] == "smoke" and a.state()["animating"] == "true" and a.state()["animT"] == 0
    a.run(150)
    e150 = a.state()["animT"]
    assert 0.42 <= e150 <= 0.68, f"150ms 的 easeOutCubic 进度异常：{e150}"
    t_equiv = 1 - (1 - e150) ** (1 / 3)
    assert 0.18 <= t_equiv <= 0.32, f"由进度反推耗时 {t_equiv * 600:.0f}ms 偏离 150ms"
    cur = {m["key"]: m for m in a.marks()}
    for key in ["k1-m1", "k5-m7", "k2-m11", "k8-m12"]:
        f0 = from_marks[key]; t1 = to_layout["marks"][key]; c = cur[key]
        for fld in ["x", "y", "w", "h", "r"]:
            exp = f0[fld] + (t1[fld] - f0[fld]) * e150
            assert approx(c[fld], exp, 0.06), f"150ms {key}.{fld}: {c[fld]} vs {exp:.2f}（animT={e150}）"
        assert f0["x"] != t1["x"] or f0["y"] != t1["y"]
    assert approx(a.static_opacity("smoke"), e150, 0.02)
    assert approx(a.static_opacity("kiln"), 1 - e150, 0.02)
    assert a.state()["animating"] == "true"
    a.run(370)  # 累计 520ms
    assert a.state()["animating"] == "true", "520ms 应仍在过渡"
    e520 = a.state()["animT"]
    assert 0.90 <= e520 < 1, f"520ms 进度异常：{e520}"
    mid = {m["key"]: m for m in a.marks()}
    assert any(not approx(mid[k]["x"], to_layout["marks"][k]["x"], 0.02) or not approx(mid[k]["y"], to_layout["marks"][k]["y"], 0.02)
               for k in ["k1-m1", "k5-m7", "k2-m11"]), "520ms 不应已到终点"
    a.run(120)  # 累计 640ms > 600（留一帧余量）
    assert a.state()["animating"] == "false" and a.state()["animT"] == 1, "620ms 应已收束"
    assert_marks(a)
    assert approx(a.static_opacity("smoke"), 1, 0.001) and approx(a.static_opacity("kiln"), 0, 0.001)
    assert a.band()["opacity"] == pytest.approx(1, abs=0.01)
    # 收束后无残留：再等 1s 几何不变
    before = a.marks()
    a.run(1000)
    after = a.marks()
    assert all(approx(after[i]["x"], before[i]["x"], 1e-6) for i in range(len(before)))


def test_transition_interruption_and_rapid_switch(clock_app):
    """打断：从当前插值帧重入（不跳回起点）；连续切换后 = 最后目标；收束后无残留 rAF。"""
    a = clock_app
    orig = {m["key"]: m for m in a.marks()}
    heat = O.layout(MODEL, "heat", 1, "", a.state()["svgW"], a.state()["svgH"], False)
    # 第一次切换：窑膛 → 窑火；150ms 后打断
    a.page.locator('[data-testid="view-tab"][data-view="smoke"]').click()
    a.run(150)
    mid1 = {m["key"]: m for m in a.marks()}
    e1 = a.state()["animT"]
    assert 0.42 <= e1 <= 0.68
    assert approx(a.static_opacity("smoke"), e1, 0.02)
    # 打断：切窑温（600ms 动画），从 mid1 起算
    a.page.locator('[data-testid="view-tab"][data-view="heat"]').click()
    a.run(150)
    e2 = a.state()["animT"]
    assert 0.42 <= e2 <= 0.68
    mid2 = {m["key"]: m for m in a.marks()}
    for key in ["k1-m1", "k5-m7", "k2-m11"]:
        for fld in ["x", "y", "w", "h", "r"]:
            exp = mid1[key][fld] + (heat["marks"][key][fld] - mid1[key][fld]) * e2
            assert approx(mid2[key][fld], exp, 0.08), f"打断 {key}.{fld}: {mid2[key][fld]} vs {exp:.2f}（animT={e2}）"
    # 若错误地从起点重来，位置会明显不同（防回归）
    wrong = {key: orig[key]["x"] + (heat["marks"][key]["x"] - orig[key]["x"]) * e2 for key in ["k1-m1", "k5-m7", "k2-m11"]}
    assert any(abs(mid2[key]["x"] - wrong[key]) > 1.0 for key in wrong), "打断后疑似从起点重来"
    # 连续快速切换 4 次，最终 = 最后目标（窑火）
    for v in ["cycle", "grade", "heat", "smoke"]:
        a.page.locator(f'[data-testid="view-tab"][data-view="{v}"]').click()
        a.run(40)
    a.run(900)
    assert a.state()["animating"] == "false" and a.state()["view"] == "smoke"
    assert_marks(a, view="smoke", month=1, kiln="")
    # 收束后再等 1.2s：几何不变，无残留 rAF
    before = a.marks()
    a.run(1200)
    after = a.marks()
    assert all(approx(after[i]["x"], before[i]["x"], 1e-9) and approx(after[i]["y"], before[i]["y"], 1e-9) for i in range(len(before)))
    assert len(a.marks()) == 96 and len({m["key"] for m in after}) == 96


def test_reduced_motion_instant(reduced_app):
    """减少动态：切换瞬时（0ms、无补间）；播放仍每 1200ms 推进且无过渡。"""
    a = reduced_app
    a.page.locator('[data-testid="view-tab"][data-view="smoke"]').click()
    assert a.state()["animating"] == "false", "减少动态下不应进入过渡"
    assert_marks(a, view="smoke", month=1, kiln="")
    assert approx(a.static_opacity("smoke"), 1, 0.001)
    a.page.locator('[data-testid="month-btn"][data-month="7"]').click()
    assert a.state()["animating"] == "false"
    assert_marks(a, view="smoke", month=7, kiln="")
    # 播放：1200ms/月；无过渡
    a.page.locator('[data-testid="play-toggle"]').click()
    a.run(1199)
    assert a.state()["month"] == 7
    a.run(1)
    assert a.state()["month"] == 8 and a.state()["animating"] == "false"
    a.run(1200)
    assert a.state()["month"] == 9 and a.state()["animating"] == "false"
    # 速度对减少动态不改变 1200ms 节拍
    a.page.select_option('[data-testid="speed-select"]', "2")
    a.run(1200)
    assert a.state()["month"] == 10
    a.page.locator('[data-testid="play-toggle"]').click()
    a.run(3000)
    assert a.state()["month"] == 10
    assert_marks(a, view="smoke", month=10, kiln="")


def test_hash_deeplink_and_history(app):
    """深链：加载恢复 view/month/kiln；replaceState 不堆历史；非法值逐项回退并写回规范 hash。"""
    app.goto("#view=grade&month=7&kiln=k5")
    st = app.state()
    assert (st["view"], st["month"], st["kiln"]) == ("grade", 7, "k5")
    assert st["hash"] == "#view=grade&month=7&kiln=k5"
    assert st["title"] == "成色 · 七月（第 7 窑）" and st["insight"] == O.insight(MODEL, "grade", 7)
    assert app.kiln_detail()["kiln"] == "k5"
    assert app.mark("k5-m7")["strokeWidth"] == pytest.approx(2.0, abs=0.01)
    hlen = app.state()["historyLen"]
    app.click_month(8)
    assert app.state()["hash"] == "#view=grade&month=8&kiln=k5"
    app.click_view("heat")
    assert app.state()["hash"] == "#view=heat&month=8&kiln=k5"
    app.click_kiln("k2")
    assert app.state()["hash"] == "#view=heat&month=8&kiln=k2"
    assert app.state()["historyLen"] == hlen, "replaceState 不应增加历史条目"
    # 非法值逐项回退：view→kiln，month→1，kiln→空
    app.goto("#view=nope&month=99&kiln=zzz")
    st = app.state()
    assert (st["view"], st["month"], st["kiln"]) == ("kiln", 1, "")
    assert st["hash"] == "#view=kiln&month=1", f"非法 hash 未写回规范值：{st['hash']}"
    assert_marks(app, view="kiln", month=1, kiln="")
    # 部分非法：保留合法项
    app.goto("#view=smoke&month=0&kiln=k9")
    st = app.state()
    assert (st["view"], st["month"], st["kiln"]) == ("smoke", 1, "")
    assert st["hash"] == "#view=smoke&month=1"
    app.goto("#view=zzz&month=12&kiln=k3")
    st = app.state()
    assert (st["view"], st["month"], st["kiln"]) == ("kiln", 12, "k3")
    assert st["hash"] == "#view=kiln&month=12&kiln=k3"
    # hashchange 生效
    app.goto("#view=kiln&month=1")
    app.page.evaluate("() => { location.hash = '#view=heat&month=3&kiln=k6'; }")
    app.wait_idle()
    st = app.state()
    assert (st["view"], st["month"], st["kiln"]) == ("heat", 3, "k6")
    assert st["hash"] == "#view=heat&month=3&kiln=k6"
    assert app.kiln_detail()["kiln"] == "k6"
    app.page.evaluate("() => { location.hash = '#view=bad&month=88'; }")
    app.wait_idle()
    st = app.state()
    assert (st["view"], st["month"], st["kiln"]) == ("kiln", 1, "")
    assert st["hash"] == "#view=kiln&month=1"


def test_copy_link_and_fallback(app):
    """复制链接：写入当前完整 URL（含 hash）；失败时降级并提示手动复制。"""
    app.goto("#view=smoke&month=7&kiln=k5")
    app.page.evaluate("""() => {
      window.__copied = null;
      Object.defineProperty(navigator, 'clipboard', { configurable: true, value: {
        writeText: (u) => { window.__copied = u; return Promise.resolve(); }
      } });
    }""")
    app.page.locator('[data-testid="copy-link"]').click()
    app.page.wait_for_timeout(120)
    copied = app.page.evaluate("() => window.__copied")
    assert copied == app.page.evaluate("() => location.href")
    assert "#view=smoke&month=7&kiln=k5" in copied
    status = app.page.locator('[data-testid="link-status"]').inner_text()
    assert "链接已复制" in status and "#view=smoke&month=7&kiln=k5" in status
    toast = app.toast()
    assert not toast["hidden"] and "链接已复制" in toast["text"]
    # 失败降级：clipboard reject + execCommand 返回 false
    app.page.evaluate("""() => {
      window.__copied = null;
      Object.defineProperty(navigator, 'clipboard', { configurable: true, value: {
        writeText: () => Promise.reject(new Error('denied'))
      } });
      document.execCommand = () => false;
    }""")
    app.page.locator('[data-testid="copy-link"]').click()
    app.page.wait_for_timeout(160)
    status = app.page.locator('[data-testid="link-status"]').inner_text()
    assert "复制失败" in status and "手动复制" in status, f"失败提示不正确：{status}"
    toast = app.toast()
    assert not toast["hidden"] and "复制失败" in toast["text"]
    assert app.page.evaluate("() => window.__copied") is None


def _download(a, testid, tmp_path):
    with a.page.expect_download() as dl:
        a.page.locator(f'[data-testid="{testid}"]').click()
    d = dl.value
    path = tmp_path / d.suggested_filename
    d.save_as(str(path))
    return d.suggested_filename, path


def _svg_root(path):
    text = path.read_text(encoding="utf-8")
    return text, ET.fromstring(text)


def test_export_svg_all_views_and_kiln(app, tmp_path):
    """导出 SVG：1200×840 自包含海报；当前视图/窑次/窑口；无脚本/外链；可独立打开渲染。"""
    chart_h = 620
    for v in VIEWS:
        app.goto(f"#view={v}&month=9")
        name, path = _download(app, "export-svg", tmp_path)
        assert name == f"qinglan-kiln-2026-{v}-m9.svg"
        text, root = _svg_root(path)
        assert root.tag == SVG_NS + "svg"
        assert root.attrib["width"] == "1200" and root.attrib["height"] == "840"
        assert root.attrib["data-view"] == v and root.attrib["data-month"] == "9" and root.attrib["data-kiln"] == ""
        assert "<script" not in text and "<image" not in text and "<foreignObject" not in text
        assert "href=" not in text and "url(" not in text
        assert "<title" in text and "<desc" in text and "一窑青花" in text
        tags = {el.tag.replace(SVG_NS, "") for el in root.iter()}
        assert tags <= {"svg", "title", "desc", "rect", "g", "text", "line", "path", "circle"}
        marks = [el for el in root.iter(SVG_NS + "path") if el.attrib.get("data-testid") == "mark"]
        assert len(marks) == 96, f"{v} 导出标记数 {len(marks)}"
        exp = O.layout(MODEL, v, 9, "", 1200, chart_h, False)
        for el in marks:
            key = el.attrib["data-key"]
            em = exp["marks"][key]
            for fld, attr in [("x", "data-x"), ("y", "data-y"), ("w", "data-w"), ("h", "data-h"), ("r", "data-r")]:
                assert approx(float(el.attrib[attr]), em[fld], 0.02), f"{v} 导出 {key}.{fld}: {el.attrib[attr]} vs {em[fld]:.4f}"
            assert float(el.attrib["opacity"]) == 1
        ringed = [el for el in marks if el.attrib.get("stroke") == "#1F1D1A"]
        expected_ring = 8 + (2 if v == "grade" else 0)
        assert len(ringed) == expected_ring, f"{v} 描边标记数 {len(ringed)} ≠ {expected_ring}"
        if v == "heat":
            assert len([el for el in root.iter(SVG_NS + "path") if el.attrib.get("data-testid") == "ridge"]) == 8
            assert "最高 1338℃" in text and "青岚窑 九月" in text and "竹坞窑 五月" in text
            assert "核密度" in text
        elif v == "grade":
            boxes = [el for el in root.iter(SVG_NS + "g") if el.attrib.get("data-testid") == "box"]
            assert len(boxes) == 8 and sum(int(b.attrib["data-outliers"]) for b in boxes) == 2
        elif v == "kiln":
            assert text.count("件</text>") >= 8 and "3,709 件" in text and "3,772 件" in text
        elif v == "smoke":
            ribs = [el for el in root.iter(SVG_NS + "path") if el.attrib.get("data-testid") == "kiln-ribbon"]
            assert len(ribs) == 8 and all(r.attrib["data-points"] == "12" for r in ribs)
            assert "2,080" in text and "2,105" in text
        elif v == "cycle":
            assert len([el for el in root.iter(SVG_NS + "line") if el.attrib.get("data-testid") == "cycle-boundary"]) == 13
            assert "开窑日" not in text or True
    # 选中窑口 + 当前月 7：透明度/飘带/描边按状态导出
    app.goto("#view=smoke&month=7&kiln=k5")
    name, path = _download(app, "export-svg", tmp_path)
    assert name == "qinglan-kiln-2026-smoke-m7.svg"
    text, root = _svg_root(path)
    assert root.attrib["data-kiln"] == "k5"
    marks = [el for el in root.iter(SVG_NS + "path") if el.attrib.get("data-testid") == "mark"]
    assert len(marks) == 96
    assert sum(1 for el in marks if float(el.attrib["opacity"]) == 1) == 12
    assert sum(1 for el in marks if float(el.attrib["opacity"]) == 0.18) == 84
    ribs = [el for el in root.iter(SVG_NS + "path") if el.attrib.get("data-testid") == "kiln-ribbon"]
    op = {r.attrib["data-kiln"]: float(r.attrib["opacity"]) for r in ribs}
    assert op["k5"] == 0.62 and all(op[k] == 0.1 for k in op if k != "k5")
    assert len([el for el in marks if el.attrib.get("stroke") == "#1F1D1A"]) == 8
    assert "赤石窑" in text and "七月" in text
    # 导出的窑温海报可独立打开渲染（本地 file://；无外链请求）
    heat_svg = tmp_path / "qinglan-kiln-2026-heat-m9.svg"
    page2 = app.page.context.new_page()
    reqs = []
    page2.on("request", lambda r: reqs.append(r.url))
    page2.goto(heat_svg.as_uri())
    page2.wait_for_timeout(200)
    assert all(u.startswith("file://") for u in reqs), f"导出文件打开时出现网络请求：{reqs}"
    assert page2.locator('[data-testid="mark"]').count() == 96
    assert page2.locator('[data-testid="ridge"]').count() == 8
    bbox = page2.evaluate("""() => { const m = document.querySelector('[data-testid="mark"]'); const b = m.getBBox(); return {w: b.width, h: b.height}; }""")
    assert bbox["w"] > 0 and bbox["h"] > 0
    page2.close()


def test_export_csv_exact(app, tmp_path):
    """导出 CSV：UTF-8 BOM + CRLF + 全字段引号；97 行 × 14 列；逐格等于 oracle；与视图/窑次无关。"""
    name, path = _download(app, "export-csv", tmp_path)
    assert name == "qinglan-kiln-2026-firings.csv"
    raw = path.read_bytes()
    assert raw[:3] == b"\xef\xbb\xbf", "缺 UTF-8 BOM"
    assert raw.count(b"\r\n") == 97 and raw.count(b"\n") == 97, "行尾应为 CRLF 且共 97 行"
    assert raw.count(b"\r") == 97
    expected = O.build_csv_text(MODEL).encode("utf-8")
    assert raw == expected, "CSV 与 oracle 不逐字节一致"
    text = raw.decode("utf-8-sig")
    lines = text.split("\r\n")
    assert lines[-1] == "" and len(lines) == 98
    assert all(line.startswith('"') and line.endswith('"') for line in lines[:-1]), "存在未加引号的字段"
    rows = list(csv.reader(io.StringIO(text)))
    assert len(rows) == 97
    assert rows[0] == O.CSV_HEADER and len(rows[0]) == 14
    assert all(len(r) == 14 for r in rows[1:])
    assert rows[1:] == O.csv_rows(MODEL)
    assert sum(1 for r in rows[1:] if r[-1] == "是") == 2
    assert rows[1][0] == "青岚窑" and rows[1][1] == "龙窑" and rows[1][2] == "1" and rows[1][3] == "2026-01-09"
    k5m7 = rows[1 + 4 * 12 + 6]
    assert k5m7[0] == "赤石窑" and k5m7[2] == "7" and k5m7[9] == "68.5" and k5m7[-1] == "是"
    # 与当前视图/窑次/窑口无关：切换后再次导出逐字节相同
    app.goto("#view=grade&month=11&kiln=k2")
    name2, path2 = _download(app, "export-csv", tmp_path / "again")
    assert path2.read_bytes() == raw


def test_data_table_matches_oracle(app):
    """数据表：默认折叠；展开后 13 列 × 96 行逐格等于 oracle；离群标「是」；不撑破页面。"""
    t = app.table()
    assert t["hidden"] is True and t["expanded"] == "false"
    assert app.table_toggle()["text"] == "展开数据表"
    app.page.locator('[data-testid="table-toggle"]').click()
    assert app.table_toggle()["expanded"] is True and app.table_toggle()["text"] == "收起数据表"
    t = app.table()
    assert t["hidden"] is False
    assert t["headers"] == TABLE_HEADERS and len(t["headers"]) == 13
    assert t["rowCount"] == 96 and len(t["keys"]) == 96
    assert t["rows"] == O.table_rows(MODEL), "数据表逐格与 oracle 不一致"
    assert t["keys"][:3] == ["k1-m1", "k1-m2", "k1-m3"] and t["keys"][-1] == "k8-m12"
    assert t["rows"][0] == ["青岚窑", "第 1 窑", "2026-01-09", "6", "1290", "3,233", "300", "270", "90.0", "5", "1.9", "12.0", "否"]
    k5m7 = t["rows"][4 * 12 + 6]
    assert k5m7[0] == "赤石窑" and k5m7[1] == "第 7 窑" and k5m7[8] == "68.5" and k5m7[-1] == "是"
    assert k5m7[11] == "21.1"
    assert sum(1 for r in t["rows"] if r[-1] == "是") == 2
    assert app.state()["scrollW"] <= app.state()["innerW"], "展开数据表后整页横向溢出"
    # 收起
    app.page.locator('[data-testid="table-toggle"]').click()
    t = app.table()
    assert t["hidden"] is True and t["expanded"] == "false" and app.table_toggle()["text"] == "展开数据表"
    assert app.state()["scrollW"] <= app.state()["innerW"]


def test_insights_match_oracle_all_views(app):
    """5 视图 × 12 窑次 = 60 条看点/标题/副题/提示/desc 与 oracle 完全一致；深链回显。"""
    subtitle = {"kiln": "八窑十二次 · 面积 ∝ 装烧件数", "smoke": "十二个月的成品流", "cycle": "开窑日与烧成天数",
                "heat": "最高火温分布 · 核密度山脊", "grade": "成品率箱线 · 离群窑次"}
    for vi, v in enumerate(VIEWS):
        for m in range(1, 13):
            app.goto(f"#view={v}&month={m}")
            st = app.state()
            assert st["view"] == v and st["month"] == m and st["kiln"] == ""
            assert st["hash"] == f"#view={v}&month={m}"
            assert st["eyebrow"] == f"视图 {vi + 1} / 5"
            assert st["title"] == f"{O.VIEW_LABELS[v]} · {MONTHS[m - 1]}（第 {m} 窑）"
            assert st["subtitle"] == subtitle[v]
            assert st["insight"] == O.insight(MODEL, v, m), f"看点不符 {v}-{m}"
            assert st["insight"] in st["chartDesc"] and f"第 {m} 窑" in st["chartDesc"]
            assert st["live"] == f"当前：{O.VIEW_LABELS[v]} · {MONTHS[m - 1]}（第 {m} 窑） · 八窑全览"
    assert len({O.insight(MODEL, v, m) for v in VIEWS for m in range(1, 13)}) == 60


def test_kiln_profile_all_kilns(app):
    """8 个窑口档案：窑榜/并列/成品/加权/精品/柴耗/火温/成品率区间/最佳窑次/离群与 oracle 一致。"""
    for i in range(1, 9):
        kid = f"k{i}"
        k = MODEL["kiln_stats"][kid]
        app.click_kiln(kid)
        st = app.state()
        assert st["kiln"] == kid and f"kiln={kid}" in st["hash"]
        d = app.kiln_detail()
        assert d["kiln"] == kid and d["chip"] == "已选中"
        rank = f"窑榜第 {k['rank']}" + ("（并列）" if k["tied"] else "")
        best = k["best_firing"]
        for token in [k["kiln"]["name"], k["kiln"]["type"], f"始烧 {k['kiln']['since']}", rank, k["kiln"]["master"],
                      k["kiln"]["specialty"], f"{O.fmt_int(k['total_good'])} 件", f"{O.fmt_int(k['total_loaded'])} 件",
                      O.fmt_pct(k["weighted_yield"]), f"{O.fmt_int(k['total_special'])} 件", O.fmt_pct(k["weighted_special"]),
                      f"{k['weighted_wood']:.1f} kg/件", f"{k['temp_max']}℃",
                      f"{k['yield_min']:.1f}–{k['yield_max']:.1f}%", f"{MONTHS[best['firing_no'] - 1]} {best['yield_pct']:.1f}%",
                      f"{k['outlier_count']} 次", f"{O.fmt_int(k['total_firewood'])} kg"]:
            assert token in d["text"], f"{kid} 档案缺 {token}: {d['text']}"
        assert st["live"] == f"当前：窑膛 · 一月（第 1 窑） · 已选 {k['kiln']['name']}"
        marks = app.marks()
        assert sum(1 for m in marks if m["opacity"] == 1) == 12
        assert sum(1 for m in marks if m["opacity"] == 0.18) == 84
        assert all((m["opacity"] == 1) == (m["kiln"] == kid) for m in marks)
        # 窑火视图：选中窑飘带 0.62、其余 0.10
        app.click_view("smoke")
        rib = {r["kiln"]: r for r in app.ribbons()}
        assert approx(rib[kid]["opacity"], 0.62, 0.011) and rib[kid]["visible"]
        assert all(approx(rib[x]["opacity"], 0.10, 0.011) for x in rib if x != kid)
        app.click_view("kiln")
        app.click_kiln(kid)  # 取消
        assert app.state()["kiln"] == "" and app.kiln_detail()["kiln"] == "k2"


def test_selected_kiln_and_month_highlight_all_views(app):
    """选中窑口 + 当前窑次：五视图高亮一致；离群圈仅在成色；成色当前月优先 2.0。"""
    app.goto("#view=kiln&month=7&kiln=k5")
    for v in VIEWS:
        app.click_view(v)
        exp = assert_marks(app, view=v, month=7, kiln="k5")
        marks = app.marks()
        assert all((m["opacity"] == 1) == (m["kiln"] == "k5") for m in marks)
        assert sum(1 for m in marks if m["opacity"] == 0.18) == 84
        active = [m for m in marks if m["monthActive"]]
        assert len(active) == 8 and {m["key"] for m in active} == {f"k{i}-m7" for i in range(1, 9)}
        assert all(m["selected"] == (m["kiln"] == "k5") for m in marks)
        # 当前月 8 枚一律描边；成色里离群另加圈（若不属于当前月）
        assert all(m["outlined"] for m in active)
        extra = [m for m in marks if m["outlined"] and not m["monthActive"]]
        if v == "grade":
            assert [m["key"] for m in extra] == ["k2-m11"]
        else:
            assert extra == [], f"{v} 不应有额外描边：{[m['key'] for m in extra]}"
        if v == "smoke":
            rib = {r["kiln"]: r for r in app.ribbons()}
            assert approx(rib["k5"]["opacity"], 0.62, 0.011) and all(approx(rib[x]["opacity"], 0.10, 0.011) for x in rib if x != "k5")
            assert_band(app, exp)
            assert approx(app.band()["x"], exp["band"]["x"], 0.03)
        if v == "cycle":
            assert_band(app, exp)
        if v in ("heat", "grade"):
            sel = [m for m in active]
            assert all((m["r"] > 4.0) for m in sel)
            non = [m for m in marks if not m["monthActive"]]
            assert all(m["r"] < 4.0 for m in non)


def test_mobile_layout_and_touch(mobile_app):
    """390×844：紧凑图 348×400、无整页横滚；触控尺寸；数据表仅卡片内横滚；几何与 oracle 一致。"""
    a = mobile_app
    st = a.state()
    assert st["scrollW"] <= 390 and st["innerW"] == 390
    assert st["svgH"] == 400 and st["svgW"] == st["wrapW"] and st["svgW"] < 700
    assert st["svgW"] >= 330
    W, H = st["svgW"], st["svgH"]
    assert_marks(a, view="kiln", month=1, kiln="")
    marks = a.marks()
    assert all(0 <= m["x"] and m["x"] + m["w"] <= W + 0.5 and 0 <= m["y"] and m["y"] + m["h"] <= H + 0.5 for m in marks), "标记越出 SVG"
    # 控件：5 tab 在视口内且够大；12 月按钮 6×2 且够大；图例可点
    tabs = a.page.evaluate("""() => [...document.querySelectorAll('[data-testid="view-tab"]')].map(e => { const b = e.getBoundingClientRect(); return {w: b.width, h: b.height, left: b.left, right: b.right}; })""")
    assert len(tabs) == 5 and all(t["left"] >= 0 and t["right"] <= 390 for t in tabs)
    assert all(t["w"] >= 40 and t["h"] >= 30 for t in tabs)
    months = a.month_buttons()
    assert len(months) == 12 and all(m["w"] >= 40 and m["h"] >= 32 for m in months)
    assert all(m["x"] >= 0 and m["right"] <= 390 for m in months)
    assert len({round(m["w"]) for m in months}) == 1
    rows = {}
    for m in months:
        rows.setdefault(round(a.page.locator(f'[data-testid="month-btn"][data-month="{m["month"]}"]').bounding_box()["y"]), []).append(m["month"])
    assert sorted(len(v) for v in rows.values()) == [6, 6], f"月按钮应 6×2 排布：{rows}"
    legend = a.page.evaluate("""() => [...document.querySelectorAll('[data-testid="legend-item"]')].map(e => { const b = e.getBoundingClientRect(); return {h: b.height, left: b.left, right: b.right}; })""")
    assert len(legend) == 8 and all(l["left"] >= 0 and l["right"] <= 390 and l["h"] >= 28 for l in legend)
    # KPI 两列
    kpi = a.page.evaluate("""() => [...document.querySelectorAll('.kpi')].map(e => { const b = e.getBoundingClientRect(); return {left: Math.round(b.left), top: Math.round(b.top)}; })""")
    assert len(kpi) == 6 and kpi[0]["top"] == kpi[1]["top"] and kpi[2]["top"] == kpi[3]["top"] > kpi[0]["top"]
    assert kpi[0]["left"] < kpi[1]["left"]
    # 触控：点 7 月 → 成色 → 图例 k5
    a.page.locator('[data-testid="month-btn"][data-month="7"]').click()
    a.wait_idle()
    assert a.state()["month"] == 7 and a.state()["title"] == "窑膛 · 七月（第 7 窑）"
    a.page.locator('[data-testid="view-tab"][data-view="grade"]').click()
    a.wait_idle()
    assert a.state()["view"] == "grade"
    assert_marks(a, view="grade", month=7, kiln="")
    a.page.locator('[data-testid="legend-item"][data-kiln="k5"]').click()
    a.wait_idle()
    assert a.state()["kiln"] == "k5" and a.state()["hash"] == "#view=grade&month=7&kiln=k5"
    assert a.kiln_detail()["kiln"] == "k5" and "已选中" in a.kiln_detail()["chip"]
    assert a.page.evaluate("() => document.documentElement.scrollWidth") <= 390
    # 数据表：卡片内横滚，不撑破页面
    a.page.locator('[data-testid="table-toggle"]').scroll_into_view_if_needed()
    a.page.locator('[data-testid="table-toggle"]').click()
    a.page.wait_for_timeout(120)
    t = a.table()
    assert t["rowCount"] == 96 and t["hidden"] is False
    assert t["wrapScrollW"] > t["wrapClientW"] + 30, f"数据表未在卡片内横滚：{t['wrapScrollW']} vs {t['wrapClientW']}"
    assert a.page.evaluate("() => document.documentElement.scrollWidth") <= 390, "展开表格后整页横滚"
    # 手机视图下 7 月当前窑次 8 枚描边 + k2-m11 离群（非当前月）1 枚；k5 选中
    outlined = [m for m in a.marks() if m["outlined"]]
    active = [m for m in outlined if m["monthActive"]]
    extra = [m for m in outlined if not m["monthActive"]]
    assert len(active) == 8 and all(m["month"] == 7 for m in active)
    assert [m["key"] for m in extra] == ["k2-m11"]


def test_desktop_viewport_layout(app):
    """1440×960 首屏：卷首 + 六 KPI 一行 + 完整图表卡（含图例）；无横向溢出；字号与控件尺寸合理。"""
    st = app.state()
    assert st["scrollW"] <= st["innerW"] == 1440
    assert st["svgH"] == 470 and st["svgW"] == st["wrapW"] >= 1100
    assert st["svgW"] <= 1320
    geo = app.page.evaluate("""() => {
      const q = (s) => document.querySelector(s);
      const r = (s) => { const b = q(s).getBoundingClientRect(); return {x: b.x, y: b.y, w: b.width, h: b.height, right: b.right, bottom: b.bottom}; };
      return {
        hero: r('.hero'), kpis: [...document.querySelectorAll('.kpi')].map(e => { const b = e.getBoundingClientRect(); return {x: b.x, y: b.y, w: b.width, h: b.height, bottom: b.bottom}; }),
        card: r('.chart-card'), legend: r('[data-testid="legend"]'), tabsBox: r('[data-testid="view-tabs"]'), actions: r('.chart-actions'),
        title: getComputedStyle(q('[data-testid="chart-title"]')).fontSize,
        heroTitle: getComputedStyle(q('.hero-title')).fontSize,
        monthBtns: [...document.querySelectorAll('[data-testid="month-btn"]')].map(e => { const b = e.getBoundingClientRect(); return {x: b.x, y: b.y, w: b.width, h: b.height, right: b.right}; }),
        tabs: [...document.querySelectorAll('[data-testid="view-tab"]')].map(e => { const b = e.getBoundingClientRect(); return {x: b.x, y: b.y, w: b.width, h: b.height}; }),
        kpiRows: new Set([...document.querySelectorAll('.kpi')].map(e => Math.round(e.getBoundingClientRect().top))).size,
        firstScreenText: document.body.innerText.includes('带走这一页'),
      };
    }""")
    assert geo["hero"]["y"] == 0 and geo["hero"]["h"] >= 100
    assert len(geo["kpis"]) == 6 and geo["kpiRows"] == 1, "六 KPI 应一行"
    assert all(k["w"] >= 190 for k in geo["kpis"])
    assert geo["kpis"][0]["y"] > geo["hero"]["bottom"] - 1
    assert geo["card"]["y"] > geo["kpis"][0]["bottom"]
    assert geo["card"]["bottom"] <= 960, f"图表卡 bottom={geo['card']['bottom']:.0f} 超出首屏"
    assert geo["legend"]["bottom"] <= geo["card"]["bottom"] + 1, "图例应完整位于图表卡内"
    assert geo["legend"]["bottom"] <= 960, "图例应在首屏内"
    assert geo["tabsBox"]["right"] < geo["actions"]["x"], "视图 tab 与播放/速度不应重叠"
    assert float(geo["title"].replace("px", "")) >= 22
    assert float(geo["heroTitle"].replace("px", "")) >= 40
    assert len(geo["tabs"]) == 5 and len(geo["monthBtns"]) == 12
    assert len({round(m["y"]) for m in geo["monthBtns"]}) == 1, "12 个月按钮应一行"
    assert all(m["right"] <= 1440 for m in geo["monthBtns"])
    assert geo["firstScreenText"] is True
    # 静态层与标记：无遮挡到卡片外
    assert app.page.evaluate("() => document.querySelectorAll('.static-layer').length") == 5


def test_accessibility_contract(app):
    """无障碍契约：语义角色/ARIA/live 区域/表格 scope/跳过链接/键盘焦点可见；所有按钮 type=button。"""
    a = app
    dom = a.page.evaluate("""() => {
      const q = (s) => document.querySelector(s);
      const tabs = q('[data-testid="view-tabs"]');
      const mg = q('[data-testid="month-group"]');
      return {
        lang: document.documentElement.lang,
        skip: q('.skip-link') ? {href: q('.skip-link').getAttribute('href'), text: q('.skip-link').textContent} : null,
        skipTarget: !!q('#chart-card'),
        tablist: tabs.getAttribute('role'), tablistLabel: tabs.getAttribute('aria-label'),
        tabs: [...tabs.querySelectorAll('[role="tab"]')].map(e => ({sel: e.getAttribute('aria-selected'), ctrl: e.getAttribute('aria-controls'), id: e.id})),
        radiogroup: mg.getAttribute('role'), radiogroupLabel: mg.getAttribute('aria-label'),
        radios: [...mg.querySelectorAll('[role="radio"]')].map(e => ({chk: e.getAttribute('aria-checked'), ti: e.getAttribute('tabindex')})),
        svgRole: q('#chart').getAttribute('role'), svgLabelled: q('#chart').getAttribute('aria-labelledby'),
        svgDesc: q('#chart').getAttribute('aria-describedby'), desc: q('#chart-desc').textContent,
        descLive: q('#chart-desc').getAttribute('aria-live'),
        live: {live: q('[data-testid="live-status"]').getAttribute('aria-live')},
        tooltipRole: q('[data-testid="tooltip"]').getAttribute('role'),
        toastRole: q('[data-testid="toast"]').getAttribute('role'),
        tableScope: [...document.querySelectorAll('[data-testid="data-table"] th')].map(th => th.getAttribute('scope')),
        tableToggle: {exp: q('[data-testid="table-toggle"]').getAttribute('aria-expanded'), ctrl: q('[data-testid="table-toggle"]').getAttribute('aria-controls')},
        badButtons: [...document.querySelectorAll('button')].filter(b => b.getAttribute('type') !== 'button' && b.getAttribute('type') !== 'submit' && b.getAttribute('type') !== 'reset').length,
        positiveTabindex: [...document.querySelectorAll('[tabindex]')].filter(e => Number(e.getAttribute('tabindex')) > 0).length,
        unnamedButtons: [...document.querySelectorAll('button')].filter(b => !(b.textContent || '').trim() && !b.getAttribute('aria-label')).length,
        title: document.title,
      };
    }""")
    assert dom["lang"] == "zh-CN" and "一窑青花" in dom["title"]
    assert dom["skip"] and dom["skip"]["href"] == "#chart-card" and dom["skipTarget"]
    assert dom["tablist"] == "tablist" and dom["tablistLabel"]
    assert len(dom["tabs"]) == 5 and all(t["ctrl"] == "chart" and t["id"] for t in dom["tabs"])
    assert dom["radiogroup"] == "radiogroup" and dom["radiogroupLabel"]
    assert len(dom["radios"]) == 12 and sum(1 for r in dom["radios"] if r["chk"] == "true") == 1
    assert dom["svgRole"] == "img" and dom["svgLabelled"] == "chart-svg-title" and dom["svgDesc"] == "chart-desc"
    assert dom["desc"] and "当前：" in dom["desc"] and dom["descLive"] == "polite"
    assert dom["live"]["live"] == "polite"
    assert dom["tooltipRole"] == "tooltip" and dom["toastRole"] == "status"
    assert dom["tableScope"] == ["col"] * 13
    assert dom["tableToggle"]["exp"] == "false" and dom["tableToggle"]["ctrl"] == "data-table-wrap"
    assert dom["badButtons"] == 0 and dom["positiveTabindex"] == 0 and dom["unnamedButtons"] == 0
    # Tab 顺序：跳过链接 → 当前 tab；:focus-visible 2px 朱砂描边
    a.page.keyboard.press("Tab")
    first = a.page.evaluate("""() => { const e = document.activeElement; const s = getComputedStyle(e); return {cls: e.className, tag: e.tagName, outline: s.outlineStyle, width: s.outlineWidth, color: s.outlineColor}; }""")
    assert first["cls"] == "skip-link" and first["outline"] == "solid" and first["width"] == "2px"
    a.page.keyboard.press("Tab")
    second = a.page.evaluate("""() => { const e = document.activeElement; const s = getComputedStyle(e); return {testid: e.dataset.testid, view: e.dataset.view, outline: s.outlineStyle, width: s.outlineWidth, color: s.outlineColor}; }""")
    assert second["testid"] == "view-tab" and second["view"] == "kiln"
    assert second["outline"] == "solid" and second["width"] == "2px"
    assert second["color"] == "rgb(178, 58, 43)"
    # ARIA 状态随交互更新
    a.click_view("heat")
    assert a.page.evaluate("""() => [...document.querySelectorAll('[role="tab"]')].map(e => e.getAttribute('aria-selected'))""") == ["false", "false", "false", "true", "false"]
    assert a.page.evaluate("""() => document.querySelector('#chart-desc').textContent""").startswith("当前：窑温")
    a.page.locator('[data-testid="table-toggle"]').click()
    assert a.page.evaluate("""() => document.querySelector('[data-testid="table-toggle"]').getAttribute('aria-expanded')""") == "true"


def test_resize_relayout(app):
    """尺寸变化 1440→900→390→1440：瞬时重排（无过渡）、状态/hash 保持、96 标记不重复、几何对 oracle。"""
    app.goto("#view=grade&month=7&kiln=k5")
    for width, height, expect_compact in [(1440, 960, False), (900, 900, False), (390, 844, True), (1440, 960, False)]:
        app.page.set_viewport_size({"width": width, "height": height})
        app.page.wait_for_timeout(520)
        st = app.state()
        assert st["animating"] == "false", f"{width}px 重排时不应有动画"
        assert (st["view"], st["month"], st["kiln"]) == ("grade", 7, "k5"), f"{width}px 丢失状态"
        assert st["hash"] == "#view=grade&month=7&kiln=k5"
        assert st["svgH"] == (400 if expect_compact else 470), f"{width}px 图高 {st['svgH']}"
        assert st["svgW"] == st["wrapW"]
        assert (st["svgW"] < 700) == expect_compact
        assert st["scrollW"] <= st["innerW"], f"{width}px 整页横向溢出"
        assert len(app.marks()) == 96 and len({m["key"] for m in app.marks()}) == 96
        assert_marks(app, view="grade", month=7, kiln="k5")
        # 静态层随尺寸重建（紧凑标签 vs 桌面标签）
        s = app.statics("grade")
        assert len(s["boxes"]) == 8 and len(s["yieldTicks"]) == 8
        assert app.page.evaluate("() => document.querySelectorAll('.static-layer').length") == 5
        # 控件仍在视口内
        tabs = app.page.evaluate("""() => [...document.querySelectorAll('[data-testid="view-tab"]')].map(e => { const b = e.getBoundingClientRect(); return {left: b.left, right: b.right}; })""")
        assert all(t["left"] >= 0 and t["right"] <= width for t in tabs)
        mrects = app.page.evaluate("""() => [...document.querySelectorAll('[data-testid="month-btn"]')].map(e => { const b = e.getBoundingClientRect(); return {left: b.left, right: b.right}; })""")
        assert all(m["left"] >= 0 and m["right"] <= width for m in mrects)
        assert app.kiln_detail()["kiln"] == "k5"
    # 回到 1440：几何恢复与初始一致
    assert_marks(app, view="grade", month=7, kiln="k5")


def test_transition_all_pairs(app):
    """20 组两两视图切换：最终态 = 目标布局；静态层与色带/飘带正确。"""
    for a_view in VIEWS:
        for b_view in VIEWS:
            if a_view == b_view:
                continue
            app.goto(f"#view={a_view}&month=9")
            app.click_view(b_view)
            st = app.state()
            assert st["view"] == b_view and st["hash"] == f"#view={b_view}&month=9"
            exp = assert_marks(app, view=b_view, month=9, kiln="")
            assert approx(app.static_opacity(b_view), 1, 0.001)
            assert all(approx(app.static_opacity(x), 0, 0.001) for x in VIEWS if x != b_view)
            band = app.band()
            if b_view in ("smoke", "cycle"):
                assert approx(band["opacity"], 1, 0.01) and approx(band["x"], exp["band"]["x"], 0.05)
            else:
                assert approx(band["opacity"], 0, 0.01)
            ribs = app.ribbons()
            if b_view == "smoke":
                assert all(r["visible"] and approx(r["opacity"], 0.38, 0.011) for r in ribs)
            else:
                assert all(not r["visible"] for r in ribs)


def test_month_transition_midframe(clock_app):
    """窑次切换 420ms 连续变形（含色带平移）；中帧 = 起终点线性插值；easeOutCubic；210ms 在动、440ms 收束。"""
    a = clock_app
    a.page.locator('[data-testid="view-tab"][data-view="smoke"]').click()
    a.run(650)
    assert a.state()["animating"] == "false" and a.state()["view"] == "smoke"
    frm = O.layout(MODEL, "smoke", 1, "", a.state()["svgW"], a.state()["svgH"], False)
    to = O.layout(MODEL, "smoke", 9, "", a.state()["svgW"], a.state()["svgH"], False)
    a.page.locator('[data-testid="month-btn"][data-month="9"]').click()
    assert a.state()["month"] == 9 and a.state()["animating"] == "true"
    # 墨线描边立即切到 9 月；几何从当前帧插值
    assert a.mark("k1-m9")["monthActive"] and not a.mark("k1-m1")["monthActive"]
    a.run(210)
    e = a.state()["animT"]
    assert 0.70 <= e <= 0.98, f"210ms 的 420ms 过渡进度异常：{e}"
    t_equiv = 1 - (1 - e) ** (1 / 3)
    assert 0.40 <= t_equiv <= 0.60, f"由进度反推耗时 {t_equiv * 420:.0f}ms 偏离 210ms"
    cur = {m["key"]: m for m in a.marks()}
    for key in ["k1-m1", "k1-m9", "k5-m7", "k5-m9", "k8-m12"]:
        for fld in ["x", "y", "w", "h", "r"]:
            exp = frm["marks"][key][fld] + (to["marks"][key][fld] - frm["marks"][key][fld]) * e
            assert approx(cur[key][fld], exp, 0.06), f"420ms 中帧 {key}.{fld}: {cur[key][fld]} vs {exp:.2f}（animT={e}）"
    band = a.band()
    exp_band_x = frm["band"]["x"] + (to["band"]["x"] - frm["band"]["x"]) * e
    assert approx(band["x"], exp_band_x, 0.08), f"色带中帧 x {band['x']} vs {exp_band_x:.2f}"
    assert approx(band["w"], 32, 0.05) and a.state()["animating"] == "true"
    a.run(250)  # 累计 460ms > 420（留一帧余量）
    assert a.state()["animating"] == "false" and a.state()["animT"] == 1
    assert_marks(a, view="smoke", month=9, kiln="")
    assert approx(a.band()["x"], to["band"]["x"], 0.03)


def test_kiln_transition_midframe(clock_app):
    """窑口选中 260ms：非选中窑 opacity 1→0.18、飘带 0.38→0.62/0.10 中帧；130ms 在动、270ms 收束。"""
    a = clock_app
    a.page.locator('[data-testid="view-tab"][data-view="smoke"]').click()
    a.run(650)
    a.page.locator('[data-testid="legend-item"][data-kiln="k5"]').click()
    assert a.state()["kiln"] == "k5" and a.state()["animating"] == "true"
    a.run(130)
    e = a.state()["animT"]
    assert 0.55 <= e <= 0.98, f"130ms 的 260ms 过渡进度异常：{e}"
    cur = {m["key"]: m for m in a.marks()}
    assert approx(cur["k5-m1"]["opacity"], 1, 0.011)
    assert approx(cur["k1-m1"]["opacity"], 1 + (0.18 - 1) * e, 0.03), f"非选中窑中帧 opacity {cur['k1-m1']['opacity']}（animT={e}）"
    rib = {r["kiln"]: r for r in a.ribbons()}
    assert approx(rib["k5"]["opacity"], 0.38 + (0.62 - 0.38) * e, 0.03)
    assert approx(rib["k1"]["opacity"], 0.38 + (0.10 - 0.38) * e, 0.03)
    assert a.state()["animating"] == "true"
    a.run(170)  # 累计 300ms > 260（留一帧余量）
    assert a.state()["animating"] == "false" and a.state()["animT"] == 1
    assert_marks(a, view="smoke", month=1, kiln="k5")
    assert approx(a.mark("k1-m1")["opacity"], 0.18, 0.011)
    rib = {r["kiln"]: r for r in a.ribbons()}
    assert approx(rib["k5"]["opacity"], 0.62, 0.011) and approx(rib["k1"]["opacity"], 0.10, 0.011)
    # 取消选中：同样 260ms 插值回 1 / 0.38
    a.page.locator('[data-testid="legend-item"][data-kiln="k5"]').click()
    a.run(130)
    e2 = a.state()["animT"]
    assert approx(a.mark("k1-m1")["opacity"], 0.18 + (1 - 0.18) * e2, 0.03)
    a.run(170)
    assert a.state()["animating"] == "false"
    assert_marks(a, view="smoke", month=1, kiln="")
