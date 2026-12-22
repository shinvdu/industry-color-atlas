#!/usr/bin/env python3
"""色鉴 · 行业配色图谱 —— 静态站点生成器

读取 research/*.json，校验、计算对比度，生成：
  cards/<no>-<id>.html   每套色卡一个自包含效果页
  index.html             汇总主页（搜索 / 场景速配 / AI 提示）
  palettes.json          机器可读全量数据
  build-report.txt       校验报告
"""

from __future__ import annotations

import argparse
import datetime as dt
import html as H
import json
import math
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]

CLUSTERS = [
    ("finance", "金融与专业服务"),
    ("health-civic", "医疗与科教公益"),
    ("tech-industry", "科技与工业"),
    ("consumer", "消费与生活方式"),
    ("culture-public", "文化与公共事务"),
]
CLUSTER_ORDER = {cid: i for i, (cid, _) in enumerate(CLUSTERS)}
CLUSTER_NAME = dict(CLUSTERS)

SCENARIOS = ("ppt", "web")
SCENARIO_LABEL = {"ppt": "PPT / WORD", "web": "WEB / UI"}
SCENARIO_CN = {"ppt": "文档", "web": "网页"}

TOKEN_ROLES = ["bg", "surface", "ink", "muted", "primary", "accent", "line"]
ROLE_EN = {
    "bg": "BG",
    "surface": "SURFACE",
    "ink": "INK",
    "muted": "MUTED",
    "primary": "PRIMARY",
    "accent": "ACCENT",
    "line": "LINE",
}
ROLE_CN = {
    "bg": "页面底 / 幻灯片底",
    "surface": "卡片 / 纸张",
    "ink": "标题与正文",
    "muted": "次要文字",
    "primary": "品牌主色 / 主按钮",
    "accent": "强调色（≤10%）",
    "line": "分隔线 / 表格线",
}
SPINE_ORDER = ["bg", "surface", "primary", "accent", "ink", "muted", "line"]
SPINE_WEIGHT = {"bg": 2.0, "surface": 1.4, "primary": 2.8, "accent": 1.0, "ink": 1.9, "muted": 1.2, "line": 1.0}

VOICE_BY_SLUG = {
    "banking": "serif", "securities": "serif", "insurance": "serif", "legal": "serif",
    "consulting": "serif", "accounting": "serif", "real-estate": "serif",
    "healthcare": "serif", "pharma": "sans", "mental-health": "serif",
    "k12-education": "sans", "higher-ed": "serif", "nonprofit": "serif", "kids": "sans",
    "saas": "mono", "devtools": "mono", "ai-data": "mono", "semiconductor": "mono",
    "manufacturing": "sans", "energy": "sans", "automotive": "sans",
    "ecommerce": "sans", "food": "sans", "coffee-tea": "sans", "travel": "serif",
    "beauty-fashion": "serif", "home": "serif", "pet": "sans",
    "media": "serif", "film": "serif", "gaming": "mono", "music-art": "sans",
    "sports": "sans", "aviation-logistics": "sans", "government": "serif",
}

FALLBACK_TOKENS = {
    "bg": ("#F7F4EC", "纸白", "页面底色"),
    "surface": ("#FFFFFF", "纸张白", "卡片与表格"),
    "ink": ("#1B1A16", "墨色", "标题与正文"),
    "muted": ("#5F5A4F", "灰褐", "次要文字"),
    "primary": ("#1F3A5F", "深蓝", "品牌主色"),
    "accent": ("#A8693A", "陶土", "强调色"),
    "line": ("#D6D0C2", "米灰", "分隔线"),
}

FALLBACK_PPT_DEMO = {
    "kicker": "INTERNAL · 2026",
    "deck_title": "年度工作回顾",
    "subtitle": "业务进展与下一步计划",
    "chart_title": "核心指标趋势",
    "chart_unit": "单位",
    "chart_labels": ["Q1", "Q2", "Q3", "Q4"],
    "chart_series": [
        {"name": "指标 A", "values": [42, 55, 63, 74]},
        {"name": "指标 B", "values": [28, 34, 39, 47]},
    ],
    "bullets": ["关键指标保持稳健增长", "核心业务结构持续优化", "下一阶段聚焦效率与质量"],
    "table": {"head": ["项目", "数值", "同比"], "rows": [["业务一", "86", "+12%"], ["业务二", "42", "+19%"], ["业务三", "58", "+8%"]]},
    "doc_title": "关于下一阶段工作的说明",
    "doc_excerpt": "下一阶段，团队将围绕核心目标推进结构调整，把客户价值、执行效率与风险控制作为三项关键指标。",
    "doc_pullquote": "稳健不是保守，而是把长期回报放在短期波动之前。",
    "footer": "演示数据 · 仅用于配色效果展示",
}

FALLBACK_WEB_DEMO = {
    "brand": "示例品牌",
    "brand_short": "SAMPLE",
    "nav": ["首页", "产品", "案例", "关于"],
    "eyebrow": "2026 年度发布",
    "headline": "把复杂的事，做得清楚。",
    "sub": "为团队提供稳定、清晰、可持续的产品与服务。",
    "cta": "开始了解",
    "cta2": "联系我们",
    "stats": [
        {"k": "2.4 万亿", "v": "管理规模"},
        {"k": "18%", "v": "同比增长"},
        {"k": "AA+", "v": "信用评级"},
    ],
    "cards": [
        {"title": "核心业务", "body": "以长期价值为导向，提供稳定可靠的核心服务。"},
        {"title": "专业支持", "body": "由经验丰富的团队提供从规划到落地的完整支持。"},
        {"title": "持续创新", "body": "在既有基础上迭代方法，让效率与质量同时提升。"},
    ],
    "table": {"head": ["板块", "营收", "占比"], "rows": [["板块一", "86.2", "46%"], ["板块二", "41.7", "22%"], ["板块三", "58.0", "32%"]]},
    "note": "示例界面 · 仅用于色卡效果演示",
}

GRAIN_URI = (
    "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='180' height='180'%3E"
    "%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='2' stitchTiles='stitch'/%3E"
    "%3CfeColorMatrix type='saturate' values='0'/%3E%3C/filter%3E"
    "%3Crect width='180' height='180' filter='url(%23n)' opacity='0.045'/%3E%3C/svg%3E\")"
)

