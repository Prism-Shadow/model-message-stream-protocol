# Unreleased

[中文版](README.zh.md)

- [2026-12-09] MMSP-RFC-0012, edited in place and retitled Usage and Prices by Modality, split every `UsageMetadata` bucket into a `ModalityCounts` (`text`, `image`, `video`, `audio`, and `tool` for billed calls) and gave `ModelPricing` three `ModalityPrices` sets keyed like the buckets, with no thinking price, one `computeCost` formula and text prices on the Model Index, for MMSP 0.6.0; MMSP-RFC-0003, edited in place, counted the usage of every non-chat endpoint by modality and sent the image items of an image-generation message as reference images. ([details](2026-12-09-modality-usage-prices-rfc.md), [#365](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/365))
