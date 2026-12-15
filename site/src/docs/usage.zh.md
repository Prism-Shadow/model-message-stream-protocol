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

每个分桶都是一个 `ModalityCounts`，五个键始终齐全：

| 键 | 计数 |
| --- | --- |
| `text` | 文本 token（含文档）；服务商不报告细分时，整个计数都记在这里 |
| `image`、`video`、`audio` | 该媒体的 token，以服务商报告的细分为准 |
| `tool` | 服务商按次计费的调用：服务端工具调用（Anthropic 网页搜索、Gemini grounding 查询）与按请求计费的端点（`deepseek-search`、`deepseek-fetch`），只出现在 `response_tokens` 中。 |

服务商按模态细分某个计数时，各媒体计入各自的键，其余部分计入 `text`。思考计入 `thoughts_tokens.text`。

## 总计

`sum_modality_counts`（TypeScript 中为 `sumModalityCounts`）给出一个分桶的 token 数：`text + image + video + audio`，不含 `tool`，null 分桶记为 `0`。

```text
input_tokens  = sum(cached_tokens) + sum(prompt_tokens)
output_tokens = sum(thoughts_tokens) + sum(response_tokens)
total_tokens  = input_tokens + output_tokens
tool_calls    = response_tokens.tool
```

服务商未报告的分桶为 null。`add_modality_counts`（`addModalityCounts`）按键相加两个分桶（null 视为全零），可用于累计多轮的用量。

## 读取位置

从 `stop` 事件读取计数，只需读取一次。`delta` 事件中的该字段为 null，无需跨事件累加。

有状态调用记录的助手消息也包含相同的 `usage_metadata`，因此存储的历史会话会保留每一轮的成本。

即使响应抛出了 `EmptyResponseError`，也已消耗 token。该错误同样包含其 `usage_metadata`。`IncompleteStreamError` 包含流中途断开之前已经到达的 `usage_metadata`，没有到达则为 null。

## 多模态与非 Token 计费

非对话端点（图像生成、视频生成、语音合成、语音识别、向量生成、网页搜索与抓取）同样通过 `usage_metadata` 的各分桶报告计费单位，`list_supported_models`（TypeScript 中为 `listSupportedModels`）为每个条目给出定价。`pricing` 分三组：`prompt_tokens`、`response_tokens` 与可选的 `cached_tokens`，每组是一个 `ModalityPrices`：`text`、`image`、`video`、`audio` 为每百万 token 的价格，`tool` 为每次调用的价格。思考没有单列价格，按 `response_tokens` 计费。

`price_of(pricing, set, modality)`（TypeScript 中为 `priceOf`）按下列规则查价：

```text
P(set, m)       = pricing[set][m] ?? pricing[set].text           # m: text, image, video, audio
P(cached, m)    = cached[m] ?? cached.text ?? P(prompt_tokens, m)
P(set, tool)    = pricing[set].tool                              # 不回退
```

`compute_cost(usage, pricing)`（`computeCost`）给出单轮调用的成本：

```text
cost = sum over m in (text, image, video, audio) of (
         cached_tokens[m]                         * P(cached, m)
       + prompt_tokens[m]                         * P(prompt_tokens, m)
       + (thoughts_tokens[m] + response_tokens[m]) * P(response_tokens, m)
       ) / 1_000_000
     + response_tokens.tool * P(response_tokens, tool)
```

为 null 的分桶、条目中没有的价格均按零计。