CARD_CSS = """
:root{
  --paper:#F2EEE5; --paper2:#FAF7F0; --a-ink:#17150F; --a-muted:#6C6455;
  --a-line:#CFC7B6; --a-red:#B0472E; --a-blue:#24425F;
  --serif:"Noto Serif CJK SC","Source Han Serif SC","Songti SC",Georgia,serif;
  --sans:"Noto Sans CJK SC","Source Han Sans SC","PingFang SC","Microsoft YaHei",sans-serif;
  --mono:"JetBrains Mono","SFMono-Regular",Consolas,"Liberation Mono",monospace;
}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--paper);color:var(--a-ink);font-family:var(--sans);font-size:15px;line-height:1.6}
a{color:inherit;text-decoration:none}
button{font:inherit;color:inherit;background:none;border:0;cursor:pointer}
img{max-width:100%}
.grain{position:fixed;inset:0;z-index:120;pointer-events:none;background-image:__GRAIN__;mix-blend-mode:multiply}
.topbar{position:sticky;top:0;z-index:30;display:flex;align-items:center;gap:18px;padding:13px 32px;background:var(--paper);border-bottom:1px solid var(--a-line)}
.brand{font-family:var(--serif);font-weight:700;font-size:18px;letter-spacing:.04em}
.brand small{font-family:var(--mono);font-size:9px;font-weight:400;letter-spacing:.22em;color:var(--a-muted);margin-left:7px}
.topmeta{font-family:var(--mono);font-size:10px;letter-spacing:.14em;color:var(--a-muted)}
.topright{margin-left:auto;display:flex;align-items:center;gap:20px;font-size:11px;color:var(--a-muted)}
.topright a:hover{color:var(--a-ink)}
.topright .xlink{color:var(--ui-rule)}
.spine{display:flex;height:7px}
.spine i{display:block;height:100%}
main{max-width:1200px;margin:0 auto;padding:0 32px 72px}
.hero{display:grid;grid-template-columns:minmax(0,1fr) 260px;gap:48px;padding:52px 0 34px;border-bottom:1px solid var(--a-line)}
.eyebrow{display:flex;align-items:center;gap:8px;font-family:var(--mono);font-size:10px;letter-spacing:.16em;text-transform:uppercase;color:var(--a-muted)}
.dot{width:8px;height:8px;display:inline-block}
h1{font-family:var(--serif);font-size:clamp(38px,4.6vw,62px);line-height:1.08;font-weight:600;margin:16px 0 8px;letter-spacing:-.012em}
h1 em{display:block;font-family:var(--serif);font-size:17px;font-weight:400;font-style:italic;letter-spacing:.03em;color:var(--a-muted);margin-top:10px}
.desc{max-width:680px;margin:16px 0 0;font-size:15px;line-height:1.9}
.intro-note{max-width:680px;margin:13px 0 0;padding-left:12px;border-left:2px solid var(--ui-rule);font-size:11.5px;line-height:1.8;color:var(--a-muted)}
.tags{display:flex;flex-wrap:wrap;gap:6px;margin-top:20px}
.tag{border:1px solid var(--a-line);padding:4px 8px;font-family:var(--mono);font-size:10px;letter-spacing:.04em;color:var(--a-muted);background:transparent}
.tag.mood{border-color:var(--ui-rule);color:var(--ui-rule)}
.tag.key::before{content:"#";margin-right:2px;color:var(--ui-rule)}
.hero-side{border-left:1px solid var(--a-line);padding-left:24px;display:flex;flex-direction:column;justify-content:space-between;gap:24px}
.bigno{font-family:var(--serif);font-size:92px;line-height:.85;font-weight:600;color:var(--ui-rule);letter-spacing:-.02em}
.meta-list{font-family:var(--mono);font-size:10px;line-height:1.95;letter-spacing:.06em;color:var(--a-muted)}
.meta-list b{display:block;color:var(--a-ink);font-weight:500}
.swatch-head{display:flex;justify-content:space-between;gap:16px;padding:13px 0 8px;font-family:var(--mono);font-size:8px;letter-spacing:.1em;color:var(--a-muted);border-bottom:1px solid var(--a-line)}
.swatches{display:grid;grid-template-columns:repeat(7,1fr);border-bottom:1px solid var(--a-line)}
.states{padding:30px 0;border-bottom:1px solid var(--a-line)}
.states-head{display:flex;justify-content:space-between;align-items:baseline;gap:16px;margin-bottom:10px}
.states-head .hint{font-family:var(--mono);font-size:8px;letter-spacing:.05em;color:var(--a-muted)}
.state-grid{display:grid;grid-template-columns:repeat(8,1fr);gap:6px}
.state{margin:0;border:1px solid var(--a-line);background:var(--paper2);cursor:copy;min-width:0}
.state .c{height:56px;position:relative;box-shadow:inset 0 0 0 1px rgba(0,0,0,.06)}
.state .hex{position:absolute;left:5px;bottom:4px;font-family:var(--mono);font-size:8px;letter-spacing:.02em}
.state figcaption{padding:5px 6px 6px;min-height:34px}
.state figcaption b{display:block;font-size:8.5px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.state figcaption span{display:block;font-family:var(--mono);font-size:7px;color:var(--a-muted);margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.state-note{margin:10px 0 0;font-size:10px;line-height:1.8;color:var(--a-muted)}
.state-note b{color:var(--a-ink);font-weight:500}
.shared-mini{padding:26px 0;border-bottom:1px solid var(--a-line)}
.shared-mini-row{display:grid;grid-template-columns:1.2fr .8fr;gap:14px;align-items:stretch}
.mini-fns{display:grid;grid-template-columns:repeat(4,1fr);gap:6px}
.mini-fn{border:1px solid var(--a-line);background:var(--paper2);min-width:0}
.mini-fn .bar{height:30px;display:flex;align-items:center;padding:0 7px;font-size:8px;font-weight:600}
.mini-fn .soft{height:28px;display:flex;align-items:center;padding:0 7px;font-size:8px;border-top:1px solid}
.mini-neutral-wrap{border:1px solid var(--a-line);background:var(--paper2);padding:6px;display:flex;flex-direction:column;justify-content:space-between}
.mini-neutral{display:flex;height:44px;gap:1px}
.mini-neutral i{flex:1;display:block}
.mini-neutral-lab{font-family:var(--mono);font-size:7px;letter-spacing:.06em;color:var(--a-muted);margin-top:5px;text-align:right}
.shared-mini .state-note a{color:var(--ui-rule)}
.sw{margin:0;cursor:copy;min-width:0}
.sw .chip{height:150px;position:relative;box-shadow:inset 0 0 0 1px rgba(0,0,0,.07);transition:height .18s ease}
.sw:hover .chip{height:160px}
.sw .hex{position:absolute;left:10px;bottom:7px;font-family:var(--mono);font-size:10px;letter-spacing:.04em}
.sw .cap{padding:9px 10px 18px;border-right:1px solid var(--a-line);min-height:66px}
.sw:last-child .cap{border-right:0}
.sw .cap b{display:block;font-size:12px;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.sw .cap span{display:block;font-family:var(--mono);font-size:8.5px;color:var(--a-muted);margin-top:3px;letter-spacing:.05em}
.meta{display:grid;grid-template-columns:minmax(0,1.55fr) minmax(0,.85fr);gap:44px;padding:40px 0;border-bottom:1px solid var(--a-line)}
.sec-title{font-family:var(--mono);font-size:10px;letter-spacing:.18em;color:var(--a-muted);margin:0 0 14px;text-transform:uppercase}
table.tokens{width:100%;border-collapse:collapse}
.tokens th{text-align:left;padding:0 8px 7px 0;font-family:var(--mono);font-size:8.5px;font-weight:400;letter-spacing:.1em;color:var(--a-muted);border-bottom:1px solid var(--a-ink)}
.tokens td{border-top:1px solid var(--a-line);padding:8px 8px 8px 0;vertical-align:middle;font-size:11.5px}
.tokens tr:first-child td{border-top:0}
.tokens td.mini{padding-right:10px;width:16px}
.tokens td.mini i{display:block;width:14px;height:14px;box-shadow:inset 0 0 0 1px rgba(0,0,0,.12)}
.tokens td.role{font-family:var(--mono);font-size:9px;letter-spacing:.08em;color:var(--ui-rule);white-space:nowrap;width:64px}
.tokens td.nm b{display:block;font-weight:600}
.tokens td.nm span{display:block;color:var(--a-muted);font-size:9.5px;margin-top:1px}
.tokens td.hx{font-family:var(--mono);font-size:10px;white-space:nowrap;text-align:right;padding-right:14px}
.tokens td.hx b{font-weight:500}
.tokens td.hx span{display:block;color:var(--a-muted);font-size:8px;margin-top:2px}
.aside{padding-top:2px}
.prop{margin-bottom:28px}
.propbar{display:flex;height:13px;margin:9px 0 7px;box-shadow:inset 0 0 0 1px rgba(0,0,0,.08)}
.propbar i{display:block}
.propbar .p-bg{width:60%;background:var(--p-bg)}
.propbar .p-pr{width:30%;background:var(--p-primary)}
.propbar .p-ac{width:10%;background:var(--p-accent)}
.proplabel{font-family:var(--mono);font-size:8.5px;color:var(--a-muted);letter-spacing:.04em;line-height:1.7}
.conrow{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:7px 0;border-top:1px solid var(--a-line);font-size:10.5px}
.conrow:first-of-type{border-top:1px solid var(--a-line)}
.conrow span{color:var(--a-muted)}
.conrow b{font-family:var(--mono);font-weight:500;font-size:10px}
.grade{font-family:var(--mono);font-size:8px;border:1px solid currentColor;padding:0 3px;margin-left:6px;letter-spacing:.04em}
.g-ok{color:#2F6047}
.g-warn{color:#9A5B1F}
.g-bad{color:#9E2B25}
.demo{padding:44px 0 40px;border-bottom:1px solid var(--a-line)}
.demo-head{display:flex;align-items:flex-end;justify-content:space-between;gap:20px;margin-bottom:18px}
.demo-head h2{font-family:var(--serif);font-size:27px;font-weight:600;margin:0;letter-spacing:-.01em}
.demo-head p{margin:0;font-family:var(--mono);font-size:9px;letter-spacing:.06em;color:var(--a-muted);text-align:right}
.demo-mat{background:var(--paper2);border:1px solid var(--a-line);padding:22px;overflow:hidden}
.frame-label{display:flex;justify-content:space-between;font-family:var(--mono);font-size:8.5px;letter-spacing:.1em;color:var(--a-muted);margin:0 0 7px}
.frame-label + .frame-label{margin-top:26px}
.slide{background:var(--p-bg);color:var(--p-ink);display:flex;flex-direction:column;padding:30px 38px 20px;position:relative;aspect-ratio:16/9;overflow:hidden;max-width:1000px;margin:0 auto}
.slide::before{content:"";position:absolute;left:0;top:0;width:100%;height:5px;background:var(--p-primary)}
.s-top{display:flex;justify-content:space-between;gap:16px;font-family:var(--mono);font-size:8px;letter-spacing:.11em;color:var(--p-muted);border-bottom:1px solid var(--p-line);padding-bottom:8px}
.slide h2{font-family:var(--demo-display);font-size:clamp(24px,2.9vw,38px);line-height:1.16;margin:12px 0 3px;font-weight:600;letter-spacing:-.01em}
.s-sub{color:var(--p-muted);font-size:12px;margin:0 0 15px}
.s-body{display:grid;grid-template-columns:minmax(0,.9fr) minmax(0,1.1fr);gap:30px;flex:1;min-height:0;margin-bottom:8px}
.s-left{display:flex;flex-direction:column;justify-content:flex-start;gap:16px;min-height:0}
.s-bullets{margin:0;padding:0;list-style:none;counter-reset:b;align-self:start}
.s-bullets li{counter-increment:b;position:relative;padding:10px 0 10px 25px;border-top:1px solid var(--p-line);font-size:12px;line-height:1.6}
.s-bullets li:first-child{border-top:0;padding-top:2px}
.s-bullets li::before{content:counter(b,decimal-leading-zero);position:absolute;left:0;top:11px;font-family:var(--mono);font-size:8px;color:var(--p-accent)}
.s-bullets li:first-child::before{top:3px}
.s-take{margin:0;border-left:2px solid var(--p-accent);padding:1px 0 1px 12px}
.s-take span{display:block;font-family:var(--mono);font-size:7px;letter-spacing:.12em;color:var(--p-accent);margin-bottom:3px}
.s-take p{font-family:var(--demo-display);font-style:italic;font-size:11.5px;line-height:1.65;color:var(--p-primary);margin:0}
.s-chart{margin:0;background:var(--p-tint);border:1px solid var(--p-line);padding:11px 14px 9px;display:flex;flex-direction:column;align-self:start;flex:0 0 auto}
.s-chart figcaption{display:flex;justify-content:space-between;gap:10px;font-size:10px;color:var(--p-ink)}
.s-chart figcaption em{font-style:normal;font-family:var(--mono);font-size:8px;color:var(--p-muted)}
.plot{position:relative;height:176px;margin-top:12px;flex:0 0 176px;padding-top:12px}
.grid{position:absolute;inset:12px 0 18px 0;background:repeating-linear-gradient(to top,var(--p-line) 0 1px,transparent 1px 25%)}
.groups{position:absolute;inset:12px 0 18px 0;display:flex;gap:14px}
.group{flex:1;position:relative;min-width:0}
.bars{display:flex;align-items:flex-end;gap:4px;height:100%}
.bar{flex:1;position:relative;height:calc(var(--h) * 1%);min-height:2px;background:var(--p-c1)}
.bar.s2{background:var(--p-c2)}
.bar b{position:absolute;top:-10px;left:50%;transform:translateX(-50%);font-family:var(--mono);font-size:7px;font-weight:400;color:var(--p-muted);white-space:nowrap}
.g-label{position:absolute;bottom:-15px;left:0;width:100%;text-align:center;font-family:var(--mono);font-size:7px;color:var(--p-muted)}
.s-legend{display:flex;flex-wrap:wrap;gap:12px;margin-top:8px;font-family:var(--mono);font-size:7.5px;color:var(--p-muted)}
.s-legend span{display:flex;align-items:center;gap:4px}
.s-legend i{width:6px;height:6px;display:inline-block}
.s-table{width:100%;border-collapse:collapse;font-size:10.5px;margin-top:0}
.s-table th{text-align:left;padding:4px 8px 4px 0;border-bottom:1px solid var(--p-ink);font-family:var(--mono);font-size:8px;font-weight:400;letter-spacing:.08em;color:var(--p-muted)}
.s-table td{padding:6px 8px 6px 0;border-bottom:1px solid var(--p-line)}
.s-table td:first-child{font-weight:600}
.s-foot{display:flex;justify-content:space-between;gap:16px;margin-top:8px;font-family:var(--mono);font-size:7px;color:var(--p-muted);letter-spacing:.04em}
.doc-wrap{display:flex;justify-content:center;margin-top:26px}
.doc{background:var(--p-surface);border:1px solid var(--p-line);width:min(660px,100%);padding:36px 44px 30px;color:var(--p-ink);position:relative;box-shadow:0 1px 0 rgba(0,0,0,.03)}
.doc-top{display:flex;justify-content:space-between;gap:16px;font-family:var(--mono);font-size:7.5px;letter-spacing:.12em;color:var(--p-muted);border-bottom:1px solid var(--p-line);padding-bottom:9px}
.doc h3{font-family:var(--demo-display);font-size:21px;line-height:1.35;margin:16px 0 10px;font-weight:600}
.doc p{font-size:10.5px;line-height:1.95;margin:0 0 10px}
.doc blockquote{margin:12px 0 14px;padding:6px 0 6px 13px;border-left:2px solid var(--p-accent);font-family:var(--demo-display);font-style:italic;font-size:12px;line-height:1.7;color:var(--p-primary)}
.doc-points{display:grid;grid-template-columns:1fr 1fr;gap:12px;border-top:1px solid var(--p-line);padding-top:11px;margin-top:4px}
.doc-points div{font-size:8.5px;line-height:1.6;color:var(--p-muted)}
.doc-points b{display:block;font-size:9.5px;color:var(--p-ink);margin-bottom:1px}
.doc-foot{display:flex;justify-content:space-between;margin-top:18px;padding-top:8px;border-top:1px solid var(--p-line);font-family:var(--mono);font-size:7px;color:var(--p-muted)}
.browser{border:1px solid var(--p-line);background:var(--p-bg);color:var(--p-ink);overflow:hidden}
.bbar{display:flex;align-items:center;gap:8px;padding:7px 12px;background:var(--p-surface);border-bottom:1px solid var(--p-line)}
.bbar .dots i{display:inline-block;width:6px;height:6px;border-radius:50%;background:var(--p-muted);opacity:.45;margin-right:4px}
.bbar .url{margin:0 auto;min-width:240px;text-align:center;padding:2px 12px;background:var(--p-bg);border:1px solid var(--p-line);font-family:var(--mono);font-size:7.5px;color:var(--p-muted)}
.site{padding:0 34px}
.snav{display:flex;align-items:center;justify-content:space-between;gap:20px;padding:15px 0;border-bottom:1px solid var(--p-line)}
.sbrand{display:flex;align-items:center;gap:9px}
.smark{width:24px;height:24px;display:flex;align-items:center;justify-content:center;background:var(--p-primary);color:var(--p-on-primary);font-family:var(--mono);font-size:10px;font-weight:600}
.sname{font-family:var(--demo-display);font-size:13px;font-weight:600;letter-spacing:.01em}
.snavlinks{display:flex;gap:18px;font-size:8.5px;color:var(--p-muted)}
.snav .btn-p{padding:6px 11px;font-size:8px}
.whero{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,.75fr);gap:36px;padding:34px 0 26px}
.wkicker{font-family:var(--mono);font-size:8px;letter-spacing:.16em;text-transform:uppercase;color:var(--p-primary)}
.whero h1{font-family:var(--demo-display);font-size:clamp(24px,3vw,38px);line-height:1.16;margin:10px 0 11px;font-weight:600;letter-spacing:-.012em;color:var(--p-ink)}
.wsub{max-width:430px;font-size:11px;line-height:1.8;color:var(--p-muted);margin:0}
.wactions{display:flex;flex-wrap:wrap;gap:9px;margin-top:17px}
.btn-p{display:inline-block;background:var(--p-primary);color:var(--p-on-primary);padding:8px 14px;font-size:9px;letter-spacing:.03em}
.btn-g{display:inline-block;border:1px solid var(--p-line);color:var(--p-ink);padding:8px 14px;font-size:9px;letter-spacing:.03em}
.hero-card{background:var(--p-tint);border:1px solid var(--p-line);padding:16px;display:flex;flex-direction:column;justify-content:space-between;min-height:180px}
.hero-card .k{font-family:var(--mono);font-size:7px;letter-spacing:.1em;color:var(--p-muted)}
.hero-card .big{font-family:var(--demo-display);font-size:29px;line-height:1;color:var(--p-hero-num);margin:5px 0 2px}
.hero-card .cap{font-size:8.5px;color:var(--p-muted)}
.spark{display:flex;align-items:flex-end;gap:3px;height:42px;margin-top:13px}
.spark i{flex:1;background:var(--p-c1)}
.spark i:nth-child(2){background:var(--p-c2)}
.spark i:nth-child(3){background:var(--p-c3)}
.spark i:nth-child(4){background:var(--p-c4)}
.spark i:nth-child(5){background:var(--p-c1)}
.wstats{display:grid;grid-template-columns:repeat(3,1fr);border-top:1px solid var(--p-line);border-bottom:1px solid var(--p-line)}
.wstat{padding:14px 0 14px 18px;border-right:1px solid var(--p-line)}
.wstat:first-child{padding-left:0}
.wstat:last-child{border-right:0}
.wstat b{display:block;font-family:var(--demo-display);font-size:22px;line-height:1.2;font-weight:600}
.wstat span{display:block;font-size:8px;letter-spacing:.04em;color:var(--p-muted);margin-top:2px}
.wcards{display:grid;grid-template-columns:repeat(3,1fr);gap:13px;padding:22px 0}
.wcard{position:relative;background:var(--p-surface);border:1px solid var(--p-line);padding:16px 15px 15px}
.wcard::before{content:"";position:absolute;top:0;left:0;width:26px;height:1px;background:var(--p-accent);box-shadow:0 0 0 1.5px var(--p-accent)}
.wcard h3{font-family:var(--demo-display);font-size:14px;margin:7px 0 5px;font-weight:600}
.wcard p{font-size:9px;line-height:1.7;color:var(--p-muted);margin:0}
.wtablewrap{display:grid;grid-template-columns:minmax(0,.8fr) minmax(0,1.2fr);gap:28px;align-items:start;padding:6px 0 24px}
.wtablewrap h4{font-family:var(--demo-display);font-size:14px;margin:0 0 5px}
.wtablewrap p{font-size:8.5px;line-height:1.7;color:var(--p-muted);margin:0}
.wtable{width:100%;border-collapse:collapse;font-size:9px}
.wtable th{text-align:left;padding:0 0 5px;border-bottom:1px solid var(--p-ink);font-family:var(--mono);font-size:7px;font-weight:400;letter-spacing:.08em;color:var(--p-muted)}
.wtable td{padding:6px 0;border-bottom:1px solid var(--p-line)}
.wtable td:first-child{font-weight:600}
.wtable td:not(:first-child){text-align:right;font-family:var(--mono);font-size:8px}
.sitefoot{display:flex;justify-content:space-between;gap:16px;padding:11px 0;border-top:1px solid var(--p-line);font-family:var(--mono);font-size:7px;letter-spacing:.04em;color:var(--p-muted)}
.strip{display:grid;grid-template-columns:1.15fr .85fr;gap:40px;padding:34px 0;border-bottom:1px solid var(--a-line)}
.series-row{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-top:2px}
.series-row figure{margin:0;border:1px solid var(--a-line);background:var(--paper2)}
.series-row .sc{height:64px;box-shadow:inset 0 0 0 1px rgba(0,0,0,.05)}
.series-row figcaption{padding:7px 8px;font-size:9px;line-height:1.45}
.series-row figcaption b{display:block;font-weight:600}
.series-row figcaption span{font-family:var(--mono);font-size:8px;color:var(--a-muted)}
.tips{display:grid;gap:20px}
.tip{border-top:1px solid var(--a-line);padding-top:12px}
.tip h3{font-family:var(--mono);font-size:9px;letter-spacing:.14em;color:var(--a-muted);margin:0 0 7px;font-weight:400;text-transform:uppercase}
.tip p,.tip li{font-size:11px;line-height:1.75;margin:0}
.tip ul{margin:0;padding-left:16px}
.tip li + li{margin-top:4px}
.code{display:grid;grid-template-columns:minmax(0,.6fr) minmax(0,1.4fr);gap:40px;padding:36px 0;border-bottom:1px solid var(--a-line)}
.codebox{background:#191712;color:#E9E2D2;padding:20px 22px;position:relative;overflow:auto}
.codebox pre{margin:0;font-family:var(--mono);font-size:10.5px;line-height:1.85;white-space:pre;color:#E9E2D2}
.codebox .copybtn{position:absolute;top:10px;right:10px;border:1px solid #5B5547;color:#D8D0BE;font-size:9px;padding:4px 8px;background:#191712}
.codebox .copybtn:hover{border-color:#E9E2D2}
.codehead{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:10px}
.codehead h3{font-family:var(--mono);font-size:9px;letter-spacing:.14em;color:var(--a-muted);font-weight:400;margin:0;text-transform:uppercase}
.refs{padding:30px 0;border-bottom:1px solid var(--a-line)}
.refs ul{list-style:none;margin:8px 0 0;padding:0}
.refs li{display:flex;align-items:baseline;gap:12px;padding:7px 0;border-top:1px solid var(--a-line);font-size:11px}
.refs li span.ri{font-family:var(--mono);font-size:8px;color:var(--a-muted);min-width:92px}
.refs li a{border-bottom:1px solid transparent}
.refs li a:hover{border-bottom-color:var(--a-ink)}
.refs li em{font-style:normal;font-family:var(--mono);font-size:8px;color:var(--a-muted);margin-left:auto;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pager{display:flex;justify-content:space-between;gap:20px;padding:26px 0 0}
.pager a{display:flex;flex-direction:column;gap:3px;font-size:12px;max-width:46%}
.pager a span{font-family:var(--mono);font-size:8px;letter-spacing:.1em;color:var(--a-muted)}
.pager a:hover b{color:var(--ui-rule)}
.pager .next{text-align:right;margin-left:auto}
.pager b{font-family:var(--serif);font-weight:600;font-size:15px}
.sitefoot-main{border-top:1px solid var(--a-line);padding:22px 32px;display:flex;justify-content:space-between;gap:20px;font-family:var(--mono);font-size:9px;letter-spacing:.05em;color:var(--a-muted)}
.toast{position:fixed;left:50%;bottom:26px;transform:translate(-50%,14px);background:var(--a-ink);color:var(--paper);padding:8px 16px;font-size:11px;opacity:0;pointer-events:none;transition:opacity .2s,transform .2s;z-index:200;letter-spacing:.04em}
.toast.on{opacity:1;transform:translate(-50%,0)}
.voice-serif{--demo-display:var(--serif)}
.voice-sans{--demo-display:var(--sans)}
a:focus-visible,button:focus-visible,input:focus-visible,textarea:focus-visible,summary:focus-visible{outline:2px solid var(--a-red);outline-offset:2px}
.voice-mono{--demo-display:var(--sans)}
.voice-mono .wkicker,.voice-mono .s-top,.voice-mono .frame-label,.voice-mono .hero-card .k{font-family:var(--mono)}
.voice-mono .wnavlinks,.voice-mono .wsub{letter-spacing:.01em}
@media (max-width:980px){
  .hero{grid-template-columns:1fr;gap:26px}
  .hero-side{border-left:0;padding-left:0;border-top:1px solid var(--a-line);padding-top:18px;flex-direction:row;align-items:flex-end;flex-wrap:wrap}
  .bigno{font-size:64px}
  .meta{grid-template-columns:1fr;gap:28px}
  .strip,.code{grid-template-columns:1fr;gap:26px}
  .s-body{grid-template-columns:1fr 1fr;gap:20px}
}
@media (max-width:760px){
  .topbar{padding:11px 18px;gap:10px;flex-wrap:wrap}
  .topmeta{display:none}
  .topright{gap:12px;font-size:10px}
  main{padding:0 18px 56px}
  .swatches{grid-template-columns:repeat(3,1fr)}
  .state-grid{grid-template-columns:repeat(2,1fr)}
  .sw .cap{border-right:1px solid var(--a-line)}
  .sw:nth-child(3n) .cap{border-right:0}
  .sw:nth-child(n+4) .cap{border-top:1px solid var(--a-line)}
  .slide{padding:22px 22px 16px;aspect-ratio:auto;min-height:560px}
  .s-body{grid-template-columns:1fr;gap:18px}
  .s-bullets li{font-size:10px}
  .doc{padding:24px 22px 20px}
  .site{padding:0 18px}
  .snavlinks{display:none}
  .whero{grid-template-columns:1fr;gap:20px}
  .wstats{grid-template-columns:1fr;border-top:0}
  .wstat{border-right:0;border-top:1px solid var(--p-line);padding:10px 0}
  .wstat:first-child{border-top:0}
  .wcards{grid-template-columns:1fr}
  .wtablewrap{grid-template-columns:1fr;gap:14px}
  .demo-mat{padding:12px}
  .demo-head{flex-direction:column;align-items:flex-start;gap:6px}
  .demo-head p{text-align:left}
  .series-row{grid-template-columns:repeat(2,1fr)}
  .codebox pre{font-size:9.5px}
  .refs li em{display:none}
  .sitefoot-main{flex-direction:column;padding:18px}
}

/* ===== readability pass · 中文基线字号 ===== */
body{font-size:16px}
.topmeta{font-size:11px}
.topright{font-size:12px}
.eyebrow{font-size:10.5px}
.intro-note{font-size:13px;line-height:1.85}
.desc{font-size:16px;line-height:1.9}
.tag{font-size:11.5px;padding:5px 9px}
.swatch-head{font-size:10.5px}
.sw .cap{padding:10px 10px 18px;min-height:74px}
.sw .cap b{font-size:13px}
.sw .cap span{font-size:10.5px;line-height:1.5}
.sw .hex{font-size:11px}
.states-head .hint{font-size:10.5px}
.state .hex{font-size:10.5px}
.state figcaption{padding:6px 7px 7px;min-height:40px}
.state figcaption b{font-size:11px}
.state figcaption span{font-size:9.5px}
.state-note{font-size:12px;line-height:1.85}
.shared-mini .state-note{font-size:11.5px}
.mini-fn .bar,.mini-fn .soft{font-size:11px}
.mini-neutral-lab{font-size:9px}
.sec-title{font-size:11px}
.tokens th{font-size:9.5px}
.tokens td{font-size:13px;padding:10px 8px 10px 0}
.tokens td.role{font-size:10px}
.tokens td.nm b{font-size:13px}
.tokens td.nm span{font-size:11px;line-height:1.45;margin-top:2px}
.tokens td.hx{font-size:11.5px}
.tokens td.hx span{font-size:9.5px}
.proplabel{font-size:10.5px;line-height:1.8}
.conrow{font-size:12px;padding:8px 0}
.conrow b{font-size:11.5px}
.grade{font-size:9px}
.demo-head p{font-size:10.5px;line-height:1.75}
.frame-label{font-size:10.5px}
.s-top{font-size:10px}
.slide h2{font-size:clamp(28px,3.2vw,42px)}
.s-sub{font-size:14px;margin-bottom:16px}
.s-bullets li{font-size:14px;line-height:1.6;padding:9px 0 9px 27px}
.s-bullets li::before{font-size:10px;top:11px}
.s-bullets li:first-child::before{top:3px}
.s-take span{font-size:10.5px;margin-bottom:4px}
.s-take p{font-size:14px;line-height:1.7}
.s-chart figcaption{font-size:12px}
.s-chart figcaption em{font-size:10px}
.bar b{font-size:10px;top:-12px}
.g-label{font-size:10px;bottom:-16px}
.s-legend{font-size:10px;margin-top:10px}
.s-table{font-size:12px}
.s-table th{font-size:10px}
.s-table td{padding:6px 8px 6px 0}
.s-foot{font-size:10px}
.doc h3{font-size:25px}
.doc p{font-size:13px;line-height:1.95}
.doc blockquote{font-size:14px}
.doc-top,.doc-foot{font-size:10px}
.doc-points div{font-size:11px;line-height:1.65}
.doc-points b{font-size:12px}
.bbar .url{font-size:9.5px}
.sname{font-size:15px}
.snavlinks{font-size:12px}
.snav .btn-p{font-size:10px;padding:7px 12px}
.wkicker{font-size:9.5px}
.whero h1{font-size:clamp(30px,3.4vw,42px)}
.wsub{font-size:14px;line-height:1.85}
.btn-p,.btn-g{font-size:11px;padding:9px 15px}
.hero-card .k{font-size:9px}
.hero-card .cap{font-size:10.5px}
.wstat span{font-size:11px}
.wcard h3{font-size:16px}
.wcard p{font-size:13px;line-height:1.75}
.wtablewrap h4{font-size:16px}
.wtablewrap p{font-size:11.5px}
.wtable{font-size:12.5px}
.wtable th{font-size:10px}
.wtable td{padding:7px 0}
.wtable td:not(:first-child){font-size:12.5px}
.sitefoot{font-size:10px}
.series-row figcaption{font-size:11px}
.series-row figcaption span{font-size:9.5px}
.tip h3{font-size:10.5px}
.tip p,.tip li{font-size:12.5px}
.codehead h3{font-size:10.5px}
.codebox pre{font-size:12px;line-height:1.9}
.codebox .copybtn{font-size:10px}
.refs li{font-size:12.5px;line-height:1.7}
.refs li span.ri{font-size:10.5px}
.refs li em{font-size:9.5px}
.pager a{font-size:13px}
.pager a span{font-size:9.5px}
.sitefoot-main{font-size:10px}
.toast{font-size:12px}
@media (max-width:760px){
  .s-bullets li{font-size:13px}
  .codebox pre{font-size:11.5px}
}
"""

WEB_DEMO_EXTRA_CSS = """
.btn-p:hover{background:var(--p-primary-hover);color:var(--p-on-primary-hover)}
.btn-p:active{background:var(--p-primary-pressed);color:var(--p-on-primary-pressed)}
.btn-p:focus-visible,.btn-g:focus-visible,.wcard:focus-visible{outline:2px solid var(--p-focus-ring);outline-offset:2px}
.wcard:hover{border-color:var(--p-border-strong)}
.wtable tr:hover td{background:var(--p-surface-alt)}
"""

