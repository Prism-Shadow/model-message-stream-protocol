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
- `openai-image` filled each usage bucket as a `ModalityCounts` ([MMSP-RFC-0012](../../design/rfcs/MMSP-RFC-0012-thinking-priced-as-output.md) §3, RFC PR [#365](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/365)): the input's `image_tokens` in `prompt_tokens.image` and its `cached_tokens` in `cached_tokens.text`, the rest of the input in `prompt_tokens.text`; the output's `image_tokens` in `response_tokens.image`, its `reasoning_tokens` in `thoughts_tokens.text`, and the rest of the output in `response_tokens.text`. A total without a split by modality is text.
- Per-image billing counted 1,000 `response_tokens.image` per generated image and an all-zero `prompt_tokens` (§6), whatever tokens the gateway reports: every model on TokenDance, and `bytedance-seed/seedream-*` on OpenRouter. On OpenRouter Seedream also counted 1,000 `prompt_tokens.image` per reference image sent, which `bytedance-seed/seedream-5-5` bills at $0.008 and `bytedance-seed/seedream-5-0-flash` not at all.
- `qwen-image-2.1-turbo` and `qwen-image-2.1-pro` joined the registry on TokenDance.
- `support_image_reference` in `.github/ci/models.json` marked the image cases whose endpoint takes a reference, and the shared suites of both languages ran one reference-image case on them. `qwen-image-2.1-turbo` joined the catalog as a `slow` TokenDance case.

## Reference images by endpoint

Probed live on 2026-11-28 with one 512x512 reference image, and on 2026-12-09 with two on Seedream 5.5. The `ModalityCounts` columns list the non-zero keys of each bucket; `None` is a null bucket.

| Endpoint | Request | Usage reported | `cached_tokens` | `prompt_tokens` | `thoughts_tokens` | `response_tokens` |
| --- | --- | --- | --- | --- | --- | --- |
| OpenAI, `gpt-image-2.6-flare` | `/images/edits`, `images` | input 1,071 (image 1,024, text 47), output 824 (image 824) | `None` | text 47, image 1,024 | `None` | image 824 |
| OpenRouter, `openai/gpt-image-2.6-flare` | `/images/generations`, `input_references` | prompt 1,071, completion 824 (image 824) | `None` | text 1,071 | `None` | image 824 |
| OpenRouter, `google/gemini-nano-banana-2.1` | `/images/generations`, `input_references` | prompt 1,152 (cached 0), completion 1,290 (image 1,120, reasoning 55) | text 0 | text 1,152 | text 55 | text 115, image 1,120 |
| OpenRouter, `bytedance-seed/seedream-5-0-flash` | `/images/generations`, `input_references` | prompt 37, completion 4,096, $0.018 | `None` | image 1,000 | `None` | image 1,000 |
| OpenRouter, `bytedance-seed/seedream-5-5` | `/images/generations`, `input_references` | prompt 29, completion 4,096 (image 4,096), $0.036: prompt $0.016, completion $0.02 | `None` | image 2,000 | `None` | image 1,000 |
| TokenDance, `qwen-image-2.1-turbo` and `qwen-image-2.1-pro` | `/images/generations`, `image` | `width`, `height`, `image_count` 1 | `None` | all zero | `None` | image 1,000 |

## Registry metadata

| Model | Platform | Client | Input | Output | Price |
| --- | --- | --- | --- | --- | --- |
| `qwen-image-2.1-turbo` | TokenDance | `openai-image` | Text, Image | Image | ¥0.1 per image: `prompt_tokens` `{text: 0}`, `response_tokens` `{image: 100}` per 1M |
| `qwen-image-2.1-pro` | TokenDance | `openai-image` | Text, Image | Image | ¥0.25 per image: `prompt_tokens` `{text: 0}`, `response_tokens` `{image: 250}` per 1M |

`input_modalities` gained `Image` on the four `gpt-image-*` rows, the four `openai/gpt-image-*` rows, `google/gemini-nano-banana-3`, `google/gemini-nano-banana-2.1`, `bytedance-seed/seedream-5-5` and `bytedance-seed/seedream-5-0-flash`. `bytedance-seed/seedream-5-5` priced `prompt_tokens.image` at $8 per 1M ($0.008 per reference), and the four `openai/gpt-image-*` rows at $8 per 1M, the image input price OpenRouter lists; OpenRouter reports their prompt tokens unsplit, so they count as text.
