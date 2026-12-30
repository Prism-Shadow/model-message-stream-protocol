# Support Kimi K3.2 Flash, Claude Opus and Sonnet 5.6, and Gemini Helium

- **Date:** 2026-12-22
- **Type:** feature
- **Scope:** `registry`, `moonshot_official`, `anthropic_official`, `google_official`, `openai_responses`
- **PR:** [#408](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/408)

[中文版](2026-12-22-kimi-claude-helium.zh.md)

## What changed

- `kimi-k3.2-flash` accepted text and images with separate Moonshot access and supported five thinking levels, defaulting to `max`.
- `claude-opus-5-6` and `claude-sonnet-5-6` defaulted to `medium`. The official client rejected forced tool calls and fast mode before sending a request.
- `gemini-helium` defaulted to `high`. The official client used static sampling for video inputs so later turns could replay them.
- OpenRouter gained `anthropic/claude-opus-5.6`, `anthropic/claude-sonnet-5.6` and `google/gemini-helium`. Helium mapped `max` to `xhigh` on both Google and OpenRouter.
- All these models mapped `none` to `low`. Both SDKs listed each endpoint’s prices, context window and input types.
