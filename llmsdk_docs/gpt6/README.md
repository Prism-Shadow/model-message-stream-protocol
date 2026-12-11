# GPT-6 SDK Documentation

This directory contains the official-documentation snapshot for OpenAI's GPT-6 generation
(`gpt-6.3-astra`, `gpt-6.2-astra`, `gpt-6.2-sol`, `gpt-6-astra`, `gpt-6.1-sol`, `gpt-6.1-terra` and
`gpt-6-luna`, each its only snapshot and its own alias), snapshotted as raw markdown from
https://developers.openai.com/ on 2026-09-09 and refreshed on 2026-11-02, when GPT-6.1 Terra was
added, on 2026-11-18, when GPT-6.2 Astra and GPT-6.2 Sol were added, and on 2026-12-11, when GPT-6.3
Astra was added.

## Documentation

- [gpt-6.3-astra.md](./docs/gpt-6.3-astra.md) - GPT-6.3 Astra model page: text, image and audio in,
  effort `low` to `max`, $8 input, $0.40 cached input, $10 cache write ($20 for 12 hours) and $40
  output per 1M tokens, no Pro or Ultrafast mode, endpoints, tools
- [audio-understanding.md](./docs/audio-understanding.md) - Audio input in the Responses API
  (GPT-6.3 Astra only): `input_audio` items by file id or data URL, 1,200 billed input tokens per
  minute, 20-minute and 64 MiB decoded-audio limits, the accepted formats
- [gpt-6.2-astra.md](./docs/gpt-6.2-astra.md) - GPT-6.2 Astra model page: effort `low` to `max`
  (the API rejects `none`), $8 input, $0.40 cached input, $10 cache write ($20 for 12 hours) and
  $40 output per 1M tokens, endpoints, tools
- [gpt-6.2-sol.md](./docs/gpt-6.2-sol.md) - GPT-6.2 Sol model page: effort `low` to `max` (no
  `none`), $2 input, $0.10 cached input, $2.50 cache write and $10 output per 1M tokens, endpoints
- [gpt-6-astra.md](./docs/gpt-6-astra.md) - The model page: context window, token limits,
  knowledge cutoff, modalities, endpoints, feature list, per-million-token pricing and the
  272K-input surcharge
- [gpt-6.1-sol.md](./docs/gpt-6.1-sol.md) - GPT-6.1 Sol model page: effort `low` to `max` (no `none`), pricing, endpoints
- [gpt-6.1-terra.md](./docs/gpt-6.1-terra.md) - GPT-6.1 Terra model page: effort `none` to `max`,
  pricing with 30-minute and 12-hour cache writes, endpoints
- [gpt-6-luna.md](./docs/gpt-6-luna.md) - GPT-6 Luna model page: effort `none` to `max`, pricing, endpoints
- [latest-model.md](./docs/latest-model.md) - Using GPT-6.3: what is new (persistent reasoning,
  audio understanding, video understanding), migrating from GPT-6.2 Astra (drop `reasoning.mode:
  "pro"` and the `"ultrafast"` service tier), prompting guidance
- [reasoning.md](./docs/reasoning.md) - The reasoning guide: the `reasoning.effort` scale,
  `reasoning.mode`, persisted reasoning with `encrypted_content` under `store: false`, and the
  `phase` parameter
- [prompt-caching.md](./docs/prompt-caching.md) - Prompt caching on GPT-5.6 and later:
  `prompt_cache_options` with a `30m` or `12h` lifetime, explicit breakpoints, cache writes billed
  at 1.25x (30m) or 2.5x (12h) the uncached input rate, and reads at 0.05x on GPT-6.1 Sol and
  GPT-6.1 Terra
- [pricing.md](./docs/pricing.md) - The pricing page: Standard, Batch, Flex, Fast and Ultrafast
  rates per model, short and long context
- [images-vision.md](./docs/images-vision.md) - Image input: the `detail` levels, the per-model
  sizing table, and the 30,000-patch limit that rejects an image instead of resizing it

## Key protocol notes vs GPT-5.6

- The wire protocol is identical to GPT-5.6 (verified with live captures under
  `api_captures/openai_responses/gpt-6-astra/`): reasoning summaries stream via
  `response.reasoning_summary_text.delta`, reasoning items carry `id` + `encrypted_content`,
  assistant messages carry `phase` (`commentary`, then `final_answer`), and a replayed reasoning
  item must include the `summary` key — the API answers 400
  `Missing required parameter: 'input[N].summary'` without it, exactly as GPT-5.6 does. No stream
  event outside the set the shared client already handles appeared in any capture. GPT-6 Astra
  therefore shares its client with GPT-5.4, GPT-5.5 and GPT-5.6.
