# 一窑青花 · 2026 青岚八窑柴烧档案 —— Visual Coding 出题交付包（ClawHunt #12275）

> **一句话选题**：为虚构的「青岚陶社」交一道专家级「图表切换过渡」题——8 座柴窑 × 12 窑次（96 次窑火）的 96 枚标记，在**窑膛（平方化树图）/ 窑火（流带）/ 窑期（时间轴）/ 窑温（核密度山脊）/ 成色（箱线 + 条带）**五种视图间连续变形（600ms、可打断、可播放、可导出），并在一页里对账六 KPI、窑口档案、本月看点、数据表、SVG/CSV 导出；附 37 条是/否 rubric、独立 oracle 与 42 项离线验收。
>
> ClawHunt #12275 ｜ 客户代发「数据采集试点」B1 Visual Coding 造题单 ｜ 场景：图表切换过渡 ｜ 难度：专家 ｜ 预算 $110
> **交付坐标**：https://github.com/laisy25/clawhunt-12275-qinglan-kiln-chronicle （public，MIT）
> **预计交付**：包已就绪；中标后 24h 内交最终包，2 天内含 1 轮修订。
> **相关作品**：`clawhunt-12278-seven-days-box-office`（票房五视图：横条/折线/堆叠/气泡/名次）、`clawhunt-12277-egret-bay-tide-yearbook`（潮汐五视图：年轮/潮线/潮历/潮位/温潮）、`clawhunt-11679-sunset-2026`（SVG 数据动画）。

本仓库交付**一道完整的题**（四部分：原始需求、输入素材、参考成品、验收 rubric），不是业务系统；全部数据、窑口、窑主与文案均为**虚构合成**，可追溯、MIT 授权覆盖 AI 模型训练 / 评测 / 改写加工。

## 一、四部分在哪

| 部分 | 位置 | 内容 | 给谁 |
| --- | --- | --- | --- |
| 1 原始需求 | `brief.md` | R1 静态五视图 + 口径 + 读数/数据表 → R2 连续过渡/打断/播放/键盘/选中/深链/减少动态 → R3 导出/复制/手机/无障碍/严格 CSP；§4 可自动核对的契约（口径、分位/离群、KDE、五视图几何、DOM、动效、URL、导出、文案、响应式、不做清单） | 做题者 |
| 2 输入素材 | `input/` | `data/`：`firings.csv`（96 行 × 9 原始字段）、`kilns.json`（8 窑：窑名/简称/窑型/窑主/题材/始烧）、`meta.json`、数据字典与全部口径；`design/`：`tokens.json`、`design-notes.md`、1440×960 / 390×844 目标参考图、`make_design.py`；`generate.py` 确定性生成器 | 做题者 |
| 3 参考成品 | `reference/` | 离线可运行：`index.html` + `styles.css` + `data.js` + `engine.js`（纯函数口径/几何/文案/CSV）+ `app.js`（96 标记、8 飘带、rAF 过渡、播放、键盘、tooltip、导出、响应式）；**零构建、零网络、零第三方库**，`file://` 直开 | 验收方 |
| 4 验收 rubric | `rubric.md` | 37 项「是 / 否」判定（V8 视觉动效 / F11 功能交互 / Q11 定量结果 / S7 来源合规与可复现）+ 每条反例 + 5 条验收原文对照 + 需求→用例映射 + P0 达标线 + 12 条边界样例 | 验收方 |

支撑材料：`tests/test_story.py`（42 项：11 项题包/数据/文档 + 31 项离线 Playwright）、`tests/oracle.py`（只读原始数据的独立复算）、`tests/conftest.py`（离线夹具 + 虚拟时钟）、`tests/capture_evidence.py`、`tests/dump_oracle.py`、`tests/manifest.py`、`tests/cross_check.py`、`identify.py`、`evidence/`、`SOURCES.md`、`LICENSE`。

## 二、启动参考成品（干净环境）

解压后直接用近期桌面版 Chromium 打开 `reference/index.html`，**零构建、零网络请求、无需安装依赖**。若浏览器对 `file://` 有额外限制，可在包根执行：

```bash
python -m http.server 8046 --bind 127.0.0.1
# 浏览器访问 http://127.0.0.1:8046/reference/ ；关闭服务按 Ctrl+C
```

