# DeepSeek SDK Documentation

This directory contains documentation for using the DeepSeek API with OpenAI-compatible SDK patterns.

## Quick Start

- [quickstart.md](./quickstart.md) - First API call with curl, Python, and Node.js

## Documentation

The `docs/` folder contains focused guides for DeepSeek API features:

- [chat_completion_api.md](./docs/chat_completion_api.md) - DeepSeek Chat Completion API reference
- [responses-api.md](./docs/responses-api.md) - Responses API support: streaming events, image input, parameter and input-item coverage
- [kv-cache.md](./docs/kv-cache.md) - Default context caching, hit rules, and usage counters
- [multi-round-chat.md](./docs/multi-round-chat.md) - Stateless multi-turn conversation history
- [vision.md](./docs/vision.md) - Image input on deepseek-v4-flash-vision-exp across the three API formats, with detail levels and limits
- [thinking-mode.md](./docs/thinking-mode.md) - Thinking mode, reasoning content, effort control (the Responses API's `reasoning.effort` from `none` to `max`, and the effort mapping), and tool-call context rules
- [tool-calls.md](./docs/tool-calls.md) - Tool calling, thinking-mode tool calls, and strict mode
- [models-and-pricing.zh.md](./docs/models-and-pricing.zh.md) - Models and prices (retrieved 2026-12-14): `deepseek-flash` is DeepSeek-V4.1-Flash-1214 with image input, at unchanged prices; the retired `deepseek-v4-flash` and `deepseek-v4-flash-vision-exp` names are served by it
- [updates-v4.1-flash-1214.zh.md](./docs/updates-v4.1-flash-1214.zh.md) - The 2026-12-14 changelog entry: `deepseek-flash` moved to DeepSeek-V4.1-Flash-1214, calls and prices unchanged
- [gateways-v4.1-flash-1214.md](./docs/gateways-v4.1-flash-1214.md) - OpenRouter's endpoint list and TokenDance's catalog records for `deepseek-v4.1-flash-1214` and `deepseek-flash-latest` (retrieved 2026-12-14)

## Notes

DeepSeek supports OpenAI-compatible and Anthropic-compatible API formats. The examples in this folder focus on the OpenAI-compatible path because it matches the existing SDK documentation style in this repository.
