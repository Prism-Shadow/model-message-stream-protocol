# Read the numeric usage of traces saved by 0.5 as text until 1.0

- **Date:** 2026-12-09
- **Type:** feature
- **Scope:** `integration`, `tests`
- **PR:** [#366](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/366)

[中文版](2026-12-09-backward-compatibility.zh.md)

## What changed

- `normalize_legacy_usage` / `normalizeLegacyUsage` and `normalize_legacy_history_usage` / `normalizeLegacyHistoryUsage` were added in `integration/legacy_usage.py` / `integration/legacyUsage.ts`, not exported from the package root. A usage bucket that is a number, as MMSP 0.5.x and earlier wrote it, is read as text tokens (`textCounts(n)`); a null bucket stays null, and a `ModalityCounts` passes through.
- The conversion is applied only where saved files are read back: trace files opened in the tracer's file viewer, including the tracer served inside the playground. Clients, histories passed to the stateful calls and the `UsageMetadata` type take the `ModalityCounts` shape alone ([UsageMetadata counted by modality](2026-11-28-modality-usage.md)).

## Removal in 1.0

- Trace files saved by 0.5.x keep showing their usage, as text tokens, with no action needed; they are not rewritten on disk.
- MMSP 1.0 removes both modules and every call to them; from then on a numeric bucket in a trace file is not read.
