# DeepSeek 在 Responses summary 通道上流式输出的思考

- **Date:** 2026-12-10
- **Type:** fix
- **Scope:** `deepseek_official`, `tests`
- **PR:** [#373](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/373)

[English](2026-12-10-deepseek-summary-channel.md)

## 变更内容

- `deepseek-official` 除 `response.reasoning_text.delta` 外，也把 `response.reasoning_summary_text.delta` 读作思考。TokenDance 为 `deepseek-v4.1-flash` 提供的 Responses 路径把 DeepSeek 的原始思维链放在 summary 通道上流式输出；此前客户端丢弃了它，这些轮次因此没有 `thinking.done`，回放时也不带 reasoning 条目。
- 回放方式不变：无论思考来自哪个通道，都由思考文本重建一个以 `reasoning_text` 为内容的 `reasoning` 条目。TokenDance 接受这一形式，并将其渲染进提示词。
- `response.reasoning_summary_part.added`、`response.reasoning_summary_part.done` 与 `response.reasoning_summary_text.done` 列为已知的生命周期事件，开启 `MMSP_DEBUG` 时不再因它们抛出 `UnknownEventError`。
