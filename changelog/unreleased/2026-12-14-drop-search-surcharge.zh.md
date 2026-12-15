# 对话与图像行不再为厂商另收的搜索费用计价

- **Date:** 2026-12-14
- **Type:** fix
- **Scope:** `registry`, `tests`, `site`, `skills`
- **PR:** [#389](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/389)

[English](2026-12-14-drop-search-surcharge.md)

## 变更内容

- 59 个注册表行去掉了 `response_tokens.tool` 中的按次单价，即厂商在 token 之外另收的搜索费用（[MMSP-RFC-0012](../../design/rfcs/MMSP-RFC-0012-thinking-priced-as-output.zh.md) §4）：`google-official` 上 Gemini 3 及以上的文本与图像行（14 行，每次 grounding 查询 $0.014）及 Penguin Go 上的对应行（8 行）；Anthropic 与 Amazon Bedrock 上的全部 `anthropic-official` 行（19 行，每次网页搜索 $0.01）；TokenDance 与 OpenCode Go 上的全部 `ant-messages` 行（15 行，网关未公布价格时存放的 Anthropic 网页搜索价格，¥0.07 或 $0.01）；以及 OpenRouter 的 `perplexity/sonar-pro`、`perplexity/sonar-reasoning-pro` 与 `perplexity/sonar`（3 行，每次请求 $0.005）。这些行的 token 单价不变。
- `google-official` 仍把 grounding 查询、`anthropic-official` 与 `ant-messages` 仍把 `server_tool_use.web_search_requests` 计入 `response_tokens.tool`；`computeCost` / `compute_cost` 按 0 为这些调用计价。
- 网页工具行保留按次单价：DeepSeek、TokenDance 与 Penguin Go 上的 `deepseek-search` 与 `deepseek-fetch`（每次请求 ¥0.005），以及 `jina-search` 与 `jina-fetch`（0）。
- 模型索引中，这些行的输出价格在悬停文本与接入代码中不再列出按次单价。用量文档、技能的数据模型参考与开发技能写明：对话或图像模型的搜索调用照常计数，但不计价。
