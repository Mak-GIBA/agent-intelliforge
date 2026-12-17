# Install Plugins and MCP servers in one command

**English** | [日本語](../native-install.md)

[README](../../README.md) · [OS and host support](cross-platform.md)

With Git available, one invocation prepares dependencies, registers the selected Plugins with Codex or Claude Code, and checks installation status. Python, uv, Node.js, and host CLIs can start absent. Downloads and runtimes stay in a user-local directory.

## First installation

Run from Bash or Zsh on macOS or Linux:

```sh
curl -fsSL https://raw.githubusercontent.com/Mak-GIBA/agent-intelliforge/main/install_native.sh | sh -s -- --agent both --all --apply
```

On Windows, use PowerShell 5.1 or later. No execution-policy change is needed:

```powershell
& ([scriptblock]::Create((Invoke-RestMethod 'https://raw.githubusercontent.com/Mak-GIBA/agent-intelliforge/main/install_native.ps1'))) --agent both --all --apply
```

Choose `--agent codex`, `--agent claude`, or `--agent both`; the default is Codex. `--all` selects seven Plugins: `workgraph`, `ux-stack`, `repository-director`, `design-research`, `ecc`, `office`, and `kotonoha`. It excludes Herdr. Use `--only workgraph,kotonoha` to select a subset.

Omit `--apply` for a preview with no downloads or settings changes. The initial script shows an overview; the installed CLI shows per-kit destinations. Once the CLI is installed:

```text
intelliforge install --host-managed --agent both --all --apply
intelliforge install --host-managed --agent codex --only workgraph,kotonoha --json
```

## Supported environments

| OS | Automatic installation |
| --- | --- |
| Windows | Windows 11 x64; CI also checks a compatible Windows Server |
| macOS | 13+, Intel x64 or Apple Silicon ARM64 |
| Linux | Ubuntu 22.04+ or Debian 12+, x64 |

