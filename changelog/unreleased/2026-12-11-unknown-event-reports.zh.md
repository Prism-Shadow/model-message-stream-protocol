# 生产环境上报未知事件

- **Date:** 2026-12-11
- **Type:** feature
- **Scope:** `auto_client`, `base_client`, `site`, `skills`, `tests`
- **PR:** [#380](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/380)

[English](2026-12-11-unknown-event-reports.md)

## 变更内容

- 按 [MMSP-RFC-0013](../../design/rfcs/MMSP-RFC-0013-unknown-event-reports.zh.md)，`AutoLLMClient` 新增 `on_unknown_event`（Python）/ `onUnknownEvent`（TypeScript）。未设置 `MMSP_DEBUG` 时，每个流式客户端每跳过一个事件、条目、块、delta 类型或 delta 字段，就以一个不抛出的 `UnknownEventError` 调用它一次，流照常继续；回调抛出的错误会传给流的消费方。设置 `MMSP_DEBUG` 时，客户端照旧抛出，不调用回调。
- Python 客户端还会在 `mmsp` logger 上为每个跳过的事件记一条 `DEBUG` 日志，MMSP 不为该 logger 设置 handler 或级别。
- 所有跳过点都改走基类的同一个辅助方法 `_skip_unrecognized` / `_skipUnrecognized`，只在需要抛出、上报或记日志时才构造错误。Chat Completions 客户端对每个 chunk 都检查 delta 字段，而不再只在 `MMSP_DEBUG` 下检查。
- 客户端与错误文档、README 和用户技能介绍了这一选项。
