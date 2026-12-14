# Dependency updates for the TypeScript lockfile

- **Date:** 2026-12-14
- **Type:** fix
- **Scope:** `src_ts`
- **PR:** [#384](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/384)

[中文版](2026-12-14-dependabot-src-ts.zh.md)

## What changed

- `src_ts/package-lock.json` was updated with `npm update cross-spawn ws minimatch`, inside the ranges their parents declare; `package.json` did not change.
- The runtime dependency `ws`, under `@google/genai` and `openai`, moved from 8.22.0 to 8.23.2, outside GHSA-37g9-w4hg-h9qr.
- The development tools moved to `cross-spawn` 7.1.2 (from 7.0.6), under `eslint` and jest's `execa`, outside GHSA-ghv9-86vm-4v8m, GHSA-m6qr-m48x-3xhh and GHSA-w3gc-668g-rf8f; and `minimatch` 11.0.13 (from 11.0.9), under `@typescript-eslint/typescript-estree`, jest's `glob` and `test-exclude`, outside GHSA-3924-r96c-gp9w.
