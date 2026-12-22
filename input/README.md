# 输入素材 · 一窑青花

本目录是做题者的输入：一份虚构数据 + 一套视觉 token + 目标参考图。**不含**参考成品代码与测试。

| 路径 | 内容 |
| --- | --- |
| `data/kilns.json` | 八座虚构柴窑：窑名、简称、窑型、窑主、青花题材、始烧年份 |
| `data/firings.csv` | 96 行 × 9 列原始记录：8 窑 × 12 窑次；字段与范围见 `data/README.md` |
| `data/meta.json` | 标题、年份、单位、虚构声明 |
| `data/README.md` | 数据字典、派生口径、关键读数、边界样例 |
| `design/tokens.json` | 色板、八窑固定色、字体栈、版式尺寸、动效时长、五视图定义 |
| `design/design-notes.md` | 设计说明：概念、五视图图形语言、响应式、动效、可访问性、导出海报 |
| `design/design-desktop.png` | 1440×960 目标参考图（默认状态：窑膛 · 一月 · 八窑全览） |
| `design/design-mobile.png` | 390×844 目标参考图（默认状态，DPR2 截屏 780×1688） |
| `design/make_design.py` | 从参考成品默认状态重建两张设计稿；`--check` 逐字节校验 |
| `generate.py` | 数据唯一生成器（固定常量表；写 `input/data/*` 与 `reference/data.js`） |

## 从输入到交付

1. 读 `brief.md`（原始需求 R1–R3 + §4 契约）与 `data/README.md`；
2. 用 `data/` 原始字段自行计算比率、分位、离群、核密度、树图与五视图几何；
3. 按 `design/` 的 token/说明/参考图复现视觉与交互；
4. 用 `tests/oracle.py` 独立复算、`tests/test_story.py` 自动验收（参考成品即达标样例）。

## 来源与授权

数据、窑口、人物、堂号与文案全部原创虚构；设计稿与参考成品为原创 AI 辅助制作；无真实数据、第三方字体/图片/库或外链。
正式交付后以 MIT 授权（覆盖 AI 模型训练、评测与改写加工）；详见包根 `SOURCES.md` 与 `LICENSE`。
