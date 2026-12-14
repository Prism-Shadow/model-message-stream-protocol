# MMSP-RFC-0014 按模型的思考等级

- Feature Name: `thinking_levels`
- Start Date: 2026-12-13
- RFC PR: [#382](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/382)
- Implementation PR: [#383](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/383)
- Kind: change

[English](MMSP-RFC-0014-thinking-levels-per-model.md)

## Abstract

注册表的每一行携带 **`thinking`**，一个含三个字段的对象：**`levels`**，即向该模型发送**互不相同的思考参数**的思考等级，**只有 `none` 能关闭思考时才包含 `none`**；**`default`**，即厂商为不带等级的请求写明的等级，否则取 `levels` 的**中位数**；**`applies_as`**，即其他每个等级实际运行的列出等级。它**由客户端自身的等级映射推导**，从不逐行手写；一个函数 **`thinkingInfo`** / **`thinking_info`** 可为任意模型 id 与客户端类型推导出它。**`openai-chat`** 现在在请求指定等级时发送 `reasoning_effort`，默认从不发送；目录中的行只在其端点经过验证接受该字段时才列出等级。

## 1. Introduction

- **六个等级，行为更少**：每个客户端都接受全部六个 `ThinkingLevel`，并把不支持的等级映射到它能发送的最近一级（[MMSP-RFC-0003](MMSP-RFC-0003-message-requests.zh.md#63-思考等级) §6.3）。`deepseek-official` 对 `medium`、`high` 与 `xhigh` 都发送 `high`，于是为 `deepseek-flash` 提供六个等级的宿主，其中三个选项效果相同，却没有任何信息告诉它是哪三个。
- **具体场景**：PenguinHarness 为每个模型（包括用户自行添加的模型）显示思考等级选择器。它需要按模型知道：值得提供哪些等级、预选哪一级、`none` 是否真的关闭思考、以及一个未提供的已存等级实际按哪一级运行。
- **负责人决定（2026-12-13 与 2026-12-14）**：等级由各客户端的映射推导，每种不同行为列出一个等级，未列出的等级保留静默降级；每个列出等级的行都有默认等级（有文档依据则取之，否则取中位数），使宿主总是保存一个明确的等级；只有 `none` 能关闭思考时才列出它；Penguin Go 的各行由其所服务的厂商模型推导，每个网关行都取其厂商写明的默认等级；`openai-chat` 按请求发送 `reasoning_effort`；API 只保留一个函数与一个对象；随 0.6.0 发布，不提供废弃别名，因为其中任何部分都尚未发布。

## 2. Conventions and Terminology

本文中的关键词“必须”“不得”“应当”“不应”“可以”依次对应 BCP 14（[RFC 2119](https://www.rfc-editor.org/rfc/rfc2119)、[RFC 8174](https://www.rfc-editor.org/rfc/rfc8174)）中的 MUST、MUST NOT、SHOULD、SHOULD NOT 与 MAY，按其定义解释；本文只在这一含义上使用这五个词。

- **思考参数**：某一等级的思考参数，是客户端由仅含该 `thinking_level` 的 `UniConfig` 构建出的请求部分，且已经过模型 id 所启用插件（[MMSP-RFC-0009](MMSP-RFC-0009-protocol-conversion.zh.md#9-插件) §9）的处理。
- **组**：思考参数完全相同的等级。
- **列出等级**：`levels` 为一组列出的那一个等级（§3.1）。
- **生效等级**：任一等级所在组的列出等级，即带该等级的请求实际按哪一级运行。
- **默认等级**：宿主预选的列出等级（§3.3）。
- **关闭开关**：关闭思考的思考参数，而非要求模型以最少的思考运行的参数。
- **厂商客户端**：模型 id 所属系列对应的官方客户端（[MMSP-RFC-0005](MMSP-RFC-0005-client-routing.zh.md)）；对网关的 id 去掉其所有者前缀后再判断（`anthropic/claude-opus-5.5` → `claude-opus-5-5`）。

## 3. 思考等级

### 3.1 推导

- **六次请求**：对一个模型 id 与一个客户端，等级由 `none`、`low`、`medium`、`high`、`xhigh` 与 `max` 的思考参数推导，按是否相等分组。
- **只有一组**：六个等级同属一组时，列表必须列出名称等于该组思考参数中某个字符串值的成员（不区分大小写；Gemini Flash Image 列出 `high`），没有这样的成员时必须为空（客户端不发送思考参数，或对每个等级发送不指明等级的相同参数）。
- **每组一个等级**：否则列表必须每组列出一个等级，按 `none` 到 `max` 排序：取名称等于该组思考参数中某个字符串值的成员（不区分大小写），否则取组内最低的成员。
- **`none`**：只有 `none` 是关闭开关时才能列出 `none`。对无法关闭思考的模型，客户端必须对 `none` 发送其上方最低等级所发送的内容，使 `none` 按该等级运行。低于 `low` 却仍会思考的设置（Gemini 的 `minimal`、Claude Sonnet 5.5 的 `between_tools`）不为任何等级发送：`none` 在 Gemini 3 Flash 与 Flash-Lite 上按 `low` 运行，在 Nano Banana 上按 `medium`，在 Flash Image 上按 `high`，在 Sonnet 5.5 上为 `low` 档位的自适应思考。

| 客户端 | 模型 | `levels` |
| --- | --- | --- |
| `deepseek-official` | `deepseek-flash` | `none`、`low`、`high`、`max` |
| `zai-official` | `glm-5.3` | `low`、`high`、`max` |
| `google-official` | `gemini-3.1-pro-preview` | `low`、`medium`、`high` |
| `openai-official` | `gpt-5.4-pro` | `medium`、`high`、`xhigh` |
| `openai-chat-vllm-adapter` | `Qwen/Qwen3.8-27B` | `none`、`low`、`medium`、`xhigh` |
| `openai-chat` | 任意 | 全部六个，仅在请求指定时发送（§3.6） |

### 3.2 上游归并后的值

- **发送上游归并后的值**：厂商文档写明上游把若干值视为同一个值时，客户端必须对这些等级都发送该值，使分组即上游的分组：`deepseek-official` 对 `medium` 与 `xhigh` 发送 `high`；`zai-official` 在 GLM-5.2 上对 `low` 与 `medium` 发送 `high`，对 `xhigh` 发送 `max`。
- **省略上游忽略的值**：客户端不得发送上游接受但忽略的值：`zai-official` 不再向 5.2 之前的 GLM 各代发送 `reasoning_effort`，其等级因此为 `none` 与 `low`（思考关与开）。
- **只发送上游接受的值**：客户端不得发送上游拒绝的值。`openai-official` 向 GPT-5.4 及其 Mini、Nano 与 GPT-5.5 对 `max` 发送 `xhigh`，向 GPT-5.4 Pro 与 GPT-5.5 Pro 对 `none` 与 `low` 发送 `medium`、对 `max` 发送 `xhigh`；`moonshot-official` 对 Kimi K2.7 Code 的每个等级都发送开启思考，因为它拒绝 `disabled`（均于 2026-12-13 实测验证）。厂商写明可关闭思考时，客户端对 `none` 发送关闭开关：`anthropic-official` 向 Claude Haiku 5.5 发送 `{"type": "disabled"}`，Anthropic 文档写明它在 `high` 及以下的思考档位接受该值（依据文档，未实测）。

### 3.3 默认等级

- **有文档依据**：厂商文档或有记录的实测调用写明不带思考参数的请求按什么运行时，默认等级必须是该值的生效等级（GPT-6 Luna 的 `medium`、GLM-5.3 的 `max`）。客户端按模型把这些值记在一张注明来源的表中。文档写明的设置若没有任何等级发送（Flash-Lite 与 Flash Image 上 Gemini 的 `minimal`），则不构成默认等级，此类模型取中位数。
- **网关按厂商取默认等级**：网关的行（`openai-responses`、`ant-messages`、未写明默认等级的 `openai-chat` 行、`mmsp`）在模型系列已知且该行列出该等级时，必须取厂商客户端为其所服务模型写明的默认等级，使同一模型在各端点上的默认等级一致（Claude Haiku 5.5 在 Anthropic、OpenRouter 与 OpenCode Go 上均为 `medium`）。只有没有适用的文档默认值时，该行才取其自身等级的中位数。
- **否则取中位数**：其余列表非空的模型，必须以其列出等级的中位数为默认等级，偶数个时取靠上的那一个：`low`…`max` 得 `high`，六个全有得 `high`，`none`、`low`、`high`、`max` 得 `high`，`none`、`low` 得 `low`。中位数由共享的辅助函数计算，不由任何客户端手写。
- **含义**：有文档依据的默认等级，就是不带 `thinking_level` 的请求实际运行的等级。中位数默认等级只是宿主预选的等级：此类请求仍发送其客户端在无等级时发送的内容；希望按中位数运行的宿主需显式发送它。
- **始终是明确的等级**：每个列出等级的模型都有默认等级，`openai-chat` 也不例外：目录行写明的默认等级，否则取中位数。宿主保存并显示一个明确的等级，不提供“使用提供方默认值”的选项。API 的行为不变：不带 `thinking_level` 的请求发送其客户端在无等级时发送的内容，在 `openai-chat` 上即什么都不发送（§3.6）。
- **`none` 即关闭**：由于只有 `none` 是关闭开关时才列出它（§3.1），宿主把列出的 `none` 标为关闭即可，无需单独的标志。

### 3.4 API

```ts
interface ThinkingInfo {
  levels: ThinkingLevel[];                                  // 互不相同的等级，从低到高
  default: ThinkingLevel;                                   // 总在 levels 之中
  applies_as: Partial<Record<ThinkingLevel, ThinkingLevel>>; // 每个未列出的等级 → 其实际运行的列出等级
}
function thinkingInfo(model: string, clientType?: string): ThinkingInfo | undefined;
```

- **Python**：`thinking_info(model, client_type=None) -> ThinkingInfo | None`，其中 `ThinkingInfo` 是带同样三个键的 TypedDict。与 MMSP 的所有数据与传输字段一样，`applies_as` 在两种语言中都使用 snake_case，使两种服务端列出相同的 JSON。
- **undefined 即不发送**：没有列出等级时（§3.1），函数必须返回 `undefined` / `None`；否则返回一个新对象，其 `default` 在 `levels` 之中，`applies_as` 列出每个不在 `levels` 中、按其中某个等级运行的等级。
- **导出**：本 RFC 新增的公开名称只有 `ThinkingInfo` 与 `thinkingInfo` / `thinking_info`。各客户端的等级映射以及调整映射的插件钩子都保持内部，客户端类不暴露任何等级方法。
- **路由**：函数必须像 `AutoLLMClient` 对同一模型 id 与客户端类型那样选出客户端，但不读取 `CLIENT_TYPE`；在 `AutoLLMClient` 会抛出 `RoutingError` 的情况下也必须抛出。它适用于任意模型 id，不限于注册表中的行；`openai-chat` 的模型 id 按没有注册表行的端点作答，该端点会收到每个请求的等级（§3.6）。
- **插件**：等级必须包含仅凭模型 id 启用的插件的效果（`openai-responses` 上的 `gpt` 插件在 GPT-6 上对 `none` 发送 `low`）。按主机启用的插件（`openai-chat` 上的 `mistral`）不在其中，因为调用时不提供 base URL。
- **为何是一个对象**：宿主对一个模型要问三件事：提供哪些等级、预选哪一个、已存的等级实际按什么运行。一次调用以注册表、服务端与站点共用的形状回答这三件事，任何使用方都无需拼接分开的答案。

### 3.5 注册表的行

- **由客户端填入**：`SupportedModel` 新增可选的 `thinking`，即一个 `ThinkingInfo`。`listSupportedModels` / `list_supported_models` 必须按该行的客户端填入，没有列出等级时必须省略。
- **覆盖**：只有以下情况，一行可以自行写明其等级，并须以注释说明原因：其模型从不推理但其客户端仍发送思考参数（OpenRouter 未为它列出 `reasoning` 参数）、其客户端背后的网关以不同方式处理等级、或其客户端为 `openai-chat`（§3.6）。覆盖值必须是推导等级的子集；覆盖为空时省略 `thinking`。
- **`openai-chat` 的行**：此类行不列出等级，除非它写明其端点经提供方文档或实测调用验证接受的等级；端点写明不带等级的请求按什么运行时，同时写明默认等级；未写明默认等级的行取中位数。其 `applies_as` 为空，因为未列出的等级不发送任何内容。

### 3.6 请求

- **降级不变**：带未列出等级的请求必须仍按其生效等级的思考参数发送，不报错。
- **调试输出**：设置 `MMSP_DEBUG` 时，客户端必须在发送此类请求前向标准错误写一行，写明请求的等级与生效等级：`MMSP thinking level xhigh runs as high on deepseek-flash (DeepSeekOfficialClient)`。未设置 `MMSP_DEBUG` 时必须什么都不写。
- **`openai-chat` 发送 `reasoning_effort`**：Chat Completions 的 `reasoning_effort` 接受 `none`、`minimal`、`low`、`medium`、`high`、`xhigh` 与 `max`。`openai-chat` 必须以等级本身的名称发送所请求的等级，对不带 `thinking_level` 的请求必须什么都不发送。
- **目录中的端点不受影响**：对与注册表某行匹配的模型与端点，`openai-chat` 必须只发送该行列出的等级，其他等级什么都不发送，并输出调试行 `MMSP thinking level low is not sent to deepseek-ai/DeepSeek-V4-Flash (OpenaiChatClient): its registry row lists high, max`。没有注册表行的端点会收到所请求的每个等级。
- **行为变化**：过去在 `openai-chat` 上设置等级的调用方什么都不发送，现在会向没有注册表行的端点发送 `reasoning_effort`，端点可能拒绝；不设 `thinking_level` 即恢复原来的请求。目录中的行除非列出该等级，否则不受影响。`openai-chat-vllm-adapter` 客户端保留其聊天模板开关，`mistral` 插件保留其按模型的映射。

### 3.7 网关与 MMSP 中转

- **网关的 `none`**：厂商模型无法关闭思考时，`openai-responses` 与 `ant-messages` 必须对 `none` 发送厂商客户端实际运行它的等级：OpenRouter 上的 `anthropic/claude-opus-5.5` 收到 `low`，因为它的 `none` 返回 400 "Reasoning is mandatory for this endpoint and cannot be disabled"（2026-12-13 实测验证）。系列未知的模型保留网关自身的等级。
- **`mmsp` 客户端**：它原样转发等级。由它调用的服务端把系列已知的模型 id 路由到其厂商客户端，Penguin Go 即如此，因此此类模型的等级与默认等级必须取厂商客户端的值，该客户端不接受思考参数时必须不列出等级（`deepseek-tts`、`deepseek-asr`、`deepseek-search`、`deepseek-fetch`）；系列未知的模型列出全部六个等级，默认等级取中位数。
- **模型列表**：`GET /v1/models` 的每个条目必须携带 `thinking`，即其上游的 `ThinkingInfo`，由该行的 `model_id` 与 `client_type` 推导；没有列出等级时必须省略。上游为 `openai-chat` 的条目不列出等级，因为没有为它验证过任何等级。

### 3.8 一致性测试

两个包都必须针对每种客户端类型与注册表的每一行，为六个等级各构建一次请求，并检验：

- **列出等级互不相同**：任意两个列出等级的请求不同。
- **未列出等级被归并**：每个未列出等级的请求与其生效等级的请求相同。
- **列出的名称**：每个列出等级要么是组内最低的成员，要么其名称是该请求中的某个字符串值。
- **为空即只有一组**：`thinking` 缺省当且仅当六次请求全部相同且不指明任何等级。
- **经由中转**：`mmsp` 的行按其厂商客户端的请求检验。
- **`openai-chat` 的行**：每个列出等级发送其自身的 `reasoning_effort`，其他等级发送不带它的请求。
- **`thinking`**：每行的 `default` 都在列出等级中且与推导一致；`applies_as` 列出每个未列出的等级，`openai-chat` 的行除外，其 `applies_as` 为空；覆盖值是推导等级的子集；每个 Penguin Go 行的 `thinking` 与同一模型的厂商行相同。

### 3.9 默认等级一览

| 默认等级 | 模型系列 |
| --- | --- |
| 有文档依据 | GPT-5.5、GPT-5.6、GPT-6 Luna、GPT-6.1 Sol 与 Terra；Claude 4.6–4.8、Opus 5、Fable 5 与 5.1、Opus/Sonnet/Haiku 5.5；Gemini 3 Flash、3.1 Pro、3.6–3.8 Flash、Nano Banana、Gemini 4；DeepSeek V4；GLM；Kimi K2.6、K3；MiniMax M3、M3.1-Flash、M4；vLLM 各配置；Fireworks、SiliconFlow 与 DashScope 的 `openai-chat` 行；服务这些模型的网关行与 Penguin Go 行 |
| 中位数，奇数个 | GPT-5.4 及其 Mini 与 Nano（`medium`）；文档写明的 `minimal` 无等级发送的 Gemini Flash-Lite（`low`、`medium`、`high` 得 `medium`）与 Flash Image（仅 `high`）；GPT-5.4 Pro、GPT-5.5 Pro、GPT-6 Astra、GPT-6.2 Astra 与 Sol、MiniMax M2.x，以及厂商无法关闭思考且未写明默认等级的各网关行（`high`） |
| 中位数，偶数个（取靠上者） | Claude Sonnet 5，以及列出全部六个等级且厂商未写明默认等级的 `openai-responses`、`ant-messages` 行和系列未知的 `mmsp` 行（`high`）；Gemini 2.5 与 Omni（`low`、`high` 得 `high`）；Kimi K2.5（`none`、`low` 得 `low`） |
| 中位数，`openai-chat` | 所在行未写明默认等级的模型与端点，六个等级全部列出（`high`） |

## 4. Drawbacks

- **系列未知的网关模型列出全部等级**：`openai-responses` 与 `ant-messages` 转发等级，因此厂商客户端不认识的模型即使实际等级更少，也列出全部六个。
- **中位数不是厂商的默认值**：中位数默认等级仅用于预选；不带等级的请求仍按端点采用的等级运行。
- **请求有变**：GLM-5.2 对 `low` 与 `medium` 收到 `high`、对 `xhigh` 收到 `max`，5.2 之前的 GLM 各代不再收到 `reasoning_effort`；GPT-5.4、5.5 及其 Pro 只收到它们接受的取值；网关对无法关闭思考的模型以 `low` 代替 `none`；`none` 不再发送 Gemini 的 `minimal` 或 Claude Sonnet 5.5 的 `between_tools`，因此在这些模型上比以前思考得多；`openai-chat` 按请求发送 `reasoning_effort`（§3.6）。

## 5. Rationale and Alternatives

- **逐行写列表**：在数百行中各写一份等级，会与请求实际使用的映射逐渐不一致，也会让用户添加的模型没有等级。
- **使用厂商自己的取值**：列出 `minimal` 或 `between_tools` 会让每个宿主再去映射各厂商的词汇；宿主使用的是 MMSP 等级。
- **以带标志的“最少思考” `none` 列出**：把 `minimal` 与 `between_tools` 作为 `none` 列出，再用一个字段说明 `none` 是否关闭思考，会让宿主以两种方式标注 `none`。负责人改为只在 `none` 关闭思考时列出它（2026-12-14），因此列出的 `none` 始终表示关闭。
- **分开的函数与平铺的字段**：早先的草案为等级、默认等级与生效等级各设一个函数，在每个客户端类上设等级方法，并在行上使用平铺字段。负责人要求更简单的 API（2026-12-14）：一个函数与一个对象给出同样的答案。
- **对未列出等级报错**：这会使所有未列出的已存等级失效；降级保留，并由 `MMSP_DEBUG` 显示出来。
- **`openai-chat` 默认发送 `reasoning_effort`**：许多兼容端点会拒绝或忽略该字段，SiliconFlow 对任意取值都接受且不生效（`bogus` 返回 200，2026-12-13 实测验证），因此只在请求指定时发送，并只在验证过的行列出。

## 6. Unresolved Questions

无。
