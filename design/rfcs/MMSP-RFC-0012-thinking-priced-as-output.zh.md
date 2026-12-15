# MMSP-RFC-0012 按模态计量与计价

- Feature Name: `thinking_price`
- Start Date: 2026-11-20
- RFC PR: [#359](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/359)
- Updated by: [#365](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/365), [#390](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/390), [#392](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/392)
- Implementation PR: [#360](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/360), [#366](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/366), [#367](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/367), [#369](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/369), [#381](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/381), [#389](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/389), [#391](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/391)
- Kind: change

[English](MMSP-RFC-0012-thinking-priced-as-output.md)

## Abstract

**`UsageMetadata`** 的每个用量分桶都是按模态拆分的 **`ModalityCounts`**（`text`、`image`、`video`、`audio`，以及表示计费调用次数的 `tool`），**`ModelPricing`** 含与分桶同名的**三套 `ModalityPrices`**（`cached_tokens`、`prompt_tokens`、`response_tokens`，最后一套也为思考计价），一轮调用的费用即**各模态计数乘以其单价之和**。平台计费的每一项数量都计入用量，端点不报告时**按写明的规则推算**。

## 1. Introduction

- **一个回答有两种输出单价**：Google 为 `gemini-nano-banana-2.1` 标价输入 $1.50、文本输出与思考 $7.50、图像输出 $30（读取于 2026-11-19），为 `gemini-omni-1.2-flash` 标价文本输出 $9、视频输出 $12（读取于 2026-11-06）；OpenRouter 为 `google/gemini-nano-banana-2.1` 标价 `completion` $7.50、`image_output` $30（读取于 2026-11-19）。若只有一个输出单价，这些回答的思考与文本都会按图像或视频单价计费。
- **负责人决定（2026-11-28），关于模态**：文本与思考同价，因而同桶，媒体输出单列另一桶（「对于输出价格不同模态不一样的模型，把推理和输出的文本都可以归并到推理 token，图片或者视频单列输出 token。MMSP 先读取上游的模态明细，再把同价的正文文本和推理合到 thoughts_tokens，把图片或视频单独放进 response_tokens。这样就可以表示模态的价格了。」）。已于 2026-12-09 被取代。
- **没有价格的行**：在 dev [fe517a8](https://github.com/Prism-Shadow/model-message-stream-protocol/commit/fe517a8)（2026-11-28）上，有十四行没有 `pricing`：Google 的 `gemini-3.1-flash-lite-image`、`gemini-3.1-flash-image`、`gemini-3.8-flash-tts`、`gemini-3.8-flash-lite-tts` 与 `gemini-embedding-2`；OpenRouter 的 `google/gemini-3.8-flash-tts` 与 `google/gemini-3.8-flash-lite-tts`，按 `/audio/speech` 不报告的音频输出 token 计费；SiliconFlow 的 `Qwen/Qwen3-Embedding-8B`；Vertex AI 的 `gemini-3.1-flash-image` 与 `gemini-3.8-flash-tts`；TokenDance 的 `minimax-m3`；以及 ModelScope 的 `deepseek-ai/DeepSeek-V4.1-Flash`、`Qwen/Qwen3.8-27B` 与 `Qwen/Qwen3.8-Flash-Next`。使用方无法为其中任何一行的调用计价。
- **负责人决定（2026-11-28），关于价格**：价格不得省略，embedding 按输入计价，模型索引列出四档价格（「而且 MMSP 的索引必须表示清楚模型价格，不能省略。比如 TTS、image、embedding 也要有价格，embedding 的放 input 里面。」「模型索引的价格列也应该写缓存、输入、推理、输出四档价格。」「MMSP 的义务目前也包括必须让下游知道模型的token量,以及快速获取费用,所以费用不能空.」）。四档价格已于 2026-12-09 被取代。
- **按张计费的价格曾按 token 存放**：TokenDance 的图像模型按张计费（`qwen-image-2.1-turbo` ¥0.1、`qwen-image-2.1-pro` ¥0.25，读取于 2026-11-28；`seedream-5.0-lite` ¥0.22，读取于 2026-11-04），OpenRouter 的 `bytedance-seed/seedream-5-5`（$0.02，读取于 2026-11-16）与 `bytedance-seed/seedream-5-0-flash`（$0.018，读取于 2026-11-04）也是如此。注册表把每张的价格摊到某一尺寸的 token 数上存放（TokenDance 的 2048x2048 为 16,384，OpenRouter 的 1K 约 4,096），于是更大的图像算出的费用是其固定单张价格的数倍。OpenRouter 还对发给 `bytedance-seed/seedream-5-5` 的每张参考图收费 $0.008（其 endpoints API，读取于 2026-11-28），用量未计入。
- **输入按模态计价**：OpenAI 为 `gpt-image-2.6-sunburst` 标价每百万 token 文本输入 $5、图像输入 $8，缓存 $1.25 与 $2，图像输出 $30（`llmsdk_docs/openai_images/`）。若输入只有一个单价，其参考图会按文本单价计费。
- **按次计费**：Anthropic 的网页搜索每 1,000 次收费 $10（`llmsdk_docs/claude5_5/docs/pricing.md`），OpenRouter 在 `perplexity/sonar` 的 token 之外按每 1,000 次请求 $5 收取网页搜索费用，DeepSeek 的 Search 与 Fetch 每 1,000 次成功请求收费 ¥5。用量里没有调用次数的计数：DeepSeek 的每次请求记作 1,000 个提示 token（[#336](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/336)），其他调用则完全未计入。
- **线路上的 0.5 服务端**：2026-12-15，Penguin Go 的 MMSP 服务端（`https://go.penguin.ooo/api/v1`）仍发送 0.5 的数字分桶（`"usage_metadata": {"cached_tokens": 0, "prompt_tokens": 12, "thoughts_tokens": 0, "response_tokens": 1}`），0.6.0 的 `mmsp` 客户端将其原样传出。0.6.0 上的第一次状态运行（2026-12-14）因此以 `TypeError: 'int' object is not subscriptable` 中止，未发布任何数据（[#391](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/391)）。中继按自己的节奏升级，其客户端无法选择所读取的版本。

| 日期 / PR | 变更与原因 |
| --- | --- |
| 2026-11-20（[#359](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/359)，由 [#360](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/360) 实现） | **思考按输出计价**：负责人决定模型没有单独的思考价格，PenguinHarness 的计量也把思考算作输出。`ModelPricing` 去掉了 `thoughts_tokens`，一轮调用的思考按 `response_tokens` 计费，厂商为思考列出更低单价的两行（`gemini-omni-1.2-flash`，[#318](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/318)；`gemini-nano-banana-2.1`，[#349](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/349)）也不例外。 |
| 2026-11-28（[#365](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/365)） | **输出按模态计价**：上述负责人决定推翻了 2026-11-20 的规则。`thoughts_tokens` 重新成为单价，每一行必填；在按模态拆分的响应上，它也涵盖文本。此前的规则并未发布：0.5.12 仍带有该键。各节均已重写；本 RFC 原题为“思考按输出计价”，随之改名。 |
| 2026-12-09（[#365](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/365)） | **按模态计量与计价**：负责人在 2026-11-28 的方案发布前将其取代（「现在我觉得不可避免我们要引入模态 token 和模态价格了。token usage 现在重构一下：cached tokens、prompt tokens、thoughts tokens、responses tokens 都要用同一种数据结构表示，都要有模态结构在里面，比如 text、image、video、audio、tool，tool 表示按次计算的价格。价格还是按照三套计算：输入、输出、缓存，但是模型索引外面显示的是文本的价格，实际存档时候也要用类似的模态结构来存，和 token 的模态结构一一对应。」；对几个待定点，「都按照你推荐的方案做吧」）。每个用量分桶都成为 `ModalityCounts`，`thoughts_tokens` 只含思考，`tool` 计计费调用次数，`ModelPricing` 含三套 `ModalityPrices`，不设思考单价；模型索引显示每套价格的文本单价。按张计费的参考图每张记 1,000 个 `prompt_tokens.image`（负责人当天交由协调者决定）。0.5.13 发布的是 2026-11-20 的规则，即三个标量单价，因此四档价格的键无需兼容。各节均已重写；本 RFC 原题为“输出按模态计价”，随之改名。 |
| 2026-12-14（[#390](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/390)） | **搜索计数但不计价**：负责人决定，厂商在对话模型的 token 之外另收的搜索费用无需存储（「输出不需要存入谷歌那种带搜索的价格,没有保存的必要,现在用不到它」）。0.6.0 在 59 个对话与图像行上存放了它：Gemini 行上 Google grounding 每次查询 $0.014，Claude 行上 Anthropic 网页搜索每次 $0.01，未公布价格的网关行沿用同一价格，Perplexity 搜索每次请求 $0.005。如今按次单价只属于网页工具；客户端仍对搜索调用计数。 |
| 2026-12-14（[#392](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/392)，由 [#391](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/391) 实现） | **线路成为第二处读取侧例外**：§8 曾规定用量跨版本不做转换（§9）。现在 0.6 的读取方把 0.5 对端在事件、请求消息与错误对象中发送的数字分桶读作文本 token，直至 1.0，与读取旧 trace 文件的方式相同；反方向仍不转换。 |

## 2. Conventions and Terminology

本文中的关键词“必须”“不得”“应当”“不应”“可以”依次对应 BCP 14（[RFC 2119](https://www.rfc-editor.org/rfc/rfc2119)、[RFC 8174](https://www.rfc-editor.org/rfc/rfc8174)）中的 MUST、MUST NOT、SHOULD、SHOULD NOT 与 MAY，按其定义解释；本文只在这一含义上使用这五个词。

- **模态**：`text`、`image`、`video`、`audio` 四种 token 模态之一，或表示计费调用的 `tool`。
- **用量分桶**：`stop` 事件 `usage_metadata` 中的四个 `ModalityCounts`：`cached_tokens`、`prompt_tokens`、`thoughts_tokens` 与 `response_tokens`（[MMSP-RFC-0003](MMSP-RFC-0003-message-requests.zh.md#5-流怎样结束) §5）。
- **价格套**：注册表某一行 `pricing` 中的三个 `ModalityPrices`：`cached_tokens`、`prompt_tokens` 与 `response_tokens`。
- **单价**：`pricing.<价格套>.<模态>`，token 模态为每百万计数的价格，`tool` 为每次调用的价格，币种为调用 `list_supported_models` / `listSupportedModels` 时所要求的币种。
- **模态明细**：上游用量中按模态拆分某个分桶的部分，如 Interactions 的 `input_tokens_by_modality`、`cached_tokens_by_modality` 与 `output_tokens_by_modality`，generateContent 的 `prompt_tokens_details`、`cache_tokens_details` 与 `candidates_tokens_details`，以及 OpenAI 风格的 `input_tokens_details`、`output_tokens_details`、`prompt_tokens_details` 与 `completion_tokens_details` 中的 `text_tokens`、`image_tokens` 与 `audio_tokens`。
- **计费数量**：平台对一次请求收费的单位：token、图像张数、UTF-8 字节、字符、秒或调用次数。
- **计费调用**：平台按次计费的一次请求，或请求中的一次服务端工具调用。

## 3. 按模态计量

```ts
export type Modality = "text" | "image" | "video" | "audio" | "tool";
export interface ModalityCounts { text: number; image: number; video: number; audio: number; tool: number }
export interface UsageMetadata {
  cached_tokens: ModalityCounts | null;   // input served from cache
  prompt_tokens: ModalityCounts | null;   // input not served from cache
  thoughts_tokens: ModalityCounts | null; // thinking
  response_tokens: ModalityCounts | null; // the answer, every modality, plus billed calls
}
```

- **每个分桶同一形状**：`UsageMetadata`（`src_py/mmsp/types.py`、`src_ts/src/types.ts`）必须包含上述四个分桶，每个分桶为一个 `ModalityCounts` 或 `None` / `null`，Python（`ModalityCounts` 为 `TypedDict`）与 TypeScript 字段名相同。
- **五个键始终存在**：`ModalityCounts` 必须以整数带齐五个键，未计入该模态时为 `0`。
- **只在未报告且不计费时为空**：分桶只有在端点对其毫无报告、且它不承载任何计费数量（§6）时，才可以为 `None` / `null`。
- **只有总数时计入 `text`**：上游对某个分桶只报告总数时，客户端必须把整个总数计入 `text`；唯一的例外由客户端而非模型 id 决定：图像生成端点（`openai-image` 客户端及其插件）只输出图像，其未按模态拆分的输出总数必须计入 `response_tokens.image`。该端点的输入总数仍计入 `text`。
- **有明细时余数计入 `text`**：模态明细拆分了某个分桶时，客户端必须把列出的每种媒体模态计入其键，把余数（总数减去列出的媒体）计入 `text`。余数不为负：报告的总数小于其应含的媒体时（如 Interactions 的 `total_output_tokens` 不含与思考摘要一同流出的图像），必须把总数单独计为 `text`，与列出的媒体并存。
- **读取响应**：拆分必须依据上游为该响应报告的模态明细，不得依据模型 id。
- **`thoughts_tokens` 只含思考**：`thoughts_tokens` 必须只含思考 token。回答的文本必须计入 `response_tokens.text`，其图像、视频或音频 token 计入 `response_tokens.image`、`.video` 或 `.audio`。
- **`tool` 计计费调用次数**：`tool` 必须是计费调用的次数而非 token，且只能计入 `response_tokens.tool`；在其他三个分桶中为 `0`。它计入平台按次计费、且响应报告了的服务端工具调用（如 Anthropic 的 `server_tool_use.web_search_requests`、OpenAI 的网页搜索调用与 Gemini 的 grounding 查询），以及按请求计费的端点的请求（`deepseek-search` 与 `deepseek-fetch`，DeepSeek 计费的每次请求记 1）。按 token 计费的工具仍计 token（Jina 每次搜索固定的 10,000 个提示 token 计入 `prompt_tokens.text`）。
- **逐个分桶合并**：基类逐个分桶合并客户端的各 `stop` 事件（[MMSP-RFC-0003](MMSP-RFC-0003-message-requests.zh.md#42-基类做什么) §4.2）。
- **辅助函数**：两个包都必须从定义 `UsageMetadata` 的模块与包的根导出以下函数：

| TypeScript | Python | 返回 |
| --- | --- | --- |
| `emptyModalityCounts()` | `empty_modality_counts()` | 五个键都为 0 的 `ModalityCounts`。 |
| `textCounts(n)` | `text_counts(n)` | `text` = `n`，其余键为 `0`。 |
| `sumModalityCounts(c)` | `sum_modality_counts(c)` | `c` 的 `text + image + video + audio`，只计 token（不含 `tool`）；`None` / `null` 为 `0`。 |
| `addModalityCounts(a, b)` | `add_modality_counts(a, b)` | `a` 与 `b` 逐键相加之和。 |

## 4. 按模态计价

```ts
/** text/image/video/audio in currency per 1M tokens; tool in currency per call. */
export interface ModalityPrices { text?: number; image?: number; video?: number; audio?: number; tool?: number }
export interface ModelPricing {
  currency: Currency;
  prompt_tokens: ModalityPrices;   // required, at least one key
  response_tokens: ModalityPrices; // required, at least one key
  cached_tokens?: ModalityPrices;  // optional
}
```

- **三套价格**：`ModelPricing`（`src_py/mmsp/registry.py`、`src_ts/src/registry.ts`）必须包含 `currency`、两套必填价格 `prompt_tokens` 与 `response_tokens`（各至少一个键），以及可选的 `cached_tokens`；不得包含思考单价。`list_supported_models` / `listSupportedModels` 在 USD 与 CNY 下都必须在每一行返回它们，模态键保持存放时的样子。

| 价格套 | 为谁计价 | 该套未给某模态定价时 |
| --- | --- | --- |
| `cached_tokens` | `cached_tokens` | 取该套的 `text` 单价，再取该模态的输入单价：缓存 token 按输入计费。 |
| `prompt_tokens` | `prompt_tokens` | 取该套的 `text` 单价。 |
| `response_tokens` | `thoughts_tokens` 与 `response_tokens` | 取该套的 `text` 单价。 |

- **查价**：token 模态 `m` 的单价 `P(价格套, m)` 必须按如下方式读取：
  - `P(prompt_tokens, m)` = `prompt_tokens[m] ?? prompt_tokens.text`，`P(response_tokens, m)` 同理。
  - `P(cached_tokens, m)` = `cached_tokens?.[m] ?? cached_tokens?.text ?? P(prompt_tokens, m)`。
- **`tool` 不回退**：`P(response_tokens, tool)` 必须为 `response_tokens.tool`。每次调用的单价不得回退到每百万 token 的单价。
- **只有网页工具按次计价**：按次计费、输出 `Web` 的行必须存放 `response_tokens.tool`。对话或图像行不得为厂商在 token 之外另收的搜索费用（Google grounding、Anthropic 与 Perplexity 的网页搜索）存放它；其客户端仍对这些调用计数（§3），§5 按 0 为其计价。
- **每种模态都有价格**：行可输入的每种模态（`input_modalities`）必须在 `prompt_tokens` 中定价，可输出的每种模态（`output_modalities`）必须在 `response_tokens` 中定价，直接定价或经 `text` 回退均可；必须由注册表测试逐行检查。费用辅助函数把缺失的单价按 `0` 计，行中写明的 `0` 表示免费。
- **每一行都有价格**：注册表的每一行都必须带有 `pricing`；不得新增没有价格的行。价格套中没有 `text` 单价的行（图像或语音模型）必须写明其媒体单价。
- **Embedding**：embedding 行必须按 `prompt_tokens`（输入）计价，并必须存放 `response_tokens: { text: 0 }`。
- **免费端点**：不收费的端点上的行（ModelScope API-Inference、自托管的 vLLM 服务）必须在 `prompt_tokens` 与 `response_tokens` 中存放 `{ text: 0 }`，并必须在该行注释中写明。
- **示例**：

| 行 | 客户端 | `prompt_tokens` | `cached_tokens` | `response_tokens` |
| --- | --- | --- | --- | --- |
| `gemini-nano-banana-2.1` | `google-official` | `{ text: 1.50 }` | — | `{ text: 7.50, image: 30 }` |
| `google/gemini-nano-banana-2.1` | `openai-image`（OpenRouter） | 按其标价 | — | `{ text: 7.50, image: 30 }` |
| `gemini-omni-1.2-flash` | `google-official` | 按其标价 | — | `{ text: 9, video: 12 }` |
| `gpt-image-2.6-sunburst` | `openai-official` | `{ text: 5, image: 8 }` | `{ text: 1.25, image: 2 }` | `{ image: 30 }` |
| `seedream-5.0-lite` | `openai-image`（TokenDance） | `{ text: 0 }` | — | `{ image: 220 }`（每张 ¥0.22，§6） |
| `bytedance-seed/seedream-5-5` | `openai-image`（OpenRouter） | `{ text: 0, image: 8 }`（每张参考图 $0.008，§6） | — | `{ image: 20 }`（每张 $0.02） |
| `deepseek-search` | `deepseek-official` | `{ text: 0 }` | — | `{ tool: 0.005 }`（每 1,000 次请求 ¥5） |

## 5. 一轮调用的费用

一轮调用的费用（币种同单价；为 `None` / `null` 的分桶按全零计）为：

```text
cost = Σ over m in text, image, video, audio of
         ( cached.m × P(cached_tokens, m)
         + prompt.m × P(prompt_tokens, m)
         + (thoughts.m + response.m) × P(response_tokens, m) ) / 1,000,000
     + response.tool × P(response_tokens, tool)
```

- **调用次数不除以百万**：`response.tool` 是按次计价的调用次数，不得除以一百万。
- **同一个辅助函数**：两个包都必须从包的根、在 `ModelPricing` 旁导出该公式：TypeScript 为 `computeCost(usage, pricing): number`，Python 为 `compute_cost(usage, pricing) -> float`。
- **处处同一公式**：本仓库内的每个使用方都必须如此计算费用（调用该辅助函数，或与之完全一致地实现），除 §4 的查价外，不得按另一模态或分桶的单价计价：状态探测（`.github/status/probe.py`）、`/models.json` 的 `pricing` 说明（`site/src/pages/models.json.ts`）、网站的接入套件、用量文档（`site/src/docs/usage.en.md` / `usage.zh.md`）与各 Skill（`skills/mmsp-python/`、`skills/mmsp-typescript/`、`.agents/skills/mmsp-dev/`）。

## 6. 计入每一项计费数量

- **计费的数量不为空**：客户端必须计入其所在行的平台计费的每一项数量，承载它的分桶不得为 `None` / `null`，唯有一项数量未计入（§9）：`google-official` 上 `gemini-embedding-2` 的输入。
- **每个键一个单位**：计数的单位必须与其单价的单位一致，使 §5 算出账单：`text`、`image`、`video` 与 `audio` 计 token，平台按其他单位计费时计下表推算的 token；`tool` 计调用次数。
- **推算的计数**：端点不报告某项计费数量的计数、或按 token 以外的单位计费时，客户端必须按下表的规则计数，计入其所度量的模态的键（[MMSP-RFC-0003](MMSP-RFC-0003-message-requests.zh.md#32-全部走流式) §3.2）：

| 计费方式 | 适用范围 | 计数 | 存放的单价 |
| --- | --- | --- | --- |
| **按张** | TokenDance 上的 `openai-image`（其 `openai:image-generations` 协议上的每个模型），以及 OpenRouter 的 `bytedance-seed/seedream-*` | `response_tokens.image` = 每生成一张图像记 1,000，无论网关报告多少 token；端点不对输入计费时 `prompt_tokens` 全为 `0`。 | `response_tokens.image` 存单张价格 × 1,000（¥0.1 → 每百万 ¥100，¥0.25 → ¥250，¥0.22 → ¥220，$0.02 → $20）。 |
| **按张计费的参考图** | 端点对每张参考图按张计费的 `openai-image`（OpenRouter 的 `bytedance-seed/seedream-5-5`） | `prompt_tokens.image` = 客户端发送的每张参考图记 1,000，因端点不报告按张的用量。 | `prompt_tokens.image` 存每张参考图的价格 × 1,000（$0.008 → 每百万 $8）。 |
| **Gemini TTS 的音频 token** | `openai-speech` 经其 `gemini` 插件（`gemini-.*tts`） | `response_tokens.audio` = 对每次请求记 ⌈音频秒数 × 25⌉，再按消息求和，即 Google 公布的每秒 25 个音频 token（`llmsdk_docs/gemini4/docs/pricing.md`），秒数由 PCM 字节长度与其 MIME 类型的 `rate`、`channels` 算出（16 位采样）；`prompt_tokens.text` 仍为输入的 UTF-8 字节数。 | `response_tokens.audio` 存每 token 的音频输出单价；`prompt_tokens.text` 存每 token 的文本输入单价。 |
| **UTF-8 字节** | `openai-speech` | `prompt_tokens.text` = 输入的 UTF-8 字节数。 | `prompt_tokens.text` 存每百万字节的价格。 |
| **计费字符** | `deepseek-speech` | `prompt_tokens.text` = DeepSeek 计费的字符数（汉字记 2，其他记 1）。 | `prompt_tokens.text` 存每百万字符的价格。 |
| **秒数** | `openai-transcription`、`deepseek-transcription` | `prompt_tokens.audio` = 音频秒数，向上取整到整秒。 | `prompt_tokens.audio` 存每百万秒的价格。 |
| **视频秒数** | `dashscope-video`（TokenDance 的 `happywan`、`happywan-prime`、`wan3.0-video`、`wan3.0-video-prime`、`happyhorse-1.1-t2v`、`happyhorse-1.1-r2v`） | `response_tokens.video` = 输出视频每秒记 1,000（取 `usage.output_video_duration`）；发送的文本、图片和音频不计费，`prompt_tokens` 全为 `0`。 | `response_tokens.video` 存默认分辨率（DashScope 的 1080P）下一秒的价格 × 1,000（`happywan` 为 ¥0.828 → 每百万 ¥828）；其他分辨率的费率（720P ¥0.414、480P ¥0.207）写在该行的注释中，因为一行只存一个档位。 |
| **按次** | `deepseek-webtool`；按次计费的服务端工具（§3） | `response_tokens.tool` = 平台计费的每次调用记 1，不计费的调用记 `0`。 | 网页工具在 `response_tokens.tool` 存一次调用的价格；对话或图像行的搜索不存价格（§4）。 |

## 7. 模型索引

- **三列文本单价**：模型索引（`/models/`，`site/src/components/ModelCatalog.astro`）必须按缓存 / 输入 / 输出（Cached / Input / Output）的顺序列出三列价格，依次为 `cached_tokens`、`prompt_tokens` 与 `response_tokens` 这三套价格的 `text` 单价。
- **没有文本单价时标注模态**：某套价格没有 `text` 单价的行，必须在该列按图像、视频、音频、tool 的顺序显示第一个有定价的模态的单价，并标注模态（「图 $30」/ "img $30"）。提示框或该行的详情必须列出该行每个模态的单价。
- **`/models.json`**：必须在每一行带有全部三套价格，模态键保持存放时的样子，其 `pricing` 说明必须写明 §5 的公式。

## 8. 兼容性

- **破坏性变更**：此变更破坏 `UsageMetadata` 与 `ModelPricing` 的每个使用方，因此随 MMSP 0.6.0 发布。
- **API 不提供兼容层**：MMSP 不得写出 0.5 的标量形状，除下述两处读取侧例外外也不得读取它：使用方在原先读取计数处改读 `sumModalityCounts(bucket)` / `sum_modality_counts(bucket)`，在原先读取单价处改读 `pricing.<价格套>.text`，计算费用时调用 `computeCost` / `compute_cost`。
- **旧 trace 文件**：tracer 的文件查看器（playground 也在 `/tracer` 提供它）必须能读取 MMSP 0.5.x 及更早版本写入、用量分桶为数字的 trace 文件，把每个数字 `n` 读作 `textCounts(n)`。磁盘上的文件不做改写，该例外在 1.0 时移除（`integration/legacyUsage.ts`、`legacy_usage.py`）。
- **线路上的 0.5 对端**：`decodeWire` / `decode_wire` 必须读取分桶为数字的 `usage_metadata`，包括 `mmsp` 客户端从 MMSP 服务端读到的事件与 MMSP 服务端从客户端读到的消息，把每个数字 `n` 读作 `textCounts(n)`；null 分桶保持 null，`ModalityCounts` 原样通过。`mmsp` 客户端必须以同样方式读取服务端所报告错误的 `usage_metadata`（保存在 `UpstreamError.error` 中）。0.5 线路上的其他内容一概不转换；该例外与上一条一起在 1.0 时移除，使用同一组函数。

## 9. Drawbacks

- **按张计数不是 token**：按张计费的响应无论尺寸都记 1,000，由它算出的 token 吞吐（状态探测的每秒 token 数）衡量的是图像张数，而非网关的 token。一个单张价格也代表了所有尺寸档位：`bytedance-seed/seedream-5-5` 存其 $0.02 的输出单价，而非更高的 $0.035 档。
- **语音是估算的**：`openai-speech` 上 Gemini TTS 的计数由音频时长算出，而非读自账单；其输入按 UTF-8 字节计数、按 token 计价，算出的输入费用高于账单。
- **只有总数时全算文本**：上游报告某个分桶却不给模态明细时，其中的媒体 token 按 `text` 计数与计价；在为该模态另行定价的行上，算出的费用与账单不符。OpenRouter 把 GPT Image（`openai/gpt-image-2.6-sunburst`）的提示作为一个总数报告，其参考图因而按 $5 的文本单价而非 $8 计价，发送参考图时算出的费用低于账单。
- **一项数量未计入**：`google-official` 上的 `gemini-embedding-2` 不报告 `prompt_tokens`，算出的费用因而为 0：端点报告 `usageMetadata.promptTokenCount`，而 Google 的 SDK 从 3.1.0 起才传出它，Vertex AI 上的 `google-genai` 会计入。
- **一个数字要多调用一次**：想把分桶读成一个数字的使用方都要调用 `sumModalityCounts`，它不含 `tool`，因此 token 总数从不包含调用次数。
- **有搜索时费用低于账单**：对话或图像模型的搜索调用只计数、不计价，因此进行了搜索的一轮调用，算出的费用比账单少厂商的搜索费用。
- **跨版本只转换一个方向**：0.6 的读取方会转换 0.5 对端发送的用量（§8），但 0.5 的 `mmsp` 客户端读取 0.6 的 MMSP 服务端时，会在期望数字的位置收到 `ModalityCounts` 对象，任何 0.6 版本都无法改变这一点：中继只能在其客户端升级之后再升级到 0.6。

## 10. Rationale and Alternatives

- **每个分桶都按模态拆分，而非 2026-11-28 的方案**：该方案用 `thoughts_tokens` 的单价为媒体响应的文本计价，把媒体单独留在 `response_tokens`。恰恰在这些响应上，`thoughts_tokens` 不再表示思考，`response_tokens` 不再表示回答；`gemini-nano-banana-2.1` 只返回文本的回答，其文本仍在 `response_tokens` 中，按每百万 $30 而非 $7.50 计费；输入仍只有一个单价，`gpt-image-2.6-sunburst` 的参考图按 $5 而非 $8 计算；计费调用也没有计数。每个分桶都用一个 `ModalityCounts`，以同一形状解决这四点，负责人于 2026-12-09 选定此方案。
- **三套价格，而非四套**：思考属于输出，按模态为输出定价的厂商都按文本输出单价为思考计价（`gemini-nano-banana-2.1` 为 $7.50），因此 `P(response_tokens, text)` 即为思考的单价，单设一套思考价格只是重复；2026-11-20 的规则按模态继续成立。
- **单价与计数同键**：`ModalityPrices` 的键与 `ModalityCounts` 相同，每套价格与其计价的分桶同名，因此费用是逐键相乘，新增一种模态只需在两边各加一个键。
- **回退到 `text`，而非要求每种模态都定价**：多数行对所有输入模态按同一单价计费，因此价格套只列 `text` 与例外；一行仍只占一行，注册表测试保证没有模态漏定价。缓存命中回退到其模态的输入单价，因为平台未列缓存单价时实际就是这样计费。
- **余数计入 `text`，而非依赖上报的文本计数**：模态明细往往只列媒体，文本就是总数剩下的部分；只读取列出的模态会把它丢掉。
- **`tool` 计调用次数，而非每次请求 1,000 个 token**：[#336](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/336) 的按次规则把请求计入 `prompt_tokens`，与真实的输入 token 相加。如今调用有了自己的键，单价按厂商所列的每次价格存放，每 token 的单价无法代替它，因此 `tool` 不回退到 `text`。
- **有意保留图像、语音与秒数的推算 token**：按张、按秒、按字节与按字符计费仍计推算的 token，使每个模态键在所有模型上只有一种单位：按 token 计费的 `gemini-nano-banana-2.1` 与按张计费的 Seedream，其 `response_tokens.image` 都是按每百万计价的 token，可以相加。为图像或秒数另设单位，就需要再加一个键，或在每一行加一个单位标记，每个使用方求和前都得先读它。
- **每张记 1,000，而非采用网关的 token**：网关的 token 随图像尺寸增长，按张计费的账单却不变。每张记 1,000 使每百万的价格读作 1,000 张图像的价格；输入侧沿用同一规则，按张计费的参考图每张记 1,000 个 `prompt_tokens.image`。
- **逐个响应拆分，而非按模型拆分**：按模型触发要求每个客户端的用量代码都有一份媒体模型列表，并读取模型 id（[MMSP-RFC-0003](MMSP-RFC-0003-message-requests.zh.md#61-明确匹配) §6.1），列表漏掉的模型就会算错。模态明细随响应到达，只要上游报告它，拆分就对每个模型都有效，新模型也不例外。
- **估算 Gemini TTS，而非省略其价格**：省略价格会留下一行无法计价的计费模型，这是 §4 所禁止的。Google 用同一换算率表述其 TTS 价格（每秒 25 个 token 使每百万 $9 等于每 10 秒音频 $0.00225）。
- **模型索引显示文本单价**：负责人选定在页面上显示每套价格的文本单价，它是每个对话模型行都有、也最便于跨行比较的单价；没有文本单价的行显示带模态标注的媒体单价，`/models.json` 带有全部单价。
- **搜索只计数、不计价**：负责人不需要对话模型的搜索价格（2026-12-14）。存放时，它是同一个厂商的工具价格，在每个未公布价格的网关上重复出现，还使每个 Gemini 与 Claude 行的输出成为含多个价格的价格集合。计数仍保留，因为每个计费数量都要计数（§6），需要这项费用的使用方可以自行计价。
- **破坏性发布，而非两种形状并存**：同时读取标量与模态两种形状，会让每个使用方的代码路径在两者并存期间加倍；负责人选定发布 0.6.0，API 不提供兼容层；旧的 trace 文件与线路上的 0.5 对端是例外：trace 文件存放在磁盘上，无法随版本升级改写，而 Penguin Go 这样的中继按自己的节奏升级。
- **在线路处转换，而非在每个使用方中转换**：否则 `mmsp` 客户端的每个使用方（包括状态探测与 PenguinHarness）都要重复一段从数字到文本的分支；在解码线路的地方统一读取旧形状，可让其后的一切都遵守 `ModalityCounts` 约定。
