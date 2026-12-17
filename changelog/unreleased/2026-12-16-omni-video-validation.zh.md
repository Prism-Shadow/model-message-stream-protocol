# Gemini Omni 在生成视频前校验参数

- **Date:** 2026-12-16
- **Type:** fix
- **Scope:** `google_official`
- **PR:** [#404](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/404)

[English](2026-12-16-omni-video-validation.md)

## 变更内容

- `google-official` 在下载参考图和请求生成之前校验 `gemini-omni-1.2-flash` 与 `gemini-omni-1.1-flash` 的 `video_config`。无效值会触发 `UnsupportedParameterError`，报错列出模型、字段、给定值和可用值。 ([MMSP-RFC-0003 §6.4](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/403))
