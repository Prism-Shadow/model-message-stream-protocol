# The TypeScript package loads a provider's client when it is first used

- **Date:** 2026-12-23
- **Type:** refactor
- **Scope:** `auto_client`, `tests`
- **PR:** [#410](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/410)

[中文版](2026-12-23-load-clients-on-first-use.zh.md)

## What changed

- `AutoLLMClient` in `src_ts/src/autoClient.ts` loaded the module of a client type, and with it the provider's SDK, when a client of that type was first created. Importing `@prismshadow/mmsp` for the registry, the prices or the types loaded no provider's SDK. The Python package already worked this way.
- The first `AutoLLMClient` of a client type in a process took the time its SDK needs to load, 20 to 70 ms, inside the synchronous constructor. A program that wants the first request without that wait creates a client of the type beforehand.
- `src_ts/tests/client-loading.test.ts` checked which SDKs were loaded after the import and after the first client of four types.
