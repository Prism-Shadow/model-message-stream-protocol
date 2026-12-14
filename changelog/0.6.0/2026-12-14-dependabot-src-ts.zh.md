# TypeScript 锁文件的依赖更新

- **Date:** 2026-12-14
- **Type:** fix
- **Scope:** `src_ts`
- **PR:** [#384](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/384)

[English](2026-12-14-dependabot-src-ts.md)

## 变更内容

- 用 `npm update cross-spawn ws minimatch` 在上层依赖声明的版本范围内更新 `src_ts/package-lock.json`；`package.json` 未改动。
- 运行时依赖 `ws`（位于 `@google/genai` 与 `openai` 之下）从 8.22.0 升至 8.23.2，不再受 GHSA-37g9-w4hg-h9qr 影响。
- 开发工具升至 `cross-spawn` 7.1.2（原为 7.0.6，位于 `eslint` 与 jest 的 `execa` 之下），不再受 GHSA-ghv9-86vm-4v8m、GHSA-m6qr-m48x-3xhh 与 GHSA-w3gc-668g-rf8f 影响；以及 `minimatch` 11.0.13（原为 11.0.9，位于 `@typescript-eslint/typescript-estree`、jest 的 `glob` 与 `test-exclude` 之下），不再受 GHSA-3924-r96c-gp9w 影响。
