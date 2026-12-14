# TokenDance DeepSeek rows keep their thinking

- **Date:** 2026-12-10
- **Type:** fix
- **Scope:** `registry`, `deepseek_official`, `site`, `tests`
- **PR:** [#373](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/373)

[中文版](2026-12-10-tokendance-deepseek-thinking.zh.md)

## What changed

- The TokenDance rows `deepseek-v4.1-flash` and `deepseek-v4-flash-0731` switched client from `deepseek-official` to `openai-responses`, on the same `https://tokendance.space/gateway/v1` Responses path, with unchanged pricing, context window and modalities. The gateway streams DeepSeek's chain of thought on the summary channel, `response.reasoning_summary_text.delta`, with a reasoning item carrying an `encrypted_content`. `openai-responses` keeps it as thinking with `channel: "summary"` and that `encrypted_content` in `fidelity`, replays it as a `summary_text` reasoning item with its `encrypted_content`, and sends the thinking level as `reasoning.effort`. TokenDance accepts every effort it sends, `none` through `max`, for both ids.
- `deepseek-official` read `response.reasoning_summary_text.delta` as thinking, as well as `response.reasoning_text.delta`, and replays it as `reasoning_text` content whichever channel streamed it. `response.reasoning_summary_part.added`, `response.reasoning_summary_part.done` and `response.reasoning_summary_text.done` became known lifecycle events, so an `MMSP_DEBUG` run no longer raises `UnknownEventError` on them.
- The models page's TokenDance paragraph names `openai-responses` for `deepseek-v4.1-flash`.
