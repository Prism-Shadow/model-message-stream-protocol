> ## Documentation Index
> Fetch the complete documentation index at: https://platform.minimax.io/docs/llms.txt
> Use this file to discover all available pages before exploring further.

# Model Invocation

## Model Overview

**MiniMax M4** is a 2.74T-parameter natively multimodal model with 66B active parameters per token and a 1M-token context window. Our most intelligent model to date, M4 stands at the forefront of open-source AI across most of our evaluations. These span coding, domain expertise, RSI, chip design, finance and business, computer use, and design across 3D modeling, games, and video production.

M4 is available on the MiniMax API, M Plan, and MiniMax Code, with model weights to follow. Use the model ID `MiniMax-M4` in API requests and adjust thinking depth with `effort`. `MiniMax-M3.1-Flash` and `MiniMax-M3` also remain available.

### Supported Models

| Model Name | Context Window | Description |
| :- | :- | :- |
| MiniMax-M4 | 1,000,000 | 2.74T natively multimodal open-weight flagship with a 1M token context window and major advances in long-horizon coding. |
| MiniMax-M3.1-Flash | 1,000,000 | Frontier multimodal coding model with 1M context window and tunable thinking depth |
| MiniMax-M3 | 1,000,000 | Frontier multimodal coding model with 1M context window |

***

## URL Configuration

Before calling MiniMax models, prepare the following:

