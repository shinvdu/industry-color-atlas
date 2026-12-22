#!/usr/bin/env bash
# 生成站点并把“可公开文件”同步到 site/，避免 research/、tools/ 上到公网。
set -euo pipefail
cd "$(dirname "$0")/.."

python3 tools/build.py

rm -rf site
mkdir -p site/cards
cp index.html palettes.json shared-tokens.json 404.html site/
cp -a cards/. site/cards/

echo "staged: $(find site -type f | wc -l) files -> site/"
