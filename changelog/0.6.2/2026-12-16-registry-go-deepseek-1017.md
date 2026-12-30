# Registry: DeepSeek V4.1 Flash 1017 on Penguin Go

- **Date:** 2026-12-16
- **Type:** feature
- **Scope:** `registry`, `tests`
- **PR:** [#402](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/402)

[中文版](2026-12-16-registry-go-deepseek-1017.zh.md)

## What changed

- The registry listed `deepseek-v4.1-flash-1017` on Penguin Go, through the `mmsp` client with text and image input and a 1,000,000-token context window, expanding the registry to 428 entries. Its id, context window and price came from the relay's own catalog, `https://go.penguin.ooo/api/client/models`, read with a key on 2026-12-16. The row stored ¥1 input, ¥4 output and ¥0.02 cache read per million tokens, the off-peak half of the ¥2 / ¥8 / ¥0.04 list price, as `deepseek-flash` does.
- The test that a Penguin Go row lists the thinking levels of the same model on its vendor's endpoint, in `src_py/tests/test_thinking_levels.py` and `src_ts/tests/thinking-levels.test.ts`, compared a row whose id has no vendor row with the levels the vendor's own client derives for that id, `thinking_info(model, routed_client_type(model, None))` / `thinkingInfo(model, routedClientType(model, null))`, where it had failed such a row.
