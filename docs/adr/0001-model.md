# 0001 · Python で Structurizr DSL を生成する

2026-12-19 採用。通常の同期は標準ライブラリだけを使う。モデルを検証して
Mermaid に変換する段階でのみ [Structurizr](https://github.com/structurizr/structurizr)
の [validate](https://docs.structurizr.com/validate) と [export](https://docs.structurizr.com/export) に依存する。

## 同じ注文システムでの比較

3 案とも、利用者からシステム、システムから決済先という 2 本の関係を表現できた。
内部を展開した図では利用者から API、API から DB と決済先への 3 本になる。
セットアップ後はローカルファイルで再実行できる。

| 方式と試験環境 | Memory での導入と再現性 | 保守と配布 |
|---|---|---|
| Python 3.14.4 + Structurizr 2026.10.26 (library 6.2.4)、OpenJDK 25.0.5.1 | DSL の明示 ID とソートで差分を安定化。Java は検証時のみ。直接 Java API を使うと通常同期にも JVM と依存解決が必要になる | 公式 [Java API](https://docs.structurizr.com/java/getting-started) と DSL が同じプロジェクトで保守されている。ソースは Apache-2.0。[配布 WAR](https://docs.structurizr.com/binaries) 約 210 MiB は別途取得し、ライセンスが必要な server は使わない |
| [buildzr 1.2.0](https://pypi.org/project/buildzr/1.2.0/) + Python 3.12.13 | JSON は 20 回一致し公式検証も成功。決済を除くと Orders の ID が 3 から 2 に変化。Memory と同一の Python に 14 パッケージ、仮想環境約 39 MiB | 2026-11-04 公開、Alpha。MIT で同梱 JAR に別の通知がある。ID の管理と環境依存が増える |
| [LikeC4 1.60.0](https://registry.npmjs.org/likec4/1.60.0) + Node 22.23.1、npm 10.9.8 | [Markdown 出力](https://likec4.dev/tooling/cli/) は再実行で一致。54 パッケージ約 131 MiB。標準 PATH では nvm の Node を検出できず、絶対パスなら成功。README の書込み先を隔離する必要がある | [MIT](https://github.com/likec4/likec4)。CLI とビューの機能が豊富。Node 22.22.3 以上と独自 DSL の追従が必要 |

Memory は一時ディレクトリで Python を -B -E -s で起動するため、ユーザーサイトや
環境変数を前提とするプラグインは導入が難しい。手書き DSL の再解釈は避ける。
[DSL の外部参照やスクリプト](https://docs.structurizr.com/dsl/parser)を受け付けず、
許可した値から作り直したモデルだけを公式ツールに渡す。利用者には WAR も候補ライブラリも
再配布しない。将来バージョンを変える際は両ビューの境界と向きを再検証する。

## 再現

リポジトリ直下から、ツールの導入用にネットワークが使える環境で実行する。
配布 URL は更新されるため version で確認する。試験した WAR の SHA-256 は
`495443517dc2186087c32c2eb6d762a9a265c8deabe509b072d49bea8d3049a4`。

```bash
trial=$(mktemp -d)
cp docs/adr/trials/* "$trial/"
cd "$trial"
curl -fLO https://download.structurizr.com/structurizr.war
java -jar structurizr.war version
java -jar structurizr.war validate -workspace workspace.dsl
java -jar structurizr.war export -workspace workspace.dsl -format mermaid
uv venv --python 3.12
uv pip install buildzr==1.2.0
env -i PATH=/bin:/usr/bin .venv/bin/python -B -E -s -X utf8 trial.py > w1.json
java -jar structurizr.war validate -workspace w1.json
java -jar structurizr.war export -workspace w1.json -format mermaid -output buildzr-out
sed '/payment/d' trial.py | .venv/bin/python > reduced.json
mkdir sample
mv orders.c4 sample/
npm install --no-audit --no-fund --save-exact likec4@1.60.0
node_modules/.bin/likec4 validate sample
node_modules/.bin/likec4 export markdown sample
```
