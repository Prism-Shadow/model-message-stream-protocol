---
description: UniConfig, the options of a request, and what each client sends for them. Every field is optional.
---

`UniConfig` is the second argument of both streaming methods. Pass an empty object to take the defaults.

```json
{
  "max_tokens": 1024,
  "temperature": 1.0,
  "system_prompt": "You are a helpful assistant.",
  "tools": [
    {
      "name": "get_weather",
      "description": "Gets the current weather for a given location.",
      "parameters": {
        "type": "object",
        "properties": {"location": {"type": "string", "description": "The city name"}},
        "required": ["location"]
      }
    }
  ],
  "tool_choice": "auto",
  "thinking_level": "high",
  "thinking_summary": true,
  "prompt_caching": "enable",
  "session_id": "8d2f0c4e-7a1b-4c3d-9e5f-0a1b2c3d4e5f",
  "fast_mode": false,
  "image_config": {"aspect_ratio": "4:3", "resolution": "1K"},
  "video_config": {"aspect_ratio": "9:16", "resolution": "720p", "duration": 8},
  "tts_config": [{"voice": "Kore"}],
  "embedding_config": {"dimensions": 768},
  "webtool_config": {"count": 5},
  "trace_id": "agent1/conversation_001"
}
```

## Fields

| Field | Type | Meaning |
| --- | --- | --- |
| `max_tokens` | integer | The limit on output tokens. |
| `temperature` | number | The sampling temperature. |
| `system_prompt` | string | The system instruction. |
| `tools` | list | The tools the model may call: `name`, `description`, and `parameters` as a JSON Schema. |
| `tool_choice` | `"auto"`, `"required"`, `"none"`, or a list of tool names | Which tools the model may or must call. |
| `thinking_level` | `"none"`, `"low"`, `"medium"`, `"high"`, `"xhigh"`, `"max"` | How much the model thinks. |
| `thinking_summary` | boolean | Ask for a summary of the thinking. Whether one comes back depends on the model. |
| `prompt_caching` | `"enable"`, `"disable"`, `"enhance"` | How the prompt is cached. |
| `session_id` | string | The conversation the request belongs to. Recommended: one stable id per conversation raises the prompt cache hit rate. |
| `fast_mode` | boolean | Ask for the provider's faster tier. |
| `image_config` | object | For image output, Gemini's and `openai-image`'s: `aspect_ratio` (`1:1`, `2:3`, `3:2`, `3:4`, `4:3`, `9:16`, `16:9`, `21:9`) and `resolution` (`1K`, `2K`). |
| `video_config` | object | The output video's `aspect_ratio`, `resolution` and `duration` in whole seconds. [Supported values](#video_config) depend on the model. |
| `tts_config` | list | For speech: one entry per speaker, with `voice` and an optional `speaker`. With two speakers, which Gemini speech takes, the text is a script with one `Name: line` per turn; `openai-speech` takes one. |
| `embedding_config` | object | For embeddings: `dimensions`, the size of the vector. |
| `webtool_config` | object | For web search: `count`, how many results a search returns. |
| `trace_id` | string | Saves the turn under this id. See [Tracer and playground](/docs/tracing/). |

## Values a model rejects

A value a client cannot send raises `UnsupportedParameterError` before the request goes out, naming the client and the parameter. A key a client has no use for is ignored. The tables below give both, per client.

`thinking_level` never raises. Where a model cannot turn thinking off, `"none"` asks for the least of it: the lowest effort on Claude Opus 5.5, Sonnet 5.5, Fable 5 and Fable 5.1, GPT-6 Astra, GPT-6.1 Sol, GPT-6.2 Astra, GPT-6.2 Sol and GPT-6.3 Astra, GPT-5.4 Pro and GPT-5.5 Pro (`medium`), MiniMax-M4, MiniMax-M3.1-Flash, GLM-5.4 and GLM-5.3; thinking as at any level on Kimi K2.7 Code; on Gemini, the lowest level the model takes other than `minimal`, which still thinks and is not sent. GPT-6 Luna, GPT-6.1 Terra, Kimi K3 and Kimi K3.1 Pro take `"none"` as it is.

## What each client sends

