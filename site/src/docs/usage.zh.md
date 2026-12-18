---
description: 一次响应的四个用量分桶、每个分桶按模态的计数，以及它们如何相加。
---

每条流的最后一个事件 `stop` 会携带本次请求的计费用量，位于 `usage_metadata` 字段中：共四个分桶，每个分桶按模态计数。

```json
{
  "cached_tokens":   {"text": 120, "image": 0,   "video": 0, "audio": 0, "tool": 0},
  "prompt_tokens":   {"text": 412, "image": 258, "video": 0, "audio": 0, "tool": 0},
  "thoughts_tokens": {"text": 31,  "image": 0,   "video": 0, "audio": 0, "tool": 0},
  "response_tokens": {"text": 27,  "image": 0,   "video": 0, "audio": 0, "tool": 1}
}
```

| 分桶 | 计数 |
| --- | --- |
| `cached_tokens` | 从服务商缓存读取的输入 |
| `prompt_tokens` | 未命中缓存的输入 |
| `thoughts_tokens` | 用于思考的输出 |
| `response_tokens` | 回答本身的输出，以及服务商计费的工具调用 |

每个分桶都是 `null` 或包含以下五个键的 `ModalityCounts` 对象。

| 键 | 计数 |
| --- | --- |
| `text` | 文本和文档 token。对话的总量扣除其他模态后，剩余部分记在这里 |
| `image`、`video`、`audio` | 各媒体的用量。有些端点按秒计数，或每张图片折算为固定的计数。 |
| `tool` | 服务商按次计费的调用：服务端工具调用（Anthropic 网页搜索、Gemini grounding 查询）与按请求计费的端点（`deepseek-search`、`deepseek-fetch`），只出现在 `response_tokens` 中。 |

在 `openai-chat` 上，上游的 `prompt_tokens` 包含缓存命中，`completion_tokens` 包含推理。MMSP 先扣除上游列明的缓存和推理用量，再填写 `prompt_tokens` 和 `response_tokens`。缺少某项明细时，对应的独立分桶为 `null`，原始总量仍计入统计。`thinking_level` 指定思考等级，实际思考 token 数以响应为准。

## 总计

`sum_modality_counts`（TypeScript 中为 `sumModalityCounts`）给出一个分桶的 token 数：`text + image + video + audio`，不含 `tool`，null 分桶记为 `0`。

```text
input_tokens  = sum(cached_tokens) + sum(prompt_tokens)
output_tokens = sum(thoughts_tokens) + sum(response_tokens)
total_tokens  = input_tokens + output_tokens
tool_calls    = response_tokens?.tool ?? 0
```

上例的输入为 790 个 token，输出为 58 个，共 848 个。工具调用 1 次，单独计数。跨轮汇总时，`add_modality_counts`（`addModalityCounts`）将两个分桶按键相加，`null` 视为全零。

## 读取位置

从 `stop` 事件读取计数，只需读取一次。`delta` 事件中的该字段为 null，无需跨事件累加。

有状态调用会把同一份 `usage_metadata` 存进助手消息。要在日后复算费用，请另存当次使用的 `pricing`，包括币种。

即使响应抛出了 `EmptyResponseError`，也已消耗 token。该错误同样包含其 `usage_metadata`。`IncompleteStreamError` 包含流中途断开之前已经到达的 `usage_metadata`，没有到达则为 null。

## 估算费用

用 `list_supported_models()` 或 `listSupportedModels()` 查找与模型 ID、base URL 和客户端都匹配的条目。`pricing` 默认使用美元，注册表按 1 美元兑 7 元人民币的固定比例换算。分档计价时取首档，分时计价时取低谷价。限时折扣、另收的搜索费用等都可能使实际账单与估算不同。

`pricing` 包含 `prompt_tokens`、`response_tokens` 和可选的 `cached_tokens`。每组的 `text`、`image`、`video`、`audio` 按每百万计费单位标价，`tool` 按次标价。思考按对应模态的输出单价计费。

`price_of(pricing, set, modality)`（TypeScript 中为 `priceOf`）按以下规则查价。第一行适用于 `prompt_tokens` 和 `response_tokens` 中的 `text`、`image`、`video` 和 `audio`。

