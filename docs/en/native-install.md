# Install Plugins and MCP servers with native commands

**English** | [日本語](../native-install.md)

[README](../../README.md) · [OS and host support](cross-platform.md)

Use the GitHub marketplace with Codex or Claude Code on native Windows, macOS, or Linux. Prepare selected helper runtimes first; the host manages Plugin and MCP registration, updates, and removal. Existing installations are migrated separately.

## Prepare once

Install Git, [uv](https://docs.astral.sh/uv/getting-started/installation/), and your host CLI. These commands work in PowerShell and Bash:

```text
uv tool install --python 3.12 "git+https://github.com/Mak-GIBA/agent-intelliforge.git"
intelliforge setup --agent codex --only workgraph,kotonoha
intelliforge setup --agent codex --only workgraph,kotonoha --apply
```

Use `--agent claude` or `--agent both` for separate host runtimes. `--only` is required. Without `--apply`, setup only displays the plan: no downloads or writes.

Available IDs: `workgraph`, `ux-stack`, `repository-director`, `design-research`, `ecc`, `office`, `kotonoha`. Herdr retains its existing native CLI route.

Setup only places owned runtimes and dependencies. It does not modify host settings, Plugin caches, or MCP registrations. Repeating setup preserves settings; edited/foreign assets and existing standalone Skills/hooks stop preparation. Failed dependency downloads can be retried; dependency caches may remain.

Workgraph validates and reuses a supported Basic Memory CLI, or provisions 0.24.1 in a private environment. MCP and capture use the same binding. Incompatible CLIs are preserved, not upgraded; databases and notes are not migrated. Configure the memory project and destination explicitly using the [Workgraph guide](basic-memory-workgraph/installation.md).

Select an existing project with `setup --only workgraph --memory-project codex-memory --apply`, replacing `codex-memory` with its registered name. This saves the selection inside the runtime without changing host settings. Claude uses Claude-side configuration and does not require Codex configuration. Repository `.claude/basic-memory.json` or `.codex/basic-memory.json` project settings take precedence for their respective hosts.

UX browser evaluation needs Node.js and Playwright. Claude UX/research experiments also need Node.js 24+ and MXC. Optional system renderers, LibreOffice, and fonts follow individual kit guides.

## Add Plugins

Codex; substitute the required kit IDs:

```text
codex plugin marketplace add Mak-GIBA/agent-intelliforge
codex plugin add workgraph@agent-intelliforge
codex plugin add kotonoha@agent-intelliforge
codex plugin list --json
intelliforge doctor --agent codex --plugin --only workgraph,kotonoha
```

Claude Code:

```text
claude plugin marketplace add Mak-GIBA/agent-intelliforge
claude plugin install workgraph@agent-intelliforge --scope user
claude plugin install kotonoha@agent-intelliforge --scope user
claude plugin list --json
intelliforge doctor --agent claude --only workgraph,kotonoha
```

Open a new conversation, check Skill discovery, review/trust hooks, and inspect MCP connections. The host process must see `intelliforge` on PATH. A same-name marketplace from the older managed installation route is preserved; moving it to the Git source is a separate migration.

## Add MCP servers

Basic Memory MCP is bundled with Workgraph; do not add a duplicate. Its launcher is `intelliforge mcp workgraph --agent codex` or `--agent claude`.

Office MCP is optional. Run setup for `office` in the selected host first:

```text
codex mcp add office-workbench -- intelliforge mcp office --agent codex
claude mcp add --transport stdio --scope user office-workbench -- intelliforge mcp office --agent claude
```

Figma and Whimsical are optional. Codex:

```text
codex mcp add figma --url https://mcp.figma.com/mcp
codex mcp login figma
codex mcp add whimsical-remote --url https://mcp.whimsical.com/mcp
codex mcp login whimsical-remote
```

Claude Code; authenticate afterward through `/mcp`:

```text
claude mcp add --transport http --scope user figma https://mcp.figma.com/mcp
claude mcp add --transport http --scope user whimsical-remote https://mcp.whimsical.com/mcp
```

Registration, connection, authentication, and actual tool use are separate checks. Doctor reports `runtime_ready` and `plugin_registered` separately. `mcp_authentication: not_tested` does not establish access. Begin service verification with a read-only operation.

## Update and remove

Update the shared CLI and re-run setup. Select `--agent claude` for Claude:

```text
uv tool upgrade agent-intelliforge
intelliforge setup --agent codex --only workgraph,kotonoha --apply
```

Update Plugins through the host:

```text
codex plugin marketplace upgrade agent-intelliforge
codex plugin add workgraph@agent-intelliforge
claude plugin marketplace update agent-intelliforge
claude plugin update workgraph@agent-intelliforge --scope user
```

Removal retains separately prepared runtimes and notes. Remove manual MCP registrations through the selected host too:

```text
codex plugin remove workgraph@agent-intelliforge
claude plugin uninstall workgraph@agent-intelliforge --scope user --keep-data
codex mcp remove office-workbench
claude mcp remove --scope user office-workbench
```

Use setup for runtime updates on this route. The older `intelliforge install/update/uninstall` commands do not take ownership of host-managed Plugins.

## Validation and references

CI includes preparation and actual Plugin/MCP registration on Windows, macOS, and Linux. A disposable MCP fixture separately tests initialization and tools/list. These checks do not establish external-service OAuth, model tool authorization, or every renderer/font environment.

- [Codex Plugin distribution](https://developers.openai.com/plugins/build/plugins)
- [Claude Code marketplaces](https://code.claude.com/docs/en/plugins/create-marketplace)
- [Claude Code MCP](https://code.claude.com/docs/en/mcp)
- [Figma MCP](https://developers.figma.com/docs/figma-mcp-server/remote-server-installation/)
- [Whimsical MCP](https://whimsical.com/integrations/mcp)
