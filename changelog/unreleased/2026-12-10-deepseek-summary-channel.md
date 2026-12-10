# DeepSeek reasoning streamed on the Responses summary channel

- **Date:** 2026-12-10
- **Type:** fix
- **Scope:** `deepseek_official`, `tests`
- **PR:** [#373](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/373)

[中文版](2026-12-10-deepseek-summary-channel.zh.md)

## What changed

- `deepseek-official` read `response.reasoning_summary_text.delta` as thinking, as well as `response.reasoning_text.delta`. TokenDance's Responses path for `deepseek-v4.1-flash` streams DeepSeek's raw chain of thought on the summary channel. The client had dropped it, so those turns kept no `thinking.done` and replayed no reasoning item.
- The replay is unchanged: a `reasoning` item rebuilt from the thinking text as `reasoning_text` content, whichever channel streamed it. TokenDance accepts it and renders it into the prompt.
- `response.reasoning_summary_part.added`, `response.reasoning_summary_part.done` and `response.reasoning_summary_text.done` became known lifecycle events, so an `MMSP_DEBUG` run no longer raises `UnknownEventError` on them.
