# 首页：「快速开始」按钮显示发布版本

- **Date:** 2026-12-15
- **Type:** feature
- **Scope:** `site`
- **PR:** [#397](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/397)

[English](2026-12-15-site-home-version.md)

## 变更内容

- 首页（`/` 与 `/zh/`）的「快速开始」按钮在文字后显示发布版本（`快速开始 v0.6.1`），字号较小、颜色较浅、数字等宽，与 penguin.ooo「下载」按钮显示版本的方式一致；按钮仍链接到快速开始页。
- `site/src/shared/version.ts` 在构建站点时从 `src_ts/package.json` 读取版本；`src_py/pyproject.toml` 中 `[project]` 的版本与之不同时，构建失败。`.github/workflows/pages.yml` 在这两个文件变更时也会构建站点。
- 首页两个按钮的左右内边距由 20 px 收窄为 16 px，使其在 1024 px 布局的首屏栏内保持一行；宽度小于 640 px 时，两个按钮全宽上下排列。
