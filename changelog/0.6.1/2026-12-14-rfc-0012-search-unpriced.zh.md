# MMSP-RFC-0012 不再为对话模型的搜索计价

- **Date:** 2026-12-14
- **Type:** process
- **Scope:** `design`
- **PR:** [#390](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/390)

[English](2026-12-14-rfc-0012-search-unpriced.md)

## 变更内容

- [MMSP-RFC-0012](../../design/rfcs/MMSP-RFC-0012-thinking-priced-as-output.zh.md)「按模态计量与计价」以中英文原地修改，Introduction 中加入了负责人 2026-12-14 的决定。§4 保留按次计费、输出 `Web` 的行在 `response_tokens.tool` 上的按次单价，并禁止对话或图像行为厂商在 token 之外另收的搜索费用（Google grounding、Anthropic 与 Perplexity 的网页搜索）存放它；客户端仍对这些调用计数（§3），§5 按 0 为其计价。§6 的按次一行、§9 的一条不足（进行了搜索的一轮调用，算出的费用低于账单）与 §10 的一条理由随之更新。
