# MMSP-RFC-0014: Thinking Levels per Model

- **Date:** 2026-12-13
- **Type:** process
- **Scope:** `design`
- **PR:** [#382](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/382)

[中文版](2026-12-13-rfc-0014-thinking-levels-per-model.zh.md)

## What changed

- [MMSP-RFC-0014](../../design/rfcs/MMSP-RFC-0014-thinking-levels-per-model.md) proposed `thinking_levels` and `default_thinking_level` on `SupportedModel`: the levels that send distinct thinking parameters to a row's model, derived from its client's level mapping, and the level a request without `thinking_level` runs at. `thinkingLevelsFor` / `thinking_levels_for`, `appliedThinkingLevelFor` / `applied_thinking_level_for` and `defaultThinkingLevelFor` / `default_thinking_level_for` derive them for any model id and client type, and every client class gains the same three as static methods.
- It also specified that a client sends the value an upstream settles on (GLM-5.2) and omits one it ignores (GLM before 5.2), that an unlisted level still degrades silently with one line under `MMSP_DEBUG`, that the MMSP server's `GET /v1/models` carries both fields, and a consistency test over every client type and registry row.