INDEX_CSS = """
:root{
  --paper:#F2EEE5; --paper2:#FAF7F0; --ink:#17150F; --muted:#6C6455;
  --line:#CFC7B6; --red:#B0472E; --blue:#24425F;
  --serif:"Noto Serif CJK SC","Source Han Serif SC","Songti SC",Georgia,serif;
  --sans:"Noto Sans CJK SC","Source Han Sans SC","PingFang SC","Microsoft YaHei",sans-serif;
  --mono:"JetBrains Mono","SFMono-Regular",Consolas,"Liberation Mono",monospace;
}
*{box-sizing:border-box}
html{scroll-behavior:smooth;-webkit-text-size-adjust:100%}
body{margin:0;background:var(--paper);color:var(--ink);font-family:var(--sans);font-size:15px;line-height:1.65}
a{color:inherit;text-decoration:none}
button{font:inherit;color:inherit;background:none;border:0;cursor:pointer}
.grain{position:fixed;inset:0;z-index:999;pointer-events:none;background-image:__GRAIN__;mix-blend-mode:multiply}
.wrap{width:min(1240px,calc(100% - 64px));margin:0 auto}
.topbar{position:sticky;top:0;z-index:40;background:var(--paper);border-bottom:1px solid var(--line)}
.topbar .wrap{display:flex;align-items:center;gap:26px;height:54px}
.brand{font-family:var(--serif);font-size:18px;font-weight:700;letter-spacing:.05em}
.brand small{font-family:var(--mono);font-size:9px;font-weight:400;letter-spacing:.24em;color:var(--muted);margin-left:7px}
.navlinks{display:flex;gap:22px;margin-left:auto;font-size:11px;color:var(--muted)}
.navlinks a:hover{color:var(--ink)}
.navlinks a.ai{color:var(--red)}
.hero{padding:66px 0 0}
.hero-grid{display:grid;grid-template-columns:minmax(0,1.45fr) minmax(0,.55fr);gap:48px;align-items:end}
.kicker{font-family:var(--mono);font-size:10px;letter-spacing:.2em;text-transform:uppercase;color:var(--red)}
.hero h1{font-family:var(--serif);font-size:clamp(52px,8.6vw,118px);line-height:.94;letter-spacing:-.025em;font-weight:600;margin:14px 0 18px}
.hero h1 em{font-style:normal;color:var(--red)}
.lede{max-width:600px;font-size:15.5px;line-height:1.85;color:var(--ink)}
.lede b{font-weight:600}
.hero-actions{display:flex;flex-wrap:wrap;gap:10px;margin-top:24px}
.btn{display:inline-flex;align-items:center;gap:8px;padding:9px 15px;font-size:11px;letter-spacing:.04em;border:1px solid var(--ink);transition:background .15s,color .15s,border-color .15s}
.btn.solid{background:var(--ink);color:var(--paper)}
.btn.solid:hover{background:var(--red);border-color:var(--red)}
.btn.line:hover{background:var(--ink);color:var(--paper)}
.hero-aside{border-left:1px solid var(--line);padding-left:26px;align-self:stretch;display:flex;flex-direction:column;justify-content:space-between;gap:20px}
.stats{display:grid;grid-template-columns:1fr 1fr;gap:16px 12px}
.stat b{display:block;font-family:var(--serif);font-size:36px;line-height:1;font-weight:600;letter-spacing:-.02em}
.stat span{display:block;font-family:var(--mono);font-size:9px;letter-spacing:.1em;color:var(--muted);margin-top:4px}
.hero-note{font-family:var(--mono);font-size:8.5px;line-height:1.8;letter-spacing:.05em;color:var(--muted);border-top:1px solid var(--line);padding-top:12px}
.hero-note b{color:var(--red);font-weight:400}
.spectrum{margin-top:44px;display:flex;gap:3px;height:52px}
.spectrum i{flex:1;display:block;position:relative;cursor:help;transition:transform .15s}
.spectrum i:hover{transform:translateY(-4px)}
.spectrum-meta{display:flex;justify-content:space-between;gap:16px;margin-top:7px;font-family:var(--mono);font-size:8px;letter-spacing:.09em;color:var(--muted)}
.manifesto{display:grid;grid-template-columns:repeat(3,1fr);gap:34px;border-top:1px solid var(--ink);margin-top:58px;padding-top:18px}
.manifesto article b{font-family:var(--mono);font-size:9px;letter-spacing:.1em;color:var(--red);font-weight:400}
.manifesto article h2{font-family:var(--serif);font-size:21px;line-height:1.35;font-weight:600;margin:8px 0 7px;letter-spacing:-.01em}
.manifesto article p{font-size:12px;line-height:1.8;color:var(--muted);margin:0}
.sec{padding:78px 0 0}
.sec-head{display:flex;align-items:flex-end;justify-content:space-between;gap:30px;border-bottom:1px solid var(--ink);padding-bottom:14px}
.sec-head h2{font-family:var(--serif);font-size:clamp(30px,4vw,44px);line-height:1.05;font-weight:600;letter-spacing:-.015em;margin:6px 0 0}
.sec-head .sub{max-width:430px;font-size:12px;line-height:1.8;color:var(--muted);margin:0}
.ai-panel{background:#17150F;color:#EDE6D6;margin-top:78px;padding:48px 0 44px;position:relative;border-top:3px solid var(--red)}
.ai-panel::after{content:"";position:absolute;left:0;bottom:0;width:100%;height:1px;background:#3A352B}
.ai-inner{width:min(1240px,calc(100% - 64px));margin:0 auto}
.ai-head{display:flex;align-items:flex-end;justify-content:space-between;gap:30px}
.ai-head .kicker{color:#C8755A}
.ai-head h2{font-family:var(--serif);font-size:clamp(30px,4vw,44px);line-height:1.08;font-weight:600;margin:8px 0 0;letter-spacing:-.015em}
.ai-head p{max-width:420px;font-size:11.5px;line-height:1.85;color:#A79E8C;margin:0}
.ai-steps{display:grid;grid-template-columns:repeat(3,1fr);gap:0;margin:34px 0 30px;border-top:1px solid #3A352B}
.ai-step{padding:16px 22px 2px 0;border-right:1px solid #3A352B}
.ai-step:last-child{border-right:0}
.ai-step b{font-family:var(--mono);font-size:9px;color:#C8755A;font-weight:400;letter-spacing:.1em}
.ai-step h3{font-family:var(--serif);font-size:16px;font-weight:600;margin:6px 0 4px}
.ai-step p{font-size:10.5px;line-height:1.75;color:#A79E8C;margin:0}
.prompt-card{background:#0D0C09;border:1px solid #383227;position:relative}
.prompt-head{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 14px;border-bottom:1px solid #383227;font-family:var(--mono);font-size:8.5px;letter-spacing:.12em;color:#A79E8C}
.prompt-head button{border:1px solid #5B5547;padding:4px 9px;font-size:8.5px;letter-spacing:.06em;color:#E3DACA;transition:.15s}
.prompt-head button:hover{background:#E3DACA;color:#17150F;border-color:#E3DACA}
.prompt-card pre{margin:0;padding:18px 20px;max-height:460px;overflow:auto;font-family:var(--mono);font-size:11px;line-height:1.85;color:#E7DFCF;white-space:pre-wrap}
.prompt-sub{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:8px 14px;border-bottom:1px solid #383227;font-family:var(--mono);font-size:8.5px;letter-spacing:.1em;color:#A79E8C}
.prompt-sub button{border:1px solid #5B5547;padding:3px 8px;font-size:8.5px;letter-spacing:.06em;color:#E3DACA}
.prompt-sub button:hover{background:#E3DACA;color:#17150F;border-color:#E3DACA}
.prompt-card + details{margin-top:10px;border:1px solid #383227;background:#14120D}
.prompt-card + details summary{cursor:pointer;padding:10px 14px;font-family:var(--mono);font-size:9px;letter-spacing:.06em;color:#C9C0AE;list-style:none}
.prompt-card + details summary::-webkit-details-marker{display:none}
.prompt-card + details summary::after{content:"+";float:right;color:#C8755A}
.prompt-card + details[open] summary::after{content:"−"}
.prompt-card + details pre{margin:0;padding:0 20px 18px;font-family:var(--mono);font-size:10.5px;line-height:1.8;color:#B9B09E;white-space:pre-wrap;max-height:300px;overflow:auto}
.ai-data{display:flex;flex-wrap:wrap;align-items:center;gap:10px 18px;margin-top:22px;font-family:var(--mono);font-size:9px;color:#A79E8C}
.ai-data code{background:#242019;border:1px solid #383227;padding:2px 6px;color:#E3DACA;font-size:9px}
.ai-data a{border-bottom:1px solid #6A6250;padding-bottom:1px;color:#E3DACA}
.ai-data a:hover{border-color:#E3DACA}
.ai-data .sep{color:#4D473A}
.matcher-box{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:16px;align-items:start;margin-top:24px}
.mtextarea{width:100%;min-height:104px;resize:vertical;border:1px solid var(--line);background:var(--paper2);padding:14px 16px;font-family:var(--sans);font-size:13.5px;line-height:1.75;color:var(--ink);outline:none}
.mtextarea:focus{border-color:var(--ink)}
.mbtn{align-self:start;height:104px;padding:0 24px;background:var(--ink);color:var(--paper);font-size:11px;letter-spacing:.06em;white-space:nowrap;border:1px solid var(--ink);transition:.15s}
.mbtn:hover{background:var(--red);border-color:var(--red)}
.examples{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}
.ex{font-size:10px;color:var(--muted);border:1px solid var(--line);padding:4px 8px;background:transparent}
.ex:hover{color:var(--ink);border-color:var(--ink)}
.match-note{font-family:var(--mono);font-size:8.5px;letter-spacing:.04em;color:var(--muted);margin-top:12px;line-height:1.8}
.match-results{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin-top:22px}
.match{border:1px solid var(--line);background:var(--paper2);display:flex;flex-direction:column}
.match-top{display:flex;gap:0;height:44px}
.match-top i{flex:1;display:block}
.match-body{padding:13px 14px 12px;display:flex;flex-direction:column;flex:1}
.match-rank{font-family:var(--mono);font-size:8px;letter-spacing:.1em;color:var(--red)}
.match-kicker{font-family:var(--mono);font-size:8px;letter-spacing:.08em;color:var(--muted);margin-top:3px}
.match h3{font-family:var(--serif);font-size:19px;line-height:1.3;margin:4px 0 6px;font-weight:600}
.match h3 a:hover{color:var(--red)}
.match-why{display:flex;flex-wrap:wrap;gap:4px;margin:0 0 7px}
.match-why span{font-family:var(--mono);font-size:7.5px;border:1px solid var(--line);padding:1px 5px;color:var(--muted)}
.match p{font-size:10.5px;line-height:1.7;color:var(--muted);margin:0;flex:1}
.match-foot{display:flex;justify-content:space-between;gap:10px;margin-top:9px;padding-top:7px;border-top:1px solid var(--line);font-family:var(--mono);font-size:8px;color:var(--muted)}
.match-empty{border:1px dashed var(--line);padding:28px;font-size:12px;color:var(--muted);grid-column:1/-1}
.controls{display:flex;flex-wrap:wrap;align-items:center;gap:14px;margin:24px 0 14px}
.seg{display:flex;border:1px solid var(--ink)}
.seg button{padding:6px 12px;font-size:10px;letter-spacing:.04em;border-right:1px solid var(--line);color:var(--muted)}
.seg button:last-child{border-right:0}
.seg button.on{background:var(--ink);color:var(--paper)}
.groups{display:flex;flex-wrap:wrap;gap:5px}
.groups button{font-size:9.5px;color:var(--muted);border:1px solid var(--line);padding:3px 7px}
.groups button.on{border-color:var(--ink);color:var(--ink);background:var(--paper2)}
.search{margin-left:auto;display:flex;align-items:center;border-bottom:1px solid var(--ink);min-width:260px}
.search input{border:0;background:transparent;outline:none;padding:6px 0;font-family:var(--sans);font-size:12px;color:var(--ink);width:100%}
.search span{font-family:var(--mono);font-size:8px;color:var(--muted);letter-spacing:.06em;margin-left:8px;white-space:nowrap}
.countline{display:flex;justify-content:space-between;gap:16px;font-family:var(--mono);font-size:8.5px;letter-spacing:.06em;color:var(--muted);margin-bottom:12px}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:18px}
.pcard{background:var(--paper2);border:1px solid var(--line);transition:transform .16s,border-color .16s;break-inside:avoid}
.pcard:hover{transform:translateY(-2px);border-color:var(--ink)}
.pcard[hidden]{display:none}
.no-results{grid-column:1/-1;border:1px dashed var(--line);padding:30px;font-size:12px;color:var(--muted);background:var(--paper2)}
.pstrip{display:flex;height:58px}
.pstrip i{flex:1;display:block}
.pbody{padding:11px 12px 10px}
.pmeta{display:flex;justify-content:space-between;gap:10px;font-family:var(--mono);font-size:7.5px;letter-spacing:.08em;color:var(--muted)}
.pcard h3{font-family:var(--serif);font-size:20px;line-height:1.3;font-weight:600;margin:5px 0 3px}
.pcard h3 em{font-style:normal;font-family:var(--mono);font-size:7.5px;color:var(--muted);letter-spacing:.04em;margin-left:6px}
.pcard .pk{font-size:10px;line-height:1.65;color:var(--muted);margin:0;height:33px;overflow:hidden}
.pfoot{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-top:9px;padding-top:7px;border-top:1px solid var(--line);font-family:var(--mono);font-size:8px;color:var(--muted)}
.pfoot .arrow{color:var(--red);font-size:11px}
.shared-board{display:grid;gap:14px;margin-top:24px}
.fn-row{border:1px solid var(--line);background:var(--paper2);padding:16px 18px}
.fn-row.dark{background:#1D1B17;color:#F2F1EB;border-color:#34312C}
.fn-row-head{display:flex;justify-content:space-between;gap:16px;font-family:var(--mono);font-size:8px;letter-spacing:.1em;color:var(--muted);margin-bottom:11px}
.fn-row.dark .fn-row-head{color:#B1ADA0}
.fn-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}
.fn{border:1px solid var(--line);background:transparent;min-width:0}
.fn-row.dark .fn{border-color:#4C4841}
.fn-solid{min-height:42px;padding:7px 9px;display:flex;justify-content:space-between;gap:8px;font-size:9.5px;line-height:1.4}
.fn-solid span:last-child{font-family:var(--mono);font-size:7px;opacity:.8;white-space:nowrap}
.fn-soft{border-top:1px solid rgba(0,0,0,.08);padding:7px 9px;display:flex;justify-content:space-between;gap:8px;font-size:8.5px;line-height:1.4}
.fn-soft span:last-child{font-family:var(--mono);font-size:7px;opacity:.75;white-space:nowrap}
.fn figcaption{padding:6px 8px;border-top:1px solid var(--line);font-family:var(--mono);font-size:7px;line-height:1.65;color:var(--muted)}
.fn-row.dark .fn figcaption{color:#B1ADA0;border-color:#4C4841}
.fn figcaption b{display:block;color:var(--ink);font-weight:500}
.fn-row.dark .fn figcaption b{color:#F2F1EB}
.neutral-wrap{margin-top:2px;border:1px solid var(--line);background:var(--paper2);padding:16px 18px}
.neutral-strip{display:grid;grid-template-columns:repeat(10,1fr);gap:2px;margin:10px 0 12px}
.neutral-step{height:58px;padding:5px;display:flex;flex-direction:column;justify-content:space-between;border:1px solid rgba(0,0,0,.06);font-family:var(--mono);font-size:7px;letter-spacing:.02em}
.neutral-step b{font-size:9px;font-weight:500}
.neutral-usage p{font-size:9.5px;line-height:1.8;color:var(--muted);margin:4px 0 0}
.neutral-usage b{font-family:var(--mono);font-size:8px;color:var(--ink);font-weight:500}
.shared-actions{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-top:14px}
.shared-actions .btn{font-size:10px;padding:6px 10px}
.shared-hint{font-family:var(--mono);font-size:8px;color:var(--muted);letter-spacing:.03em}
.method{display:grid;grid-template-columns:minmax(0,.85fr) minmax(0,1.15fr);gap:48px;padding-top:22px}
.method h3{font-family:var(--serif);font-size:20px;margin:0 0 8px;font-weight:600}
.method p{font-size:12px;line-height:1.85;color:var(--muted);margin:0 0 12px}
.method ul{padding:0;margin:0 0 16px;list-style:none}
.method li{font-size:11px;line-height:1.75;border-top:1px solid var(--line);padding:6px 0;color:var(--muted)}
.method li b{color:var(--ink);font-weight:500}
.method details{border-top:1px solid var(--line);padding-top:10px}
.method summary{font-family:var(--mono);font-size:9px;letter-spacing:.08em;color:var(--ink);cursor:pointer}
.sources{margin:10px 0 0;padding:0;list-style:none;max-height:340px;overflow:auto}
.sources li{display:flex;gap:10px;padding:5px 0;border-top:1px solid var(--line);font-size:10px;line-height:1.6}
.sources li span{font-family:var(--mono);font-size:7.5px;color:var(--muted);min-width:74px}
.sources a{text-decoration:underline;text-decoration-color:var(--line);text-underline-offset:2px}
.sources a:hover{text-decoration-color:var(--ink)}
.method code{font-family:var(--mono);font-size:10px;background:var(--paper2);border:1px solid var(--line);padding:1px 5px}
.footer{border-top:1px solid var(--ink);margin-top:78px;padding:22px 0 34px}
.footer .wrap{display:flex;justify-content:space-between;gap:24px;font-family:var(--mono);font-size:8.5px;letter-spacing:.05em;color:var(--muted)}
.footer b{color:var(--ink);font-weight:400}
.toast{position:fixed;left:50%;bottom:26px;transform:translate(-50%,14px);background:var(--ink);color:var(--paper);padding:8px 16px;font-size:11px;opacity:0;pointer-events:none;transition:opacity .2s,transform .2s;z-index:1002;letter-spacing:.04em}
.toast.on{opacity:1;transform:translate(-50%,0)}
a:focus-visible,button:focus-visible,input:focus-visible,textarea:focus-visible,summary:focus-visible{outline:2px solid var(--red);outline-offset:2px}
@media (max-width:980px){
  .wrap{width:calc(100% - 40px)}
  .hero-grid{grid-template-columns:1fr;gap:28px}
  .hero-aside{border-left:0;border-top:1px solid var(--line);padding-left:0;padding-top:18px;flex-direction:row;flex-wrap:wrap}
  .stats{grid-template-columns:repeat(4,1fr);flex:1}
  .hero-note{display:none}
  .manifesto{gap:22px}
  .grid{grid-template-columns:repeat(2,1fr)}
  .match-results{grid-template-columns:repeat(2,1fr)}
  .method{grid-template-columns:1fr;gap:26px}
  .search{margin-left:0;width:100%}
}
@media (max-width:720px){
  .navlinks{display:none}
  .hero{padding-top:40px}
  .spectrum{height:40px}
  .spectrum i:nth-child(n+36){display:none}
  .manifesto{grid-template-columns:1fr;gap:22px}
  .fn-grid{grid-template-columns:repeat(2,1fr)}
  .neutral-strip{grid-template-columns:repeat(5,1fr)}
  .state-grid{grid-template-columns:repeat(2,1fr)}
  .ai-inner{width:calc(100% - 40px)}
  .ai-head{flex-direction:column;align-items:flex-start;gap:10px}
  .ai-steps{grid-template-columns:1fr}
  .ai-step{border-right:0;border-top:1px solid #3A352B;padding:12px 0}
  .matcher-box{grid-template-columns:1fr}
  .mbtn{padding:12px 18px}
  .shared-mini-row{grid-template-columns:1fr}
  .grid{grid-template-columns:1fr}
  .match-results{grid-template-columns:1fr}
  .controls{gap:10px}
  .footer .wrap{flex-direction:column;gap:8px}
}

/* ===== readability pass · 中文基线字号 ===== */
body{font-size:16px}
.brand small{font-size:10px}
.navlinks{font-size:12.5px}
.kicker{font-size:10.5px}
.lede{font-size:16.5px;line-height:1.9}
.btn{font-size:12px;padding:10px 16px}
.stat span{font-size:10.5px}
.hero-note{font-size:11px}
.spectrum-meta{font-size:9.5px}
.manifesto article b{font-size:10px}
.manifesto article p{font-size:14px;line-height:1.8}
.sec-head .sub{font-size:14px;line-height:1.85}
.ai-head p{font-size:13px;line-height:1.85}
.ai-step b{font-size:10px}
.ai-step p{font-size:12.5px;line-height:1.8}
.prompt-head{font-size:10px}
.prompt-head button{font-size:10px;padding:5px 10px}
.prompt-card pre{font-size:13px;line-height:1.9}
.prompt-sub{font-size:10px}
.prompt-sub button{font-size:10px}
.prompt-card + details summary{font-size:10.5px}
.prompt-card + details pre{font-size:12.5px;line-height:1.9}
.ai-data{font-size:10.5px}
.ai-data code{font-size:10.5px}
.mtextarea{font-size:15px}
.mbtn{font-size:12px}
.ex{font-size:11.5px;padding:5px 9px}
.match-note{font-size:10px}
.match-rank,.match-kicker{font-size:9.5px}
.match h3{font-size:20px}
.match-why span{font-size:10px;padding:2px 6px}
.match p{font-size:12.5px;line-height:1.75}
.match-foot{font-size:10px}
.match-empty,.no-results{font-size:13.5px;line-height:1.8}
.seg button{font-size:11.5px;padding:7px 13px}
.groups button{font-size:11px;padding:4px 8px}
.search input{font-size:14px}
.search span{font-size:10.5px}
.countline{font-size:10px}
.pmeta{font-size:10px}
.pcard h3 em{font-size:9.5px}
.pcard .pk{font-size:12.5px;line-height:1.65;height:42px}
.pfoot{font-size:10px}
.fn-row-head{font-size:10.5px}
.fn-solid{font-size:11px}
.fn-solid span:last-child{font-size:8.5px}
.fn-soft{font-size:10.5px}
.fn-soft span:last-child{font-size:8.5px}
.fn figcaption{font-size:10px}
.neutral-step{font-size:9.5px}
.neutral-step b{font-size:11px}
.neutral-usage p{font-size:11.5px;line-height:1.85}
.neutral-usage b{font-size:9.5px}
.shared-actions .btn{font-size:11px}
.shared-hint{font-size:10.5px}
.method p{font-size:13.5px;line-height:1.9}
.method li{font-size:12.5px;line-height:1.8}
.method summary{font-size:10px}
.sources li{font-size:11px}
.sources li span{font-size:9.5px}
.method code{font-size:11px}
.footer .wrap{font-size:10px}
.toast{font-size:12px}
"""

