# Contributing

这是一个数据驱动的静态站点：色卡数据在 `research/*.json`，页面由 `tools/build.py` 生成。

## 本地构建

```bash
python3 tools/build.py
cat build-report.txt          # 必须 warnings 0
open index.html
```

生成并同步到发布目录：

```bash
bash tools/stage.sh
```

## 添加或修改色卡

1. 阅读 `SCHEMA.md`，在对应集群的 `research/<cluster>.json` 中修改或新增行业。
2. 每个行业必须恰好有两个 palette：`ppt` 与 `web`。
3. 每个 palette：7 个 token、4 个 series、2–3 条 notes、6–10 个 keywords。
4. 每个行业提供 2 条真实参考链接；不要编造 URL，不要复制某个品牌的完整 VI。
5. 保证构建报告 **0 告警**：
   - `ink/bg ≥ 7:1`
   - `muted/bg ≥ 4.5:1`
   - 按钮/状态文字 ≥ 4.5:1
6. Web 的 11 个状态色和 4 个功能色 / 中性阶由生成器/共享层维护，不要手写进调研 token。

## 共享层

- 功能色与中性阶在 `shared-tokens.json`，全站共用；不要给单个行业另造 success/warning/danger。
- 修改后重新构建，检查 `index.html#shared` 与 Web 卡片上的共享层预览。

## 提交前

- 运行 `python3 tools/build.py`，确认 `build-report.txt` 为 `warnings 0`。
- 检查生成出来的 `index.html` 与 `cards/` 是否一并更新（仓库包含构建产物）。
- 不要提交 `.aws-static-site/`、`aws-static-site.env`、`site/` 或任何 AWS 密钥。

## 许可

提交内容按仓库的 MIT License 授权。参考品牌名与外部链接仅用于行业语境，不代表任何品牌官方立场。