```text
P(set, m)           = pricing[set][m] ?? pricing[set].text
P(cached_tokens, m) = pricing.cached_tokens?.[m]
                      ?? pricing.cached_tokens?.text
                      ?? P(prompt_tokens, m)
P(set, tool)        = pricing[set]?.tool
```

`compute_cost(usage, pricing)`（`computeCost`）用以下公式估算单轮费用。`null` 分桶按零计。按上述规则仍查不到单价时，该项费用按零计。

```text
cost = sum over m in (text, image, video, audio) of (
         cached_tokens[m]                         * P(cached_tokens, m)
       + prompt_tokens[m]                         * P(prompt_tokens, m)
       + (thoughts_tokens[m] + response_tokens[m]) * P(response_tokens, m)
       ) / 1_000_000
     + tool_calls * P(response_tokens, tool)
```

### Gemini Omni 视频示例

以 `google-official` 上的 `gemini-omni-1.2-flash` 为例，按 [Google 标准价](https://aistudio.google.com/docs/pricing#gemini-omni-1.2-flash)，每百万 token 的输入费用为 1.50 美元，文本输出（含思考）为 9 美元，视频输出为 12 美元。

720p 视频每秒计 5,792 个视频 token。6 秒视频共用 34,752 个视频 token，视频输出费用为 `34,752 × 12 ÷ 1,000,000 = 0.417024` 美元。提示词、参考图和思考另计。实际用量以 `stop` 事件中的 `usage_metadata` 为准。

## 多模态与非 Token 计费

| 模态与客户端 | `usage_metadata` 计数规则 | `list_supported_models` 中的 `pricing` |
| --- | --- | --- |
| 文本、视觉与推理（`openai-official`、`anthropic-official`、`google-official`、`deepseek-official`、`moonshot-official`、`zai-official`、`minimax-official`、`openai-responses`、`openai-chat`、`ant-messages`、`google-genai`） | 服务商返回的 token 数；服务商按模态拆分时各媒体计入各自的键，思考计入 `thoughts_tokens.text`，服务商计费的服务端工具调用计入 `response_tokens.tool`。 | 输入与输出 token 单价在 `text` 上，厂商为某媒体单列的价格在对应键上（`gemini-3.1-flash-lite` 的音频输入为 $0.50/1M）。服务端工具调用没有价格：厂商在 token 之外另收的搜索费用（Anthropic 网页搜索、Gemini grounding）不予存储，这些调用照常计数，但不计入费用。 |
| 图像生成（`google-official`、`google-genai`、`openai-image`，以及 `gpt-image-*` 下的 `openai-official`） | `prompt_tokens` 报告输入，端点拆分时其图像 token（参考图的）计入 `prompt_tokens.image`。`openai-image` 未收到输出图像明细时，将输出扣除思考后的剩余部分计入图像。输出中的图像 token 计入 `response_tokens.image`，文本计入 `response_tokens.text`，思考计入 `thoughts_tokens.text`。按张计费的模型（TokenDance 上的 `openai-image`，以及 OpenRouter 的 `bytedance-seed/seedream-*`）每生成一张图在 `response_tokens.image` 中计 `1,000`；按张对参考图计费的端点（OpenRouter 的 Seedream）还为发送的每张参考图在 `prompt_tokens.image` 中计 `1,000`。 | `gemini-nano-banana-2.1` 的 `response_tokens` 为 `{"text": 7.5, "image": 30}`。按张计费的模型，`response_tokens.image` 为单张价格 × 1,000（TokenDance 的 `seedream-5.0-lite` 为 ¥0.22 → ¥220/1M），`prompt_tokens.image` 为单张参考图价格 × 1,000（`bytedance-seed/seedream-5-5` 为 $0.008 → $8/1M）。 |
| 视频生成（`google-official` 上的 `gemini-omni-1.2-flash`） | `prompt_tokens` 报告输入，`thoughts_tokens.text` 报告思考，`response_tokens.video` 报告视频输出 token（默认 720p 下每秒 5,792 个）。 | 每百万 token 的美元单价为 `prompt_tokens.text = 1.5`、`response_tokens.text = 9`、`response_tokens.video = 12`。 |
| 视频生成（`dashscope-video`） | DashScope 按视频秒数和分辨率档位计费：MMSP 按输出视频每秒记 `1,000` 个 `response_tokens.video`（取 `usage.output_video_duration`）；发送的文本、图片和音频不计费，`prompt_tokens` 全为 `0`。 | `response_tokens.video` 为 1080P（DashScope 的默认分辨率）下一秒的价格 × 1,000（TokenDance 的 `happywan` 为 ¥0.828 → ¥828/1M）；480P 与 720P 更便宜，不另存价格。 |
| 语音合成（`openai-speech`） | `/audio/speech` 直接流式返回原始音频字节、不带用量头：MMSP 将输入文本的 UTF-8 字节数记入 `prompt_tokens.text`。`response_tokens.audio` 记为 `0`，Gemini TTS 模型（`google/gemini-3.8-flash-tts`、`google/gemini-3.8-flash-lite-tts`）除外，按 Google 公布的每秒 25 个音频 token 记为 `ceil(音频秒数 * 25)`。 | `prompt_tokens.text` 为每百万 UTF-8 字节的价格（如 `fish-audio/drama-3`）；在 Gemini TTS 上为文本输入 token 单价，音频输出单价在 `response_tokens.audio` 上（`google/gemini-3.8-flash-tts` 为 $18/1M）。 |
| 语音合成（`deepseek-speech`，以及 `deepseek-tts` 下的 `deepseek-official`） | DeepSeek 按字符计费，每个汉字（CJK 统一表意文字与兼容表意文字、扩展 A–J）计为 2 个字符，其余字符计为 1 个字符：MMSP 将计费字符数记入 `prompt_tokens.text`。 | `prompt_tokens.text` 按每百万计费字符标价。DeepSeek 官方刊例价为 ¥300，TokenDance 的注册表条目为 ¥150。 |
| 语音合成（`google-official` 与 `google-genai` 上的 Gemini TTS） | `prompt_tokens.text` 和 `response_tokens.audio` 报告 Interactions 或 generateContent 返回的文本输入与音频输出 token。 | `prompt_tokens.text` 为文本输入单价，`response_tokens.audio` 为音频输出单价（`gemini-3.8-flash-tts` 为 $18/1M）。 |
| 语音识别（`openai-transcription`、`deepseek-transcription`、`gpt-transcribe` 下的 `openai-official`、`deepseek-asr` 下的 `deepseek-official`） | 按向上取整的音频整秒数计费（`openai-transcription` 为 `ceil(seconds)`，`deepseek-transcription` 为 `ceil(duration_ms / 1000)`）：MMSP 将计费秒数记入 `prompt_tokens.audio`。 | `prompt_tokens.audio` 为每百万秒的价格（即 `每秒单价 * 1_000_000`，例如 `gpt-transcribe` 为 $75/1M = $0.0045/分钟，`fish-audio/transcribe-1` 为 $100/1M = $0.0001/秒，DeepSeek `deepseek-asr` 为 ¥216.67/1M = ¥0.78/小时，TokenDance `deepseek-asr` 为 ¥110/1M = ¥0.00011/秒）。 |
| 向量生成（`openai-embedding`、`google-official`、`google-genai`，以及 `text-embedding-*` 下的 `openai-official`） | `prompt_tokens.text` 记录已报告的输入 token 数。若 `google-official` 未返回 `gemini-embedding-2` 的输入用量，`prompt_tokens` 为 `null`，估算结果为零，实际仍可能收费。 | `prompt_tokens.text` 为每百万输入 token 的价格；`response_tokens` 为 `{"text": 0}`。 |
| 网页搜索与网页抓取（`jina-webtool`） | `prompt_tokens.text` 报告 Jina 对该次请求计费的 token 数（搜索固定 10,000，抓取为页面 token 数），`response_tokens` 为 null。 | `prompt_tokens.text` 为 Jina 每百万 token 的价格（$0.05/1M）。 |
| 网页搜索与网页抓取（`deepseek-webtool`，以及 `deepseek-search` 和 `deepseek-fetch` 下的 `deepseek-official`） | 按请求次数而非 token 计费：MMSP 将每次计费请求记为一个 `response_tokens.tool`。 | `response_tokens.tool` 为单次请求的价格（¥0.005 = 每千次请求 ¥5）。 |
