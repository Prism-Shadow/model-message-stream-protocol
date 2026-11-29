# Adopt artspec RFC & changelog skills, CI checks, and site RFC UI

- **Date:** 2026-11-30
- **Type:** process
- **Scope:** `design`, `site`, `skills`, `ci`
- **PR:** [#368](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/368)

[中文版](2026-11-30-artspec-rfcs-and-skills.zh.md)

## What changed

- Installed the `artspec-rfcs` and `artspec-changelog` skills under `.agents/skills/` and updated `mmsp-dev`, `.github/CONTRIBUTING.md`, `design/README.md`, and `changelog/README.md` to reference them.
- Added `artspec.config.json`, `.github/workflows/check-rfcs.yml`, and `.github/workflows/label-rfc-prs.yml` calling the reusable `Prism-Shadow/artspec` workflows (enforcing single SemVer per PR on new/revised RFCs, no new source-code permalinks, and the checked `artspec-rfcs` PR description box).
- Wired `artspec/vite` and `@artspec/ui-astro` (`RfcIndex`, `RfcMeta`, `RfcChanges`) into `site/` (`mmsp.penguin.ooo/rfcs/`).
