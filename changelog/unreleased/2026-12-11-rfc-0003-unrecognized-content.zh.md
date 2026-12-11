# MMSP-RFC-0003：已知事件中的未知内容属于不认识的事件

- **Date:** 2026-12-11
- **Type:** process
- **Scope:** `design`
- **PR:** [#378](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/378)

[English](2026-12-11-rfc-0003-unrecognized-content.md)

## 变更内容

- [MMSP-RFC-0003](../../design/rfcs/MMSP-RFC-0003-message-requests.zh.md#41-客户端产出什么) §4.1 写明：已知事件中的未知条目、内容块、delta 类型或 delta 字段属于不认识的事件，照常跳过，设置 `MMSP_DEBUG` 时抛出 `UnknownEventError`；客户端须映射上游发送的每个事件与字段，或将其列为忽略并写明理由，并接受其服务端点表示同一内容的每种拼写。Introduction 记下了促成这一修订的 DeepSeek summary 通道案例。
