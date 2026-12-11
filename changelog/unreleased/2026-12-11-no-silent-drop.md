# Clients name every upstream event they skip

- **Date:** 2026-12-11
- **Type:** fix
- **Scope:** `minimax_official`, `moonshot_official`, `openai_chat`, `ant_messages`, `tests`
- **PR:** [#377](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/377)

[中文版](2026-12-11-no-silent-drop.zh.md)

## What changed

- `minimax_official` read `response.reasoning_summary_text.delta` as thinking, as well as `response.reasoning_text.delta`, and listed `response.reasoning_summary_part.added`, `response.reasoning_summary_part.done` and `response.reasoning_summary_text.done` as known lifecycle events. The `encrypted_content` TokenDance puts on MiniMax's reasoning item stayed unread, with the reason in a comment: a replay of the thinking text alone was billed the same input and cached tokens as one carrying it.
- A refusal became text output: `response.refusal.delta` turned into `text.delta` items on `openai-official`, `openai-responses`, `deepseek-official` and `minimax-official`, with `response.refusal.done` listed as a lifecycle event, and the Chat Completions `refusal` delta field turned into `text.delta` items with `item_id` `refusal` on `openai-chat`, `openai-chat-vllm-adapter`, `zai-official` and `moonshot-official`.
- `moonshot_official` read the cache hits from a top-level `usage.cached_tokens`, which the Kimi API schema lists, when `prompt_tokens_details` carries none.
- With `MMSP_DEBUG` set, `UnknownEventError` was also raised for unknown content inside a known event: a Responses item of another type on `response.output_item.added` (`openai-official`, `openai-responses`, `deepseek-official`, `minimax-official`), a Messages block or delta of another type (`anthropic-official`, `ant-messages`), and a non-empty Chat Completions delta field other than `role`, `content`, `tool_calls`, `reasoning_content`, `reasoning` and `reasoning_details` (`openai-chat`, `openai-chat-vllm-adapter`, `zai-official`, `moonshot-official`). Without it, such content was skipped as before.
- `google-official` and `google-genai` stated in comments why they leave the built-in tools' token counts unread.
- `.github/ci/stream-fixtures.json` collected thirteen upstream streams: the captures of MiniMax-M3 on api.minimax.io, `minimax-m4` on TokenDance, `gpt-6-astra` on api.openai.com, `kimi-k3` on api.moonshot.cn, and GLM-5.2 on api.z.ai, OpenRouter and SiliconFlow; TokenDance's DeepSeek summary channel as trimmed from its capture; Anthropic's documented tool-use and extended-thinking streams; and synthetic refusals on both OpenAI protocols and a synthetic Kimi usage block. `test_unknown_events.py` and `unknown-events.test.ts` replayed each through every client listed for it with `MMSP_DEBUG` set and compared the done items, finish reason and usage.
- The `mmsp-dev` skill gained the rule that a client never drops an upstream field or event silently.
