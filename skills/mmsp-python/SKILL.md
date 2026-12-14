---
name: mmsp-python
description: Guidance for using the MMSP Python SDK (`mmsp`). Use when developing agents that call different LLM APIs, need a unified interface for LLM providers, mention MMSP, request `mmsp`, or already import it.
---

# MMSP Python

MMSP is a unified SDK for calling LLMs across providers with shared data models, tool calling, tracing, and playground support.

## Installation

```bash
uv add mmsp
# or
pip install mmsp
```

For model IDs, API keys, and base URLs, see [Model selection](reference/models.md).

## Basic Usage

This example asks GPT to call a weather tool, runs the tool, then sends the result back.

```python
import asyncio
import json

from mmsp import AutoLLMClient


def get_weather(location: str) -> str:
    return f"Temperature in {location}: 22 C"


# Map tool names to their implementations so calls can be dispatched by name.
TOOLS = {"get_weather": get_weather}


async def main():
    weather_function = {
        "name": "get_weather",
        "description": "Gets the current weather for a given location.",
        "parameters": {
            "type": "object",
            "properties": {
                "location": {
                    "type": "string",
                    "description": "The city name"
                }
            },
            "required": ["location"]
        }
    }

    client = AutoLLMClient(model="gpt-5.5")
    config = {"tools": [weather_function]}

    tool_call = None
    async for event in client.streaming_response_stateful(
        message={
            "role": "user",
            "content_items": [{"type": "text.done", "text": "What's the weather in London?"}]
        },
        config=config
    ):
        if event["event_type"] == "stop":
            # Always the last event, exactly once: the response has finished.
            print(event["finish_reason"], event["usage_metadata"])
        for item in event["content_items"]:
            if item["type"] == "tool_call.done":  # the complete call; tool_call.delta items are fragments
                tool_call = item

    if tool_call:
        # Dispatch by tool name instead of hardcoding the function.
        result = TOOLS[tool_call["name"]](**json.loads(tool_call["arguments"]))

        async for event in client.streaming_response_stateful(
            message={
                "role": "user",
                "content_items": [
                    {
                        "type": "tool_result.done",
                        "text": result,
                        "tool_call_id": tool_call["tool_call_id"]
                    }
                ]
            },
            config=config
        ):
            print(event)
            # Streams the answer as text.delta fragments, closes it with text.done, then one stop event carrying usage:
            # {'role': 'assistant', 'event_type': 'delta', 'content_items': [{'type': 'text.delta', 'text': 'The'}], 'usage_metadata': None, 'finish_reason': None}
            # {'role': 'assistant', 'event_type': 'delta', 'content_items': [{'type': 'text.delta', 'text': ' weather'}], 'usage_metadata': None, 'finish_reason': None}
            # {'role': 'assistant', 'event_type': 'delta', 'content_items': [{'type': 'text.delta', 'text': ' is 22 C.'}], 'usage_metadata': None, 'finish_reason': None}
            # {'role': 'assistant', 'event_type': 'delta', 'content_items': [{'type': 'text.done', 'text': 'The weather is 22 C.'}], 'usage_metadata': None, 'finish_reason': None}
            # {'role': 'assistant', 'event_type': 'stop', 'content_items': [], 'usage_metadata': {'cached_tokens': {'text': 0, ...}, 'prompt_tokens': {'text': 12, ...}, 'thoughts_tokens': {'text': 0, ...}, 'response_tokens': {'text': 8, ...}}, 'finish_reason': 'stop'}


asyncio.run(main())
```

## Notes

Agent loop rules:

- Read tool calls from `tool_call.done` items. `tool_call.delta` items are argument fragments for live display only.
- Send every tool result with the exact `tool_call_id` from its originating `tool_call.done`. Do not invent, normalize, or reuse IDs across unrelated tool calls.
- If streamed tool-call arguments cannot be parsed, MMSP raises `ToolCallArgumentParseError` in place of the `tool_call.done`. Do not execute the tool from partial arguments; let the agent runtime retry or re-prompt the model.
- Read usage and the finish reason from the `stop` event: it is always the last event, arrives exactly once, and always carries both. `delta` events carry `None` for both. Non-chat endpoints report their billed units in `usage_metadata` too (image/video tokens, UTF-8 bytes on `openai-speech`, billed characters with Han=2 on `deepseek-speech`, rounded-up audio seconds on `openai-transcription` and `deepseek-transcription`, and one `response_tokens.tool` per request on per-request `deepseek-webtool`), aligned with `list_supported_models()` pricing: every entry prices `prompt_tokens` and `response_tokens` (and optionally `cached_tokens`) by modality, per million tokens with `tool` per call, and `compute_cost(usage, pricing)` gives a turn's cost. A thinking-only response raises `EmptyResponseError` instead of the `stop` event; its `usage_metadata` still reports the tokens. A stream cut short before its usage or finish reason raises `IncompleteStreamError` instead; retry the request.
- Write message items with the `.done` types (`text.done`, `tool_result.done`, …). Types without the suffix are still accepted, with a deprecation warning, until 0.6.0.
- Preserve `thinking.done` and `inline_thinking.done` items. Do not strip or modify `fidelity` fields.
- For embedding models, each `UniMessage` in the `messages` array produces **one embedding vector**. Within a single message, all items in `content_items` are aggregated into a single embedding. Set `embedding_config.dimensions` in the config to control vector size.
- For web search and fetch (`deepseek-search`, `deepseek-fetch`, `jina-search`, `jina-fetch`), each `UniMessage` is **one request**: its text is the query or the URL, and the answer is one `webtool.done` whose `webdata` lists `{title, content, url}`. Set `webtool_config.count` for the number of search results. Call the stateless method: the answer cannot be replayed in a later turn.
- For image generation, speech and transcription through OpenAI's and DeepSeek's formats (`openai-image`, `openai-speech`, `openai-transcription`, `deepseek-speech`, `deepseek-transcription`), each `UniMessage` is **one request** as well: a prompt, with any reference images beside it as `image_url.done` or image `inline_data.done` items, answered by one image, a text answered by audio chunks of one item, or one audio `inline_data.done` (headerless PCM with its `rate` in the MIME type) answered by its text. `image_config` picks the size and `tts_config` takes one voice (`Kore` by default for Gemini TTS models on `openai-speech`, `stella` on `deepseek-speech`). Call the stateless method. `dashscope-video` makes one video per message the same way, from a prompt with any reference images and audio, taking `video_config` (`360p` is sent as DashScope's `480P` tier) and answering after its task ends with one `video/mp4` `inline_data.done`; it raises `ProviderStreamError` when the task fails or outlasts its 30 minute wait.

## Reference

- [Model selection](reference/models.md) — model IDs, client types, API keys, and base URLs.
- [Data models](reference/data-models.md) — `UniConfig`, `UniMessage`, `UniEvent`, the streaming protocol, and errors.
- [APIs](reference/api.md) — client initialization and method signatures.
- [Tracer & Playground](reference/integrations.md) — local tracing UI and the manual chat playground.