- `reasoning.effort` accepts `low`, `medium`, `high`, `xhigh` and `max`. `none` and `minimal` are
  both rejected with HTTP 400 `Unsupported value: '<value>' is not supported with the
  'gpt-6-astra' model.`, so `ThinkingLevel.NONE` degrades to `low` on this generation.
- A reasoning item's `encrypted_content` is present on `response.output_item.added` as well as on
  `response.output_item.done`, but the two are different ciphertexts and the added one may be
  truncated; only the `done` value is safe to replay. See
  [../openai_responses/docs/openai-responses-streaming-events.md](../openai_responses/docs/openai-responses-streaming-events.md).
- `usage.input_tokens_details` gained `cache_write_tokens` beside `cached_tokens`; cache writes
  bill at 1.25x the uncached input rate.
- `service_tier: "priority"` is accepted and echoed back as `service_tier: "fast"`, where GPT-5.6
  echoed `"priority"`.
- The GPT-5.6 documentation snapshot remains in [`../gpt5_6/`](../gpt5_6/README.md); the Chat
  Completions to Responses migration guide there applies unchanged.

## Official sources

- https://developers.openai.com/api/docs/models (the catalog; read 2026-12-11)
- https://developers.openai.com/api/docs/models/gpt-6.3-astra
- https://developers.openai.com/api/docs/models/gpt-6.2-astra
- https://developers.openai.com/api/docs/models/gpt-6.2-sol
- https://developers.openai.com/api/docs/models/gpt-6-astra
- https://developers.openai.com/api/docs/models/gpt-6.1-sol
- https://developers.openai.com/api/docs/models/gpt-6.1-terra
- https://developers.openai.com/api/docs/models/gpt-6-luna
- https://developers.openai.com/api/docs/guides/latest-model
- https://developers.openai.com/api/docs/guides/reasoning
- https://developers.openai.com/api/docs/guides/prompt-caching
- https://developers.openai.com/api/docs/pricing
- https://developers.openai.com/api/docs/guides/images-vision
- https://developers.openai.com/api/docs/guides/audio-understanding
- https://developers.openai.com/api/docs/guides/fast-mode
  (snapshotted in [`../gpt5_6/docs/fast-mode.md`](../gpt5_6/docs/fast-mode.md) and
  [`../openai_responses/docs/openai-fast-mode.md`](../openai_responses/docs/openai-fast-mode.md))
- https://developers.openai.com/api/reference/resources/responses/methods/create
  (snapshotted in [`../openai_responses/docs/openai-responses-create.md`](../openai_responses/docs/openai-responses-create.md))
- https://developers.openai.com/api/reference/resources/responses/streaming-events
  (excerpted in [`../openai_responses/docs/openai-responses-streaming-events.md`](../openai_responses/docs/openai-responses-streaming-events.md))

## GPT-6.1 Sol (added 2026-09-30)

`gpt-6.1-sol` speaks the same Responses contract. Probed live on 2026-09-30: a tool call streams as a `function_call` item, `reasoning.effort` `none` returns 400 `Unsupported value: 'none' is not supported with the 'gpt-6.1-sol' model`, `low` to `max` and `service_tier: "priority"` are accepted, and image input works.

## GPT-6 Luna (added 2026-10-14)

[`gpt-6-luna`](docs/gpt-6-luna.md) uses the same Responses wire format, with text and image input,
a 1,050,000-token context and up to 128,000 output tokens. It accepts `none`, `low`, `medium`,
`high`, `xhigh` and `max`; unlike Astra and GPT-6.1 Sol, `ThinkingLevel.NONE` stays `none`.
A live streaming tool call, tool-result replay without provider item ids, and a `none` request
completed on 2026-10-14. Standard prices per million tokens are $0.10 input, $0.01 cache read,
$0.125 cache write and $0.50 output. Above 272K input, input/cache rates double and output is 1.5x.

Source: https://developers.openai.com/api/docs/models/gpt-6-luna

## GPT-6.1 Terra (added 2026-11-02)

[`gpt-6.1-terra`](docs/gpt-6.1-terra.md) is the fast, efficient model of the generation, for visual
reasoning, precise computer use and writing. It takes text and image input and returns text, with a
1,050,000-token context, at most 922,000 input tokens, up to 128,000 output tokens and a June 1,
2026 knowledge cutoff. `reasoning.effort` takes `none`, `low`, `medium` (the default), `high`,
`xhigh` and `max`; tool calling needs the Responses API, and Chat Completions serves it without
tools. Standard prices per million tokens are $1 input, $0.05 cached input, $1.25 cache write
(30-minute lifetime; $2.50 for 12 hours) and $5 output; above 272K input tokens, input and cache
rates double and output is 1.5x. Fast mode costs 2x Standard and works with EU data residency;
Batch and Flex cost half. Ultrafast mode does not cover Terra.

