# MMSP-RFC-0003: unknown content inside a known event is unrecognized

- **Date:** 2026-12-11
- **Type:** process
- **Scope:** `design`
- **PR:** [#378](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/378)

[中文版](2026-12-11-rfc-0003-unrecognized-content.zh.md)

## What changed

- [MMSP-RFC-0003](../../design/rfcs/MMSP-RFC-0003-message-requests.md#41-what-a-client-yields) §4.1 stated that an unknown item, content block, delta type or delta field inside a known event is an unrecognized event, skipped or raising `UnknownEventError` under `MMSP_DEBUG`, and that a client maps every event and field its upstreams send or lists it as ignored with the reason, accepting every spelling an endpoint it serves sends for the same content. The Introduction recorded the DeepSeek summary-channel case that motivated it.
