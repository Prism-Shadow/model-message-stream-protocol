# UsageMetadata counted by modality on every client

- **Date:** 2026-11-28
- **Type:** feature
- **Scope:** `types`, `utils`, `integration`, clients, `tests`
- **PR:** [#366](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/366)
- **Breaking:** yes — every `UsageMetadata` bucket became a `ModalityCounts` in place of a number

[中文版](2026-11-28-modality-usage.zh.md)

## What changed

- `UsageMetadata`, in Python and TypeScript, held four `ModalityCounts` buckets, `cached_tokens`, `prompt_tokens`, `thoughts_tokens` and `response_tokens`, each with five integer keys, `text`, `image`, `video`, `audio` and `tool`, or `null` / `None` where the endpoint reported nothing for it ([MMSP-RFC-0012](../../design/rfcs/MMSP-RFC-0012-thinking-priced-as-output.md) §3, RFC PR [#365](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/365)). Both packages exported `UsageModality`, `ModalityCounts`, `emptyModalityCounts`, `textCounts`, `sumModalityCounts` and `addModalityCounts` (`empty_modality_counts`, `text_counts`, `sum_modality_counts`, `add_modality_counts`); `sumModalityCounts` adds `text`, `image`, `video` and `audio`, leaving out `tool`.
- Each client split a count by the modality breakdown its vendor reports, the media in their keys and the remainder in `text`, or the whole count in `text` when it is below the media it should hold; a count reported without a breakdown went to `text`, and thinking stayed in `thoughts_tokens.text`.
- `google-official` split the cached, input and output totals by Interactions' `cached_tokens_by_modality`, `input_tokens_by_modality` (less the cached media) and `output_tokens_by_modality`, and counted `grounding_tool_count` in `response_tokens.tool`. `google-genai` split them by generateContent's `cache_tokens_details`, `prompt_tokens_details` (less the cached media) and `candidates_tokens_details`. The 2026-11-28 move of the output text into `thoughts_tokens` was undone: the text of the answer is `response_tokens.text`.
- `openai-chat` split `prompt_tokens` by `prompt_tokens_details.audio_tokens` and OpenRouter's `video_tokens`, and the completion by `completion_tokens_details.audio_tokens` and OpenRouter's `image_tokens`, with `reasoning_tokens` in `thoughts_tokens.text`. `anthropic-official` and `ant-messages` counted `server_tool_use.web_search_requests` in `response_tokens.tool`. `openai-official`, `openai-responses`, `deepseek-official`, `minimax-official`, `zai-official`, `moonshot-official`, `openai-embedding` and `jina-webtool` counted their totals in `text`.
- `deepseek-webtool` (`deepseek-search`, `deepseek-fetch`) counted `1` `response_tokens.tool` per billed request in place of 1,000 `prompt_tokens`, with `prompt_tokens` null. `openai-transcription` and `deepseek-transcription` counted the billed seconds in `prompt_tokens.audio`; `openai-speech` and `deepseek-speech` counted bytes or billed characters in `prompt_tokens.text`. `openai-image` counted its image output in `response_tokens.image`.
- The `gemini` plugin of `openai-speech` (`gemini-.*tts`, OpenRouter's `google/gemini-3.8-flash-tts` and `google/gemini-3.8-flash-lite-tts`) counted ⌈audio seconds × 25⌉ `response_tokens.audio` for each response, summed over the messages, the seconds taken from the 16-bit PCM's byte length and the `rate` and `channels` of its content type ([MMSP-RFC-0012](../../design/rfcs/MMSP-RFC-0012-thinking-priced-as-output.md) §6). `openai-speech` hands each response's counts to its plugins through `on_wire_event` / `onWireEvent`.
- `fixOpenrouterUsageMetadata` / `fix_openrouter_usage_metadata` added the thoughts back to `response_tokens.text` when it fell below zero. The tracer, the playground and the server's metrics added each bucket with `sumModalityCounts`; the tracer and the playground listed the modalities of a bucket holding media and showed the tool calls apart.
- The shared live suites of both languages checked each usage bucket as a `ModalityCounts`, its five keys present and none negative, in place of comparing the bucket with `0`.
- `llmsdk_docs/gemini_interactions/README.md` and `llmsdk_docs/openrouter_media/README.md` recorded the usage the live APIs reported on 2026-11-28 for Nano Banana, Gemini TTS, Vertex AI's `gemini-3.1-flash-image` and the Gemini API's `gemini-embedding-2`.

## Usage by modality

| Endpoint | Upstream usage (live) | `thoughts_tokens` | `response_tokens` |
| --- | --- | --- | --- |
| `gemini-nano-banana-2.1`, `google-official`, thought summaries | `total_output_tokens` 193, `image` 1,120, `total_thought_tokens` 898 | `text` 898 | `text` 193, `image` 1,120 |
| `gemini-nano-banana-2.1`, `google-official` | `total_output_tokens` 1,253, `image` 1,120, `total_thought_tokens` 0 | `text` 0 | `text` 133, `image` 1,120 |
| `gemini-omni-1.2-flash`, `google-official` | `total_output_tokens` 5,793, `video` 5,793, `total_thought_tokens` 408 | `text` 408 | `video` 5,793 |
| `gemini-3.8-flash-tts`, `google-official` | `total_output_tokens` 68, `audio` 68 | `null` | `audio` 68 |
| `gemini-3.1-flash-image`, `google-genai` (Vertex AI) | `candidatesTokenCount` 1,154, `TEXT` 34, `IMAGE` 1,120, `thoughtsTokenCount` 633 | `text` 633 | `text` 34, `image` 1,120 |
| `gemini-3.8-flash-tts`, `google-genai` (Vertex AI) | `candidatesTokenCount` 76, `AUDIO` 76 | `null` | `audio` 76 |
| `google/gemini-3.8-flash-tts`, `openai-speech` (OpenRouter) | none; 88,320 bytes of `audio/pcm;rate=24000;channels=1` | `null` | `audio` 46 |

## Compatibility

- A consumer that read a bucket as a number reads `sumModalityCounts(bucket)` / `sum_modality_counts(bucket)` for its tokens and `response_tokens.tool` for the billed calls, and adds the usage of several turns with `addModalityCounts` / `add_modality_counts`. The tracer reads the numeric usage of trace files saved by 0.5 as text tokens until 1.0 ([backward compatibility](2026-12-09-backward-compatibility.md)); clients and the `UsageMetadata` type take the new shape alone. The change ships in MMSP 0.6.0, with no shim for the numeric buckets.
