# Unreleased

[中文版](README.zh.md)

- [2026-11-28] `openai-image` sent the images of a message as reference images (`/images/edits` on OpenAI, `input_references` on OpenRouter, `image` on TokenDance) and filled its usage as `ModalityCounts`: image tokens in the `image` key, reasoning in `thoughts_tokens.text`, and 1,000 `response_tokens.image` per image (1,000 `prompt_tokens.image` per reference on OpenRouter's Seedream) where the endpoint bills by the image; TokenDance's `qwen-image-2.1-turbo` and `qwen-image-2.1-pro` joined the registry. ([details](2026-11-28-image-references.md), [#369](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/369))
- [2026-11-28] PLACEHOLDER ([details](2026-11-28-modality-prices.md), [#367](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/367))
- [2026-11-28] `google-official` and `google-genai` counted the image, video or audio tokens of a response's modality details as `response_tokens` and its text with `thoughts_tokens`, and the `gemini` plugin of `openai-speech` counted Gemini TTS at ⌈audio seconds × 25⌉ `response_tokens` per response. ([details](2026-11-28-modality-usage.md), [#366](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/366))
