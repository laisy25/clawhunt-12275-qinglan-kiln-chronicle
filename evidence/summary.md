# 交付摘要 · 一窑青花 · 2026 青岚八窑柴烧档案（ClawHunt #12275）

- **交付形态**：一道完整的「图表切换过渡 · Visual Coding SVG 与动画 · 专家」题（四部分：`brief.md` / `input/` / `reference/` / `rubric.md`），单仓库交付；不是业务系统。
- **一句话**：8 座虚构柴窑 × 12 窑次（96 次窑火）的同一批 96 枚标记，在**窑膛（平方化树图）/ 窑火（流带）/ 窑期（时间轴）/ 窑温（核密度山脊）/ 成色（箱线 + 条带）**五视图间连续变形（600ms、可打断、可播放、可导出），并在一页对账六 KPI、窑口档案、本月看点、数据表与 SVG/CSV 导出。

## 环境与结果

- 本机：**Windows 11 x64**（无容器环境）、Python 3.14.0、pytest 9.2.0、Playwright 1.62.0（Chromium 151 headless）、Pillow 12.1.1；`offline=True` 断网上下文、`file://` 直开。
- 实跑：`python -m pytest -q` → **42 passed**（11 项题包/数据/文档 + 31 项离线 Playwright）；fresh clone 复核 **42 passed**（见 `evidence/tests.txt`、`evidence/fresh-clone.txt`）。
- 复现：`input/generate.py --check`（4 个文件一致）、`input/design/make_design.py --check`（2 个设计稿一致）、`tests/manifest.py --check`（清单一致）、`tests/dump_oracle.py`、`tests/capture_evidence.py`、`tests/cross_check.py` 均通过（见 `evidence/repro.txt`）。
- 去重：对 38 个同批题包逐文件 SHA-256 比对 **0 个相同**（`evidence/cross-check.txt`）；与 #12277 / #12278 三列指纹均不同。
- 未验证（如实声明）：Linux / macOS、Firefox / WebKit、真机、**Docker** / 云 CI（本机无容器、任务不要求）；屏幕阅读器仅按 ARIA 规范与 DOM 断言验证；视觉气质需人工对照设计稿。

## 关键读数（全部可由 `tests/oracle.py` 从原始数据复算）

- 成品 **24,500** 件 / 装烧 27,822 件 → 加权成品率 **88.1%**；窑变精品 **1,023** 件（4.2%）；松柴 313,146 kg → 单件柴耗 **12.8** kg；最高火温 **1338**℃（青岚窑九月、竹坞窑五月并列）；最低 1262℃（鹿鸣窑一月）。
- 窑榜：松烟窑 3,480（1）、青岚窑 3,360（2）、听泉窑 3,180 ＝ 竹坞窑 3,180（并列 3）、陶然窑 3,020（5）、半山窑 2,940（6）、鹿鸣窑 2,760（7）、赤石窑 2,580（8）；窑魁松烟窑。
- 箱线与离群（R type-7 分位；1.5×IQR）：两处离群——赤石窑七月 **68.5%**（165/241，下围栏 79.375）与松烟窑十一月 **98.1%**（255/260，上围栏 94.175）；其余 94 行不越界。
- 月度：成品峰 9 月 2,105（占 8.6%）、谷 7 月 1,900（7.8%）；月度加权成品率 85.7%（七月）–88.8%（九月/十一月）。
- 五视图几何（W=1216 抽检，九月）：窑膛 2×4 面板 + 12 格平方化树图；窑火带厚合计 0.84×绘图高、带序 K1→K8；窑期 `xDay(1)→xDay(366)`；窑温 KDE 带宽 5℃、逐窑峰值归一；成色箱体 Q1–Q3 / 中位 / 须线 / 离群。

## 证据与文件

- `evidence/`：`tests.txt`、`fresh-clone.txt`、`oracle.txt`、`identify.txt`、`cross-check.txt`、`repro.txt`、`MANIFEST.sha256`、5 张 1440×960 桌面截图、1 张选中态截图、2 张 390×844 整页、5 份 1200×840 导出 SVG、1 份选中态导出、`export-sample.csv`、`export-heat-render.png`。
- 代码：`reference/engine.js`（口径/几何/文案/CSV 约 780 行）、`reference/app.js`（交互/过渡/导出约 980 行）、`reference/styles.css`（约 470 行）、`reference/index.html`；`tests/oracle.py`（独立复算约 620 行）、`tests/test_story.py`（42 项）。
- 文档：`brief.md`（R1–R3 + §4 契约）、`rubric.md`（37 条是/否 + 反例 + 对照 + 映射 + P0 + 边界）、`SOURCES.md`（来源/授权/差异/验证范围）、`README.md`、`input/data/README.md`、`input/design/design-notes.md`、`LICENSE`（MIT）。