CARD_JS = """
(() => {
  const toast = document.getElementById('toast');
  let timer = null;
  function show(msg) {
    if (!toast) return;
    toast.textContent = msg;
    toast.classList.add('on');
    clearTimeout(timer);
    timer = setTimeout(() => toast.classList.remove('on'), 1500);
  }
  async function copy(text) {
    try { await navigator.clipboard.writeText(text); }
    catch (e) {
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      try { document.execCommand('copy'); } catch (err) {}
      ta.remove();
    }
    show('已复制 ' + (text.length > 44 ? text.slice(0, 44) + '…' : text));
  }
  document.querySelectorAll('[data-copy]').forEach(el => {
    el.addEventListener('click', e => {
      e.preventDefault();
      copy(el.getAttribute('data-copy'));
    });
  });
  document.querySelectorAll('[data-copy-target]').forEach(btn => {
    btn.addEventListener('click', () => {
      const target = document.querySelector(btn.getAttribute('data-copy-target'));
      if (target) copy(target.textContent.trim());
    });
  });
})();
"""

INDEX_JS = r"""
(() => {
  const DATA = JSON.parse(document.getElementById('palette-data').textContent);
  const TOKEN_SPINE = ["bg","surface","primary","accent","ink","muted","line"];
  const toast = document.getElementById('toast');
  let toastTimer = null;
  function show(msg) {
    toast.textContent = msg;
    toast.classList.add('on');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toast.classList.remove('on'), 1700);
  }
  async function copy(text) {
    try { await navigator.clipboard.writeText(text); }
    catch (e) {
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      try { document.execCommand('copy'); } catch (err) {}
      ta.remove();
    }
    show('已复制');
  }
  document.querySelectorAll('[data-copy-target]').forEach(btn => {
    btn.addEventListener('click', () => {
      const target = document.querySelector(btn.getAttribute('data-copy-target'));
      if (target) copy(target.textContent.trim());
    });
  });
  const copyAll = document.getElementById('copy-all');
  if (copyAll) copyAll.addEventListener('click', () => copy(JSON.stringify(DATA, null, 2)));

  /* ---------- library filters ---------- */
  const cards = Array.from(document.querySelectorAll('.pcard'));
  const search = document.getElementById('search');
  const count = document.getElementById('count');
  const state = { scenario: 'all', group: 'all', q: '' };
  function applyFilters() {
    const q = state.q.trim().toLowerCase();
    const words = q.split(/\s+/).filter(Boolean);
    let shown = 0;
    cards.forEach(card => {
      const hay = card.dataset.search || '';
      const okS = state.scenario === 'all' || card.dataset.scenario === state.scenario;
      const okG = state.group === 'all' || card.dataset.group === state.group;
      const okQ = !q || hay.includes(q) || words.every(w => hay.includes(w));
      const ok = okS && okG && okQ;
      card.hidden = !ok;
      if (ok) shown++;
    });
    count.textContent = shown + ' / ' + cards.length + ' 套';
    const noRes = document.getElementById('no-results');
    if (noRes) noRes.hidden = shown !== 0;
    const qn = document.getElementById('query-note');
    if (qn) qn.textContent = q ? '检索：' + q : '检索：全部';
  }
  document.querySelectorAll('[data-scenario-filter]').forEach(btn => {
    btn.addEventListener('click', () => {
      state.scenario = btn.dataset.scenarioFilter;
      document.querySelectorAll('[data-scenario-filter]').forEach(b => b.classList.toggle('on', b === btn));
      applyFilters();
    });
  });
  document.querySelectorAll('[data-group-filter]').forEach(btn => {
    btn.addEventListener('click', () => {
      state.group = btn.dataset.groupFilter;
      document.querySelectorAll('[data-group-filter]').forEach(b => b.classList.toggle('on', b === btn));
      applyFilters();
    });
  });
  if (search) search.addEventListener('input', () => { state.q = search.value; applyFilters(); });
  const boot = new URLSearchParams(location.search);
  if (boot.get('q')) { state.q = boot.get('q'); if (search) search.value = state.q; }
  const bootScenario = boot.get('scenario');
  if (bootScenario === 'ppt' || bootScenario === 'web') {
    state.scenario = bootScenario;
    document.querySelectorAll('[data-scenario-filter]').forEach(b => {
      b.classList.toggle('on', b.dataset.scenarioFilter === bootScenario);
    });
  }
  applyFilters();

  /* ---------- scene matcher ---------- */
  const SYNONYMS = {
    banking: ["银行","金融","贷款","信贷","理财","城商行","农商行","分行"],
    securities: ["证券","基金","券商","投研","交易","股票","A股","行情"],
    insurance: ["保险","保障","寿险","财险","理赔","代理人"],
    legal: ["法律","律所","律师","诉讼","合规","合同","仲裁"],
    consulting: ["咨询","战略","管理咨询","顾问","尽调","商业分析"],
    accounting: ["会计","审计","会计师事务所","财务","税务","年审"],
    "real-estate": ["地产","房地产","楼盘","物业","建筑","住宅","商业地产"],
    healthcare: ["医疗","医院","诊所","健康","医生","门诊","护理","就诊"],
    pharma: ["制药","医药","生物科技","药企","临床","药物","研发管线"],
    "mental-health": ["心理","心理咨询","情绪","疗愈","正念","精神健康"],
    "k12-education": ["教育","学校","课程","培训","老师","招生","家长","课件","K12"],
    "higher-ed": ["高校","大学","科研","学院","论文","答辩","学术","研究所"],
    nonprofit: ["公益","非营利","基金会","慈善","志愿","社会组织"],
    kids: ["儿童","亲子","幼儿园","少儿","宝宝","家庭","早教"],
    saas: ["SaaS","企业软件","后台","管理平台","B端","控制台","订阅","客服系统"],
    devtools: ["开发者","API","文档","代码","终端","开源","SDK","部署","监控"],
    "ai-data": ["AI","人工智能","数据","算法","模型","大模型","分析平台","智能"],
    semiconductor: ["半导体","芯片","晶圆","电子","集成电路","封测","EDA"],
    manufacturing: ["制造","工业","工厂","产线","生产","机械","设备","工程"],
    energy: ["能源","电力","新能源","光伏","风电","储能","碳中和","电网"],
    automotive: ["汽车","车企","出行","新能源车","座舱","智驾","车型","4S"],
    ecommerce: ["电商","零售","商城","购物","店铺","商品","促销","转化率"],
    food: ["餐饮","餐厅","食品","菜单","外卖","食堂","烘焙"],
    "coffee-tea": ["咖啡","茶饮","咖啡馆","奶茶","茶馆","烘焙豆","手冲"],
    travel: ["旅游","酒店","民宿","度假","旅行","景区","机票","住宿"],
    "beauty-fashion": ["美妆","时尚","护肤","服装","彩妆","香水","品牌秀","服饰"],
    home: ["家居","家具","生活方式","软装","家装","收纳","灯具"],
    pet: ["宠物","猫","狗","动物","宠物医院","宠物食品","毛孩子"],
    media: ["媒体","出版","新闻","杂志","报刊","编辑部","特稿","图书"],
    film: ["影视","电影","娱乐","剧集","影院","制片","综艺","流媒体"],
    gaming: ["游戏","电竞","玩家","手游","主机","对战","游戏公司"],
    "music-art": ["音乐","艺术","画廊","展览","演出","唱片","美术馆","设计展"],
    sports: ["体育","健身","运动","赛事","足球","篮球","跑鞋","训练"],
    "aviation-logistics": ["航空","物流","货运","机场","供应链","快递","运输","航运"],
    government: ["政务","政府","公共","政策","公共服务","政府网站","党建","市民"]
  };
  const PPT_WORDS = ["ppt","幻灯片","文档","word","汇报","年报","财报","路演","白皮书","答辩","论文","培训","董事会","周报","总结","方案书","课件"];
  const WEB_WORDS = ["网页","网站","官网","前端","后台","界面","dashboard","仪表盘","落地页","app","小程序","控制台","大屏","ui","ux","产品页","首页","文档站","docs","api","开发者文档","技术文档","知识库","博客","帮助中心","站点"];
  const textarea = document.getElementById('scene');
  const results = document.getElementById('match-results');
  const mbtn = document.getElementById('match-btn');

  function scoreEntry(e, ql) {
    let s = 0;
    let topic = false;
    const why = [];
    const ind = e.industry.toLowerCase();
    const en = e.industry_en.toLowerCase();
    if (ql.includes(ind) || ql.includes(e.title.toLowerCase()) || ql.includes(e.title_en.toLowerCase())) { s += 8; topic = true; }
    const syn = SYNONYMS[e.industry_slug] || [];
    for (const t of syn) {
      if (t === '基金' && ql.includes('基金会')) continue;
      if (ql.includes(t.toLowerCase())) { s += 14; topic = true; why.push(t); break; }
    }
    for (const k of e.keywords) {
      const kl = k.toLowerCase();
      if (kl === '基金' && ql.includes('基金会')) continue;
      if (kl && (ql.includes(kl) || (kl.length > 1 && ql.includes(kl.slice(0, 2)) && kl.slice(0, 2).length > 1))) {
        if (!why.includes(k)) why.push(k);
        s += 4;
        topic = true;
      }
    }
    for (const m of e.mood) if (ql.includes(m.toLowerCase())) { s += 4; if (!why.includes(m)) why.push(m); }
    if (ql.includes(e.title.toLowerCase())) s += 4;
    const pptHit = PPT_WORDS.filter(t => ql.includes(t));
    const webHit = WEB_WORDS.filter(t => ql.includes(t));
    const mediumBonus = topic ? 8 : 2;
    if (e.scenario === 'ppt' && pptHit.length) { s += mediumBonus; why.push('文档场景'); }
    if (e.scenario === 'web' && webHit.length) { s += mediumBonus; why.push('网页场景'); }
    if (e.scenario === 'ppt' && webHit.length && !pptHit.length) s -= 5;
    if (e.scenario === 'web' && pptHit.length && !webHit.length) s -= 5;
    if (/深色|暗色|夜间|dark|黑底/.test(ql)) { if (e.is_dark) s += 6; else s -= 2; }
    if (/浅色|明亮|白底|浅底/.test(ql)) { if (!e.is_dark) s += 4; else s -= 4; }
    if (ql.includes('稳重') || ql.includes('正式') || ql.includes('专业')) {
      if (e.mood.some(m => /稳|正式|专业|可信|克制/.test(m))) s += 3;
    }
    if (ql.includes('温暖') || ql.includes('亲和')) {
      if (e.mood.some(m => /温暖|亲和|友好|柔和/.test(m))) s += 3;
    }
    return { e, s, why: [...new Set(why)].slice(0, 5) };
  }
  function stripHTML(e) {
    return TOKEN_SPINE.map(r => '<i style="background:' + e.tokens[r].hex + '"></i>').join('');
  }
  function runMatch() {
    const q = (textarea.value || '').trim();
    if (!q) {
      results.innerHTML = '<div class="match-empty">先写一句场景，例如「城商行董事会年报 PPT，投影偏暗，要稳重」。右侧色卡库也可以直接浏览。</div>';
      return;
    }
    const ql = q.toLowerCase();
    let list = DATA.map(e => scoreEntry(e, ql)).filter(r => r.s > 0);
    list.sort((a, b) => b.s - a.s);
    list = list.slice(0, 3);
    if (!list.length) {
      results.innerHTML = '<div class="match-empty">没有明显命中的色卡。试试行业词（银行 / 医院 / 咖啡 / 律所）＋媒介词（PPT / 网页）＋情绪词（稳重 / 温暖 / 深色）。</div>';
      return;
    }
    const best = list[0].s;
    results.innerHTML = list.map((r, i) => {
      const pct = Math.max(42, Math.min(97, Math.round(best ? (r.s / Math.max(best, 28)) * 94 : 42)));
      const why = (r.why.length ? r.why : ['行业气质']).slice(0, 4).map(w => '<span>' + w + '</span>').join('');
      return '<article class="match"><div class="match-top">' + stripHTML(r.e) + '</div><div class="match-body"><div class="match-rank">RANK 0' + (i + 1) + ' / MATCH ' + pct + '</div><div class="match-kicker">' + r.e.industry + ' · ' + r.e.scenario_label + '</div><h3><a href="' + r.e.url + '">' + r.e.title + '</a></h3><div class="match-why">' + why + '</div><p>' + r.e.description + '</p><div class="match-foot"><span>打开色卡 →</span><span>' + r.e.id + '</span></div></div></article>';
    }).join('');
  }
  if (mbtn) mbtn.addEventListener('click', runMatch);
  document.querySelectorAll('[data-example]').forEach(btn => {
    btn.addEventListener('click', () => {
      textarea.value = btn.dataset.example;
      runMatch();
      document.querySelector('#matcher').scrollIntoView({ behavior: 'smooth', block: 'center' });
    });
  });
  if (textarea) {
    textarea.addEventListener('keydown', ev => {
      if ((ev.metaKey || ev.ctrlKey) && ev.key === 'Enter') { ev.preventDefault(); runMatch(); }
    });
  }
  const sceneBoot = boot.get('scene');
  if (sceneBoot && textarea) { textarea.value = sceneBoot; runMatch(); }
})();
"""


# --------------------------------------------------------------------------
# colour utilities
# --------------------------------------------------------------------------

def parse_hex(value: str, fallback: str = "#000000") -> str:
    if not isinstance(value, str):
        return fallback
    m = re.fullmatch(r"#?([0-9a-fA-F]{6})", value.strip())
    if not m:
        return fallback
    return "#" + m.group(1).upper()


def rgb_of(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def rgb_str(hex_color: str) -> str:
    r, g, b = rgb_of(hex_color)
    return f"{r}, {g}, {b}"


def relative_luminance(hex_color: str) -> float:
    vals = []
    for c in rgb_of(hex_color):
        x = c / 255.0
        vals.append(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4)
    return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]


def contrast_ratio(a: str, b: str) -> float:
    la, lb = relative_luminance(a), relative_luminance(b)
    if la < lb:
        la, lb = lb, la
    return (la + 0.05) / (lb + 0.05)


def mix(a: str, b: str, t: float) -> str:
    """Mix colour a toward b by t (0..1)."""
    ra, ga, ba = rgb_of(a)
    rb, gb, bb = rgb_of(b)
    return "#{:02X}{:02X}{:02X}".format(
        round(ra + (rb - ra) * t),
        round(ga + (gb - ga) * t),
        round(ba + (bb - ba) * t),
    )


def pick_on(bg: str) -> str:
    white = contrast_ratio("#FFFFFF", bg)
    black = contrast_ratio("#111111", bg)
    return "#FFFFFF" if white >= black else "#111111"


def grade(ratio: float, large: bool = False) -> tuple[str, str]:
    if ratio >= 7:
        return "AAA", "g-ok"
    if ratio >= 4.5:
        return "AA", "g-ok"
    if large and ratio >= 3:
        return "AA·大字", "g-ok"
    if ratio >= 3:
        return "仅大字", "g-warn"
    return "不足", "g-bad"


# --------------------------------------------------------------------------
# derived web state layer
# --------------------------------------------------------------------------

STATE_KEYS = [
    ("primaryHover", "PRIMARY-HOVER", "主色悬停", "按钮 hover"),
    ("primaryPressed", "PRIMARY-PRESSED", "主色按下", "按钮 active"),
    ("primarySoft", "PRIMARY-SOFT", "主色浅底", "选中 / 标签 / 轻提示"),
    ("surfaceAlt", "SURFACE-ALT", "次级表面", "斑马行 / 次级卡片"),
    ("borderStrong", "BORDER-STRONG", "强边框", "hover 边框 / 聚焦容器"),
    ("disabledBg", "DISABLED-BG", "禁用底", "禁用按钮 / 输入框"),
    ("disabledInk", "DISABLED-INK", "禁用文字", "禁用态文字"),
    ("focusRing", "FOCUS-RING", "聚焦环", "键盘 focus outline"),
]

STATE_VAR_NAMES = {
    "primaryHover": "primary-hover",
    "onPrimaryHover": "on-primary-hover",
    "primaryPressed": "primary-pressed",
    "onPrimaryPressed": "on-primary-pressed",
    "primarySoft": "primary-soft",
    "onPrimarySoft": "on-primary-soft",
    "surfaceAlt": "surface-alt",
    "borderStrong": "border-strong",
    "disabledBg": "disabled-bg",
    "disabledInk": "disabled-ink",
    "focusRing": "focus-ring",
}


def best_text(bg_hex: str, preferred: list[str]) -> str:
    seen = []
    for c in preferred:
        if c not in seen:
            seen.append(c)
    for c in seen:
        if contrast_ratio(c, bg_hex) >= 4.5:
            return c
    for c in ("#FFFFFF", "#111111"):
        if c not in seen:
            seen.append(c)
    return max(seen, key=lambda c: contrast_ratio(c, bg_hex))


