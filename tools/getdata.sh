#!/bin/sh
# 配る記事データ（包み）を取り出す：data.lock に書いた包み（Releases の data-…）の data.tar を受け取り、置き場所に広げる
#   記事データ・索引・百科ダンジョンのつながりとお題は Git に入れず、包みだけにある。Git の data/ にあるのは手で直す表だけ
#   使い方（リポジトリの一番上で）: sh tools/getdata.sh <置き場所>
#     public/data などの空の置き場所 … 包みを広げ、画面が遊ぶときに読む手で直す表（下の6つ）は Git のものに置き換える
#                                       （直したらすぐ届く。unhold.json など記事の索引に関わる表は、包みを作り直すまで包みのものを使う）
#     data …… Git の data/ の上に広げる。Git にある表はそのまま（調査の道具が、手で直した表を読めるように）
#   必要なもの：gh（GH_TOKEN）。リポジトリは GH_REPO か GITHUB_REPOSITORY（なければ y-krn/hyakka-kenten）
set -e
dst=${1:?置き場所を指定してください}
tag=$(head -1 data.lock | tr -d '[:space:]')
[ -n "$tag" ] || { echo "data.lock に包みの名前がありません"; exit 1; }
tmp=$(mktemp -d)
gh release download "$tag" -R "${GH_REPO:-${GITHUB_REPOSITORY:-y-krn/hyakka-kenten}}" -p data.tar -D "$tmp"
tar -xf "$tmp/data.tar" -C "$tmp" && rm "$tmp/data.tar"
test -f "$tmp/data/manifest.json" || { echo "包み $tag に目録（manifest.json）がありません"; exit 1; }
if [ "$dst" = data ]; then
  (cd data && find . -type f) | while read -r f; do rm -f "$tmp/data/$f"; done   # Git にあるファイルは包みのほうを捨てる
  cp -r "$tmp/data/." data/
else
  for f in exclude.json fix.json movedex.json playerdex.json fixa pref; do
    if [ -e "data/$f" ]; then rm -rf "$tmp/data/$f"; cp -r "data/$f" "$tmp/data/$f"; fi
  done
  mkdir -p "$dst" && cp -r "$tmp/data/." "$dst/"
fi
rm -rf "$tmp"
echo "包み $tag を $dst に広げた（$(find "$dst" -type f | wc -l) ファイル）"
