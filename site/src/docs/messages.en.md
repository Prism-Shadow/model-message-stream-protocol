---
description: UniMessage, the message every provider reads and writes, and the content items it holds.
---

A `UniMessage` is one message of a conversation. It is what you send, what the stateful client keeps in its history, and what a finished stream adds up to.

```json
{
  "role": "assistant",
  "content_items": [
    {
      "type": "thinking.done",
      "thinking": "The user wants the weather.",
      "fidelity": {"signature": "EuYB..."}
    },
    {"type": "text.done", "text": "Let me check."},
    {
      "type": "tool_call.done",
      "name": "get_weather",
      "arguments": "{\"location\": \"Paris\"}",
      "tool_call_id": "call_1"
    }
  ],
  "usage_metadata": {
    "cached_tokens": {"text": 0, "image": 0, "video": 0, "audio": 0, "tool": 0},
    "prompt_tokens": {"text": 412, "image": 0, "video": 0, "audio": 0, "tool": 0},
    "thoughts_tokens": {"text": 31, "image": 0, "video": 0, "audio": 0, "tool": 0},
    "response_tokens": {"text": 27, "image": 0, "video": 0, "audio": 0, "tool": 0}
  },
  "finish_reason": "tool_call",
  "created_at": 1694502400000
}
```

## Fields

| Field | Type | Meaning |
| --- | --- | --- |
| `role` | `"user"` or `"assistant"` | Who wrote the message. Tool results are sent in a `user` message. |
| `content_items` | list of content items | The payload, in the order it was produced. |
| `usage_metadata` | object or null | Usage by modality and billed calls on the assistant message. See [Token usage](/docs/usage/). |
| `finish_reason` | `"stop"`, `"length"`, `"tool_call"`, `"unknown"` or null | Why the response ended. |
| `created_at` | integer | Unix time in milliseconds. MMSP stamps messages that have none. |

Only `role` and `content_items` are required on the messages you write.

## Content items

Every item in a message is complete, and its type ends in `.done`.

| Type | Fields | Written by |
| --- | --- | --- |
| `text.done` | `text` | User and assistant |
| `image_url.done` | `image_url`, a URL or a data URI | User |
| `inline_data.done` | `data` bytes, `mime_type` | User and assistant: images, audio, video |
| `thinking.done` | `thinking` | Assistant |
| `inline_thinking.done` | `data` bytes, `mime_type` | Assistant: images an image generation model thinks with |
| `tool_call.done` | `name`, `arguments` as the JSON text of an object, `tool_call_id` | Assistant |
| `tool_result.done` | `text`, optional `images`, `tool_call_id` | User |
| `embedding.done` | `embedding`, a list of numbers | Assistant |
| `webtool.done` | `webdata`, a list of pages, each with `title`, `content` and `url` | Assistant: a search's results, or the page a fetch read |

Any item the assistant wrote may carry [`fidelity`](/docs/fidelity/): what the provider needs back to accept the item on the next turn.

In Python `data` is `bytes`; in TypeScript it is a `Buffer`.

## Order matters

Items stay in the order the model produced them: thinking, then text, then a tool call. MMSP sends them back in that order, which is what lets a model continue a turn that interleaves thinking with tool calls.

## Messages saved before 0.5.0

Before 0.5.0 the item types had no suffix: `text`, `tool_call`, and so on. MMSP still accepts them until 0.6.0. It converts them to the `.done` types, drops stray `partial_tool_call` items, and warns once per process. A tool call whose `arguments` is an object, as releases up to 0.5.8 recorded it, is read until 0.6.0 too and sent as its JSON text.

The conversion runs on request messages, on the message given to the stateful call, in `set_history`, and on trace files the tracer loads. To convert stored data yourself, call `normalize_legacy_messages` in Python or `normalizeLegacyMessages` in TypeScript.