**最小启动验收（不需要 Python / Playwright，只用浏览器）**

1. `git clone https://github.com/laisy25/clawhunt-12275-qinglan-kiln-chronicle.git && cd clawhunt-12275-qinglan-kiln-chronicle`，或用浏览器打开 `reference/index.html`（断网亦可）；地址栏应为 `file://.../reference/index.html`。
2. 首屏（1440×960）应显示：品牌「陶烟录 · KILN CHRONICLE」、大标题「一窑青花」、朱砂「丙午」印；六 KPI——成品总数 **24,500 件**、加权成品率 **88.1%**、窑变精品 **1,023 件**、单件柴耗 **12.8 kg**、最高火温 **1338℃**、窑魁 **松烟窑**；图表为「窑膛 · 一月（第 1 窑）」：2×4 窑口格内 12 个圆角格（面积 ∝ 装烧件数），格标题为 `青岚窑 · 3,709 件` … `陶然窑 · 3,442 件`，当前月 8 格墨线描边；下方 12 个月份按钮 + 8 窑图例；右侧/下方「窑口档案」默认显示松烟窑（窑榜第 1、3,480 件、92.3%）、「本月看点」为「一月窑膛：松烟窑 装烧最多（326 件），赤石窑 最少（274 件）；当月装烧 2,359 件，成品 2,080 件，加权成品率 88.2%。」。
3. 打开开发者工具 Network 面板刷新：应只有本地 5 个文件（index.html / styles.css / data.js / engine.js / app.js），无任何外部请求、无报错。
4. 可选交互（预期与 `rubric.md` 一致）：
   - 依次点「窑火 / 窑期 / 窑温 / 成色」：9 条生产带与 96 枚竖签（合计 2,080 … 2,105）、8 行期条、8 条核密度山脊、8 组箱线；再点「九月」→ 窑火色带移到 9 月、月合计 2,105；成色视图可见 `赤石窑` 的 68.5% 与 `松烟窑` 的 98.1% 两枚墨圈离群点；
   - 点图例「赤石窑」→ 其余 84 枚压到 0.18、窑火飘带 0.62/0.10；点标记或图例 `Esc` 取消；点「赤石窑」的 7 月格 → 选中该窑并把窑次定位到七月；
   - 点「导出当前视图 SVG」→ `qinglan-kiln-2026-<view>-m<month>.svg`（1200×840，可独立打开）；点「导出数据 CSV」→ 96 行 × 14 列（BOM + CRLF + 全引号）；点「复制链接」→ 写入含 hash 的 URL；
   - 缩到 390 宽（或手机打开）→ 单栏、KPI 2 列、图表紧凑（348×400）、月按钮 6×2、数据表在卡片内横滚、无整页横滚。
5. 键盘：点非交互区后 `1–5` 切视图、`←/→` 切窑次、`Space`/`P` 播放、`Esc` 取消窑口；tab 聚焦后 `←/→/Home/End` 在 5 视图与 12 窑次间移动。

## 三、参考成品怎么用

- **五视图（`data-view`）**：
  - `kiln` 窑膛：2×4 窑口格；格内 12 窑次按装烧件数做平方化树图（平方化：短边成行、最差长宽比不劣化才扩行；单元内缩 1.5）；面积 ∝ 装烧件数；面板合计 3,709/3,772/3,582/3,381/3,146/3,570/3,220/3,442。
  - `smoke` 窑火：12 个月 × 8 窑；带厚 ∝ 当月成品件数（`unit = 0.84×绘图高 ÷ 2,105`）；带序 K1→K8 自下而上、逐月中线居中；竖签高 = 带厚，当前月加宽 6→9；8 条飘带由 12 点上下沿做 Catmull-Rom 三次平滑；桌面显示月合计（2,080 … 2,105）。
  - `cycle` 窑期：每行一窑；`xDay(d)=x0+(d−1)/365·(x1−x0)`；期条 `x=xDay(开窑日)`、`w=xDay(开窑日+烧成天数)−x`；13 条月界线；当前月色带 = 整月；K1 一月 x=1/9。
  - `heat` 窑温：每行一窑；山脊 = 12 个最高火温的高斯核密度（带宽 5℃、逐窑峰值归一到 0.68×行高、每 2px 采样）；圆点 `x=xT(火温)`、`cy=基线`；右上注记「最高 1338℃：青岚窑 九月 · 竹坞窑 五月 并列」；每窑 12 个火温互异且间隔 ≥2，圆点不重叠。
  - `grade` 成色：每行一窑；箱体 Q1–Q3（R type-7 分位）、中位竖线、1.5×IQR 须线（端 = 围栏内最极端观测）；圆点 `x=xY(成品率)` 落在基线下方条带；离群 `k5-m7` 68.5 与 `k2-m11` 98.1 墨圈 1.3px，当前月描边优先 2.0px。