| Field | Value |
| :- | :- |
| `base_url` (Anthropic-compatible, recommended) | `https://api.minimax.io/anthropic` |
| `base_url` (OpenAI-compatible) | `https://api.minimax.io/v1` |
| `api_key` | [Get Subscription Key](https://platform.minimax.io/console/plan) |
| `model` | See [Supported Models](#supported-models) above |

***

## Calling Example

MiniMax accepts both Anthropic-style and OpenAI-style request formats. The two examples below are equivalent non-streaming calls; flip `stream` to `true` to switch to streaming responses.

### Anthropic-Compatible (Recommended)

Supports thinking blocks, interleaved thinking, and other advanced features — this is the default path.

```bash curl theme={null}
curl https://api.minimax.io/anthropic/v1/messages \
  -H "Authorization: Bearer <MINIMAX_API_KEY>" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "MiniMax-M4",
    "output_config": {"effort": "max"},
    "max_tokens": 4096,
    "messages": [
      {"role": "user", "content": "Hi, how are you?"}
    ]
  }'
```

```python Python theme={null}
# Please install the Anthropic SDK first: `pip install anthropic`
import anthropic

client = anthropic.Anthropic(
    base_url="https://api.minimax.io/anthropic",
    api_key="<MINIMAX_API_KEY>",
)

message = client.messages.create(
    model="MiniMax-M4",
    output_config={"effort": "max"},
    max_tokens=4096,
    messages=[
        {"role": "user", "content": "Hi, how are you?"}
    ],
)

for block in message.content:
    if block.type == "thinking":
        print(f"Thinking:\n{block.thinking}\n")
    elif block.type == "text":
        print(f"Text:\n{block.text}\n")
```

```javascript Node.js theme={null}
// Please install the Anthropic SDK first: `npm install @anthropic-ai/sdk`
import Anthropic from "@anthropic-ai/sdk";

const client = new Anthropic({
  baseURL: "https://api.minimax.io/anthropic",
  apiKey: "<MINIMAX_API_KEY>",
});

const message = await client.messages.create({
  model: "MiniMax-M4",
  output_config: { effort: "max" },
  max_tokens: 4096,
  messages: [
    { role: "user", content: "Hi, how are you?" },
  ],
});

for (const block of message.content) {
  if (block.type === "thinking") {
    console.log(`Thinking:\n${block.thinking}\n`);
  } else if (block.type === "text") {
    console.log(`Text:\n${block.text}\n`);
  }
}
```

### OpenAI-Compatible

Already wired up to the OpenAI SDK? Swap `base_url` and `model` for the values below and you can keep using your existing client without migrating to a new SDK.

```bash curl theme={null}
curl https://api.minimax.io/v1/chat/completions \
  -H "Authorization: Bearer <MINIMAX_API_KEY>" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "MiniMax-M4",
    "reasoning_effort": "max",
    "messages": [
      {"role": "user", "content": "Hi, how are you?"}
    ]
  }'
```

```python Python theme={null}
# Please install the OpenAI SDK first: `pip install openai`
from openai import OpenAI

client = OpenAI(
    base_url="https://api.minimax.io/v1",
    api_key="<MINIMAX_API_KEY>",
)

response = client.chat.completions.create(
    model="MiniMax-M4",
    reasoning_effort="max",
    messages=[
        {"role": "user", "content": "Hi, how are you?"},
    ],
)

print(response.choices[0].message.content)
```

```javascript Node.js theme={null}
// Please install the OpenAI SDK first: `npm install openai`
import OpenAI from "openai";

const client = new OpenAI({
  baseURL: "https://api.minimax.io/v1",
  apiKey: "<MINIMAX_API_KEY>",
});

const response = await client.chat.completions.create({
  model: "MiniMax-M4",
  reasoning_effort: "max",
  messages: [
    { role: "user", content: "Hi, how are you?" },
  ],
});

console.log(response.choices[0].message.content);
```

***

## Thinking

MiniMax-M4 reasons before it answers, breaking a complex problem into steps before producing a response. This measurably improves accuracy on agentic reasoning, tool use, coding, and maths. Thinking is **on by default and needs no configuration**.

Thinking content comes back separately from the answer: on the OpenAI-compatible protocol, thinking is always returned on `reasoning_content` while `content` holds only the final answer, ready to display without parsing it out of `<think>` tags.

### Thinking depth (effort)

For `MiniMax-M4` and `MiniMax-M3.1-Flash`, `effort` accepts `low`, `medium`, `high`, `xhigh`, and `max`; both default to `max` when omitted. Higher levels think more thoroughly and produce more output tokens at higher latency. `MiniMax-M3` does not support tuning thinking depth. The field name differs per protocol:

| Protocol | Thinking depth field | Where thinking content is returned | Output limit field |
| :- | :- | :- | :- |
| Anthropic-compatible | `output_config.effort` | `thinking` content block | `max_tokens` |
| OpenAI-compatible | `reasoning_effort` | `reasoning_content` field | `max_tokens` / `max_completion_tokens` |
| OpenAI Responses | `reasoning.effort` | `type: "reasoning"` output item | `max_output_tokens` |

For the Anthropic-compatible API, explicitly set `output_config.effort` to the default level, `max`:

```json theme={null}
{
  "model": "MiniMax-M4",
  "max_tokens": 4096,
  "output_config": {"effort": "max"},
  "messages": [{"role": "user", "content": "Hello"}]
}
```

### Limitations

Thinking cannot be turned off. Sending `thinking: {"type": "disabled"}` or `effort: "none"` returns `400`:

```text theme={null}
model "MiniMax-M4" requires adaptive thinking
```

To reduce the latency and token usage of thinking, lower the `effort` level rather than trying to disable thinking.

***

## API Reference

> [card] [Anthropic API Compatible (Recommended)](https://platform.minimax.io/docs/api-reference/text-anthropic-api.md)
>
> Call MiniMax models via Anthropic SDK, supporting streaming output and Interleaved Thinking

> [card] [OpenAI API Compatible](https://platform.minimax.io/docs/api-reference/text-openai-api.md)
>
> Call MiniMax models via OpenAI SDK

> [card] [Using MiniMax M-series Models in AI Coding Tools](https://platform.minimax.io/docs/m-plan/intro.md#supported-products)
>
> Use MiniMax M-series models in MiniMax Code, Codex, OpenCode, and other tools

***

## Contact Us

If you encounter any issues while using MiniMax models:

* Contact our technical support team through official channels such as email [Model@minimax.io](mailto:Model@minimax.io)
* Submit an Issue on our [Github](https://github.com/MiniMax-AI/MiniMax-M2.7/issues) repository

## Related Links

* [Anthropic SDK Documentation](https://docs.anthropic.com/en/api/client-sdks)
* [OpenAI SDK Documentation](https://platform.openai.com/docs/libraries)
* [MiniMax M3.1-Flash](https://www.minimax.io/blog/minimax-m31f)
