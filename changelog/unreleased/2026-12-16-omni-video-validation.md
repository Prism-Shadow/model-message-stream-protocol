# Gemini Omni video settings checked before generation

- **Date:** 2026-12-16
- **Type:** fix
- **Scope:** `google_official`, `site`, `README`, `skills`
- **PR:** [#404](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/404)

[中文版](2026-12-16-omni-video-validation.zh.md)

## What changed

- `google-official` checked `video_config` for `gemini-omni-1.2-flash` and `gemini-omni-1.1-flash` before fetching an image or requesting generation. An invalid setting raised `UnsupportedParameterError` with the model, field, supplied value and supported values. ([MMSP-RFC-0003 §6.4](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/403))
- The README, configuration guide and SDK skill references explain how to use a `3:4` reference image for a `9:16` video and correct the setting named in the error.