def interactive_variant(primary: str, surface: str, is_dark: bool, amount: float):
    """Return (colour, readable text colour, contrast). Adapts to dark mode."""
    if is_dark:
        candidates = [mix(primary, "#FFFFFF", amount), mix(primary, surface, amount + 0.08)]
    else:
        candidates = [mix(primary, "#000000", amount), mix(primary, surface, amount + 0.08)]
    fallback = None
    for c in candidates:
        on = pick_on(c)
        ratio = contrast_ratio(on, c)
        if ratio >= 4.5:
            return c, on, ratio
        if fallback is None or ratio > fallback[2]:
            fallback = (c, on, ratio)
    return fallback


def derive_web_states(tokens: dict, is_dark: bool, warnings: list[str], tag: str):
    primary = tokens["primary"]["hex"]
    accent = tokens["accent"]["hex"]
    bgc = tokens["bg"]["hex"]
    surface = tokens["surface"]["hex"]
    ink = tokens["ink"]["hex"]
    muted = tokens["muted"]["hex"]
    line = tokens["line"]["hex"]

    hover, on_hover, hover_r = interactive_variant(primary, surface, is_dark, 0.10)
    pressed, on_pressed, pressed_r = interactive_variant(primary, surface, is_dark, 0.20)

    soft = mix(surface, primary, 0.16 if is_dark else 0.09)
    on_soft = best_text(soft, [ink, primary, pick_on(soft)])
    soft_r = contrast_ratio(on_soft, soft)

    surface_alt = mix(surface, ink, 0.08 if is_dark else 0.05)
    border_strong = mix(line, ink, 0.30)
    border_on = best_text(border_strong, [ink, pick_on(border_strong)])

    disabled_bg = mix(surface, line, 0.30 if is_dark else 0.38)
    disabled_ink = mix(muted, bgc, 0.35)
    for amount in (0.45, 0.35, 0.25, 0.15):
        candidate = mix(muted, bgc, amount)
        if contrast_ratio(candidate, disabled_bg) >= 3:
            disabled_ink = candidate
            break
    disabled_bg_on = best_text(disabled_bg, [disabled_ink, pick_on(disabled_bg)])

    focus = None
    for c in (primary, accent, ink):
        if contrast_ratio(c, bgc) >= 3 and contrast_ratio(c, surface) >= 2.5:
            focus = c
            break
    if focus is None:
        focus = max((primary, accent, ink), key=lambda c: contrast_ratio(c, bgc))

    states = {
        "primaryHover": {"hex": hover, "name": "主色悬停", "usage": "按钮 hover", "on": on_hover},
        "onPrimaryHover": {"hex": on_hover, "name": "悬停文字", "usage": "hover 按钮文字", "on": on_hover},
        "primaryPressed": {"hex": pressed, "name": "主色按下", "usage": "按钮 active", "on": on_pressed},
        "onPrimaryPressed": {"hex": on_pressed, "name": "按下文字", "usage": "active 按钮文字", "on": on_pressed},
        "primarySoft": {"hex": soft, "name": "主色浅底", "usage": "选中 / 标签 / 轻提示", "on": on_soft},
        "onPrimarySoft": {"hex": on_soft, "name": "浅底文字", "usage": "主色浅底上的文字", "on": on_soft},
        "surfaceAlt": {"hex": surface_alt, "name": "次级表面", "usage": "斑马行 / 次级卡片", "on": best_text(surface_alt, [ink, pick_on(surface_alt)])},
        "borderStrong": {"hex": border_strong, "name": "强边框", "usage": "hover 边框 / 聚焦容器", "on": border_on},
        "disabledBg": {"hex": disabled_bg, "name": "禁用底", "usage": "禁用按钮 / 输入框", "on": disabled_bg_on},
        "disabledInk": {"hex": disabled_ink, "name": "禁用文字", "usage": "禁用态文字", "on": disabled_bg_on},
        "focusRing": {"hex": focus, "name": "聚焦环", "usage": "键盘 focus outline", "on": pick_on(focus)},
    }
    contrasts = {
        "hover_text": round(hover_r, 2),
        "pressed_text": round(pressed_r, 2),
        "soft_text": round(soft_r, 2),
        "focus_bg": round(contrast_ratio(focus, bgc), 2),
        "disabled_text": round(contrast_ratio(disabled_ink, disabled_bg), 2),
    }
    if hover_r < 4.5:
        warnings.append(f"[{tag}] state hover 文字 = {hover_r:.2f} (<4.5)")
    if pressed_r < 4.5:
        warnings.append(f"[{tag}] state pressed 文字 = {pressed_r:.2f} (<4.5)")
    if soft_r < 4.5:
        warnings.append(f"[{tag}] state soft 文字 = {soft_r:.2f} (<4.5)")
    if contrasts["focus_bg"] < 3:
        warnings.append(f"[{tag}] state focus/bg = {contrasts['focus_bg']} (<3)")
    if contrasts["disabled_text"] < 2.5:
        warnings.append(f"[{tag}] state disabled 文字 = {contrasts['disabled_text']} (<2.5)")
    return states, contrasts


# --------------------------------------------------------------------------
# loading / validation
# --------------------------------------------------------------------------

def as_list(v, n=0, fallback=None):
    if isinstance(v, list):
        out = [x for x in v if isinstance(x, (str, int, float)) and str(x).strip()]
        return out if out else (fallback or [])
    return fallback or []


def load_research(path: Path) -> tuple[list[dict], list[str]]:
    if path.is_dir():
        files = sorted(path.glob("*.json"))
    else:
        files = [path]
    files = [f for f in files if f.name not in ("palettes.json",)]
    clusters = []
    warnings: list[str] = []
    for f in files:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except Exception as e:
            warnings.append(f"[{f.name}] 无法解析 JSON：{e}")
            continue
        if not isinstance(data, dict) or not isinstance(data.get("industries"), list):
            warnings.append(f"[{f.name}] 缺少 industries 数组")
            continue
        clusters.append((f, data))
    clusters.sort(key=lambda t: CLUSTER_ORDER.get(t[1].get("cluster_id", ""), 99))
    return clusters, warnings


def build_entries(clusters, warnings: list[str]) -> list[dict]:
    entries: list[dict] = []
    no = 0
    for file, data in clusters:
        cid = data.get("cluster_id", file.stem)
        cname = data.get("cluster_name", CLUSTER_NAME.get(cid, cid))
        industries = data.get("industries", [])
        for iidx, ind in enumerate(industries):
            if not isinstance(ind, dict):
                warnings.append(f"[{cid}] 行业条目不是对象")
                continue
            slug = re.sub(r"[^a-z0-9-]", "-", str(ind.get("slug") or f"industry-{iidx+1}").lower())
            industry = str(ind.get("industry") or "未命名行业").strip()
            industry_en = str(ind.get("industry_en") or slug.title()).strip()
            intro = str(ind.get("intro") or "").strip()
            refs = []
            for r in ind.get("refs", []) if isinstance(ind.get("refs"), list) else []:
                if isinstance(r, dict) and r.get("url"):
                    refs.append({"label": str(r.get("label") or r["url"]), "url": str(r["url"])})
            palettes = ind.get("palettes", []) if isinstance(ind.get("palettes"), list) else []
            found = {}
            for p in palettes:
                if isinstance(p, dict) and p.get("scenario") in SCENARIOS:
                    found[p["scenario"]] = p
            if not found:
                warnings.append(f"[{cid}/{slug}] 没有有效色卡")
                continue
            for scenario in SCENARIOS:
                if scenario not in found:
                    warnings.append(f"[{cid}/{slug}] 缺少 {scenario} 色卡")
                    continue
                p = found[scenario]
                e = build_entry(cid, cname, slug, industry, industry_en, intro, refs, scenario, p, warnings)
                if e is None:
                    continue
                no += 1
                e["no"] = no
                entries.append(e)
    # ids / no / URL
    used = set()
    for e in entries:
        base = e["id"] or f"{e['industry_slug']}-{e['scenario']}"
        if base in used:
            base = base + "-2"
        e["id"] = base
        used.add(base)
    # recompute numbers in stable order (already sorted)
    for i, e in enumerate(entries, 1):
        e["no"] = i
        e["url"] = f"cards/{i:02d}-{e['id']}.html"
    return entries


def build_entry(cid, cname, slug, industry, industry_en, intro, refs, scenario, p, warnings) -> dict | None:
    title = str(p.get("title") or "").strip()
    if not title:
        warnings.append(f"[{cid}/{slug}/{scenario}] 缺少 title，已跳过")
        return None
    title_en = str(p.get("title_en") or "").strip()
    mood = as_list(p.get("mood"), fallback=["专业"])
    keywords = as_list(p.get("keywords"), fallback=[industry])
    description = str(p.get("description") or "").strip()
    proportion = str(p.get("proportion") or "bg 60 · primary 30 · accent 10").strip()

    raw_tokens = p.get("tokens") if isinstance(p.get("tokens"), dict) else {}
    tokens = {}
    for role in TOKEN_ROLES:
        rt = raw_tokens.get(role)
        if not isinstance(rt, dict):
            warnings.append(f"[{cid}/{slug}/{scenario}] token {role} 缺失，使用回退值")
            rt = {}
        fh, fn, fu = FALLBACK_TOKENS[role]
        hexv = parse_hex(str(rt.get("hex", fh)), fh)
        tokens[role] = {
            "hex": hexv,
            "name": str(rt.get("name") or fn),
            "usage": str(rt.get("usage") or fu),
            "rgb": rgb_str(hexv),
            "on": pick_on(hexv),
        }
    # uncommon guard: text tokens must be readable
    if contrast_ratio(tokens["ink"]["hex"], tokens["bg"]["hex"]) < 3:
        warnings.append(f"[{cid}/{slug}/{scenario}] ink/bg 对比度过低，回退 ink")
        tokens["ink"]["hex"] = FALLBACK_TOKENS["ink"][0]
        tokens["ink"]["rgb"] = rgb_str(tokens["ink"]["hex"])
        tokens["ink"]["on"] = pick_on(tokens["ink"]["hex"])
    series = []
    raw_series = p.get("series") if isinstance(p.get("series"), list) else []
    for j, s in enumerate(raw_series[:4]):
        if isinstance(s, dict):
            sh = parse_hex(str(s.get("hex", "")), [tokens["primary"]["hex"], tokens["muted"]["hex"], tokens["accent"]["hex"], tokens["ink"]["hex"]][j % 4])
            series.append({"hex": sh, "name": str(s.get("name") or f"系列 {j+1}")})
        elif isinstance(s, str):
            series.append({"hex": parse_hex(s), "name": f"系列 {j+1}"})
    while len(series) < 4:
        series.append({"hex": tokens["primary"]["hex"], "name": f"系列 {len(series)+1}"})
    if len(series) < 4:
        warnings.append(f"[{cid}/{slug}/{scenario}] series 不足 4 色，已补齐")

    type_note = str(p.get("type_note") or "").strip()
    notes = [str(n).strip() for n in as_list(p.get("notes")) if str(n).strip()]
    demo = p.get("demo") if isinstance(p.get("demo"), dict) else {}
    demo = normalize_demo(scenario, demo, warnings, f"{cid}/{slug}/{scenario}")

    on_primary = pick_on(tokens["primary"]["hex"])
    on_accent = pick_on(tokens["accent"]["hex"])
    contrast = {
        "ink_bg": round(contrast_ratio(tokens["ink"]["hex"], tokens["bg"]["hex"]), 2),
        "muted_bg": round(contrast_ratio(tokens["muted"]["hex"], tokens["bg"]["hex"]), 2),
        "primary_text": round(contrast_ratio(on_primary, tokens["primary"]["hex"]), 2),
        "accent_text": round(contrast_ratio(on_accent, tokens["accent"]["hex"]), 2),
    }
    if contrast["ink_bg"] < 7:
        warnings.append(f"[{cid}/{slug}/{scenario}] ink/bg = {contrast['ink_bg']} (<7)")
    if contrast["muted_bg"] < 4.5:
        warnings.append(f"[{cid}/{slug}/{scenario}] muted/bg = {contrast['muted_bg']} (<4.5)")
    if contrast["primary_text"] < 4.5:
        warnings.append(f"[{cid}/{slug}/{scenario}] primary 按钮文字 = {contrast['primary_text']} (<4.5)")
    if contrast["accent_text"] < 4.5:
        warnings.append(f"[{cid}/{slug}/{scenario}] accent 按钮文字 = {contrast['accent_text']} (<4.5)")
    bg_light = relative_luminance(tokens["bg"]["hex"]) > 0.5
    if scenario == "ppt" and not bg_light:
        warnings.append(f"[{cid}/{slug}/{scenario}] PPT 色卡 bg 偏深，检查投影效果")
    is_dark = not bg_light
    states = {}
    states_contrast = {}
    if scenario == "web":
        states, states_contrast = derive_web_states(
            tokens, is_dark, warnings, f"{cid}/{slug}/{scenario}"
        )

    return {
        "id": "",
        "no": 0,
        "cluster_id": cid,
        "cluster_name": cname,
        "industry": industry,
        "industry_en": industry_en,
        "industry_slug": slug,
        "intro": intro,
        "scenario": scenario,
        "scenario_label": SCENARIO_LABEL[scenario],
        "scenario_cn": SCENARIO_CN[scenario],
        "title": title,
        "title_en": title_en,
        "mood": mood[:6],
        "keywords": keywords[:12],
        "description": description,
        "proportion": proportion,
        "tokens": tokens,
        "on_primary": on_primary,
        "on_accent": on_accent,
        "contrast": contrast,
        "series": series,
        "type_note": type_note,
        "notes": notes[:4],
        "demo": demo,
        "refs": refs,
        "url": "",
        "bg_light": bg_light,
        "is_dark": is_dark,
        "states": states,
        "states_contrast": states_contrast,
        "voice": VOICE_BY_SLUG.get(slug, "sans"),
    }


def normalize_demo(scenario, demo, warnings, tag):
    if scenario == "ppt":
        out = dict(FALLBACK_PPT_DEMO)
        out.update({k: v for k, v in demo.items() if v not in (None, "", [])})
        out["bullets"] = as_list(out.get("bullets"), fallback=FALLBACK_PPT_DEMO["bullets"])[:4]
        out["chart_labels"] = as_list(out.get("chart_labels"), fallback=FALLBACK_PPT_DEMO["chart_labels"])
        cs = out.get("chart_series")
        if not isinstance(cs, list) or not cs:
            cs = FALLBACK_PPT_DEMO["chart_series"]
        clean = []
        for s in cs[:2]:
            if isinstance(s, dict) and isinstance(s.get("values"), list) and s["values"]:
                vals = []
                for v in s["values"][: len(out["chart_labels"])]:
                    try:
                        vals.append(float(v))
                    except (TypeError, ValueError):
                        vals.append(0.0)
                if vals:
                    clean.append({"name": str(s.get("name") or "系列"), "values": vals})
        if not clean:
            clean = FALLBACK_PPT_DEMO["chart_series"]
        out["chart_series"] = clean
        table = out.get("table")
        if not isinstance(table, dict) or not isinstance(table.get("head"), list) or not isinstance(table.get("rows"), list):
            out["table"] = FALLBACK_PPT_DEMO["table"]
        else:
            out["table"] = {
                "head": [str(x) for x in table["head"][:4]],
                "rows": [[str(x) for x in row[:4]] for row in table["rows"][:4] if isinstance(row, list)],
            }
        for k in ("kicker", "deck_title", "subtitle", "chart_title", "chart_unit", "doc_title", "doc_excerpt", "doc_pullquote", "footer"):
            out[k] = str(out.get(k) or FALLBACK_PPT_DEMO[k])
        return out
    out = dict(FALLBACK_WEB_DEMO)
    out.update({k: v for k, v in demo.items() if v not in (None, "", [])})
    out["nav"] = as_list(out.get("nav"), fallback=FALLBACK_WEB_DEMO["nav"])[:5]
    stats = out.get("stats") if isinstance(out.get("stats"), list) else []
    clean = []
    for s in stats[:3]:
        if isinstance(s, dict) and (s.get("k") or s.get("v")):
            clean.append({"k": str(s.get("k") or "—"), "v": str(s.get("v") or "")})
    out["stats"] = clean or FALLBACK_WEB_DEMO["stats"]
    cards = out.get("cards") if isinstance(out.get("cards"), list) else []
    clean = []
    for c in cards[:3]:
        if isinstance(c, dict) and (c.get("title") or c.get("body")):
            clean.append({"title": str(c.get("title") or "核心业务"), "body": str(c.get("body") or "")})
    out["cards"] = clean or FALLBACK_WEB_DEMO["cards"]
    table = out.get("table")
    if not isinstance(table, dict) or not isinstance(table.get("head"), list) or not isinstance(table.get("rows"), list):
        out["table"] = FALLBACK_WEB_DEMO["table"]
    else:
        out["table"] = {
            "head": [str(x) for x in table["head"][:4]],
            "rows": [[str(x) for x in row[:4]] for row in table["rows"][:4] if isinstance(row, list)],
        }
    for k in ("brand", "brand_short", "eyebrow", "headline", "sub", "cta", "cta2", "note"):
        out[k] = str(out.get(k) or FALLBACK_WEB_DEMO[k])
    return out


def check_duplicates(entries, warnings):
    seen_primary = {}
    for e in entries:
        key = (e["cluster_id"], e["tokens"]["primary"]["hex"])
        if key in seen_primary:
            warnings.append(f"[{e['cluster_id']}] primary 重复：{e['id']} 与 {seen_primary[key]}")
        else:
            seen_primary[key] = e["id"]
    seen_tokens = {}
    for e in entries:
        key = tuple(e["tokens"][r]["hex"] for r in TOKEN_ROLES)
        if key in seen_tokens:
            warnings.append(f"色卡令牌完全重复：{e['id']} 与 {seen_tokens[key]}")
        else:
            seen_tokens[key] = e["id"]


# --------------------------------------------------------------------------
# shared tokens (functional colours + neutral ramp)
# --------------------------------------------------------------------------

NEUTRAL_STEPS = ["50", "100", "200", "300", "400", "500", "600", "700", "800", "900"]
FUNCTIONAL_NAMES = ["success", "warning", "danger", "info"]
NEUTRAL_ROLE_CN = {
    "page_bg": "页面底",
    "surface": "卡片",
    "border": "分隔线",
    "disabled_border": "禁用边框",
    "disabled": "禁用",
    "placeholder": "占位",
    "tertiary": "三级文字",
    "secondary": "次要文字",
    "body": "正文",
    "strong": "强调文字",
    "heading": "标题",
}


def load_shared(path: Path, warnings: list[str]) -> dict:
    if not path.exists():
        warnings.append(f"共享层文件缺失：{path}")
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        warnings.append(f"共享层 JSON 无法解析：{exc}")
        return {}
    neutrals = data.get("neutrals") if isinstance(data.get("neutrals"), dict) else {}
    for step in NEUTRAL_STEPS:
        if step not in neutrals:
            warnings.append(f"共享层缺少中性色 {step}")
        else:
            neutrals[step]["hex"] = parse_hex(str(neutrals[step].get("hex", "")), "#000000")
    functional = data.get("functional") if isinstance(data.get("functional"), dict) else {}
    for mode in ("light", "dark"):
        group = functional.get(mode) if isinstance(functional.get(mode), dict) else {}
        for name in FUNCTIONAL_NAMES:
            item = group.get(name)
            if not isinstance(item, dict):
                warnings.append(f"共享层缺少功能色 {mode}/{name}")
                continue
            for role in ("solid", "soft", "text", "border", "on"):
                item[role] = parse_hex(str(item.get(role, "")), "#000000")
            if contrast_ratio(item["on"], item["solid"]) < 4.5:
                warnings.append(f"[shared/{mode}/{name}] solid 文字 = {contrast_ratio(item['on'], item['solid']):.2f} (<4.5)")
            if contrast_ratio(item["text"], item["soft"]) < 4.5:
                warnings.append(f"[shared/{mode}/{name}] soft 文字 = {contrast_ratio(item['text'], item['soft']):.2f} (<4.5)")
            if contrast_ratio(item["border"], item["soft"]) < 1.3:
                warnings.append(f"[shared/{mode}/{name}] soft 边框过弱")
    # neutral ordering + key contrast pairs
    ordered = [neutrals.get(s, {}).get("hex") for s in NEUTRAL_STEPS if neutrals.get(s, {}).get("hex")]
    lums = [relative_luminance(c) for c in ordered]
    if any(lums[i] <= lums[i + 1] for i in range(len(lums) - 1)):
        warnings.append("共享层中性阶亮度未按 50→900 递进")
    n50 = neutrals.get("50", {}).get("hex")
    n200 = neutrals.get("200", {}).get("hex")
    n600 = neutrals.get("600", {}).get("hex")
    n700 = neutrals.get("700", {}).get("hex")
    n900 = neutrals.get("900", {}).get("hex")
    if all((n50, n600, n700, n900)):
        if contrast_ratio(n700, n50) < 7:
            warnings.append("[shared/neutral] 700 在 50 上 < 7")
        if contrast_ratio(n200, n900) < 7:
            warnings.append("[shared/neutral] 200 在 900 上 < 7")
    data["functional"] = functional
    data["neutrals"] = neutrals
    return data


