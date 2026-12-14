# 所有客户端按模态统计 UsageMetadata

- **Date:** 2026-11-28
- **Type:** feature
- **Scope:** `types`, `utils`, `integration`, clients, `tests`
- **PR:** [#366](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/366)
- **Breaking:** yes — every `UsageMetadata` bucket became a `ModalityCounts` in place of a number

[English](2026-11-28-modality-usage.md)

## 变更内容

- Python 与 TypeScript 的 `UsageMetadata` 由四个 `ModalityCounts` 分桶组成：`cached_tokens`、`prompt_tokens`、`thoughts_tokens`、`response_tokens`，每个分桶有五个整数键 `text`、`image`、`video`、`audio`、`tool`；端点对某个分桶毫无报告时为 `null` / `None`（[MMSP-RFC-0012](../../design/rfcs/MMSP-RFC-0012-thinking-priced-as-output.zh.md) §3，RFC PR [#365](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/365)）。两个包导出 `UsageModality`、`ModalityCounts`、`emptyModalityCounts`、`textCounts`、`sumModalityCounts`、`addModalityCounts`（`empty_modality_counts`、`text_counts`、`sum_modality_counts`、`add_modality_counts`）；`sumModalityCounts` 相加 `text`、`image`、`video`、`audio`，不含 `tool`。
- 各客户端按厂商报告的模态细分拆分计数：媒体计入各自的键，其余计入 `text`；计数小于其应含的媒体时，整个计数记为 `text`。没有细分的计数记入 `text`，思考仍记在 `thoughts_tokens.text`。
- `google-official` 按 Interactions 的 `cached_tokens_by_modality`、`input_tokens_by_modality`（减去缓存中的媒体）与 `output_tokens_by_modality` 拆分缓存、输入与输出总数，并把 `grounding_tool_count` 计入 `response_tokens.tool`。`google-genai` 按 generateContent 的 `cache_tokens_details`、`prompt_tokens_details`（减去缓存中的媒体）与 `candidates_tokens_details` 拆分。2026-11-28 把输出文本移入 `thoughts_tokens` 的做法已撤销：回答的文本记为 `response_tokens.text`。
- `openai-chat` 按 `prompt_tokens_details.audio_tokens` 与 OpenRouter 的 `video_tokens` 拆分 `prompt_tokens`，按 `completion_tokens_details.audio_tokens` 与 OpenRouter 的 `image_tokens` 拆分输出，`reasoning_tokens` 记入 `thoughts_tokens.text`。`anthropic-official` 与 `ant-messages` 把 `server_tool_use.web_search_requests` 计入 `response_tokens.tool`。`openai-official`、`openai-responses`、`deepseek-official`、`minimax-official`、`zai-official`、`moonshot-official`、`openai-embedding` 与 `jina-webtool` 把总数记入 `text`。
- `deepseek-webtool`（`deepseek-search`、`deepseek-fetch`）对每个计费请求记 `1` 个 `response_tokens.tool`，取代原先的 1,000 个 `prompt_tokens`，`prompt_tokens` 为 null。`openai-transcription` 与 `deepseek-transcription` 把计费秒数记入 `prompt_tokens.audio`；`openai-speech` 与 `deepseek-speech` 把字节数或计费字符数记入 `prompt_tokens.text`。`openai-image` 把图像输出记入 `response_tokens.image`。
- `openai-speech` 的 `gemini` 插件（`gemini-.*tts`，即 OpenRouter 的 `google/gemini-3.8-flash-tts` 与 `google/gemini-3.8-flash-lite-tts`）对每个响应记 ⌈音频秒数 × 25⌉ 个 `response_tokens.audio`，再按消息求和；秒数由 16 位 PCM 的字节长度与其内容类型中的 `rate`、`channels` 算出（[MMSP-RFC-0012](../../design/rfcs/MMSP-RFC-0012-thinking-priced-as-output.zh.md) §6）。`openai-speech` 通过 `on_wire_event` / `onWireEvent` 把每个响应的计数交给插件。
- `fixOpenrouterUsageMetadata` / `fix_openrouter_usage_metadata` 在 `response_tokens.text` 小于零时把思考加回其中。Tracer、Playground 与服务端指标用 `sumModalityCounts` 相加每个分桶；Tracer 与 Playground 列出含媒体分桶的各模态，并单独显示工具调用次数。
- 两种语言的共享实时测试把每个用量分桶作为 `ModalityCounts` 检查：五个键齐全且均不为负，不再把分桶与 `0` 比较。
- `llmsdk_docs/gemini_interactions/README.md` 与 `llmsdk_docs/openrouter_media/README.md` 记录了 2026-11-28 实测 API 为 Nano Banana、Gemini TTS、Vertex AI 的 `gemini-3.1-flash-image` 以及 Gemini API 的 `gemini-embedding-2` 返回的用量。

## 按模态的用量

| 端点 | 上游用量（实测） | `thoughts_tokens` | `response_tokens` |
| --- | --- | --- | --- |
| `gemini-nano-banana-2.1`，`google-official`，开启思考摘要 | `total_output_tokens` 193，`image` 1,120，`total_thought_tokens` 898 | `text` 898 | `text` 193，`image` 1,120 |
| `gemini-nano-banana-2.1`，`google-official` | `total_output_tokens` 1,253，`image` 1,120，`total_thought_tokens` 0 | `text` 0 | `text` 133，`image` 1,120 |
| `gemini-omni-1.2-flash`，`google-official` | `total_output_tokens` 5,793，`video` 5,793，`total_thought_tokens` 408 | `text` 408 | `video` 5,793 |
| `gemini-3.8-flash-tts`，`google-official` | `total_output_tokens` 68，`audio` 68 | `null` | `audio` 68 |
| `gemini-3.1-flash-image`，`google-genai`（Vertex AI） | `candidatesTokenCount` 1,154，`TEXT` 34，`IMAGE` 1,120，`thoughtsTokenCount` 633 | `text` 633 | `text` 34，`image` 1,120 |
| `gemini-3.8-flash-tts`，`google-genai`（Vertex AI） | `candidatesTokenCount` 76，`AUDIO` 76 | `null` | `audio` 76 |
| `google/gemini-3.8-flash-tts`，`openai-speech`（OpenRouter） | 无；88,320 字节的 `audio/pcm;rate=24000;channels=1` | `null` | `audio` 46 |

## 兼容性

- 原先把分桶当作数字读取的使用方，改用 `sumModalityCounts(bucket)` / `sum_modality_counts(bucket)` 读取 token 数，用 `response_tokens.tool` 读取计费调用次数，并用 `addModalityCounts` / `add_modality_counts` 累计多轮用量。在 1.0 之前，tracer 把 0.5 保存的 trace 文件中的数字用量读作文本 token（[向后兼容](2026-12-09-backward-compatibility.zh.md)）；客户端与 `UsageMetadata` 类型只接受新形态。该变更随 MMSP 0.6.0 发布，不为数字分桶提供兼容层。
