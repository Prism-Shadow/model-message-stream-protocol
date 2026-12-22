# 明确 Gemini Helium、Kimi K3.2 Flash 和 Claude 5.6 的思考等级

- **Date:** 2026-12-22
- **Type:** process
- **Scope:** `design`

[English](2026-12-22-model-effort-rfc.md)

## 变更内容

- **`thinking_level`** 在 [MMSP-RFC-0003 §6.3](../../design/rfcs/MMSP-RFC-0003-message-requests.zh.md#63-思考等级) 中补充了 Gemini Helium、Kimi K3.2 Flash、Claude Opus 5.6 和 Sonnet 5.6 的可选等级、默认等级与映射。
- **`anthropic-official`** 在 §6.2 中明确了对 Claude Opus 5.6 和 Sonnet 5.6 强制调用工具或启用快速模式时的报错规则。
