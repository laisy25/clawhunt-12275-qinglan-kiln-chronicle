#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从参考成品默认状态重建设计稿（1440×960 桌面 / 390×844 手机）。

用法（包根）：
    python input/design/make_design.py            # 重写 design-desktop.png / design-mobile.png
    python input/design/make_design.py --check    # 逐字节校验设计稿与当前默认状态一致

默认状态：file:// 打开 reference/index.html → 窑膛 · 一月 · 八窑全览。
不联网、不登录；Playwright Chromium headless，等待 data-ready 与布局稳定后截屏。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DESIGN = ROOT / "input" / "design"
URL = (ROOT / "reference" / "index.html").as_uri()

SHOTS = [
    ("design-desktop.png", {"width": 1440, "height": 960}, False),
    ("design-mobile.png", {"width": 390, "height": 844}, True),
]


def shoot():
    out = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        for name, viewport, mobile in SHOTS:
            ctx = browser.new_context(viewport=viewport, offline=True, is_mobile=mobile,
                                      has_touch=mobile, device_scale_factor=1)
            page = ctx.new_page()
            page.goto(URL)
            page.wait_for_selector('body[data-ready="true"]', state="attached", timeout=15000)
            page.wait_for_timeout(700)
            out[name] = page.screenshot(full_page=False)
            ctx.close()
        browser.close()
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="重建或校验一窑青花设计稿")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    shots = shoot()
    if args.check:
        bad = []
        for name, data in shots.items():
            path = DESIGN / name
            if not path.is_file():
                bad.append((name, "缺失"))
            elif path.read_bytes() != data:
                bad.append((name, "与当前默认状态不一致"))
        if bad:
            for name, why in bad:
                print("[fail] %s: %s" % (name, why))
            return 1
        print("[ok] 设计稿与参考成品默认视图逐字节一致（%d 个文件）" % len(shots))
        return 0
    for name, data in shots.items():
        (DESIGN / name).write_bytes(data)
        print("wrote input/design/%s (%d bytes)" % (name, len(data)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
