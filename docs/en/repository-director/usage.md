# Use Repository Director

**English** | [日本語](../../repository-director/usage.md)

[Overview](README.md) · [Installation](installation.md) · [Validation](validation.md)

## Document existing code

```text
$repository-director
Inspect the code, tests and existing documents. Organize upstream specifications, AGENTS and README. Keep the implementation unchanged and discuss consequential unknowns.
```

Inspect the overall structure and requested scope, then trace functionality, permissions, core logic, data and tests.
Default to three docs: purpose.md for business goals/background and main features, architecture.md for file responsibilities,
entrypoints and major call/data flows, and development.md for execution/testing/change/operations procedures.
README introduces the repository and how to install/use it, linking to these docs. Reuse existing specifications, names and indexes.
Introduce purpose, concepts and the overview with generated illustrations; use annotated trees and Mermaid for exact files/functions,
real screenshots for UI instructions and data-derived plots for measurements. Save figures in the project, close to their explanation,
with captions and alt text. Reuse suitable existing images; report unavailable image generation in the conversation.
Keep investigation scope, creation history and
work reports out of the body; retain necessary uncertainty next to the affected behavior. Distinguish observed implementation,
agreed requirements and proposals. Test files do not prove test execution.
A documentation-only request does not change source, dependency definitions, lockfiles or databases.

For a monorepo, name the package. Parent policies apply, and unrelated packages remain unchanged.
For delegated policy decisions, say so explicitly. Development defaults include their reasons and assumptions; business intent and user agreement remain unknown unless supported.

## Connect requests to current obstacles

Ask the agent to update the purpose document and discuss uncertain details with the developer first. Keep the existing three documents. The following fictional example assumes the first row was confirmed in full and only the request in the second row was approved.

| User request | What must be possible | Current obstacle | Priority |
| --- | --- | --- | --- |
| Resume an application later | Restore saved answers | Closing the browser clears the answers | High |
| Check the application status | | | |

Priority applies to the obstacle. High means a key request is blocked, medium means a workaround exists, and low means use can continue without disruption. Keep the team's scale if defined. Leave unconfirmed cells empty. An empty cell does not mean there is no obstacle.

“Email might work” is a proposal. Ask “Should applicants get an email, or is checking the status on screen enough?” Keep both options in chat until confirmed. Record only direct instructions and clear decisions, including the links between columns. Omit the section if no request is confirmed. Add a brief explanation only for important obstacles that need one. No extra files, mandatory IDs, task breakdown, assignments or deadlines are needed.

## New projects and development

```text
$repository-director
I want to spend less time reviewing sales emails. I haven't decided what to build.
```

Start with a recent example of a message that took time to review. If sales staff miss quote requests,
compare an inbox filter with a dedicated view. Propose trying a sample of past emails to see whether
staff can find the requests, then agree on the first scope.

If the reply is “I want the list. Automatic replies might help too,” only the list is confirmed.
Leave automation and numeric targets open. A conversation alone creates no files.
When documentation is requested, update only the relevant parts of the three existing guides.

Ask for goals, requirements, architecture and verification for new work. During implementation, read the relevant documents, make the requested changes and checks, and update affected documentation.
Use research when technical uncertainty matters, rather than for every change. Small changes do not regenerate the document set.

For a request like “Make search easier,” inspect the current behavior and confirm a concrete proposal before editing. For example, if navigating back clears the filters, ask the following.

> Returning from a detail page clears the search filters. To save retyping, I suggest restoring them only when you return to the list. Search logic and ordering would stay the same. Should I proceed with that scope?

Agreement to restore filters on return does not cover restoring them at the next login. Skip repeated confirmation for an agreed proposal or a scope explicitly exempted from confirmation.

## Acceptance and handoff

Use [ECC](../codex-ecc/usage.md) entries such as `ecc-tdd` for implementation and `product-qa` for changed user journeys or delivery reviews when available. Keep reproducible steps in the development guide so another maintainer can work without these Skills or chat history. Link the agreed outcome to its execution path and test procedure. Reinitializing preserves existing content, so update missing guidance in place.

Record the tested revision, environment, evidence, unverified paths and next action in the existing handoff channel. For example, after verifying access following checkout, identify any untested notification delay and explain how to retry safely in staging.

## Delegate work through review and merge

Ask in plain language: “Use a task branch, implement and test the change, commit, push and open a PR.
A separate agent should review and merge it when the agreed checks and approvals are satisfied. Respect our existing team rules.”
The agent first discovers the existing policy, base branch and templates, then agrees the target,
operations and conditions in a short proposal. The suggested default is branch → implement/test →
commit → push → create/update PR/MR → separate agent review → that reviewer performs the merge.

Record the agreement in the existing policy and link it from AGENTS. Git workflow setup alone does
not generate a full set of specification drafts. Reuse the scoped agreement and the existing task
branch/PR for continuation rather than requesting permission again or creating duplicates.

Keep unrelated changes out of commits. Explain the problem, resulting behavior, rationale and actual
checks in the PR, retaining uncertainty and compatibility impact where relevant. Incomplete required
verification does not mean ready for review; use a Draft only for a useful, agreed consultation or
handoff. If disconnected, finish the possible local work, prepare the description and report what
was not pushed or published. Inspect existing results before retrying uncertain operations.

Merge requires an explicit request or an established agreement for this scope; a PR-only agreement stays PR-only.
A reviewer agent distinct from the implementer checks the actual diff, source, documents, verification, CI and approvals,
returns required fixes, and rechecks the new head before personally merging with the expected SHA.
If delegation or required approvals/checks are unavailable, report the gap and hand off instead of self-merging.
Agents sharing an account do not replace human or platform approval. Releases and branch-protection changes need their own authorization.

