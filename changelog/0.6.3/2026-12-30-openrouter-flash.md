# Kimi K3.2 Flash and Hy4.1 Flash on OpenRouter

- **Date:** 2026-12-30
- **Type:** feature
- **Scope:** `registry`, `openai_responses`, `design`, `tests`
- **PR:** [#408](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/408)

[中文版](2026-12-30-openrouter-flash.zh.md)

## What changed

- Added `moonshotai/kimi-k3.2-flash` through `moonshot-official` and `tencent/hy4.1-flash` through `openai-responses`. Both entries accept text and images, return text and have a 1,048,576-token context window.
- Recorded USD list prices per million input, output and cached input tokens of $0.30, $1.20 and $0.006 for Kimi and $0.07, $0.281 and $0.003 for Hy4.1 Flash. The latter rates exclude Tencent’s 50% promotion.
- On `openai-responses`, `tencent/hy4.1-flash` and `hy4.1-flash` keep `none` and use `high` for every other explicit thinking level. Omitting the level keeps the default of `high`.
