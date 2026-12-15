# Read the numeric usage an MMSP 0.5 peer sends over the wire as text until 1.0

- **Date:** 2026-12-14
- **Type:** fix
- **Scope:** `wire`, `mmsp`, `integration`, `tests`
- **PR:** [#391](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/391)

[中文版](2026-12-14-backward-compatibility.zh.md)

## What changed

- `decode_wire` / `decodeWire` read a `usage_metadata` whose buckets are numbers, as MMSP 0.5.x and earlier send it, with `normalize_legacy_usage` / `normalizeLegacyUsage`: a number `n` became `text_counts(n)` / `textCounts(n)`, a null bucket stayed null, and a `ModalityCounts` passed through. It applied to the events an `mmsp` client reads from an MMSP server and to the messages an MMSP server reads from a client, so a 0.6 client of a 0.5 server, and a 0.6 server of a 0.5 client, got usage in the 0.6 shape.
- The `mmsp` client read the `usage_metadata` of an error a 0.5 server reports, such as `EmptyResponseError` and `IncompleteStreamError`, the same way, in the `error` object of the `UpstreamError` it raises.
- The trace files of 0.5 were already read this way ([0.6.0](../0.6.0/2026-12-09-backward-compatibility.md)); the wire became the second place, with the same helpers ([MMSP-RFC-0012](../../design/rfcs/MMSP-RFC-0012-thinking-priced-as-output.md#8-compatibility) §8, [#392](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/392)).

## Removal in 1.0

- Callers need no action: a 0.6 client keeps reading a 0.5 server, such as Penguin Go's, and a 0.6 server keeps reading a 0.5 client, their numeric usage counted as text tokens.
- The other direction is not converted: an `mmsp` client of 0.5 reading a server of 0.6 receives `ModalityCounts` objects where it expects numbers, and has to move to 0.6.
- MMSP 1.0 removes this reading together with the trace-file one; from then on a numeric bucket on the wire is not read.
