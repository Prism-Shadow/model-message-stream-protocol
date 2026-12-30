# Correct the description of how `openai-chat` sends thinking levels

- **Date:** 2026-12-18
- **Type:** process
- **Scope:** `design`, `site`, `README`, `skills`
- **PR:** [#405](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/405)

[中文版](2026-12-18-openai-chat-thinking-rfc.zh.md)

## What changed

- **`openai-chat`** documentation in [MMSP-RFC-0003 §6.3](../../design/rfcs/MMSP-RFC-0003-message-requests.md#63-thinking-levels) clarified when the client sends `reasoning_effort` and listed the mappings for Mistral and vLLM separately.
- **`thinking_level`** documentation in the README, configuration guide and SDK skill references distinguished an unset level, an explicit `none` and a level missing from a matching registry row.
