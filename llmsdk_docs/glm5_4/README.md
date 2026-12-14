# GLM-5.4 SDK Documentation

This directory contains documentation for Z.AI's GLM-5.4 API, snapshotted as raw markdown
from the official documentation (https://docs.z.ai/) on 2026-12-09.

## Documentation

- [glm-5.4.md](./docs/glm-5.4.md) - GLM-5.4 model guide (video/image/text/file input, 1M context, 128K max output)
- [migrate-to-glm-new.md](./docs/migrate-to-glm-new.md) - Migration guide to GLM-5.4
- [concept-param.md](./docs/concept-param.md) - Core request parameters
- [thinking.md](./docs/thinking.md) - Deep thinking capability
- [thinking-mode.md](./docs/thinking-mode.md) - Thinking modes (interleaved, preserved, turn-level)
- [stream-tool.md](./docs/stream-tool.md) - Streaming tool-call parameters (`tool_stream`)
- [chat-completion.md](./docs/chat-completion.md) - Chat Completion API reference (OpenAPI schema)
- [pricing.md](./docs/pricing.md) - Official price list

## Key protocol differences vs GLM-5.3

The wire format (chat completions, streaming `reasoning_content`/`content`/`tool_calls`
fields, `tool_stream`) and the thinking contract are unchanged from GLM-5.3:

- **Thinking cannot be disabled**: `thinking.type: "disabled"` returns error 1210.
- **`reasoning_effort` accepts only `max` (default), `high`, and `low`**; every other value
  (`none`, `minimal`, `medium`, `xhigh`) returns error 1210.
- **Multimodal input**: unlike GLM-5.3, GLM-5.4 reads `image_url` (and `video_url`, `file`)
  content parts. The Chat Completion reference lists multimodal content for the GLM-5.4 and
  GLM-5.3-Flash series only.
- Everything else matches GLM-5.3: 1M context, 128K max output, `tool_choice` only `auto`,
  function calling, context caching, structured output.

## Pricing

Official list price per 1M tokens (https://docs.z.ai/guides/overview/pricing): input
$1.4, cached input $0.26, output $4.4 - the same rates as GLM-5.3.

## Official sources

- https://docs.z.ai/guides/llm/glm-5.4
- https://docs.z.ai/guides/overview/migrate-to-glm-new
- https://docs.z.ai/guides/overview/concept-param
- https://docs.z.ai/guides/capabilities/thinking
- https://docs.z.ai/guides/capabilities/thinking-mode
- https://docs.z.ai/guides/capabilities/stream-tool
- https://docs.z.ai/api-reference/llm/chat-completion
- https://docs.z.ai/guides/overview/pricing
