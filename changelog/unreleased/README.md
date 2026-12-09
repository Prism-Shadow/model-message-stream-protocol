# Unreleased

[中文版](README.zh.md)

- [2026-11-28] `openai-image` sent the images of a message as reference images (`/images/edits` on OpenAI, `input_references` on OpenRouter, `image` on TokenDance) and counted 1,000 `response_tokens` per image where the endpoint bills by the image; TokenDance's `qwen-image-2.1-turbo` and `qwen-image-2.1-pro` joined the registry. ([details](2026-11-28-image-references.md), [#369](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/369))
