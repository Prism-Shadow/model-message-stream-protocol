# 接入 artspec RFC 与 Changelog Skills、CI 校验及站点 RFC 组件

- **Date:** 2026-11-30
- **Type:** process
- **Scope:** `design`, `site`, `skills`, `ci`
- **PR:** [#368](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/368)

[English](2026-11-30-artspec-rfcs-and-skills.md)

## 变更内容

- 在 `.agents/skills/` 安装了 `artspec-rfcs` 与 `artspec-changelog` 两个 Skill，并同步更新 `mmsp-dev`、`.github/CONTRIBUTING.md`、`design/README.zh.md` 与 `changelog/README.zh.md` 引导使用。
- 新增 `artspec.config.json`、`.github/workflows/check-rfcs.yml` 与 `.github/workflows/label-rfc-prs.yml`，接入 `Prism-Shadow/artspec` 可复用工作流（校验新增/修订 RFC 的单 PR 单 SemVer、禁止新增代码永久链接，以及 PR 描述中勾选的 `artspec-rfcs` 确认框）。
- 在 `site/`（`mmsp.penguin.ooo/rfcs/`）接入 `artspec/vite` 与 `@artspec/ui-astro`（`RfcIndex`、`RfcMeta`、`RfcChanges`）。
