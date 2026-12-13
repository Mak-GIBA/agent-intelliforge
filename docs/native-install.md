# 1コマンドでPluginとMCPを導入する

**日本語** | [English](en/native-install.md)

[README](../README.ja.md) · [OSとホスト](cross-platform.md)

Gitが使える環境なら、1コマンドで依存の準備からCodex・Claude CodeへのPlugin登録、導入状態の検査まで実行できます。Python・uv・Node.js・ホストCLIがなくても開始できます。導入先はユーザー専用領域です。

## 初回の一括導入

macOS・LinuxではBashまたはZshから実行します。

```sh
curl -fsSL https://raw.githubusercontent.com/Mak-GIBA/agent-intelliforge/main/install_native.sh | sh -s -- --agent both --all --apply
```

WindowsではPowerShell 5.1以降で実行します。実行ポリシーの変更は不要です。

```powershell
& ([scriptblock]::Create((Invoke-RestMethod 'https://raw.githubusercontent.com/Mak-GIBA/agent-intelliforge/main/install_native.ps1'))) --agent both --all --apply
```

Codexだけなら`--agent codex`、Claudeだけなら`--agent claude`にします。省略時はCodexです。`--all`は次の7種を選びます。Herdrは含みません。

| ID | 用途 |
| --- | --- |
| `workgraph` | Basic Memoryと会話終了時の保存判定 |
| `ux-stack` | UX設計・ブラウザー評価 |
| `repository-director` | リポジトリ方針・文書・PR管理 |
| `design-research` | 調査・比較・実験 |
| `ecc` | 必要なECC原典の参照 |
| `office` | PDF・Word・PowerPointの処理 |
| `kotonoha` | 日本語の執筆・推敲 |

一部だけなら`--all`を`--only workgraph,kotonoha`などに置き換えます。`--apply`を外すとプレビューになり、ダウンロードや設定変更を行いません。初回スクリプトのプレビューは処理の概要を表示し、CLIのプレビューは対象ごとの配置計画を表示します。

CLIが導入済みなら、同じ処理を直接呼べます。

```text
intelliforge install --host-managed --agent both --all --apply
intelliforge install --host-managed --agent codex --only workgraph,kotonoha --json
```

## 対応環境と準備するもの

| OS | 自動導入の対象 |
| --- | --- |
| Windows | Windows 11 x64。CIでは互換のWindows Serverも検査 |
| macOS | 13以降、Intel x64・Apple Silicon ARM64 |
| Linux | Ubuntu 22.04以降・Debian 12以降、x64 |