Probed live on 2026-11-02 (captures under `api_captures/gpt6_1_terra/`):

- The stream is the GPT-6.1 Sol stream: reasoning summaries on
  `response.reasoning_summary_text.delta`, a reasoning item with `content: []`, `summary` and
  `encrypted_content` (again a different ciphertext on `added` and `done`), `function_call` items,
  and assistant messages with `phase: "final_answer"`. The response echoes
  `reasoning.context: "all_turns"`. At `medium` a simple tool call spends no reasoning tokens
  and has no reasoning item.
- `none`, `low`, `medium`, `high`, `xhigh` and `max` are accepted; `minimal` returns 400
  `Unsupported value: 'minimal' is not supported with the 'gpt-6.1-terra' model. Supported values
  are: 'none', 'low', 'medium', 'high', 'xhigh', and 'max'.` `none` works with tools, with a forced
  `tool_choice` and with `reasoning.summary`.
- Replay: a reasoning item without its `summary` key returns 400
  `Missing required parameter: 'input[1].summary'`. One with `summary` and `encrypted_content`
  and no `id` is accepted with the reasoning intact (the same prompt tokens as replaying the item
  whole, and no new reasoning). Without `encrypted_content`, or with only an `id` under
  `store: false`, the API accepts the item but drops the reasoning, and the model reasons again.
  An assistant message is accepted with or without `phase`.
- `service_tier: "priority"` and `"fast"` are accepted and echoed as `"fast"`.
- `tool_choice` `"required"`, `{"type": "function", "name": ...}` and
  `{"type": "allowed_tools", "mode": "required", "tools": [...]}` force a call; an allowed-tools
  object without `type` returns 400 `Missing required parameter: 'tool_choice.type'`.
- An image needing more than 30,000 patches at its own size (6000 x 6000, 35,344 patches) is
  refused with 400 when `detail` is omitted, `auto` or `original`, and read at `high` or `low`.
  GPT-6 Astra, GPT-6.1 Sol and GPT-6 Luna refuse the same image without `detail`.
- `prompt_cache_options: {"ttl": "12h"}` is accepted on the Responses API by GPT-6.1 Terra, GPT-6
  Luna and GPT-5.6 Luna, although the API reference still lists `"30m"` as the only `ttl` (the
  prompt-caching guide documents `"12h"`). The usage then reports the write under
  `input_tokens_details.cache_write_tokens_details.ttl_12h_tokens`, and the same request again reads
  it as `cached_tokens`. GPT-5.5 refuses the field (400 `prompt_cache_options is not supported on
  this model`), OpenAI's Chat Completions refuses `"12h"` (400 `Supported values are: '30m'`),
  OpenRouter's Responses API refuses the field, and its Chat Completions drops the `ttl` and bills
  the 30-minute write rate.

## GPT-6.2 Astra and GPT-6.2 Sol (added 2026-11-18)

[`gpt-6.2-astra`](docs/gpt-6.2-astra.md) and [`gpt-6.2-sol`](docs/gpt-6.2-sol.md) take text and
image input and return text, with a 1,050,000-token context, at most 922,000 input tokens and up
to 128,000 output tokens; knowledge cutoffs are May 18, 2026 (Astra) and June 1, 2026 (Sol).
Standard prices per million tokens are $8 input, $0.40 cached input, $10 cache write and $40 output
for Astra, and $2, $0.10, $2.50 and $10 for Sol; cache reads are 0.05x input, and above 272K input
tokens input and cache rates double and output is 1.5x. Starting with GPT-6.2 the API drops
reasoning items when the conversation's prefix, the model, the end user or the organization
changes mid-conversation ([latest-model.md](docs/latest-model.md)).

Probed live on 2026-11-18 through the Responses API with `store: false` (captures and probe
outcomes under `api_captures/openai_responses/gpt-6.2-astra/`, `gpt-6.2-sol/` and
`gpt-6.2-probes.json`):

- The stream is the GPT-6.1 stream: `response.reasoning_summary_text.delta` for the summary, a
  reasoning item whose `encrypted_content` on `response.output_item.added` (1,400 characters) differs
  from the one on `response.output_item.done`, `function_call` items with
  `response.function_call_arguments.delta`, and messages with `phase: "final_answer"`. No event
  outside the set the shared client handles appeared. A simple tool call at `medium` or `high`
  spends no reasoning tokens and has no reasoning item; a counting question at `high` has one.
