# 每个模型列出其能区分的思考级别

- **Date:** 2026-12-13
- **Type:** feature
- **Scope:** `registry`, `base_client`, `zai_official`, `integration`, `site`
- **PR:** [#383](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/383)

[English](2026-12-13-thinking-levels-per-model.md)

## 改动内容

- MMSP-RFC-0014（[#382](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/382)）：`thinkingLevelsFor(model, clientType?)` / `thinking_levels_for(model, client_type=None)` 对任意模型 id，列出经某个客户端类型向该模型发送不同思考参数的级别，从低到高；客户端不发送思考参数、或六个级别发送相同参数时为空。`appliedThinkingLevelFor` / `applied_thinking_level_for` 给出某个级别实际运行的列出级别，`defaultThinkingLevelFor` / `default_thinking_level_for` 给出不带 `thinking_level` 的请求所运行的列出级别（厂商有文档时）。三者按 `AutoLLMClient` 的方式路由，不读取 `CLIENT_TYPE`，在 `AutoLLMClient` 会抛出 `RoutingError` 时同样抛出。
- 发送相同参数的级别合并为一个，以参数值同名的级别列出，否则以其中最低的级别列出：`deepseek-v4-flash` 列出 `none`、`low`、`high`、`max`，其上 `xhigh` 按 `high` 运行。
- 各客户端的级别映射从客户端类移入其目录下不导入任何 SDK 的 `thinking` 模块，由客户端调用。每个客户端类新增 `thinkingLevels(model)`、`appliedThinkingLevel(model, level)` 和 `defaultThinkingLevel(model)`（Python 中为 classmethod `thinking_levels`、`applied_thinking_level`、`default_thinking_level`）；`ClientPlugin` 新增 `thinkingParams` / `thinking_params`，由模型 id 启用的插件通过它修改思考参数，如 `GptPlugin` 处理 GPT-6 的 `none`。
- `SupportedModel` 新增 `thinking_levels` 和 `default_thinking_level`，由条目的客户端推导：399 个条目中 276 个列出级别，108 个带默认级别。OpenRouter 上八个从不推理的模型（`cohere/command-a`、`meta-llama/llama-4-maverick`、`meta-llama/llama-4-scout`、`mistralai/codestral-2508`、`mistralai/ministral-14b-2512`、`perplexity/sonar-pro`、`perplexity/sonar`、`qwen/qwen3-coder-next`）不列出级别。
- `zai-official` 向 GLM-5.2 发送其实际采用的档位：`low` 至 `high` 发送 `high`，`xhigh` 和 `max` 发送 `max`；对忽略该参数的 GLM-5.2 之前的各代不再发送 `reasoning_effort`。
- `moonshot-official` 对始终思考、拒绝 `{"type": "disabled"}` 的 Kimi K2.7 Code，`none` 也发送 `{"type": "enabled", "keep": "all"}`，因此它不列出级别。
- 设置 `MMSP_DEBUG` 时，以会按其他级别运行的级别发出的请求记录一行日志：`MMSP thinking level xhigh runs as high on deepseek-v4-flash (DeepSeekOfficialClient)`，TypeScript 写入控制台，Python 写入 stderr。
- MMSP 服务器的 `GET /v1/models` 为每个模型列出 `thinking_levels` 和 `default_thinking_level`，由该行的模型 id 与客户端类型推导。
- 站点的 `models.json` 带上这两个字段；配置、模型、客户端、服务器页面以及 skills 的 API 参考均作了说明。