Clients are named by their `client_type` ([Models and endpoints](/docs/models/)); `openai-official` serves the `text-embedding-*` models through `openai-embedding`, the `gpt-image-*` models through `openai-image`, and `gpt-transcribe` through `openai-transcription`, and `deepseek-official` serves `deepseek-search` and `deepseek-fetch` through `deepseek-webtool`, `deepseek-tts` through `deepseek-speech` and `deepseek-asr` through `deepseek-transcription`. The media clients, `openai-image`, `openai-speech`, `openai-transcription`, `deepseek-speech` and `deepseek-transcription`, send nothing but the model (the DeepSeek ones name none), the prompt, input or file, and `image_config` or `tts_config`; `deepseek-speech` also asks for `format: "pcm"`. `dashscope-video` sends the model, the prompt and the references as `input`, and `video_config` as `parameters`. The web tool clients, `deepseek-webtool` and `jina-webtool`, tell a search from a fetch by the `-search` or `-fetch` in the id. On both Google clients, a speech model is one whose id contains `tts` and an embedding model one whose id contains `embedding`; on `google-official`, Gemini Omni is a model whose id contains `gemini-omni`. The `mmsp` client sends the configuration unchanged, and the server applies it through the model's own client, so that client's rows hold.

### `max_tokens`

| Client | Sent as |
| --- | --- |
| `anthropic-official`, `ant-messages` | `max_tokens`; 64000 when not set, because the Messages API requires it |
| `zai-official` | `max_tokens` |
| `openai-official`, `openai-responses`, `deepseek-official`, `minimax-official`, `google-official`, `google-genai` | `max_output_tokens`, speech models included |
| Gemini Omni on `google-official` | not sent: the video's own tokens count against the limit (57,920 for the default video), so a limit sized for text fails after the video is made |
| `openai-chat`, `openai-chat-vllm-adapter`, `moonshot-official` | `max_completion_tokens` |
| `openai-embedding`, `deepseek-webtool`, `jina-webtool`, the media clients, Gemini embedding models | ignored |

### `temperature`

| Client | Sent as |
| --- | --- |
| `ant-messages`, `openai-responses`, `openai-chat`, `openai-chat-vllm-adapter`, `zai-official` | `temperature`, as given |
| `minimax-official` | `temperature` from 0 to 1; outside that range it raises |
| `anthropic-official`, `openai-official`, `deepseek-official`, `moonshot-official` | nothing for 1.0; any other value raises |
| `google-official`, `google-genai` | any value raises, speech models included |
| `openai-embedding`, `deepseek-webtool`, `jina-webtool`, the media clients, Gemini embedding models | ignored |

### `system_prompt`

| Client | Sent as |
| --- | --- |
| `anthropic-official`, `ant-messages` | `system` |
| `openai-official`, `openai-responses`, `deepseek-official`, `minimax-official` | `instructions` |
| `google-official`, `google-genai` | `system_instruction`; ignored by speech models |
| `openai-chat`, `openai-chat-vllm-adapter`, `moonshot-official`, `zai-official` | a first message with the role `system`; nothing for an empty string |
| `openai-embedding`, `deepseek-webtool`, `jina-webtool`, the media clients, Gemini embedding models | ignored |

### `tools`

| Client | Sent as |
| --- | --- |
| `anthropic-official`, `ant-messages` | `tools`, with `parameters` as `input_schema` |
| `openai-official`, `openai-responses`, `deepseek-official`, `minimax-official`, `google-official` | `tools`, each with `type: "function"` |
| `openai-chat`, `openai-chat-vllm-adapter`, `moonshot-official`, `zai-official` | `tools`, each as the `function` of a `type: "function"` tool |
| `google-genai` | one tool of `function_declarations` |
| Gemini Omni on `google-official` | raises |
| `openai-embedding`, `deepseek-webtool`, `jina-webtool`, the media clients, Gemini speech and embedding models | ignored |

### `tool_choice`

A cell is the value sent: the `type` on the Anthropic clients, the function calling `mode` on `google-genai`.

| Client | `"auto"` | `"none"` | `"required"` | A list of names |
| --- | --- | --- | --- | --- |
| `anthropic-official` | `auto` | `none` | `any` | `any` with the `name`; one name only |
| `ant-messages` | `auto` | `none` | `any` | `tool` with the `name`; one name only |
| `openai-official`, `openai-responses` | `auto` | `none` | `required` | `allowed_tools` with `mode: "required"` |
| `openai-chat`, `openai-chat-vllm-adapter` | `auto` | `none` | `required` | `allowed_tools` with `mode: "auto"` |
| `google-official` | `auto` | `none` | `any` | `allowed_tools` with `mode: "any"` |
| `google-genai` | `AUTO` | `NONE` | `ANY` | `ANY` with `allowed_function_names` |
| `moonshot-official` | `auto` | `none` | `required` on Kimi K3 and K3.1 Pro; raises on Kimi K2 | raises |
| `deepseek-official` | `auto` | `none` | raises | raises |
| `minimax-official` | `auto` | `none`; raises on MiniMax-M4 and MiniMax-M3.1-Flash | raises | raises |
| `zai-official` | `auto` | raises | raises | raises |

