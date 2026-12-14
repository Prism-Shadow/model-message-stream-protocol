# MMSP-RFC-0014：按模型的思考等级

- **Date:** 2026-12-13
- **Type:** process
- **Scope:** `design`
- **PR:** [#382](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/382)

[English](2026-12-13-rfc-0014-thinking-levels-per-model.md)

## 变更内容

- [MMSP-RFC-0014](../../design/rfcs/MMSP-RFC-0014-thinking-levels-per-model.zh.md) 提出在 `SupportedModel` 上增加 `thinking`，即由该行客户端的等级映射推导出的 `ThinkingInfo`：`levels`，向该行模型发送互不相同思考参数的等级；`default`，厂商为不带等级的请求写明的等级，否则取 `levels` 的中位数；`applies_as`，其他每个等级实际运行的列出等级。只有 `none` 能关闭思考时才列出 `none`：Gemini 的 `minimal` 与 Claude Sonnet 5.5 的 `between_tools` 仍会思考，不再发送，`none` 在这些模型上按其上方最低的等级运行。每个列出等级的行都带有默认等级，因此宿主总是保存一个明确的等级。一个函数 `thinkingInfo` / `thinking_info` 可为任意模型 id 与客户端类型推导它；它与 `ThinkingInfo` 是仅有的新增导出，API 随 0.6.0 发布，不提供废弃别名。
- 它还规定：客户端发送上游归并后的值（GLM-5.2），省略上游忽略的值（5.2 之前的 GLM），只发送上游接受的值（GPT-5.4、GPT-5.5 及其 Pro，Kimi K2.7 Code）；厂商模型无法关闭思考时，网关以 `low` 代替 `none`；Penguin Go 的各行取其所服务厂商模型的等级，每个网关行取其厂商写明的默认等级；`openai-chat` 只在请求指定时发送 `reasoning_effort`，对目录中的端点只发送其行列出的等级；未列出的等级仍静默降级，并在 `MMSP_DEBUG` 下输出一行；MMSP 服务端的 `GET /v1/models` 携带 `thinking`；以及覆盖每种客户端类型与注册表每一行的一致性测试。
