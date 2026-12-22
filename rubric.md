# 验收 rubric · 一窑青花 · 2026 青岚八窑柴烧档案（Visual Coding SVG 与动画 · 图表切换过渡 · 专家）

> 适用对象：做题者交付的「一窑青花」单页作品，以及本包 `reference/` 参考成品。
> 判定方式：每条只判「是 / 否」；「是」= 条件全部满足且可复现；「否」= 任一条件不满足。
> 证据来源：`tests/test_story.py`（42 项离线 Playwright + 独立 oracle，`python -m pytest -q`）、`evidence/`（实跑输出、截图、导出样例、oracle）、人工对照 `input/design/`。
> 标 **P0** 的条目为硬门槛：任一 P0 为「否」即整体不通过（见 §五 达标线）。

## 一、判定材料

| 材料 | 位置 | 用途 |
| --- | --- | --- |
| 题面与契约 | `brief.md`（R1–R3 + §4） | 需求逐条对应；口径、几何、动效、导出、深链、响应式契约 |
| 输入素材 | `input/data/`、`input/design/` | 96 行原始数据、8 窑信息、视觉 token、设计说明与目标参考图 |
| 参考成品 | `reference/index.html` + `styles.css` + `data.js` + `engine.js` + `app.js` | 达标样例；断网 `file://` 直开 |
| 自动验收 | `tests/test_story.py`、`tests/oracle.py`、`tests/conftest.py` | 42 项：数据/口径/几何/动效/导出/响应式/无障碍 |
| 证据 | `evidence/tests.txt`、`oracle.txt`、`desktop-*.png`、`mobile-*.png`、`export-*.svg`、`export-sample.csv`、`export-heat-render.png`、`identify.txt`、`cross-check.txt`、`summary.md`、`MANIFEST.sha256` | 实跑与可复核落点 |

## 二、判定表

### 视觉与动效（V，8 条）

