# 未发布

[English](README.md)

- [2026-12-09] MMSP-RFC-0012 在原文上修改，改题为按模态计量与计价：`UsageMetadata` 的每个分桶拆成 `ModalityCounts`（`text`、`image`、`video`、`audio`，以及表示计费调用的 `tool`），`ModelPricing` 改为与分桶同名的三套 `ModalityPrices`，不设思考单价，以同一个 `computeCost` 公式计算费用，模型索引显示文本单价，随 MMSP 0.6.0 发布；MMSP-RFC-0003 在原文上修改，按模态计量每个非对话端点的用量，并把图像生成消息中的图像项作为参考图发送。([详情](2026-12-09-modality-usage-prices-rfc.zh.md), [#365](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/365))
