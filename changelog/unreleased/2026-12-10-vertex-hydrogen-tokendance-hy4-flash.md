# Gemini 4 Hydrogen on Vertex AI and Hy4 Flash on TokenDance join the registry and the status board

- **Date:** 2026-12-10
- **Type:** feature
- **Scope:** `registry`, `.github`, `llmsdk_docs`, `skills`
- **PR:** [#375](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/375)

[中文版](2026-12-10-vertex-hydrogen-tokendance-hy4-flash.zh.md)

## What changed

- `gemini-4-hydrogen` on Vertex AI (`google-genai`, `https://aiplatform.googleapis.com`) and `hy4-flash` on TokenDance (`openai-responses`, `https://tokendance.space/gateway/v1`) joined the registry in both packages (397 to 399 entries).
- `.github/status/targets.json` probed Vertex AI's `gemini-4-hydrogen` instead of `gemini-3.8-flash`, and TokenDance's `hy4-flash` instead of `mimo-v2.6-flash`, both declared `"thinking": "text"`.
- `.github/ci/models.json` tested `gemini-4-hydrogen` instead of `gemini-3.8-flash` as Vertex AI's `google-genai` text case, and added TokenDance's `hy4-flash` as a `slow` `openai-responses` case.
- `llmsdk_docs/gemini4/` gained snapshots of Hydrogen's Vertex AI model card and prices (`docs/vertex-gemini-4-hydrogen.md`, `docs/vertex-pricing.md`, read 2026-12-10) and the notes of its Vertex AI capture.
- The `mmsp-python` and `mmsp-typescript` skills listed Gemini 4 on Vertex AI and `hy4-flash` among TokenDance's `openai-responses` models.

## Registry metadata

| Model | Base URL | Client | Modalities | Context | Pricing per 1M tokens | Source |
| --- | --- | --- | --- | --- | --- | --- |
| `gemini-4-hydrogen` | `https://aiplatform.googleapis.com` | `google-genai` | Text, Image, Video, Audio → Text | 1,048,576 | $1.5 prompt, $0.075 cached, $7.5 output | Vertex AI model card and global standard prices, read 2026-12-10 |
| `hy4-flash` | `https://tokendance.space/gateway/v1` | `openai-responses` | Text, Image → Text | 1,000,000 | ¥0.25 prompt, ¥0.01 cached, ¥1 output | TokenDance catalog `items` rate, read 2026-12-10 |

Hydrogen takes the thinking levels `low`, `medium`, `high` (default) and `xhigh` on Vertex AI, and `google-genai` sends up to `high`. TokenDance lists `hy4-flash` on Messages, Chat Completions and Responses at one rate; it streams the model's thinking on the Responses summary channel and takes every `reasoning.effort` from `none` to `max`.
