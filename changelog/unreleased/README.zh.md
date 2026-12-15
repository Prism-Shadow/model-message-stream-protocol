# Unreleased

[English](README.md)

- [2026-12-14] 59 个对话与图像行（Gemini、Anthropic 与 Bedrock 上的 Claude、`ant-messages` 网关行、Perplexity Sonar）去掉了厂商另收的搜索费用的按次单价；其客户端仍把这些调用计入 `response_tokens.tool`，按 0 计价，网页工具行保留按次单价。([详情](2026-12-14-drop-search-surcharge.zh.md), [#389](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/389))
