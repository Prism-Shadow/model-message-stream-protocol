# Models page: the image price tag in full

- **Date:** 2026-12-15
- **Type:** fix
- **Scope:** `site`
- **PR:** [#400](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/400)

[中文版](2026-12-15-site-image-price-tag.zh.md)

## What changed

- The tag before a price that is an image price, where a set has no text price, read 「图像」 on `/zh/models/` instead of 「图」 and `image` on `/models/` instead of `img`, the whole word like the video and audio tags beside it and the image modality's name in the price tooltip; the per-call tag stayed 「次」 / `call`.
