# openai-image 支持参考图与按张计量，TokenDance 新增 Qwen-Image 2.1

- **Date:** 2026-11-28
- **Type:** feature
- **Scope:** `openai_image`, `registry`, `tests`, `llmsdk_docs`, `site`
- **PR:** [#369](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/369)

[English](2026-11-28-image-references.md)

## 变更内容

- `openai-image`（Python 与 TypeScript）把消息中的图片（`image_url.done`，以及 MIME 类型为 `image/*` 的 `inline_data.done`）作为参考图与该消息的文本一起发送；此前以 `UnsupportedContentError` 拒绝。URL 原样发送，内联字节转为 data URL。既非文本也非图片的内容项仍抛出 `UnsupportedContentError`，没有文本的消息仍抛出 `InvalidMessageError`。`openai-official` 经由该客户端服务的 `gpt-image-*` 模型同样如此。
- 带图片的消息以 OpenAI 的格式发往 `POST /images/edits`，即 JSON `images: [{"image_url": ...}]`；不带图片的消息仍发往 `POST /images/generations`。
- `openai-image` 新增 `openrouter` 插件，在 `/images/generations` 上以 `input_references` 发送参考图；新增 `tokendance` 插件，在同一路径上以 `image`（URL 列表）发送：这两个端点的图像模型都不支持 `/images/edits`。
- 端点按模态报告输出时，用量随之拆分（[MMSP-RFC-0013](../../design/rfcs/MMSP-RFC-0013-output-priced-by-modality.zh.md) §5，RFC PR [#365](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/365)）：`response_tokens` 为图像 token，`thoughts_tokens` 为其余输出，即思考与文本。
- 按张计费时，每生成一张图计 1,000 个 `response_tokens`、0 个 `prompt_tokens`（§6），不看网关报告的 token：适用于 TokenDance 上的所有模型，以及 OpenRouter 上的 `bytedance-seed/seedream-*`。
- 注册表新增 TokenDance 的 `qwen-image-2.1-turbo` 与 `qwen-image-2.1-pro`。
- `.github/ci/models.json` 以 `support_image_reference` 标记端点支持参考图的图像用例，两种语言的共享测试各对其运行一个参考图用例。`qwen-image-2.1-turbo` 作为 TokenDance 的 `slow` 用例加入目录。

## 各端点的参考图

| 端点 | 请求 | 端点报告的用量 | `prompt_tokens` | `thoughts_tokens` | `response_tokens` |
| --- | --- | --- | --- | --- | --- |
| OpenAI，`gpt-image-2.6-flare` | `/images/edits`，`images` | 输入 1,071，输出 824，全部为图像 | 1,071 | 0 | 824 |
| OpenRouter，`openai/gpt-image-2.6-flare` | `/images/generations`，`input_references` | 提示 1,071，补全 824，全部为图像 | 1,071 | 0 | 824 |
| OpenRouter，`google/gemini-nano-banana-2.1` | `/images/generations`，`input_references` | 提示 1,152，补全 1,290：图像 1,120，推理 55 | 1,152 | 170 | 1,120 |
| OpenRouter，`bytedance-seed/seedream-5-0-flash` | `/images/generations`，`input_references` | 提示 37，补全 4,096，$0.018 | 0 | `None` | 1,000 |
| TokenDance，`qwen-image-2.1-turbo` 与 `qwen-image-2.1-pro` | `/images/generations`，`image` | `width`、`height`、`image_count` 1 | 0 | `None` | 1,000 |

## 注册表元数据

| 模型 | 平台 | 客户端 | 输入 | 输出 | 价格 |
| --- | --- | --- | --- | --- | --- |
| `qwen-image-2.1-turbo` | TokenDance | `openai-image` | Text, Image | Image | 每张 ¥0.1，存为每百万 `response_tokens` ¥100 |
| `qwen-image-2.1-pro` | TokenDance | `openai-image` | Text, Image | Image | 每张 ¥0.25，存为每百万 `response_tokens` ¥250 |

四个 `gpt-image-*` 条目、四个 `openai/gpt-image-*` 条目、`google/gemini-nano-banana-2.1` 与 `bytedance-seed/seedream-5-0-flash` 的 `input_modalities` 新增 `Image`。
