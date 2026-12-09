# 按模态分三组定价，以及 computeCost

- **Date:** 2026-12-09
- **Type:** feature
- **Scope:** `registry`, `tests`, `site`, `skills`, `.github`
- **PR:** [#367](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/367)
- **Breaking:** yes — `ModelPricing` 的 `prompt_tokens`、`response_tokens` 与 `cached_tokens` 由数字改为按模态定价的 `ModalityPrices` 对象，且 `SupportedModel.pricing` 改为必填

[English](2026-12-09-modality-prices.md)

## 变更内容

- `ModelPricing` 由 `currency` 与三组按 `usage_metadata` 计数桶命名的价格组成，与 [MMSP-RFC-0012](../../design/rfcs/MMSP-RFC-0012-thinking-priced-as-output.zh.md) §4（[#365](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/365)）的规定一致：必填的 `prompt_tokens` 与 `response_tokens`，以及可选的 `cached_tokens`。每组是一个 `ModalityPrices`，包含可选的 `text`、`image`、`video`、`audio` 每百万 token 价格，以及按每次计费调用计价的 `tool`。`response_tokens` 同时为 `thoughts_tokens` 与 `response_tokens` 两个计数定价，不再有思考价格。`ModalityPrices` 与 `PriceSet` 从两个包的根导出，`SupportedModel.pricing` 改为必填。
- `price_of(pricing, set, modality)` / `priceOf` 解析单个价格：prompt 或 response 组未列出的 token 模态按该组的 `text` 价格计；缓存命中取缓存组中该模态的价格，没有则取缓存组的 `text` 价格，再没有则取 prompt 组的价格；`tool` 从不回退。`compute_cost(usage, pricing)` / `computeCost` 计算单轮成本：对 `text`、`image`、`video`、`audio` 求和 `cached × P(cached) + prompt × P(prompt) + (thoughts + response) × P(response)` 后除以 1,000,000，再加上 `response_tokens.tool × P(response, tool)`；为 null 的计数桶与缺失的价格按 0 计。二者均从两个包的根导出。
- 注册表的 `_usd` / `_cny`（`usd` / `cny`）辅助函数按位置接收文本输入价与文本输出价（平台未列出时为 `None` / `null`），并以附加参数接收缓存文本价、各组的 `image`、`video`、`audio` 价格，以及按次计价的 `tool`。`_cny` 换算按次价格时保留 9 位小数，每百万价格保留 6 位。
- 每一行都改用新结构表达：原有的输入、输出与缓存命中价格成为各组的 `text` 价格，厂商按模态列价的行写入各模态价格（见下表）。新增测试检查每一行都能通过 prompt 组为其 `input_modalities` 中的每个模态定价，通过 response 组为其 `output_modalities` 中的每个模态定价，其中 `Embed` 按文本计，`Web` 按 `tool` 计。
- 原先没有价格的 14 行补全了价格；另有 16 行取自 PenguinHarness 目录：TokenDance 的 `hy4-flash` 与 `deepseek-tts`、OpenCode Go 的 6 行以及 Penguin Go 的 8 行（见下表）。注册表由 397 行增至 413 行。
- 状态探测按计数桶与模态记录用量，并用 `compute_cost` 计算成本。
- `/models.json` 为每一行按存储结构写出三组价格，其 `pricing` 说明给出了价格查找规则与成本公式。
- 模型索引恢复为三个可排序的价格列：缓存 / 输入 / 输出（Cached / Input / Output），各列显示该组的文本价格，可切换 USD 或 CNY。没有文本价格的组在数字前加模态标签，显示其图像、视频、音频或按次价格（「图 30.00」/ "img 30.00"）；按模态定价的组在提示框、接入代码对话框与 Agent 提示词中列出全部价格。行标记去掉了每行的价格属性以及每个单元格的列名与单位：`/models/` 由 1,348,721 字节降至 1,240,853 字节（`gzip -9` 后由 61,258 降至 57,672），`/zh/models/` 由 1,362,943 降至 1,255,422（62,197 降至 58,563），`/models.json` 由 130,774 增至 147,608（7,665 增至 8,549）。
- `llms.txt`、客户端文档、`mmsp-python` 与 `mmsp-typescript` 的 API 和模型参考，以及 `mmsp-dev` Skill，改为描述三组价格、`price_of` 与 `compute_cost`。

## 注册表元数据

按模态定价的行，每百万 token（调用按次）：

| 模型 | 平台 | 客户端 | Prompt | Response | 缓存 |
| --- | --- | --- | --- | --- | --- |
| `gemini-nano-banana-3`、`gemini-nano-banana-2.1` | Gemini API、OpenRouter | `google-official`、`openai-image` | 文本 $1.50 | 文本 $7.50，图像 $30 | – |
| `gemini-nano-banana-2.1` | Penguin Go | `mmsp` | 文本 $1.50 | 文本 $7.50，图像 $30 | – |
| `gemini-3.1-flash-lite-image` | Gemini API | `google-official` | 文本 $0.25 | 文本 $1.50，图像 $30 | – |
| `gemini-3.1-flash-image` | Gemini API、Vertex AI | `google-official`、`google-genai` | 文本 $0.50 | 文本 $3，图像 $60 | Vertex AI 上文本 $0.05 |
| `gemini-omni-1.2-flash` | Gemini API | `google-official` | 文本 $1.50 | 文本 $9，视频 $12 | – |
| `gemini-3.8-flash-tts` | Gemini API、Vertex AI、OpenRouter | `google-official`、`google-genai`、`openai-speech` | 文本 $1 | 音频 $18 | – |
| `gemini-3.8-flash-lite-tts` | Gemini API、OpenRouter | `google-official`、`openai-speech` | 文本 $1 | 音频 $12 | – |
| `gemini-3.8-flash-tts` | Penguin Go | `mmsp` | 文本 $0.50 | 音频 $9 | – |
| `gemini-3.1-flash-lite` | Gemini API | `google-official` | 文本 $0.25，音频 $0.50 | 文本 $1.50 | 文本 $0.025，音频 $0.05 |
| `gemini-3-flash-preview` | Gemini API | `google-official` | 文本 $0.50，音频 $1 | 文本 $3 | 文本 $0.05，音频 $0.10 |
| `gpt-image-2.6-sunburst`、`gpt-image-2.6-flare`、`gpt-image-2.5-sunburst`、`gpt-image-2.5-flare` | OpenAI | `openai-official` | 文本 $5，图像 $8 | 图像 $30 | 文本 $1.25，图像 $2 |
| `openai/gpt-image-2.6-sunburst`、`-2.6-flare`、`-2.5-sunburst`、`-2.5-flare` | OpenRouter | `openai-image` | 文本 $5 | 图像 $30 | – |
| `bytedance-seed/seedream-5-5`、`bytedance-seed/seedream-5-0-flash` | OpenRouter | `openai-image` | 文本 0 | 图像 $20、$18 | – |
| `seedream-5.0-lite` | TokenDance | `openai-image` | 文本 0 | 图像 ¥220 | – |
| `gpt-transcribe`、`openai/gpt-transcribe`、`fish-audio/transcribe-1` | OpenAI、OpenRouter | `openai-official`、`openai-transcription` | 音频 $75、$75、$100 | 文本 0 | – |
| `deepseek-asr` | DeepSeek、TokenDance、Penguin Go | `deepseek-official`、`deepseek-transcription`、`mmsp` | 音频 ¥216.67、¥110、¥216.67 | 文本 0 | – |
| `deepseek-tts` | DeepSeek、TokenDance、Penguin Go | `deepseek-official`、`deepseek-speech`、`mmsp` | 文本 ¥300、¥150、¥300 | 音频 0 | – |
| `fish-audio/drama-3` | OpenRouter | `openai-speech` | 文本 $10 | 音频 0 | – |
| `deepseek-search`、`deepseek-fetch` | DeepSeek、TokenDance、Penguin Go | `deepseek-official`、`deepseek-webtool`、`mmsp` | 文本 0 | tool ¥0.005 | – |
| `jina-search`、`jina-fetch` | Jina | `jina-webtool` | 文本 $0.05 | tool 0 | – |
| `perplexity/sonar-pro`、`perplexity/sonar-reasoning-pro`、`perplexity/sonar` | OpenRouter | `openai-responses` | 文本 $3、$2、$1 | 文本 $15、$8、$1，tool $0.005 | – |
| 全部 `anthropic-official` 行（19 行） | Anthropic | `anthropic-official` | 同原价 | 同原价，tool $0.01（网页搜索） | 同原价 |
| Gemini 3 及以上的文本与图像行（14 行） | Gemini API | `google-official` | 同原价 | 同原价，tool $0.014（Grounding 查询） | 同原价 |
| 全部 `ant-messages` 行（15 行） | TokenDance、OpenCode Go | `ant-messages` | 同原价 | 同原价，tool ¥0.07 / $0.01（Anthropic 官方网页搜索价，平台未公布） | 同原价 |
| Gemini 文本与图像行（8 行） | Penguin Go | `mmsp` | 同原价 | 同原价，tool $0.014（Google 官方 Grounding 价，中转未公布） | 同原价 |

按张计费的行存储单张价格 × 1,000，与其客户端每张图计的 1,000 个 `image` response token 相对应。Gemini TTS 行存储 Google 自 2027-01-01 起的价格，2026-12-31 之前 Google 按半价计费。向量模型存储 `response_tokens: {text: 0}`。

除上表的媒体行外，首次定价的行（每百万 token）：Gemini API 的 `gemini-embedding-2`（文本 $0.20 / 0），SiliconFlow 的 `Qwen/Qwen3-Embedding-8B`（文本 ¥0.28 / 0），TokenDance 的 `minimax-m3`（文本 ¥2.1 / ¥8.4，缓存 ¥0.42，取目录中的 Chat Completions 价格，因为目录未列出 `minimax-official` 所用 Responses 协议的价格），以及 ModelScope 的 `deepseek-ai/DeepSeek-V4.1-Flash`、`Qwen/Qwen3.8-27B` 与 `Qwen/Qwen3.8-Flash-Next`（免费）。

新增的行，每百万 token（未注明模态者为文本价格）：

| 模型 | 平台 | 客户端 | 输入 | 上下文 | Prompt | Response | 缓存 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `hy4-flash` | TokenDance | `openai-responses` | Text, Image | 1,000,000 | ¥0.25 | ¥1 | ¥0.01 |
| `deepseek-tts` | TokenDance（`/gateway/deepseek`） | `deepseek-speech` | Text | – | ¥150 | 音频 0 | – |
| `longcat-2.5` | OpenCode Go | `openai-chat` | Text, Image | 1,000,000 | $0.30 | $1.20 | $0.006 |
| `qwen4-max` | OpenCode Go（`/anthropic`） | `ant-messages` | Text, Image | 1,000,000 | $1.50 | $4.50 | $0.075 |
| `hy4` | OpenCode Go | `openai-chat` | Text, Image | 1,048,576 | $0.834 | $2.501 | $0.042 |
| `hy4-flash-free`、`beam-free`、`iceman-contributor-free` | OpenCode Go | `openai-chat` | Text, Image / Text / Text | 1,048,576 / 1,048,576 / 262,144 | 0 | 0 | 0 |
| `gemini-4-hydrogen` | Penguin Go | `mmsp` | Text, Image | 1,048,576 | $1.50 | $7.50 | $0.075 |
| `gemini-nano-banana-2.1` | Penguin Go | `mmsp` | Text, Image | 131,072 | $1.50 | $7.50，图像 $30 | – |
| `gemini-omni-1.2-flash` | Penguin Go | `mmsp` | Text, Image | – | $1.50 | $12（文本与视频） | – |
| `gemini-3.8-flash-tts` | Penguin Go | `mmsp` | Text | – | $0.50 | 音频 $9 | – |
| `deepseek-tts` | Penguin Go | `mmsp` | Text | – | ¥300 | 音频 0 | – |
| `deepseek-asr` | Penguin Go | `mmsp` | Audio | – | 音频 ¥216.67 | 0 | – |
| `deepseek-search`、`deepseek-fetch` | Penguin Go | `mmsp` | Text | – | 0 | tool ¥0.005 | – |

## 兼容性

- 不提供兼容层：`pricing.prompt_tokens`、`pricing.response_tokens` 与 `pricing.cached_tokens` 都是对象。文本价格读 `pricing.prompt_tokens.text`，任意模态的价格读 `price_of(pricing, "prompt_tokens", m)` / `priceOf(pricing, "prompt_tokens", m)`，单轮成本读 `compute_cost(usage, pricing)` / `computeCost(usage, pricing)`；不再有 `thoughts_tokens` 价格。
- 没有缓存命中价格的行不带 `cached_tokens`：缓存命中按 prompt 价格计。
- 类型为 `SupportedModel` 的 TypeScript 对象必须设置 `pricing`。
