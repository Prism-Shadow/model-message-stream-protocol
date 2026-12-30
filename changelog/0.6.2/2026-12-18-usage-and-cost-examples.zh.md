# 修正按模态统计用量与估算费用的示例

- **Date:** 2026-12-18
- **Type:** process
- **Scope:** `site`, `README`, `skills`
- **PR:** [#406](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/406)

[English](2026-12-18-usage-and-cost-examples.md)

## 变更内容

- 中英文 README、站点文档和 SDK 参考文档区分了缓存输入、未缓存输入、思考和正文输出。流式示例按模态列出用量，将工具调用次数单独计数。
- 用量指南说明了如何按模型、端点和客户端选取单价，列出了 DeepSeek 语音合成在不同端点的价格，并用 6 秒的 720p Gemini Omni 视频演示了如何计算视频输出费用。
