# TypeScript 包在首次使用时才加载厂商客户端

- **Date:** 2026-12-23
- **Type:** refactor
- **Scope:** `auto_client`, `tests`
- **PR:** [#410](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/410)

[English](2026-12-23-load-clients-on-first-use.md)

## 变更内容

- `src_ts/src/autoClient.ts` 中的 `AutoLLMClient` 改为在首次创建某个客户端类型的实例时才加载该类型的模块及其厂商 SDK。仅为注册表、价格或类型而导入 `@prismshadow/mmsp` 时不再加载任何厂商 SDK。Python 包原本就是如此。
- 进程内某个客户端类型的首个 `AutoLLMClient` 需要在同步的构造函数中等待其 SDK 加载，约 20 至 70 毫秒。不希望首次请求承担这段等待的程序可以提前创建一个该类型的客户端。
- `src_ts/tests/client-loading.test.ts` 检查导入之后以及四种客户端类型的首个实例创建之后各加载了哪些 SDK。