| 编号 | 判定条件（可观察、可复现） | 判定 | 主要验证（用例/人工） | 反例（判「否」的情形） |
| --- | --- | --- | --- | --- |
| V1 | **P0** 1440×960 首屏完整呈现：钴蓝卷首（品牌/标题/副题/朱砂「丙午」印）、六 KPI 一行、图表卡（5 tab + 播放/速度 + eyebrow/标题/副题/提示 + SVG 470 高 + 12 窑次 + 8 图例）完整在首屏内（图表卡 bottom ≤ 960、图例在卡内）；无整页横向溢出；瓷白+钴蓝+朱砂视觉与 `tokens.json`/`design-desktop.png` 一致 | 是 / 否 | `test_desktop_viewport_layout`、`test_default_state_and_kpis`、人工对照 `evidence/desktop-kiln.png` | 图例/月份被挤出首屏、KPI 换行或截断、tab 与播放重叠、主色偏离 token、整页横向滚动 |
| V2 | **P0** 五视图编码可辨且同窑同色：窑膛 = 2×4 窑口格内平方化树图（面积 ∝ 装烧件数）；窑火 = 8 条流带 + 竖签（带序 K1→K8 自下而上、中线居中）；窑期 = 8 行时间轴期条（条长 ∝ 烧成天数）；窑温 = 山脊 + 圆点（基线）；成色 = 箱线 + 条带圆点；图例/树图/飘带/期条/山脊/箱体/圆点八窑同色；每视图轴刻度/说明/注记齐全 | 是 / 否 | `test_treemap_geometry_and_panels`、`test_smoke_geometry_and_ribbons`、`test_cycle_geometry_and_band`、`test_heat_ridgeline_kde_and_marks`、`test_grade_boxes_outliers_and_marks` | 五视图只是同一张图换标题、同窑换色、缺轴/刻度/注记、窑火带序错乱、成色无箱线 |
| V3 | **P0** 视图切换 600ms 连续变形：中帧几何 = 起点与终点按 easeOutCubic 进度的线性插值（非整层淡入淡出）；150ms 进度约 0.58（反推耗时 150±30ms）；520ms 仍在动、620ms 收束；`data-animating`/`data-anim-t` 正确；`opacity` 随窑口选中参与插值 | 是 / 否 | `test_transition_continuity_and_timing` | 硬切、整层淡入、中帧直接跳到终点、时长明显不符、ease 方向错误 |
| V4 | **P0** 打断与快速切换：过渡中切新目标时从**当前插值帧**继续（不跳回起点）；连续 4 次切换后最终态 = 最后目标；收束后无残留 rAF（再等 1.2s 几何不变）；96 标记不重复；20 组两两视图切换最终态均正确 | 是 / 否 | `test_transition_interruption_and_rapid_switch`、`test_transition_all_pairs` | 打断后回起点/终点、残留动画抖动、标记叠加、最终视图不是最后点击 |
| V5 | **P0** 窑次切换（420ms）：窑火色带平移、8 枚当前窑次竖签加宽（6→9）并描边；窑期色带 = 整月跨度；窑温/成色当前月圆点放大（5.3/5.1）并描边；窑膛当前月 8 格描边；中帧从当前帧插值、440ms 收束；标题/看点/hash 同步 | 是 / 否 | `test_month_switch_marks_and_insight`、`test_month_transition_midframe` | 换月瞬移、色带与月刻度错位、当前月不强调、换月丢选中窑口 |
| V6 | **P0** 选中窑口（260ms）：非选中窑 opacity 1→0.18、飘带 0.38→0.10（选中 0.62）、档案卡切到所选窑、图例 `aria-pressed`；再点/`Esc` 取消；成色里离群墨圈 1.3px、与当前月重叠时以 2.0px 为准；其他视图不出现离群圈；当前月 8 枚恒描边 | 是 / 否 | `test_kiln_selection_legend_mark_and_profile`、`test_selected_kiln_and_month_highlight_all_views`、`test_kiln_transition_midframe` | 选中后无高亮/飘带不变、离群圈串视图、当前月与离群描边优先级错、取消不恢复 |
| V7 | **P0** 手机 390×844：无整页横向溢出；图表紧凑布局（宽 = 容器宽 348、高 400、`compact`）；5 tab 一行均宽 ≥40、高 ≥30；12 窑次 6×2 且宽 ≥40、高 ≥32；图例高 ≥28；KPI 2 列；数据表只在卡片内横滚；标记不越出 SVG | 是 / 否 | `test_mobile_layout_and_touch`、人工对照 `evidence/mobile-kiln-full.png` | 页面横向滚动、tab/窑次挤出屏幕、字号/触控过小、表格撑破页面、标记越界 |
| V8 | 减少动态与焦点可见：`prefers-reduced-motion: reduce` 下切换瞬时（0ms、无补间，`data-anim-t=1`），播放固定 1200ms/月且无过渡；`:focus-visible` 为 2px 朱砂描边（`rgb(178,58,43)`）；Tab 顺序 = 跳过链接 → 当前 tab；无正 tabindex | 是 / 否 | `test_reduced_motion_instant`、`test_accessibility_contract` | 减少动态下仍有补间、播放失效、移除 outline、Tab 无法到达控件、焦点不可见 |

### 功能与交互（F，11 条）

