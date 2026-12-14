# MMSP-RFC-0014 按模型的思考等级

- Feature Name: `thinking_levels`
- Start Date: 2026-12-13
- RFC PR: [#382](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/382)
- Implementation PR: [#383](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/383)
- Kind: change

[English](MMSP-RFC-0014-thinking-levels-per-model.md)

## Abstract

注册表的每一行携带 **`thinking_levels`**，即向该模型发送**互不相同的思考参数**的思考等级，以及 **`default_thinking_level`**，即请求不带 `thinking_level` 时实际运行的等级。两者都**由客户端自身的等级映射推导**，从不逐行手写；**`thinkingLevelsFor`** / **`thinking_levels_for`** 可为任意模型 id 与客户端类型推导出它们。

## 1. Introduction

- **六个等级，行为更少**：每个客户端都接受全部六个 `ThinkingLevel`，并把不支持的等级映射到它能发送的最近一级（[MMSP-RFC-0003](MMSP-RFC-0003-message-requests.zh.md#63-思考等级) §6.3）。`deepseek-official` 对 `medium`、`high` 与 `xhigh` 都发送 `high`，于是为 `deepseek-flash` 提供六个等级的宿主，其中三个选项效果相同，却没有任何信息告诉它是哪三个。
- **具体场景**：PenguinHarness 为每个模型（包括用户自行添加的模型）显示思考等级选择器。它需要按模型知道：值得提供哪些等级、不设等级时会怎样、以及一个未提供的已存等级实际按哪一级运行。
- **负责人决定（2026-12-13）**：等级由各客户端的映射推导，每种不同行为列出一个等级，未列出的等级保留静默降级，作为 0.6.0 之后的增量次版本发布。

## 2. Conventions and Terminology

本文中的关键词“必须”“不得”“应当”“不应”“可以”依次对应 BCP 14（[RFC 2119](https://www.rfc-editor.org/rfc/rfc2119)、[RFC 8174](https://www.rfc-editor.org/rfc/rfc8174)）中的 MUST、MUST NOT、SHOULD、SHOULD NOT 与 MAY，按其定义解释；本文只在这一含义上使用这五个词。

- **思考参数**：某一等级的思考参数，是客户端由仅含该 `thinking_level` 的 `UniConfig` 构建出的请求部分，且已经过模型 id 所启用插件（[MMSP-RFC-0009](MMSP-RFC-0009-protocol-conversion.zh.md#9-插件) §9）的处理。
- **组**：思考参数完全相同的等级。
- **列出等级**：`thinking_levels` 为一组列出的那一个等级（§3.1）。
- **生效等级**：任一等级所在组的列出等级，即带该等级的请求实际按哪一级运行。
- **默认等级**：请求不带思考参数时，上游所采用行为对应的列出等级。

## 3. 思考等级

### 3.1 推导

- **六次请求**：对一个模型 id 与一个客户端，等级由 `none`、`low`、`medium`、`high`、`xhigh` 与 `max` 的思考参数推导，按是否相等分组。
- **只有一组即为空**：六个等级同属一组时（客户端不发送思考参数，或对每个等级发送相同参数），列表必须为空。
- **每组一个等级**：否则列表必须每组列出一个等级，按 `none` 到 `max` 排序：取名称等于该组思考参数中某个字符串值的成员（不区分大小写），否则取组内最低的成员。
- **`none`**：因此，`none` 恰在它发送了其他等级都不发送的内容时列出：关闭开关，或低于 `low` 的设置，如 Gemini 的 `minimal` 或 Claude Sonnet 5.5 的 `between_tools`。

| 客户端 | 模型 | `thinking_levels` |
| --- | --- | --- |
| `deepseek-official` | `deepseek-flash` | `none`、`low`、`high`、`max` |
| `zai-official` | `glm-5.3` | `low`、`high`、`max` |
| `google-official` | `gemini-3.1-pro-preview` | `low`、`medium`、`high` |
| `openai-chat-vllm-adapter` | `Qwen/Qwen3.8-27B` | `none`、`low`、`medium`、`xhigh` |
| `openai-chat` | 任意 | 空 |

### 3.2 上游归并后的值

- **发送上游归并后的值**：厂商文档写明上游把若干值视为同一个值时，客户端必须对这些等级都发送该值，使分组即上游的分组：`deepseek-official` 对 `medium` 与 `xhigh` 发送 `high`；`zai-official` 在 GLM-5.2 上对 `low` 与 `medium` 发送 `high`，对 `xhigh` 发送 `max`。
- **省略上游忽略的值**：客户端不得发送上游接受但忽略的值：`zai-official` 不再向 5.2 之前的 GLM 各代发送 `reasoning_effort`，其等级因此为 `none` 与 `low`（思考关与开）。

### 3.3 默认等级

- **由客户端给出**：客户端必须仅依据厂商文档或有记录的实测调用，按模型给出默认等级，否则必须不给出。
- **必须是列出等级**：默认等级必须是该模型的列出等级之一，即厂商默认值的生效等级（GPT-6 Luna 的 `medium`、GLM-5.3 的 `max`）。
- **多厂商客户端不给出**：转发到多家厂商端点的兼容客户端（[MMSP-RFC-0005](MMSP-RFC-0005-client-routing.zh.md)；`openai-responses`、`openai-chat`、`ant-messages`、`mmsp`）必须不给出默认等级，因为由其端点决定。绑定单一厂商模型的兼容客户端（`google-genai`）或依据所服务模型模板的兼容客户端（`openai-chat-vllm-adapter`）按官方客户端的方式给出。

### 3.4 API

| 语言 | 客户端类（每个客户端） | 模块函数 |
| --- | --- | --- |
| TypeScript | `static thinkingLevels(model)`、`static appliedThinkingLevel(model, level)`、`static defaultThinkingLevel(model)` | `thinkingLevelsFor(model, clientType?)`、`appliedThinkingLevelFor(model, clientType, level)`、`defaultThinkingLevelFor(model, clientType?)` |
| Python | `thinking_levels(model)`、`applied_thinking_level(model, level)`、`default_thinking_level(model)`（类方法） | `thinking_levels_for(model, client_type=None)`、`applied_thinking_level_for(model, client_type, level)`、`default_thinking_level_for(model, client_type=None)` |

- **返回值**：列表是新建的 `ThinkingLevel` 列表。生效等级与默认等级是一个 `ThinkingLevel`；列表为空或未给出默认等级时为 `undefined` / `None`。
- **路由**：模块函数必须像 `AutoLLMClient` 对同一模型 id 与客户端类型那样选出客户端，但不读取 `CLIENT_TYPE`；在 `AutoLLMClient` 会抛出 `RoutingError` 的情况下也必须抛出。它适用于任意模型 id，不限于注册表中的行。
- **插件**：等级必须包含仅凭模型 id 启用的插件的效果（`openai-responses` 上的 `gpt` 插件在 GPT-6 上对 `none` 发送 `low`）。按主机启用的插件（`openai-chat` 上的 `mistral`）不在其中，因为调用时不提供 base URL。

### 3.5 注册表的行

- **由客户端填入**：`SupportedModel` 新增可选的 `thinking_levels` 与 `default_thinking_level`。`listSupportedModels` / `list_supported_models` 必须按该行的客户端填入两者，列表为空时必须两者都省略。
- **覆盖**：只有两种情况下，一行可以自行设置 `thinking_levels`，并须以注释说明原因：其模型从不推理但其客户端仍发送思考参数（OpenRouter 未为它列出 `reasoning` 参数），或其客户端背后的网关以不同方式处理等级。覆盖值必须是推导列表的子集；覆盖为空时两个字段都省略。覆盖列表包含客户端的默认等级时，该行的默认等级即为它，否则不给出。

### 3.6 请求

- **降级不变**：带未列出等级的请求必须仍按其生效等级的思考参数发送，不报错。
- **调试输出**：设置 `MMSP_DEBUG` 时，客户端必须在发送此类请求前向标准错误写一行，写明请求的等级与生效等级：`MMSP thinking level xhigh runs as high on deepseek-flash (DeepSeekOfficialClient)`。未设置 `MMSP_DEBUG` 时必须什么都不写。

### 3.7 MMSP 服务端

- **模型列表**：`GET /v1/models` 的每个条目必须携带其上游的 `thinking_levels` 与 `default_thinking_level`，由该行的 `model_id` 与 `client_type` 推导；列表为空时必须两者都省略。
- **`mmsp` 客户端**：它原样转发等级，因此其自身的等级是全部六个；由它调用的服务端按其上游的等级执行。

### 3.8 一致性测试

两个包都必须针对每种客户端类型与注册表的每一行，为六个等级各构建一次请求，并检验：

- **列出等级互不相同**：任意两个列出等级的请求不同。
- **未列出等级被归并**：每个未列出等级的请求与其生效等级的请求相同。
- **列出的名称**：每个列出等级要么是组内最低的成员，要么其名称是该请求中的某个字符串值。
- **为空即只有一组**：列表为空当且仅当六次请求全部相同。
- **默认等级与覆盖**：给出的默认等级在列表中，覆盖值是推导列表的子集。

## 4. Drawbacks

- **网关列出全部等级**：`openai-responses`、`ant-messages` 与 `mmsp` 转发等级，因此即使网关背后的模型实际只有更少的等级，这些行也列出全部六个。
- **GLM 的请求有变**：GLM-5.2 对 `low` 与 `medium` 收到 `high`，对 `xhigh` 收到 `max`；5.2 之前的各代不再收到 `reasoning_effort`。厂商文档写明两者的行为相同。
- **默认等级不完整**：厂商未写明默认值的模型系列没有默认等级。

## 5. Rationale and Alternatives

- **逐行写列表**：在数百行中各写一份等级，会与请求实际使用的映射逐渐不一致，也会让用户添加的模型没有等级。
- **使用厂商自己的取值**：列出 `minimal` 或 `between_tools` 会让每个宿主再去映射各厂商的词汇；宿主使用的是 MMSP 等级。
- **对未列出等级报错**：这会使所有未列出的已存等级失效；降级保留，并由 `MMSP_DEBUG` 显示出来。

## 6. Unresolved Questions

- **Penguin Go**：其各行使用 `mmsp` 客户端，列出全部六个等级。待其中转服务运行此版本后，可以通过 `GET /v1/models` 公布其上游的等级；或者这些行改取各 id 所属系列对应的官方客户端的等级。