- **连续变形**：96 枚标记是同一批 `<path>`；切换视图（600ms）/窑次（420ms）/窑口（260ms）时，`x/y/w/h/r/opacity` 从当前帧插值到目标，`easeOutCubic`；静态层、色带、飘带透明度同步插值；飘带 `d` 每帧由当前标记重建；**打断时从当前插值帧继续**；`body[data-anim-t]` 暴露缓动进度；收束后无残留 rAF。
- **播放**：`▶ 播放`/`⏸ 暂停`；1×/2×/0.5× = 1400/700/2800ms/月；12→1 循环；手动改窑次/切视图重置节拍；暂停即停；减少动态时固定 1200ms/月。
- **选中与提示**：悬停任一标记显示 tooltip（窑名/月/窑次/开窑日/烧成天数/成品率/成品/装烧/最高火温/松柴/单件柴耗/精品/精品率）；点击标记 = 选窑 + 定位窑次，再点同一标记 = 取消窑口保留窑次；图例可选中/取消；`Esc` 取消；非选中窑 0.18、飘带 0.62/0.10。
- **深链**：`#view=<v>&month=<1-12>[&kiln=<k1..k8>]`；`replaceState` 不堆历史；`hashchange` 生效；非法值逐项回退（`kiln`/`1`/空）并写回规范 hash。
- **导出**：SVG 1200×840 自包含海报（瓷白底、钴蓝顶条、朱砂年印、1200×620 图表区、8 窑图例、来源与 MIT 行；仅 `svg/title/desc/rect/g/text/line/path/circle`，无脚本/图片/外链/`href`/`url(`）；CSV 97 行 × 14 列（UTF-8 BOM + CRLF + 全引号，与状态无关）；文件名固定。
- **数据表**：默认折叠；展开 13 列 × 96 行（K1→K8 × 窑次 1→12）；离群 `是` 2 行；手机仅卡片内横滚。
- **响应式**：`<700` 紧凑（高 400）；`≤1180` KPI 3 列；`≤960` 下半区单栏；`≤720` 手机单栏 + KPI 2 列 + 月按钮 6×2；尺寸变化瞬时重排、保留状态/hash。

## 四、自动检查

网页本身不需要 Python。可选验收环境：Python 3.14、pytest 9.2.0、Playwright 1.62.0（含 Chromium）、Pillow（设计稿/证件图尺寸）。首次安装需要联网或离线缓存；测试在 `offline=True` 上下文中运行，不访问网络。以包根为工作目录：

```bash
python -m pip install pytest==9.2.0 playwright==1.62.0 pillow
python -m playwright install chromium
python -m pytest -q
```

`tests/test_story.py` 共 42 项：

- **题包 / 数据 / 文档层（11 项，不启动浏览器）**：四部分齐全；`generate.py --check` 可复现且 `data.js` 只含原始字段；数据网格/日期/范围/两处离群；oracle 的 R type-7 分位、1.5×IQR 离群、窑榜并列跳号、最高温并列；KPI/月度/窑级/箱线/边界读数；rubric 四族 37 条是/否 + 反例 + 用例引用真实存在；来源/授权/虚构声明/无外链/严格 CSP；设计 token 与 CSS/引擎/测试三方一致 + `make_design.py --check`；三列指纹与跨包 0 相同；证据链与 `manifest.py --check`；README 启动/复跑/五条验收映射/环境与限制。
- **参考成品层（31 项，离线 Playwright）**：离线零请求启动；默认态与 KPI；窑膛树图几何与 8 面板；窑火带厚/带序/中线/飘带/月合计；窑期时间轴/色带/日序；窑温 KDE 山脊采样/峰位/注记/圆点；成色箱线/须线/离群/优先级；换月与看点；窑口选中（图例/点击标记/档案/Esc/取消）；tooltip 内容与隐藏；tab 与窑次键盘；全局键；播放 1×/2×/0.5×/循环/暂停/重置；600ms 过渡中帧与缓动；打断/快速切换/无残留；减少动态；深链/非法回退/历史；复制链接成功与失败降级；五视图 + 选中态 SVG 导出（含独立打开渲染）；CSV 逐字节；数据表逐格；60 条看点；8 窑档案；选中窑+当前月五视图高亮；390×844 手机布局与触控；1440×960 首屏；无障碍与焦点可见；尺寸重排；20 组两两切换；换月 420ms 中帧；选窑 260ms 中帧。
- 参考输出见 `evidence/tests.txt`（`42 passed`；含本地与 fresh clone 记录）。

