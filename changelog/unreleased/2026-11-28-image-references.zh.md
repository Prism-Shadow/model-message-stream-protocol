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
- `openai-image` 把每个用量桶填为 `ModalityCounts`（[MMSP-RFC-0012](../../design/rfcs/MMSP-RFC-0012-thinking-priced-as-output.zh.md) §3，RFC PR [#365](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/365)）：输入的 `image_tokens` 计入 `prompt_tokens.image`，其 `cached_tokens` 计入 `cached_tokens.text`，其余输入计入 `prompt_tokens.text`；输出的 `image_tokens` 计入 `response_tokens.image`，其 `reasoning_tokens` 计入 `thoughts_tokens.text`，其余输出计入 `response_tokens.text`。未按模态拆分的总数计为文本。
- 按张计费时，每生成一张图计 1,000 个 `response_tokens.image`，`prompt_tokens` 各模态均为 0（§6），不看网关报告的 token：适用于 TokenDance 上的所有模型，以及 OpenRouter 上的 `bytedance-seed/seedream-*`。在 OpenRouter 上，Seedream 还为发送的每张参考图计 1,000 个 `prompt_tokens.image`：`bytedance-seed/seedream-5-5` 每张参考图收 $0.008，`bytedance-seed/seedream-5-0-flash` 不收费。
- 注册表新增 TokenDance 的 `qwen-image-2.1-turbo` 与 `qwen-image-2.1-pro`。
- `.github/ci/models.json` 以 `support_image_reference` 标记端点支持参考图的图像用例，两种语言的共享测试各对其运行一个参考图用例。`qwen-image-2.1-turbo` 作为 TokenDance 的 `slow` 用例加入目录。

## 各端点的参考图

2026-11-28 以一张 512x512 参考图实测，2026-12-09 在 Seedream 5.5 上以两张参考图实测。`ModalityCounts` 各列列出每个桶中非零的键；`None` 表示该桶为 null。

| 端点 | 请求 | 端点报告的用量 | `cached_tokens` | `prompt_tokens` | `thoughts_tokens` | `response_tokens` |
| --- | --- | --- | --- | --- | --- | --- |
| OpenAI，`gpt-image-2.6-flare` | `/images/edits`，`images` | 输入 1,071（图像 1,024，文本 47），输出 824（图像 824） | `None` | 文本 47，图像 1,024 | `None` | 图像 824 |
| OpenRouter，`openai/gpt-image-2.6-flare` | `/images/generations`，`input_references` | 提示 1,071，补全 824（图像 824） | `None` | 文本 1,071 | `None` | 图像 824 |
| OpenRouter，`google/gemini-nano-banana-2.1` | `/images/generations`，`input_references` | 提示 1,152（缓存 0），补全 1,290（图像 1,120，推理 55） | 文本 0 | 文本 1,152 | 文本 55 | 文本 115，图像 1,120 |
| OpenRouter，`bytedance-seed/seedream-5-0-flash` | `/images/generations`，`input_references` | 提示 37，补全 4,096，$0.018 | `None` | 图像 1,000 | `None` | 图像 1,000 |
| OpenRouter，`bytedance-seed/seedream-5-5` | `/images/generations`，`input_references` | 提示 29，补全 4,096（图像 4,096），$0.036：提示 $0.016，补全 $0.02 | `None` | 图像 2,000 | `None` | 图像 1,000 |
| TokenDance，`qwen-image-2.1-turbo` 与 `qwen-image-2.1-pro` | `/images/generations`，`image` | `width`、`height`、`image_count` 1 | `None` | 全为 0 | `None` | 图像 1,000 |

## 注册表元数据

| 模型 | 平台 | 客户端 | 输入 | 输出 | 价格 |
| --- | --- | --- | --- | --- | --- |
| `qwen-image-2.1-turbo` | TokenDance | `openai-image` | Text, Image | Image | 每张 ¥0.1：`prompt_tokens` 为 `{text: 0}`，`response_tokens` 为每百万 `{image: 100}` |
| `qwen-image-2.1-pro` | TokenDance | `openai-image` | Text, Image | Image | 每张 ¥0.25：`prompt_tokens` 为 `{text: 0}`，`response_tokens` 为每百万 `{image: 250}` |

四个 `gpt-image-*` 条目、四个 `openai/gpt-image-*` 条目、`google/gemini-nano-banana-3`、`google/gemini-nano-banana-2.1`、`bytedance-seed/seedream-5-5` 与 `bytedance-seed/seedream-5-0-flash` 的 `input_modalities` 新增 `Image`。`bytedance-seed/seedream-5-5` 的 `prompt_tokens.image` 定为每百万 $8（每张参考图 $0.008）；四个 `openai/gpt-image-*` 条目的 `prompt_tokens.image` 也定为每百万 $8，即 OpenRouter 标出的图像输入单价；OpenRouter 报告的提示 token 不按模态拆分，因此计为文本。
