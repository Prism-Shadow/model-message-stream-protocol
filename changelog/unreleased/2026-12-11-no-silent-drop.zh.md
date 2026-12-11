# 客户端为跳过的每个上游事件写明理由

- **Date:** 2026-12-11
- **Type:** fix
- **Scope:** `minimax_official`, `moonshot_official`, `openai_chat`, `ant_messages`, `tests`
- **PR:** [#377](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/377)

[English](2026-12-11-no-silent-drop.md)

## 变更内容

- `minimax_official` 除 `response.reasoning_text.delta` 外，也把 `response.reasoning_summary_text.delta` 读作思考，并将 `response.reasoning_summary_part.added`、`response.reasoning_summary_part.done` 与 `response.reasoning_summary_text.done` 列为已知的生命周期事件。TokenDance 在 MiniMax reasoning 条目上附带的 `encrypted_content` 仍不读取，理由写在注释中：只回放思考文本时，计费的输入 Token 与缓存命中 Token 与附带它时相同。
- 拒答改为文本输出：`openai-official`、`openai-responses`、`deepseek-official` 与 `minimax-official` 把 `response.refusal.delta` 转为 `text.delta` 内容项，并将 `response.refusal.done` 列为生命周期事件；`openai-chat`、`openai-chat-vllm-adapter`、`zai-official` 与 `moonshot-official` 把 Chat Completions 的 `refusal` delta 字段转为 `item_id` 为 `refusal` 的 `text.delta` 内容项。
- `prompt_tokens_details` 未给出缓存命中时，`moonshot_official` 改从 Kimi API schema 列出的顶层 `usage.cached_tokens` 读取。
- 设置 `MMSP_DEBUG` 时，已知事件中的未知内容也会抛出 `UnknownEventError`：`response.output_item.added` 上其他类型的 Responses 条目（`openai-official`、`openai-responses`、`deepseek-official`、`minimax-official`），其他类型的 Messages 块或 delta（`anthropic-official`、`ant-messages`），以及 `role`、`content`、`tool_calls`、`reasoning_content`、`reasoning`、`reasoning_details` 之外的非空 Chat Completions delta 字段（`openai-chat`、`openai-chat-vllm-adapter`、`zai-official`、`moonshot-official`）。未设置时，这类内容照旧跳过。
- `google-official` 与 `google-genai` 在注释中写明不读取内置工具 Token 数的理由。
- `.github/ci/stream-fixtures.json` 收录 13 条上游流：api.minimax.io 上的 MiniMax-M3、TokenDance 上的 `minimax-m4`、api.openai.com 上的 `gpt-6-astra`、api.moonshot.cn 上的 `kimi-k3`，以及 api.z.ai、OpenRouter 与 SiliconFlow 上的 GLM-5.2 的抓包；从抓包裁剪而来的 TokenDance DeepSeek summary 通道；Anthropic 文档中的工具调用与扩展思考示例流；以及两种 OpenAI 协议上合成的拒答与一段合成的 Kimi 用量。`test_unknown_events.py` 与 `unknown-events.test.ts` 在设置 `MMSP_DEBUG` 的情况下，把每条流交给其列出的每个客户端回放，并比对完成的内容项、结束原因与用量。
- `mmsp-dev` Skill 新增规则：客户端绝不静默丢弃上游字段或事件。