def shared_css(shared: dict) -> str:
    lines = ["/* 色鉴共享层 —— 全站统一，不随行业变化 */", ":root {"]
    for step in NEUTRAL_STEPS:
        item = shared["neutrals"][step]
        lines.append(f"  --neutral-{step}: {item['hex']};  /* L: {item.get('light','')} / D: {item.get('dark','')} */")
    lines += ["}", "", '[data-theme="light"] {']
    for name in FUNCTIONAL_NAMES:
        item = shared["functional"]["light"][name]
        lines += [
            f"  --{name}: {item['solid']};",
            f"  --{name}-soft: {item['soft']};",
            f"  --{name}-text: {item['text']};",
            f"  --{name}-border: {item['border']};",
            f"  --on-{name}: {item['on']};",
        ]
    lines += ["}", "", '[data-theme="dark"] {']
    for name in FUNCTIONAL_NAMES:
        item = shared["functional"]["dark"][name]
        lines += [
            f"  --{name}: {item['solid']};",
            f"  --{name}-soft: {item['soft']};",
            f"  --{name}-text: {item['text']};",
            f"  --{name}-border: {item['border']};",
            f"  --on-{name}: {item['on']};",
        ]
    lines += [
        "}",
        "",
        "/* 用法：页面底/正文等中性角色按 neutral_usage 取步级；",
        "   功能色 solid 用于按钮与徽标，soft 用于提示条，text 用于 soft 上的文字。 */",
    ]
    return "\n".join(lines)


def render_shared_section(shared: dict) -> str:
    if not shared:
        return ""
    func_rows = []
    for mode, title, en in (("light", "浅色界面", "LIGHT UI"), ("dark", "深色界面", "DARK UI")):
        cards = []
        for name in FUNCTIONAL_NAMES:
            item = shared["functional"][mode][name]
            cards.append(
                f'<article class="fn">'
                f'<div class="fn-solid" style="background:{item["solid"]};color:{item["on"]}"><span>{h(item["label"])} · {name.upper()}</span><span>{item["solid"]}</span></div>'
                f'<div class="fn-soft" style="background:{item["soft"]};color:{item["text"]};border-color:{item["border"]}"><span>{h(item["example"])}</span><span>{item["soft"]}</span></div>'
                f'<figcaption><b>{name.upper()} · {h(item["label"])}</b><span>text {item["text"]} · border {item["border"]}</span></figcaption>'
                f'</article>'
            )
        dark_class = " dark" if mode == "dark" else ""
        func_rows.append(
            f'<div class="fn-row{dark_class}"><div class="fn-row-head"><span>{title} / {en}</span><span>functional.{mode}</span></div>'
            f'<div class="fn-grid">{"".join(cards)}</div></div>'
        )
    neutral_blocks = []
    for step in NEUTRAL_STEPS:
        item = shared["neutrals"][step]
        on = pick_on(item["hex"])
        neutral_blocks.append(
            f'<div class="neutral-step" style="background:{item["hex"]};color:{on}">'
            f'<b>{step}</b><span>{item["hex"]}</span></div>'
        )
    usage_light = " · ".join(
        f'{step} {NEUTRAL_ROLE_CN.get(role, role)}'
        for role, step in shared.get("neutral_usage", {}).get("light", {}).items()
    )
    usage_dark = " · ".join(
        f'{step} {NEUTRAL_ROLE_CN.get(role, role)}'
        for role, step in shared.get("neutral_usage", {}).get("dark", {}).items()
    )
    shared_json = json.dumps(shared, ensure_ascii=False, indent=2)
    css = shared_css(shared)
    return f'''
<section class="sec" id="shared">
  <div class="wrap">
    <div class="sec-head">
      <div><div class="kicker">SHARED TOKENS</div><h2>全站共享层</h2></div>
      <p class="sub">功能色与中性阶不随行业变化。行业色负责气质，它们负责状态、结构与可读性；70 套色卡共用同一套。</p>
    </div>
    <div class="shared-board">
      {''.join(func_rows)}
      <div class="neutral-wrap">
        <div class="fn-row-head"><span>中性阶 / NEUTRAL RAMP · 50–900</span><span>10 steps</span></div>
        <div class="neutral-strip">{''.join(neutral_blocks)}</div>
        <div class="neutral-usage">
          <p><b>浅色</b> {h(usage_light)}</p>
          <p><b>深色</b> {h(usage_dark)}</p>
        </div>
      </div>
      <div class="shared-actions">
        <button class="btn line" data-copy-target="#shared-css">复制共享 CSS</button>
        <button class="btn line" data-copy-target="#shared-json">复制共享 JSON</button>
        <a class="btn line" href="shared-tokens.json" download>下载 shared-tokens.json</a>
        <span class="shared-hint">切换 &lt;html data-theme="light|dark"&gt; 即可复用两套功能色。</span>
      </div>
      <pre id="shared-css" hidden>{h(css)}</pre>
      <pre id="shared-json" hidden>{h(shared_json)}</pre>
    </div>
  </div>
</section>
'''


def render_shared_mini(shared: dict, is_dark: bool) -> str:
    if not shared:
        return ""
    mode = "dark" if is_dark else "light"
    chips = []
    for name in FUNCTIONAL_NAMES:
        item = shared["functional"][mode][name]
        chips.append(
            f'<div class="mini-fn" title="{h(item["label"])} {item["solid"]}">'
            f'<div class="bar" style="background:{item["solid"]};color:{item["on"]}">{h(item["label"])}</div>'
            f'<div class="soft" style="background:{item["soft"]};color:{item["text"]};border-color:{item["border"]}">Aa</div>'
            f'</div>'
        )
    ticks = "".join(
        f'<i style="background:{shared["neutrals"][step]["hex"]}" title="neutral-{step} {shared["neutrals"][step]["hex"]}"></i>'
        for step in NEUTRAL_STEPS
    )
    return f'''
<section class="shared-mini">
  <div class="states-head"><p class="sec-title">全站共享 / SHARED</p><span class="hint">4 功能色 + 10 中性阶 · 不随行业</span></div>
  <div class="shared-mini-row">
    <div class="mini-fns">{''.join(chips)}</div>
    <div class="mini-neutral-wrap">
      <div class="mini-neutral">{ticks}</div>
      <div class="mini-neutral-lab">NEUTRAL 50 → 900</div>
    </div>
  </div>
  <p class="state-note">功能色使用当前色卡的浅色 / 深色组；完整定义与用法见 <a href="../index.html#shared" style="border-bottom:1px solid var(--a-line)">全站共享层</a>。行业色不决定 success / warning / danger。</p>
</section>
'''

def h(s) -> str:
    return H.escape(str(s), quote=True)


def render_spine(e) -> str:
    parts = []
    for role in SPINE_ORDER:
        weight = SPINE_WEIGHT[role]
        parts.append(f'<i style="flex:{weight};background:{e["tokens"][role]["hex"]}"></i>')
    return '<div class="spine">' + "".join(parts) + "</div>"


def render_swatches(e) -> str:
    out = []
    for role in TOKEN_ROLES:
        t = e["tokens"][role]
        out.append(
            f'<figure class="sw" data-copy="{t["hex"]}" title="点击复制 {t["hex"]}">'
            f'<div class="chip" style="background:{t["hex"]}">'
            f'<span class="hex" style="color:{t["on"]}">{t["hex"]}</span></div>'
            f'<figcaption class="cap"><b>{h(t["name"])}</b>'
            f'<span>{ROLE_EN[role]} · {h(t["usage"])}</span></figcaption></figure>'
        )
    return '<section class="swatches" aria-label="色板">' + "".join(out) + "</section>"


def render_token_table(e) -> str:
    rows = []
    for role in TOKEN_ROLES:
        t = e["tokens"][role]
        rows.append(
            f'<tr><td class="mini"><i style="background:{t["hex"]}"></i></td>'
            f'<td class="role">{ROLE_EN[role]}</td>'
            f'<td class="nm"><b>{h(t["name"])}</b><span>{h(t["usage"])}</span></td>'
            f'<td class="hx"><b>{t["hex"]}</b><span>rgb({t["rgb"]})</span></td></tr>'
        )
    return (
        '<div><p class="sec-title">色彩令牌 / Tokens</p>'
        '<table class="tokens"><thead><tr><th></th><th>角色</th><th>名称与用途</th><th style="text-align:right">HEX / RGB</th></tr></thead>'
        '<tbody>' + "".join(rows) + "</tbody></table></div>"
    )


def render_aside(e) -> str:
    c = e["contrast"]
    rows = [
        ("正文 ink / bg", c["ink_bg"], False),
        ("次文 muted / bg", c["muted_bg"], False),
        ("主按钮 primary 文字", c["primary_text"], False),
        ("强调 accent 文字", c["accent_text"], False),
    ]
    con = []
    for label, ratio, large in rows:
        g, cls = grade(ratio, large)
        con.append(f'<div class="conrow"><span>{label}</span><div><b>{ratio:.1f}:1</b><em class="grade {cls}">{g}</em></div></div>')
    return (
        '<aside class="aside">'
        '<div class="prop"><p class="sec-title">建议面积比 / 60-30-10</p>'
        '<div class="propbar"><i class="p-bg"></i><i class="p-pr"></i><i class="p-ac"></i></div>'
        f'<div class="proplabel">{h(e["proportion"])}</div></div>'
        '<div><p class="sec-title">对比度实测 / WCAG</p>' + "".join(con) +
        '<div class="conrow" style="border-top:0;padding-top:9px"><span>主按钮文字色</span><b>' + e["on_primary"] + "</b></div>"
        '</div></aside>'
    )


def render_states(e) -> str:
    if e["scenario"] != "web" or not e.get("states"):
        return ""
    tiles = []
    for key, code, label, usage in STATE_KEYS:
        st = e["states"][key]
        on = st.get("on") or pick_on(st["hex"])
        tiles.append(
            f'<figure class="state" data-copy="{st["hex"]}" title="{h(label)} · {st["hex"]} · {h(usage)}">'
            f'<div class="c" style="background:{st["hex"]}"><span class="hex" style="color:{on}">{st["hex"]}</span></div>'
            f'<figcaption><b>{h(label)}</b><span>{code}</span></figcaption></figure>'
        )
    c = e["states_contrast"]
    return f'''
<section class="states">
  <div class="states-head"><p class="sec-title">网页状态层 / UI STATES</p><span class="hint">7 核心 + 11 派生 + 4 系列</span></div>
  <div class="state-grid">{"".join(tiles)}</div>
  <p class="state-note"><b>派生规则固定：</b>hover 按明暗环境自动加深/提亮，按钮文字色按对比度重新选择；soft / alt / border / disabled 均由核心令牌计算，不允许另选相近色。功能状态（success / warning / danger）属于产品设计系统，不随行业变化。<br>
  实测：hover 文字 {c["hover_text"]}:1 · pressed {c["pressed_text"]}:1 · soft 文字 {c["soft_text"]}:1 · focus/bg {c["focus_bg"]}:1 · disabled 文字 {c["disabled_text"]}:1（禁用态阈值 ≥3）。3 个状态文字色已写入 CSS 变量。</p>
</section>
'''


def render_ppt_demo(e) -> str:
    d = e["demo"]
    labels = d["chart_labels"]
    series = d["chart_series"]
    maxv = max([max(s["values"]) if s["values"] else 0 for s in series] + [1])
    groups = []
    for idx, label in enumerate(labels):
        bars = []
        for si, s in enumerate(series):
            v = s["values"][idx] if idx < len(s["values"]) else 0
            pct = max(4, round(v / maxv * 100, 1))
            cls = " s2" if si % 2 else ""
            bars.append(f'<div class="bar{cls}" style="--h:{pct}"><b>{v:g}</b></div>')
        groups.append(f'<div class="group"><div class="bars">{"".join(bars)}</div><span class="g-label">{h(label)}</span></div>')
    legend = "".join(
        f'<span><i style="background:var(--p-c{min(i+1,4)})"></i>{h(s["name"])}</span>'
        for i, s in enumerate(series)
    )
    bullets = "".join(f"<li>{h(b)}</li>" for b in d["bullets"])
    head = "".join(f"<th>{h(x)}</th>" for x in d["table"]["head"])
    rows = "".join("<tr>" + "".join(f"<td>{h(x)}</td>" for x in row) + "</tr>" for row in d["table"]["rows"])
    doc_points = "".join(
        f'<div><b>{h(d["bullets"][i].split("，")[0][:18])}</b>{h(d["bullets"][i][:44])}</div>'
        for i in range(min(2, len(d["bullets"])))
    )
    return f'''
<div class="frame-label"><span>幻灯片 / 16:9</span><span>{h(e["title_en"])}</span></div>
<div class="slide voice-{e["voice"]}">
  <div class="s-top"><span>{h(d["kicker"])}</span><span>{h(e["industry_en"]).upper()} · {h(e["title_en"])}</span></div>
  <h2>{h(d["deck_title"])}</h2>
  <p class="s-sub">{h(d["subtitle"])}</p>
  <div class="s-body">
    <div class="s-left">
      <ol class="s-bullets">{bullets}</ol>
      <div class="s-take"><span>结论 / TAKEAWAY</span><p>{h(d["doc_pullquote"])}</p></div>
      <table class="s-table"><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>
    </div>
    <figure class="s-chart">
      <figcaption><span>{h(d["chart_title"])}</span><em>{h(d["chart_unit"])}</em></figcaption>
      <div class="plot"><div class="grid"></div><div class="groups">{''.join(groups)}</div></div>
      <div class="s-legend">{legend}</div>
    </figure>
  </div>
  <div class="s-foot"><span>{h(d["footer"])}</span><span>01 / 08</span></div>
</div>
<div class="frame-label"><span>Word 文档 / A4</span><span>标题 · 正文 · 引用</span></div>
<div class="doc-wrap"><div class="doc voice-{e["voice"]}">
  <div class="doc-top"><span>{h(e["industry"])} · 内部文件</span><span>2026 · 编号 01</span></div>
  <h3>{h(d["doc_title"])}</h3>
  <p>{h(d["doc_excerpt"])}</p>
  <blockquote>{h(d["doc_pullquote"])}</blockquote>
  <div class="doc-points">{doc_points}</div>
  <div class="doc-foot"><span>{h(d["footer"])}</span><span>第 1 页 / 共 4 页</span></div>
</div></div>
'''


def render_web_demo(e) -> str:
    d = e["demo"]
    nav = "".join(f"<span>{h(x)}</span>" for x in d["nav"])
    stats = "".join(f'<div class="wstat"><b>{h(s["k"])}</b><span>{h(s["v"])}</span></div>' for s in d["stats"])
    cards = "".join(f'<article class="wcard"><h3>{h(c["title"])}</h3><p>{h(c["body"])}</p></article>' for c in d["cards"])
    head = "".join(f"<th>{h(x)}</th>" for x in d["table"]["head"])
    rows = "".join("<tr>" + "".join(f"<td>{h(x)}</td>" for x in row) + "</tr>" for row in d["table"]["rows"])
    mark = h((d["brand_short"] or d["brand"])[:1])
    spark = "".join('<i style="height:{}%"></i>'.format(v) for v in [38, 62, 47, 78, 56, 84, 71])
    stat0 = d["stats"][0]
    return f'''
<div class="frame-label"><span>网页 / Desktop 1440</span><span>{h(d["brand_short"])}.EXAMPLE</span></div>
<div class="browser voice-{e["voice"]}">
  <div class="bbar"><span class="dots"><i></i><i></i><i></i></span><span class="url">https://{h(d["brand_short"]).lower()}.example</span><span style="width:40px"></span></div>
  <div class="site">
    <nav class="snav">
      <div class="sbrand"><span class="smark">{mark}</span><span class="sname">{h(d["brand"])}</span></div>
      <div class="snavlinks">{nav}</div>
      <a class="btn-p" href="#">{h(d["cta"])}</a>
    </nav>
    <section class="whero">
      <div>
        <div class="wkicker">{h(d["eyebrow"])}</div>
        <h1>{h(d["headline"])}</h1>
        <p class="wsub">{h(d["sub"])}</p>
        <div class="wactions"><a class="btn-p" href="#">{h(d["cta"])} →</a><a class="btn-g" href="#">{h(d["cta2"])}</a></div>
      </div>
      <aside class="hero-card">
        <div><div class="k">YEAR IN REVIEW</div><div class="big">{h(stat0["k"])}</div><div class="cap">{h(stat0["v"])}</div></div>
        <div class="spark">{spark}</div>
      </aside>
    </section>
    <div class="wstats">{stats}</div>
    <section class="wcards">{cards}</section>
    <section class="wtablewrap">
      <div><h4>业务概览</h4><p>{h(d["note"])}</p></div>
      <table class="wtable"><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>
    </section>
    <footer class="sitefoot"><span>{h(d["brand"])} · {h(d["note"])}</span><span>{h(d["brand_short"])} / 2026</span></footer>
  </div>
</div>
'''


def render_refs(e) -> str:
    if not e["refs"]:
        return ""
    items = []
    for r in e["refs"]:
        host = urlparse(r["url"]).netloc.replace("www.", "") or r["url"]
        items.append(
            f'<li><span class="ri">{h(e["industry"])}</span>'
            f'<a href="{h(r["url"])}" target="_blank" rel="noopener">{h(r["label"])}</a>'
            f'<em>{h(host)}</em></li>'
        )
    return (
        '<section class="refs"><p class="sec-title">行业参考 / References</p>'
        '<ul>' + "".join(items) + "</ul></section>"
    )


def css_vars_snippet(e) -> str:
    lines = [
        f"/* {e['industry']} · {e['title']} — {SCENARIO_LABEL[e['scenario']]} */",
        ":root {",
    ]
    for role in TOKEN_ROLES:
        t = e["tokens"][role]
        lines.append(f"  --{role}: {t['hex']};" + f"  /* {t['usage']} */")
    lines += [
        f"  --on-primary: {e['on_primary']};",
        f"  --on-accent: {e['on_accent']};",
    ]
    if e.get("states"):
        lines.append("")
        lines.append("  /* —— 网页状态层（由核心令牌派生） —— */")
        for key in STATE_VAR_NAMES:
            st = e["states"][key]
            lines.append(f"  --{STATE_VAR_NAMES[key]}: {st['hex']};  /* {st['usage']} */")
        lines.append("")
    for i, s in enumerate(e["series"], 1):
        lines.append(f"  --c{i}: {s['hex']};")
    lines += [
        "}",
        "",
        f"/* 建议配比：{e['proportion']} */",
        "/* 图表按 --c1 → --c4 顺序取色；强调色面积不超过 10%。 */",
    ]
    return "\n".join(lines)


