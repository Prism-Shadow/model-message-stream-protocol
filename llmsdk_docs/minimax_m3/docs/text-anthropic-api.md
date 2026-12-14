> ## Documentation Index
> Fetch the complete documentation index at: https://platform.minimax.io/docs/llms.txt
> Use this file to discover all available pages before exploring further.

# Anthropic SDK

> Call MiniMax models using the Anthropic SDK

To meet developers' needs for the Anthropic API ecosystem, our API now supports the Anthropic API format. With simple configuration, you can integrate MiniMax capabilities into the Anthropic API ecosystem.

## Quick Start

### 1. Install Anthropic SDK

```bash Python theme={null}
pip install anthropic
```

```bash Node.js theme={null}
npm install @anthropic-ai/sdk
```

### 2. Configure Environment Variables

```bash theme={null}
export ANTHROPIC_BASE_URL=https://api.minimax.io/anthropic
export ANTHROPIC_API_KEY=${YOUR_API_KEY}
```

See [Configure Environment Variables](https://platform.minimax.io/docs/guides/quickstart-preparation.md#env-vars).

### 3. Call API

```python Python theme={null}
import anthropic

client = anthropic.Anthropic()

message = client.messages.create(
    model="MiniMax-M4",
    output_config={"effort": "max"},
    max_tokens=4096,
    system="You are a helpful assistant.",
    messages=[
        {
            "role": "user",
            "content": [
                {
                    "type": "text",
                    "text": "Hi, how are you?"
                }
            ]
        }
    ]
)

for block in message.content:
    if block.type == "thinking":
        print(f"Thinking:\n{block.thinking}\n")
    elif block.type == "text":
        print(f"Text:\n{block.text}\n")
```

### 4. Important Note

In multi-turn function call conversations, the complete model response (i.e., the assistant message) must be append to the conversation history to maintain the continuity of the reasoning chain.

* Append the full `response.content` list to the message history (includes all content blocks: thinking/text/tool\_use)

## Supported Models

When using the Anthropic SDK, the following models are supported.

| Model Name | Context Window | Description |
| :- | :- | :- |
| MiniMax-M4 | 1,000,000 | **2.74T natively multimodal open-weight flagship with a 1M token context window and major advances in long-horizon coding.** |
| MiniMax-M3.1-Flash | 1,000,000 | **Frontier multimodal coding model with 1M context window and tunable thinking depth** |
| MiniMax-M3 | 1,000,000 | **Frontier multimodal coding model with 1M context window** |

## Compatibility

### Supported Parameters

When using the Anthropic SDK, we support the following input parameters:

| Parameter | Support Status | Description |
| :- | :- | :- |
| `model` | Supported | Model ID |
| `messages` | Supported | Supports text, image, video, tool use, tool result, and thinking blocks |
| `max_tokens` | Supported | Maximum number of tokens to generate. Thinking tokens count toward it too, so a value that is too small yields `stop_reason: "max_tokens"` with no text output |
| `stream` | Supported | Streaming response |
| `system` | Supported | System prompt |
| `tool_choice` | Partial support | Tool selection strategy; only `auto` is supported |
| `tools` | Supported | Tool definitions |
| `metadata` | Supported | Metadata |
| `thinking` | Supported | • `MiniMax-M4`, `MiniMax-M3.1-Flash`: always think; sending `disabled` returns `400` • `MiniMax-M3`: thinking is off by default and can be enabled with `adaptive` |
| `output_config.effort` | Partial support | Tunes thinking depth; accepts `low`, `medium`, `high`, `xhigh`, and `max` • `MiniMax-M4`, `MiniMax-M3.1-Flash`: both default to `max` when omitted • `MiniMax-M3`: does not support tuning thinking depth and ignores this field |
| `temperature` | Ignored | Fixed at 1; any value passed has no effect |
| `top_p` | Ignored | Fixed at 0.95; any value passed has no effect. If passed, the value must be within (0, 1] |
| `top_k` | Ignored | This parameter will be ignored |
| `stop_sequences` | Ignored | This parameter will be ignored |
| `mcp_servers` | Ignored | This parameter will be ignored |
| `context_management` | Ignored | This parameter will be ignored |
| `container` | Ignored | This parameter will be ignored |

### Thinking Control

The `thinking` parameter controls whether the model can emit `thinking` content blocks. Behavior differs per model:

| Model | `thinking` omitted | `{"type": "adaptive"}` | `{"type": "disabled"}` |
| :- | :- | :- | :- |
| `MiniMax-M4`, `MiniMax-M3.1-Flash` | Thinking on | Thinking on | **Returns `400`** — thinking cannot be disabled |
| `MiniMax-M3` | Thinking off | Thinking on | Thinking stays off |

> [!NOTE]
>
> The error returned for `thinking: {"type": "disabled"}`:
>
> ```text theme={null}
> model "MiniMax-M4" requires adaptive thinking; thinking.type="disabled" (including reasoning.effort=none) is not allowed (2013)
> ```

When a response includes `thinking` blocks, preserve them unchanged in later turns, especially in tool-use conversations.

### Thinking Depth Control (MiniMax-M4 / MiniMax-M3.1-Flash)

`MiniMax-M4` and `MiniMax-M3.1-Flash` support tuning thinking depth through `output_config.effort`, from `low` through `medium`, `high`, `xhigh`, to `max`; both default to `max` when omitted. Higher levels make the model think more thoroughly, producing more thinking tokens at higher latency.

`MiniMax-M3` does not support tuning thinking depth and ignores `output_config.effort`.

`none` is not supported and returns `400`.

```bash curl theme={null}
curl https://api.minimax.io/anthropic/v1/messages \
  -H "Authorization: Bearer <MINIMAX_API_KEY>" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "MiniMax-M4",
    "max_tokens": 2048,
    "output_config": { "effort": "max" },
    "messages": [{ "role": "user", "content": "Hi, how are you?" }]
  }'
```

### Messages Field Support

| Field Type | Support Status | Description |
| :- | :- | :- |
| `type="text"` | Supported | Text messages |
| `type="image"` | Supported | Image input via URL or base64. Supports JPEG, PNG, GIF, WEBP |
| `type="video"` | Supported | Video input via URL, base64, or `mm_file://{file_id}`. Supports MP4, AVI, MOV, MKV |
| `type="tool_use"` | Supported | Tool calls |
| `type="tool_result"` | Supported | Tool call results |
| `type="thinking"` | Supported | Reasoning content. Return the block unchanged in multi-turn thinking conversations |

Image and video blocks accept `detail` (`low`, `default`, or `high`; defaults to `default`) and `max_long_side_pixel` in `source` to control scaling. Video blocks also accept `fps` in `source`; it defaults to 2 and accepts values from 0.2 to 5.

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

Image token usage depends on image size and content. Use this as a rough single-image heuristic; check `POST /anthropic/v1/messages/count_tokens` or response `usage` for exact usage:

| `detail` | Rough single-image token usage |
| :- | :- |
| `low` | Usually a few hundred tokens, up to \~600 |
| `default` | Often \~1k-3k tokens, up to \~5k |
| `high` | Often several thousand tokens, up to \~15k+ |

The Anthropic-compatible API also supports `POST /anthropic/v1/messages/count_tokens` to estimate input token usage before a call, without generating model output.

## Examples

### Streaming Response

```python Python theme={null}
import anthropic

client = anthropic.Anthropic()

print("Starting stream response...\n")
print("=" * 60)
print("Thinking Process:")
print("=" * 60)

stream = client.messages.create(
    model="MiniMax-M4",
    output_config={"effort": "max"},
    max_tokens=4096,
    system="You are a helpful assistant.",
    messages=[
        {"role": "user", "content": [{"type": "text", "text": "Hi, how are you?"}]}
    ],
    stream=True,
)

reasoning_buffer = ""
text_buffer = ""

for chunk in stream:
    if chunk.type == "content_block_start":
        if hasattr(chunk, "content_block") and chunk.content_block:
            if chunk.content_block.type == "text":
                print("\n" + "=" * 60)
                print("Response Content:")
                print("=" * 60)

    elif chunk.type == "content_block_delta":
        if hasattr(chunk, "delta") and chunk.delta:
            if chunk.delta.type == "thinking_delta":
                # Stream output thinking process
                new_thinking = chunk.delta.thinking
                if new_thinking:
                    print(new_thinking, end="", flush=True)
                    reasoning_buffer += new_thinking
            elif chunk.delta.type == "text_delta":
                # Stream output text content
                new_text = chunk.delta.text
                if new_text:
                    print(new_text, end="", flush=True)
                    text_buffer += new_text

print("\n")
```

## Important Notes

> [!WARNING]
>
> Some Anthropic parameters (such as `temperature`, `top_p`, `top_k`, `stop_sequences`, `mcp_servers`, `context_management`, `container`) will be ignored.
