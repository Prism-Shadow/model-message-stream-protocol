# 未发布

[English](README.md)

- [2026-12-10] 状态探测每次对每个目标只请求一次，并按完成、思考与工具参数三项检查评判：声明会思考却未返回思考、或工具参数不符合 schema 的渠道显示为降级，看板的悬停提示给出简短原因，`/status/` 以图标显示三项检查，并新增 Penguin Go 的 `deepseek-flash` 与经 `ant-messages` 的 TokenDance `deepseek-v4.1-flash-1017` 为探测目标，Bedrock 目标换为 `global.anthropic.claude-haiku-5-5`。([详情](2026-12-10-status-probe-checks.zh.md), [#374](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/374))