| 模态与客户端 | `usage_metadata` 计数规则 | `list_supported_models` 中的 `pricing` |
| --- | --- | --- |
| 文本、视觉与推理（`openai-official`、`anthropic-official`、`google-official`、`deepseek-official`、`moonshot-official`、`zai-official`、`minimax-official`、`openai-responses`、`openai-chat`、`ant-messages`、`google-genai`） | 服务商返回的 token 数；服务商按模态拆分时各媒体计入各自的键，思考计入 `thoughts_tokens.text`，服务商计费的服务端工具调用计入 `response_tokens.tool`。 | 输入与输出 token 单价在 `text` 上，厂商为某媒体单列的价格在对应键上（`gemini-3.1-flash-lite` 的音频输入为 $0.50/1M）。服务端工具调用没有价格：厂商在 token 之外另收的搜索费用（Anthropic 网页搜索、Gemini grounding）不予存储，这些调用照常计数，但不计入费用。 |
| 图像生成（`google-official`、`google-genai`、`openai-image`，以及 `gpt-image-*` 下的 `openai-official`） | `prompt_tokens` 报告输入，端点拆分时其图像 token（参考图的）计入 `prompt_tokens.image`。输出中的图像 token 计入 `response_tokens.image`，文本计入 `response_tokens.text`，思考计入 `thoughts_tokens.text`。按张计费的模型（TokenDance 上的 `openai-image`，以及 OpenRouter 的 `bytedance-seed/seedream-*`）每生成一张图在 `response_tokens.image` 中计 `1,000`；按张对参考图计费的端点（OpenRouter 的 Seedream）还为发送的每张参考图在 `prompt_tokens.image` 中计 `1,000`。 | `gemini-nano-banana-2.1` 的 `response_tokens` 为 `{"text": 7.5, "image": 30}`。按张计费的模型，`response_tokens.image` 为单张价格 × 1,000（TokenDance 的 `seedream-5.0-lite` 为 ¥0.22 → ¥220/1M），`prompt_tokens.image` 为单张参考图价格 × 1,000（`bytedance-seed/seedream-5-5` 为 $0.008 → $8/1M）。 |
| 视频生成（`google-official` 上的 `gemini-omni-1.2-flash`） | `prompt_tokens` 报告输入，`thoughts_tokens.text` 报告思考，`response_tokens.video` 报告视频输出 token（默认 720p 下每秒 5,792 个）。 | `response_tokens` 为 `{"text": 9, "video": 12}`。 |
| 视频生成（`dashscope-video`） | DashScope 按视频秒数和分辨率档位计费：MMSP 按输出视频每秒记 `1,000` 个 `response_tokens.video`（取 `usage.output_video_duration`）；发送的文本、图片和音频不计费，`prompt_tokens` 全为 `0`。 | `response_tokens.video` 为 1080P（DashScope 的默认分辨率）下一秒的价格 × 1,000（TokenDance 的 `happywan` 为 ¥0.828 → ¥828/1M）；480P 与 720P 更便宜，不另存价格。 |
| 语音合成（`openai-speech`） | `/audio/speech` 直接流式返回原始音频字节、不带用量头：MMSP 将输入文本的 UTF-8 字节数记入 `prompt_tokens.text`。`response_tokens.audio` 记为 `0`，Gemini TTS 模型（`google/gemini-3.8-flash-tts`、`google/gemini-3.8-flash-lite-tts`）除外，按 Google 公布的每秒 25 个音频 token 记为 `ceil(音频秒数 * 25)`。 | `prompt_tokens.text` 为每百万 UTF-8 字节的价格（如 `fish-audio/drama-3`）；在 Gemini TTS 上为文本输入 token 单价，音频输出单价在 `response_tokens.audio` 上（`google/gemini-3.8-flash-tts` 为 $18/1M）。 |
| 语音合成（`deepseek-speech`，以及 `deepseek-tts` 下的 `deepseek-official`） | DeepSeek 按字符计费，每个汉字（CJK 统一表意文字与兼容表意文字、扩展 A–J）计为 2 个字符，其余字符计为 1 个字符：MMSP 将计费字符数记入 `prompt_tokens.text`。 | `prompt_tokens.text` 为每百万计费字符的价格（¥300/1M = 每万字符 ¥3）。 |
| 语音合成（`google-official` 与 `google-genai` 上的 Gemini TTS） | `prompt_tokens.text` 和 `response_tokens.audio` 报告 Interactions 或 generateContent 返回的文本输入与音频输出 token。 | `prompt_tokens.text` 为文本输入单价，`response_tokens.audio` 为音频输出单价（`gemini-3.8-flash-tts` 为 $18/1M）。 |
| 语音识别（`openai-transcription`、`deepseek-transcription`、`gpt-transcribe` 下的 `openai-official`、`deepseek-asr` 下的 `deepseek-official`） | 按向上取整的音频整秒数计费（`openai-transcription` 为 `ceil(seconds)`，`deepseek-transcription` 为 `ceil(duration_ms / 1000)`）：MMSP 将计费秒数记入 `prompt_tokens.audio`。 | `prompt_tokens.audio` 为每百万秒的价格（即 `每秒单价 * 1_000_000`，例如 `gpt-transcribe` 为 $75/1M = $0.0045/分钟，`fish-audio/transcribe-1` 为 $100/1M = $0.0001/秒，DeepSeek `deepseek-asr` 为 ¥216.67/1M = ¥0.78/小时，TokenDance `deepseek-asr` 为 ¥110/1M = ¥0.00011/秒）。 |
| 向量生成（`openai-embedding`、`google-official`、`google-genai`，以及 `text-embedding-*` 下的 `openai-official`） | `prompt_tokens.text` 报告输入 token 数（`response_tokens` 为 null 或零）。 | `prompt_tokens.text` 为每百万输入 token 的价格；`response_tokens` 为 `{"text": 0}`。 |
| 网页搜索与网页抓取（`jina-webtool`） | `prompt_tokens.text` 报告 Jina 对该次请求计费的 token 数（搜索固定 10,000，抓取为页面 token 数），`response_tokens` 为 null。 | `prompt_tokens.text` 为 Jina 每百万 token 的价格（$0.05/1M）。 |
| 网页搜索与网页抓取（`deepseek-webtool`，以及 `deepseek-search` 和 `deepseek-fetch` 下的 `deepseek-official`） | 按请求次数而非 token 计费：MMSP 将每次计费请求记为一个 `response_tokens.tool`。 | `response_tokens.tool` 为单次请求的价格（¥0.005 = 每千次请求 ¥5）。 |
