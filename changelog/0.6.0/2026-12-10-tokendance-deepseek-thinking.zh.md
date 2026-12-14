# TokenDance 的 DeepSeek 条目保留思考内容

- **Date:** 2026-12-10
- **Type:** fix
- **Scope:** `registry`, `deepseek_official`, `site`, `tests`
- **PR:** [#373](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/373)

[English](2026-12-10-tokendance-deepseek-thinking.md)

## 变更内容

- TokenDance 条目 `deepseek-v4.1-flash` 与 `deepseek-v4-flash-0731` 的客户端由 `deepseek-official` 改为 `openai-responses`，仍走同一条 `https://tokendance.space/gateway/v1` Responses 路径，价格、上下文窗口与模态不变。网关把 DeepSeek 的思维链放在 summary 通道（`response.reasoning_summary_text.delta`）上流式输出，reasoning 条目带有 `encrypted_content`。`openai-responses` 将其保留为思考，在 `fidelity` 中记下 `channel: "summary"` 与该 `encrypted_content`，回放时以带 `encrypted_content` 的 `summary_text` reasoning 条目发回，并以 `reasoning.effort` 发送思考等级。对这两个 id，TokenDance 接受它发出的每一个 effort（从 `none` 到 `max`）。
- `deepseek-official` 除 `response.reasoning_text.delta` 外，也把 `response.reasoning_summary_text.delta` 读作思考；无论思考来自哪个通道，都以 `reasoning_text` 内容回放。`response.reasoning_summary_part.added`、`response.reasoning_summary_part.done` 与 `response.reasoning_summary_text.done` 列为已知的生命周期事件，开启 `MMSP_DEBUG` 时不再因它们抛出 `UnknownEventError`。
- 模型页的 TokenDance 段落改为写明 `deepseek-v4.1-flash` 使用 `openai-responses`。
