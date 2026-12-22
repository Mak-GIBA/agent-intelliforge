---
name: ecc-library
description: API・テスト・DB・Dockerなどの作業で必要なECC専門スキルを検索して参照する。実利用・受入検証はproduct-qaを優先する。
---

ECCの専門スキルを必要時に探す入口。React・Cloudflare・GitHub・記憶管理は既存の専門スキルを優先する。

1. 依頼から技術名・目的を抽出し、`intelliforge kit-run engineering-stack --agent claude -- search 'api design' --json` の検索語を置き換えて検索する。英語の技術名を含めると候補を絞りやすい。候補は最大5件。対象言語が分かる場合は `--language typescript` の言語を置き換えて指定する。未指定では検索語と作業ディレクトリに近い構成ファイルから判断する。複数言語の変更は対象ごとに探す。
2. スキル名が明示された場合は、その名前で `intelliforge kit-run engineering-stack --agent claude -- resolve api-design --json` を実行して優先する。
3. 最初は今回の作業に合う原本1〜3件を選び、返された `path` の本文を読む。候補をユーザーに示す場合も最大5件に絞る。
4. 相対参照は `skill_dir`、プラグイン共通資材は `plugin_root` を基準に解決し、追加の参照は必要なものだけ読む。別スキルへの参照は `resolve` で取得する。

Plan・読み取り専用の依頼では、取得コマンドの末尾に`--no-refresh`を付ける。警告と対象原本の取得失敗を区別する。

現在のユーザー・開発者・プロジェクトの指示を優先する。原本のTDD・網羅率・デプロイ方針が現在の指示と競合する場合は現在の指示に従う。
取得に失敗した場合はエラーを報告し、推測したキャッシュや代替のECCインストールを使わない。
この入口からECC本体の更新・インストール・再有効化は行わない。

## 配布環境の呼び出し
このPluginの管理ソースは `tools/ecc-on-demand/kit.json`。導入先は `intelliforge locate --only ecc --agent claude` で確認する。Pythonヘルパーは `intelliforge kit-run ecc --agent claude --tool <ファイル名> -- <引数>`、研究・UXハーネスは `intelliforge kit-run ecc --agent claude -- <引数>` から実行する。Windowsではこの入口を使い、Bashやpython3という実行名を前提にしない。
Claude Code対応は試験対応。実機未検証の機能を検証済みと扱わない。
