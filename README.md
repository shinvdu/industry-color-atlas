# 色鉴 ATLAS · 行业配色图谱

[![build](https://github.com/shinvdu/industry-color-atlas/actions/workflows/ci.yml/badge.svg)](https://github.com/shinvdu/industry-color-atlas/actions/workflows/ci.yml)
[![live](https://img.shields.io/badge/live-color.sky--city.me-B0472E)](https://color.sky-city.me/)

> 35 个行业 × 2 种场景 = **70 套色卡**。  
> 一套给 PPT / Word 文档，一套给前端网页。文档色卡 7 个核心令牌 + 4 个图表系列色；Web 色卡再加 11 个派生交互状态色。另有全站共享的 4 个功能色（浅/深两套）+ 10 级中性阶。每套都有对比度实测和一个可直接打开的效果页。

**开源仓库**：<https://github.com/shinvdu/industry-color-atlas>  
**线上站点**：<https://color.sky-city.me/>

这个项目不是“灵感板”，也刻意避开模型默认的紫蓝渐变。每套颜色都来自行业惯例的抽象：银行的深蓝与旧金、律所的勃艮第、医院的青绿、出版的纸黑与印刷红、工业的安全橙、游戏/影视的深色夜场。文档色卡优先考虑投影与打印，网页色卡优先考虑界面状态、深色模式与弱视可读。

直接打开 **`index.html`** 即可浏览、筛选、场景速配，并复制给 AI 的检索提示词。

---

## 1. 目录结构

```
color/
├── index.html              # 汇总站：检索 / 筛选 / 场景匹配 / AI 提示 / 共享层
├── palettes.json           # 全量机器可读数据（70 套，含 tokens / states / demo）
├── shared-tokens.json      # 全站共享：4 功能色（浅/深）+ 10 级中性阶
├── cards/                  # 每套色卡一个自包含效果页
│   ├── 01-banking-ppt.html
│   ├── 02-banking-web.html
│   └── ...
├── research/               # 调研源数据（按行业集群）
│   ├── finance.json
│   ├── health-civic.json
│   ├── tech-industry.json
│   ├── consumer.json
│   └── culture-public.json
├── tools/build.py          # 静态站点生成器
├── tools/stage.sh          # 构建并同步到 site/（只含公开文件）
├── tools/demo.json         # 生成器回归测试用的两套样例
├── site/                   # 发布产物：index + cards + JSON + 404
├── aws-static-site.env     # 部署配置（不含密钥）
├── 404.html                # CloudFront 自定义 404 页面
├── SCHEMA.md               # 调研 JSON 的结构与硬约束
├── build-report.txt        # 最近一次构建与对比度告警
├── promtType.txt           # 原始需求
└── README.md
```

**约定**

- `cards/`、`index.html`、`palettes.json` 是生成产物，不要手改；改色卡请改 `research/*.json` 后重新构建。
- 卡片文件名规则：`<编号>-<行业 slug>-<场景>.html`；`scenario` 只有 `ppt` 与 `web` 两种。
- 所有页面是纯静态、零外部依赖，可直接 `file://` 打开，也可放到任意静态服务器。

```bash
# 重新生成（Python 3.10+）
python3 tools/build.py

# 只重建到临时目录验证
python3 tools/build.py --out /tmp/atlas-test

# 用样例数据测试生成器
python3 tools/build.py --research tools/demo.json --out /tmp/atlas-test
```

---

## 2. 一张色卡里有什么

每张卡片（`cards/*.html`）都是独立效果页：

1. **7 个核心令牌**：`bg / surface / ink / muted / primary / accent / line`，附中文名、用途、HEX、RGB。
2. **Web 专属 11 个派生状态色**：`primary-hover / pressed / soft`、对应 `on-*` 文字色、`surface-alt`、`border-strong`、`disabled-bg / ink`、`focus-ring`。全部由核心令牌按固定规则计算，不手工另选。
3. **4 个图表系列色**：按 `c1 → c4` 顺序使用，PPT 场景额外检查灰度可分。
4. **对比度实测**：正文、次文、按钮、状态文字的 WCAG 值。
5. **建议面积比**：60-30-10 的具体版本。
6. **效果页**：
   - `ppt` 场景显示 16:9 幻灯片 + A4 Word 文档片段；
   - `web` 场景显示浏览器中的导航、Hero、数据卡、功能卡与表格，按钮 hover / pressed、卡片 hover 使用派生状态。
7. **CSS 变量代码块**（Web 含全部状态色）、可复制 JSON、行业参考链接、同行业另一场景入口。
8. **全站共享层**：4 个功能色（success / warning / danger / info，浅色/深色两套）与 10 级中性阶，所有色卡共用；Web 卡片上有一段紧凑预览，完整定义在 `index.html#shared` 与 `shared-tokens.json`。

所有演示文案与数字都是虚构示例，仅用于判断颜色在真实版式里的效果，不对应任何真实机构。

**中文排版基线**：正文 16px；说明/注释 12–13px；演示区正文 12.5–14px。只有 HEX、编号、英文上标等元信息使用 9–10.5px；不再把中文压到 8–10px。

---

## 3. 给 AI 的检索方式（推荐）

关键不是让 AI “想一套高级配色”，而是让它**在一个受约束的色卡库里检索**，再按固定字段落地。

### 3.1 数据入口

按优先级：

1. 仓库内直接读取 **`palettes.json`**（70 条全量色卡）与 **`shared-tokens.json`**（全站共享层）。
2. 读取 **`index.html`** 底部：

   ```html
   <script type="application/json" id="palette-data"> … </script>
   <script type="application/json" id="shared-data"> … </script>
   ```

   这是同一份数据，供没有文件权限但能读取网页源码的 AI 使用。
3. 单卡详情：`cards/<编号>-<id>.html`，内含该套令牌、效果页和可复制 CSS/JSON。

每条数据的关键字段：

| 字段 | 含义 |
|---|---|
| `industry` / `industry_slug` | 行业中文名 / 英文 slug，用于第一层过滤 |
| `scenario` | `ppt`（PPT/Word）或 `web`（网页/产品） |
| `mood` | 3–6 个气质词，如「可信」「克制」「温暖」 |
| `keywords` | 6–12 个场景词，用于匹配具体用途 |
| `tokens` | 7 个核心 `{hex, name, usage}`；**唯一允许挑选的颜色** |
| `on_primary` / `on_accent` | 主按钮 / 强调底上应使用的文字色（自动取白或黑中对比更高者） |
| `states` | 仅 `web`：11 个派生状态色（hover / pressed / soft / alt / border / disabled / focus 及 on-* 文字色） |
| `states_contrast` | 状态文字与 focus 的实测对比度 |
| `series` | 4 个图表系列色 |
| `contrast` | 实测对比度数值 |
| `type_note` | 该行业的排版方向 |
| `notes` / `proportion` | 落地提醒与 60-30-10 配比 |
| `demo` | 该场景的示例文案与数字 |
| `url` | 卡片效果页相对路径 |

共享层 `shared-tokens.json`：

| 字段 | 含义 |
|---|---|
| `functional.light` / `functional.dark` | 4 个功能色的 solid / soft / text / border / on，浅色与深色各一套 |
| `neutrals` | 中性阶 50–900 的 HEX 与浅/深用色角色 |
| `neutral_usage.light` / `.dark` | 页面底、卡片、边框、占位、正文、标题等角色到步级的映射 |
| `rules` | 使用规则（全站共用、浅/深分组、不得按行业重造等） |

### 3.2 检索协议（可直接复制给 AI）

```text
你是行业视觉与配色顾问。先读取 palettes.json 与 shared-tokens.json，不要凭记忆自创配色。

任务：根据我的场景，从 70 套色卡中选出最合适的 1–2 套；若同时需要文档与网页，
各选 1 套并说明如何保持同一品牌气质。

评分：行业契合 35%｜场景契合 25%（ppt / web）｜情绪与风格 20%｜
可用性 15%（对比度、投影/深色环境）｜差异化 5%（避免默认 AI 紫蓝）。

规则：
1. 先按 industry / keywords 锁定候选；
2. 再按 scenario 过滤媒介；
3. 用 mood / notes 校验气质，用 contrast 校验可读性；
4. 深色 Web 只在确有夜间/沉浸场景时推荐；
5. 不得修改核心 token，也不得另造状态色；Web 场景直接使用 states 中的派生值；
6. 功能色 success / warning / danger / info 与中性阶使用 shared-tokens.json：
   浅色界面用 functional.light，深色界面用 functional.dark，不得按行业重造；
7. 只能调整面积、透明度、字号与版式。

输出：色卡 id / 行业 / 场景 / 名称 / 匹配度；3 条理由；7 个核心 token 的 HEX 与用途；
Web 场景附 states 与 on-* 状态色；如涉及状态，附共享层功能色与中性阶用法；
60-30-10 配比；PPT/Word 主题色设置或 CSS 变量代码块；1 条最容易翻车的风险。

我的场景：<行业；媒介；受众；氛围；禁忌色；浅色/深色/不限>
```

站内「AI 检索」区还提供了另外两条提示词：

- **提示词 2**：把已选色卡应用到现有项目（token + states + 共享功能色 / 中性阶映射、深色模式、可访问性检查）。
- **提示词 3**：AI 没有文件权限时，如何从 `index.html` 内嵌 JSON 检索。

### 3.3 可分享的检索入口

`index.html` 支持 URL 参数，方便人给 AI 或同事直接发一个“已筛选”的入口：

```text
index.html?q=医院&scenario=web        # 色卡库：搜“医院”，只看网页色卡
index.html?scenario=ppt               # 色卡库：只看 PPT/Word
index.html?scene=律所官网，专业但不要蓝色   # 打开即运行场景速配
```

AI 如果能访问网页，也可以直接抓取这些入口对应的结果，而不必先理解整个页面。

### 3.4 匹配权重为什么这么定

- 行业第一：没有行业语境的“好看”很容易变成通用模板。
- 场景第二：PPT/Word 要考虑投影、灰度与打印机；网页要考虑按钮、表格、深色模式，二者不能共用一套逻辑。
- 情绪第三：同一行业里，银行可以稳重，也可以年轻；用 `mood` 收敛。
- 可用性硬约束：`ink/bg ≥ 7:1`、`muted/bg ≥ 4.5:1`、按钮文字 ≥ 4.5:1；生成器每次构建都会检查。
- 差异化只占 5%：它的作用是**防止退回默认紫蓝**，不是鼓励为了特别而特别。

---

## 4. 把令牌落到真实项目

### 4.1 令牌语义

| Token | 用途 |
|---|---|
| `bg` | 页面底 / 幻灯片底 |
| `surface` | 卡片、纸张、表格单元格 |
| `ink` | 标题与正文主色 |
| `muted` | 注释、页脚、次要说明（仍需 ≥ 4.5:1） |
| `primary` | 品牌主色、主按钮、章节标记（约 30% 面积） |
| `accent` | 强调色，仅标数据高点/关键数字（≤ 10%） |
| `line` | 分隔线、表格线 |
| `c1..c4` | 图表系列色，按顺序取用 |

Web 另有 11 个派生状态，由构建器计算，不是让你再挑一轮颜色：

| Token | 用途 |
|---|---|
| `primary-hover` / `primary-pressed` | 按钮 hover / active 背景 |
| `on-primary-hover` / `on-primary-pressed` | 对应状态文字色（重新计算对比度） |
| `primary-soft` / `on-primary-soft` | 选中、标签、轻提示的浅底与文字 |
| `surface-alt` | 斑马行、次级卡片 |
| `border-strong` | hover 边框、聚焦容器 |
| `disabled-bg` / `disabled-ink` | 禁用态背景与文字 |
| `focus-ring` | 键盘聚焦 outline |

### 4.2 PPT / Word

- **PowerPoint**：设计 → 变体 → 颜色 → 自定义颜色。
  - 强调 1 = `primary`，强调 2 = `accent`，浅色 1 = `bg`，深色 1 = `ink`；
  - 图表系列按 `c1..c4` 手动设置，不要保留默认 Office 调色板；
  - 投影环境偏暗时，正文避免 300 及以下细体；`muted` 不用于小号正文。
- **Word**：
  - 标题用 `ink`，表格线用 `line`，不要用纯黑 `#000` 和默认蓝色表头；
  - 页眉页脚用 `muted`，重点数字才用 `accent`。
- **打印**：PPT 色卡的 `bg` 均为浅色；`ink/bg` 对比度已在构建时实测；荧光色（如运动 Web 的荧光黄绿）不应进入打印文档。

### 4.3 前端

复制卡片底部的变量，或从 `palettes.json` 生成：

```css
:root {
  /* 7 个核心令牌（来自 banking-web） */
  --bg: #FBF6EF;
  --surface: #FFFFFF;
  --ink: #211B19;
  --muted: #6E5F56;
  --primary: #A32638;
  --accent: #B98A3E;
  --line: #E3D6C8;

  --on-primary: #FFFFFF;
  --on-accent: #111111;

  /* 11 个派生状态（构建器生成，不要手改） */
  --primary-hover: #932232;
  --primary-pressed: #821E2D;
  --on-primary-hover: #FFFFFF;
  --on-primary-pressed: #FFFFFF;
  --primary-soft: #F7EBED;
  --on-primary-soft: #211B19;
  --surface-alt: #F4F4F4;
  --border-strong: #A99E94;
  --disabled-bg: #F4EFEA;
  --disabled-ink: #91857C;
  --focus-ring: #A32638;

  /* 4 个图表系列色 */
  --c1: #A32638;
  --c2: #5C6B73;
  --c3: #B98A3E;
  --c4: #8C9A82;
}
```

落地规则：

- 主按钮：`background: var(--primary); color: var(--on-primary)`。
- hover / active 使用 `--primary-hover` / `--primary-pressed` 及对应的 `on-*`，不要用透明度临时调。
- 次按钮：透明底 + `1px solid var(--line)`；hover 时边框换 `--border-strong`。
- 选中/标签/轻提示用 `--primary-soft` + `--on-primary-soft`。
- 禁用态用 `--disabled-bg` + `--disabled-ink`，不要只加 `opacity: .5`。
- 键盘焦点用 `outline: 2px solid var(--focus-ring); outline-offset: 2px`。
- 强调色只用于数据高点、关键数字；不用于正文段落。
- 深色模式：反转 `bg/surface/ink/muted` 后**重新跑对比度**；状态色也要重算，不能直接照搬。
- 图表：按 `c1→c4` 顺序；超过 4 类时用线型/面积区分，不要继续加饱和度。
- 页面里如果已有品牌色，先做冲突评估：保留品牌色的按钮 + 用本图谱的 `bg/surface/line/ink` 重构版面，往往比直接换主色更稳。

### 4.4 为什么 Web 是 7 + 11 + 4

7 个是**核心品牌决策**，11 个是**状态后果**，4 个是**图表序列**。加起来 22 个可用值，已经覆盖常规落地页、官网和中小后台。

- 如果把这 11 个也做成“手工挑的品牌色”，AI 会开始乱用相近色，页面会重新变得又土又乱。
- 状态色必须由规则派生：hover 在浅色环境加深、深色环境提亮；文字色按对比度重选；soft 用 9%–16% 混色。这样 35 套色卡的行为一致。
- `success / warning / danger` 是**产品功能语义**，不是行业品牌语义。建议所有项目共用一套功能色，或直接继承现有设计系统；不要每套行业色卡都重造一套红绿。
- 复杂数据后台可以另加中性色阶（50–900），但那是“项目级扩展”，不是行业色卡必须携带的内容。

### 4.5 全站共享：功能色 + 中性阶

这部分**不属于任何行业**，70 套 Web 色卡共用一套；定义在 `shared-tokens.json`，页面上位于 `index.html#shared`，卡片上有一段紧凑预览。

#### 功能色（浅色 / 深色各一套）

| 功能 | Light solid / soft / text | Dark solid / soft / text | 用途 |
|---|---|---|---|
| Success | `#2A7A55` / `#E9F4EE` / `#2A7A55` | `#5FCB93` / `#28372B` / `#5FCB93` | 成功、已完成、审核通过 |
| Warning | `#9A6516` / `#FBF0DC` / `#7A4E0E` | `#E3B34C` / `#3D331F` / `#E3B34C` | 待处理、额度不足、风险提示 |
| Danger | `#B23A32` / `#FAEAE7` / `#B23A32` | `#F08075` / `#3F2B26` / `#F08075` | 错误、失败、过期 |
| Info | `#2F6298` / `#EAF1F8` / `#2F6298` | `#7DB4E8` / `#2C3338` / `#7DB4E8` | 信息、同步中、版本提示 |

每个功能色还带 `border`（soft 容器边框）与 `on`（solid 上的文字色）；完整值见 JSON。

使用规则：

- `solid` 用于按钮/徽标；`soft` 用于提示条或标签底；`text` 是 soft 上的文字；`border` 是 soft 容器边框。
- 浅色界面用 `functional.light`，深色界面用 `functional.dark`；不要在一个页面里混用。
- **行业色卡不重造功能色**。如果产品已有设计系统，优先继承产品的 success/warning/danger，而不是套用本图谱。
- A 股“红涨绿跌”属于**图表语义**，不要用功能色代替：行情涨跌继续用 `series`，功能色只表达 UI 反馈。

#### 中性阶 50–900

| Step | HEX | 浅色角色 | 深色角色 |
|---|---|---|---|
| 50 | `#FAF9F6` | 页面底 | 标题文字 |
| 100 | `#F2F1EB` | 卡片 / 输入框底 | 强文字 |
| 200 | `#E5E3DA` | 细分隔线 | 正文 |
| 300 | `#D1CEC2` | 禁用边框 | 次要文字 |
| 400 | `#B1ADA0` | 占位 / 弱图标 | 三级文字（大字） |
| 500 | `#8A8578` | 三级文字（大字） | 占位 / 弱提示 |
| 600 | `#676259` | 次要文字 | 禁用文字 |
| 700 | `#4C4841` | 正文 | 边框 / 强分隔 |
| 800 | `#34312C` | 强调文字 | 卡片 / 输入框底 |
| 900 | `#1D1B17` | 标题 / 深色底 | 页面底 / 标题 |

用法：

```css
:root {
  --neutral-50: #FAF9F6;
  /* … 到 --neutral-900: #1D1B17 */
}

[data-theme="light"] {
  --success: #2A7A55;
  --success-soft: #E9F4EE;
  --success-text: #2A7A55;
  --on-success: #FFFFFF;
  /* warning / danger / info 同理 */
}

[data-theme="dark"] {
  --success: #5FCB93;
  --success-soft: #28372B;
  --success-text: #5FCB93;
  --on-success: #111111;
}
```

把 `data-theme="light|dark"` 放在 `<html>` 上，功能色会整组切换；中性阶在 `:root` 中只定义一次，按 `neutral_usage` 的步级取用。卡片页面上的「共享层」预览就是按当前色卡的明暗模式选择对应组。

---

## 5. 调研、校验与边界

- **行业抽样**：每个行业先看品牌视觉、官网、行业色库与设计系统，再做“行业化抽象”，不复制单一品牌的完整 VI。
- **参考链接**：每个行业 2 条来源，记录在 `research/*.json` 的 `refs`，并在卡片底部与主页「方法」区展示。
- **对比度**：生成器用 sRGB 相对亮度计算；阈值见上。`build-report.txt` 会列出所有低于目标的色卡。
- **网页状态层**：每套 Web 色卡在 7 个核心令牌之外，派生 11 个状态色（hover / pressed / soft / alt / border / disabled / focus 及 on-* 文字色），构建时逐一校验；文档色卡不引入状态层。
- **共享层**：4 个功能色 × 浅/深两套，solid 上的文字与 soft 上的文字均 ≥ 4.5:1；中性阶亮度按 50→900 单调递进，700/50 与 200/900 ≥ 7:1。校验结果写入 `build-report.txt`。
- **深色 Web**：只给确有夜场/沉浸惯例的行业（证券交易终端、开发者工具、影视、游戏等），不作为默认。
- **面积配比**：统一按 60-30-10 给出建议；实际项目可按内容密度微调，但不建议强调色超过 15%。
- **免责声明**：色卡是行业惯例的抽象，不是任何企业的官方 VI，也不构成品牌授权。正式品牌项目请核对对应企业的现行规范；投影仪、印刷与显示器之间的色差需现场校准。

已知边界：

- 示例页里的文案、数字、机构名均为虚构，仅用于配色演示。
- `hex` 到 CMYK 需要按纸张/印刷机转换，本项目不提供 ICC 特性文件。
- 字体建议是风格方向，不含字体文件；商用请自行确认授权。
- 深色模式的自动反色只用于演示，不替代实际对比度复测。
- 少数品牌色库与机构站点（Brandfetch、NHS 等）有机器人保护，命令行抓取可能返回 403/202，浏览器通常可以正常打开；这不影响色卡数据本身。

---

## 6. 扩展一套色卡

1. 在对应 `research/<cluster>.json` 的 `industries` 中新增行业，或修改已有色卡；结构见 `SCHEMA.md`。
2. 每个行业保持 **2 个 palette**：`ppt` 与 `web`；每个 palette 必须恰好 7 个 token、4 个 series。Web 的 11 个状态色由构建器自动派生，无需手工填写。
3. 保证 `ink/bg ≥ 7`、`muted/bg ≥ 4.5`，按钮文字能配白/黑达到 4.5:1。
4. 重新构建：

   ```bash
   python3 tools/build.py
   cat build-report.txt
   ```

5. 打开对应 `cards/*.html` 检查效果页；不要直接编辑生成后的 HTML。

---

## 7. 快速判断“这是不是 AI 味的配色”

这张小清单也可以直接交给 AI 做自检：

- 主视觉是不是紫蓝渐变 / 玻璃拟态 / 大面积霓虹？
- 同一套颜色是不是既想当按钮、又想当背景、又想当图表？
- 文档色卡是否用了无法投影的浅灰、荧光色或低于 4.5:1 的正文？
- 强调色面积是否超过 15%？
- 网页有没有处理 hover、pressed、disabled、focus、深色模式与表格状态？这些状态色是否来自派生层，而不是 AI 临时编的“相近色”？
- success / warning / danger / info 是否来自全站共享层，且浅色用 light 组、深色用 dark 组？有没有在行业色卡里重造一套红绿？
- 中性阶是否按 50–900 的角色取用，而不是到处手写 `#999`、`#EEE`、纯黑纯白？
- 颜色能否追溯到行业参照，而不是“看起来高级”？

如果以上多数为“是”，回到 `index.html` 用场景速配重新检索，而不是继续微调色值。

---

## 8. 线上发布

**线上地址：<https://color.sky-city.me/>**

架构：

- **S3**：`color.sky-city.me`（私有、版本控制、SSE-S3，禁止公共访问）
- **CloudFront**：`E2IYT3ZZEDYS6D`，OAC 访问 S3，`PriceClass_200`（含亚洲节点）
- **证书**：ACM `us-east-1`，Let's Encrypt，TLS 1.2+ / SNI
- **DNS**：NameSilo `color.sky-city.me CNAME d3586v4i10jevw.cloudfront.net`
- **404**：`/404.html`，CloudFront 对 403/404 都返回自定义页
- **缓存**：HTML `no-cache`；`palettes.json` / `shared-tokens.json` 5 分钟；其余静态文件长缓存
- **续期**：Linode acme.sh DNS-01 + 每日 03:17 同步到 ACM；日志在 `/root/logs/aws-static-site-acm-*.log`

部署命令（在项目根目录）：

```bash
# 一键重新构建 + 同步 site/ + 部署（AWS 凭证使用本机 color-site profile）
~/.claude/skills/aws-static-site/scripts/deploy.sh ./aws-static-site.env --yes

# 只做线上验收
~/.claude/skills/aws-static-site/scripts/verify.sh ./aws-static-site.env
```

发布目录只包含公开文件：`index.html`、`cards/`、`palettes.json`、`shared-tokens.json`、`404.html`。`research/`、`tools/`、`README.md` 不会上传到 S3。

AWS 密钥只存在于本机 `~/.aws/credentials` 的 `color-site` profile，不写入项目；`aws-static-site.env` 只记录 profile 名称与资源参数。资源 ID 在 `.aws-static-site/color.sky-city.me.state`。

---

## 9. License

代码与原创色卡数据以 **MIT License** 发布，Copyright (c) 2026 Tian Xie。

- 仓库包含由 `tools/build.py` 生成的静态页面，方便直接打开预览；数据源仍是 `research/*.json` 与 `shared-tokens.json`。
- 文中出现的品牌名、官网链接仅用于行业调研与色感参照，不包含任何品牌官方 VI 素材；色卡是行业惯例的抽象，不代表任何企业官方立场。
- 贡献指南见 [CONTRIBUTING.md](CONTRIBUTING.md)。