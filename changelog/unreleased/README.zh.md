# 未发布

[English](README.md)

- [2026-12-09] `ModelPricing` 改为按模态分三组定价：`prompt_tokens`、`response_tokens` 与可选的 `cached_tokens`，每组是一个 `ModalityPrices`（`text`、`image`、`video`、`audio` 按每百万 token，`tool` 按次），不再有思考价格；导出 `price_of` / `priceOf` 与 `compute_cost` / `computeCost`，注册表每一行按厂商的模态价格重新表达，补全 14 个无价格的行，从 PenguinHarness 目录新增 16 行，模型索引恢复为显示文本价格的三个价格列。([详情](2026-12-09-modality-prices.zh.md), [#367](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/367))
- [2026-12-09] 在 1.0 之前，tracer 把 MMSP 0.5.x 保存的 trace 文件中的数字用量分桶读作文本 token。([详情](2026-12-09-backward-compatibility.zh.md), [#366](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/366))
- [2026-11-28] 每个 `UsageMetadata` 分桶改为 `ModalityCounts`（`text`、`image`、`video`、`audio` 的 token 数与计费的 `tool` 调用次数），由各客户端按厂商的模态细分填写，`sumModalityCounts` / `sum_modality_counts` 给出分桶的 token 数；不兼容变更，随 0.6.0 发布。([详情](2026-11-28-modality-usage.zh.md), [#366](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/366))
