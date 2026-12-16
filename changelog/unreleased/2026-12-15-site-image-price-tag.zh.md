# 模型索引页：图像价格标签写全

- **Date:** 2026-12-15
- **Type:** fix
- **Scope:** `site`
- **PR:** [#400](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/400)

[English](2026-12-15-site-image-price-tag.md)

## 变更内容

- 价格组没有文本价、显示的是图像价时，价格前的标签在 `/zh/models/` 由「图」改为「图像」，在 `/models/` 由 `img` 改为 `image`，与旁边的视频、音频标签以及价格提示中图像模态的名称一样写全；按次计价的标签仍为「次」/ `call`。
