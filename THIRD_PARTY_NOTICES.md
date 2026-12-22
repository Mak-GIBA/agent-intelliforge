# Third-party notices

The root [LICENSE](LICENSE) covers original Agent Intelliforge code and documentation, except where a separate license or attribution is provided. It does not replace the licenses, copyright notices, or terms of third-party material.

## Bundled writing resources

The maintained originals are stored in `tools/kotonoha/assets/kotonoha/`. Their versions, commits, and file identities are recorded in [UPSTREAMS.json](tools/kotonoha/assets/kotonoha/UPSTREAMS.json).

| Material | Copyright holder | Retained license |
|---|---|---|
| [yomiyasu](https://github.com/nanaism/yomiyasu) | nanaism | [MIT](tools/kotonoha/assets/kotonoha/upstream/LICENSE) |
| [meiseki](https://github.com/bamboo-nova/meiseki) | bamboo-nova | [MIT](tools/kotonoha/assets/kotonoha/meiseki-upstream/LICENSE) |
| Unicode material used by yomiyasu | Unicode, Inc. | [Unicode License V3](tools/kotonoha/assets/kotonoha/upstream/UNICODE-LICENSE.txt) |

Copies in generated Plugins, runtime resources, standalone installers, and archived evaluations retain the corresponding notices. Keep those notices when redistributing the material. The writing integration's [source and scope guide](tools/kotonoha/assets/kotonoha/references/sources.md) describes how the originals are used.

## Engineering Stack QA resources

Unmodified Skill instructions, references and templates in `tools/ecc-on-demand/qa-sources/` and their distribution copies retain the following licenses.

- [gstack QA Only v1.113.1.0](https://github.com/garrytan/gstack/tree/5f8995cc2232539f9e991e1f7c05064f63d2663a/qa-only) and shared QA material — [MIT](tools/ecc-on-demand/qa-sources/gstack/LICENSE).
- [Vercel agent-browser Dogfood v0.45.1](https://github.com/vercel-labs/agent-browser/tree/d0f06133e8e30f699c6ac7d435e4dd04c899beea/skill-data/dogfood) — [Apache-2.0](tools/ecc-on-demand/qa-sources/agent-browser/LICENSE).

## Kit-specific notices

The [Office Workbench license](tools/codex-office/LICENSE) and [SpecKit Workbench license](tools/speckit-upstream/LICENSE) retain their existing copyright holders and scope. The root license does not replace those notices.

## Downloaded tools and dependencies

External Skills, Plugins, CLIs, Python and npm packages, optional model weights, and system software remain subject to their own licenses. Installing or referencing them does not place them under the root license. The installed or downloaded distributions carry their applicable notices.

Consult the kit-specific guides and source records for the components in use:

- [Office Workbench sources and dependencies](tools/codex-office/SOURCES.md)
- [SpecKit sources](tools/speckit-upstream/assets/references/SOURCES.md)
- [UX Stack source pins](tools/codex-ux-stack/sources.json)
- [ECC guide](docs/en/codex-ecc/README.md)
- [Workgraph guide](docs/en/basic-memory-workgraph/README.md)

Research and evaluation directories also contain attributed source material and excerpts. Those materials retain their original rights and terms; the root license does not grant additional rights to them. Consult the attribution and source-license files alongside the relevant records.