Claude Opus 5.5, Sonnet 5.5, Haiku 5.5 and Fable 5.1 cannot be forced to call a tool, so `"required"` and a list raise on them. The Google clients send `tool_choice` only with `tools`, and speech models ignore it; Gemini Omni raises on any value. `openai-embedding`, the web tool clients, the media clients and Gemini embedding models ignore it.

### `thinking_level`

Each client sends the level as its protocol's effort: `output_config.effort` with adaptive thinking on the Anthropic clients, `reasoning.effort` on the Responses clients, `reasoning_effort` on Kimi K3 and K3.1 Pro and on GLM-5.2 and later (with thinking enabled), `thinking_level` on Gemini. Kimi K2 and GLM before 5.2 get a thinking type instead; `disabled` is a thinking type too. `openai-chat` sends the level as `reasoning_effort` under its own name, and nothing without a level, so the endpoint runs its default; to a model and endpoint with a catalog entry it sends only the levels the entry lists, and on Mistral's endpoint only to a model Mistral's model list says reasons. A gateway (`openai-responses`, `ant-messages`) sends `low` for `none` where the model's vendor cannot turn thinking off. The first row that matches applies.

| Client and model | `none` | `low` | `medium` | `high` | `xhigh` | `max` |
| --- | --- | --- | --- | --- | --- | --- |
| `anthropic-official`: Claude Sonnet 5.5 | `low` | `low` | `medium` | `high` | `xhigh` | `max` |
| `anthropic-official`: Claude 4.6 | `disabled` | `low` | `medium` | `high` | `high` | `max` |
| `anthropic-official`: Claude 4.5, 4.7, 4.8, Opus 5, Sonnet 5, Haiku 5.5; `ant-messages`: models whose vendor can turn thinking off, and models of no known family | `disabled` | `low` | `medium` | `high` | `xhigh` | `max` |
| `anthropic-official`: Claude Opus 5.5, Fable 5, Fable 5.1, and other Claude models | `low` | `low` | `medium` | `high` | `xhigh` | `max` |
| `ant-messages`: other models | `low` | `low` | `medium` | `high` | `xhigh` | `max` |
| `openai-official`: GPT-5.4 Pro, GPT-5.5 Pro | `medium` | `medium` | `medium` | `high` | `xhigh` | `xhigh` |
| `openai-official`: GPT-5.4 (Mini and Nano too), GPT-5.5 | `none` | `low` | `medium` | `high` | `xhigh` | `xhigh` |
| `openai-official`, `openai-responses`: GPT-5.1 to GPT-5.6 but the Pro models, GPT-6 Luna, GPT-6.1 Terra | `none` | `low` | `medium` | `high` | `xhigh` | `max` |
| `openai-official`: other models, GPT-5 itself included; `openai-responses`: other GPT-6 models | `low` | `low` | `medium` | `high` | `xhigh` | `max` |
| `openai-responses`: models whose vendor can turn thinking off, and models of no known family | `none` | `low` | `medium` | `high` | `xhigh` | `max` |
| `openai-responses`: other models | `low` (`medium` on GPT-5.4 Pro and GPT-5.5 Pro) | `low` | `medium` | `high` | `xhigh` | `max` |
| `openai-chat`: on Mistral's endpoint, a model that reasons | not sent | `low` | `high` | `high` | `xhigh` | `max` |
| `openai-chat`: other models (to a catalog entry's model and endpoint, only the levels it lists) | `none` | `low` | `medium` | `high` | `xhigh` | `max` |
| `deepseek-official` | `none` | `low` | `high` | `high` | `high` | `max` |
| `minimax-official`: MiniMax-M3 | `none` | `low` | `medium` | `high` | `high` | `high` |
| `minimax-official`: MiniMax-M4, MiniMax-M3.1-Flash and other MiniMax models | `low` | `low` | `medium` | `high` | `xhigh` | `max` |
| `moonshot-official`: Kimi K2.7 Code | `enabled` | `enabled` | `enabled` | `enabled` | `enabled` | `enabled` |
| `moonshot-official`: Kimi K2 | `disabled` | `enabled` | `enabled` | `enabled` | `enabled` | `enabled` |
| `moonshot-official`: Kimi K3, Kimi K3.1 Pro, and other Kimi models | `none` | `low` | `high` | `high` | `max` | `max` |
| `zai-official`: GLM-5.2 | `disabled` | `high` | `high` | `high` | `max` | `max` |
| `zai-official`: GLM-4 models, GLM-5 (GLM-5-Turbo and GLM-5V-Turbo too), GLM-5.1 | `disabled` | `enabled` | `enabled` | `enabled` | `enabled` | `enabled` |
| `zai-official`: GLM-5.4, GLM-5.3, GLM-5.3-Flash, and other GLM models | `low` | `low` | `high` | `high` | `max` | `max` |
| `google-official`, `google-genai`: Gemini Omni | `low` | `low` | `high` | `high` | `high` | `high` |
| `google-official`: Gemini 4 Hydrogen, Gemini 4 Neon | `low` | `low` | `medium` | `high` | `xhigh` | `xhigh` |
| `google-official`, `google-genai`: Nano Banana (`gemini-nano-banana-2.1`) | `medium` | `medium` | `medium` | `high` | `high` | `high` |
| `google-official`, `google-genai`: other image models | `high` | `high` | `high` | `high` | `high` | `high` |
| `google-genai`: Gemini 2.5 | not sent | not sent | not sent | not sent | not sent | not sent |
| `google-official`: Gemini 2.5; `google-official`, `google-genai`: Gemini 3 Pro | `low` | `low` | `high` | `high` | `high` | `high` |
| `google-official`, `google-genai`: Gemini 3 Flash, 3.1 Flash-Lite, 3.5 Flash, 3.5 Flash-Lite, 3.6 Flash, Robotics | `low` | `low` | `medium` | `high` | `high` | `high` |
| `google-official`, `google-genai`: other Gemini models | `low` | `low` | `medium` | `high` | `high` | `high` |

`openai-chat-vllm-adapter` sends no `reasoning_effort`. It sets the switch the served model's chat template reads, as `chat_template_kwargs`:

| Served model | `chat_template_kwargs` |
| --- | --- |
| Qwen3.8-27B, Qwen3.8-Flash-Next | `enable_thinking: false` for `none`; `reasoning_effort` `low` and `medium` as given, `xhigh` for `high` and above |
| DeepSeek-V4-Flash-Vision-Exp | nothing for `none`, so no thinking; `thinking: true` with `reasoning_effort` `low` for `low`, `high` for `medium` to `xhigh`, `max` for `max` |
| DeepSeek-V4-Pro, DeepSeek-V4-Flash | the same, but `reasoning_effort` `high` for `low` too |
| Qwen3.6-35B-A3B, Qwen3.5-0.8B, Qwen3.5-9B and any other model | `enable_thinking`: `false` for `none`, `true` otherwise |

`openai-embedding`, the web tool clients, the media clients and Gemini speech and embedding models ignore `thinking_level`.

A model therefore tells apart only some of the six levels. `thinkingInfo(model, clientType)` / `thinking_info(model, client_type)` reads them off the tables above for any model id, and returns `undefined` / `None` where the client sends no level or the same one for all six. Otherwise it returns three fields:

- `levels`: the levels that send something different, from lowest to highest, such as `["none", "low", "high", "max"]` for `deepseek-v4-flash`. A level that collapses with others is listed under the name of the value it sends, else as the lowest of them. `none` is listed only where it turns thinking off.
- `default`: the level a host preselects. It is the level a request without `thinking_level` runs at where the vendor documents one, else the median of `levels` (the higher middle one for an even count). A gateway client (`openai-responses`, `ant-messages`, `openai-chat`, `mmsp`) takes the default the vendor of the model it serves documents, where the model's family is known and the level is listed, so the same model defaults alike on every endpoint. A median is only preselected: a request without a level does not send it.
- `applies_as`: each level not in `levels`, with the listed level it runs as, such as `{"medium": "high", "xhigh": "high"}` on DeepSeek. Where a model cannot turn thinking off, `none` runs as its lowest listed level.

Every catalog entry carries the same object as `thinking` ([Models](/docs/models/)); an `openai-chat` entry lists only the levels its endpoint takes, with the default the endpoint documents, and sends nothing for the others. The `mmsp` client answers for the vendor client a model id's family names, as the MMSP server routes it. Without a client type the model id's family picks the client; `CLIENT_TYPE` is not read. A level outside `levels` is sent as the level it runs as, without an error; with `MMSP_DEBUG` set, the request logs one line, such as `MMSP thinking level xhigh runs as high on deepseek-v4-flash (DeepSeekOfficialClient)`.


### `thinking_summary`

| Client | `true` | `false` |
| --- | --- | --- |
| `anthropic-official`, `ant-messages` | `display: "summarized"` on the thinking block | `display: "omitted"` |
| `openai-official`, `deepseek-official` | `reasoning.summary: "concise"` | nothing |
| `openai-responses` | `reasoning.summary: "concise"` with a `thinking_level`; nothing without one | nothing |
| `google-official` | `thinking_summaries: "auto"` | `thinking_summaries: "none"` |
| `google-genai` | `include_thoughts: true` | `include_thoughts: false` |
| `openai-chat`, `openai-chat-vllm-adapter`, `minimax-official`, `moonshot-official`, `zai-official` | ignored | ignored |

On the Anthropic clients, a summary asked for without a `thinking_level` turns adaptive thinking on; with thinking `disabled`, nothing is sent. `openai-embedding`, the web tool clients, the media clients and Gemini speech and embedding models ignore it.

### `prompt_caching`

| Client | `"enable"` | `"enhance"` | `"disable"` |
| --- | --- | --- | --- |
| `anthropic-official` | `cache_control: {"type": "ephemeral"}`, also when not set | the same with `ttl: "1h"` | nothing |
| `anthropic-official` on Bedrock | the same marker with `ttl: "5m"` on the last block of the last user message, also when not set | the same with `ttl: "1h"` | nothing |
| `moonshot-official` on Kimi K3 and K3.1 Pro | nothing | `prompt_cache_options: {"mode": "implicit", "ttl": "1h"}` | raises |
| `openai-official` on GPT-5.6 and GPT-6 | nothing | `prompt_cache_options: {"ttl": "12h"}` | raises |
| Every other client; `moonshot-official` on Kimi K2; `openai-official` on earlier GPT models | nothing | raises | raises |
| `openai-embedding`, `deepseek-webtool`, `jina-webtool`, the media clients, Gemini embedding models | ignored | ignored | ignored |

On GPT-5.6 and GPT-6 a 12-hour cache write bills at twice the 30-minute write rate, and cache writes count in `prompt_tokens`, which has no separate bucket for them.

### `session_id`

Set one `session_id` per conversation, such as a UUID, and keep it across the conversation's turns. Endpoints that route by it send the conversation back to the machine that holds its cached prefix, which raises the cache hit rate. Clients without such a key ignore it, so it is safe on every request.

| Client | Sent as |
| --- | --- |
| `openai-official`, `openai-responses`, `openai-chat`, `openai-chat-vllm-adapter`, `moonshot-official`, `minimax-official` | `prompt_cache_key`: the id itself up to 64 characters, its SHA-256 hex digest beyond |
| `anthropic-official`, `ant-messages`, `google-official`, `google-genai`, `deepseek-official`, `zai-official`, `openai-embedding`, the media clients | ignored |

An empty string sends nothing.

### `fast_mode`

`false` or not set sends nothing.

| Client | `true` |
| --- | --- |
| `openai-official`, `openai-responses`, `openai-chat`, `openai-chat-vllm-adapter` | `service_tier: "priority"` |
| `google-official` | `service_tier: "priority"`; raises on Gemini Omni |
| `minimax-official` | `service_tier: "priority"` on MiniMax-M3; raises on MiniMax-M4 and MiniMax-M3.1-Flash |
| `ant-messages` | `speed: "fast"` with the beta `fast-mode-2026-02-01` |
| `anthropic-official` | the same; raises on Bedrock and on Claude 4.6, Sonnet 5.5, Haiku 5.5 and Fable 5.1 |
| `google-genai`, `deepseek-official`, `moonshot-official`, `zai-official`, `openai-embedding`, `deepseek-webtool`, `jina-webtool`, the media clients | raises |
| Gemini embedding models | ignored |

### `image_config`

| Client | Sent as |
| --- | --- |
| `google-genai` | `image_config`, with `resolution` as `image_size` |
| `google-official` | `response_format`: a text entry, then an image entry carrying `aspect_ratio`, and `resolution` as `image_size`; raises on Gemini Omni |
| `openai-image` | `size`, from the table below; an `aspect_ratio` alone takes its 1K size, a `resolution` alone 1:1, and no `image_config` sends no `size` |
| Every other client; Gemini speech and embedding models | ignored |

The sizes are Gemini's for each ratio, and every one keeps OpenAI's rules for GPT Image: both sides multiples of 16, 655,360 to 8,294,400 pixels, no edge above 3840, no ratio beyond 3:1. TokenDance's `seedream-5.0-lite` needs at least 3,686,400 pixels and answers a 1K size with its own error.

| `aspect_ratio` | `1K` | `2K` |
| --- | --- | --- |
| `1:1` | `1024x1024` | `2048x2048` |
| `2:3` | `848x1264` | `1696x2528` |
| `3:2` | `1264x848` | `2528x1696` |
| `3:4` | `896x1200` | `1792x2400` |
| `4:3` | `1200x896` | `2400x1792` |
| `9:16` | `768x1376` | `1536x2752` |
| `16:9` | `1376x768` | `2752x1536` |
| `21:9` | `1584x672` | `3168x1344` |

### `video_config`

For `gemini-omni-1.2-flash` and `gemini-omni-1.1-flash` on `google-official`, use `9:16` for portrait video or `16:9` for landscape. You can keep a `3:4` reference image and choose `9:16` for the video. This `UniConfig` requests a six-second portrait video.

```json
{
  "video_config": {
    "aspect_ratio": "9:16",
    "resolution": "720p",
    "duration": 6
  }
}
```

Set `resolution` to `360p`, `720p`, `1080p` or `4K`. Set `duration` to a whole number of seconds from 3 to 15.

| Client | Sent as |
| --- | --- |
| Gemini Omni on `google-official` | `response_format`: one video entry carrying the `aspect_ratio`, the `resolution` (`4K` as `4k`) and the `duration` as `"<n>s"`, each only when given; no `video_config` sends no `response_format`, so Google's defaults hold (16:9, 720p, 10 seconds) |
| `dashscope-video` | the task's `parameters`: `resolution` as DashScope's tier (`360p` as `480P`, `720p` as `720P`, `1080p` as `1080P`; `4K` raises), `aspect_ratio` as `ratio` (`2:3` and `3:2` raise) and `duration` as it is, each only when given; without them DashScope's defaults hold (1080P, an adaptive ratio, a duration the model decides) |
| Other models on `google-official` | raises |
| Every other client | ignored |

MMSP 0.6.1 forwards an invalid ratio to Google, which may return only HTTP 400. With [local validation](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/404), `google-official` raises `UnsupportedParameterError` before fetching a reference image or requesting generation. If `parameter` is `video_config.aspect_ratio`, change the video ratio.

### `tts_config`

Gemini speech models, on both Google clients:

| `tts_config` | Sent as |
| --- | --- |
| Not set | the voice `Kore` |
| One entry | its `voice` |
| Two entries | one voice per `speaker`; an entry without a `speaker` raises. Gemini 3.8 speech models get the script as one part per turn, with the speaker as metadata. |
| Three or more | raises |

`openai-speech` and `deepseek-speech`:

| `tts_config` | Sent as |
| --- | --- |
| Not set | no voice: the endpoint's default voice (`stella` on DeepSeek); Gemini speech models on `openai-speech` are sent the voice `Kore` |
| One entry | its `voice`, as `voice_id` on `deepseek-speech` (`stella` or `tide`) |
| Two or more | raises |

Every other model and client ignores it.

### `embedding_config`

| Client | Sent as |
| --- | --- |
| `openai-embedding` | `dimensions` |
| `google-official`, `google-genai`: embedding models | `output_dimensionality` |
| Every other client and model | ignored |

### `webtool_config`

| Client | `count` sent as |
| --- | --- |
| `deepseek-webtool`: search | `count`, 1 to 50; DeepSeek returns 10 when not set |
| `jina-webtool`: search | `num`, 0 to 20; Jina returns 10 when not set |
| Both web tool clients: fetch | ignored: a fetch reads one page |
| Every other client | ignored |

A search returns each result's summary as its `content`: DeepSeek's `summary`, and Jina's `description`, asked for with `X-Respond-With: no-content`. A fetch returns the page's Markdown.

### `trace_id`

| Client | What it does |
| --- | --- |
| Every client | Saves the turn under this id. |
| `mmsp` | The server saves the turn; the client saves nothing. |

## In Python and TypeScript

The field names are the same in both languages. Both packages export `ThinkingLevel` and `PromptCaching`. Python takes the plain strings as well; TypeScript takes the enum members, such as `ThinkingLevel.HIGH` and `PromptCaching.ENABLE`.