[Git](https://git-scm.com/install/)は事前に用意してください。見つからなければ公式案内を表示して停止し、ランタイムの取得やホスト設定の変更には進みません。macOSのGitがCommand Line Toolsを必要とする場合も停止して案内します。macOS・Linuxの取得コマンドには`curl`が必要です。スクリプトを保存して起動する場合は`wget`も使えます。

不足するuv・Python 3.12・Node.js 24・選択したホストCLIを専用領域へ準備します。既存の対応版は再利用します。OSのパッケージマネージャーや`sudo`、グローバルなnpm設定は使いません。Chromiumに必要な共有ライブラリなどが不足していれば、OSへの自動導入はせず、案内して停止します。LibreOffice・フォント・Doclingなどの任意ツールは個別の導入手順に従います。

すべての選択対象のランタイムを準備した後、ホストの標準Plugin管理コマンドで登録します。CLIとMarketplaceには同じGitコミットを使います。特定の配布版を固定する場合は`--marketplace-ref`に40桁のコミットSHAを渡します。

## 保存先とPATH

既定の管理領域は、Windowsでは`%LOCALAPPDATA%\AgentIntelliforge`です。macOS・Linuxでは`${XDG_DATA_HOME:-~/.local/share}/agent-intelliforge`を使います。`--state-dir`または`INTELLIFORGE_STATE_DIR`で変更できます。

この領域の`bootstrap/bin`をユーザーのPATHへ追加します。Windowsでは現在のユーザーの環境変数を変更します。Bashでは`~/.bashrc`、Zshでは`${ZDOTDIR:-~}/.zshrc`に管理ブロックを追加します。完了後にターミナルとホストを開き直してください。ホストから`intelliforge`を呼べる必要があります。

永続的なPATH変更を避ける場合は`--no-modify-path`を付け、結果の`managed_bin`をホストの実行環境のPATHへ設定します。他のシェルを使う場合もこの方法を選べます。

## メモリの保存先

Workgraphは既存のBasic Memory CLIとプロジェクト設定を検証して再利用します。対応版は0.24.1です。CLIがなければ専用環境へ準備し、MCPと検索・保存で同じCLIを使います。異なる版、既存DB、ノートは自動更新・移行しません。

既存のプロジェクト指定がない初回環境では、ローカルの`agent-memory`を選び、管理領域の`memory/agent-memory`へ保存します。Basic Memory全体の既定プロジェクトや共有設定は変えません。既に同名のプロジェクトがあれば、その保存先を使います。

既存プロジェクトを選ぶ場合、または新しい名前と保存先を指定する場合は、次のようにします。

```text
intelliforge install --host-managed --only workgraph --memory-project my-memory --apply
intelliforge install --host-managed --only workgraph --memory-project new-memory --memory-dir /absolute/path/to/notes --apply
```

新しい名前には`--memory-dir`が必要です。既存プロジェクトを別のディレクトリへ向け直す指定は停止します。設定はホストごとに参照します。作業リポジトリに`.claude/basic-memory.json`または`.codex/basic-memory.json`があれば、該当ホストではその指定を優先します。詳しくは[Workgraphの設定](basic-memory-workgraph/installation.md)を参照してください。

## 任意のMCPと認証

Basic Memory MCPはWorkgraph Pluginに含まれるため、追加の登録は不要です。Office・Figma・Whimsicalは既定では登録しません。使うものを明示します。

```text
intelliforge install --host-managed --agent both --all --with-mcp office,figma,whimsical --apply
```

Office MCPにはOfficeの選択も必要です。登録にはホストの標準CLIを使い、Codexの外部MCPだけは、認証を開始しない公式app-server設定APIを使います。既存の同名MCPの内容が違う場合や無効化されている場合は保持して停止します。

インストール処理はログインやOAuth認証を開始しません。登録後にホストへログインします。Codexは`codex login`、Claudeは`claude auth login`を使います。外部MCPの認証は、Codexでは`codex mcp login figma`と`codex mcp login whimsical-remote`を使います。Claudeでは会話内の`/mcp`から認証します。ホストで新しい会話を開き、Skillの検出、フックの信頼確認、MCPの接続を確認してください。

結果の`installation_complete`は準備と登録の完了です。`runtime_ready`はランタイム、`plugin_registered`はPlugin登録の検査結果です。`authentication: not_tested`と`model_tool_use: not_tested`は、認証とモデルからの実利用を確認していないことを示します。実サービスの確認は読み取り操作から始めます。

## 競合と再実行

同じコマンドを再実行できます。準備に失敗した場合はPlugin登録へ進まず、完了した準備と取得済みキャッシュを残します。登録途中の失敗では、完了した登録を残し、結果に段階ごとの状態を表示します。

従来版のSkill・Workgraphフック、編集された管理ファイル、所有者不明の配置先は自動で取り込みません。同名のMarketplaceが別の登録元やコミットを指している場合も保持して停止します。既存環境の移行は別途行ってください。

## 更新と削除

同じ配布コミットでの再試行は、初回コマンドをもう一度実行します。別の配布コミットへ更新する場合は、まず`plugin marketplace list --json`で両ホストの登録元を確認してください。固定したMarketplaceの参照変更は自動化していません。変更を決めたホストで、標準コマンドを使って解除・再登録します。`NEW_SHA`を更新先の40桁SHAに置き換えます。

```text
codex plugin marketplace remove agent-intelliforge
codex plugin marketplace add https://github.com/Mak-GIBA/agent-intelliforge.git --ref NEW_SHA
claude plugin marketplace remove agent-intelliforge --scope user
claude plugin marketplace add https://github.com/Mak-GIBA/agent-intelliforge.git#NEW_SHA
```

初回スクリプトに同じ`--marketplace-ref NEW_SHA`を渡してCLIとランタイムを準備し、選択したPluginもホストで更新します。初回スクリプトで作った専用CLIは、そのスクリプトで更新してください。

```text
codex plugin add workgraph@agent-intelliforge
claude plugin update workgraph@agent-intelliforge --scope user
```

削除もホストで行います。別途準備したランタイムと保存済みメモリは残します。任意のMCPは`mcp remove`で解除します。

```text
codex plugin remove workgraph@agent-intelliforge
claude plugin uninstall workgraph@agent-intelliforge --scope user --keep-data
codex mcp remove office-workbench
claude mcp remove --scope user office-workbench
```

## 準備と登録を個別に行う場合

Git・uv・ホストCLIが準備済みなら、依存の準備と標準コマンドでの登録を分ける方式も使えます。`setup`はホスト設定やPluginキャッシュ、MCP登録を変更しません。

```text
uv tool install --python 3.12 "git+https://github.com/Mak-GIBA/agent-intelliforge.git"
intelliforge setup --agent codex --only workgraph,kotonoha --apply
codex plugin marketplace add Mak-GIBA/agent-intelliforge
codex plugin add workgraph@agent-intelliforge
codex plugin add kotonoha@agent-intelliforge
intelliforge doctor --agent codex --plugin --only workgraph,kotonoha
```

Claudeでは`setup --agent claude`を指定します。登録には`claude plugin install ID@agent-intelliforge --scope user`を使います。この方式のCLI更新は`uv tool upgrade agent-intelliforge`、ランタイム更新は`setup`です。従来の`intelliforge install/update/uninstall`は、標準コマンドで登録したPluginの管理を引き受けません。

## 検証範囲と公式資料

CIではWindows・macOS・Linuxの標準Plugin/MCP登録に加え、GitとOSの標準ツールだけがPATHに見える初回起動を検査します。Ubuntu・Debianの小さなコンテナーでも、管理者権限を外して初回起動を検査します。実サービスの認証、モデルからのツール利用、すべての描画環境は別途確認が必要です。

- [CodexのPlugin配布](https://developers.openai.com/plugins/build/plugins)
- [Codex app-server](https://developers.openai.com/codex/app-server/)
- [Claude CodeのMarketplace](https://code.claude.com/docs/en/plugins/create-marketplace)
- [Claude CodeのMCP](https://code.claude.com/docs/en/mcp)
- [uvの導入](https://docs.astral.sh/uv/getting-started/installation/)
- [Figma MCP](https://developers.figma.com/docs/figma-mcp-server/remote-server-installation/)
- [Whimsical MCP](https://whimsical.com/integrations/mcp)
