# MMSP-RFC-0014：按模型的思考等级

- **Date:** 2026-12-13
- **Type:** process
- **Scope:** `design`
- **PR:** [#382](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/382)

[English](2026-12-13-rfc-0014-thinking-levels-per-model.md)

## 变更内容

- [MMSP-RFC-0014](../../design/rfcs/MMSP-RFC-0014-thinking-levels-per-model.zh.md) 提出在 `SupportedModel` 上增加 `thinking_levels` 与 `default_thinking_level`：前者是向该行模型发送互不相同思考参数的等级，由其客户端的等级映射推导；后者是请求不带 `thinking_level` 时运行的等级。`thinkingLevelsFor` / `thinking_levels_for`、`appliedThinkingLevelFor` / `applied_thinking_level_for` 与 `defaultThinkingLevelFor` / `default_thinking_level_for` 可为任意模型 id 与客户端类型推导它们，每个客户端类也以静态方法提供同样三项。
- 它还规定：客户端发送上游归并后的值（GLM-5.2），省略上游忽略的值（5.2 之前的 GLM）；未列出的等级仍静默降级，并在 `MMSP_DEBUG` 下输出一行；MMSP 服务端的 `GET /v1/models` 携带这两个字段；以及覆盖每种客户端类型与注册表每一行的一致性测试。
