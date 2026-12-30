# 支持 Kimi K3.2 Flash、Claude Opus 和 Sonnet 5.6 以及 Gemini Helium

- **Date:** 2026-12-22
- **Type:** feature
- **Scope:** `registry`, `moonshot_official`, `anthropic_official`, `google_official`, `openai_responses`
- **PR:** [#408](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/408)

[English](2026-12-22-kimi-claude-helium.md)

## 变更内容

- `kimi-k3.2-flash` 可在 Moonshot 单独开通后使用，支持文本和图片输入以及五档思考，默认 `max`。
- `claude-opus-5-6` 和 `claude-sonnet-5-6` 默认使用 `medium`。官方客户端在发送前拒绝强制工具调用和快模式。
- `gemini-helium` 默认使用 `high`。官方客户端对视频输入使用静态采样，以便在后续轮次重放。
- OpenRouter 新增 `anthropic/claude-opus-5.6`、`anthropic/claude-sonnet-5.6` 和 `google/gemini-helium`。Helium 在官方端和 OpenRouter 上均将 `max` 映射到 `xhigh`。
- 上述模型均将 `none` 映射到 `low`。两个 SDK 同步了各端点的价格、上下文窗口和输入类型。
