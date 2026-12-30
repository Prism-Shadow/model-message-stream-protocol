# Specify thinking levels for Gemini Helium, Kimi K3.2 Flash and Claude 5.6

- **Date:** 2026-12-22
- **Type:** process
- **Scope:** `design`
- **PR:** [#407](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/407)

[中文版](2026-12-22-model-effort-rfc.zh.md)

## What changed

- **`thinking_level`** rules in [MMSP-RFC-0003 §6.3](../../design/rfcs/MMSP-RFC-0003-message-requests.md#63-thinking-levels) specified the levels, defaults and mappings for Gemini Helium, Kimi K3.2 Flash, Claude Opus 5.6 and Sonnet 5.6.
- **`anthropic-official`** rules in §6.2 specified when to reject forced tool calls and fast mode on Claude Opus 5.6 and Sonnet 5.6.
- **`google/gemini-helium`** rules mapped `max` to `xhigh` on `openai-responses`. Section 3.2 specified static video sampling for Helium on `google-official`.
