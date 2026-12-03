# Reference images and per-image usage on openai-image, and Qwen-Image 2.1 on TokenDance

- **Date:** 2026-11-28
- **Type:** feature
- **Scope:** `openai_image`, `registry`, `tests`, `llmsdk_docs`, `site`
- **PR:** [#369](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/369)

[中文版](2026-11-28-image-references.zh.md)

## What changed

- `openai-image`, in Python and TypeScript, sent the images of a message (`image_url.done`, and `inline_data.done` with an `image/*` MIME type) with its text as reference images; it had refused them with `UnsupportedContentError`. A URL goes as it is and inline bytes as a data URL. An item that is neither text nor an image still raises `UnsupportedContentError`, and a message without text `InvalidMessageError`. `openai-official` did the same for the `gpt-image-*` models it serves through this client.
- A message with images goes to `POST /images/edits` as JSON `images: [{"image_url": ...}]`, OpenAI's form; one without stays on `POST /images/generations`.
- The new `openrouter` plugin of `openai-image` sent the references as `input_references` on `/images/generations`, and the new `tokendance` plugin as `image`, a list of URLs, on the same path: neither endpoint serves `/images/edits` for its image models.
- Usage split the output by modality where the endpoint reports it ([MMSP-RFC-0013](../../design/rfcs/MMSP-RFC-0013-output-priced-by-modality.md) §5, RFC PR [#365](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/365)): `response_tokens` is the image tokens, and `thoughts_tokens` the rest of the output, thinking and text.
- Per-image billing counted 1,000 `response_tokens` per generated image and 0 `prompt_tokens` (§6), whatever tokens the gateway reports: every model on TokenDance, and `bytedance-seed/seedream-*` on OpenRouter.
- `qwen-image-2.1-turbo` and `qwen-image-2.1-pro` joined the registry on TokenDance.
- `support_image_reference` in `.github/ci/models.json` marked the image cases whose endpoint takes a reference, and the shared suites of both languages ran one reference-image case on them. `qwen-image-2.1-turbo` joined the catalog as a `slow` TokenDance case.

## Reference images by endpoint

| Endpoint | Request | Usage reported | `prompt_tokens` | `thoughts_tokens` | `response_tokens` |
| --- | --- | --- | --- | --- | --- |
| OpenAI, `gpt-image-2.6-flare` | `/images/edits`, `images` | input 1,071, output 824, all image | 1,071 | 0 | 824 |
| OpenRouter, `openai/gpt-image-2.6-flare` | `/images/generations`, `input_references` | prompt 1,071, completion 824, all image | 1,071 | 0 | 824 |
| OpenRouter, `google/gemini-nano-banana-2.1` | `/images/generations`, `input_references` | prompt 1,152, completion 1,290: image 1,120, reasoning 55 | 1,152 | 170 | 1,120 |
| OpenRouter, `bytedance-seed/seedream-5-0-flash` | `/images/generations`, `input_references` | prompt 37, completion 4,096, $0.018 | 0 | `None` | 1,000 |
| TokenDance, `qwen-image-2.1-turbo` and `qwen-image-2.1-pro` | `/images/generations`, `image` | `width`, `height`, `image_count` 1 | 0 | `None` | 1,000 |

## Registry metadata

| Model | Platform | Client | Input | Output | Price |
| --- | --- | --- | --- | --- | --- |
| `qwen-image-2.1-turbo` | TokenDance | `openai-image` | Text, Image | Image | ¥0.1 per image, stored as ¥100 per 1M `response_tokens` |
| `qwen-image-2.1-pro` | TokenDance | `openai-image` | Text, Image | Image | ¥0.25 per image, stored as ¥250 per 1M `response_tokens` |

`input_modalities` gained `Image` on the four `gpt-image-*` rows, the four `openai/gpt-image-*` rows, `google/gemini-nano-banana-2.1` and `bytedance-seed/seedream-5-0-flash`.