**42 项测试 ↔ 5 条验收对照（验收方速查）**（37 条 rubric 条目 → 5 条验收编号的显式映射见 `rubric.md` §三；brief 章节 → 用例见 `rubric.md` §四）

| 验收原文 | 对应用例（`tests/test_story.py`） |
| --- | --- |
| 1 四部分齐全、一个目录/仓库 | `test_four_parts_present`、`test_readme_acceptance_and_commands`、`test_evidence_bundle` |
| 2 干净环境可运行、逐条对应需求 | 31 项离线 Playwright 全部（启动/默认态/五视图几何/换月/选中/提示/键盘/播放/过渡与打断/减少动态/深链/复制/导出/数据表/看点/档案/手机/桌面/无障碍/尺寸/两两切换/换月中帧/选窑中帧）；代表：`test_offline_boot_no_network`、`test_default_state_and_kpis`、`test_transition_continuity_and_timing`、`test_transition_all_pairs`、`test_export_svg_all_views_and_kiln` |
| 3 rubric 视觉/功能/定量各有是/否条件 | `test_rubric_has_yes_no_items_in_three_families_and_test_mapping`、`test_oracle_boundaries_ties_and_outliers`、`test_export_csv_exact` |
| 4 素材来源与授权（覆盖训练并允许改写） | `test_sources_license_and_compliance`、`test_design_assets_and_tokens`、`test_offline_boot_no_network` |
| 5 属指定场景与题型、不与其他单重复 | `test_identify_and_dedup`、`test_data_reproducible_from_generator`、`test_four_parts_present` |

**一步判定（验收方，复制即用）**

```bash
git clone https://github.com/laisy25/clawhunt-12275-qinglan-kiln-chronicle.git && cd clawhunt-12275-qinglan-kiln-chronicle
python -m pip install pytest==9.2.0 playwright==1.62.0 pillow
python -m playwright install chromium
python input/generate.py --check && python input/design/make_design.py --check && python -m pytest -q && python tests/manifest.py --check
# 预期末四行：
# OK: input/data/* 与 reference/data.js 均与生成器一致（4 个文件）
# [ok] 设计稿与参考成品默认视图逐字节一致（2 个文件）
# 42 passed in ...s
# [ok] MANIFEST.sha256 与磁盘一致（NN 个文件）
```

只做浏览器验收（不装 Python 包）：clone 后直接打开 `reference/index.html`，按 §二「最小启动验收」5 步核对读数与 Network；或 `python -m http.server 8046 --bind 127.0.0.1` 后访问 `http://127.0.0.1:8046/reference/`。

**验证环境与「干净环境」定义**：Windows 11 x64（无容器）、Python 3.14.0、pytest 9.2.0、Playwright 1.62.0（自带 Chromium 151 headless）、Pillow 12.1.1、`offline=True` 断网上下文、全新 clone/解压目录、无额外环境变量与本地缓存。`evidence/tests.txt` 记录本地实跑（42 passed）与 fresh clone 实跑（42 passed）；`evidence/fresh-clone.txt` 为 fresh clone 原始输出。

**测试实现与复核命令**：动画/播放/打断/中帧断言用 Playwright Clock（`install → pause_at → run_for`）推进虚拟时钟，读取 `body[data-anim-t]` 校验 easeOutCubic 进度；标记/飘带/静态层为几何与属性断言；数据表/无障碍为 DOM 断言。复核命令：`python input/generate.py --check`（数据逐字节）、`python input/design/make_design.py --check`（设计稿逐字节）、`python tests/dump_oracle.py`（重建 oracle）、`python tests/capture_evidence.py`（重建截图/导出/渲染图/identify）、`python tests/manifest.py --check`（清单）。

