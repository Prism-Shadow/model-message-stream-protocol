# 未发布

[English](README.md)

- [2026-12-14] 状态探测只监测 TokenDance 的四个通道：经由 `deepseek-official` 的 `deepseek-flash-latest`（该网关对 DeepSeek 最新 Flash 的别名）取代 `openai-responses` 上的 `deepseek-v4.1-flash` 与 `ant-messages` 上的 `deepseek-v4.1-flash-1017`，另有 `glm-5.3-flash`、`qwen3.8-flash` 与 `hy4-flash`；共 8 个目标。([详情](2026-12-14-status-tokendance-targets.zh.md), [#393](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/393))
- [2026-12-14] MMSP-RFC-0012 §4 只为网页工具保留按次单价：对话或图像行不为厂商另收的搜索费用存放价格，其客户端仍把这些调用计入 `response_tokens.tool`。([详情](2026-12-14-rfc-0012-search-unpriced.zh.md), [#390](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/390))
- [2026-12-14] `mmsp` 客户端把 Penguin Go 等 MMSP 0.5 服务器的数字用量读作文本 token（这些数字曾让 0.6.0 上的第一次状态运行中止），状态探测在无法读取某个目标的回答时把该目标记为 `down`，不再中止整次运行。([详情](2026-12-14-status-probe-0-6-0.zh.md), [#391](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/391))
- [2026-12-14] 在 1.0 之前，MMSP 0.6 的客户端与服务器把 MMSP 0.5 对端经由线路发来的数字用量分桶（事件、错误与历史中的）读作文本 token。([详情](2026-12-14-backward-compatibility.zh.md), [#391](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/391))
- [2026-12-14] MMSP-RFC-0012 §8 把线路定为第二处读取侧例外，直至 1.0：0.6 的读取方把 0.5 对端在事件、请求消息与错误对象中发送的数字用量分桶读作文本 token；反方向仍不转换。([详情](2026-12-14-rfc-0012-wire-usage.zh.md), [#392](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/392))
