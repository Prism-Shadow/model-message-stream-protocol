# 更正 `openai-chat` 发送思考等级的说明

- **Date:** 2026-12-18
- **Type:** process
- **Scope:** `design`, `site`, `README`, `skills`
- **PR:** [#405](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/405)

[English](2026-12-18-openai-chat-thinking-rfc.md)

## 变更内容

- **`openai-chat`** 的 [MMSP-RFC-0003 §6.3](../../design/rfcs/MMSP-RFC-0003-message-requests.zh.md#63-思考等级) 条目明确了何时发送 `reasoning_effort`，并单列了 Mistral 和 vLLM 的映射规则。
- **`thinking_level`** 在 README、配置指南和 SDK Skill 参考文档中的说明区分了未设置等级、显式指定 `none` 和注册表未列出所选等级的情况。
