# MMSP-RFC-0014 Thinking Levels per Model

- Feature Name: `thinking_levels`
- Start Date: 2026-12-13
- RFC PR: [#382](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/382)
- Implementation PR: [#383](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/383)
- Kind: change

[中文版](MMSP-RFC-0014-thinking-levels-per-model.zh.md)

## Abstract

A registry row carries **`thinking_levels`**, the thinking levels that send **distinct thinking parameters** to its model, and **`default_thinking_level`**, the level a request without `thinking_level` runs at. Both are **derived from the client's own level mapping**, never written per row, and **`thinkingLevelsFor`** / **`thinking_levels_for`** derives them for any model id and client type.

## 1. Introduction

- **Six levels, fewer behaviors**: Every client takes all six `ThinkingLevel` values and maps an unsupported one to the nearest it can send ([MMSP-RFC-0003](MMSP-RFC-0003-message-requests.md#63-thinking-levels) §6.3). `deepseek-official` sends `high` for `medium`, `high` and `xhigh`, so a host that offers six levels for `deepseek-flash` offers three choices that do the same thing, and nothing tells it which.
- **The case**: PenguinHarness shows a thinking-level selector for every model, user-added ones included. It needs, per model, the levels worth offering, what an unset level does, and what a stored level that is not offered actually runs as.
- **Owner decision, 2026-12-13**: Derive the levels from each client's mapping, list one level per distinct behavior, keep the silent degrade for an unlisted level, and ship as an additive minor release after 0.6.0.

## 2. Conventions and Terminology

The key words MUST, MUST NOT, SHOULD, SHOULD NOT and MAY in this document are to be interpreted as described in BCP 14 ([RFC 2119](https://www.rfc-editor.org/rfc/rfc2119), [RFC 8174](https://www.rfc-editor.org/rfc/rfc8174)) when, and only when, they appear in all capitals.

- **Thinking parameters**: Of a level, the part of a request a client builds from a `UniConfig` holding only that `thinking_level`, after the plugins a model id enables ([MMSP-RFC-0009](MMSP-RFC-0009-protocol-conversion.md#9-plugins) §9) have run.
- **Group**: Levels whose thinking parameters are identical.
- **Listed level**: The one level of a group that `thinking_levels` names (§3.1).
- **Applied level**: Of any level, the listed level of its group: what a request with that level runs as.
- **Default level**: The listed level whose behavior the upstream applies when a request carries no thinking parameter.

## 3. Thinking Levels

### 3.1 Derivation

- **Six requests**: For a model id and a client, the levels are derived from the thinking parameters of `none`, `low`, `medium`, `high`, `xhigh` and `max`, grouped by equality.
- **One group lists nothing**: When all six fall into one group (the client sends no thinking parameter, or the same one for every level), the list MUST be empty.
- **One level per group**: Otherwise the list MUST name one level per group, ordered from `none` to `max`: the member whose name equals a string value of the group's thinking parameters, compared without case, else the group's lowest member.
- **`none`**: `none` is therefore listed exactly when it sends something no other level sends: an off switch, or a setting below `low` such as Gemini's `minimal` or Claude Sonnet 5.5's `between_tools`.

| Client | Model | `thinking_levels` |
| --- | --- | --- |
| `deepseek-official` | `deepseek-flash` | `none`, `low`, `high`, `max` |
| `zai-official` | `glm-5.3` | `low`, `high`, `max` |
| `google-official` | `gemini-3.1-pro-preview` | `low`, `medium`, `high` |
| `openai-chat-vllm-adapter` | `Qwen/Qwen3.8-27B` | `none`, `low`, `medium`, `xhigh` |
| `openai-chat` | any | empty |

### 3.2 Settled values

- **Send what the upstream settles on**: Where the vendor documents that the upstream treats several values as one, a client MUST send that one value for all of them, so that the groups are the upstream's: `deepseek-official` sends `high` for `medium` and `xhigh`, and `zai-official` sends `high` for `low` and `medium` and `max` for `xhigh` on GLM-5.2.
- **Omit what the upstream ignores**: A client MUST NOT send a value the upstream accepts and ignores: `zai-official` sends no `reasoning_effort` to the GLM generations before 5.2, whose levels are then `none` and `low` (thinking off and on).

### 3.3 Default level

- **Stated by the client**: A client MUST state the default level per model only from the vendor's documentation or a recorded live call, and MUST leave it unstated otherwise.
- **A listed level**: The default MUST be one of the model's listed levels: the applied level of the vendor's default value (GPT-6 Luna's `medium`, GLM-5.3's `max`).
- **Unstated by multi-vendor clients**: A compatible client ([MMSP-RFC-0005](MMSP-RFC-0005-client-routing.md)) that forwards to endpoints of several vendors (`openai-responses`, `openai-chat`, `ant-messages`, `mmsp`) MUST leave it unstated, since its endpoint decides. A compatible client tied to one vendor's models (`google-genai`) or to the served model's template (`openai-chat-vllm-adapter`) states it as an official client does.

### 3.4 API

| Language | Client class (every client) | Module function |
| --- | --- | --- |
| TypeScript | `static thinkingLevels(model)`, `static appliedThinkingLevel(model, level)`, `static defaultThinkingLevel(model)` | `thinkingLevelsFor(model, clientType?)`, `appliedThinkingLevelFor(model, clientType, level)`, `defaultThinkingLevelFor(model, clientType?)` |
| Python | `thinking_levels(model)`, `applied_thinking_level(model, level)`, `default_thinking_level(model)` (class methods) | `thinking_levels_for(model, client_type=None)`, `applied_thinking_level_for(model, client_type, level)`, `default_thinking_level_for(model, client_type=None)` |

- **Return values**: The list is a new list of `ThinkingLevel`. The applied and default levels are a `ThinkingLevel`, or `undefined` / `None` when the list is empty or no default is stated.
- **Routing**: A module function MUST pick the client as `AutoLLMClient` does for the same model id and client type, without reading `CLIENT_TYPE`, and MUST raise `RoutingError` where `AutoLLMClient` would. It works for any model id, not only registry rows.
- **Plugins**: The levels MUST include the effect of the plugins a model id alone enables (`gpt` on `openai-responses` sends `low` for `none` on GPT-6). A plugin enabled by a host (`mistral` on `openai-chat`) is not seen, since no base URL is given.

### 3.5 Registry rows

- **Filled from the client**: `SupportedModel` gains optional `thinking_levels` and `default_thinking_level`. `listSupportedModels` / `list_supported_models` MUST fill them from the row's client and MUST omit both when the list is empty.
- **Overrides**: A row MAY set its own `thinking_levels`, with a comment saying why, in two cases only: its model never reasons although its client sends a thinking parameter (OpenRouter lists no `reasoning` parameter for it), or a gateway behind its client treats the levels otherwise. An override MUST be a subset of the derived list; an empty override omits both fields. The row's default is the client's default when the override lists it, and unstated otherwise.

### 3.6 Requests

- **Unchanged degrade**: A request with an unlisted level MUST still be sent with its applied level's thinking parameters, without an error.
- **Debug line**: With `MMSP_DEBUG` set, a client MUST write one line to standard error before such a request, naming the requested and the applied level: `MMSP thinking level xhigh runs as high on deepseek-flash (DeepSeekOfficialClient)`. Without `MMSP_DEBUG` it MUST write nothing.

### 3.7 MMSP server

- **Model listing**: Each entry of `GET /v1/models` MUST carry `thinking_levels` and `default_thinking_level` of its upstream, derived from the row's `model_id` and `client_type`, and MUST omit both when the list is empty.
- **The `mmsp` client**: It forwards the level unchanged, so its own levels are all six; the server it calls applies its upstream's.

### 3.8 Consistency test

Both packages MUST test, for every client type and every registry row, by building the request for each of the six levels:

- **Listed levels differ**: The requests of any two listed levels differ.
- **Unlisted levels collapse**: Each unlisted level's request equals that of its applied level.
- **The listed name**: Each listed level is its group's lowest member or names a string value of its request.
- **Empty means one group**: The list is empty exactly when the six requests are equal.
- **Default and overrides**: A stated default is listed, and an override is a subset of the derived list.

## 4. Drawbacks

- **Gateways list every level**: `openai-responses`, `ant-messages` and `mmsp` forward the level, so their rows list all six even where the model behind the gateway runs fewer.
- **Changed GLM requests**: GLM-5.2 receives `high` for `low` and `medium`, and `max` for `xhigh`, and the generations before 5.2 no longer receive `reasoning_effort`. The vendor documents both as the same behavior.
- **Defaults are partial**: A family whose vendor does not document its default has none.

## 5. Rationale and Alternatives

- **A list per row**: Writing levels into each of hundreds of rows would drift from the mappings the requests actually use, and would leave user-added models without levels.
- **The vendor's own values**: Listing `minimal` or `between_tools` would make every host map vendor vocabularies again; hosts speak MMSP levels.
- **Raising for an unlisted level**: That would break every stored level that is not listed; the degrade stays, and `MMSP_DEBUG` shows it.

## 6. Unresolved Questions

- **Penguin Go**: Its rows use the `mmsp` client and list all six levels. Its relay could advertise its upstream levels through `GET /v1/models` once it runs this version, or the rows could take the levels of the official client each id's family names.
