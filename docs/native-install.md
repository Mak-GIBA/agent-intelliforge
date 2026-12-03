# 標準コマンドでPluginとMCPを導入する

**日本語** | [English](en/native-install.md)

[README](../README.ja.md) · [OSとホスト](cross-platform.md)

Windowsネイティブ・macOS・Linuxで、CodexとClaude Codeの標準コマンドを使って7種のPluginを導入できます。補助ランタイムを最初に準備し、PluginとMCPの登録・更新・削除は各ホストで行います。既存のSkill・フックからの移行は別途行います。

## 初回の準備

Git、[uv](https://docs.astral.sh/uv/getting-started/installation/)、利用するホストのCLIを準備します。以下はPowerShellとBashで共通のコマンドです。

```text
uv tool install --python 3.12 "git+https://github.com/Mak-GIBA/agent-intelliforge.git"
intelliforge setup --agent codex --only workgraph,kotonoha
intelliforge setup --agent codex --only workgraph,kotonoha --apply
```

Claude Codeでは`--agent claude`、両方を準備する場合は`--agent both`を指定します。`--only`は必須です。`--apply`がなければ配置先と依存を表示するだけで、ダウンロードや設定変更は行いません。

選べるIDは`workgraph`、`ux-stack`、`repository-director`、`design-research`、`ecc`、`office`、`kotonoha`です。Herdrは従来のCLI方式で導入します。

`setup`は選択した補助ランタイムと依存を配置します。ホスト設定・Pluginキャッシュ・MCP登録は変更しません。再実行時は設定を保持し、編集された管理ファイル、所有者不明の配置先、従来版のSkillやWorkgraphフックとは競合として停止します。依存の取得に失敗した場合は再実行できます。取得途中の依存キャッシュは残ることがあります。

Workgraphは対応する既存のBasic Memory CLIを検証して再利用します。見つからない場合は専用環境にBasic Memory 0.24.1を準備し、MCPと検索・保存に同じCLIを使います。異なる版を無断更新せず、既存DBやノートも移行しません。保存プロジェクトと保存先は[Workgraphの設定](basic-memory-workgraph/installation.md)に従って明示的に設定します。

既存プロジェクトは`setup --only workgraph --memory-project codex-memory --apply`のように指定できます。`codex-memory`は実際の登録名に置き換えます。指定は補助ランタイム内に保存され、ホスト設定は変更しません。ClaudeはClaude側の設定を参照し、Codexの設定を必要としません。作業リポジトリの`.claude/basic-memory.json`または`.codex/basic-memory.json`があれば、そちらのプロジェクト指定を優先します。

UXのブラウザー評価にはNode.jsとPlaywrightが必要です。ClaudeでUX・研究を実験する場合はNode.js 24以降とMXCも必要です。LibreOffice・フォントなどの任意のOSツールは個別の導入手順に従います。

## Pluginを追加する

Codexの例です。必要なIDに置き換えて追加します。

```text
codex plugin marketplace add Mak-GIBA/agent-intelliforge
codex plugin add workgraph@agent-intelliforge
codex plugin add kotonoha@agent-intelliforge
codex plugin list --json
intelliforge doctor --agent codex --plugin --only workgraph,kotonoha
```

Claude Codeの例です。

```text
claude plugin marketplace add Mak-GIBA/agent-intelliforge
claude plugin install workgraph@agent-intelliforge --scope user
claude plugin install kotonoha@agent-intelliforge --scope user
claude plugin list --json
intelliforge doctor --agent claude --only workgraph,kotonoha
```

ホストで新しい会話を開き、Skillの検出、フックの信頼確認、MCPの接続を確認します。補助コマンドを呼ぶため、ホストの実行環境にも`intelliforge`がPATHから見えている必要があります。

同名のMarketplaceを従来のIntelliforge CLIで登録済みの場合は、登録元を自動置換せず、既存の導入方式を維持します。

## MCPを追加する

Basic Memory MCPはWorkgraph Pluginに含まれます。重ねて`mcp add`する必要はありません。起動コマンドは`intelliforge mcp workgraph --agent codex`または`--agent claude`です。

Office MCPは任意です。使うホストの`setup --only office --apply`を実行してから登録します。

```text
codex mcp add office-workbench -- intelliforge mcp office --agent codex
claude mcp add --transport stdio --scope user office-workbench -- intelliforge mcp office --agent claude
```

Figma・Whimsicalも任意です。Codexでは次のように追加・認証します。

```text
codex mcp add figma --url https://mcp.figma.com/mcp
codex mcp login figma
codex mcp add whimsical-remote --url https://mcp.whimsical.com/mcp
codex mcp login whimsical-remote
```

Claude Codeでは次のコマンドで追加し、`/mcp`から認証します。

```text
claude mcp add --transport http --scope user figma https://mcp.figma.com/mcp
claude mcp add --transport http --scope user whimsical-remote https://mcp.whimsical.com/mcp
```

登録、接続、認証、実際のツール利用は別に確認します。`doctor`の`runtime_ready`は補助ランタイム、`plugin_registered`はPluginの登録状態です。`mcp_authentication: not_tested`は認証と利用成功を確認していないことを示します。外部MCPの動作確認は読み取り操作から始めます。

## 更新と削除

共有CLIを更新し、選択した補助ランタイムを再準備します。Claudeでは`--agent claude`を指定します。

```text
uv tool upgrade agent-intelliforge
intelliforge setup --agent codex --only workgraph,kotonoha --apply
```

Pluginはホストで更新します。CodexではMarketplaceを更新後、対象Pluginを再取得します。

```text
codex plugin marketplace upgrade agent-intelliforge
codex plugin add workgraph@agent-intelliforge
claude plugin marketplace update agent-intelliforge
claude plugin update workgraph@agent-intelliforge --scope user
```

削除もホストで行います。別途準備したランタイムと保存済みメモリは保持されます。手動登録したMCPは、そのホストの`mcp remove`で解除します。

```text
codex plugin remove workgraph@agent-intelliforge
claude plugin uninstall workgraph@agent-intelliforge --scope user --keep-data
codex mcp remove office-workbench
claude mcp remove --scope user office-workbench
```

この方式のランタイム更新には`setup`を使います。従来の`intelliforge install/update/uninstall`は、標準コマンドで登録したPluginの管理を引き受けません。

## 検証範囲と公式資料

CIにはWindows・macOS・Linuxでの準備処理と標準Plugin/MCP登録の検査があります。使い捨てMCPの初期化・ツール一覧取得は別に検査します。登録やfixtureの成功は、実サービスの認証、モデルからのツール利用、すべての描画環境を検証したことにはなりません。

- [CodexのPlugin配布](https://developers.openai.com/plugins/build/plugins)
- [Claude CodeのMarketplace](https://code.claude.com/docs/en/plugins/create-marketplace)
- [Claude CodeのMCP](https://code.claude.com/docs/en/mcp)
- [Figma MCP](https://developers.figma.com/docs/figma-mcp-server/remote-server-installation/)
- [Whimsical MCP](https://whimsical.com/integrations/mcp)
