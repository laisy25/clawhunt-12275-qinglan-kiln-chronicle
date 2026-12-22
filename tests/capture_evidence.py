#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""重建 evidence/ 下的截图、导出样例、渲染图与 identify.txt。

用法（包根）：
    python tests/capture_evidence.py

产物（evidence/）：
    desktop-kiln.png / desktop-smoke.png / desktop-cycle.png / desktop-heat.png / desktop-grade.png  （1440×960）
    desktop-grade-k5-m7.png（选中态：成色 · 七月 · 赤石窑）
    mobile-kiln-full.png / mobile-heat-full.png（390×844 DPR2 整页）
    export-kiln-m9.svg / export-smoke-m9.svg / export-cycle-m9.svg / export-heat-m9.svg / export-grade-m9.svg
    export-smoke-m7-k5.svg（选中态）；export-sample.csv；export-heat-render.png（1200×840 独立渲染）
    identify.txt（brief / data / key 三列指纹）
离线（offline=True）+ file://；Chromium headless；不联网、不登录。
"""
from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
EVID = ROOT / "evidence"
URL = (ROOT / "reference" / "index.html").as_uri()
sys.path.insert(0, str(ROOT))
import identify as ID  # noqa: E402


def download(page, testid, out_path):
    with page.expect_download() as dl:
        page.locator(f'[data-testid="{testid}"]').click()
    d = dl.value
    d.save_as(str(out_path))
    return d.suggested_filename


def main() -> int:
    EVID.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        # ---------- 桌面 1440×960 ----------
        ctx = browser.new_context(viewport={"width": 1440, "height": 960}, offline=True, accept_downloads=True)
        page = ctx.new_page()
        page.goto(URL)
        page.wait_for_selector('body[data-ready="true"]', state="attached", timeout=15000)
        page.wait_for_timeout(400)
        for v in ["kiln", "smoke", "cycle", "heat", "grade"]:
            page.locator(f'[data-testid="view-tab"][data-view="{v}"]').click()
            page.wait_for_selector('body[data-animating="false"]', state="attached", timeout=5000)
            page.wait_for_timeout(180)
            page.screenshot(path=str(EVID / f"desktop-{v}.png"))
        # 选中态：成色 · 七月 · 赤石窑
        page.goto(URL + "#view=grade&month=7&kiln=k5")
        page.wait_for_selector('body[data-ready="true"]', state="attached", timeout=15000)
        page.wait_for_selector('body[data-animating="false"]', state="attached", timeout=5000)
        page.wait_for_timeout(250)
        page.screenshot(path=str(EVID / "desktop-grade-k5-m7.png"))
        # 导出五视图（九月）与选中态（窑火·七月·赤石窑）+ CSV
        for v in ["kiln", "smoke", "cycle", "heat", "grade"]:
            page.goto(URL + f"#view={v}&month=9")
            page.wait_for_selector('body[data-ready="true"]', state="attached", timeout=15000)
            page.wait_for_selector('body[data-animating="false"]', state="attached", timeout=5000)
            page.wait_for_timeout(160)
            download(page, "export-svg", EVID / f"export-{v}-m9.svg")
        page.goto(URL + "#view=smoke&month=7&kiln=k5")
        page.wait_for_selector('body[data-ready="true"]', state="attached", timeout=15000)
        page.wait_for_selector('body[data-animating="false"]', state="attached", timeout=5000)
        page.wait_for_timeout(160)
        download(page, "export-svg", EVID / "export-smoke-m7-k5.svg")
        download(page, "export-csv", EVID / "export-sample.csv")
        ctx.close()
        # ---------- 导出海报独立渲染 ----------
        ctx = browser.new_context(viewport={"width": 1200, "height": 840}, offline=True)
        page = ctx.new_page()
        page.goto((EVID / "export-heat-m9.svg").as_uri())
        page.wait_for_timeout(350)
        page.screenshot(path=str(EVID / "export-heat-render.png"))
        ctx.close()
        # ---------- 手机 390×844（DPR2 整页） ----------
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                                  device_scale_factor=2, offline=True)
        page = ctx.new_page()
        page.goto(URL)
        page.wait_for_selector('body[data-ready="true"]', state="attached", timeout=15000)
        page.wait_for_timeout(450)
        page.screenshot(path=str(EVID / "mobile-kiln-full.png"), full_page=True)
        page.locator('[data-testid="view-tab"][data-view="heat"]').click()
        page.wait_for_selector('body[data-animating="false"]', state="attached", timeout=5000)
        page.wait_for_timeout(250)
        page.screenshot(path=str(EVID / "mobile-heat-full.png"), full_page=True)
        ctx.close()
        browser.close()

    # ---------- identify.txt ----------
    cur = ID.identify(ROOT)
    lines = [
        "一窑青花 · 题目指纹（identify.py）",
        "brief = %s" % cur["brief"],
        "data  = %s" % cur["data"],
        "key   = %s" % cur["key"],
        "",
        "口径：brief = SHA-256(brief.md)；data = SHA-256(kilns.json || meta.json || firings.csv)；key = SHA-256(brief_hex + data_hex)。",
        "跨包比对见 evidence/cross-check.txt（逐文件 SHA-256）。",
    ]
    (EVID / "identify.txt").write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    names = sorted(x.name for x in EVID.iterdir() if x.is_file())
    print("evidence files now: %d" % len(names))
    for n in names:
        print(" -", n, (EVID / n).stat().st_size)
    return 0


if __name__ == "__main__":
    sys.exit(main())
