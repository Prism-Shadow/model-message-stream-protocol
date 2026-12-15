# 在 1.0 之前把 MMSP 0.5 对端经由线路发来的数字用量读作文本

- **Date:** 2026-12-14
- **Type:** fix
- **Scope:** `wire`, `mmsp`, `integration`, `tests`
- **PR:** [#391](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/391)

[English](2026-12-14-backward-compatibility.md)

## 变更内容

- `decode_wire` / `decodeWire` 用 `normalize_legacy_usage` / `normalizeLegacyUsage` 读取分桶为数字的 `usage_metadata`（MMSP 0.5.x 及更早版本发送的形态）：数字 `n` 读作 `text_counts(n)` / `textCounts(n)`，null 分桶保持 null，`ModalityCounts` 原样通过。它作用于 `mmsp` 客户端从 MMSP 服务器读到的事件，以及 MMSP 服务器从客户端读到的消息，因此 0.6 客户端连接 0.5 服务器、0.6 服务器接收 0.5 客户端时，用量都是 0.6 的形态。
- `mmsp` 客户端以同样的方式读取 0.5 服务器报告的错误（如 `EmptyResponseError` 与 `IncompleteStreamError`）所带的 `usage_metadata`，结果放在它抛出的 `UpstreamError` 的 `error` 对象中。
- 0.5 的 trace 文件此前已按此方式读取（[0.6.0](../0.6.0/2026-12-09-backward-compatibility.zh.md)）；线路成为第二处，使用同一组函数（[MMSP-RFC-0012](../../design/rfcs/MMSP-RFC-0012-thinking-priced-as-output.zh.md#8-兼容性) §8，[#392](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/392)）。

## 1.0 中移除

- 调用方无需任何操作：0.6 客户端可继续读取 0.5 服务器（如 Penguin Go 的服务器），0.6 服务器可继续接收 0.5 客户端，其数字用量计为文本 token。
- 反方向不做转换：0.5 的 `mmsp` 客户端读取 0.6 服务器时，会在期望数字的位置收到 `ModalityCounts` 对象，需要升级到 0.6。
- MMSP 1.0 会连同 trace 文件的读取一并移除这一读取方式；此后线路上的数字分桶将不再被读取。
