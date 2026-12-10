# Unreleased

[中文版](README.zh.md)

- [2026-12-10] The status probe asked each target once per run and judged that answer on completion, thinking and tool arguments: a channel declared to think whose answer carried no thinking, or whose tool arguments broke the schema, showed as degraded, with a short reason in the board's tooltips, `/status/` showed the three checks as icons, and Penguin Go's `deepseek-flash` and TokenDance's `deepseek-v4.1-flash-1017` through `ant-messages` became targets, and Bedrock moved to `global.anthropic.claude-haiku-5-5`. ([details](2026-12-10-status-probe-checks.md), [#374](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/374))
- [2026-12-10] TokenDance's `deepseek-v4.1-flash` and `deepseek-v4-flash-0731` rows switched from `deepseek-official` to `openai-responses`, which keeps and replays the chain of thought the gateway streams on the Responses summary channel; `deepseek-official` reads that channel too. ([details](2026-12-10-tokendance-deepseek-thinking.md), [#373](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/373))