[Git](https://git-scm.com/install/) is a prerequisite. Missing Git stops installation with an official guide before runtime downloads or host changes. macOS also stops when its Git stub requires Command Line Tools. The download command needs `curl`; a saved script can also use `wget`.

Missing uv, Python 3.12, Node.js 24, and selected host CLIs are prepared privately; supported existing tools are reused. The installer does not use sudo, OS package managers, or global npm configuration. Missing Chromium system libraries stop preparation with guidance instead of installing OS packages. LibreOffice, fonts, Docling, and other optional system tools follow their individual guides.

All selected runtimes are prepared before Plugin registration. Official host managers own registration and caches. The CLI and marketplace use the same Git commit; `--marketplace-ref` accepts an exact 40-character commit SHA.

## Storage and PATH

The default state directory is `%LOCALAPPDATA%\AgentIntelliforge` on Windows and `${XDG_DATA_HOME:-~/.local/share}/agent-intelliforge` on macOS/Linux. Override it with `--state-dir` or `INTELLIFORGE_STATE_DIR`.

The installer adds its `bootstrap/bin` to the current user's PATH: HKCU environment on Windows, a managed block in `~/.bashrc` for Bash, or `${ZDOTDIR:-~}/.zshrc` for Zsh. Reopen the terminal and host after completion so the host can find `intelliforge`.

Use `--no-modify-path` to skip persistent PATH writes. Add the reported `managed_bin` to your host's environment yourself; this also supports other shells.

## Memory projects

Workgraph validates and reuses a supported Basic Memory CLI and existing project selection. The supported version is 0.24.1; an absent CLI is prepared privately. MCP and capture use the same binding. Incompatible versions, existing databases, and notes are preserved without migration.

A fresh environment without a project selection uses local `agent-memory` under the state directory's `memory/agent-memory`. An existing project of that name keeps its destination. Basic Memory's global default and sharing configuration are unchanged.

Select an existing project, or give a new project both a name and destination:

```text
intelliforge install --host-managed --only workgraph --memory-project my-memory --apply
intelliforge install --host-managed --only workgraph --memory-project new-memory --memory-dir /absolute/path/to/notes --apply
```

New explicit names require `--memory-dir`. Repointing an existing project is rejected. Each host uses its own configuration; repository `.claude/basic-memory.json` or `.codex/basic-memory.json` selections take precedence for that host. See the [Workgraph guide](basic-memory-workgraph/installation.md).

## Optional MCP and authentication

Workgraph includes Basic Memory MCP; do not register a duplicate. Office, Figma, and Whimsical default to off. Select only the services you need:

```text
intelliforge install --host-managed --agent both --all --with-mcp office,figma,whimsical --apply
```

Office MCP requires the Office Plugin selection. Registration uses official host CLIs; remote Codex MCP entries use the official app-server configuration API to avoid starting OAuth. Conflicting or disabled entries are preserved and stop installation.

Installation does not log in or start OAuth. After registration, use `codex login` and the applicable `codex mcp login figma` / `codex mcp login whimsical-remote`, or `claude auth login` and `/mcp` in Claude. Start a new conversation and check Skill discovery, hook trust, and MCP connection.

`installation_complete` means preparation and registration completed. `runtime_ready` and `plugin_registered` report their respective checks. `authentication: not_tested` and `model_tool_use: not_tested` leave actual service authentication and model-driven use unverified. Begin service checks with read operations.

## Conflicts and retry

Repeat the same command to retry. Preparation failure prevents Plugin registration, retaining completed runtimes and download caches. Registration failure retains completed registrations and reports stage status.

Existing standalone Skills/hooks, edited managed files, and foreign destinations are not adopted automatically. A same-name marketplace with another source or commit is preserved and stops the operation. Migrate existing environments separately.

## Updates and removal

Repeat the initial command to retry the same commit. Before changing distribution commits, inspect each host with `plugin marketplace list --json`. Changing a pinned marketplace reference is explicit: decide which host to change, then remove and re-add its source through official commands. Replace `NEW_SHA` with the target 40-character commit:

```text
codex plugin marketplace remove agent-intelliforge
codex plugin marketplace add https://github.com/Mak-GIBA/agent-intelliforge.git --ref NEW_SHA
claude plugin marketplace remove agent-intelliforge --scope user
claude plugin marketplace add https://github.com/Mak-GIBA/agent-intelliforge.git#NEW_SHA
```

Rerun the initial script with the same `--marketplace-ref NEW_SHA` to update the private CLI and prepare runtimes, then refresh selected Plugins through the host. A CLI created by the initial script is updated by that script:

```text
codex plugin add workgraph@agent-intelliforge
claude plugin update workgraph@agent-intelliforge --scope user
```

Remove Plugins and optional MCP entries through the host; separately prepared runtimes and saved memory remain:

```text
codex plugin remove workgraph@agent-intelliforge
claude plugin uninstall workgraph@agent-intelliforge --scope user --keep-data
codex mcp remove office-workbench
claude mcp remove --scope user office-workbench
```

## Separate preparation and registration

If Git, uv, and your host CLI are already available, runtime preparation and registration can remain separate. `setup` does not change host settings, Plugin caches, or MCP registrations:

```text
uv tool install --python 3.12 "git+https://github.com/Mak-GIBA/agent-intelliforge.git"
intelliforge setup --agent codex --only workgraph,kotonoha --apply
codex plugin marketplace add Mak-GIBA/agent-intelliforge
codex plugin add workgraph@agent-intelliforge
codex plugin add kotonoha@agent-intelliforge
intelliforge doctor --agent codex --plugin --only workgraph,kotonoha
```

For Claude, use `setup --agent claude` and `claude plugin install ID@agent-intelliforge --scope user`. This separately installed CLI uses `uv tool upgrade agent-intelliforge`; runtimes use `setup`. The older `intelliforge install/update/uninstall` route does not take ownership of Plugins registered by native managers.

## Validation and official references

CI covers native Plugin/MCP registration on Windows, macOS, and Linux, plus initial bootstrap with only Git and OS utilities visible on PATH. Minimal Ubuntu and Debian containers exercise bootstrap without root privileges. Actual service authentication, model tool use, and every rendering environment require separate checks.

- [Codex Plugin distribution](https://developers.openai.com/plugins/build/plugins)
- [Codex app-server](https://developers.openai.com/codex/app-server/)
- [Claude Code marketplaces](https://code.claude.com/docs/en/plugins/create-marketplace)
- [Claude Code MCP](https://code.claude.com/docs/en/mcp)
- [uv installation](https://docs.astral.sh/uv/getting-started/installation/)
- [Figma MCP](https://developers.figma.com/docs/figma-mcp-server/remote-server-installation/)
- [Whimsical MCP](https://whimsical.com/integrations/mcp)
