# GPT-6.3 Astra

> For the complete documentation index, see [llms.txt](/llms.txt). Markdown versions of documentation pages are available by appending `.md` to the page URL.

> Our flagship model for your hardest projects

**Latest** · State-of-the-art intelligence

Model ID: `gpt-6.3-astra`

GPT-6.3 Astra is a reasoning model for complex coding, visual design, and research. It can follow your project’s conventions, check its work, and try a different approach when a check fails.

In the Responses API, you can send [audio](/api/docs/guides/audio-understanding) directly, use the [video understanding tool](/api/docs/guides/tools-video-understanding) to inspect a recording, or use [persistent reasoning](/api/docs/guides/persistent-reasoning) to let Astra work toward a goal across multiple tool calls.

For a fixed [reasoning effort](/api/docs/guides/reasoning#reasoning-effort), choose `low`, `medium`, `high`, `xhigh`, or `max`. Omit reasoning effort when you use persistent reasoning.

GPT-6.3 Astra supports [Fast mode](/api/docs/guides/fast-mode) but doesn’t support Ultrafast mode.

## Model details

- Input modalities: text, image, audio
- Output modalities: text
- 1,050,000 context window
- Maximum input tokens: 922,000
- 128,000 max output tokens
- May 18, 2026 knowledge cutoff
- Reasoning token support

## Pricing

Prices are per 1M tokens. See the [pricing page](/api/docs/pricing) for processing tiers and billing details.

### Text tokens

| Metric | Price | Unit |
| --- | ---: | --- |
| Input | $8 | 1M tokens |
| Cached input | $0.4 | 1M tokens |
| Cache writes | $10 | 1M tokens |
| Output | $40 | 1M tokens |

- The cache write price covers 30 minutes of retention. A 12-hour cache write costs $20 per million tokens for short-context requests at Standard pricing.
- Above 272,000 input tokens, long-context rates apply to the entire request. Standard input costs $16, cached input costs $0.80, and output costs $60 per million tokens. Cache writes cost $20 for 30 minutes or $40 for 12 hours per million tokens.
- Batch costs half the Standard rate. Fast mode costs twice the Standard rate for the same context length.

## Endpoints

| Endpoint | Route | Support |
| --- | --- | --- |
| Chat Completions | `v1/chat/completions` | Supported |
| Responses | `v1/responses` | Supported |
| Realtime | `v1/realtime` | Not supported |
| Assistants | `v1/assistants` | Not supported |
| Batch | `v1/batch` | Supported |
| Fine-tuning | `v1/fine-tuning` | Not supported |
| Image generation | `v1/images/generations` | Not supported |
| Videos | `v1/videos` | Not supported |
| Image edit | `v1/images/edits` | Not supported |
| Speech generation | `v1/audio/speech` | Not supported |
| Transcription | `v1/audio/transcriptions` | Not supported |
| Translation | `v1/audio/translations` | Not supported |

## Supported features

- streaming
- structured_outputs
- function_calling
- file_search
- image_input
- web_search
- prompt_caching

## Unsupported features

- fine_tuning
- predicted_outputs

## Supported tools

Tools supported by this model when using the Responses API.

- web_search
- video_read
- file_search
- image_generation
- code_interpreter
- hosted_shell
- apply_patch
- skills
- computer_use
- mcp
- tool_search

## Model IDs

- `gpt-6.3-astra`

## Cloud providers

Model IDs across cloud providers.

| Provider | Model ID |
| --- | --- |
| [Google Cloud](/api/docs/guides/google-cloud) | `gpt-6.3-astra` |

## Rate limits

Rate limits ensure fair and reliable access to the API by placing specific caps on requests, tokens, audio duration, or other usage within a given time period. Your usage tier determines how high these limits are set and automatically increases as you send more requests and spend more on the API.

### Standard

| Tier | RPM | TPM |
| --- | ---: | ---: |
| Build | 5,000 | 1,000,000 |
| Launch | 10,000 | 4,000,000 |
| Grow | 15,000 | 40,000,000 |