<a id="parallel-work"></a>

## Track parallel work in VS Code

Use the current folder for a task branch and reuse it for follow-ups. Parallel research or review needs no extra checkout.
Only independent simultaneous edits justify additional Git worktrees. Keep the primary task in the current folder.
Sequence changes to shared files. Never clone or copy the project for editing. Preserve existing edits and ask if blocked.

Example request: “Implement the search API here and the ranking UI in a linked worktree. Report the owners, branches,
absolute paths and scope first. Check overlapping files during development and report tests, PRs and remaining changes.”

Check existing worktrees first. Unless the team specifies another location, use a sibling path under
`.worktrees/<repo>/<task>`. For an app at `~/workspace/app` targeting `main`, run the following from the app root.

```bash
git worktree list
# Only if a new independent UI checkout is needed
git worktree add -b feature/ui ../.worktrees/app/ui main
repository-director work-status --project . --base main --format summary
```

The Japanese summary labels the current folder (現在) and other checkouts (別の作業場所).
Committed changes (コミット済み) cover the merge base through each checkout's HEAD, including files no longer visible
in the pending list. A/M/D indicate added, modified and deleted files. Committed renames appear as delete/add.
Staged, unstaged and untracked (??) entries are separate and may repeat paths. Coordinate overlapping edits.
The agent reports ownership and progress separately.

Enable `git.detectWorktrees` in VS Code. In Source Control Repositories, select the checkout, then right-click a changed
file and choose **Compare with Workspace**. Use **Open Worktree in New Window** to browse its folder.
For WSL and Dev Containers, check `git worktree list` in both environments. Ensure the original Git metadata and linked
folder are accessible at the paths Git uses. Otherwise inspect from WSL and serialize edits in one folder.
See [VS Code worktrees](https://code.visualstudio.com/docs/sourcecontrol/branches-worktrees) and
[container mounts](https://code.visualstudio.com/remote/advancedcontainers/change-default-source-mount).

Test against the latest target and regenerate outputs after integrating their sources. Report PR/MR integration,
local checkout state and remaining branches separately. Verify completion, integration, locks, unpublished commits
and local files including ignored data. Only remove authorized, unused worktrees created for this task with
`git worktree remove ../.worktrees/app/ui`. Never force removal. Branch deletion is a separate decision.

```bash
repository-director work-status --project /absolute/path/app --base main --compare work/related
```

`--base` is required and names the actual integration target; `--compare` is optional and repeatable.
The JSON reports repository-wide local branches, upstreams, worktrees, pending paths and shared paths,
without returning file contents, accessing the network or changing Git state. Remote freshness and merge
conflicts remain unchecked. No shared paths does not prove behavioral compatibility; ancestry containment
does not recognize squash merges or authorize branch deletion. Failed reads/revisions are errors or warnings;
an unknown comparison without a unique merge base returns `null`, not an empty success.
External clean/process filters are disabled, with affected working-file state reported as candidates.
Submodule working files remain unchecked.

The default JSON adds `worktrees[].committed`, `worktrees[].changes` and `shared_paths` for known overlaps across
checkouts. Repeat `--compare` to compare other revisions' committed changes against the current task,
including branches without a checkout. Retry when `refs_consistent` is false.

## Helpers

```bash
repository-director inspect --project /absolute/path/app
repository-director init --project /absolute/path/app --mode existing
repository-director init --project /absolute/path/app --mode existing --apply
repository-director check --project /absolute/path/app
repository-director check --project /absolute/path/app --base main
```

New projects and explicit guidance requests get brief rules for change approval, focused testing and optional Skill references. Ordinary development only reads `AGENTS.md`.
`init --apply` writes defaults only to a missing or blank `AGENTS.md`. Otherwise it returns the proposed text in `agents_review` and preserves the file. When asked to update it, the agent skips equivalent rules, discusses conflicts and adds only missing guidance.

Init places the three drafts and README/AGENTS navigation; it does not create a separate index by default.
Existing indexes are reused. It does not use AI to investigate or finalize specifications. The Skill performs that substantive work.
Existing text/rules are preserved and repeated initialization does not duplicate sections.
Map custom documents with `--document requirements=specs/current.md`; use `--index docs/navigation.md` for a custom index.
Roles: purpose, policy, requirements, architecture, core, verification. `--approach delegate` selects delegated draft guidance; `--agent claude` connects CLAUDE to the shared AGENTS.
The role names remain compatible with existing mappings; several roles can share a document. Remove the hidden draft marker
only after completing that document. The CLI/checker distinguishes scaffolds from completed prose.

Plugin helpers use the portable entry on Windows too:

```text
intelliforge kit-run repository-director --agent claude -- inspect --project <target>
intelliforge kit-run repository-director --agent claude -- check --project <target>
```

Check returns 0 for no structural errors, 1 for structural errors, and 2 for input/execution errors.
Drafts and unreachable documents are review candidates. Meaning, specification conformance and actual test results require content review and evidence. CI use is optional.

## Changes and remote collaboration

Ask for commit/PR/MR drafts or reviews with clear purpose, behavior, checks and remaining work.
Inspect the actual prose against the request, diff and evidence. Keep small changes concise and distinguish required fixes from optional suggestions.
A draft/review request does not imply posting. Use connected tools or official gh/glab, honor existing authorization, avoid duplicates and re-read remote changes after writing.
