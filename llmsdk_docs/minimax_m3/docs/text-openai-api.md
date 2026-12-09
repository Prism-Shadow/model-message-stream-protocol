> ## Documentation Index
> Fetch the complete documentation index at: https://platform.minimax.io/docs/llms.txt
> Use this file to discover all available pages before exploring further.

# OpenAI SDK

> Call MiniMax models using the OpenAI SDK

To meet developers' needs for the OpenAI API ecosystem, our API now supports the OpenAI API format. With simple configuration, you can integrate MiniMax capabilities into the OpenAI API ecosystem.

## Quick Start

### 1. Install OpenAI SDK

```bash Python theme={null}
pip install openai
```

```bash Node.js theme={null}
npm install openai
```

### 2. Configure Environment Variables

```bash theme={null}
export OPENAI_BASE_URL=https://api.minimax.io/v1
export OPENAI_API_KEY=${YOUR_API_KEY}
```

See [Configure Environment Variables](https://platform.minimax.io/docs/guides/quickstart-preparation.md#env-vars).

### 3. Call API

```python Python theme={null}
from openai import OpenAI

client = OpenAI()

response = client.chat.completions.create(
    model="MiniMax-M4",
    reasoning_effort="max",
    messages=[
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "Hi, how are you?"},
    ],
)

print(f"Thinking:\n{response.choices[0].message.reasoning_content}\n")
print(f"Text:\n{response.choices[0].message.content}\n")
```

### 4. Important Note

In multi-turn function call conversations, append the complete model response (the `response_message` object) to the conversation history, including the `tool_calls` field and the thinking content that `MiniMax-M4` and `MiniMax-M3.1-Flash` return separately in the `reasoning_content` field, to keep the reasoning chain continuous.

## Supported Models

When using the OpenAI SDK, the following MiniMax models are supported.

| Model Name | Context Window | Description |
| :- | :- | :- |
| MiniMax-M4 | 1,000,000 | **2.74T natively multimodal open-weight flagship with a 1M token context window and major advances in long-horizon coding.** |
| MiniMax-M3.1-Flash | 1,000,000 | **Frontier multimodal coding model with 1M context window and tunable thinking depth** |
| MiniMax-M3 | 1,000,000 | **Frontier multimodal coding model with 1M context window** |

> [!NOTE]
>
> For more model information, please refer to the standard MiniMax API
> documentation.

## Multimodal Input

OpenAI-compatible Chat Completions support text, image, and video input.

Use `image_url` content parts for images and `video_url` content parts for videos. The `detail` field accepts `low`, `default`, or `high` and defaults to `default`; `max_long_side_pixel` can be used to control the longest side. For videos, `fps` sets the frame sampling rate; it defaults to 2 and accepts values from 0.2 to 5.

### Input Limits

| Item | Limit |
| :- | :- |
| Format | Images: JPEG, PNG, GIF, WEBP. Videos: MP4, AVI, MOV, MKV |
| File size | With URL or base64 input, images can be up to 10 MB and videos up to 50 MB. For larger videos, upload through the Files API and pass `mm_file://{file_id}`; Files API videos can be up to 512 MB |
| Request body | Up to 128 MB |
| Count | Up to 200 images and 20 videos across all `messages` in one request, including previous turns |
| Dimensions | Image and video width and height must be greater than 0, and the aspect ratio must not exceed 200:1 |
| Video stream | Videos must contain a video stream; audio-only files are not supported |
| Video duration | Greater than 0 and no longer than 30 minutes |
| Sampled frames | The number of sampled frames is `round(duration × fps / 2) × 2`. It must be at least 2 and no more than the video's actual total frame count. It always fails when `duration × fps` is less than 1, and usually fails when `fps` exceeds the video's own frame rate |
| Total video pixels | `scaled frame width × scaled frame height × sampled frames / 2` must not exceed 301,056,000. Frames are scaled by `detail` or `max_long_side_pixel`, with a longest-side limit of 504 for `low`, 672 for `default`, and 1288 for `high`. For example, a 16:9 video at `fps` 2 supports about 19 minutes with `default` and about 5 minutes with `high` |

Image token usage depends on image size and content. Use this as a rough single-image heuristic; check response `usage` or token counting where available for exact usage:

| `detail` | Rough single-image token usage |
| :- | :- |
| `low` | Usually a few hundred tokens, up to \~600 |
| `default` | Often \~1k-3k tokens, up to \~5k |
| `high` | Often several thousand tokens, up to \~15k+ |

```python Python theme={null}
response = client.chat.completions.create(
    model="MiniMax-M4",
    reasoning_effort="max",
    messages=[
        {
            "role": "user",
            "content": [
                {"type": "text", "text": "Summarize what is happening here."},
                {
                    "type": "image_url",
                    "image_url": {
                        "url": "https://example.com/image.png",
                        "detail": "default",
                    },
                },
                {
                    "type": "video_url",
                    "video_url": {
                        "url": "mm_file://file_id",
                        "detail": "default",
                    },
                },
            ],
        }
    ],
)
```

## Request Parameters

The OpenAI-compatible API supports the following Chat Completions parameters:

| Parameter | Description |
| :- | :- |
| `thinking` | Controls thinking; `type` accepts `disabled` or `adaptive` (on by default when omitted) • `MiniMax-M4`, `MiniMax-M3.1-Flash`: always think; sending `disabled` returns `400` • `MiniMax-M3`: sending `disabled` skips thinking |
| `reasoning_effort` | Thinking depth; accepts `low`, `medium`, `high`, `xhigh`, and `max` (`none` is not supported), where higher levels think more thoroughly • `MiniMax-M4`, `MiniMax-M3.1-Flash`: both default to `max` when omitted • `MiniMax-M3`: does not support tuning thinking depth and ignores this field |
| `stream_options.include_usage` | When streaming, set to `true` to include token usage in the stream. |
| `max_tokens` | Legacy generation length limit. Thinking tokens count toward it too, so a value that is too small yields `finish_reason: "length"` with an empty `content`. |
| `max_completion_tokens` | Generation length limit; use this field for new integrations. |
| `tools` | Function tool definitions. |
| `reasoning_split` | Output-format switch. When `true`, thinking content is separated into the `reasoning_content` field; when `false`, thinking stays inside `content` wrapped in `<think>` tags. `MiniMax-M4` and `MiniMax-M3.1-Flash` do not support setting this parameter to `false`. |
| `temperature` | Fixed at 1; any value passed has no effect. |
| `top_p` | Fixed at 0.95; any value passed has no effect. If passed, the value must be within (0, 1]. |

### Thinking Control

The `thinking` parameter controls whether the model can emit thinking content. Behavior differs per model:

| Model | `thinking` omitted | `{"type": "adaptive"}` | `{"type": "disabled"}` |
| :- | :- | :- | :- |
| `MiniMax-M4`, `MiniMax-M3.1-Flash` | Thinking on | Thinking on | **Returns `400`** — thinking cannot be disabled |
| `MiniMax-M3` | Thinking on | Thinking on | Skips thinking and answers directly |

> [!NOTE]
>
> The error returned for `thinking: {"type": "disabled"}` or `reasoning_effort: "none"`:
>
> ```text theme={null}
> model "MiniMax-M4" requires adaptive thinking; thinking.type="disabled" (including reasoning.effort=none) is not allowed (2013)
> ```

```python Python theme={null}
response = client.chat.completions.create(
    model="MiniMax-M4",
    reasoning_effort="max",
    messages=[{"role": "user", "content": "Hi, how are you?"}],
    extra_body={
        "thinking": {"type": "adaptive"},
    },
)
```

### Thinking Depth Control (MiniMax-M4 / MiniMax-M3.1-Flash)

`MiniMax-M4` and `MiniMax-M3.1-Flash` support tuning thinking depth with `reasoning_effort`, from `low` through `medium`, `high`, `xhigh`, to `max`; both default to `max` when omitted. Higher levels make the model think more thoroughly, producing more thinking tokens at higher latency.

`MiniMax-M3` does not support tuning thinking depth and ignores `reasoning_effort`.

`none` is not supported and returns `400`.

```python Python theme={null}
response = client.chat.completions.create(
    model="MiniMax-M4",
    reasoning_effort="max",
    messages=[{"role": "user", "content": "Hi, how are you?"}],
)
```

## Examples

### Streaming Response

```python Python theme={null}
from openai import OpenAI

client = OpenAI()

print("Starting stream response...\n")
print("=" * 60)
print("Thinking Process:")
print("=" * 60)

stream = client.chat.completions.create(
    model="MiniMax-M4",
    reasoning_effort="max",
    messages=[
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "Hi, how are you?"},
    ],
    stream=True,
)

reasoning_buffer = ""
text_buffer = ""

for chunk in stream:
    delta = chunk.choices[0].delta

    # Thinking arrives as incremental fragments on reasoning_content
    if getattr(delta, "reasoning_content", None):
        print(delta.reasoning_content, end="", flush=True)
        reasoning_buffer += delta.reasoning_content

    if delta.content:
        text_buffer += delta.content

print("\n" + "=" * 60)
print("Response Content:")
print("=" * 60)
print(f"{text_buffer}\n")

```

### Tool Use & Interleaved Thinking

Learn how to use M4 Tool Use and Interleaved Thinking capabilities with OpenAI SDK, please refer to the following documentation.

> [card] [Tool Use & Interleaved Thinking](https://platform.minimax.io/docs/guides/text-m3-function-call.md#openai-sdk)
>
> Learn how to leverage MiniMax-M4 tool calling and interleaved thinking capabilities to enhance performance in complex tasks.

## Important Notes

> [!WARNING]
>
> 1. Some OpenAI parameters (such as `temperature`, `top_p`, `presence_penalty`, `frequency_penalty`, `logit_bias`, etc.) will be ignored
>
> 2. Image and video inputs are supported through OpenAI-compatible message content parts; audio input is not currently supported
>
> 3. The `n` parameter only supports value 1
>
> 4. The deprecated `function_call` is not supported, please use the `tools` parameter
