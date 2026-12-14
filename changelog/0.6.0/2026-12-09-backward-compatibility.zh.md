# 在 1.0 之前把 0.5 保存的 trace 中的数字用量读作文本

- **Date:** 2026-12-09
- **Type:** feature
- **Scope:** `integration`, `tests`
- **PR:** [#366](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/366)

[English](2026-12-09-backward-compatibility.md)

## 变更内容

- 在 `integration/legacy_usage.py` / `integration/legacyUsage.ts` 中新增 `normalize_legacy_usage` / `normalizeLegacyUsage` 与 `normalize_legacy_history_usage` / `normalizeLegacyHistoryUsage`，不从包根导出。MMSP 0.5.x 及更早版本写下的数字用量分桶读作文本 token（`textCounts(n)`）；null 分桶保持 null，`ModalityCounts` 原样通过。
- 转换只作用于读回已保存文件的位置：tracer 文件查看器打开的 trace 文件，包括 playground 内提供的 tracer。客户端、传给有状态调用的历史以及 `UsageMetadata` 类型只接受 `ModalityCounts` 形态（[所有客户端按模态统计 UsageMetadata](2026-11-28-modality-usage.zh.md)）。

## 1.0 中移除

- 0.5.x 保存的 trace 文件无需任何操作即可继续以文本 token 显示用量；磁盘上的文件不会被改写。
- MMSP 1.0 会移除这两个模块及其所有调用；此后 trace 文件中的数字分桶将不再被读取。