def render_code(e) -> str:
    snippet = css_vars_snippet(e)
    gj = json.dumps({
        "id": e["id"], "industry": e["industry"], "scenario": e["scenario"],
        "title": e["title"], "tokens": {r: e["tokens"][r]["hex"] for r in TOKEN_ROLES},
        "on_primary": e["on_primary"], "on_accent": e["on_accent"],
        "series": [s["hex"] for s in e["series"]], "proportion": e["proportion"],
        "notes": e["notes"],
    }, ensure_ascii=False, indent=2)
    token_line = "；".join(f"{r} {e['tokens'][r]['hex']}" for r in TOKEN_ROLES)
    series_line = " / ".join(f"c{i}={s['hex']}" for i, s in enumerate(e["series"], 1))
    state_hint = ""
    if e.get("states"):
        state_hint = (
            "网页交互状态直接使用 states 中的派生值：primary-hover / primary-pressed / "
            "primary-soft / surface-alt / border-strong / disabled-bg / disabled-ink / "
            "focus-ring，以及对应的 on-* 文字色；不得自创 hover、disabled 或 focus 色。\n"
            "功能状态 success / warning / danger / info 与中性阶使用全站共享层 shared-tokens.json（#shared-data），"
            "浅色界面用 functional.light，深色界面用 functional.dark；不得按行业自创。\n\n"
        )
    ai_prompt = (
        f"使用「色鉴 ATLAS」色卡 {e['id']}（{e['industry']} · {SCENARIO_LABEL[e['scenario']]} · {e['title']}）配置我的应用。\n\n"
        f"只允许使用以下令牌，不要自创相近色：\n{token_line}\n"
        f"on-primary {e['on_primary']}；on-accent {e['on_accent']}；{series_line}\n\n"
        "映射：页面底=bg；卡片=surface；标题=ink；次要文字=muted；主按钮/品牌=primary；数据高亮=accent（面积≤10%）；边框=line；图表=c1..c4。\n\n"
        + state_hint +
        "要求：\n"
        "1. 输出可直接使用的 :root CSS 变量（含 on-primary / on-accent）；\n"
        "2. 如需要深色模式，反转 bg/surface/ink/muted 后重新校验对比度，不得直接照搬；\n"
        "3. 给出按钮、卡片、数据表格 3 个组件示例；\n"
        "4. 列出 3 条最可能翻车的可访问性或版式问题；\n"
        "5. 若我的现有品牌色与此 primary 冲突，先给保留品牌色的替代方案。\n\n"
        "我的技术栈：<HTML/CSS / React / Tailwind / Vue / 其他>"
    )
    return f'''
<section class="code">
  <div>
    <div class="codehead"><h3>落到前端 / CSS Variables</h3><button class="btn line" style="padding:6px 11px;font-size:11px" data-copy-target="#css-snippet">复制 CSS</button></div>
    <p style="font-size:13.5px;line-height:1.9;color:var(--a-muted);margin:0 0 12px">直接把令牌写进 <code style="font-family:var(--mono);font-size:11.5px">:root</code>。主按钮用 <code style="font-family:var(--mono);font-size:11.5px">primary + on-primary</code>，强调色只用于数据高点，不要拿来铺底。</p>
    <ul style="font-size:12.5px;line-height:1.85;color:var(--a-muted);margin:0;padding-left:15px">
      <li>深色模式：反转 bg / surface / ink / muted，重新跑一次对比度。</li>
      <li>表格与卡片边框统一用 line，不要每处都加深。</li>
      <li>图表按 c1–c4 顺序取色；超过 4 类时用面积或线型区分。</li>
    </ul>
    <div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:16px">
      <button class="btn line" style="padding:7px 12px;font-size:11px" data-copy-target="#ai-prompt-{e["id"]}">复制 AI 应用提示</button>
    </div>
    <pre id="ai-prompt-{e["id"]}" hidden>{h(ai_prompt)}</pre>
  </div>
  <div class="codebox">
    <button class="copybtn" data-copy-target="#css-snippet">COPY CSS</button>
    <pre id="css-snippet">{h(snippet)}</pre>
  </div>
</section>
<section class="refs" style="border-bottom:0;padding-top:22px">
  <div class="codehead"><h3>落到 Office / 文档</h3><button class="btn line" style="padding:6px 11px;font-size:11px" data-copy-target="#json-snippet">复制 JSON</button></div>
  <p style="font-size:13.5px;line-height:1.9;color:var(--a-muted);margin:0 0 8px">PowerPoint：设计 → 变体 → 颜色 → 自定义颜色，把 <b style="color:var(--a-ink)">{e["tokens"]["primary"]["hex"]}</b> 设为强调 1、<b style="color:var(--a-ink)">{e["tokens"]["accent"]["hex"]}</b> 设为强调 2、<b style="color:var(--a-ink)">{e["tokens"]["bg"]["hex"]}</b> 设为浅色 1。Word：表格线用 line，正文不要用纯黑。</p>
  <details style="margin-top:10px"><summary style="cursor:pointer;font-family:var(--mono);font-size:10.5px;letter-spacing:.08em;color:var(--a-muted)">查看可复制 JSON</summary>
  <pre id="json-snippet" style="font-family:var(--mono);font-size:11.5px;line-height:1.85;background:var(--paper2);border:1px solid var(--a-line);padding:12px;overflow:auto">{h(gj)}</pre></details>
</section>
'''


def render_strip(e) -> str:
    notes = "".join(f"<li>{h(n)}</li>" for n in e["notes"]) or "<li>按 60-30-10 控制颜色面积。</li>"
    type_note = h(e["type_note"]) if e["type_note"] else "标题用衬线体或中黑，正文保持克制。"
    if e["scenario"] == "ppt":
        landing = [
            "投影优先：正文与背景对比度 ≥ 7:1，避免浅灰细字。",
            "图表系列色按 c1–c4 使用；灰度打印仍要能区分。",
            "金色/强调色只标关键数字，面积不超过 10%。",
        ]
    else:
        landing = [
            "主按钮 primary + on-primary；次按钮用 line 边框。",
            "强调色只标数据高点或状态，不用于正文段落。",
            "深色模式反转底色后，重新校验文字对比度。",
        ]
    land = "".join(f"<li>{h(x)}</li>" for x in landing)
    series = "".join(
        f'<figure><div class="sc" style="background:{s["hex"]}"></div>'
        f'<figcaption><b>{h(s["name"])}</b><span>{s["hex"]}</span></figcaption></figure>'
        for s in e["series"]
    )
    return f'''
<section class="strip">
  <div>
    <p class="sec-title">图表系列色 / Series</p>
    <div class="series-row">{series}</div>
    <p style="font-size:12.5px;line-height:1.85;color:var(--a-muted);margin:10px 0 0">多类数据按顺序取色；超过 4 类时用线型或面积区分，不要继续加饱和度。</p>
  </div>
  <div class="tips">
    <div class="tip"><h3>排版建议 / Type</h3><p>{type_note}</p></div>
    <div class="tip"><h3>使用提醒 / Notes</h3><ul>{notes}</ul></div>
    <div class="tip"><h3>落地检查 / Checklist</h3><ul>{land}</ul></div>
  </div>
</section>
'''


def render_pager(e, prev_e, next_e) -> str:
    left = ""
    right = ""
    if prev_e:
        left = f'<a href="../{prev_e["url"]}"><span>← PREV · NO.{prev_e["no"]:02d}</span><b>{h(prev_e["industry"])} · {h(prev_e["title"])}</b></a>'
    if next_e:
        right = f'<a class="next" href="../{next_e["url"]}"><span>NEXT · NO.{next_e["no"]:02d} →</span><b>{h(next_e["industry"])} · {h(next_e["title"])}</b></a>'
    return f'<nav class="pager">{left}{right}</nav>'


def render_card(e, prev_e, next_e, counterpart, shared) -> str:
    ui_rule = e["tokens"]["primary"]["hex"]
    if contrast_ratio(ui_rule, "#F2EEE5") < 3.2:
        ui_rule = e["tokens"]["accent"]["hex"]
    if contrast_ratio(ui_rule, "#F2EEE5") < 3.2:
        ui_rule = "#17150F"
    surface = e["tokens"]["surface"]["hex"]
    bgc = e["tokens"]["bg"]["hex"]
    primary = e["tokens"]["primary"]["hex"]
    accent = e["tokens"]["accent"]["hex"]
    tint = mix(surface, primary, 0.10)
    tint2 = mix(surface, primary, 0.20)
    deep = mix(primary, "#000000", 0.16)
    accent_tint = mix(bgc, accent, 0.10)
    hero_num = primary if contrast_ratio(primary, tint) >= 4.5 else e["tokens"]["ink"]["hex"]
    state_css = ""
    if e["scenario"] == "web" and e["states"]:
        state_css = "\n  " + " ".join(
            f"--p-{STATE_VAR_NAMES[key]}:{e['states'][key]['hex']};" for key in STATE_VAR_NAMES
        ) + "\n"
    tags = "".join(f'<span class="tag mood">{h(m)}</span>' for m in e["mood"])
    keys = "".join(f'<span class="tag key">{h(k)}</span>' for k in e["keywords"])
    demo = render_ppt_demo(e) if e["scenario"] == "ppt" else render_web_demo(e)
    counterpart_html = ""
    if counterpart:
        counterpart_html = f'<a class="xlink" href="../{counterpart["url"]}">同行业 · {SCENARIO_LABEL[counterpart["scenario"]]} 版 →</a>'
    return f'''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{h(e["title"])} · {h(e["industry"])} {SCENARIO_LABEL[e["scenario"]]} — 色鉴 ATLAS</title>
<style>
:root{{
  --paper:#F2EEE5; --paper2:#FAF7F0; --a-ink:#17150F; --a-muted:#6C6455; --a-line:#CFC7B6; --a-red:#B0472E;
  --serif:"Noto Serif CJK SC","Source Han Serif SC","Songti SC",Georgia,serif;
  --sans:"Noto Sans CJK SC","Source Han Sans SC","PingFang SC","Microsoft YaHei",sans-serif;
  --mono:"JetBrains Mono","SFMono-Regular",Consolas,"Liberation Mono",monospace;
  --p-bg:{e["tokens"]["bg"]["hex"]}; --p-surface:{e["tokens"]["surface"]["hex"]};
  --p-ink:{e["tokens"]["ink"]["hex"]}; --p-muted:{e["tokens"]["muted"]["hex"]};
  --p-primary:{e["tokens"]["primary"]["hex"]}; --p-accent:{e["tokens"]["accent"]["hex"]};
  --p-line:{e["tokens"]["line"]["hex"]};
  --p-on-primary:{e["on_primary"]}; --p-on-accent:{e["on_accent"]};
  --p-c1:{e["series"][0]["hex"]}; --p-c2:{e["series"][1]["hex"]}; --p-c3:{e["series"][2]["hex"]}; --p-c4:{e["series"][3]["hex"]};
  --p-tint:{tint}; --p-tint2:{tint2}; --p-deep:{deep}; --p-accent-tint:{accent_tint};
  --p-hero-num:{hero_num};
  {state_css}
  --ui-rule:{ui_rule};
}}
{CARD_CSS.replace("__GRAIN__", GRAIN_URI)}
{WEB_DEMO_EXTRA_CSS if e["scenario"] == "web" else ""}
</style>
</head>
<body>
<div class="grain" aria-hidden="true"></div>
<header class="topbar">
  <a class="brand" href="../index.html">色鉴<small>ATLAS</small></a>
  <span class="topmeta">NO.{e["no"]:02d} / SCENARIO {SCENARIO_LABEL[e["scenario"]]}</span>
  <div class="topright">
    {counterpart_html}
    <a href="../index.html#library">← 返回图谱</a>
  </div>
</header>
{render_spine(e)}
<main>
  <section class="hero">
    <div>
      <div class="eyebrow"><span class="dot" style="background:{e["tokens"]["primary"]["hex"]}"></span>{h(e["industry_en"]).upper()} · {h(e["industry"])} · {SCENARIO_LABEL[e["scenario"]]}</div>
      <h1>{h(e["title"])}<em>{h(e["title_en"])}</em></h1>
      <p class="desc">{h(e["description"])}</p>
      {f'<p class="intro-note"><b style="color:var(--a-ink);font-weight:500">行业观察</b> · {h(e["intro"])}</p>' if e["intro"] else ''}
      <div class="tags">{tags}{keys}</div>
    </div>
    <aside class="hero-side">
      <div class="bigno">{e["no"]:02d}</div>
      <div class="meta-list">
        <b>{h(e["cluster_name"])}</b>
        场景 · {SCENARIO_CN[e["scenario"]]}<br>
        {('令牌 · 7 核心 + 11 状态 + 4 系列' if e["scenario"] == "web" else '令牌 · 7 + 4 系列')}<br>
        对比度 · 已实测<br>
        ID · {h(e["id"])}
      </div>
    </aside>
  </section>
  <div class="swatch-head"><span>色板 / SWATCHES</span><span>点击色块复制 HEX</span></div>
  {render_swatches(e)}
  <section class="meta">
    {render_token_table(e)}
    {render_aside(e)}
  </section>
  {render_states(e)}
  {render_shared_mini(shared, e["is_dark"]) if e["scenario"] == "web" else ""}
  <section class="demo">
    <div class="demo-head">
      <h2>效果页 · {SCENARIO_LABEL[e["scenario"]]}</h2>
      <p>{h(e["industry"])} / {h(e["title_en"])}<br>示例文案与数字仅用于配色演示</p>
    </div>
    <div class="demo-mat">{demo}</div>
  </section>
  {render_strip(e)}
  {render_code(e)}
  {render_refs(e)}
  {render_pager(e, prev_e, next_e)}
</main>
<footer class="sitefoot-main">
  <span>色鉴 ATLAS · 行业配色图谱 · {e["no"]:02d} / {e["id"]}</span>
  <span>调研型色卡 · 非任何品牌的官方 VI</span>
</footer>
<div class="toast" id="toast" role="status" aria-live="polite"></div>
<script>{CARD_JS}</script>
</body>
</html>
'''


# --------------------------------------------------------------------------
# index page
# --------------------------------------------------------------------------

PROMPT_1 = """你是行业视觉与配色顾问。请先读取本目录的 palettes.json（或打开 index.html，读取 id="palette-data" 中的 JSON）以及 shared-tokens.json（或 id="shared-data" 中的 JSON），不要凭记忆自创配色。

【任务】
根据我的场景，从图谱中选出最合适的 1–2 套色卡；如果同时需要文档和网页，请各选 1 套，并说明如何保持同一品牌气质。

【评分权重】
行业契合 35% ｜ 场景契合 25%（PPT/Word 还是 Web）｜ 情绪与风格 20% ｜ 可用性 15%（对比度、投影/深色环境）｜ 差异化 5%（避免默认 AI 紫蓝渐变）

【判断规则】
1. 先按行业锁定候选（industry、keywords、mood 字段）。
2. 再按媒介过滤 scenario：ppt = PPT/Word；web = 网页/产品界面。
3. 用 notes 与 contrast 校验气质和可读性。
4. 深色 Web 只在确实有夜间/沉浸场景时推荐。
5. 不允许改动核心 token，也不允许另造状态色；Web 场景直接使用 states 中的派生值（hover / pressed / soft / surface-alt / border-strong / disabled / focus）。
6. 功能状态 success / warning / danger / info 与中性阶一律使用 shared-tokens.json 的共享层；浅色界面用 functional.light，深色界面用 functional.dark，不得按行业重造。
7. 只能调整面积、透明度、字号与版式。

【输出格式】
- 色卡：id / 行业 / 场景 / 名称 / 匹配度
- 理由：3 条以内，对应上面的评分维度
- 令牌：bg、surface、ink、muted、primary、accent、line 的 HEX 与用途
- 配比：60-30-10 的具体建议
- 落地：PPT/Word 字号与主题色设置，或前端 CSS 变量代码块（Web 含 states / on-* 状态色）
- 状态：如涉及功能反馈，附 shared 的 success / warning / danger / info 与中性阶用法
- 风险：1 条最容易翻车的点

【我的场景】
<行业：____；媒介：PPT / Word / 网页；受众：____；氛围：____；禁忌：____；明暗：浅色 / 深色 / 不限>"""

PROMPT_2 = """基于已选色卡 {色卡 id}，把我的现有应用改成这套配色。

【硬性约束】
- 只使用色卡里的 token，不得把 primary 替换成“看起来更高级”的相近色。
- 映射：页面底 = bg；卡片 = surface；标题 = ink；次要文字 = muted；主按钮/品牌 = primary；数据高亮 = accent（面积 ≤ 10%）；边框 = line；图表 = c1..c4。
- 交互状态使用 states：primary-hover / primary-pressed / primary-soft / surface-alt / border-strong / disabled-bg / disabled-ink / focus-ring 及其 on-* 文字色；禁止自创 hover 或禁用色。
- 功能色与中性阶使用 shared-tokens.json：浅色 functional.light，深色 functional.dark；success / warning / danger / info 不允许按行业重造。
- 若现有品牌色与 primary 冲突，先给“保留品牌色”的替代方案，不要直接覆盖。

【输出】
1. 完整 :root CSS 变量
2. 深色模式对应值（重新校验对比度）
3. 3 处最容易出问题的可访问性/版式问题
4. 一份 20 行以内的示例组件（按钮、卡片或表格）

我的技术栈：<HTML/CSS / React / Tailwind / Vue / 移动端>"""

PROMPT_3 = """你没有文件访问权限。请打开这个静态站点：
<本目录绝对路径>/index.html

从页面底部 id="palette-data" 的 <script type="application/json"> 读取全量色卡（含 tokens、states、keywords、mood、scenario、contrast），或直接读取 palettes.json；功能色与中性阶读取 id="shared-data" 或 shared-tokens.json。

然后按以下步骤匹配：
1. 从我的描述中提取：行业、媒介（PPT/Word/网页）、受众、情绪、明暗、禁忌；
2. 对每套色卡按「行业 35% + 场景 25% + 情绪 20% + 可用性 15% + 差异化 5%」打分；
3. 输出前 3 名，并只对第 1 名给出完整令牌与落地代码；
4. 如果前 3 名中有明显的“AI 默认紫蓝”嫌疑，直接降权并说明。

我的场景：<用一句话描述，例如：给一家城商行做董事会年报 PPT，投影偏暗，要稳重但不要死板>"""


