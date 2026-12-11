# MMSP-RFC-0013: Unknown Event Reports

- **Date:** 2026-12-11
- **Type:** process
- **Scope:** `design`
- **PR:** [#379](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/379)

[中文版](2026-12-11-rfc-0013-unknown-event-reports.zh.md)

## What changed

- [MMSP-RFC-0013](../../design/rfcs/MMSP-RFC-0013-unknown-event-reports.md) proposed `on_unknown_event` (Python) / `onUnknownEvent` (TypeScript) on `AutoLLMClient`: without `MMSP_DEBUG`, every unrecognized event is handed to it as an `UnknownEventError` that is not raised, and then skipped as before. The Python client also logs each one at `DEBUG` on the `mmsp` logger, which MMSP gives no handler or level.
