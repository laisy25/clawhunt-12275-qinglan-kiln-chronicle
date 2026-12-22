# -*- coding: utf-8 -*-
"""Playwright 夹具与页面读取助手。

约定：
  - 页面通过 file:// 打开 reference/index.html，浏览器上下文 offline=True，禁止网络。
  - 每个测试结束断言未出现 console.error / pageerror。
  - 动画、播放、打断相关测试使用 Playwright Clock（install → pause_at → run_for），
    不依赖真实等待，避免抖动；页面在时钟冻结后只按 run_for 推进时间。
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
TESTS = Path(__file__).resolve().parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))
APP_URL = (ROOT / "reference" / "index.html").as_uri()


class App:
    def __init__(self, page, errors, clock=False):
        self.page = page
        self.errors = errors
        self.clock = clock

    # ---------- 导航 ----------
    def goto(self, hash_=""):
        self.page.goto(APP_URL + hash_)
        self.page.wait_for_selector('body[data-ready="true"]', state="attached", timeout=15000)
        self.page.wait_for_selector('body[data-animating="false"]', state="attached", timeout=8000)
        self.page.wait_for_timeout(80)
        return self

    def run(self, ms):
        assert self.clock, "run() 只用于 clock 夹具"
        self.page.clock.run_for(ms)
        return self

    def wait_idle(self, timeout=8000):
        self.page.wait_for_selector('body[data-animating="false"]', state="attached", timeout=timeout)
        return self

    def click_view(self, view, wait=True):
        self.page.locator(f'[data-testid="view-tab"][data-view="{view}"]').click()
        if wait:
            self.wait_idle()
        return self

    def click_month(self, month, wait=True):
        self.page.locator(f'[data-testid="month-btn"][data-month="{month}"]').click()
        if wait:
            self.wait_idle()
        return self

    def click_kiln(self, kiln, wait=True):
        self.page.locator(f'[data-testid="legend-item"][data-kiln="{kiln}"]').click()
        if wait:
            self.wait_idle()
        return self

    # ---------- 读取 ----------
    def state(self):
        return self.page.evaluate(
            """() => {
              const b = document.body;
              const q = (s) => document.querySelector(s);
              return {
                ready: b.dataset.ready, view: b.dataset.view, month: Number(b.dataset.month), kiln: b.dataset.kiln,
                animating: b.dataset.animating, animT: Number(b.dataset.animT || '1'), playing: b.dataset.playing,
                hash: location.hash, title: q('[data-testid="chart-title"]').textContent,
                subtitle: q('[data-testid="view-subtitle"]').textContent,
                eyebrow: q('[data-testid="view-eyebrow"]').textContent,
                hint: q('[data-testid="view-hint"]').textContent,
                insight: q('[data-testid="insight"]').textContent,
                live: q('[data-testid="live-status"]').textContent,
                chartDesc: q('#chart-desc').textContent,
                chip: q('[data-testid="kiln-chip"]').textContent,
                scrollW: document.documentElement.scrollWidth,
                innerW: window.innerWidth,
                scrollH: document.documentElement.scrollHeight,
                svgW: Number(q('#chart').getAttribute('width')),
                svgH: Number(q('#chart').getAttribute('height')),
                viewBox: q('#chart').getAttribute('viewBox'),
                wrapW: Math.round(q('[data-testid="chart-wrap"]').clientWidth),
                historyLen: history.length,
                activeTag: (document.activeElement && document.activeElement.tagName) || '',
                activeTestid: (document.activeElement && document.activeElement.dataset && document.activeElement.dataset.testid) || '',
              };
            }"""
        )

    def marks(self):
        return self.page.evaluate(
            """() => [...document.querySelectorAll('#chart [data-testid="mark"]')].map(m => ({
              key: m.dataset.key, kiln: m.dataset.kiln, month: Number(m.dataset.month),
              x: Number(m.dataset.x), y: Number(m.dataset.y), w: Number(m.dataset.w), h: Number(m.dataset.h),
              r: Number(m.dataset.r), cx: Number(m.dataset.cx), cy: Number(m.dataset.cy),
              opacity: Number(m.dataset.opacity), visible: m.dataset.visible === 'true',
              selected: m.dataset.selected === 'true', monthActive: m.dataset.monthActive === 'true',
              outlier: m.dataset.outlier === 'true', outlined: m.dataset.outlined === 'true',
              stroke: m.getAttribute('stroke'), strokeWidth: Number(m.getAttribute('stroke-width')),
              fill: m.getAttribute('fill'), d: m.getAttribute('d'),
            }))"""
        )

    def mark(self, key):
        for m in self.marks():
            if m["key"] == key:
                return m
        raise AssertionError(f"找不到标记 {key}")

    def ribbons(self):
        return self.page.evaluate(
            """() => [...document.querySelectorAll('#chart [data-testid="kiln-ribbon"]')].map(l => ({
              kiln: l.dataset.kiln, points: Number(l.dataset.points), visible: l.dataset.visible === 'true',
              opacity: Number(l.getAttribute('opacity')), fill: l.getAttribute('fill'), d: l.getAttribute('d') || '',
            }))"""
        )

    def band(self):
        return self.page.evaluate(
            """() => { const r = document.querySelector('[data-testid="month-band"]'); return {
              x: Number(r.getAttribute('x')), y: Number(r.getAttribute('y')), w: Number(r.getAttribute('width')),
              h: Number(r.getAttribute('height')), opacity: Number(r.getAttribute('opacity')),
              visible: r.dataset.visible === 'true' }; }"""
        )

    def static_opacity(self, view):
        return self.page.evaluate(
            """(v) => { const g = document.querySelector(`[data-testid="static-${v}"]`); return g ? Number(g.getAttribute('opacity')) : null; }""",
            view,
        )

    def static_texts(self, view):
        return self.page.evaluate(
            """(v) => { const g = document.querySelector(`[data-testid="static-${v}"]`); return g ? [...g.querySelectorAll('text')].map(t => t.textContent) : []; }""",
            view,
        )

    def statics(self, view):
        return self.page.evaluate(
            """(v) => { const g = document.querySelector(`[data-testid="static-${v}"]`); const r = { };
              if (!g) return r;
              r.groupLabels = [...g.querySelectorAll('[data-testid="group-label"]')].map(t => ({kiln: t.dataset.kiln, text: t.textContent, x: Number(t.getAttribute('x')), y: Number(t.getAttribute('y'))}));
              r.monthTicks = [...g.querySelectorAll('[data-testid="month-tick"]')].map(t => ({month: Number(t.dataset.month), text: t.textContent, x: Number(t.getAttribute('x')), y: Number(t.getAttribute('y'))}));
              r.monthTotals = [...g.querySelectorAll('[data-testid="month-total"]')].map(t => ({month: Number(t.dataset.month), text: t.textContent, x: Number(t.getAttribute('x')), y: Number(t.getAttribute('y'))}));
              r.boundaries = [...g.querySelectorAll('[data-testid="cycle-boundary"]')].map(l => Number(l.getAttribute('x1')));
              r.rowLabels = [...g.querySelectorAll('[data-testid="row-label"]')].map(t => ({kiln: t.dataset.kiln, text: t.textContent, x: Number(t.getAttribute('x')), y: Number(t.getAttribute('y'))}));
              r.tempTicks = [...g.querySelectorAll('[data-testid="temp-tick"]')].map(t => ({text: t.textContent, x: Number(t.getAttribute('x')), y: Number(t.getAttribute('y'))}));
              r.yieldTicks = [...g.querySelectorAll('[data-testid="yield-tick"]')].map(t => ({text: t.textContent, x: Number(t.getAttribute('x')), y: Number(t.getAttribute('y'))}));
              r.heatNote = (g.querySelector('[data-testid="heat-note"]') || {}).textContent || '';
              r.ridges = [...g.querySelectorAll('[data-testid="ridge"]')].map(p => ({kiln: p.dataset.kiln, d: p.getAttribute('d'), samples: Number(p.dataset.samples), peakT: Number(p.dataset.peakT), peakX: Number(p.dataset.peakX), top: Number(p.dataset.top), base: Number(p.dataset.base), fill: p.getAttribute('fill'), fillOpacity: Number(p.getAttribute('fill-opacity')), stroke: p.getAttribute('stroke')}));
              r.boxes = [...g.querySelectorAll('[data-testid="box"]')].map(b => ({kiln: b.dataset.kiln, q1: Number(b.dataset.q1), med: Number(b.dataset.med), q3: Number(b.dataset.q3), low: Number(b.dataset.low), high: Number(b.dataset.high), outliers: Number(b.dataset.outliers),
                 rect: (() => { const x = b.querySelector('[data-testid="box-rect"]'); return {x: Number(x.getAttribute('x')), y: Number(x.getAttribute('y')), w: Number(x.getAttribute('width')), h: Number(x.getAttribute('height'))}; })(),
                 median: (() => { const x = b.querySelector('[data-testid="box-median"]'); return {x1: Number(x.getAttribute('x1')), y1: Number(x.getAttribute('y1')), y2: Number(x.getAttribute('y2'))}; })(),
                 lines: [...b.querySelectorAll('line')].slice(0, 3).map(l => ({x1: Number(l.getAttribute('x1')), y1: Number(l.getAttribute('y1')), x2: Number(l.getAttribute('x2')), y2: Number(l.getAttribute('y2'))})) }));
              return r; }""",
            view,
        )

    def kpis(self):
        return self.page.evaluate(
            """() => Object.fromEntries([...document.querySelectorAll('[data-testid^="kpi-"]')].map(e => [e.dataset.testid, e.textContent]))"""
        )

    def legend(self):
        return self.page.evaluate(
            """() => [...document.querySelectorAll('[data-testid="legend-item"]')].map(e => ({
              kiln: e.dataset.kiln, name: e.querySelector('.legend-name').textContent,
              pressed: e.getAttribute('aria-pressed') === 'true', active: e.classList.contains('is-active') }))"""
        )

    def tabs(self):
        return self.page.evaluate(
            """() => [...document.querySelectorAll('[data-testid="view-tab"]')].map(e => ({
              view: e.dataset.view, selected: e.getAttribute('aria-selected') === 'true',
              tabindex: e.getAttribute('tabindex'), role: e.getAttribute('role'), active: e.classList.contains('is-active') }))"""
        )

    def month_buttons(self):
        return self.page.evaluate(
            """() => [...document.querySelectorAll('[data-testid="month-btn"]')].map(e => ({
              month: Number(e.dataset.month), checked: e.getAttribute('aria-checked') === 'true',
              tabindex: e.getAttribute('tabindex'), role: e.getAttribute('role'),
              text: e.innerText.replace(/\\s+/g, ' ').trim(),
              w: Math.round(e.getBoundingClientRect().width), h: Math.round(e.getBoundingClientRect().height),
              x: Math.round(e.getBoundingClientRect().left), right: Math.round(e.getBoundingClientRect().right) }))"""
        )

    def kiln_detail(self):
        return self.page.evaluate(
            """() => { const d = document.querySelector('[data-testid="kiln-detail"]'); return {
              kiln: d.dataset.kiln, text: d.innerText.replace(/\\s+/g, ' ').trim(), chip: document.querySelector('[data-testid="kiln-chip"]').textContent }; }"""
        )

    def tooltip(self):
        return self.page.evaluate(
            """() => { const t = document.querySelector('[data-testid="tooltip"]'); return {
              hidden: t.hidden, text: t.innerText, left: t.style.left, top: t.style.top }; }"""
        )

    def table(self):
        return self.page.evaluate(
            """() => { const t = document.querySelector('[data-testid="data-table"]'); return {
              headers: [...t.querySelectorAll('thead th')].map(th => th.textContent.trim()),
              rows: [...t.querySelectorAll('tbody tr')].map(tr => [...tr.querySelectorAll('td')].map(td => td.textContent.trim())),
              keys: [...t.querySelectorAll('tbody tr')].map(tr => tr.dataset.key),
              rowCount: t.querySelectorAll('tbody tr').length,
              hidden: document.querySelector('[data-testid="data-table-wrap"]').hidden,
              expanded: document.querySelector('[data-testid="table-toggle"]').getAttribute('aria-expanded'),
              wrapScrollW: document.querySelector('[data-testid="data-table-wrap"]').scrollWidth,
              wrapClientW: document.querySelector('[data-testid="data-table-wrap"]').clientWidth,
            }; }"""
        )

    def play_button(self):
        return self.page.evaluate(
            """() => { const b = document.querySelector('[data-testid="play-toggle"]'); return { text: b.textContent.trim(), pressed: b.getAttribute('aria-pressed') === 'true' }; }"""
        )

    def table_toggle(self):
        return self.page.evaluate(
            """() => { const b = document.querySelector('[data-testid="table-toggle"]'); return { text: b.textContent.trim(), expanded: b.getAttribute('aria-expanded') === 'true' }; }"""
        )

    def toast(self):
        return self.page.evaluate(
            """() => { const t = document.querySelector('[data-testid="toast"]'); return { hidden: t.hidden, text: t.textContent }; }"""
        )


def _make_context(browser, **kwargs):
    opts = {"viewport": {"width": 1440, "height": 960}, "offline": True, "accept_downloads": True}
    opts.update(kwargs)
    return browser.new_context(**opts)


def _attach(page):
    errors = []
    page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    return errors


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        yield b
        b.close()


@pytest.fixture
def app(browser):
    ctx = _make_context(browser)
    page = ctx.new_page()
    errors = _attach(page)
    a = App(page, errors).goto()
    yield a
    assert not a.errors, f"页面出现错误：{a.errors}"
    ctx.close()


@pytest.fixture
def clock_app(browser):
    """虚拟时钟：用于动画中帧、打断、播放与精确时长断言。"""
    ctx = _make_context(browser)
    page = ctx.new_page()
    errors = _attach(page)
    page.clock.install()
    a = App(page, errors, clock=True).goto()
    page.wait_for_timeout(120)
    page.clock.pause_at(page.evaluate("new Date().toISOString()"))
    yield a
    assert not a.errors, f"页面出现错误：{a.errors}"
    ctx.close()


@pytest.fixture
def mobile_app(browser):
    ctx = _make_context(browser, viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2)
    page = ctx.new_page()
    errors = _attach(page)
    a = App(page, errors).goto()
    yield a
    assert not a.errors, f"页面出现错误：{a.errors}"
    ctx.close()


@pytest.fixture
def reduced_app(browser):
    ctx = _make_context(browser, reduced_motion="reduce")
    page = ctx.new_page()
    errors = _attach(page)
    page.clock.install()
    a = App(page, errors, clock=True).goto()
    page.wait_for_timeout(120)
    page.clock.pause_at(page.evaluate("new Date().toISOString()"))
    yield a
    assert not a.errors, f"页面出现错误：{a.errors}"
    ctx.close()
