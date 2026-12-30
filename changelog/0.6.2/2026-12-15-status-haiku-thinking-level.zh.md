# 状态探测以 `high` 与 4,096 token 询问 Bedrock 上的 Claude Haiku 5.5，并检查其思考文本

- **Date:** 2026-12-15
- **Type:** process
- **Scope:** `.github`, `tests`
- **PR:** [#396](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/396)

[English](2026-12-15-status-haiku-thinking-level.md)

## 变更内容

- `.github/status/probe.py` 读取 `targets.json` 中每个目标可选的 `thinking_level`，仅对该目标替代全局的 `thinking_level`。该级别不在 `thinking_info(model, client)` 为目标的模型与客户端列出的 `levels` 中时，运行在发出任何请求之前停止，并指出该目标；若该级别按另一级别运行，还会指出它实际运行的级别。
- 它以同样的方式读取每个目标可选的 `max_tokens`，替代全局的 `max_tokens`；取值不是正整数时，运行在发出任何请求之前停止，并指出该目标。在 `max_tokens` 处被截断的回答重试时，使用该目标自身预算的两倍。
- `targets.json` 以 `high` 与 4096 的 `max_tokens` 询问 Bedrock 上的 `global.anthropic.claude-haiku-5-5`（`anthropic-official`，`bedrock://us-east-1`），并声明 `"thinking": "text"`；其余 7 个目标沿用全局的 `low` 与 1024。由于全局开启了 `thinking_summary`，它的请求携带 effort 为 `high` 的自适应思考与 `display: "summarized"`；状态面板此前对它的思考检查显示 n/a，此后对其作出判定。
- `.github/status/test_probe.py` 验证：目标自身的级别与预算会被发送，其他目标沿用全局设置；在没有全局级别的运行中，目标自身的级别会开启思考检查；未知的级别、模型按另一级别运行的级别，或不是正整数的预算，会在加载目标时使运行停止。
