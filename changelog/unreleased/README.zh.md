# 未发布

[English](README.md)

- [2026-11-28] `openai-image` 把消息中的图片作为参考图发送（OpenAI 走 `/images/edits`，OpenRouter 用 `input_references`，TokenDance 用 `image`），端点按张计费时每张图计 1,000 个 `response_tokens`；注册表新增 TokenDance 的 `qwen-image-2.1-turbo` 与 `qwen-image-2.1-pro`。([详情](2026-11-28-image-references.zh.md), [#369](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/369))
