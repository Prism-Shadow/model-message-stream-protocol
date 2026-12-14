# MMSP-RFC-0014: Thinking Levels per Model

- **Date:** 2026-12-13
- **Type:** process
- **Scope:** `design`
- **PR:** [#382](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/382)

[中文版](2026-12-13-rfc-0014-thinking-levels-per-model.zh.md)

## What changed

- [MMSP-RFC-0014](../../design/rfcs/MMSP-RFC-0014-thinking-levels-per-model.md) proposed two thinking fields on `SupportedModel`: `thinking_levels`, the levels that send distinct thinking parameters to a row's model, derived from its client's level mapping, and `default_thinking_level`, the level the vendor documents for a request without one, else the median of the list. `none` is listed only where it turns thinking off: Gemini's `minimal` and Claude Sonnet 5.5's `between_tools` still think and are not sent, and `none` runs as the lowest level above it there. Every row that lists levels carries a default, so a host always stores an explicit level. `thinkingLevelsFor` / `thinking_levels_for`, `appliedThinkingLevelFor` / `applied_thinking_level_for`, and `defaultThinkingLevelFor` / `default_thinking_level_for` derive them for any model id and client type, and every client class gains the same three as static methods.
- It also specified that a client sends the value an upstream settles on (GLM-5.2), omits one it ignores (GLM before 5.2) and sends only values the upstream accepts (GPT-5.4, GPT-5.5 and their Pro models, Kimi K2.7 Code); that a gateway sends `low` for `none` where the vendor model cannot turn thinking off; that Penguin Go's rows take the levels of the vendor model each serves, and every gateway row the default its vendor documents; that `openai-chat` sends `reasoning_effort` on request only, and to a catalog endpoint only for the levels its row lists; that an unlisted level still degrades silently with one line under `MMSP_DEBUG`; that the MMSP server's `GET /v1/models` carries the fields; and a consistency test over every client type and registry row.