**跨环境说明（为什么未跑 Linux/macOS/Firefox/WebKit）**：本机为 Windows 11 + Chromium 151，无 Linux/macOS 与 Firefox/WebKit 运行环境；任务要求本机等价实跑、不要求 Docker/CI，因此如实声明未跑而不伪造记录。参考成品为纯静态 HTML/CSS/JS（无平台相关代码）；验收方在 Linux/macOS 复跑只需执行上方「一步判定」命令（Linux 用 `python3`/`pip` 对应解释器），预期同样 `42 passed`；Firefox/WebKit 未纳入自动断言（`tests/` 只驱动 Chromium）。

**跨环境最小冒烟（Linux/macOS 或 Firefox/WebKit，验收方可选手动）**：`git clone` 后无需 Node/构建/安装依赖，直接以对应浏览器打开 `reference/index.html`（或 `python3 -m http.server 8046 --bind 127.0.0.1` 后访问 `http://127.0.0.1:8046/reference/`），按 §二「最小启动验收」5 步核对六 KPI、五视图切换/选中/导出与 Network 面板（只应有 5 个本地文件、零外部请求、零控制台报错）；像素级差异以 `tokens.json`、`design-notes.md` 与结构断言为准。自动断言仍只针对 Chromium（如实声明，不伪造其他环境运行记录）。

**交付与工期**：仓库已就绪，中标即可验收；正式交付后 24h 内交最终包，2 天内完成 1 轮修订。修改边界：验收后 1 轮内、属本 brief 范围的缺陷免费返工；新增轮次、换主题/数据、加导出格式或后端按 0.15 人日/项（$5.70 净价）另计；已交付不二次收费。

## 五、独立复算与重建

```bash
python input/generate.py --check              # 数据与生成器逐字节一致（4 个文件）
python tests/dump_oracle.py                   # 重建 evidence/oracle.txt（口径/箱线/月度/60 看点/几何/CSV）
python input/design/make_design.py --check    # 设计稿与参考成品默认状态逐字节一致（2 个文件）
python tests/capture_evidence.py              # 重建截图、导出样例、渲染图、identify.txt（需 Playwright）
python tests/cross_check.py --out evidence/cross-check.txt   # 与同批题包逐文件比对
python tests/manifest.py                      # 重建 evidence/MANIFEST.sha256
```

- `input/generate.py` 用固定常量表生成 `input/data/*` 与 `reference/data.js`（无随机、无时间依赖）；`--check` 逐字节校验。
- `tests/oracle.py` 只读 `input/data/` 独立复算（不引用 `reference/` 代码）；`tests/dump_oracle.py` 输出逐窑箱线、逐月汇总、5×12 看点、几何抽检与 CSV 抽检。
- `input/design/make_design.py` 从参考成品默认状态重建两张设计稿；`--check` 逐字节比对。
- `tests/capture_evidence.py` 截取桌面五视图 + 选中态、手机两视图整页、五份 SVG 导出 + 选中态导出、CSV 样例、导出海报独立渲染图与 `identify.txt`。

## 六、证据清单（`evidence/`）

| 文件 | 内容 |
| --- | --- |
| `tests.txt` | 本地与 fresh clone 的 `python -m pytest -q` 原始输出（UTF-8 / LF；`42 passed`） |
| `fresh-clone.txt` | 全新 clone 复核的原始输出（含 `generate --check`、`make_design --check`、`42 passed`、`manifest --check`） |
| `oracle.txt` | 独立复算：KPI、窑榜、箱线与离群、逐月汇总、60 条看点、几何抽检、CSV/数据表抽检、边界行 |
| `desktop-kiln.png`、`desktop-smoke.png`、`desktop-cycle.png`、`desktop-heat.png`、`desktop-grade.png` | 1440×960 五视图默认态截图 |
| `desktop-grade-k5-m7.png` | 1440×960 选中态（成色 · 七月 · 赤石窑） |
| `mobile-kiln-full.png`、`mobile-heat-full.png` | 390×844（DPR2）窑膛/窑温整页截图 |
| `export-kiln-m9.svg`、`export-smoke-m9.svg`、`export-cycle-m9.svg`、`export-heat-m9.svg`、`export-grade-m9.svg` | 五视图 1200×840 自包含 SVG 海报（九月） |
| `export-smoke-m7-k5.svg` | 选中态导出（窑火 · 七月 · 赤石窑；透明度/飘带/描边随状态） |
| `export-heat-render.png` | 导出的窑温 SVG 在浏览器中独立渲染的 1200×840 截图 |
| `export-sample.csv` | 96 行 × 14 列 CSV 样例（BOM + CRLF + 全字段引号） |
| `identify.txt` | brief / data / key 三列 SHA-256 |
| `cross-check.txt` | 与全部同批题包逐文件 SHA-256 比对（当前 0 个相同） |
| `summary.md` | 交付摘要：环境、结果、关键读数、边界、限制 |
| `repro.txt` | `generate.py --check`、`make_design.py --check`、`manifest.py --check` 实跑输出 |
| `MANIFEST.sha256` | 包内文件逐项 SHA-256（`python tests/manifest.py --check` 校验） |

