# Prices by modality in three sets, and computeCost

- **Date:** 2026-12-09
- **Type:** feature
- **Scope:** `registry`, `tests`, `site`, `skills`, `.github`
- **PR:** [#367](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/367)
- **Breaking:** yes — `ModelPricing`'s `prompt_tokens`, `response_tokens` and `cached_tokens` became per-modality `ModalityPrices` objects instead of numbers, and `SupportedModel.pricing` became required

[中文版](2026-12-09-modality-prices.zh.md)

## What changed

- `ModelPricing` held `currency` and three price sets keyed like `usage_metadata`'s buckets, as [MMSP-RFC-0012](../../design/rfcs/MMSP-RFC-0012-thinking-priced-as-output.md) §4 ([#365](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/365)) specifies: `prompt_tokens` and `response_tokens`, required, and `cached_tokens`, optional. Each set was a `ModalityPrices` of optional `text`, `image`, `video` and `audio` prices per 1M tokens and a `tool` price per billed call. `response_tokens` priced both the `thoughts_tokens` and the `response_tokens` counts; there was no thinking price. `ModalityPrices` and `PriceSet` were exported from both package roots, and `SupportedModel.pricing` became required.
- `price_of(pricing, set, modality)` / `priceOf` resolved one price: a token modality a prompt or response set did not list cost the set's `text` price; a cache hit cost the cached set's price for the modality, else the cached `text` price, else the prompt price; `tool` never fell back. `compute_cost(usage, pricing)` / `computeCost` priced a turn: for `text`, `image`, `video` and `audio`, `cached × P(cached) + prompt × P(prompt) + (thoughts + response) × P(response)`, summed and divided by 1,000,000, plus `response_tokens.tool × P(response, tool)`; a null bucket and a missing price counted as 0. Both were exported from both package roots.
- The registry's `_usd` / `_cny` (`usd` / `cny`) helpers took the text input and output prices positionally, `None` / `null` where the platform listed none, and as extras the cached text price, the `image`, `video` and `audio` prices of each set, and the per-call `tool` price. `_cny` converted a per-call price at 9 decimals, a per-million price at 6.
- Every row was re-expressed: a single input, output and cache-hit price became the `text` price of its set, and the rows whose vendor listed modality prices stored them (table below). A test checked that every row priced each modality in its `input_modalities` through the prompt set and each in its `output_modalities` through the response set, `Embed` as text and `Web` as `tool`.
- The 14 rows without a price were priced, and 16 rows joined from the PenguinHarness catalog: TokenDance's `hy4-flash` and `deepseek-tts`, six OpenCode Go rows and eight Penguin Go rows (tables below). The registry went from 397 to 413 rows.
- The status probe recorded usage by bucket and modality and costed it with `compute_cost`.
- `/models.json` wrote the three sets of every row as stored, and its `pricing` note gave the lookup and the cost formula.
- The Model Index showed three sortable price columns, Cached / Input / Output (缓存 / 输入 / 输出), each the text price of its set, in USD or CNY. A set without a text price showed its image, video, audio or per-call price behind a modality tag (「图 30.00」/ "img 30.00"), and a set priced by modality listed every price in its tooltip, the kit dialog and the agent prompt. The rows' markup dropped the per-row price attributes and the per-cell labels and units: `/models/` went from 1,348,721 to 1,240,853 bytes (61,258 to 57,672 by `gzip -9`), `/zh/models/` from 1,362,943 to 1,255,422 (62,197 to 58,563), and `/models.json` from 130,774 to 147,608 (7,665 to 8,549).
- `llms.txt`, the client docs, the `mmsp-python` and `mmsp-typescript` API and model references and the `mmsp-dev` skill described the three sets, `price_of` and `compute_cost`.

## Registry metadata

Rows priced by modality, per 1M (a call per call):

| Model | Platform | Client | Prompt | Response | Cached |
| --- | --- | --- | --- | --- | --- |
| `gemini-nano-banana-3`, `gemini-nano-banana-2.1` | Gemini API, OpenRouter | `google-official`, `openai-image` | text $1.50 | text $7.50, image $30 | – |
| `gemini-nano-banana-2.1` | Penguin Go | `mmsp` | text $1.50 | text $7.50, image $30 | – |
| `gemini-3.1-flash-lite-image` | Gemini API | `google-official` | text $0.25 | text $1.50, image $30 | – |
| `gemini-3.1-flash-image` | Gemini API, Vertex AI | `google-official`, `google-genai` | text $0.50 | text $3, image $60 | text $0.05 on Vertex AI |
| `gemini-omni-1.2-flash` | Gemini API | `google-official` | text $1.50 | text $9, video $12 | – |
| `gemini-3.8-flash-tts` | Gemini API, Vertex AI, OpenRouter | `google-official`, `google-genai`, `openai-speech` | text $1 | audio $18 | – |
| `gemini-3.8-flash-lite-tts` | Gemini API, OpenRouter | `google-official`, `openai-speech` | text $1 | audio $12 | – |
| `gemini-3.8-flash-tts` | Penguin Go | `mmsp` | text $0.50 | audio $9 | – |
| `gemini-3.1-flash-lite` | Gemini API | `google-official` | text $0.25, audio $0.50 | text $1.50 | text $0.025, audio $0.05 |
| `gemini-3-flash-preview` | Gemini API | `google-official` | text $0.50, audio $1 | text $3 | text $0.05, audio $0.10 |
| `gpt-image-2.6-sunburst`, `gpt-image-2.6-flare`, `gpt-image-2.5-sunburst`, `gpt-image-2.5-flare` | OpenAI | `openai-official` | text $5, image $8 | image $30 | text $1.25, image $2 |
| `openai/gpt-image-2.6-sunburst`, `-2.6-flare`, `-2.5-sunburst`, `-2.5-flare` | OpenRouter | `openai-image` | text $5 | image $30 | – |
| `bytedance-seed/seedream-5-5`, `bytedance-seed/seedream-5-0-flash` | OpenRouter | `openai-image` | text 0 | image $20, $18 | – |
| `seedream-5.0-lite` | TokenDance | `openai-image` | text 0 | image ¥220 | – |
| `gpt-transcribe`, `openai/gpt-transcribe`, `fish-audio/transcribe-1` | OpenAI, OpenRouter | `openai-official`, `openai-transcription` | audio $75, $75, $100 | text 0 | – |
| `deepseek-asr` | DeepSeek, TokenDance, Penguin Go | `deepseek-official`, `deepseek-transcription`, `mmsp` | audio ¥216.67, ¥110, ¥216.67 | text 0 | – |
| `deepseek-tts` | DeepSeek, TokenDance, Penguin Go | `deepseek-official`, `deepseek-speech`, `mmsp` | text ¥300, ¥150, ¥300 | audio 0 | – |
| `fish-audio/drama-3` | OpenRouter | `openai-speech` | text $10 | audio 0 | – |
| `deepseek-search`, `deepseek-fetch` | DeepSeek, TokenDance, Penguin Go | `deepseek-official`, `deepseek-webtool`, `mmsp` | text 0 | tool ¥0.005 | – |
| `jina-search`, `jina-fetch` | Jina | `jina-webtool` | text $0.05 | tool 0 | – |
| `perplexity/sonar-pro`, `perplexity/sonar-reasoning-pro`, `perplexity/sonar` | OpenRouter | `openai-responses` | text $3, $2, $1 | text $15, $8, $1, tool $0.005 | – |
| every `anthropic-official` row (19) | Anthropic | `anthropic-official` | as listed | as listed, tool $0.01 (web search) | as listed |
| Gemini 3+ text and image rows (14) | Gemini API | `google-official` | as listed | as listed, tool $0.014 (grounding query) | as listed |
| every `ant-messages` row (15) | TokenDance, OpenCode Go | `ant-messages` | as listed | as listed, tool ¥0.07 / $0.01 (Anthropic's official web-search price; the platform publishes none) | as listed |
| Gemini text and image rows (8) | Penguin Go | `mmsp` | as listed | as listed, tool $0.014 (Google's official grounding price; the relay publishes none) | as listed |

A per-image row stores the price of one image × 1,000, to go with the 1,000 `image` response tokens its client counts per image. The Gemini TTS rows store Google's price from 2027-01-01; through 2026-12-31 Google bills half. Embeddings store `response_tokens: {text: 0}`.

Rows priced for the first time, per 1M, beside the media rows above: `gemini-embedding-2` on the Gemini API (text $0.20 / 0), `Qwen/Qwen3-Embedding-8B` on SiliconFlow (text ¥0.28 / 0), `minimax-m3` on TokenDance (text ¥2.1 / ¥8.4, cached ¥0.42, the catalog's Chat Completions rate, as it lists none for the Responses protocol `minimax-official` speaks), and `deepseek-ai/DeepSeek-V4.1-Flash`, `Qwen/Qwen3.8-27B` and `Qwen/Qwen3.8-Flash-Next` on ModelScope (free).

Rows added, per 1M (text prices unless named):

| Model | Platform | Client | Input | Context | Prompt | Response | Cached |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `hy4-flash` | TokenDance | `openai-responses` | Text, Image | 1,000,000 | ¥0.25 | ¥1 | ¥0.01 |
| `deepseek-tts` | TokenDance (`/gateway/deepseek`) | `deepseek-speech` | Text | – | ¥150 | audio 0 | – |
| `longcat-2.5` | OpenCode Go | `openai-chat` | Text, Image | 1,000,000 | $0.30 | $1.20 | $0.006 |
| `qwen4-max` | OpenCode Go (`/anthropic`) | `ant-messages` | Text, Image | 1,000,000 | $1.50 | $4.50 | $0.075 |
| `hy4` | OpenCode Go | `openai-chat` | Text, Image | 1,048,576 | $0.834 | $2.501 | $0.042 |
| `hy4-flash-free`, `beam-free`, `iceman-contributor-free` | OpenCode Go | `openai-chat` | Text, Image / Text / Text | 1,048,576 / 1,048,576 / 262,144 | 0 | 0 | 0 |
| `gemini-4-hydrogen` | Penguin Go | `mmsp` | Text, Image | 1,048,576 | $1.50 | $7.50 | $0.075 |
| `gemini-nano-banana-2.1` | Penguin Go | `mmsp` | Text, Image | 131,072 | $1.50 | $7.50, image $30 | – |
| `gemini-omni-1.2-flash` | Penguin Go | `mmsp` | Text, Image | – | $1.50 | $12 (text and video) | – |
| `gemini-3.8-flash-tts` | Penguin Go | `mmsp` | Text | – | $0.50 | audio $9 | – |
| `deepseek-tts` | Penguin Go | `mmsp` | Text | – | ¥300 | audio 0 | – |
| `deepseek-asr` | Penguin Go | `mmsp` | Audio | – | audio ¥216.67 | 0 | – |
| `deepseek-search`, `deepseek-fetch` | Penguin Go | `mmsp` | Text | – | 0 | tool ¥0.005 | – |

## Compatibility

- No compat shim: `pricing.prompt_tokens`, `pricing.response_tokens` and `pricing.cached_tokens` are objects. Read a text price as `pricing.prompt_tokens.text`, any modality's as `price_of(pricing, "prompt_tokens", m)` / `priceOf(pricing, "prompt_tokens", m)`, and the cost of a turn as `compute_cost(usage, pricing)` / `computeCost(usage, pricing)`; there is no `thoughts_tokens` price.
- `cached_tokens` is absent on a row without a cache-hit price: a cache hit costs the prompt price.
- A TypeScript object typed `SupportedModel` sets `pricing`.
