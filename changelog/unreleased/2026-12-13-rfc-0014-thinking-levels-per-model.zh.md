# MMSP-RFC-0014：按模型的思考等级

- **Date:** 2026-12-13
- **Type:** process
- **Scope:** `design`
- **PR:** [#382](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/382)

[English](2026-12-13-rfc-0014-thinking-levels-per-model.md)

## 变更内容

- [MMSP-RFC-0014](../../design/rfcs/MMSP-RFC-0014-thinking-levels-per-model.zh.md) 提出在 `SupportedModel` 上增加四个思考字段：`thinking_levels`，即向该行模型发送互不相同思考参数的等级，由其客户端的等级映射推导；`default_thinking_level`，即厂商为不带等级的请求写明的等级，否则取列表的中位数；`thinking_can_disable`，即 `none` 是关闭思考还是只要求最少的思考；以及 `openai-chat` 行上的 `thinking_omitted_by_default`。`thinkingLevelsFor` / `thinking_levels_for`、`appliedThinkingLevelFor` / `applied_thinking_level_for`、`defaultThinkingLevelFor` / `default_thinking_level_for` 与 `thinkingCanDisableFor` / `thinking_can_disable_for` 可为任意模型 id 与客户端类型推导它们，每个客户端类也以静态方法提供同样四项。
- 它还规定：客户端发送上游归并后的值（GLM-5.2），省略上游忽略的值（5.2 之前的 GLM），只发送上游接受的值（GPT-5.4、GPT-5.5 及其 Pro，Kimi K2.7 Code）；厂商模型无法关闭思考时，网关以 `low` 代替 `none`；Penguin Go 的各行取其所服务厂商模型的等级；`openai-chat` 只在请求指定时发送 `reasoning_effort`，对目录中的端点只发送其行列出的等级；未列出的等级仍静默降级，并在 `MMSP_DEBUG` 下输出一行；MMSP 服务端的 `GET /v1/models` 携带这些字段；以及覆盖每种客户端类型与注册表每一行的一致性测试。
