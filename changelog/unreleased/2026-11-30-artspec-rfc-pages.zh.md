# RFC 页面接入 artspec

- **Date:** 2026-11-30
- **Type:** process
- **Scope:** `site`, `ci`
- **PR:** [#368](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/368)

[English](2026-11-30-artspec-rfc-pages.md)

## 变更内容

- `site/` 的 RFC 页面改用 `artspec` 与 `@artspec/ui-astro` 0.2.2 构建，两者都从 GitHub Release 的 tarball 安装，并由 lockfile 的 integrity 锁定。构建时 `artspec/vite` 把带 `request-for-comments` 标签的 PR 读入 `virtual:mmsp-rfc-prs`；`MMSP_RFCS_OFFLINE=1` 跳过读取，`MMSP_RFCS_REFRESH=1` 重新读取。
- RFC 页面显示 artspec 的 `RfcMeta` 信息栏，标签有中英两种，列出 RFC 的版本、最近更新与最新 PR；它位于 RFC 自身的头部列表之下，只在 artspec 有其中任一项时出现。RFC 含 `## Changes` 一节时，由 `RfcChanges` 渲染。
- `pages.yml` 检出完整历史，把工作流只读的 `GH_TOKEN` 传给站点构建，并在两次构建之间缓存 artspec 读取的 PR 数据。
