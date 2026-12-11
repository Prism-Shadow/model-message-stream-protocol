# 未发布

[English](README.md)

- [2026-12-11] MMSP-RFC-0013 提出在 `AutoLLMClient` 上增加 `on_unknown_event` / `onUnknownEvent`：未设置 `MMSP_DEBUG` 时，每个不认识的事件都作为不抛出的 `UnknownEventError` 交给它；Python 另在 `mmsp` logger 上记 `DEBUG` 日志。([详情](2026-12-11-rfc-0013-unknown-event-reports.zh.md), [#379](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/379))
- [2026-12-10] Vertex AI 上的 `gemini-4-hydrogen`（`google-genai`）与 TokenDance 上的 `hy4-flash`（`openai-responses`）加入注册表（条目由 397 增至 399），状态探测的 Vertex AI 目标由 `gemini-3.8-flash` 改为 `gemini-4-hydrogen`，TokenDance MiMo 目标由 `mimo-v2.6-flash` 改为 `hy4-flash`。([详情](2026-12-10-vertex-hydrogen-tokendance-hy4-flash.zh.md), [#375](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/375))
- [2026-12-10] 状态探测每次对每个目标只请求一次，并按完成、思考与工具参数三项检查评判：声明会思考却未返回思考、或工具参数不符合 schema 的渠道显示为降级，看板的悬停提示给出简短原因，`/status/` 以图标显示三项检查，并新增 Penguin Go 的 `deepseek-flash` 与经 `ant-messages` 的 TokenDance `deepseek-v4.1-flash-1017` 为探测目标，Bedrock 目标换为 `global.anthropic.claude-haiku-5-5`。([详情](2026-12-10-status-probe-checks.zh.md), [#374](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/374))
- [2026-12-10] TokenDance 的 `deepseek-v4.1-flash` 与 `deepseek-v4-flash-0731` 条目由 `deepseek-official` 改为 `openai-responses`，后者保留并回放网关在 Responses summary 通道上流式输出的思维链；`deepseek-official` 也读取该通道。([详情](2026-12-10-tokendance-deepseek-thinking.zh.md), [#373](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/373))
