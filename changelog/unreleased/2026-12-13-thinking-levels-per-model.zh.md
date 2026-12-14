# 每个模型列出其能区分的思考级别

- **Date:** 2026-12-13
- **Type:** feature
- **Scope:** `registry`, `base_client`, `openai_chat`, `integration`, `site`
- **PR:** [#383](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/383)
- **Breaking:** yes — `openai-chat` 对没有注册表行的端点，会为请求指定的 `thinking_level` 发送 `reasoning_effort`；`none` 不再发送 Gemini 的 `minimal` 或 Claude Sonnet 5.5 的 `between_tools`

[English](2026-12-13-thinking-levels-per-model.md)

## 改动内容

- MMSP-RFC-0014（[#382](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/382)）：`thinkingLevelsFor(model, clientType?)` / `thinking_levels_for(model, client_type=None)` 对任意模型 id，列出经某个客户端类型向该模型发送不同思考参数的级别，从低到高；只有 `none` 能关闭思考时才列出 `none`，客户端不发送思考参数、或六个级别发送不指明级别的相同参数时为空。`appliedThinkingLevelFor` / `applied_thinking_level_for` 给出某个级别实际运行的列出级别，`defaultThinkingLevelFor` / `default_thinking_level_for` 给出默认级别。三者按 `AutoLLMClient` 的方式路由，不读取 `CLIENT_TYPE`，在 `AutoLLMClient` 会抛出 `RoutingError` 时同样抛出。
- 发送相同参数的级别合并为一个，列在取值所对应名称的级别下，否则取其中最低的：`deepseek-v4-flash` 列出 `none`、`low`、`high`、`max`，其上的 `xhigh` 按 `high` 运行。
- 默认级别是厂商为不带 `thinking_level` 的请求写明的级别，否则取列出级别的中位数，偶数个时取靠上的那一个：GPT-6 Astra 为 `high`，GPT-5.4 为 `medium`。每个列出级别的模型都有默认级别，`openai-chat` 也不例外，因此宿主总是保存一个明确的级别；不带级别的请求仍然什么都不发送。
- 各客户端的级别映射从客户端类移入其目录下不引入任何 SDK 的 `thinking` 模块，由客户端调用。每个客户端类新增 `thinkingLevels(model)`、`appliedThinkingLevel(model, level)` 与 `defaultThinkingLevel(model)`（Python 中为类方法 `thinking_levels`、`applied_thinking_level`、`default_thinking_level`）；`ClientPlugin` 新增 `thinkingParams` / `thinking_params`，由模型 id 启用的插件借此修改参数，如 `GptPlugin` 处理 GPT-6 的 `none`。
- `SupportedModel` 新增 `thinking_levels` 与 `default_thinking_level`，按该行的客户端填入：399 个条目中有 283 个列出级别，且都带有默认级别。八个从不推理的模型的 OpenRouter 行（`cohere/command-a`、`meta-llama/llama-4-maverick`、`meta-llama/llama-4-scout`、`mistralai/codestral-2508`、`mistralai/ministral-14b-2512`、`perplexity/sonar-pro`、`perplexity/sonar`、`qwen/qwen3-coder-next`）不列出级别。
- `mmsp` 客户端取模型 id 所属系列对应的厂商客户端的级别，因此 Penguin Go 的八行与 Google、DeepSeek 端点上的同一模型列出相同的级别与默认级别。
- 网关的行（`openai-responses`、`ant-messages`，以及未写明默认级别的 `openai-chat` 行）在列出该级别时，取其模型的厂商写明的默认级别，与 Penguin Go 一致，使同一模型在各端点上的默认级别相同：Claude Haiku 5.5 在 OpenRouter 与 OpenCode Go 上同 Anthropic 一样默认为 `medium`。24 个网关行改用厂商写明的默认级别而非中位数，例如 `anthropic/claude-opus-5.5`、GPT-5.5、GPT-5.6、GPT-6 Luna、GPT-6.1 各行与 Gemini 3.6、3.8、4 Argon、4 Carbon 各行改为 `medium`，MiniMax M4 与 M3.1-Flash 各行改为 `max`，Claude 4.6 至 4.8 与 MiniMax M3 各行改为 `none`。
- 厂商模型无法关闭思考时，`openai-responses` 与 `ant-messages` 对 `none` 发送 `low`：OpenRouter 对 `anthropic/claude-opus-5.5` 的 `none` 返回 400 "Reasoning is mandatory for this endpoint and cannot be disabled"。Opus 5 与 Sonnet 5 以外的 Claude 5 与 5.5 模型、Gemini 3 与 4 模型、MiniMax M2.x、M3.1-Flash 与 M4、GPT-6 Astra、GPT-6.1 Sol 与 GPT-6.2、`gpt-oss-120b` 以及 GPT Pro 模型在这两个客户端上不再列出 `none`。
- 设置 `thinking_level` 时，`openai-chat` 以该级别的名称发送 `reasoning_effort`，不设置时什么都不发送。对有注册表行的模型与端点，它只发送该行列出的级别，其他级别在 `MMSP_DEBUG` 下记录一行。九个目录行依据其端点的文档列出级别：Fireworks 的 DeepSeek V4 与 V4.1、GLM 5.2 与 Kimi K3 各行，SiliconFlow 的 `deepseek-ai/DeepSeek-V4-Flash`，以及 DashScope 的 `MiniMax/MiniMax-M4`。vLLM 适配器保留其聊天模板开关，`mistral` 插件保留其自身的映射。
- 请求修正：
  - `zai-official` 向 GLM-5.2 发送其归并后的取值：`low` 到 `high` 发送 `high`，`xhigh` 与 `max` 发送 `max`；对 5.2 之前会忽略该取值的 GLM 各代不再发送 `reasoning_effort`。
  - `moonshot-official` 对始终思考且拒绝 `{"type": "disabled"}` 的 Kimi K2.7 Code，`none` 也发送 `{"type": "enabled", "keep": "all"}`，因此它不列出级别。
  - `openai-official` 对 GPT-5.4、GPT-5.4 Mini 与 Nano 以及 GPT-5.5 的 `max` 发送 `xhigh`；对只接受 `medium` 到 `xhigh` 的 GPT-5.4 Pro 与 GPT-5.5 Pro，`none` 与 `low` 发送 `medium`，`max` 发送 `xhigh`。
  - `anthropic-official` 对 Claude Haiku 5.5 的 `none` 发送 `{"type": "disabled"}`（Anthropic 文档写明它在 `high` 及以下的思考档位接受该值），此前发送的是 `low` 档位的自适应思考。
  - Gemini 的 `minimal` 与 Claude Sonnet 5.5 的 `between_tools` 仍会思考，因此 `none` 不再发送它们：在这些模型上，`none` 按最低的列出级别运行并发送该级别的内容，即 Gemini 3 Flash、3.5 与 3.6 Flash 以及各 Flash-Lite 模型上为 `low`，Nano Banana 上为 `medium`，各 Flash Image 模型上为 `high`，Sonnet 5.5 上为 `low` 档位的自适应思考，Sonnet 5.5 列出 `low` 到 `max`。各 Flash Image 模型只列出 `high`。文档默认级别为 `minimal` 的 Flash-Lite 与 Flash Image 模型改取其级别的中位数，分别为 `medium` 与 `high`。
- 设置 `MMSP_DEBUG` 时，按另一级别运行的请求会输出一行 `MMSP thinking level xhigh runs as high on deepseek-v4-flash (DeepSeekOfficialClient)`，TypeScript 输出到控制台，Python 输出到 stderr。
- MMSP 服务端的 `GET /v1/models` 列出每个模型的思考字段，由该行的模型 id 与客户端类型推导。
- 站点的 `models.json` 携带这些字段；configuration、models、client 与 server 页面以及各 skill 的 API 参考对其作了说明。
- 站点的模型索引在 1280 像素及以上宽度新增“思考”列：六个级别排成阶梯，列出的级别着色、默认级别最深，`none` 画成圆环，旁边写出默认级别的名称；调用代码对话框在任何宽度下都以文字列出级别。
- Playground 的思考级别菜单只列出所选模型的级别，数据来自新的 `POST /api/thinking` 路由（手动输入的模型 id 同样适用），并预选默认级别，因此每条消息都带有明确的级别。`none` 显示为“None (off)”；不列出级别的模型显示为禁用的“Not sent”。“Default”选项已移除。

## 兼容性

- 对没有注册表行的端点在 `openai-chat` 上设置 `thinking_level` 的调用方，现在会发送 `reasoning_effort`。拒绝该字段的端点会使请求失败；对这类端点不设 `thinking_level`，即发送与以前相同的请求。
- 对支持 `minimal` 的 Gemini 模型或 Claude Sonnet 5.5 以 `none` 发出的请求，现在按其上方最低的级别运行，思考比以前多；任何请求都不再发送 `minimal` 或 `between_tools`。
