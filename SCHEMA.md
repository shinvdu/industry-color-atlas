# 行业色卡调研 · 数据规范 v1

每个调研 agent 输出一个 JSON 文件：`research/<cluster_id>.json`。
**必须是合法 JSON**（无注释、无尾逗号），UTF-8 编码。

## 顶层结构

```json
{
  "cluster_id": "finance",
  "cluster_name": "金融与专业服务",
  "industries": [ { ... } ]
}
```

## industry 对象

```json
{
  "slug": "banking",
  "industry": "银行",
  "industry_en": "Banking",
  "intro": "1-2 句行业用色观察，说明为什么这类机构偏爱这些颜色。",
  "refs": [
    { "label": "中国工商银行 品牌视觉", "url": "https://..." },
    { "label": "HSBC brand guidelines", "url": "https://..." }
  ],
  "palettes": [ { "scenario": "ppt", ... }, { "scenario": "web", ... } ]
}
```

- `slug`：小写英文短横线，唯一。
- `refs`：每个行业 **2 条**真实可访问的参考链接；优先品牌官网 / 品牌规范页 / 可信行业色库。不确定就换一个，不要编造 URL。
- 每个行业 **恰好 2 个 palette**：`scenario` 分别为 `"ppt"` 和 `"web"`，顺序不限。

## palette 对象（核心）

```json
{
  "scenario": "ppt",
  "title": "稳健蓝金",
  "title_en": "Steady Navy & Gold",
  "mood": ["可信", "稳健", "正式"],
  "keywords": ["银行", "年报", "财报", "董事会汇报", "对公业务", "金融监管", "路演"],
  "description": "1-2 句：这套色呼应什么行业惯例、适合什么页面/场景，为什么不会显得廉价。",
  "proportion": "纸白 60 · 深蓝 30 · 金 10",
  "tokens": {
    "bg":      { "hex": "#F7F4EC", "name": "道林纸白", "usage": "幻灯片与文档底色" },
    "surface": { "hex": "#FFFFFF", "name": "纸张白",   "usage": "卡片、表格单元格" },
    "ink":     { "hex": "#16202B", "name": "墨蓝黑",   "usage": "标题与正文主色" },
    "muted":   { "hex": "#5B6673", "name": "石板灰",   "usage": "注释、页脚、次要说明" },
    "primary": { "hex": "#1B3A5C", "name": "海军蓝",   "usage": "章节页、标题条、主按钮" },
    "accent":  { "hex": "#B08A3E", "name": "旧金",     "usage": "重点数字、关键标记，≤10%" },
    "line":    { "hex": "#D8D2C4", "name": "纸纹分隔线", "usage": "表格线、分隔线" }
  },
  "series": [
    { "hex": "#1B3A5C", "name": "海军蓝" },
    { "hex": "#7C8FA6", "name": "雾蓝" },
    { "hex": "#B08A3E", "name": "旧金" },
    { "hex": "#8C9A82", "name": "灰橄榄" }
  ],
  "type_note": "标题：思源宋体 SemiBold；正文：思源黑体 Regular。",
  "notes": [
    "金色只做数字与关键词点缀，面积不超过 10%。",
    "投影环境偏暗时，正文不要用 300 细体。",
    "图表系列色按 深蓝→雾蓝→金→灰橄榄 顺序使用。"
  ],
  "demo": { ... }
}
```

### 硬性约束

1. **tokens 必须恰好这 7 个键**：`bg, surface, ink, muted, primary, accent, line`。
2. **series 必须恰好 4 个颜色**，彼此可区分；PPT 系列色在灰度下也应可分辨。
3. 所有 HEX 为 **6 位大写**，如 `#1B3A5C`。
4. **对比度**（生成器会校验）：
   - `ink` / `bg` ≥ 7:1（最低 4.5）
   - `muted` / `bg` ≥ 4.5
   - `accent` 与 `primary` 作为文字/按钮底色时，需能配白字或黑字达到 4.5:1（会自动选字色）
   - `line` 与 `bg` 需肉眼可见但不喧宾夺主
5. **PPT 色卡**：`bg` 必须是浅色（适合白底投影/打印），`ink` 必须深；整体印刷友好，避免荧光色大面积使用。
6. **Web 色卡**：可以是浅色，也可以是深色（仅限开发者工具、游戏、影视、音乐等确有深色惯例的行业，且整个簇不超过 2 个深色 Web 色卡）。深色时 `bg` 深、`ink` 浅，同样要满足对比度。
7. **反“AI 味”**：
   - 禁止默认紫蓝渐变组合（如 `#6366F1` + `#8B5CF6` + 粉色渐变）作为主视觉。
   - 不要每套都“白底 + 蓝按钮 + 大圆角”的同质化组合。
   - 优先使用行业里真实出现过的色系：银行蓝/红金、医疗青绿、律所勃艮第、工业安全橙、出版纸黑、影院深红等。
   - 同一集群内 14 套色卡，主色相互要有明显差异（HEX 主色不得重复）。
