# MMSP-RFC-0003 specified how to validate Gemini Omni video settings

- **Date:** 2026-12-16
- **Type:** process
- **Scope:** `design`
- **PR:** [#403](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/403)

[中文版](2026-12-16-omni-video-validation-rfc.zh.md)

## What changed

- [MMSP-RFC-0003 §6.4](../../design/rfcs/MMSP-RFC-0003-message-requests.md) specified the aspect ratios, resolutions and durations for Gemini Omni 1.2 Flash and 1.1 Flash. The client must report invalid settings and supported values before it fetches reference images or requests generation.