def render_index(entries, warnings, shared) -> str:
    n = len(entries)
    industries = len({e["industry_slug"] for e in entries})
    dark = sum(1 for e in entries if e["is_dark"])
    build_date = dt.date.today().strftime("%Y.%m")
    scenario_counts = {s: sum(1 for e in entries if e["scenario"] == s) for s in SCENARIOS}
    group_counts = {cid: sum(1 for e in entries if e["cluster_id"] == cid) for cid, _ in CLUSTERS}

    # hero spectrum
    spectrum = "".join(
        f'<i style="background:{e["tokens"]["primary"]["hex"]}" title="{h(e["industry"])} · {h(e["title"])}"></i>'
        for e in entries
    )
    # library cards
    pcs = []
    for e in entries:
        strip = "".join(
            f'<i style="background:{e["tokens"][r]["hex"]}"></i>' for r in ["bg", "surface", "primary", "accent", "ink", "muted", "line"]
        )
        scenario_aliases = (
            "ppt word 幻灯片 文档 汇报 演示 课件 白皮书"
            if e["scenario"] == "ppt" else
            "web ui 网页 网站 官网 前端 后台 界面 落地页 产品页 小程序 dashboard"
        )
        search_text = " ".join([
            e["industry"], e["industry_en"], e["industry_slug"], e["title"], e["title_en"],
            e["scenario"], e["scenario_label"], e["scenario_cn"], scenario_aliases, e["cluster_name"],
            " ".join(e["mood"]), " ".join(e["keywords"]), e["description"],
        ]).lower()
        pcs.append(
            f'<article class="pcard" data-scenario="{e["scenario"]}" data-group="{e["cluster_id"]}" data-search="{h(search_text)}">'
            f'<a href="{e["url"]}"><div class="pstrip">{strip}</div>'
            f'<div class="pbody"><div class="pmeta"><span>NO.{e["no"]:02d}</span><span>{h(e["industry"])} · {SCENARIO_LABEL[e["scenario"]]}</span></div>'
            f'<h3>{h(e["title"])}<em>{h(e["title_en"])}</em></h3>'
            f'<p class="pk">{h(e["description"])}</p>'
            f'<div class="pfoot"><span>{h(" / ".join(e["keywords"][:3]))}</span><span class="arrow">→</span></div></div></a></article>'
        )
    # group chips
    chips = '<button class="on" data-group-filter="all">全部集群</button>'
    for cid, cname in CLUSTERS:
        chips += f'<button data-group-filter="{cid}">{h(cname)} <span style="opacity:.55">{group_counts.get(cid,0)}</span></button>'
    # data script
    data_for_js = []
    for e in entries:
        data_for_js.append({
            "id": e["id"],
            "no": e["no"],
            "cluster_id": e["cluster_id"],
            "cluster_name": e["cluster_name"],
            "industry": e["industry"],
            "industry_en": e["industry_en"],
            "industry_slug": e["industry_slug"],
            "scenario": e["scenario"],
            "scenario_label": e["scenario_label"],
            "scenario_cn": e["scenario_cn"],
            "title": e["title"],
            "title_en": e["title_en"],
            "mood": e["mood"],
            "keywords": e["keywords"],
            "description": e["description"],
            "tokens": {r: {"hex": e["tokens"][r]["hex"], "name": e["tokens"][r]["name"], "usage": e["tokens"][r]["usage"]} for r in TOKEN_ROLES},
            "on_primary": e["on_primary"],
            "on_accent": e["on_accent"],
            "series": e["series"],
            "type_note": e["type_note"],
            "notes": e["notes"],
            "proportion": e["proportion"],
            "contrast": e["contrast"],
            "states": e["states"],
            "states_contrast": e["states_contrast"],
            "intro": e["intro"],
            "is_dark": e["is_dark"],
            "url": e["url"],
            "refs": e["refs"],
        })
    data_json = json.dumps(data_for_js, ensure_ascii=False, separators=(",", ":"))
    data_json = data_json.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    shared_json = json.dumps(shared, ensure_ascii=False, separators=(",", ":")) if shared else "{}"
    shared_json = shared_json.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")

    # sources
    source_rows = []
    seen_urls = set()
    for e in entries:
        for r in e["refs"]:
            if r["url"] in seen_urls:
                continue
            seen_urls.add(r["url"])
            source_rows.append(
                f'<li><span>{h(e["industry"])}</span><a href="{h(r["url"])}" target="_blank" rel="noopener">{h(r["label"])}</a></li>'
            )
    sources_html = "".join(source_rows) or "<li><span>—</span>暂无参考链接</li>"

    examples = [
        "城商行董事会年报 PPT，投影偏暗，要稳重但不要死板",
        "私立医院官网首页，干净可信，不要冷冰冰",
        "精品咖啡品牌落地页，温暖有质感，浅色",
        "律所官网，专业但不要蓝色，要克制",
        "面向开发者的 API 文档站，深色主题",
        "儿童教育机构招生海报与家长会 PPT",
        "新能源车企发布会大屏，科技感但要高级",
        "公益基金会年度报告与官网，有温度不煽情",
    ]
    ex_html = "".join(f'<button class="ex" data-example="{h(x)}">{h(x)}</button>' for x in examples)

    # prompts
    prompt1 = h(PROMPT_1)
    prompt2 = h(PROMPT_2)
    prompt3 = h(PROMPT_3.replace("<本目录绝对路径>", "本仓库根目录"))

    return f'''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>色鉴 ATLAS · 行业配色图谱 — {industries} 个行业 × PPT/Word + Web</title>
<meta name="description" content="{industries} 个行业、{n} 套经过对比度校验的配色方案，覆盖 PPT/Word 与前端网页；附 AI 检索提示词与场景速配。">
<link rel="alternate" type="application/json" href="palettes.json">
<style>
{INDEX_CSS.replace("__GRAIN__", GRAIN_URI)}
</style>
</head>
<body>
<div class="grain" aria-hidden="true"></div>
<header class="topbar">
  <div class="wrap">
    <a class="brand" href="#">色鉴<small>ATLAS</small></a>
    <nav class="navlinks">
      <a href="#library">色卡库</a>
      <a href="#matcher">场景速配</a>
      <a href="#shared">共享色</a>
      <a href="#ai" class="ai">AI 检索</a>
      <a href="#method">方法</a>
    </nav>
  </div>
</header>
<main>
  <section class="hero">
    <div class="wrap">
      <div class="hero-grid">
        <div>
          <div class="kicker">INDUSTRY PALETTE ATLAS · {build_date}</div>
          <h1>行业<br><em>配色图谱</em></h1>
          <p class="lede">这里没有一套默认的紫蓝渐变。<b>{industries} 个行业、{n} 套色卡</b>，给 PPT / Word 一套，给网页与产品一套；Web 色卡还带 11 个已校验的交互状态色。每一套都能追溯到行业惯例、媒介约束和实测对比度。</p>
          <div class="hero-actions">
            <a class="btn solid" href="#library">浏览 {n} 套色卡 →</a>
            <a class="btn line" href="#ai">复制给 AI 的检索提示</a>
          </div>
        </div>
        <aside class="hero-aside">
          <div class="stats">
            <div class="stat"><b>{industries}</b><span>行业</span></div>
            <div class="stat"><b>{n}</b><span>色卡</span></div>
            <div class="stat"><b>7</b><span>核心令牌</span></div>
            <div class="stat"><b>11</b><span>网页状态色</span></div>
          </div>
          <div class="hero-note"><b>NO PURPLE GRADIENTS.</b><br>文档 7+4；网页再加 11 个派生状态；另有 4 功能色 + 10 级中性阶全站共享。</div>
        </aside>
      </div>
      <div class="spectrum" aria-label="色卡主色一览">{spectrum}</div>
      <div class="spectrum-meta"><span>{n} PRIMARIES, ONE LINE.</span><span>按图谱顺序 · 悬停查看</span></div>
      <div class="manifesto">
        <article><b>01</b><h2>不是灵感板，<br>是行业惯例的抽样。</h2><p>银行的金与海军蓝、律所的勃艮第、医院的青绿、出版的纸黑——颜色背后是监管、媒介与材料约束。</p></article>
        <article><b>02</b><h2>文档与网页，<br>是两套逻辑。</h2><p>文档要过投影、打印、灰度；网页要处理按钮、表格、深色模式。同一品牌，给两套可落地的令牌。</p></article>
        <article><b>03</b><h2>拒绝默认的<br>AI 紫蓝。</h2><p>每套色卡都有真实的行业参照与实测对比度；AI 要做的不是“凭感觉好看”，而是在受约束的库里检索。</p></article>
      </div>
    </div>
  </section>

  <section class="sec" id="ai">
    <div class="ai-panel">
      <div class="ai-inner">
        <div class="ai-head">
          <div><div class="kicker">AI RETRIEVAL</div><h2>让 AI 先查图谱，<br>再写代码 / 做 PPT。</h2></div>
          <p>直接问「给我一套高级配色」，模型会回到同一套平均审美。给它一个受约束的语料库、明确的评分规则和落地格式，结果才会稳定、可用、有行业感。</p>
        </div>
        <div class="ai-steps">
          <div class="ai-step"><b>STEP 01</b><h3>给它数据</h3><p>读取 <code>palettes.json</code>，或页面底部的内嵌 JSON。不要让它凭记忆选色。</p></div>
          <div class="ai-step"><b>STEP 02</b><h3>给它约束</h3><p>行业、媒介、受众、情绪、禁忌、明暗，六项写清楚；场景速配可以直接试用。</p></div>
          <div class="ai-step"><b>STEP 03</b><h3>给它格式</h3><p>只输出色卡里存在的令牌，禁止自创颜色；CSS 变量或 Office 主题色二选一。</p></div>
        </div>
        <div class="prompt-card">
          <div class="prompt-head"><span>检索提示词 · COPY &amp; USE</span><button data-copy-target="#prompt-1">复制提示词</button></div>
          <pre id="prompt-1">{prompt1}</pre>
        </div>
        <details>
          <summary>提示词 2 · 把选中的色卡应用到现有项目</summary>
          <div class="prompt-sub"><span>PROMPT 02 · APPLY EXISTING UI</span><button data-copy-target="#prompt-2">复制提示词 2</button></div>
          <pre id="prompt-2">{prompt2}</pre>
        </details>
        <details>
          <summary>提示词 3 · AI 没有文件权限时的检索方式</summary>
          <div class="prompt-sub"><span>PROMPT 03 · NO FILE ACCESS</span><button data-copy-target="#prompt-3">复制提示词 3</button></div>
          <pre id="prompt-3">{prompt3}</pre>
        </details>
        <div class="ai-data">
          <span>数据入口</span>
          <code>palettes.json</code><span class="sep">/</span>
          <code>shared-tokens.json</code><span class="sep">/</span>
          <code>&lt;script id="shared-data"&gt;</code><span class="sep">/</span>
          <a href="palettes.json" download>下载色卡 JSON</a><span class="sep">/</span>
          <a href="shared-tokens.json" download>下载共享层 JSON</a><span class="sep">/</span>
          <button data-copy-target="#prompt-1" style="border-bottom:1px solid #6A6250;color:#E3DACA;padding:0;font:inherit">复制主提示词</button>
          <button id="copy-all" style="border-bottom:1px solid #6A6250;color:#E3DACA;padding:0;font:inherit">复制全量色卡 JSON</button>
          <span class="sep">/</span>
          <span>{n} 套 · 字段含 tokens / states / series / contrast；共享层含 functional / neutrals</span>
        </div>
      </div>
    </div>
  </section>

  <section class="sec" id="matcher">
    <div class="wrap">
      <div class="sec-head">
        <div><div class="kicker">SCENE MATCHER</div><h2>场景速配</h2></div>
        <p class="sub">用一句话描述行业、媒介、情绪。匹配器会按关键词、场景与明暗偏好打分，给出最接近的 3 套。它和上面给 AI 的提示词使用同一套思路。</p>
      </div>
      <div class="matcher-box">
        <div>
          <textarea class="mtextarea" id="scene" placeholder="例如：城商行董事会年报 PPT，投影偏暗，要稳重但不要死板"></textarea>
          <div class="examples">{ex_html}</div>
        </div>
        <button class="mbtn" id="match-btn">匹配色卡 →</button>
      </div>
      <div class="match-note">Ctrl / ⌘ + Enter 也可匹配 · 结果只用于检索，不替代设计判断</div>
      <div class="match-results" id="match-results"></div>
    </div>
  </section>

  {render_shared_section(shared)}

  <section class="sec" id="library">
    <div class="wrap">
      <div class="sec-head">
        <div><div class="kicker">THE LIBRARY</div><h2>色卡库</h2></div>
        <p class="sub">{scenario_counts["ppt"]} 套 Office 文档色卡 + {scenario_counts["web"]} 套 Web/UI 色卡。每套另有 4 个图表系列色；Web 色卡在 7 个核心令牌外，再加 11 个派生状态色。</p>
      </div>
      <div class="controls">
        <div class="seg">
          <button class="on" data-scenario-filter="all">全部场景</button>
          <button data-scenario-filter="ppt">PPT / WORD</button>
          <button data-scenario-filter="web">WEB / UI</button>
        </div>
        <div class="groups">{chips}</div>
        <label class="search"><input id="search" type="search" placeholder="搜行业、媒介、情绪…" autocomplete="off"><span id="query-note">检索：全部</span></label>
      </div>
      <div class="countline"><span id="count">{n} / {n} 套</span><span>点击色卡查看效果页 · 色值可点击复制</span></div>
      <div class="grid" id="grid">
        {"".join(pcs)}
        <div class="no-results" id="no-results" hidden>没有匹配的色卡。试试行业词（医院 / 咖啡 / 律所）、媒介词（PPT / 网页）或情绪词（稳重 / 温暖 / 深色），也可以清除筛选。</div>
      </div>
      <p style="font-family:var(--sans);font-size:11.5px;line-height:1.8;color:var(--muted);margin-top:18px">注：色卡是对行业惯例的抽象，不是任何品牌的官方 VI；用于正式品牌项目前，请核对对应企业的现行规范。</p>
    </div>
  </section>

  <section class="sec" id="method">
    <div class="wrap">
      <div class="sec-head">
        <div><div class="kicker">METHOD</div><h2>方法与边界</h2></div>
        <p class="sub">颜色不是玄学。这里把“为什么选它”拆成可检查的约束：行业参照、媒介特性、对比度、面积配比。</p>
      </div>
      <div class="method">
        <div>
          <h3>三条硬规则</h3>
          <ul>
            <li><b>60-30-10</b>：底色 60%，主色 30%，强调色 10%。强调色从来不是“再亮一点”。</li>
            <li><b>对比度</b>：正文 ink/bg ≥ 7:1；次要文字 ≥ 4.5:1；按钮文字色自动取白或黑中对比度更高者。</li>
            <li><b>媒介分离</b>：Office 色卡以浅底、投影/打印可读为先；Web 色卡以界面状态、深色模式、弱视可读为先。</li>
          </ul>
          <h3>怎么用它</h3>
          <ul>
            <li><b>PPT / Word</b>：先选文档色卡，把 primary 设为“强调 1”，accent 设为“强调 2”，bg 设为“浅色 1”；不要保留 Office 默认主题色。</li>
            <li><b>网页</b>：复制卡片底部的 CSS 变量（含 11 个状态色）；主按钮用 primary + on-primary，hover/pressed 用 states，accent 只标数据高点；功能反馈与中性阶用全站共享层，不要自创；深色模式要重新跑对比度。</li>
            <li><b>给 AI</b>：把 palettes.json 或本页内嵌 JSON 交给它，用“AI 检索”里的提示词限制评分与输出格式。</li>
          </ul>
          <p style="margin-top:16px">重新生成：<code>python3 tools/build.py</code>。改色卡只需编辑 <code>research/*.json</code>，不要手改生成的 HTML。</p>
        </div>
        <div>
          <h3>调研与数据来源</h3>
          <p>每个行业先检索品牌视觉、官网与行业色库，再抽象成“行业色”，并记录 2 条参考链接。色卡不是某个品牌的复刻，也不构成官方建议。</p>
          <p>覆盖 {industries} 个行业、{n} 套色卡；其中深色 Web {dark} 套（限开发者工具、影视、游戏等确有夜间惯例的行业）。Office 与 Web 各自独立定色，共享行业气质但不强行同色。网页色卡在 7 个核心令牌之外，自动派生 11 个交互/结构状态色并逐一校验对比度；文档色卡保持 7+4，不引入交互噪音。另有全站共享层：4 个功能色（浅色 / 深色两套）+ 10 级中性阶，跨全部色卡共用，行业色卡不重造成功 / 失败 / 警告色。</p>
          <details>
            <summary>查看全部行业参考来源（{len(seen_urls)} 条）</summary>
            <ul class="sources">{sources_html}</ul>
          </details>
        </div>
      </div>
    </div>
  </section>
</main>

<footer class="footer">
  <div class="wrap">
    <span>色鉴 ATLAS · 行业配色图谱 · {build_date}</span>
    <span>{n} PALETTES / {industries} INDUSTRIES / 7 TOKENS + 4 SERIES</span>
    <span>本地静态站点 · 无外部依赖 · <b>index.html</b></span>
  </div>
</footer>
<div class="toast" id="toast" role="status" aria-live="polite"></div>
<script type="application/json" id="shared-data">{shared_json}</script>
<script type="application/json" id="palette-data">{data_json}</script>
<script>{INDEX_JS}</script>
</body>
</html>
'''


# --------------------------------------------------------------------------
# build pipeline
# --------------------------------------------------------------------------

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build the Industry Palette Atlas")
    ap.add_argument("--research", default=str(ROOT / "research"), help="调研 JSON 目录或单文件")
    ap.add_argument("--out", default=str(ROOT), help="输出目录")
    args = ap.parse_args(argv)

    research = Path(args.research)
    if not research.exists():
        print(f"找不到调研数据：{research}", file=sys.stderr)
        return 1
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    cards_dir = out / "cards"
    cards_dir.mkdir(parents=True, exist_ok=True)

    warnings: list[str] = []
    clusters, load_warnings = load_research(research)
    warnings.extend(load_warnings)
    if not clusters:
        print("没有找到有效的调研 JSON（至少需要一个含 industries 的文件）。", file=sys.stderr)
        return 1
    shared = load_shared(ROOT / "shared-tokens.json", warnings)
    entries = build_entries(clusters, warnings)
    if not entries:
        print("没有生成任何色卡。", file=sys.stderr)
        return 1
    check_duplicates(entries, warnings)
    if len(entries) < 30:
        warnings.append(f"色卡总数 {len(entries)} < 30，未达到需求下限")

    # clean stale card files
    for f in cards_dir.glob("*.html"):
        f.unlink()

    by_key = {(e["industry_slug"], e["scenario"]): e for e in entries}
    for i, e in enumerate(entries):
        prev_e = entries[i - 1] if i > 0 else None
        next_e = entries[i + 1] if i + 1 < len(entries) else None
        counter_scenario = "web" if e["scenario"] == "ppt" else "ppt"
        counterpart = by_key.get((e["industry_slug"], counter_scenario))
        filename = Path(e["url"]).name
        (cards_dir / filename).write_text(render_card(e, prev_e, next_e, counterpart, shared), encoding="utf-8")

    public = []
    for e in entries:
        public.append({k: e[k] for k in (
            "id", "no", "cluster_id", "cluster_name", "industry", "industry_en", "industry_slug",
            "intro", "scenario", "scenario_label", "scenario_cn", "title", "title_en", "mood",
            "keywords", "description", "proportion", "tokens", "on_primary", "on_accent", "contrast",
            "series", "type_note", "notes", "demo", "refs", "url", "is_dark",
            "states", "states_contrast",
        )})
    (out / "palettes.json").write_text(json.dumps(public, ensure_ascii=False, indent=2), encoding="utf-8")

    warnings = sorted(set(warnings))
    (out / "index.html").write_text(render_index(entries, warnings, shared), encoding="utf-8")

    industries = len({e["industry_slug"] for e in entries})
    dark = sum(1 for e in entries if e["is_dark"])
    try:
        source_display = str(research.resolve().relative_to(ROOT.resolve()))
    except ValueError:
        source_display = str(research)
    lines = [
        "色鉴 ATLAS · build report",
        f"generated  {dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"source     {source_display}",
        f"industries {industries}",
        f"palettes   {len(entries)}  (ppt {sum(1 for e in entries if e['scenario']=='ppt')} / web {sum(1 for e in entries if e['scenario']=='web')})",
        f"shared     4 functional x 2 modes + 10 neutrals" if shared else "shared     MISSING",
        f"dark-web   {dark}",
        f"warnings   {len(warnings)}",
        "",
    ]
    if warnings:
        lines.extend("- " + w for w in warnings)
    report = "\n".join(lines) + "\n"
    (out / "build-report.txt").write_text(report, encoding="utf-8")
    print(report)
    print(f"OK  cards/{len(entries)} + index.html + palettes.json → {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())