8. `title` ≤ 8 个汉字；`title_en` ≤ 40 字符；`description` ≤ 90 字；`notes` 2-3 条，每条 ≤ 42 字；`keywords` 6-10 个。
9. `proportion` 遵循 60-30-10 语言，如 `"纸白 60 · 深蓝 30 · 金 10"`。
10. **Web 的 11 个状态色由构建器自动派生**（hover / pressed / soft / alt / border / disabled / focus 及 on-* 文字色），不需要在调研 JSON 中手写；不要在 `tokens` 里新增字段。

## demo 数据

### scenario = "ppt"（PPT / Word 文档）

```json
"demo": {
  "kicker": "INTERNAL · 2026 年度复盘",
  "deck_title": "2026 年度经营回顾",
  "subtitle": "零售银行与财富管理业务",
  "chart_title": "营业收入与净利润",
  "chart_unit": "亿元",
  "chart_labels": ["Q1", "Q2", "Q3", "Q4"],
  "chart_series": [
    { "name": "营业收入", "values": [128, 141, 156, 168] },
    { "name": "净利润",   "values": [42, 47, 51, 58] }
  ],
  "bullets": [
    "管理资产规模同比增长 18%，达到 2.4 万亿元",
    "财富管理客户数突破 1,200 万，客均 AUM 提升 9%",
    "绿色信贷余额增长 31%，占对公贷款 14%"
  ],
  "table": {
    "head": ["业务线", "营收", "同比"],
    "rows": [
      ["零售银行", "86.2", "+12%"],
      ["财富管理", "41.7", "+19%"],
      ["对公业务", "58.0", "+8%"]
    ]
  },
  "doc_title": "关于 2027 年经营策略的说明",
  "doc_excerpt": "2027 年，本行将继续围绕零售转型与财富管理双轮驱动，把客户体验、风险成本与资本效率作为三项核心经营指标。",
  "doc_pullquote": "稳健不是保守，而是把长期回报放在短期波动之前。",
  "footer": "数据为演示数据 · 来源：年度报告示例"
}
```

### scenario = "web"（前端网页）

```json
"demo": {
  "brand": "澄湾银行",
  "brand_short": "CHENGWAN",
  "nav": ["个人业务", "企业金融", "财富管理", "投资者关系"],
  "eyebrow": "2026 年度报告",
  "headline": "把稳健，做成一种长期主义。",
  "sub": "为 1,200 万个人客户与 8 万家中小企业提供可持续的金融服务。",
  "cta": "查看年度报告",
  "cta2": "联系客户经理",
  "stats": [
    { "k": "¥ 2.4 万亿", "v": "管理资产规模" },
    { "k": "18%", "v": "营收同比增长" },
    { "k": "AA+", "v": "主体信用评级" }
  ],
  "cards": [
    { "title": "财富管理", "body": "以长期配置为核心的投顾服务，覆盖现金、固收、权益与另类资产。" },
    { "title": "普惠金融", "body": "面向小微企业的线上信贷与结算工具，最快 1 个工作日放款。" },
    { "title": "绿色信贷", "body": "为清洁能源与节能改造项目提供差异化定价与长期资金。" }
  ],
  "table": {
    "head": ["业务板块", "营收", "占比"],
    "rows": [["零售银行", "86.2", "46%"], ["财富管理", "41.7", "22%"], ["对公业务", "58.0", "32%"]]
  },
  "note": "示例界面 · 仅用于色卡效果演示"
}
```

- demo 文案要像真实业务，**禁止出现 xxx / TODO / 示例标题 等占位符**（note/footer 里的“示例”字样除外）。
- 品牌名必须虚构，避免直接使用真实企业名。
- 数字真实可信、量纲一致；行业术语要地道。

## 调研要求

- 每个行业先检索 2-4 次（如 `banking brand color hex`、`医院 VI 配色`、`律所 网站 配色`），确认品牌色/行业惯例，再定色。
- 优先参考：品牌官网、品牌规范 PDF、BrandColors、ColorHunt 行业集合、设计系统文档（IBM Carbon、Material、Salesforce Lightning 等）。
- **不要**直接复制某个品牌的完整 VI 作为色卡，要做行业化抽象。
- 记录 2 条 refs；无法访问的链接不要写。
- 网络访问：`source ~/proxy.sh` 后再 `curl`；WebSearch / WebFetch 可直接用。至少对关键事实做一次外部检索。

## 输出

写入 `research/<cluster_id>.json`（仓库根目录下），然后自检：
- `python3 -m json.tool <file> > /dev/null`
- 每个行业 2 个 palette、tokens 7 键、series 4 色、HEX 合规
- 打印一行统计：行业数、色卡数、主色列表

最终回复只需简短报告：文件路径、行业/色卡数量、哪几套你自己不太满意。

> 全站共享的功能色与中性阶由根目录 `shared-tokens.json` 维护，**不属于本调研 JSON 结构**；调研时不要往 `tokens` 里添加 success / warning / neutral 等字段。