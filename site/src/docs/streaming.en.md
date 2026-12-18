---
description: UniEvent, and the one grammar every stream follows, whichever provider produced it.
---

A streamed response is a sequence of `UniEvent` objects. There are two kinds: `delta` while the response is running, and `stop` once it has finished.

```json
{
  "role": "assistant",
  "event_type": "delta",
  "content_items": [{"type": "text.delta", "text": "Hel"}],
  "usage_metadata": null,
  "finish_reason": null,
  "created_at": 1694502400000
}
```

```json
{
  "role": "assistant",
  "event_type": "stop",
  "content_items": [],
  "usage_metadata": {
    "cached_tokens": {"text": 0, "image": 0, "video": 0, "audio": 0, "tool": 0},
    "prompt_tokens": {"text": 10, "image": 0, "video": 0, "audio": 0, "tool": 0},
    "thoughts_tokens": null,
    "response_tokens": {"text": 5, "image": 0, "video": 0, "audio": 0, "tool": 0}
  },
  "finish_reason": "stop",
  "created_at": 1694502400100
}
```

## Fields

| Field | On a `delta` event | On the `stop` event |
| --- | --- | --- |
| `role` | `"assistant"` | `"assistant"` |
| `content_items` | Exactly one item, a `.delta` or a `.done` | Empty |
| `usage_metadata` | null | Usage by modality and billed calls for this request |
| `finish_reason` | null | `"stop"`, `"length"`, `"tool_call"` or `"unknown"` |
| `created_at` | Unix time in milliseconds | Unix time in milliseconds |

## The grammar

```text
stream := delta_event* stop_event
items  := group*                 the items of the delta events, one per event, in order
group  := K.delta+ K.done
K      := text | thinking | tool_call | inline_data | inline_thinking | embedding | webtool
```

- **One item per delta event.** Taken in order, the items form groups: one or more `K.delta` fragments, then one `K.done` holding the complete item.
- **The `.done` items are the message.** In stream order, with the usage and finish reason of the `stop` event, they are the assistant message the stateful call records.
- **Groups never interleave.** A group's `.done` arrives before the next group's first `.delta`, so every fragment belongs to the group that is open. No id is needed to attribute it.
- **`stop` is always last.** It arrives exactly once, carries no items, and always carries the usage and the finish reason. Read the usage there; do not add it up across events.
- **A stream ends with `stop` or with an exception, never both.** See [Errors](/docs/errors/).

## Delta items

| Type | Grows | Notes |
| --- | --- | --- |
| `text.delta` | `text` | |
| `thinking.delta` | `thinking` | |
| `tool_call.delta` | `arguments`, a fragment of a JSON string | `name` and `tool_call_id` are set on the first fragment of a call and empty afterwards |
| `inline_data.delta` | `data` bytes | Audio arrives in chunks of one item; every image or video is an item of its own |
| `inline_thinking.delta` | `data` bytes | |
| `embedding.delta` | `embedding` | One whole vector |
| `webtool.delta` | `webdata` | One request's whole answer |

`image_url` and `tool_result` are written by the user only, so they have no delta form.

A `.done` item is the first fragment of its group with the growing field replaced by everything the fragments carried: the concatenated text, thinking, arguments or bytes, the vector, the pages.

## An example

A Claude turn that thinks, then calls a tool:

```text
delta  thinking.delta   thinking="Let me"
delta  thinking.delta   thinking=" check"
delta  thinking.delta   thinking=""  fidelity={"signature": "..."}
delta  thinking.done    thinking="Let me check"  fidelity={"signature": "..."}
delta  tool_call.delta  name="get_weather"  tool_call_id="toolu_1"  arguments=""
delta  tool_call.delta  name=""  tool_call_id=""  arguments="{\"location\": "
delta  tool_call.delta  name=""  tool_call_id=""  arguments="\"Paris\"}"
delta  tool_call.done   name="get_weather"  tool_call_id="toolu_1"
                        arguments="{\"location\": \"Paris\"}"
stop   usage_metadata={...}  finish_reason="tool_call"
```

The third event carries nothing but [`fidelity`](/docs/fidelity/): the signature arrived after the thinking text. Within a group at most one fragment carries fidelity, and the `.done` item carries the same value.

## Tool calls

- The first `tool_call.delta` of a call carries its `name` and `tool_call_id`. Later fragments carry only `arguments`.
- `tool_call.done` carries the whole `arguments`, the JSON text the model wrote. MMSP never parses it and writes it again, so a number keeps every digit; parse it to run the tool. Read tool calls from it, and send each result back with its `tool_call_id`.
- The arguments must parse to a JSON object. When they are malformed, cut short, or parse to something else, MMSP raises `ToolCallArgumentParseError` in place of the `tool_call.done`.
- `minimax-official` reads each call from the server's completed item, so its call streams as a single `tool_call.delta` carrying the name, the id and the whole arguments, then the `tool_call.done`.

## Embeddings

An embedding model streams one `embedding.delta` and one `embedding.done` per message you sent, in the order you sent them, then the `stop` event. The items of one message are embedded together as one vector.

## Web search and fetch

A web tool model (`deepseek-search`, `deepseek-fetch`, `jina-search`, `jina-fetch`) streams one `webtool.delta` and one `webtool.done` per message you sent, then the `stop` event. A message's text is the query of a search or the URL of a fetch. A search's `webdata` holds its results in rank order, each with its summary as `content`, and is empty when it found nothing; a fetch's holds the one page, with its Markdown as `content`.

On the `stop` event, DeepSeek counts one call in `response_tokens.tool` for each search with results and each fetch that returns Markdown. Jina's billed token counts add up in `prompt_tokens.text`.

## Images, speech and transcription

The media clients make one request per message too.

`openai-image` sends a message's text as the prompt and its images (`image_url.done`, or `inline_data.done` with an `image/*` MIME type) as reference images, and streams each image it gets back as one `inline_data.delta` and its `inline_data.done`.

`openai-speech` and `deepseek-speech` stream the audio as it is made, as `inline_data.delta` chunks of one item per message, headerless PCM named `audio/l16; rate=<rate>; channels=<channels>`, each chunk whole 16-bit frames, so it can be played the moment it arrives.

`openai-transcription` and `deepseek-transcription` take one audio `inline_data.done` per message and stream its text as one `text.delta` and its `text.done`.

The `stop` event records thinking in `thoughts_tokens.text` and answer text in `response_tokens.text`. Endpoints that charge per image count 1,000 in `response_tokens.image` per generated image and 1,000 in `prompt_tokens.image` per separately billed reference image.

## Video generation

`dashscope-video` sends a message's text as the prompt and its images and audio as references, streams nothing while the task runs, and streams the video as one `inline_data.delta` (`video/mp4`) and its `inline_data.done`.

`dashscope-video` counts 1,000 in `response_tokens.video` per second of output.

For `gemini-omni-1.2-flash`, `response_tokens.video` holds the video tokens Google reports. See the [Gemini Omni video cost example](/docs/usage/#gemini-omni-video-example).
