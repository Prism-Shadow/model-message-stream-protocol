# MMSP-RFC-0012 Usage and Prices by Modality

- Feature Name: `thinking_price`
- Start Date: 2026-11-20
- RFC PR: [#359](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/359)
- Updated by: [#365](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/365), [#390](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/390), [#392](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/392)
- Implementation PR: [#360](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/360), [#366](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/366), [#367](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/367), [#369](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/369), [#381](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/381), [#389](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/389), [#391](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/391)
- Kind: change

[中文版](MMSP-RFC-0012-thinking-priced-as-output.zh.md)

## Abstract

Every usage bucket of **`UsageMetadata`** is a **`ModalityCounts`** split by modality (`text`, `image`, `video`, `audio`, and `tool` for billed calls), and **`ModelPricing`** holds **three `ModalityPrices` sets** keyed like the buckets (`cached_tokens`, `prompt_tokens`, `response_tokens`, the last pricing thinking too), so a turn costs **each modality count times its price**. Every quantity a platform bills is counted, **by a documented rule** where the endpoint reports none.

## 1. Introduction

- **Two output prices on one answer**: Google lists `gemini-nano-banana-2.1` at $1.50 input, $7.50 text output and thinking, and $30 image output (read 2026-11-19), and `gemini-omni-1.2-flash` at $9 text output against $12 video output (read 2026-11-06); OpenRouter quotes `google/gemini-nano-banana-2.1` at $7.50 `completion` and $30 `image_output` (read 2026-11-19). One output price bills the thinking and the text of those answers at the image or video rate.
- **Owner decision, 2026-11-28, on modalities**: The text and the thinking share one price, so they share one bucket, and the media output takes the other ("对于输出价格不同模态不一样的模型，把推理和输出的文本都可以归并到推理 token，图片或者视频单列输出 token。MMSP 先读取上游的模态明细，再把同价的正文文本和推理合到 thoughts_tokens，把图片或视频单独放进 response_tokens。这样就可以表示模态的价格了。"). Replaced on 2026-12-09.
- **Rows without a price**: At dev [fe517a8](https://github.com/Prism-Shadow/model-message-stream-protocol/commit/fe517a8) (2026-11-28), fourteen rows had no `pricing`: Google's `gemini-3.1-flash-lite-image`, `gemini-3.1-flash-image`, `gemini-3.8-flash-tts`, `gemini-3.8-flash-lite-tts` and `gemini-embedding-2`; OpenRouter's `google/gemini-3.8-flash-tts` and `google/gemini-3.8-flash-lite-tts`, billed by audio output tokens that `/audio/speech` does not report; SiliconFlow's `Qwen/Qwen3-Embedding-8B`; Vertex AI's `gemini-3.1-flash-image` and `gemini-3.8-flash-tts`; TokenDance's `minimax-m3`; and ModelScope's `deepseek-ai/DeepSeek-V4.1-Flash`, `Qwen/Qwen3.8-27B` and `Qwen/Qwen3.8-Flash-Next`. A consumer could not price a turn of any of them.
- **Owner decision, 2026-11-28, on prices**: No price is left out, embeddings are priced on input, and the Model Index shows four tiers ("而且 MMSP 的索引必须表示清楚模型价格，不能省略。比如 TTS、image、embedding 也要有价格，embedding 的放 input 里面。"; "模型索引的价格列也应该写缓存、输入、推理、输出四档价格。"; "MMSP 的义务目前也包括必须让下游知道模型的token量,以及快速获取费用,所以费用不能空."). The four tiers were replaced on 2026-12-09.
- **Per-image prices stored per token**: TokenDance bills its image models per image (`qwen-image-2.1-turbo` ¥0.1 and `qwen-image-2.1-pro` ¥0.25, read 2026-11-28; `seedream-5.0-lite` ¥0.22, read 2026-11-04), and so does OpenRouter for `bytedance-seed/seedream-5-5` ($0.02, read 2026-11-16) and `bytedance-seed/seedream-5-0-flash` ($0.018, read 2026-11-04). The registry stored each per-image price over the tokens of one size (16,384 for TokenDance's 2048x2048, about 4,096 for OpenRouter's 1K), so a larger image computed at several times its flat price. OpenRouter also bills each reference image sent to `bytedance-seed/seedream-5-5` at $0.008 (its endpoints API, read 2026-11-28), which usage did not count.
- **Input priced by modality**: OpenAI lists `gpt-image-2.6-sunburst` at $5 text input, $8 image input, $1.25 and $2 cached, and $30 image output per million tokens (`llmsdk_docs/openai_images/`). One input price bills its reference images at the text rate.
- **Billed by the call**: Anthropic bills web search at $10 per 1,000 searches (`llmsdk_docs/claude5_5/docs/pricing.md`), OpenRouter bills the web search of `perplexity/sonar` on top of its tokens at $5 per 1,000 requests, and DeepSeek bills Search and Fetch at ¥5 per 1,000 successful requests. Usage had no count for a call: DeepSeek's requests were counted as 1,000 prompt tokens each ([#336](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/336)), and the other calls not at all.
- **A 0.5 server on the wire**: Penguin Go's MMSP server (`https://go.penguin.ooo/api/v1`) still sent the numeric buckets of 0.5 on 2026-12-15 (`"usage_metadata": {"cached_tokens": 0, "prompt_tokens": 12, "thoughts_tokens": 0, "response_tokens": 1}`), and the `mmsp` client of 0.6.0 passed them on. The first status run on 0.6.0 (2026-12-14) stopped on them with `TypeError: 'int' object is not subscriptable` and published nothing ([#391](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/391)). A relay upgrades on its own schedule, so its clients cannot choose the version they read.

| Date / PR | Change & Reason |
| --- | --- |
| 2026-11-20 ([#359](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/359), implemented by [#360](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/360)) | **Thinking priced as output**: The owner decided that a model has no thinking price of its own, as PenguinHarness's accounting counts thinking as output. `ModelPricing` dropped `thoughts_tokens`, and a turn's thinking was billed at `response_tokens`, also on the two rows whose vendor lists it lower (`gemini-omni-1.2-flash`, [#318](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/318); `gemini-nano-banana-2.1`, [#349](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/349)). |
| 2026-11-28 ([#365](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/365)) | **Output priced by modality**: The owner's decisions above reversed the rule of 2026-11-20. `thoughts_tokens` is a price again, required on every row, and on a response split by modality it covers the text too. The earlier rule had not been released: 0.5.12 still carried the key. Rewrote every section and renamed this RFC, which was titled Thinking Priced as Output. |
| 2026-12-09 ([#365](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/365)) | **Usage and prices by modality**: The owner replaced the scheme of 2026-11-28 before it was released ("现在我觉得不可避免我们要引入模态 token 和模态价格了。token usage 现在重构一下：cached tokens、prompt tokens、thoughts tokens、responses tokens 都要用同一种数据结构表示，都要有模态结构在里面，比如 text、image、video、audio、tool，tool 表示按次计算的价格。价格还是按照三套计算：输入、输出、缓存，但是模型索引外面显示的是文本的价格，实际存档时候也要用类似的模态结构来存，和 token 的模态结构一一对应。"; on the open points, "都按照你推荐的方案做吧"). Every usage bucket became a `ModalityCounts`, `thoughts_tokens` holds thinking alone, `tool` counts billed calls, and `ModelPricing` holds three `ModalityPrices` sets with no thinking price; the Model Index shows the text price of each set. A reference image billed per image is counted as 1,000 `prompt_tokens.image` (a call the owner delegated to the coordinator the same day). 0.5.13 had shipped the rule of 2026-11-20, three scalar prices, so the four-price key needs no compatibility. Rewrote every section and renamed this RFC, which was titled Output Priced by Modality. |
| 2026-12-14 ([#390](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/390)) | **Search counted but not priced**: The owner decided that the search a vendor bills on top of a chat model's tokens need not be stored ("输出不需要存入谷歌那种带搜索的价格,没有保存的必要,现在用不到它"). 0.6.0 stored it on 59 chat and image rows: Google's grounding at $0.014 a query on the Gemini rows, Anthropic's web search at $0.01 on the Claude rows, the same price on the gateway rows that publish none, and Perplexity's search at $0.005 a request. A per-call price is now a web tool's alone; the client still counts the search calls. |
| 2026-12-14 ([#392](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/392), implemented by [#391](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/391)) | **The wire as a second read-side exception**: §8 had left usage unconverted across versions (§9). A reader of 0.6 now reads the numeric buckets a peer of 0.5 sends, in events, request messages and error objects, as text tokens until 1.0, as it reads old trace files; the other direction stays unconverted. |

## 2. Conventions and Terminology

The key words MUST, MUST NOT, SHOULD, SHOULD NOT and MAY in this document are to be interpreted as described in BCP 14 ([RFC 2119](https://www.rfc-editor.org/rfc/rfc2119), [RFC 8174](https://www.rfc-editor.org/rfc/rfc8174)) when, and only when, they appear in all capitals.

- **Modality**: One of `text`, `image`, `video` and `audio`, the token modalities, and `tool`, billed calls.
- **Usage bucket**: One of the four `ModalityCounts` of a `stop` event's `usage_metadata`: `cached_tokens`, `prompt_tokens`, `thoughts_tokens` and `response_tokens` ([MMSP-RFC-0003](MMSP-RFC-0003-message-requests.md#5-how-a-stream-ends) §5).
- **Price set**: One of the three `ModalityPrices` of a registry row's `pricing`: `cached_tokens`, `prompt_tokens` and `response_tokens`.
- **Price**: `pricing.<set>.<modality>`, per million counts for a token modality and per call for `tool`, in the currency `list_supported_models` / `listSupportedModels` was asked for.
- **Modality details**: The part of an upstream's usage that splits a bucket by modality, such as Interactions' `input_tokens_by_modality`, `cached_tokens_by_modality` and `output_tokens_by_modality`, generateContent's `prompt_tokens_details`, `cache_tokens_details` and `candidates_tokens_details`, and the `text_tokens`, `image_tokens` and `audio_tokens` of OpenAI-style `input_tokens_details`, `output_tokens_details`, `prompt_tokens_details` and `completion_tokens_details`.
- **Billed quantity**: A unit a platform charges for on a request: tokens, images, UTF-8 bytes, characters, seconds or calls.
- **Billed call**: A request, or a server-side tool call within one, that the platform bills by the call.

## 3. Usage by Modality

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

- **One shape for every bucket**: `UsageMetadata` (`src_py/mmsp/types.py`, `src_ts/src/types.ts`) MUST hold the four buckets above, each a `ModalityCounts` or `None` / `null`, with the same field names in Python (`ModalityCounts` a `TypedDict`) and TypeScript.
- **Five keys always present**: A `ModalityCounts` MUST carry all five keys as integers, `0` where nothing of that modality was counted.
- **Null only when unreported and unbilled**: A bucket MUST be `None` / `null` only when the endpoint reports nothing for it and it holds no billed quantity (§6).
- **A total goes to `text`**: Where the upstream reports only a total for a bucket, the client MUST count the whole total in `text`, with one exception decided by the client, not the model id: on an image-generation endpoint (the `openai-image` client and its plugins), which outputs only images, an output total that names no modality split MUST be counted in `response_tokens.image`. Input totals there still go to `text`.
- **A breakdown, the remainder to `text`**: Where the modality details split a bucket, the client MUST count each listed media modality in its key and the remainder, the total less the listed media, in `text`. A remainder is never negative: where a reported total is smaller than the media it should contain, as Interactions leaves an image streamed with thought summaries out of `total_output_tokens`, the total MUST be counted as `text` alone, beside the listed media.
- **Read from the response**: The split MUST come from the modality details the upstream reports for that response, never from the model id.
- **Thinking alone in `thoughts_tokens`**: `thoughts_tokens` MUST hold the thinking tokens alone. The text of the answer MUST go in `response_tokens.text`, and its image, video or audio tokens in `response_tokens.image`, `.video` or `.audio`.
- **`tool` counts billed calls**: `tool` MUST hold a number of billed calls, not tokens, and MUST be counted only in `response_tokens.tool`; it is `0` in the other three buckets. It counts the server-side tool calls a platform bills by the call where the response reports them (such as Anthropic's `server_tool_use.web_search_requests`, OpenAI's web search calls and Gemini's grounding queries) and the requests of an endpoint billed by the request (`deepseek-search` and `deepseek-fetch`, one per request DeepSeek bills). A tool billed by tokens keeps its tokens (Jina's flat 10,000 prompt tokens per search in `prompt_tokens.text`).
- **Merged bucket by bucket**: The base class merges the `stop` events of a client bucket by bucket ([MMSP-RFC-0003](MMSP-RFC-0003-message-requests.md#42-what-the-base-class-does) §4.2).
- **Helpers**: Both packages MUST export these from the module that defines `UsageMetadata` and from the package root:

| TypeScript | Python | Returns |
| --- | --- | --- |
| `emptyModalityCounts()` | `empty_modality_counts()` | A `ModalityCounts` of five zeros. |
| `textCounts(n)` | `text_counts(n)` | `text` = `n`, the other keys `0`. |
| `sumModalityCounts(c)` | `sum_modality_counts(c)` | `text + image + video + audio` of `c`, the tokens alone (`tool` excluded); `0` for `None` / `null`. |
| `addModalityCounts(a, b)` | `add_modality_counts(a, b)` | The key-by-key sum of `a` and `b`. |

## 4. Prices by Modality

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

- **Three sets**: `ModelPricing` (`src_py/mmsp/registry.py`, `src_ts/src/registry.ts`) MUST hold `currency`, the required sets `prompt_tokens` and `response_tokens`, each with at least one key, and the optional set `cached_tokens`; it MUST NOT hold a thinking price. `list_supported_models` / `listSupportedModels` MUST return them on every row, in USD and in CNY, with the modality keys as stored.

| Set | Prices | Where the set has no price for a modality |
| --- | --- | --- |
| `cached_tokens` | `cached_tokens` | The set's `text` price, else the input price of that modality: a cached token is billed as input. |
| `prompt_tokens` | `prompt_tokens` | The set's `text` price. |
| `response_tokens` | `thoughts_tokens` and `response_tokens` | The set's `text` price. |

- **Lookup**: The price `P(set, m)` of a token modality `m` MUST be read as:
  - `P(prompt_tokens, m)` = `prompt_tokens[m] ?? prompt_tokens.text`, and `P(response_tokens, m)` likewise.
  - `P(cached_tokens, m)` = `cached_tokens?.[m] ?? cached_tokens?.text ?? P(prompt_tokens, m)`.
- **`tool` has no fallback**: `P(response_tokens, tool)` MUST be `response_tokens.tool`. A price per call MUST NOT fall back to a price per million tokens.
- **Only a web tool prices a call**: A row billed by the call, one that outputs `Web`, MUST store `response_tokens.tool`. A chat or image row MUST NOT store it for the search its vendor bills on top of its tokens (Google's grounding, Anthropic's and Perplexity's web search); its client still counts those calls (§3), and §5 prices them at 0.
- **Every modality priced**: Each modality a row can take in (`input_modalities`) MUST be priced in `prompt_tokens`, and each it can give out (`output_modalities`), in `response_tokens`, directly or through `text`; a registry test MUST check every row. A missing price reads as `0` in the cost helper, and a `0` written in a row means free.
- **Every row priced**: Every registry row MUST carry `pricing`; a row without a price MUST NOT be added. A row whose sets have no `text` price (an image or speech model) MUST state its media price.
- **Embeddings**: An embedding row MUST be priced on `prompt_tokens`, the input, and MUST store `response_tokens: { text: 0 }`.
- **Free endpoints**: A row on an endpoint that bills nothing (ModelScope API-Inference, a self-hosted vLLM server) MUST store `{ text: 0 }` in `prompt_tokens` and `response_tokens`, and its comment MUST say so.
- **Examples**:

| Row | Client | `prompt_tokens` | `cached_tokens` | `response_tokens` |
| --- | --- | --- | --- | --- |
| `gemini-nano-banana-2.1` | `google-official` | `{ text: 1.50 }` | — | `{ text: 7.50, image: 30 }` |
| `google/gemini-nano-banana-2.1` | `openai-image` (OpenRouter) | as listed | — | `{ text: 7.50, image: 30 }` |
| `gemini-omni-1.2-flash` | `google-official` | as listed | — | `{ text: 9, video: 12 }` |
| `gpt-image-2.6-sunburst` | `openai-official` | `{ text: 5, image: 8 }` | `{ text: 1.25, image: 2 }` | `{ image: 30 }` |
| `seedream-5.0-lite` | `openai-image` (TokenDance) | `{ text: 0 }` | — | `{ image: 220 }` (¥0.22 per image, §6) |
| `bytedance-seed/seedream-5-5` | `openai-image` (OpenRouter) | `{ text: 0, image: 8 }` ($0.008 per reference image, §6) | — | `{ image: 20 }` ($0.02 per image) |
| `deepseek-search` | `deepseek-official` | `{ text: 0 }` | — | `{ tool: 0.005 }` (¥5 per 1,000 requests) |

## 5. The Cost of a Turn

A turn's cost, in the currency of the prices, a `None` / `null` bucket reading as all zeros, is:

```text
cost = Σ over m in text, image, video, audio of
         ( cached.m × P(cached_tokens, m)
         + prompt.m × P(prompt_tokens, m)
         + (thoughts.m + response.m) × P(response_tokens, m) ) / 1,000,000
     + response.tool × P(response_tokens, tool)
```

- **Calls are not divided**: `response.tool` is a number of calls priced per call, so it MUST NOT be divided by a million.
- **One helper**: Both packages MUST export the formula from the package root, beside `ModelPricing`: TypeScript `computeCost(usage, pricing): number`, Python `compute_cost(usage, pricing) -> float`.
- **One formula everywhere**: Every consumer in this repository MUST compute the cost so, by calling the helper or mirroring it exactly, and MUST NOT price one modality or bucket at another's price beyond the lookup of §4: the status probe (`.github/status/probe.py`), the `pricing` note of `/models.json` (`site/src/pages/models.json.ts`), the site's integration kit, the usage docs (`site/src/docs/usage.en.md` / `usage.zh.md`) and the skills (`skills/mmsp-python/`, `skills/mmsp-typescript/`, `.agents/skills/mmsp-dev/`).

## 6. Every Billed Quantity Counted

- **No null for a billed quantity**: A client MUST count every quantity its row's platform bills, and the bucket that holds it MUST NOT be `None` / `null`, except for one quantity that is not counted (§9): the input of `gemini-embedding-2` on `google-official`.
- **One unit per key**: A count MUST be in the unit its price is per, so that §5 gives the bill: tokens in `text`, `image`, `video` and `audio`, or the derived tokens of the table below where the platform bills another unit, and calls in `tool`.
- **Derived counts**: Where the endpoint reports no count of a billed quantity, or bills a unit other than tokens, the client MUST count it by a rule of the table below, in the key of the modality it measures ([MMSP-RFC-0003](MMSP-RFC-0003-message-requests.md#32-streaming-everything) §3.2):

| Billing | Where | Count | Price stored |
| --- | --- | --- | --- |
| **Per image** | `openai-image` on TokenDance (every model on its `openai:image-generations` protocol) and on OpenRouter's `bytedance-seed/seedream-*` | `response_tokens.image` = 1,000 per generated image, whatever tokens the gateway reports; `prompt_tokens` all `0` where the endpoint bills no input. | The per-image price × 1,000 in `response_tokens.image` (¥0.1 → ¥100, ¥0.25 → ¥250, ¥0.22 → ¥220, $0.02 → $20 per million). |
| **Per reference image** | `openai-image` where the endpoint bills each reference image by the image (OpenRouter's `bytedance-seed/seedream-5-5`) | `prompt_tokens.image` = 1,000 per reference image the client sent, as the endpoint reports no per-image usage. | The per-reference price × 1,000 in `prompt_tokens.image` ($0.008 → $8 per million). |
| **Audio tokens of Gemini TTS** | `openai-speech` through its `gemini` plugin (`gemini-.*tts`) | `response_tokens.audio` = ⌈audio seconds × 25⌉ for each request, summed over the messages, at Google's published 25 audio tokens per second (`llmsdk_docs/gemini4/docs/pricing.md`), the seconds computed from the PCM byte length and the `rate` and `channels` of its MIME type (16-bit samples); `prompt_tokens.text` stays the UTF-8 byte length of the input. | The audio output price per token in `response_tokens.audio`; the text input price per token in `prompt_tokens.text`. |
| **UTF-8 bytes** | `openai-speech` | `prompt_tokens.text` = the UTF-8 byte length of the input. | Per million bytes in `prompt_tokens.text`. |
| **Billed characters** | `deepseek-speech` | `prompt_tokens.text` = the characters DeepSeek bills (Han = 2, other = 1). | Per million characters in `prompt_tokens.text`. |
| **Seconds** | `openai-transcription`, `deepseek-transcription` | `prompt_tokens.audio` = the audio seconds, rounded up to a whole second. | Per million seconds in `prompt_tokens.audio`. |
| **Seconds of video** | `dashscope-video` (TokenDance's `happywan`, `happywan-prime`, `wan3.0-video`, `wan3.0-video-prime`, `happyhorse-1.1-t2v`, `happyhorse-1.1-r2v`) | `response_tokens.video` = 1,000 per second of output video (`usage.output_video_duration`); `prompt_tokens` all `0`, as the text, images and audio sent are not billed. | The price of one second at the default resolution (DashScope's 1080P) × 1,000 in `response_tokens.video` (¥0.828 → ¥828 per million on `happywan`); the other resolutions' rates (720P ¥0.414, 480P ¥0.207) in the row's comment, as a row stores one tier. |
| **Per call** | `deepseek-webtool`; server-side tools billed by the call (§3) | `response_tokens.tool` = 1 per call the platform bills, `0` per call it does not. | The price of one call in `response_tokens.tool` on a web tool; none for a chat or image row's search (§4). |

## 7. The Model Index

- **Three columns of text prices**: The Model Index (`/models/`, `site/src/components/ModelCatalog.astro`) MUST show three price columns in the order Cached / Input / Output (缓存 / 输入 / 输出), each the `text` price of the set `cached_tokens`, `prompt_tokens` and `response_tokens`.
- **No text price, a tagged price**: A row whose set has no `text` price MUST show in that column the price of its first priced modality in the order image, video, audio, tool, tagged with the modality ("img $30" / 「图 $30」). A tooltip or the row's detail MUST list every modality price of the row.
- **`/models.json`**: MUST carry all three sets on every row, with the modality keys as stored, and its `pricing` note MUST state the formula of §5.

## 8. Compatibility

- **Breaking**: The change breaks every consumer of `UsageMetadata` and `ModelPricing`, so it ships in MMSP 0.6.0.
- **No shim in the API**: MMSP MUST NOT write the scalar shapes of 0.5, and MUST NOT read them outside the two read-side exceptions below: a consumer reads `sumModalityCounts(bucket)` / `sum_modality_counts(bucket)` where it read a count, `pricing.<set>.text` where it read a price, and `computeCost` / `compute_cost` for a cost.
- **Old trace files**: The tracer's file viewer, which the playground also serves at `/tracer`, MUST read a trace file written by MMSP 0.5.x or earlier, whose usage buckets are numbers, by reading each number `n` as `textCounts(n)`. Nothing is rewritten on disk, and the exception is removed at 1.0 (`integration/legacyUsage.ts`, `legacy_usage.py`).
- **A peer of 0.5 on the wire**: `decodeWire` / `decode_wire` MUST read a `usage_metadata` whose buckets are numbers, on an event an `mmsp` client reads from an MMSP server and on a message an MMSP server reads from a client, by reading each number `n` as `textCounts(n)`; a null bucket stays null and a `ModalityCounts` passes through. The `mmsp` client MUST read the `usage_metadata` of an error a server reports, kept in `UpstreamError.error`, the same way. Nothing else of the 0.5 wire is converted, and the exception is removed at 1.0 with the one above, through the same helpers.

## 9. Drawbacks

- **Per-image counts are not tokens**: A per-image response counts 1,000 whatever its size, so token throughput computed from it (the status probe's tokens per second) measures images, not the gateway's tokens. One per-image price also stands for every size tier: `bytedance-seed/seedream-5-5` stores its $0.02 output price, not its higher $0.035 tier.
- **Estimated speech**: The Gemini TTS count on `openai-speech` is computed from the audio length, not read from a bill, and its input is counted in UTF-8 bytes but priced per token, so the input cost computed is above the bill.
- **A total is all text**: Where an upstream reports a bucket without modality details, its media tokens are counted and priced as `text`, so on a row that prices that modality apart the cost computed differs from the bill. OpenRouter reports the prompt of GPT Image (`openai/gpt-image-2.6-sunburst`) as one total, so its reference images are priced at the $5 text rate rather than $8, and the cost computed is below the bill when references are sent.
- **One quantity not counted**: `gemini-embedding-2` on `google-official` reports no `prompt_tokens`, so its cost computes as 0: the endpoint reports `usageMetadata.promptTokenCount`, which the Google SDKs pass on only from 3.1.0, and `google-genai` on Vertex AI counts it.
- **One number is a call away**: Every consumer that wants a bucket as one number calls `sumModalityCounts`, which leaves `tool` out, so a token total never includes calls.
- **Search below the bill**: A chat or image model's search calls are counted but not priced, so the cost computed for a turn that searched is below the bill by the vendor's search charge.
- **One direction across versions**: A reader of 0.6 converts the usage a peer of 0.5 sends (§8), but an `mmsp` client of 0.5 reading an MMSP server of 0.6 receives `ModalityCounts` objects where it expects numbers, and no release of 0.6 can change that: a relay moves to 0.6 only after its clients have.

## 10. Rationale and Alternatives

- **Modalities in every bucket rather than the scheme of 2026-11-28**: That scheme priced the text of a media response with the `thoughts_tokens` price and left its media alone in `response_tokens`. `thoughts_tokens` stopped meaning thinking and `response_tokens` the answer on exactly those responses; a `gemini-nano-banana-2.1` answer of text alone kept its text in `response_tokens` and was billed at $30 per million rather than $7.50; input kept one price, so the reference images of `gpt-image-2.6-sunburst` computed at $5 rather than $8; and a billed call had no count. One `ModalityCounts` in every bucket answers all four with one shape, and the owner chose it on 2026-12-09.
- **Three price sets rather than four**: Thinking is output, and the vendors that price the output by modality list thinking at the text output rate (`gemini-nano-banana-2.1`, $7.50), so `P(response_tokens, text)` prices it and a thinking set would repeat it; the rule of 2026-11-20 holds per modality.
- **Prices keyed like counts**: `ModalityPrices` has the keys of `ModalityCounts` and each set the name of the buckets it prices, so the cost is one product per key and a new modality is one new key on both sides.
- **A `text` fallback rather than every modality required**: Most rows bill every input modality at one rate, so a set lists `text` and the exceptions; a row stays one line, and the registry test keeps a modality from going unpriced. A cache hit falls back to the input price of its modality because that is what the platform bills where it lists no cache price.
- **The remainder to `text` rather than a reported text count**: Modality details often list the media alone, so the text is what is left of the total; reading only listed modalities would drop it.
- **`tool` in calls rather than 1,000 tokens per request**: The per-request rule of [#336](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/336) put requests in `prompt_tokens`, where they summed with real input tokens. A call now has its own key and a price per call as the vendor lists it, which a per-token price cannot stand in for, so `tool` has no `text` fallback.
- **Derived tokens kept on purpose for images, speech and seconds**: Per-image, per-second, per-byte and per-character billing still count derived tokens, so each modality key keeps one unit across models: the `response_tokens.image` of a token-billed `gemini-nano-banana-2.1` and of a per-image Seedream are both tokens priced per million, and add up. A unit of its own for images or seconds would need another key, or a unit flag on each row that every consumer must read before summing.
- **1,000 per image rather than the gateway's tokens**: The gateway's tokens grow with the image size while a per-image bill does not. Counting 1,000 per image makes a price per million read as the price of 1,000 images, and the same rule on the input side counts a reference image billed per image as 1,000 `prompt_tokens.image`.
- **Split per response rather than per model**: A per-model trigger needs a list of media models in every client's usage code, read from the model id ([MMSP-RFC-0003](MMSP-RFC-0003-message-requests.md#61-explicit-matching) §6.1), and it miscounts any model the list misses. The modality details come with the response, so the split works on every model whose upstream reports them, new ones included.
- **Estimate Gemini TTS rather than omit its price**: An omitted price leaves a billed row that no consumer can price, which §4 forbids. Google states its TTS prices with the same rate (25 tokens a second makes $9 per million $0.00225 per 10 s of audio).
- **Text prices on the Model Index**: The owner chose the text price of each set for the page, as the price every chat row has and the one that compares across rows; a row without one shows its media price with a tag, and `/models.json` carries every price.
- **Search counted, not priced**: The owner needs no price for a chat model's search (2026-12-14). Stored, it was one vendor's tool price repeated on every gateway that publishes none, and it made every Gemini and Claude row's output a set of several prices. The count stays, as every billed quantity is counted (§6), so a consumer that needs the charge can price it.
- **A breaking release rather than both shapes**: Reading both the scalar and the modality shape would double every consumer's path for as long as both lived; the owner chose 0.6.0 with no shim in the API. Old trace files and peers of 0.5 on the wire are the exceptions: a trace file is on disk and cannot be rewritten by a version bump, and a relay such as Penguin Go upgrades on its own schedule.
- **Converting at the wire rather than in each consumer**: Every consumer of the `mmsp` client, the status probe and PenguinHarness among them, would otherwise repeat one branch from a number to text; reading the old shape once where the wire is decoded keeps the `ModalityCounts` contract for everything behind it.
