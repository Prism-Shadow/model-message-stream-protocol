# Unreleased

[中文版](README.zh.md)

- [2026-12-09] `ModelPricing` held prices by modality in three sets, `prompt_tokens`, `response_tokens` and the optional `cached_tokens`, each a `ModalityPrices` (`text`, `image`, `video`, `audio` per 1M tokens, `tool` per call), with no thinking price; `price_of` / `priceOf` and `compute_cost` / `computeCost` were exported, every registry row was re-expressed with its vendor's modality prices, 14 unpriced rows were priced, 16 rows joined from the PenguinHarness catalog, and the Model Index went back to three price columns showing text prices. ([details](2026-12-09-modality-prices.md), [#367](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/367))
- [2026-11-28] `google-official` and `google-genai` counted the image, video or audio tokens of a response's modality details as `response_tokens` and its text with `thoughts_tokens`, and the `gemini` plugin of `openai-speech` counted Gemini TTS at ⌈audio seconds × 25⌉ `response_tokens` per response. ([details](2026-11-28-modality-usage.md), [#366](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/366))
