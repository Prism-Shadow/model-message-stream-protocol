# MMSP-RFC-0013：未知事件上报

- **Date:** 2026-12-11
- **Type:** process
- **Scope:** `design`
- **PR:** [#379](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/379)

[English](2026-12-11-rfc-0013-unknown-event-reports.md)

## 变更内容

- [MMSP-RFC-0013](../../design/rfcs/MMSP-RFC-0013-unknown-event-reports.zh.md) 提出在 `AutoLLMClient` 上增加 `on_unknown_event`（Python）/ `onUnknownEvent`（TypeScript）：未设置 `MMSP_DEBUG` 时，每个不认识的事件都作为一个不抛出的 `UnknownEventError` 交给它，然后照旧跳过。Python 客户端还会在 `mmsp` logger 上为每个事件记一条 `DEBUG` 日志，MMSP 不为该 logger 设置 handler 或级别。
- 它还规定了 `UnknownEventError.event_type`（`eventType`），并规定 MMSP 服务端与 playground 把每次上报写成各自日志中的一行，写明客户端、事件类型与模型，从不写载荷；60 秒窗口内同一行的重复计入下一行。