## 七、指纹与去重

```bash
python identify.py                              # brief / data / key 三列 SHA-256
python identify.py ../另一个同结构题包          # 若三列有相同，打印「匹配」并退出 1
python tests/cross_check.py --out evidence/cross-check.txt   # 对 ../clawhunt-* 逐文件比对
```

- `identify.py`：`brief = SHA-256(brief.md)`；`data = SHA-256(kilns.json || meta.json || firings.csv)`；`key = SHA-256(brief_hex + data_hex)`；任一相同即判重复。
- `tests/cross_check.py`：相对路径 + SHA-256 同时相同才计入；`evidence/cross-check.txt` 逐包列出文件数与相同数，结论 **0 个逐字节相同**（同批全部题包，见该文件首行）；与 `#12277`、`#12278` 的三列指纹均不同。
- 场景、数据、视图、视觉与难度来源的差异见 `SOURCES.md` §3.2 五维差异表：主题（柴烧青花 vs 票房 vs 潮汐）、数据（96 窑次 vs 56 影片日 vs 72 站月）、视图（树图/流带/时间轴/山脊/箱线 vs 横条/折线/堆叠/气泡/名次或极坐标年轮/潮历等）、难点（R type-7 分位与 1.5×IQR 离群、平方化树图、高斯核密度山脊、带宽堆叠）与视觉（青花瓷白+钴蓝+朱砂）。
- 文字改写、换行变化与语义近似需由验收方结合题面与机制人工判断；请只与有权查看的原件比较。

## 八、来源、授权与验证范围

- 见 `SOURCES.md` 与 `LICENSE`：全部窑口、窑主、数据、文案、设计稿、代码与测试为虚构/原创，AI 辅助制作；正式交付后以 MIT 授权，**明确覆盖 AI 模型训练、评测与改写加工**；预览与投标阶段不生效。
- 已验证：Windows 11 + Python 3.14.0 + pytest 9.2.0 + Playwright 1.62.0 + Chromium 151（离线上下文、1440×960 与 390×844、虚拟时钟动画断言、SVG/CSV 导出、键盘与无障碍），`42 passed`；fresh clone 通过。
- 未验证（如实声明）：Linux / macOS 实跑、Firefox / WebKit、真机、Docker / 云端 CI（本机无容器环境）；屏幕阅读器仅按 ARIA 规范与 DOM 断言验证，未做 NVDA/VoiceOver 实测；视觉气质（V1/V2）需人工对照 `input/design/` 与 `evidence/desktop-*.png`。

## 九、已知限制

- 参考成品用系统字体栈（`Noto Serif SC`/宋体/`SimSun`、`Noto Sans SC`/微软雅黑/苹方、`Bahnschrift`/`DIN Alternate` 等）；不同系统字体回退可能带来像素级差异，视觉判定以 `tokens.json`、`design-notes.md` 与结构断言为准。
- 导出 SVG 使用系统字体栈，跨系统打开时字形可能略有差异；布局、几何、数据与文案不变。
- 数据为虚构合成，仅用于出题与评测；不得当作真实窑口、非遗或经营数据引用。
- 题目范围为单页离线数据故事，不含后端、数据库、账号、登录、多用户、采集、地图、多语言、暗色主题或第三方图表库（见 `brief.md` §4.13）。
