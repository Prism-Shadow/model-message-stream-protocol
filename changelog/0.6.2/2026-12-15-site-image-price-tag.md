# Models page: the Chinese image price tag in full

- **Date:** 2026-12-15
- **Type:** fix
- **Scope:** `site`
- **PR:** [#400](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/400)

[中文版](2026-12-15-site-image-price-tag.zh.md)

## What changed

- On `/zh/models/`, the tag before a price that is an image price, where a set has no text price, read 「图像」 instead of 「图」, the whole word like the 「视频」 and 「音频」 tags beside it and the image modality's name in the price tooltip; the per-call tag stayed 「次」, and the English page kept `img`.
