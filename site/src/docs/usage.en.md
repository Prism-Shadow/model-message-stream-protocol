---
description: The four usage buckets of a response, each counted by modality, and how they add up.
---

The `stop` event, the last event of every stream, carries the billed counts of the request in `usage_metadata`: four buckets, each counted by modality.

```json
{
  "cached_tokens":   {"text": 120, "image": 0,   "video": 0, "audio": 0, "tool": 0},
  "prompt_tokens":   {"text": 412, "image": 258, "video": 0, "audio": 0, "tool": 0},
  "thoughts_tokens": {"text": 31,  "image": 0,   "video": 0, "audio": 0, "tool": 0},
  "response_tokens": {"text": 27,  "image": 0,   "video": 0, "audio": 0, "tool": 1}
}
```

| Bucket | Counts |
| --- | --- |
| `cached_tokens` | Input read from the provider's cache |
| `prompt_tokens` | Input that was not cached |
| `thoughts_tokens` | Output spent on thinking |
| `response_tokens` | Output of the answer, and the tool calls the provider bills |

Each bucket is `null` or a `ModalityCounts` object with all five keys.

| Key | Counts |
| --- | --- |
| `text` | Text and document tokens, including any part of a chat total left after counting other modalities |
| `image`, `video`, `audio` | The counts for each medium. Some endpoints use billing units such as seconds or a fixed count per image. |
| `tool` | Calls the provider bills one by one: server-side tool calls (Anthropic web search, Gemini grounding queries) and per-request endpoints (`deepseek-search`, `deepseek-fetch`). Only `response_tokens` holds them. |

On `openai-chat`, the provider’s `prompt_tokens` includes cache hits and its `completion_tokens` includes reasoning. MMSP subtracts the reported cache hits and reasoning before filling `prompt_tokens` and `response_tokens`. If either detail is missing, its separate bucket stays `null` and the original total still counts. `thinking_level` requests an effort level. Only the response can tell you how many thinking tokens were used.

## Totals

`sum_modality_counts` (`sumModalityCounts` in TypeScript) gives the tokens of a bucket: `text + image + video + audio`, without `tool`, and `0` for a null bucket.

```text
input_tokens  = sum(cached_tokens) + sum(prompt_tokens)
output_tokens = sum(thoughts_tokens) + sum(response_tokens)
total_tokens  = input_tokens + output_tokens
tool_calls    = response_tokens?.tool ?? 0
```

The JSON example has 790 input tokens, 58 output tokens and 848 tokens in total. The single tool call is counted separately. To combine turns, `add_modality_counts` (`addModalityCounts`) adds buckets key by key, treating null as zeros.

## Where to read it

Read the counts from the `stop` event, once. `delta` events carry null, and nothing needs adding up across events.

A stateful call saves the same `usage_metadata` on the assistant message. To reproduce a cost estimate later, also save the `pricing` used for that turn, including its currency.

A response that raised `EmptyResponseError` still spent tokens. The error carries its `usage_metadata`. `IncompleteStreamError` carries the `usage_metadata` that arrived before the stream was cut short, or null.

## Estimating cost

Select the entry matching the model ID, base URL and client from `list_supported_models()` or `listSupportedModels()`. Its `pricing` uses USD by default. The registry uses a fixed rate of 7 CNY per USD for conversion. For tiered or time-dependent pricing the registry uses the first tier or the off-peak rate. Promotions and separately billed search fees can change the invoice.

`pricing` contains `prompt_tokens`, `response_tokens` and optionally `cached_tokens`. Each set lists rates per million units for `text`, `image`, `video` and `audio`, and per call for `tool`. Thinking uses the output rate for its modality.

`price_of(pricing, set, modality)` (`priceOf` in TypeScript) uses these rules. The first line covers `prompt_tokens` and `response_tokens` for `text`, `image`, `video` and `audio`.

```text
P(set, m)           = pricing[set][m] ?? pricing[set].text
P(cached_tokens, m) = pricing.cached_tokens?.[m]
                      ?? pricing.cached_tokens?.text
                      ?? P(prompt_tokens, m)
P(set, tool)        = pricing[set]?.tool
```

`compute_cost(usage, pricing)` (`computeCost`) estimates the cost of a turn. A null bucket counts as zero, as does a rate still missing after the lookup above.

```text
cost = sum over m in (text, image, video, audio) of (
         cached_tokens[m]                         * P(cached_tokens, m)
       + prompt_tokens[m]                         * P(prompt_tokens, m)
       + (thoughts_tokens[m] + response_tokens[m]) * P(response_tokens, m)
       ) / 1_000_000
     + tool_calls * P(response_tokens, tool)
```

### Gemini Omni video example