| 编号 | 判定条件（可观察、可复现） | 判定 | 主要验证（用例/人工） | 反例（判「否」的情形） |
| --- | --- | --- | --- | --- |
| F1 | **P0** 视图切换：5 tab 点击与 tablist `←/→/↑/↓/Home/End` 生效，焦点随选中移动、roving tabindex；`data-view`、标题、看点、提示、hash 同步；20 组两两切换均到达目标布局 | 是 / 否 | `test_keyboard_tabs_and_months`、`test_transition_all_pairs` | 键盘切不动、焦点留在旧 tab、hash/标题不同步 |
| F2 | **P0** 窑次切换：12 按钮点击与 radiogroup `←/→/Home/End`（含回绕：12→右→1、1→左→12）生效；`aria-checked`、`tabindex` 同步；标题显示「（第 n 窑）」；深链写入 month | 是 / 否 | `test_keyboard_tabs_and_months`、`test_month_switch_marks_and_insight` | 方向键不回绕、aria-checked 不更新、按钮与图表不一致 |
| F3 | **P0** 播放：1×/2×/0.5× 分别每 1400/700/2800ms 推进一窑次；12 月→1 月循环；暂停即停；播放中手动改窑次重置节拍；切视图后仍按节拍推进；按钮文本、`aria-pressed`、`body[data-playing]` 同步 | 是 / 否 | `test_play_pause_speed_and_loop` | 速度无效、不循环、暂停后仍推进、手动改月被旧计时抢跑 |
| F4 | 悬停提示：tooltip 含窑名、月/窑次、开窑日、烧成天数、成品率、成品/装烧、最高火温、松柴、单件柴耗、窑变精品与精品率；移出隐藏；不越出图表容器；0 精品与离群行数字正确 | 是 / 否 | `test_tooltip_content_and_hide` | 提示缺字段/数字错、移出后不消失、提示框越出卡片、错位 |
| F5 | **P0** 选中：点击标记选中该窑并把窑次定位到该月；再点同一标记取消窑口保留窑次；图例选中/取消；`Esc` 取消；档案卡切换正确（8 窑逐一）；`selected`/`opacity`/`aria-pressed` 同步 | 是 / 否 | `test_kiln_selection_legend_mark_and_profile`、`test_global_keys_views_months_play_esc` | 点击不定位窑次、选中后图例/档案不一致、Esc 无效、取消后残留 0.18 |
| F6 | **P0** 深链：加载恢复 view/month/kiln；操作后 `replaceState` 写规范 hash 且历史条数不增；`hashchange` 生效；非法 view/month/kiln 逐项回退（kiln/1/空）并写回规范 hash；部分合法项保留 | 是 / 否 | `test_hash_deeplink_and_history` | 刷新丢状态、pushState 堆历史、非法 hash 白屏或卡死、回退后 hash 仍非法 |
| F7 | **P0** 复制链接：写入当前完整 URL（含 hash）；成功时状态行「链接已复制：…」+ toast；剪贴板拒绝且 `execCommand` 失败时状态行「复制失败，请手动复制地址栏链接」+ toast；不产生未处理 Promise 拒绝 | 是 / 否 | `test_copy_link_and_fallback` | 复制内容不含 hash/不是当前 URL、失败时静默无提示、控制台报错 |
| F8 | **P0** 导出 SVG：当前视图/窑次/窑口 → 1200×840 自包含海报；文件名 `qinglan-kiln-2026-<view>-m<month>.svg`；无 script/图片/外链/foreignObject/href/url(；96 标记几何与 `oracle.layout(W=1200,H=620)` 一致；当前月 8 枚描边、成色离群另圈、选中窑 0.18；窑火飘带 8 条、窑温山脊 8 条、成色箱线 8 组；可独立打开渲染 | 是 / 否 | `test_export_svg_all_views_and_kiln` | 导出空文件/含外链或脚本、几何与当前视图不符、隐藏或重复标记、文件名错、打不开 |
| F9 | **P0** 导出 CSV：UTF-8 BOM + CRLF + 全字段引号；97 行（表头+96）× 14 列；逐格等于 oracle；`是` 恰 2 行（k5-m7、k2-m11）；与当前视图/窑次/窑口无关（切换后导出逐字节相同） | 是 / 否 | `test_export_csv_exact` | 缺 BOM、裸 LF、未全引号、列数/行序错、离群列全否、随视图变化 |
| F10 | **P0** 数据表：默认折叠；展开/收起与 `aria-expanded`、按钮文本同步；13 列 × 96 行；行序 K1→K8 × 窑次 1→12；逐格等于 oracle（`第 N 窑`、千分位、1 位小数、离群是/否）；不造成整页横滚 | 是 / 否 | `test_data_table_matches_oracle` | 行数/列数错、行序错、数字未格式化、离群列错、展开撑破页面 |
| F11 | **P0** 尺寸变化 1440→900→390→1440：瞬时重排（无过渡）；保持 view/month/kiln 与 hash；96 标记不重复；紧凑/桌面几何与 oracle 一致；控件仍在视口内；静态层按尺寸重建 | 是 / 否 | `test_resize_relayout` | 重排后状态丢失、动画重播、标记重复、布局与视口不符、横向溢出 |

### 定量结果（Q，11 条）

| 编号 | 判定条件（可观察、可复现） | 判定 | 主要验证（用例/人工） | 反例（判「否」的情形） |
| --- | --- | --- | --- | --- |
| Q1 | **P0** 派生逐行正确：成品率 = round1(good÷loaded×100)；精品率（special=0→0.0）；单件柴耗 = round1(firewood÷good)；96 行与 oracle 逐格一致（如 k1-m1 90.0/1.9/12.0；k5-m7 68.5/7.9/21.1；k2-m11 98.1/7.1/13.5） | 是 / 否 | `test_oracle_formats_and_kpis`、`test_data_integrity_and_dates`、`test_export_csv_exact` | 用整数除法截断、把 0 精品显示为空/NaN、单行错算、用逐行平均替代加权 |
| Q2 | **P0** 加权聚合：Σgood 24,500、Σloaded 27,822、Σspecial 1,023、Σfirewood 313,146；加权成品率 88.1%、加权精品率 4.2%、加权单件柴耗 12.8 kg；与简单平均明显不同（>0.05 个百分点） | 是 / 否 | `test_oracle_formats_and_kpis`、`test_default_state_and_kpis` | 用 96 行成品率简单平均、分母/分子错配、KPI 与档案数字不一致 |
| Q3 | **P0** 箱线：R type-7 分位（n=12 → h=2.75/5.5/8.25）、IQR、1.5×IQR 围栏、须线端 = 围栏内最极端观测；青岚窑 Q1 89.9750 / 中位 90.6000 / Q3 91.5250 / 须线 88.3–92.0；赤石窑 Q1 82.00 / 中位 83.15 / Q3 83.75 / 须线 81.0–84.6；箱体/中位线/须线像素与 oracle 一致 | 是 / 否 | `test_oracle_boundaries_ties_and_outliers`、`test_grade_boxes_outliers_and_marks` | 用 ≤ 取分位、用 min/max 当须线、箱体宽度错、中位线不在中位数、围栏系数非 1.5 |
| Q4 | **P0** 离群：恰 2 处——赤石窑 68.5（k5-m7，< 79.375）、松烟窑 98.1（k2-m11，> 94.175）；其余 94 行不越界；成色视图离群墨圈、CSV/表「是」、档案卡「离群 1 次」同步；月度看点仅在 7 月/11 月报离群 | 是 / 否 | `test_oracle_boundaries_ties_and_outliers`、`test_grade_boxes_outliers_and_marks`、`test_insights_match_oracle_all_views` | 漏判/多判离群、离群圈串到其他视图、CSV 与页面不一致、范围写成 2×IQR |
| Q5 | **P0** 窑榜与并列：按窑成品合计降序；松烟窑 3,480（1）、青岚窑 3,360（2）、听泉窑 3,180 与竹坞窑 3,180（并列 3）、陶然窑 3,020（5）、半山窑 2,940（6）、鹿鸣窑 2,760（7）、赤石窑 2,580（8）；并列同名次、后续跳号；最高火温 1338℃ 为 k1-m9 与 k6-m5 并列；最低 1262℃ 为 k7-m1 | 是 / 否 | `test_oracle_boundaries_ties_and_outliers`、`test_kiln_profile_all_kilns` | 并列后不跳号、把 K3/K6 排成 3/4、最高温只列一处、窑榜顺序与档案不符 |
| Q6 | **P0** 窑膛树图：2×4 窑口格固定（青岚/松烟/听泉/半山 上排，赤石/竹坞/鹿鸣/陶然 下排）；格内 12 窑次按窑次顺序、面积 ∝ 装烧件数做平方化树图（短边成行、最差长宽比不劣化才扩行）；96 格互不重叠、落在各自面板内；面板合计 3,709/3,772/3,582/3,381/3,146/3,570/3,220/3,442 | 是 / 否 | `test_treemap_geometry_and_panels` | 用固定网格代替面积编码、按成品/柴耗画、跨面板溢出、合计与数据不符、顺序错 |
| Q7 | **P0** 窑火堆叠：带序 K1 在下→K8 在上；带厚 ∝ 成品件数（逐月，合计 = 0.84×绘图高）；逐月以中线居中（`cy = midY + (cum − th/2 − 月总厚/2)` 的等价写法）；竖签高 = 带厚、中心 = 带中心；月合计 2,080…2,105；当前月 8 枚加宽；8 条飘带 12 点、首点在 1 月带顶、bbox 覆盖该窑全部带 | 是 / 否 | `test_smoke_geometry_and_ribbons`、`test_month_transition_midframe` | 带厚不随成品变化、带序错、未居中、竖签不落在带上、飘带漏窑/错月、月合计错 |
| Q8 | **P0** 窑期时间轴：`xDay(d)=x0+(d−1)/365·(x1−x0)`；每行一窑；开窑日来自 `start_date` 且落在当月；条长 = `xDay(start+fire_days)−xDay(start)`；12 个月界线与标签；色带 = 当月 1 日至次月 1 日；首行 K1 在顶、K8 在底；K1 一月 x 对应 1 月 9 日 | 是 / 否 | `test_cycle_geometry_and_band` | 用月份当 x、条长与烧成天数无关、开窑日错位、色带与月界错位、行序反 |
| Q9 | **P0** 窑温山脊：高斯核密度（带宽 5℃、逐窑峰值归一到 0.68×行高）；每窑 `samples=max(2,round((x1−x0)/2))` 个采样；峰位/峰高/采样高度与 oracle 一致；底座 = 行基线；圆点 x = 最高火温刻度、cy = 基线；6 个温度刻度；注记「最高 1338℃：青岚窑 九月 · 竹坞窑 五月 并列」；每窑 12 个火温互异（间隔 ≥2，圆点不重叠） | 是 / 否 | `test_heat_ridgeline_kde_and_marks` | 用直方图/折线代替 KDE、带宽错、不归一、峰位错、圆点偏离基线、刻度错 |
| Q10 | **P0** 月度汇总与 60 条看点：5 视图 × 12 窑次 = 60 条看点与 oracle 逐字一致；月度成品最高 9 月 2,105 / 最低 7 月 1,900；月度加权成品率 85.7%（7 月）–88.8%（9、11 月）；每月前三、最高/最低火温、最长窑期、最高/最低成品率与 oracle 一致；标题/副题/提示/live/desc 同步 | 是 / 否 | `test_insights_match_oracle_all_views`、`test_oracle_formats_and_kpis` | 看点模板错/数字错、并列不按窑号、月度加权错、视图/窑次切换文案不更新 |
| Q11 | **P0** 导出与表逐格：CSV 97×14 逐字节等于 oracle（BOM/CRLF/引号/行序）；数据表 13×96 逐格等于 oracle；两处离群列；k5-m7 行 = `赤石窑,第 7 窑,2026-07-09,7,1312,3,488,241,165,68.5,13,7.9,21.1,是`（表）/ CSV 对应 14 列；CSV 与视图/窑次/窑口解耦 | 是 / 否 | `test_export_csv_exact`、`test_data_table_matches_oracle` | CSV 与表不一致、缺 BOM、换行符错、离群列错、k5-m7 数字错、导出随视图变化 |

### 来源、合规与可复现（S，7 条）

| 编号 | 判定条件（可观察、可复现） | 判定 | 主要验证（用例/人工） | 反例（判「否」的情形） |
| --- | --- | --- | --- | --- |
| S1 | **P0** 四部分齐全、一单一件：`brief.md`（原始需求 R1–R3+§4）、`input/`（原始数据+设计 token/说明/参考图）、`reference/`（可运行参考成品）、`rubric.md`（验收 rubric）置于一个仓库/目录；README 说明结构、启动与复跑；不是业务系统 | 是 / 否 | `test_four_parts_present`、`test_readme_acceptance_and_commands` | 缺任一部分、只有系统没有题、四部分散落、README 无启动方式 |
| S2 | **P0** 来源与虚构声明：数据、窑口、人物、文案均为原创虚构；`SOURCES.md` 逐项列素材来源/生成方式/追溯命令；无真实机构/个人/经营数据/凭证/隐私；数据与文案不含联系方式、外链标识 | 是 / 否 | `test_sources_license_and_compliance`、`test_data_integrity_and_dates` | 混入真实数据或真实人名/机构、无来源说明、无法追溯生成方式 |
| S3 | **P0** 授权：`LICENSE` = MIT，版权人「青岚陶社（虚构）」；SOURCES/LICENSE/README 明确授权**覆盖 AI 模型训练、评测与改写加工**；再分发保留声明 | 是 / 否 | `test_sources_license_and_compliance` | 无 LICENSE、授权未覆盖训练/评测/改写、限制性许可、版权归属不清 |
| S4 | **P0** 自包含与安全：`file://` 离线启动零网络请求；严格 CSP（`default-src 'none'; style-src 'self'; script-src 'self'; img-src 'self' data:`）；无第三方库/字体/图片/图标/地图/外链；无 `fetch`/XHR/WebSocket/localStorage/eval；资源仅 5 个本地文件 | 是 / 否 | `test_sources_license_and_compliance`、`test_offline_boot_no_network` | 引 CDN/图表库/在线字体、启动发请求、CSP 缺失或宽松、外部图片/图标 |
| S5 | **P0** 可复现与证据：`generate.py --check` 逐字节一致；`make_design.py --check` 设计稿与默认状态逐字节一致；`manifest.py --check` 清单与磁盘一致；`evidence/oracle.txt`、实跑 `tests.txt`（42 passed）、截图/导出/渲染图/摘要/指纹齐全；`identify.py` 与 `cross_check.py` 可复跑 | 是 / 否 | `test_data_reproducible_from_generator`、`test_design_assets_and_tokens`、`test_evidence_bundle`、`test_identify_and_dedup` | 数据/设计稿不可重建、清单不符、证据缺失或伪造、oracle 与页面不一致 |
| S6 | **P0** 去重与不重复：三列指纹与同批题包（含 #12277 潮汐、#12278 票房）均不同；`evidence/cross-check.txt` 对全部同批题包逐文件比对 **0 个逐字节相同**；主题、数据、五视图家族、呈现（青花瓷白+钴蓝+朱砂）与两个相近题均不同 | 是 / 否 | `test_identify_and_dedup`、`test_four_parts_present` | 与已交题包逐字节相同或主题/数据/视图/视觉近似、指纹相同、cross-check 非 0 |
| S7 | 环境与限制如实声明：README/SOURCES 写明已验证环境（Windows 11、Python 3.14、pytest 9.2.0、Playwright 1.62.0、Chromium 151、离线）、未验证范围（Linux/macOS/Firefox/WebKit/真机/屏幕阅读器/Docker/云 CI）与原因、字体回退、虚构数据不得当真实资料引用；不伪造跨环境运行记录 | 是 / 否 | `test_readme_acceptance_and_commands`、`test_sources_license_and_compliance`、`test_evidence_bundle` | 声称跑过 Linux/Docker 但无记录、隐瞒限制、把虚构数据当真实数据、README 无复跑命令 |

## 三、验收原文逐条对照（ClawHunt #12275 五条）

| # | 验收原文（摘要） | 交付物 / 证据 | 主要用例 |
| --- | --- | --- | --- |
| 1 | 一道完整的「图表切换过渡·Visual Coding SVG 与动画·专家」题：原始需求、输入素材、参考成品、rubric 四部分齐全，放一个目录/仓库 | `brief.md` + `input/` + `reference/` + `rubric.md`；README；`MANIFEST.sha256`；仓库 URL | `test_four_parts_present`、`test_readme_acceptance_and_commands`、`test_evidence_bundle` |
| 2 | 参考成品能在干净环境启动运行，与原始需求逐条对应，达可交付水准 | 离线单页 + `evidence/tests.txt`（42 passed）+ 五视图桌面截图 + 手机整页 + 5 份导出 SVG + CSV + 渲染图 + oracle | `test_offline_boot_no_network`、`test_default_state_and_kpis`、`test_treemap_geometry_and_panels`、`test_smoke_geometry_and_ribbons`、`test_cycle_geometry_and_band`、`test_heat_ridgeline_kde_and_marks`、`test_grade_boxes_outliers_and_marks`、`test_transition_continuity_and_timing`、`test_mobile_layout_and_touch` |
| 3 | rubric 对视觉、功能、定量结果各有可判定（是/否）的达标条件 | `rubric.md` 37 条（V8 + F11 + Q11 + S7）+ 反例 + 验收对照 + 需求映射 + P0 达标线 + 边界样例 | `test_rubric_has_yes_no_items_in_three_families_and_test_mapping`、`test_oracle_boundaries_ties_and_outliers`、`test_export_csv_exact` |
| 4 | 附素材来源与授权说明（覆盖训练并允许改写） | `SOURCES.md`、`LICENSE`（MIT）；全部原创/虚构；无外链/第三方库；严格 CSP | `test_sources_license_and_compliance`、`test_design_assets_and_tokens`、`test_offline_boot_no_network` |
| 5 | 属指定场景与题型，不与其他单重复 | 场景=图表切换过渡；主题=青花柴烧档案；96 标记五视图连续变形；`evidence/cross-check.txt` 0 相同；`SOURCES.md` §3 差异表；三列指纹 | `test_identify_and_dedup`、`test_rubric_has_yes_no_items_in_three_families_and_test_mapping`、`test_data_reproducible_from_generator` |

### 37 条 rubric 条目 → 5 条验收编号（显式映射）

| 验收 | 对应 rubric 条目 |
| --- | --- |
| 1 四部分齐全、一个目录/仓库 | S1（四部分/一单一件）、S5（证据/清单可复现）、S7（环境与限制声明） |
| 2 干净环境可运行、逐条对应需求 | V1–V8、F1–F11、Q1–Q11、S4（自包含/CSP/无外链） |
| 3 rubric 对视觉/功能/定量各有是/否条件 | 37 条全部（V1–V8、F1–F11、Q1–Q11、S1–S7）的「判定」与「反例」两列 |
| 4 素材来源与授权（覆盖训练并允许改写） | S2（来源/虚构声明）、S3（MIT 训练/评测/改写授权）、S4（无第三方/外链） |
| 5 指定场景与题型、不与其他单重复 | S6（去重/差异）、S1（题型与四部分）、S5（生成器可复现） |

## 四、需求 → 用例映射（brief 章节）

| brief 章节 | 关键契约 | 用例 |
| --- | --- | --- |
| R1 / §4.1–4.3 | 六 KPI、加权/派生口径、窑榜并列、离群 | `test_default_state_and_kpis`、`test_oracle_formats_and_kpis`、`test_oracle_boundaries_ties_and_outliers`、`test_export_csv_exact` |
| R1 / §4.5–4.6 | 五视图几何、DOM 契约 | `test_treemap_geometry_and_panels`、`test_smoke_geometry_and_ribbons`、`test_cycle_geometry_and_band`、`test_heat_ridgeline_kde_and_marks`、`test_grade_boxes_outliers_and_marks` |
| R1 / §4.10 | 数据表 13×96 | `test_data_table_matches_oracle` |
| R2 / §4.7 | 600/420/260ms、easeOutCubic、打断、无残留 | `test_transition_continuity_and_timing`、`test_transition_interruption_and_rapid_switch`、`test_month_transition_midframe`、`test_kiln_transition_midframe`、`test_transition_all_pairs` |
| R2 | 播放/速度/循环/暂停/重置 | `test_play_pause_speed_and_loop` |
| R2 | 选中、图例、点击标记、Esc、tooltip | `test_kiln_selection_legend_mark_and_profile`、`test_global_keys_views_months_play_esc`、`test_tooltip_content_and_hide`、`test_selected_kiln_and_month_highlight_all_views` |
| R2 / §4.8 | 深链、历史、非法回退 | `test_hash_deeplink_and_history` |
| R3 / §4.9 | SVG/CSV 导出、复制链接 | `test_export_svg_all_views_and_kiln`、`test_export_csv_exact`、`test_copy_link_and_fallback` |
| R3 | 手机 390×844、响应式、重排 | `test_mobile_layout_and_touch`、`test_resize_relayout`、`test_desktop_viewport_layout` |
| R2–R3 | 减少动态、键盘、ARIA、焦点 | `test_reduced_motion_instant`、`test_keyboard_tabs_and_months`、`test_global_keys_views_months_play_esc`、`test_accessibility_contract` |
| R1 / §4.11 | 60 条看点、标题、live、tooltip 文案 | `test_insights_match_oracle_all_views`、`test_default_state_and_kpis`、`test_tooltip_content_and_hide` |

## 五、达标线与边界样例

**达标线**：37 条中 **P0 共 34 条**（V1–V7、F1–F3、F5–F11、Q1–Q11、S1–S6）必须全部为「是」；总分 ≥ 35/37（非 P0 的 V8、F4、S7 中至少 1 条为「是」）。
任一 P0 为「否」即整体不通过；非 P0 为「否」时按缺口计分并在验收意见中说明。

**关键边界样例（建议验收时手算核对）**

| 样例 | 期望 | 依据 |
| --- | --- | --- |
| 全年成品/装烧 | 24,500 / 27,822 → 88.1%（不是 96 行成品率简单平均） | §4.1 |
| 赤石窑七月 | 装烧 241、成品 165、成品率 68.5%、精品 13 件（7.9%）、单件柴耗 21.1 kg；离群 | §4.1–4.2 |
| 松烟窑十一月 | 装烧 260、成品 255、成品率 98.1%、精品 18 件（7.1%）、单件柴耗 13.5 kg；离群 | §4.1–4.2 |
| 听泉窑 / 竹坞窑 | 成品合计均 3,180 → 并列第 3；陶然窑 3,020 为第 5；窑火 3 月/9 月看点的并列处理 | §4.3 |
| 最高火温 | 1338℃：k1-m9 与 k6-m5；最低 1262℃：k7-m1 | §4.3 |
| 青岚窑箱线 | Q1 89.9750 / 中位 90.6000 / Q3 91.5250 / 下围栏 87.65 / 上围栏 93.85 / 须线 88.3–92.0 | §4.2 |
| 赤石窑箱线 | Q1 82.00 / 中位 83.15 / Q3 83.75 / 下围栏 79.375 / 须线 81.0–84.6 / 离群 68.5 | §4.2 |
| 七月看点（成色） | 最高 90.9%（松烟窑）、最低 68.5%（赤石窑）、加权 85.7%；离群 1 次：赤石窑 68.5% | §4.11 |
| 十一月看点（成色） | 最高 98.1%（松烟窑）、最低 83.3%（赤石窑）、加权 88.8%；离群 1 次：松烟窑 98.1% | §4.11 |
| 窑火 1 月带厚 | 合计 = 0.84×绘图高；k1-m1 带厚 = 270×unit、k2-m1 = 300×unit（unit = 0.84×绘图高÷2,105） | §4.5 |
| 最高温并列句 | 「全年最高 1338℃ 为青岚窑九月与竹坞窑五月并列。」 | §4.11 |
| 0 精品行 | k1-m9 等 10 行 `special_pieces=0` → 精品 0 件、精品率 0.0%；看点/工具提示正常显示 | §4.1、§4.11 |
