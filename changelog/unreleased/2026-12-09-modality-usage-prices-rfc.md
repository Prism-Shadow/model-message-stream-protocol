# MMSP-RFC-0012 specified usage and prices by modality

- **Date:** 2026-12-09
- **Type:** process
- **Scope:** `design`
- **PR:** [#365](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/365)
- **Breaking:** yes — every `UsageMetadata` bucket became a `ModalityCounts` and every `ModelPricing` price a `ModalityPrices` set, for MMSP 0.6.0

[中文版](2026-12-09-modality-usage-prices-rfc.zh.md)

## What changed

- [MMSP-RFC-0012](../../design/rfcs/MMSP-RFC-0012-thinking-priced-as-output.md) Thinking Priced as Output, edited in place in both languages and retitled Usage and Prices by Modality there and in the index of `design/README.md`, with the cases and the owner's decision of 2026-12-09 added to its Introduction. Every bucket of `UsageMetadata` (`cached_tokens`, `prompt_tokens`, `thoughts_tokens`, `response_tokens`) was a `ModalityCounts` with five integer keys, `text`, `image`, `video`, `audio` and `tool`, or `null` only when unreported and unbilled. A bucket reported only as a total counted it in `text`; a bucket split by the upstream's modality details counted each media modality in its key and the remainder in `text`. `thoughts_tokens` held thinking alone, the answer's text and media went in `response_tokens`, and `tool` counted billed calls, in `response_tokens` only. Both packages exported `emptyModalityCounts`, `textCounts`, `sumModalityCounts` and `addModalityCounts` (`empty_modality_counts`, `text_counts`, `sum_modality_counts`, `add_modality_counts`).
- `ModelPricing` held `currency` and three `ModalityPrices` sets, `prompt_tokens` and `response_tokens` required and `cached_tokens` optional, with no thinking price: a token modality fell back to the set's `text` price and a cache hit to the input price of its modality, while `tool`, priced per call, had no fallback. Every modality a row takes in or gives out was priced, checked by a registry test. One formula, exported as `computeCost` / `compute_cost`, summed each modality count times its price per million plus `response_tokens.tool` times its price per call.
- Per-image, per-second, per-byte and per-character billing kept their derived tokens, each in the key of the modality it measures: 1,000 `response_tokens.image` per image, ⌈seconds × 25⌉ `response_tokens.audio` for Gemini TTS on `openai-speech`, `prompt_tokens.text` in UTF-8 bytes or billed characters for speech, and `prompt_tokens.audio` in seconds for transcription. DeepSeek Search and Fetch counted one `response_tokens.tool` per billed request in place of 1,000 prompt tokens.
- The Model Index showed three price columns, Cached / Input / Output, each the `text` price of its set, or the first priced media modality with a tag where the set had no `text` price; `/models.json` carried every set with its modality keys.
- [MMSP-RFC-0003](../../design/rfcs/MMSP-RFC-0003-message-requests.md) Message Requests, edited in place in both languages, with the cases added to its Introduction. §3.2 had `openai-image` send a message's image items with its prompt as reference images (`POST /images/edits` on the OpenAI wire, `input_references` through the `openrouter` plugin, `image` through the `tokendance` plugin), split image tokens by modality, and count 1,000 `response_tokens.image` per image through the `tokendance` and `openrouter` plugins; it had the `gemini` plugin of `openai-speech` count the audio tokens of Gemini TTS in `response_tokens.audio`, web tools billed per request count calls in `response_tokens.tool`, and transcription count seconds in `prompt_tokens.audio`. §4.2 merged usage bucket by bucket, and §5 named the four buckets and their modality keys and required every billed quantity to be counted.

## Compatibility

- A consumer of `UsageMetadata` reads `sumModalityCounts(bucket)` / `sum_modality_counts(bucket)` where it read a count; a consumer of `ModelPricing` reads `pricing.<set>.text` where it read a price and calls `computeCost` / `compute_cost` for a cost. MMSP 0.6.0 carries no shim for the scalar shapes of 0.5.
