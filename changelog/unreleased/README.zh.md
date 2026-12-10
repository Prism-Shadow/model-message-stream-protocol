# 未发布

[English](README.md)

- [2026-12-10] `deepseek-official` 读取在 Responses summary 通道（`response.reasoning_summary_text.delta`）上流式输出的 DeepSeek 思考，TokenDance 提供 `deepseek-v4.1-flash` 时即是如此；这些轮次因此保留思考，并以 `reasoning_text` 回放。([详情](2026-12-10-deepseek-summary-channel.zh.md), [#373](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/373))