For `gemini-omni-1.2-flash` on `google-official`, [Google’s standard rates](https://aistudio.google.com/docs/pricing#gemini-omni-1.2-flash) per million tokens are $1.50 for input, $9 for text output including thinking, and $12 for video output.

At 720p, video uses 5,792 tokens per second. Six seconds use 34,752 video tokens.

The video output alone costs `34,752 × $12 ÷ 1,000,000 = $0.417024`. Add the prompt, reference images and thinking separately.

Use `usage_metadata` from the `stop` event for the actual counts.

## Multimodal and non-token billing

| Modality and client | `usage_metadata` | `pricing` in `list_supported_models` |
| --- | --- | --- |
| Text, vision, and reasoning (`openai-official`, `anthropic-official`, `google-official`, `deepseek-official`, `moonshot-official`, `zai-official`, `minimax-official`, `openai-responses`, `openai-chat`, `ant-messages`, `google-genai`) | The provider's token counts, media in their own keys where it breaks them down, thinking in `thoughts_tokens.text`, and the server-side tool calls it bills in `response_tokens.tool`. | The input and output token rates on `text`, and a vendor's own rate for a medium on its key (audio input $0.50/1M on `gemini-3.1-flash-lite`). No price for the server-side tool calls: the search a vendor bills on top (Anthropic's web search, Gemini's grounding) is not stored, so those calls are counted but add nothing to the cost. |
| Image generation (`google-official`, `google-genai`, `openai-image`, and `openai-official` for `gpt-image-*`) | `prompt_tokens` reports the input, its image tokens (a reference image's) in `prompt_tokens.image` where the endpoint splits them. If the provider omits the output image breakdown, `openai-image` assigns the output left after thinking to images. The image tokens of the output go to `response_tokens.image`, its text to `response_tokens.text`, and thinking to `thoughts_tokens.text`. A model billed per image (`openai-image` on TokenDance, and OpenRouter's `bytedance-seed/seedream-*`) counts `1,000` `response_tokens.image` per generated image; an endpoint that bills each reference image by the image (OpenRouter's Seedream) also counts `1,000` `prompt_tokens.image` per reference sent. | `response_tokens` `{"text": 7.5, "image": 30}` on `gemini-nano-banana-2.1`. On a per-image model, `response_tokens.image` is the price of one image × 1,000 (¥0.22 → ¥220/1M on TokenDance's `seedream-5.0-lite`), and `prompt_tokens.image` the price of one reference × 1,000 ($0.008 → $8/1M on `bytedance-seed/seedream-5-5`). |
| Video generation (`gemini-omni-1.2-flash` on `google-official`) | `prompt_tokens` reports the input, `thoughts_tokens.text` the thinking, and `response_tokens.video` the video output tokens (5,792 per second at the default 720p). | USD per million tokens at `prompt_tokens.text = 1.5`, `response_tokens.text = 9` and `response_tokens.video = 12`. |
| Video generation (`dashscope-video`) | DashScope bills each second of the video at its resolution's rate: MMSP counts `1,000` `response_tokens.video` per second of output video (`usage.output_video_duration`); `prompt_tokens` is all `0`, as the text, images and audio sent are not billed. | `response_tokens.video` is the price of one second at 1080P, DashScope's default resolution, × 1,000 (¥0.828 → ¥828/1M on TokenDance's `happywan`); 480P and 720P cost less and are not stored. |
| Speech synthesis (`openai-speech`) | `/audio/speech` streams raw audio bytes without a usage header: MMSP records the UTF-8 byte length of the input text in `prompt_tokens.text`. `response_tokens.audio` is `0`, except on Gemini TTS models (`google/gemini-3.8-flash-tts`, `google/gemini-3.8-flash-lite-tts`), where it is `ceil(audio seconds * 25)`, Google's 25 audio tokens per second. | `prompt_tokens.text` is the price per million UTF-8 bytes (e.g. `fish-audio/drama-3`), and on Gemini TTS the text-input token rate, with the audio-output rate on `response_tokens.audio` ($18/1M on `google/gemini-3.8-flash-tts`). |
| Speech synthesis (`deepseek-speech`, and `deepseek-official` for `deepseek-tts`) | DeepSeek bills per character, counting each Han ideograph (CJK Unified and Compatibility Ideographs, Extensions A–J) as 2 characters and every other character as 1: MMSP records the billed character count in `prompt_tokens.text`. | `prompt_tokens.text` per million billed characters is ¥300 at DeepSeek’s list price and ¥150 in the TokenDance entry. |
| Speech synthesis (Gemini TTS on `google-official` and `google-genai`) | `prompt_tokens.text` and `response_tokens.audio` report the text input and audio output tokens returned by Interactions or generateContent. | `prompt_tokens.text` is the text-input rate, `response_tokens.audio` the audio-output rate ($18/1M on `gemini-3.8-flash-tts`). |
| Speech recognition (`openai-transcription`, `deepseek-transcription`, `openai-official` for `gpt-transcribe`, and `deepseek-official` for `deepseek-asr`) | Billed by audio duration in whole seconds, any fraction rounded up (`ceil(seconds)` on `openai-transcription`, `ceil(duration_ms / 1000)` on `deepseek-transcription`): MMSP records the billed seconds in `prompt_tokens.audio`. | `prompt_tokens.audio` is the price per million seconds (`per_second_rate * 1_000_000`, e.g. $75/1M = $0.0045/min on `gpt-transcribe`, $100/1M = $0.0001/s on `fish-audio/transcribe-1`, ¥216.67/1M = ¥0.78/hour on DeepSeek `deepseek-asr`, ¥110/1M = ¥0.00011/s on TokenDance `deepseek-asr`). |
| Embeddings (`openai-embedding`, `google-official`, `google-genai`, and `openai-official` for `text-embedding-*`) | `prompt_tokens.text` holds the reported input tokens. If `google-official` has no input count for `gemini-embedding-2`, `prompt_tokens` is `null` and the estimate is zero even if the provider charges for the request. | `prompt_tokens.text` is the price per million input tokens; `response_tokens` is `{"text": 0}`. |
| Web search and page fetch (`jina-webtool`) | `prompt_tokens.text` reports the tokens Jina bills for the request (a flat 10,000 for a search, the page's tokens for a read); `response_tokens` is null. | `prompt_tokens.text` is Jina's price per million tokens ($0.05/1M). |
| Web search and page fetch (`deepseek-webtool`, and `deepseek-official` for `deepseek-search` and `deepseek-fetch`) | Billed per request rather than per token: MMSP counts each billed request as one `response_tokens.tool`. | `response_tokens.tool` is the price of one request (¥0.005 = ¥5 per 1,000 requests). |
