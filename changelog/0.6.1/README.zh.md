# 0.6.1

[English](README.md)

- [2026-12-14] 状态探测只监测 TokenDance 的四个通道：经由 `deepseek-official` 的 `deepseek-flash-latest`（该网关对 DeepSeek 最新 Flash 的别名）取代 `openai-responses` 上的 `deepseek-v4.1-flash` 与 `ant-messages` 上的 `deepseek-v4.1-flash-1017`，另有 `glm-5.3-flash`、`qwen3.8-flash` 与 `hy4-flash`；共 8 个目标。([详情](2026-12-14-status-tokendance-targets.zh.md), [#393](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/393))
- [2026-12-14] 模型索引为含多个价格的价格集合加上星号，其提示框列出全部价格；每个模型的思考级别改为一个电源标记加五个圆角块，默认级别使用强调色；全站悬停提示由 `title` 改为同一个自定义提示框。([详情](2026-12-14-site-catalog-polish.zh.md), [#387](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/387))
- [2026-12-14] 注册表新增 OpenRouter 上的 `deepseek/deepseek-v4.1-flash-1214` 与 TokenDance 上的 `deepseek-v4.1-flash-1214` 及其别名 `deepseek-flash-latest`（均用 `deepseek-official`），`deepseek-flash` 改为对应 DeepSeek-V4.1-Flash-1214 且价格不变，并调整了 1017 版本在两个网关上的价格。([详情](2026-12-14-deepseek-v4-1-flash-1214.zh.md), [#388](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/388))
- [2026-12-14] 59 个对话与图像行（Gemini、Anthropic 与 Bedrock 上的 Claude、`ant-messages` 网关行、Perplexity Sonar）去掉了厂商另收的搜索费用的按次单价；其客户端仍把这些调用计入 `response_tokens.tool`，按 0 计价，网页工具行保留按次单价。([详情](2026-12-14-drop-search-surcharge.zh.md), [#389](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/389))
- [2026-12-14] MMSP-RFC-0012 §4 只为网页工具保留按次单价：对话或图像行不为厂商另收的搜索费用存放价格，其客户端仍把这些调用计入 `response_tokens.tool`。([详情](2026-12-14-rfc-0012-search-unpriced.zh.md), [#390](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/390))
- [2026-12-14] `mmsp` 客户端把 Penguin Go 等 MMSP 0.5 服务器的数字用量读作文本 token（这些数字曾让 0.6.0 上的第一次状态运行中止），状态探测在无法读取某个目标的回答时把该目标记为 `down`，不再中止整次运行。([详情](2026-12-14-status-probe-0-6-0.zh.md), [#391](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/391))
- [2026-12-14] 在 1.0 之前，MMSP 0.6 的客户端与服务器把 MMSP 0.5 对端经由线路发来的数字用量分桶（事件、错误与历史中的）读作文本 token。([详情](2026-12-14-backward-compatibility.zh.md), [#391](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/391))
- [2026-12-14] MMSP-RFC-0012 §8 把线路定为第二处读取侧例外，直至 1.0：0.6 的读取方把 0.5 对端在事件、请求消息与错误对象中发送的数字用量分桶读作文本 token；反方向仍不转换。([详情](2026-12-14-rfc-0012-wire-usage.zh.md), [#392](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/392))
