# Data Models

MMSP uses `UniConfig`, `UniMessage`, and `UniEvent` to represent request options, conversation history, and streamed outputs across providers.

## UniConfig

`UniConfig` is the request config for `streaming_response` and `streaming_response_stateful`. All fields are optional.

```python
config = {
    "max_tokens": 1024,
    "temperature": 1.0,
    "tools": [{
        "name": "get_weather",
        "description": "Get weather.",
        "parameters": {
            "type": "object",
            "properties": {"location": {"type": "string", "description": "City name."}},
            "required": ["location"],
        },
    }],
    "tool_choice": "auto",
    "thinking_summary": True,
    "thinking_level": "high",
    "system_prompt": "You are helpful.",
    "prompt_caching": "enable",
    "session_id": "8d2f0c4e-7a1b-4c3d-9e5f-0a1b2c3d4e5f",
    "image_config": {"aspect_ratio": "4:3", "resolution": "1K"},
    "video_config": {"aspect_ratio": "9:16", "resolution": "720p", "duration": 8},
    "tts_config": [{"voice": "Kore"}],
    "embedding_config": {"dimensions": 768},
    "webtool_config": {"count": 5},
    "trace_id": "agent1/conversation_001",
}
```

Fields:

- `max_tokens` (`int`): Output token limit.
- `temperature` (`float`): Sampling temperature; support varies by model.
- `tools` (`list[ToolSchema]`): Tools with `name`, `description`, and optional JSON Schema `parameters`.
- `thinking_summary` (`bool`): Request a thinking summary when supported; whether a model returns one is model-dependent (gemini-3.8-flash and gemini-3.1-pro do).
- `thinking_level` (`ThinkingLevel`): `none`, `low`, `medium`, `high`, `xhigh`, or `max`. On `openai-chat`, an explicit level sets `reasoning_effort`. A matching registry entry allows only the levels in its `thinking.levels` and omits the field for any other level. Without a matching entry, check that the endpoint accepts the field. Omit `thinking_level` to use its default. Mistral and the vLLM adapter have [separate mappings](https://mmsp.penguin.ooo/docs/configuration/#thinking_level).
- `tool_choice` (`ToolChoice`) accepts `auto`, `required`, `none` or a list of tool names, depending on the model. On `anthropic-official`, `"required"` and a list of names raise `UnsupportedParameterError` for Claude Opus 5.6, Sonnet 5.6, Opus 5.5, Sonnet 5.5, Haiku 5.5 and Fable 5.1.
- `system_prompt` (`str`): System instruction text.
- `prompt_caching` (`PromptCaching`): `enable`, `disable`, or `enhance`.
- `session_id` (`str`): The conversation the request belongs to. Recommended: one stable id per conversation raises the prompt cache hit rate; clients without a cache key ignore it.
- `image_config` (`ImageConfig`): `aspect_ratio` (`1:1`, `2:3`, `3:2`, `3:4`, `4:3`, `9:16`, `16:9`, `21:9`) and `resolution` (`1K`, `2K`), Gemini's `image_size`; `openai-image` sends them as the `size` of Gemini's table (1:1 is `1024x1024` / `2048x2048`, 16:9 `1376x768` / `2752x1536`), 1K without `resolution`, 1:1 without `aspect_ratio`, no `size` without `image_config`.
- `video_config` (`VideoConfig`): `aspect_ratio`, `resolution` (`360p`, `720p`, `1080p`, `4K`) and `duration` in whole seconds, for Gemini Omni on `google-official` (16:9 or 9:16, 3 to 15 seconds); without it Omni makes 16:9, 720p, 10 seconds. Any other `google-official` model raises on it. On `dashscope-video` it sets the task's `resolution` tier (`360p` as `480P`; `4K` raises), `ratio` (`2:3` and `3:2` raise) and `duration` (2 to 45 seconds on HappyWan); without it DashScope makes 1080P at an adaptive ratio and a duration the model decides.
- `tts_config` (`list[SpeakerConfig]`): Voice config; each item has `voice` and optional `speaker`. With two speakers, write the text as a script with one `Name: line` per turn, each name one of the configured speakers; Gemini 3.8 TTS receives each turn with its speaker as metadata. `openai-speech` and `deepseek-speech` take one entry's `voice`, and none without `tts_config` (except Gemini TTS models on `openai-speech`, which default to `"Kore"`).
- `embedding_config` (`EmbeddingConfig`): Embedding config, currently `dimensions`.
- `webtool_config` (`WebtoolConfig`): Web search config, currently `count`, how many results a search returns (DeepSeek 1–50, Jina 0–20, 10 when unset); a fetch ignores it.
- `trace_id` (`str`): Stable ID for tracer output.

## UniMessage

`UniMessage` is the durable message shape used in history. Every content item in a message is a complete item, typed with a `.done` suffix.

```python
message = {
    "role": "user",
    "content_items": [
        {"type": "text.done", "text": "Hello", "fidelity": {"phase": "commentary"}},
        {"type": "image_url.done", "image_url": "https://example.com/image.jpg"},
        {"type": "inline_data.done", "data": b"...", "mime_type": "image/png", "fidelity": {"signature": "sig"}},
        {"type": "thinking.done", "thinking": "Reasoning", "fidelity": {"signature": "sig"}},
        {"type": "inline_thinking.done", "data": b"...", "mime_type": "image/png", "fidelity": {"signature": "sig"}},
        {"type": "tool_call.done", "name": "get_weather", "arguments": '{"location": "Paris"}', "tool_call_id": "call_1", "fidelity": {"signature": "sig"}},
        {"type": "tool_result.done", "text": "22 C", "tool_call_id": "call_1"},
        {"type": "embedding.done", "embedding": [0.1, 0.2]},
        {"type": "webtool.done", "webdata": [{"title": "DeepSeek", "content": "Summary", "url": "https://www.deepseek.com"}]},
    ],
}
```

Fields:

- `role` (`Role`): `user` or `assistant`.
- `content_items` (`list[ContentItem]`): Message payload.
- `usage_metadata` (`UsageMetadata | None`): Optional token counts on completed assistant messages.
- `finish_reason` (`FinishReason | None`): `stop`, `length`, `tool_call`, `unknown`, or `None`.
- `created_at` (`int`): Unix milliseconds.

Content items (`ContentItem`):

- `text.done`: Text; may carry `fidelity`.
- `image_url.done`: Image URL or data URI.
- `inline_data.done`: Inline media bytes with MIME type; may carry `fidelity`.
- `thinking.done`: Text reasoning content; may carry `fidelity`.
- `inline_thinking.done`: Binary reasoning artifact; may carry `fidelity`.
- `tool_call.done`: Complete model tool request with `name`, `arguments` as the JSON text of an object, exactly as the model wrote it, `tool_call_id`, and optional `fidelity`.
- `tool_result.done`: Tool output text for a `tool_call_id`; may include image URLs.
- `embedding.done`: Numeric embedding vector.
- `webtool.done`: `webdata`, a list of `WebData` (`title`, `content`, `url`): a search's results in rank order, each summary as `content` (`[]` when it found nothing), or the one page a fetch read, its Markdown as `content`.

`fidelity` is an arbitrary JSON object of wire-level data the client recorded to reproduce the original message on replay — thinking signatures, phase labels, the upstream reasoning field name, and the like. It is opaque: pass it back unchanged, never modify or drop it.

### Legacy item types

Messages saved before 0.5.0 use item types without the suffix (`text`, `tool_call`, …). Until 0.6.0 MMSP still accepts them and converts them to the `.done` types, dropping stray `partial_tool_call` items and emitting one `FutureWarning` per process. The conversion applies to request messages, the stateful message, `set_history`, and trace files loaded by the tracer; output always uses the new types. To migrate stored data, call `normalize_legacy_messages(messages)`: it returns converted copies and leaves current messages untouched. The conversion is removed in 0.6.0.

## UniEvent

`UniEvent` is the one event shape. A stream yields `delta` events while the response is running, then exactly one `stop` event.

```python
delta_event = {
    "role": "assistant",
    "event_type": "delta",
    "content_items": [{"type": "text.delta", "text": "Hel"}],
    "usage_metadata": None,
    "finish_reason": None,
    "created_at": 1694502400000,
}

stop_event = {
    "role": "assistant",
    "event_type": "stop",
    "content_items": [],
    "usage_metadata": {
        "cached_tokens": {"text": 0, "image": 0, "video": 0, "audio": 0, "tool": 0},
        "prompt_tokens": {"text": 10, "image": 0, "video": 0, "audio": 0, "tool": 0},
        "thoughts_tokens": None,
        "response_tokens": {"text": 5, "image": 0, "video": 0, "audio": 0, "tool": 0},
    },
    "finish_reason": "stop",
    "created_at": 1694502400100,
}
```

Fields:

- `role` (`Role`): `assistant`.
- `event_type` (`EventType`): `delta` while the response is running; `stop` once it has finished.
- `content_items` (`list[EventContentItem]`): Exactly one `.delta` or `.done` item on a `delta` event; empty on the `stop` event.
- `usage_metadata` (`UsageMetadata | None`): `None` on `delta` events; on the `stop` event, the request's billed counts: `cached_tokens`, `prompt_tokens`, `thoughts_tokens`, `response_tokens`.
  Each bucket is a `ModalityCounts` (`{"text", "image", "video", "audio", "tool"}`, all five always present) or `None` when the endpoint reports nothing for it: media tokens in their own keys where the provider breaks the count down, the remainder of a chat total in `text`, thinking in `thoughts_tokens["text"]`, and in `tool`, held only by `response_tokens`, the calls billed one by one (server-side tool calls, per-request endpoints).
  Token math: `sum_modality_counts(bucket)` is `text + image + video + audio` (no `tool`, `None` as `0`); `input = sum(cached_tokens) + sum(prompt_tokens)`; `output = sum(thoughts_tokens) + sum(response_tokens)`; `add_modality_counts(a, b)` adds two buckets key by key.
  Non-chat and multimodal endpoints report their billed units in the same buckets, and every entry of `list_supported_models()` prices them in `pricing`: `prompt_tokens`, `response_tokens` and the optional `cached_tokens`, each a `ModalityPrices` (`text`, `image`, `video`, `audio` per 1M tokens, `tool` per call). A token modality without a price of its own takes the set's `text` price, a cache hit without a cached price the prompt price, and `tool` never falls back; thinking has no price of its own and is billed with `response_tokens`. `compute_cost(usage, pricing)` estimates the cost using the matching model, endpoint and client. Apply the following formula, treating missing counts and prices still absent after fallback as zero: per modality `(cached * P(cached) + prompt * P(prompt) + (thoughts + response) * P(response)) / 1_000_000`, plus `response_tokens.tool * pricing["response_tokens"]["tool"]`. Only a web tool prices a call: a chat or image model's server-side search calls (Anthropic's web search, Gemini's grounding) are counted in `tool` but have no price, so they add nothing.
  - **Image generation** (`google-official`, `google-genai`, `openai-image`, `gpt-image-*`): `prompt_tokens` reports the input, `response_tokens.image` the image tokens, and thinking and text go to `thoughts_tokens.text` and `response_tokens.text` (`gemini-nano-banana-2.1`: `response_tokens` `{"text": 7.5, "image": 30}` per 1M). Per-image models (`openai-image` on TokenDance, OpenRouter `bytedance-seed/seedream-*`) count `1,000` `response_tokens.image` per image, priced at the image price × 1,000 on `response_tokens.image`; OpenRouter's Seedream also counts `1,000` `prompt_tokens.image` per reference image sent, priced at the reference price × 1,000 (`bytedance-seed/seedream-5-5`: $8 per 1M).
  - **Video generation** (`gemini-omni-1.2-flash` on `google-official`): input at $1.50 per 1M, thinking and text output in `text` ($9 per 1M), video in `response_tokens.video` (5,792 tokens/s at 720p, $12 per 1M).
  - **Video generation billed by the second** (`dashscope-video`): `1,000` `response_tokens.video` per second of output video, `prompt_tokens` all `0`; the price is the 1080P rate per second × 1,000 (¥828 per 1M on TokenDance's `happywan`).
  - **Speech synthesis** (`openai-speech`, `deepseek-speech`, Gemini TTS): `openai-speech` records the UTF-8 byte length of the input text in `prompt_tokens.text` (`response_tokens.audio=0`, except Gemini TTS: `ceil(audio seconds * 25)`), priced per 1M bytes; `deepseek-speech` (`deepseek-tts`) records billed characters in `prompt_tokens.text` (each Han/CJK ideograph = 2, other = 1), priced per 1M characters; Gemini TTS on `google-official`/`google-genai` reports text `prompt_tokens` and audio `response_tokens`, priced on `response_tokens.audio` ($18 per 1M on `gemini-3.8-flash-tts`).
  - **Speech recognition** (`openai-transcription`, `deepseek-transcription`, `gpt-transcribe`, `deepseek-asr`): `prompt_tokens.audio` records audio duration in whole seconds rounded up (`math.ceil(seconds)` or `math.ceil(duration_ms / 1000)`), and `pricing["prompt_tokens"]["audio"]` is the price per 1M seconds.
  - **Embeddings & Web tools**: `prompt_tokens.text` records reported input tokens (`openai-embedding`, Gemini embedding; `response_tokens` `{"text": 0}`) or Jina billed tokens (`jina-webtool`: 10,000 per search, page tokens per fetch); per-request `deepseek-webtool` (`deepseek-search`, `deepseek-fetch`) counts each billed request in `response_tokens.tool`, priced per call (¥0.005). Missing `prompt_tokens` on `gemini-embedding-2` via `google-official` gives an estimate of zero even if the provider charges for the request.
- `finish_reason` (`FinishReason | None`): `None` on `delta` events; `stop`, `length`, `tool_call`, or `unknown` on the `stop` event.
- `created_at` (`int`): Unix milliseconds.

Delta items (`DeltaContentItem`, events only):

- `text.delta`: A `text` fragment; may carry `fidelity`.
- `thinking.delta`: A `thinking` fragment; may carry `fidelity`.
- `inline_data.delta`: A chunk of `data` bytes with `mime_type`; may carry `fidelity`.
- `inline_thinking.delta`: A chunk of binary reasoning bytes with `mime_type`; may carry `fidelity`.
- `tool_call.delta`: A raw JSON string fragment of `arguments`; `name` and `tool_call_id` are non-empty on the first fragment of a call and `""` afterwards; may carry `fidelity`.
- `embedding.delta`: An embedding vector.
- `webtool.delta`: One request's whole `webdata`.

`image_url` and `tool_result` are input-only and have no delta form.

## Streaming Protocol

Every client streams by the same grammar:

```text
stream := delta_event* stop_event
items  := group*                     the items of the delta events, one per event, in order
group  := K.delta+ K.done            K = text | thinking | tool_call | inline_data | inline_thinking | embedding | webtool
```

- **One item per delta event.** Taken in order, the items of the `delta` events form groups: one or more `K.delta` fragments, then one `K.done` holding the complete item — the concatenated text, thinking, or bytes; the parsed tool call; the vector; the pages.
- **The `.done` items are the message.** In stream order, with the `stop` event's `usage_metadata` and `finish_reason`, they form the assistant message that `streaming_response_stateful` records in history.
- **Groups never interleave.** A group's `.done` arrives before the next group's first `.delta`, so every fragment belongs to the group currently open and no id is needed to attribute it.
- **`stop` is always last.** It arrives exactly once, carries no content items, and always carries non-null `usage_metadata` and `finish_reason`. While events are `delta`, the response is still running; after `stop`, it has finished and nothing follows. Read usage from the `stop` event; do not add it up across events.
- **Fidelity appears at most once per item.** Within a group at most one `.delta` carries a non-empty `fidelity`, and it equals the `.done` item's `fidelity`; when no fragment carries one, neither does the `.done` item. That fragment may be otherwise empty, such as a thinking signature arriving after the thinking text.

A Claude turn that thinks, then calls a tool, streams these items:

```text
delta  thinking.delta   thinking="Let me"
delta  thinking.delta   thinking=" check"
delta  thinking.delta   thinking=""  fidelity={"signature": "..."}
delta  thinking.done    thinking="Let me check"  fidelity={"signature": "..."}
delta  tool_call.delta  name="get_weather"  tool_call_id="toolu_1"  arguments=""
delta  tool_call.delta  name=""  tool_call_id=""  arguments="{\"location\": "
delta  tool_call.delta  name=""  tool_call_id=""  arguments="\"Paris\"}"
delta  tool_call.done   name="get_weather"  tool_call_id="toolu_1"  arguments="{\"location\": \"Paris\"}"
stop   usage_metadata={...}  finish_reason="tool_call"
```

### Tool calls

- The first `tool_call.delta` of a call carries non-empty `name` and `tool_call_id`, and its `arguments` is a JSON string fragment (often `""`). Later fragments carry only `arguments`.
- `tool_call.done` carries `name`, `tool_call_id`, and the whole `arguments` string, the JSON text the model wrote; MMSP never parses and re-serializes it, so large integers and long decimals keep every digit. Parse it (`json.loads` / `JSON.parse`) to run the tool. Read tool calls from `tool_call.done` items; treat `tool_call.delta` fragments as live progress only. Send each tool result back with the exact `tool_call_id` from its `tool_call.done`.
- `minimax-official` reads each call from the server's completed output item rather than from the argument deltas, so its calls stream as a single `tool_call.delta` carrying the name, id, and whole arguments string, then the `tool_call.done`. The rules above apply unchanged.
- The final arguments must parse to a JSON object. If the streamed JSON is malformed, truncated, or parses to a non-object value such as an array, MMSP raises `ToolCallArgumentParseError` in place of the `tool_call.done`, so a tool is never executed from partial arguments.

## Errors

Errors raised by MMSP inherit `MMSPError`, a `ValueError` subclass. A stream ends either with its `stop` event or with an exception, never both:

- `ToolCallArgumentParseError` — streamed tool-call arguments were malformed or not a JSON object. It carries `client`, `tool_name`, `tool_call_id`, `raw_arguments_length`, and `raw_arguments_preview` so the caller can log the bad model output and retry or re-prompt.
- `EmptyResponseError` — the response finished with thinking content only, which fails with a 400 error when sent back on the next turn. It is raised instead of the `stop` event, leaves the stateful history unchanged, and carries `client`, `finish_reason`, and `usage_metadata` so the tokens of the rejected response can still be accounted for.
- `IncompleteStreamError` — the provider's stream ended before its usage or its finish reason arrived: it was cut short, so retry the request. It is raised instead of the `stop` event, after the items that did arrive, leaves the stateful history unchanged, and carries `client`, `missing` (`usage_metadata`, `finish_reason`, or both), and the `finish_reason` and `usage_metadata` that did arrive.
- `StreamProtocolError` — a client produced a stream that breaks the protocol above. It reports a bug in MMSP rather than in the model output, is raised whether or not `MMSP_DEBUG` is set, and carries `client`.
- `UpstreamError` — raised by the `mmsp` client for anything its MMSP server reported: the server refused the request (a wrong key, a model not in its table, a malformed body) or the server's client raised an error. It carries `client`, `status` (the HTTP status of a refusal, else the upstream's own when the error names one), `error_type` (the server-side class name, such as `EmptyResponseError`), and `error`, the error object as the server sent it, with that error's fields.
- `ApiKeyRequiredError` — raised by the constructor for a `base_url` passed without an `api_key` that is not the client's default endpoint (see `api.md`). It carries `client`, `client_type`, `api_key_env`, `base_url_env`, and `base_url`.
