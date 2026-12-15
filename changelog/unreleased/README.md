# Unreleased

[中文版](README.zh.md)

- [2026-12-15] The status probe let a target set its own `thinking_level`, checked against the levels `thinking_info` lists for it, and its own `max_tokens`, and asked Claude Haiku 5.5 on Bedrock at `high` with 4,096 tokens and its thinking text checked; the other targets kept the run-wide `low` and 1024. ([details](2026-12-15-status-haiku-thinking-level.md), [#396](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/396))
