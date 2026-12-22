# Use the ECC entry Skills

**English** | [日本語](../../codex-ecc/usage.md)

[Overview](README.md) · [Installation](installation.md)

## First request

Open a new Codex session after installation. Automatic selection is enabled; name an entry explicitly when needed.

```text
$product-qa Try onboarding on staging. Report intent gaps and how operators can recover failures.
$ecc-python Review this project's Python code and organize its types and exception handling.
$ecc-errors Design external API retries with recovery and duplicate-execution prevention.
$ecc-security Review the authentication changes, including secrets and authorization checks.
$ecc-library Select the relevant original procedures for this project's database migration and consider the migration steps.
```

## Entries and originals

| Entry | Original |
|---|---|
| `product-qa` | Hands-on acceptance review with optional `product-lens`, `production-audit` and `e2e-testing` references |
| `ecc-tdd` | Language-neutral `tdd-workflow` and relevant testing guidance |
| `ecc-python` | `python-patterns` |
| `ecc-errors` | `error-handling` |
| `ecc-security` | `security-review` |
| `ecc-library` | Search API, testing, database, Docker, and other specialized Skills |

Search narrows candidates to at most 5, then reads the relevant 1–3 originals. Resolve relative references from the original Skill directory and load only needed assets. Existing React, Cloudflare, GitHub, and memory Skills take priority for their domains. Current user, developer, and project instructions override ECC guidance.

## Inspect from the terminal

Run at the repository root:

```bash
python3 tools/ecc-on-demand/ecc_on_demand.py search 'Python tests' --json
python3 tools/ecc-on-demand/ecc_on_demand.py search 'DB migration' --json
python3 tools/ecc-on-demand/ecc_on_demand.py resolve api-design --json
bash install_engineering_stack.sh --doctor
```

Search uses names, descriptions, and some project structure. If results do not fit, use English technical terms or an original Skill name. `resolve` returns the body path, Skill directory, Plugin root, and version, rather than printing the whole body. Outside the repository, use the installed CLI; see [management](../ecc-on-demand.md).

## Storage and limits

The CLI and restoration state live in `ecc-on-demand/` beneath Codex's configuration directory. Entry Skills live in the user Skill directory. Originals remain in the Plugin cache, with paths resolved from the current catalog each time, including after updates.

Using an entry does not authorize automatic ECC re-enabling, installation, or updates. The bundled SessionStart injection of prior summaries, instincts, and learned Skills is disabled. Basic Memory and Codex conversation resumption are separate mechanisms. For errors, see [troubleshooting](installation.md#troubleshooting).

## Hands-on review

Provide the target URL, role, intended outcome, agreed requirements and permitted test environment. The default is report-only. For paid access, check the confirmation screen, actual entitlement after sign-in and the operator's recovery path. Real charges or external messages require explicit authorization.

[Vercel Dogfood](https://github.com/vercel-labs/agent-browser) v0.45.1 covers exploration and UX. [gstack QA Only](https://github.com/garrytan/gstack/tree/main/qa-only) v1.113.1.0 covers report-only functional QA. Their original instructions, references and templates ship with the kit and load through `$product-qa` on demand. Request either by name. Reapply a newer kit to update the pinned resources. Legacy `--restore --apply` removes owned originals and preserves local edits by stopping on drift.

The kit does not globally install gstack, Bun, agent-browser CLI or browser binaries. Use an existing browser or Playwright when native tools are missing and report substitutions and untested paths. The qa_tools field reports executable discovery only. For portable installs use `intelliforge kit-run engineering-stack --agent codex -- resolve qa-only --json --no-refresh` or substitute `dogfood`. For legacy installs use `python3 "${CODEX_HOME:-$HOME/.codex}/ecc-on-demand/ecc_on_demand.py" resolve dogfood --json --no-refresh` .

## Updating ECC

- For legacy Linux / WSL2, run `bash install_engineering_stack.sh --apply` from the updated repository to refresh entries. Use `bash install_engineering_stack.sh --update --apply` to update originals too.
- For portable Plugins use `intelliforge update --only engineering-stack --plugin --agent codex --apply`. For host-managed installs update the Plugin through its host and run `intelliforge setup --only engineering-stack --agent codex --refresh-ecc --apply`. Substitute claude for codex when appropriate.
- Ordinary reads stay offline. Inspect the portable release tag, commit and missing optional originals with `intelliforge kit-run engineering-stack --agent codex -- doctor --json`. This checks the reader only.
