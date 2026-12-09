# 未发布

[English](README.md)

- [2026-12-09] `ModelPricing` 改为按模态分三组定价：`prompt_tokens`、`response_tokens` 与可选的 `cached_tokens`，每组是一个 `ModalityPrices`（`text`、`image`、`video`、`audio` 按每百万 token，`tool` 按次），不再有思考价格；导出 `price_of` / `priceOf` 与 `compute_cost` / `computeCost`，注册表每一行按厂商的模态价格重新表达，补全 14 个无价格的行，从 PenguinHarness 目录新增 16 行，模型索引恢复为显示文本价格的三个价格列。([详情](2026-12-09-modality-prices.zh.md), [#367](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/367))
- [2026-11-28] `google-official` 与 `google-genai` 把响应模态明细中的图像、视频或音频 token 计为 `response_tokens`，把文本计入 `thoughts_tokens`；`openai-speech` 的 `gemini` 插件对每个响应把 Gemini TTS 记为 ⌈音频秒数 × 25⌉ 个 `response_tokens`。([详情](2026-11-28-modality-usage.zh.md), [#366](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/366))
