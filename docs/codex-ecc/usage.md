# ECCの入口を使う

[English](../en/codex-ecc/usage.md) | **日本語**

[概要](README.md) · [導入手順](installation.md)

## 最初の操作

導入後、新しいCodexセッションを開きます。入口は通常の自動選択も有効です。
特定の入口を使いたい場合は、Codexの会話で次のように指定します。

```text
$product-qa ステージングで初回登録から利用開始まで試し、要求とのずれと失敗時の運用を報告してください。
$ecc-python このプロジェクトのPython実装を確認し、型と例外処理を整理してください。
$ecc-errors 外部APIの再試行を、失敗時の復旧と二重実行の防止を考慮して設計してください。
$ecc-security 認証処理の変更について、秘密情報と権限確認の扱いをレビューしてください。
$ecc-library このプロジェクトのDBマイグレーションに合う原本を選んで、移行手順を検討してください。
```

## 入口と原本

| 入口 | 用途・取得する原本 |
|---|---|
| `product-qa` | 実操作と受入検証。必要時に `product-lens`、`production-audit`、`e2e-testing` を参照 |
| `ecc-tdd` | 言語共通の`tdd-workflow`と対象技術のテスト手順 |
| `ecc-python` | Python実装の `python-patterns` |
| `ecc-errors` | 失敗処理・再試行の `error-handling` |
| `ecc-security` | 認証・秘密情報・安全性レビューの `security-review` |
| `ecc-library` | API・テスト・DB・Docker等の専門スキルを検索 |

ライブラリでは候補を最大5件に絞り、最初は該当する原本1〜3件を読みます。
原本が相対パスで別の資材を参照する場合は、原本の場所を基準に必要なものだけを取得します。
React・Cloudflare・GitHub・記憶管理は既存の専門スキルを優先します。
ユーザー、開発者、プロジェクトの現在の指示がECC原本より優先されます。

## ターミナルから調べる

リポジトリのルートから、検索と原本取得を実行できます。

```bash
python3 tools/ecc-on-demand/ecc_on_demand.py search 'Python テスト' --json
python3 tools/ecc-on-demand/ecc_on_demand.py search 'DB マイグレーション' --json
python3 tools/ecc-on-demand/ecc_on_demand.py resolve api-design --json
bash install_ecc.sh --doctor
```

検索は名前・説明と一部のプロジェクト構成を使います。候補が合わない場合は、英語の技術名や原本の名前で絞ってください。
`resolve` は本文のパス、スキルのディレクトリ、プラグインのルートと版を返します。本文全体は出力しません。
リポジトリ外では、導入された管理CLIを利用できます。詳細は[管理CLIのガイド](../ecc-on-demand.md)を参照してください。

## 保存先と利用範囲

管理CLIと復元情報はCodex設定先の `ecc-on-demand/`、入口はユーザー用のスキル配置先に保存します。
ECC原本はCodexのプラグインキャッシュにあります。原本の場所は毎回Codexのカタログから取得するため、更新後も新しい原本を参照します。

入口の利用は、ECCの再有効化・更新・インストールを自動実行する指示ではありません。
ECCの付属SessionStartフックによる、前回要約・instinct・学習済みスキルの自動読み込みは停止します。
Basic MemoryとCodexの会話再開は別の仕組みです。

導入や更新のエラーは[導入手順の「困ったとき」](installation.md#困ったとき)で確認してください。

## 納品前の実操作QA

対象URL、利用者の目的、合意済みの要求、操作できるテスト環境を伝えます。既定は報告のみです。例えば「決済完了後にサービスを使える」という要求なら、完了画面、利用権の反映、再ログイン、反映されない場合の問い合わせ対応まで確認します。実課金や外部送信は明示的に許可された範囲に限ります。

[Vercel Dogfood](https://github.com/vercel-labs/agent-browser) と [gstack /qa-only](https://github.com/garrytan/gstack/tree/main/qa-only) は任意です。このキットは両者を同梱・改変・自動導入しません。利用できるブラウザで検証し、操作できない経路は未検証とします。AIによる所見と実ユーザーの反応、合意との不一致と未確認の懸念を区別します。

## ECCの更新経路

- Linux / WSL2 の従来版は新しいリポジトリで `bash install_ecc.sh --apply` を実行すると入口が更新されます。ECC原本も更新する場合は `bash install_ecc.sh --update --apply` を使います。
- ポータブル版は `intelliforge update --only ecc --plugin --agent codex --apply` で安定版を確認します。ホスト管理版は公式のPlugin更新後に `intelliforge setup --only ecc --agent codex --refresh-ecc --apply` を使います。Claude は codex を claude に替えます。
- 通常の参照時は安定版を再取得しません。ポータブル版の取得済みタグ・コミットと任意原本の不足は `intelliforge kit-run ecc --agent codex -- doctor --json` で確認できます。コマンドの診断は実際のQA完了を意味しません。