- `reasoning.effort` `low`, `medium`, `high`, `xhigh` and `max` are accepted; `none` and `minimal`
  return 400 `Unsupported value: 'none' is not supported with the 'gpt-6.2-astra' model. Supported
  values are: 'low', 'medium', 'high', 'xhigh', and 'max'.` (the same for Sol). OpenRouter's
  Responses API answers `none` with 400 `Reasoning is mandatory for this endpoint and cannot be
  disabled.`
- Replay: a reasoning item without its `summary` key returns 400
  `Missing required parameter: 'input[1].summary'`. One without its `id` and `status` is accepted,
  and so are one without `encrypted_content` and a turn without the reasoning item.
- `temperature` returns 400 `Unsupported parameter: 'temperature' is not supported with this
  model.` `prompt_cache_options: {"ttl": "12h"}` and the `allowed_tools` `tool_choice` with its
  `type` are accepted; `service_tier: "priority"` is echoed as `"fast"`. The usage carries
  `input_tokens_details.cache_write_tokens_details` with `ttl_12h_tokens` and `ttl_30m_tokens`.
- A 6000 x 6000 image (35,344 patches at its own size) without `detail` returns 400 `The image you
  provided requires 35344 patches after processing, exceeding the limit of 30000.`; at `high` it is
  read, for 3,016 input tokens.

The openai-official client serves both as GPT-6 models: `none` runs at `low`, `prompt_caching`
`enhance` sends the 12-hour lifetime, and an oversize image is sent at `high`.

## GPT-6.3 Astra (added 2026-12-11)

[`gpt-6.3-astra`](docs/gpt-6.3-astra.md) takes text, image and audio input and returns text, with a
1,050,000-token context, at most 922,000 input tokens, up to 128,000 output tokens and a May 18, 2026
knowledge cutoff. Standard short-context prices per million tokens are $8 input, $0.40 cached input,
$10 cache write ($20 for 12 hours) and $40 output, the GPT-6.2 Astra prices; above 272K input tokens
input is $16, cached input $0.80, cache writes $20 ($40) and output $60. Audio input costs $8 and
$0.40 cached ([pricing.md](docs/pricing.md), "Audio understanding"), billed at 1,200 input tokens per
minute ([audio-understanding.md](docs/audio-understanding.md)). It supports Fast mode, not Ultrafast
mode, and not `reasoning.mode: "pro"` ([latest-model.md](docs/latest-model.md)).
`reasoning.effort` takes `low`, `medium`, `high`, `xhigh` and `max` ([reasoning.md](docs/reasoning.md));
OpenRouter's `GET /api/v1/models` lists the same five efforts for `openai/gpt-6.3-astra`, reasoning
as mandatory, and the same prices on its default OpenAI endpoint (no discount; its `openai/fast`
endpoint is the priority tier at twice the rate). OpenRouter lists no Pro variant of GPT-6.3 Astra.

The model was not probed live on 2026-12-11: no OpenAI key was available, and OpenRouter answered
every routed call for `openai/gpt-6.3-astra` from the test host with 403 "This model is not available
in your region"; the facts above are the documentation's. The openai-official client and the `gpt`
plugin of openai-responses serve it as a GPT-6 model by the `gpt-6` marker: `none` runs at `low`,
`prompt_caching` `enhance` sends the 12-hour lifetime, and an oversize image is sent at `high`.
Persistent reasoning and the video understanding tool are not sent.

Audio goes out as an `inline_data` item with an `audio/*` MIME type in a user message. openai-official
sends OpenAI's part, `{"type": "input_audio", "audio_url": "data:<type>;base64,<data>"}`, for WAV, MP3,
M4A, WebM and Ogg ([audio-understanding.md](docs/audio-understanding.md); raw PCM, which needs
`format.sample_rate`, is refused). OpenRouter takes another shape,
`{"type": "input_audio", "input_audio": {"data": <base64>, "format": "wav" | "mp3"}}`, and its request
validator answers `audio_url`, Ogg and M4A with 400 "Invalid Responses API request" before routing
(checked 2026-12-11; WAV and MP3 passed the validator and met the region 403), so the `openrouter`
plugin of openai-responses rewrites the part and refuses other formats. Audio on any other GPT model,
or in an assistant message, is refused. The usage documents no audio count
(`input_tokens_details` holds `cached_tokens` and the cache-write counts), so audio tokens land in the
text bucket unless a server reports `input_tokens_details.audio_tokens`.
