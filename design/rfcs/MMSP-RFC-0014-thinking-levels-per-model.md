# MMSP-RFC-0014 Thinking Levels per Model

- Feature Name: `thinking_levels`
- Start Date: 2026-12-13
- RFC PR: [#382](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/382)
- Implementation PR: [#383](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/383)
- Kind: change

[中文版](MMSP-RFC-0014-thinking-levels-per-model.zh.md)

## Abstract

A registry row carries **`thinking`**, one object with three fields: **`levels`**, the thinking levels that send **distinct thinking parameters** to its model, with `none` **only where it turns thinking off**; **`default`**, the level its vendor documents for a request without one or else the **median** of `levels`; and **`applies_as`**, the listed level each other level runs as. It is **derived from the client's own level mapping**, never written per row, and one function, **`thinkingInfo`** / **`thinking_info`**, derives it for any model id and client type. **`openai-chat`** now sends `reasoning_effort` when a level is asked for, never by default, and a catalog row lists levels only where its endpoint is verified to take it.

## 1. Introduction

- **Six levels, fewer behaviors**: Every client takes all six `ThinkingLevel` values and maps an unsupported one to the nearest it can send ([MMSP-RFC-0003](MMSP-RFC-0003-message-requests.md#63-thinking-levels) §6.3). `deepseek-official` sends `high` for `medium`, `high` and `xhigh`, so a host that offers six levels for `deepseek-flash` offers three choices that do the same thing, and nothing tells it which.
- **The case**: PenguinHarness shows a thinking-level selector for every model, user-added ones included. It needs, per model, the levels worth offering, which one to preselect, whether `none` is really off, and what a stored level that is not offered actually runs as.
- **Owner decisions, 2026-12-13 and 2026-12-14**: Derive the levels from each client's mapping, list one level per distinct behavior, keep the silent degrade for an unlisted level, give every listed row a default (documented, else the median) so that a host always stores an explicit level, list `none` only where it turns thinking off, derive Penguin Go's rows from the vendor model each one serves and give every gateway row its vendor's documented default, let `openai-chat` send `reasoning_effort` on request, keep the API to one function and one object, and ship in 0.6.0 with no deprecated aliases, since nothing of it was released.

## 2. Conventions and Terminology

The key words MUST, MUST NOT, SHOULD, SHOULD NOT and MAY in this document are to be interpreted as described in BCP 14 ([RFC 2119](https://www.rfc-editor.org/rfc/rfc2119), [RFC 8174](https://www.rfc-editor.org/rfc/rfc8174)) when, and only when, they appear in all capitals.

- **Thinking parameters**: Of a level, the part of a request a client builds from a `UniConfig` holding only that `thinking_level`, after the plugins a model id enables ([MMSP-RFC-0009](MMSP-RFC-0009-protocol-conversion.md#9-plugins) §9) have run.
- **Group**: Levels whose thinking parameters are identical.
- **Listed level**: The one level of a group that `levels` names (§3.1).
- **Applied level**: Of any level, the listed level of its group: what a request with that level runs as.
- **Default level**: The listed level a host preselects (§3.3).
- **Off switch**: Thinking parameters that turn thinking off, rather than ask for the least thinking the model does.
- **Vendor client**: The official client the family of a model id names ([MMSP-RFC-0005](MMSP-RFC-0005-client-routing.md)), applied to a gateway's id without its owner prefix (`anthropic/claude-opus-5.5` → `claude-opus-5-5`).

## 3. Thinking Levels

### 3.1 Derivation

- **Six requests**: For a model id and a client, the levels are derived from the thinking parameters of `none`, `low`, `medium`, `high`, `xhigh` and `max`, grouped by equality.
- **One group**: When all six fall into one group, the list MUST name the member whose name equals a string value of the group's thinking parameters, compared without case (Gemini Flash Image lists `high`), and MUST be empty where there is none (the client sends no thinking parameter, or the same one naming no level for every level).
- **One level per group**: Otherwise the list MUST name one level per group, ordered from `none` to `max`: the member whose name equals a string value of the group's thinking parameters, compared without case, else the group's lowest member.
- **`none`**: `none` MUST be listed only where it is an off switch. On a model that cannot turn thinking off, a client MUST send for `none` what the lowest level above it sends, so that `none` runs as that level. A setting below `low` that still thinks (Gemini's `minimal`, Claude Sonnet 5.5's `between_tools`) is not sent for any level: `none` runs at `low` on Gemini 3 Flash and Flash-Lite, `medium` on Nano Banana, `high` on Flash Image, and adaptive thinking at `low` effort on Sonnet 5.5.

| Client | Model | `levels` |
| --- | --- | --- |
| `deepseek-official` | `deepseek-flash` | `none`, `low`, `high`, `max` |
| `zai-official` | `glm-5.3` | `low`, `high`, `max` |
| `google-official` | `gemini-3.1-pro-preview` | `low`, `medium`, `high` |
| `openai-official` | `gpt-5.4-pro` | `medium`, `high`, `xhigh` |
| `openai-chat-vllm-adapter` | `Qwen/Qwen3.8-27B` | `none`, `low`, `medium`, `xhigh` |
| `openai-chat` | any | all six, sent only on request (§3.6) |

### 3.2 Settled values

- **Send what the upstream settles on**: Where the vendor documents that the upstream treats several values as one, a client MUST send that one value for all of them, so that the groups are the upstream's: `deepseek-official` sends `high` for `medium` and `xhigh`, and `zai-official` sends `high` for `low` and `medium` and `max` for `xhigh` on GLM-5.2.
- **Omit what the upstream ignores**: A client MUST NOT send a value the upstream accepts and ignores: `zai-official` sends no `reasoning_effort` to the GLM generations before 5.2, whose levels are then `none` and `low` (thinking off and on).
- **Send only what the upstream accepts**: A client MUST NOT send a value the upstream refuses. `openai-official` sends `xhigh` for `max` to GPT-5.4, its Mini and Nano, and GPT-5.5, and `medium` for `none` and `low` and `xhigh` for `max` to GPT-5.4 Pro and GPT-5.5 Pro; `moonshot-official` sends enabled thinking for every level to Kimi K2.7 Code, which refuses `disabled` (all verified live 2026-12-13). Where the vendor documents an off switch the client sends it for `none`: `anthropic-official` sends Claude Haiku 5.5 `{"type": "disabled"}`, which Anthropic documents it accepts at `high` effort or below (from the docs, not probed).

### 3.3 Default level

- **Documented**: Where the vendor's documentation or a recorded live call states what a request without a thinking parameter runs at, the default MUST be the applied level of that value (GPT-6 Luna's `medium`, GLM-5.3's `max`). A client keeps these per model in a table that cites its source. A documented setting that no level sends (Gemini's `minimal` on Flash-Lite and Flash Image) gives no default; such a model takes the median.
- **Gateways default as the vendor**: A gateway row (`openai-responses`, `ant-messages`, an `openai-chat` row that states no default, `mmsp`) MUST take the default the vendor client documents for the model it serves, where the model's family is known and the row lists that level, so that the same model defaults alike on every endpoint (Claude Haiku 5.5 is `medium` on Anthropic, OpenRouter and OpenCode Go). Only where no documented default applies does the row take the median of its own levels.
- **Median otherwise**: Every other model with a non-empty list MUST take the median of its listed levels as its default, the higher of the two middle ones for an even count: `low`…`max` gives `high`, all six give `high`, `none`, `low`, `high`, `max` gives `high`, `none`, `low` gives `low`. The shared helper computes it; no client writes it.
- **What it means**: A documented default is what a request without `thinking_level` runs at. A median default is only the level a host preselects: such a request still sends what its client sends without a level, and a host that wants the median sends it.
- **Always an explicit level**: Every model that lists levels has a default, `openai-chat` included: a catalog row's stated default, else the median. A host stores and shows an explicit level and offers no "provider's default" choice. The API keeps its behavior: a request without `thinking_level` sends what its client sends without one, nothing on `openai-chat` (§3.6).
- **`none` means off**: Since `none` is listed only where it is an off switch (§3.1), a host labels a listed `none` as off and needs no separate flag.

### 3.4 API

```ts
interface ThinkingInfo {
  levels: ThinkingLevel[];                                  // distinct levels, low to high
  default: ThinkingLevel;                                   // always one of levels
  applies_as: Partial<Record<ThinkingLevel, ThinkingLevel>>; // each unlisted level → the listed one it runs as
}
function thinkingInfo(model: string, clientType?: string): ThinkingInfo | undefined;
```

- **Python**: `thinking_info(model, client_type=None) -> ThinkingInfo | None`, where `ThinkingInfo` is a TypedDict with the same three keys. Like every MMSP data and wire field, `applies_as` is snake_case in both languages, so both servers list the same JSON.
- **Undefined means nothing is sent**: The function MUST return `undefined` / `None` where no level is listed (§3.1), and otherwise a new object whose `default` is in `levels` and whose `applies_as` names every level not in `levels` that runs as one of them.
- **Exports**: `ThinkingInfo` and `thinkingInfo` / `thinking_info` are the only public names this RFC adds. The clients keep their level mappings, and the plugin hook that adjusts them, internal; no client class exposes a level method.
- **Routing**: The function MUST pick the client as `AutoLLMClient` does for the same model id and client type, without reading `CLIENT_TYPE`, and MUST raise `RoutingError` where `AutoLLMClient` would. It works for any model id, not only registry rows; an `openai-chat` model id answers for an endpoint without a registry row, which receives every requested level (§3.6).
- **Plugins**: The levels MUST include the effect of the plugins a model id alone enables (`gpt` on `openai-responses` sends `low` for `none` on GPT-6). A plugin enabled by a host (`mistral` on `openai-chat`) is not seen, since no base URL is given.
- **Why one object**: A host asks three things of a model: what to offer, what to preselect, and what a stored level runs as. One call answers all three in the shape the registry, the server and the site carry, so no consumer joins separate answers.

### 3.5 Registry rows

- **Filled from the client**: `SupportedModel` gains optional `thinking`, a `ThinkingInfo`. `listSupportedModels` / `list_supported_models` MUST fill it from the row's client and MUST omit it when no level is listed.
- **Overrides**: A row MAY state its own levels, with a comment saying why, only where its model never reasons although its client sends a thinking parameter (OpenRouter lists no `reasoning` parameter for it), a gateway behind its client treats the levels otherwise, or its client is `openai-chat` (§3.6). An override MUST be a subset of the derived levels; an empty override omits `thinking`.
- **`openai-chat` rows**: Such a row lists no level unless it states the ones its endpoint is verified to take, by the provider's documentation or a live call, with a stated default where the endpoint documents what a request without one runs at; a row that states no default takes the median. Its `applies_as` is empty, since a level it does not list is sent nothing.

### 3.6 Requests

- **Unchanged degrade**: A request with an unlisted level MUST still be sent with its applied level's thinking parameters, without an error.
- **Debug line**: With `MMSP_DEBUG` set, a client MUST write one line to standard error before such a request, naming the requested and the applied level: `MMSP thinking level xhigh runs as high on deepseek-flash (DeepSeekOfficialClient)`. Without `MMSP_DEBUG` it MUST write nothing.
- **`openai-chat` sends `reasoning_effort`**: Chat Completions takes `reasoning_effort` with the values `none`, `minimal`, `low`, `medium`, `high`, `xhigh` and `max`. `openai-chat` MUST send a requested level under its own name and MUST send nothing for a request without `thinking_level`.
- **Catalog endpoints are safe**: To a model and endpoint that match a registry row, `openai-chat` MUST send only a level the row lists and nothing for any other, with the debug line `MMSP thinking level low is not sent to deepseek-ai/DeepSeek-V4-Flash (OpenaiChatClient): its registry row lists high, max`. An endpoint without a registry row receives every requested level.
- **Behavior change**: A caller that set a level on `openai-chat` used to send nothing and now sends `reasoning_effort` to an endpoint without a registry row, which may refuse it; leaving `thinking_level` unset restores the old request. Catalog rows are unaffected unless they list the level. The `openai-chat-vllm-adapter` client keeps its chat template switch, and the `mistral` plugin its own per-model mapping.

### 3.7 Gateways and the MMSP relay

- **Gateway `none`**: `openai-responses` and `ant-messages` MUST send for `none` the level the vendor client runs it as when the vendor model cannot turn thinking off: `anthropic/claude-opus-5.5` on OpenRouter receives `low`, since its `none` returns 400 "Reasoning is mandatory for this endpoint and cannot be disabled" (verified live 2026-12-13). A model of no known family keeps the gateway's levels.
- **The `mmsp` client**: It forwards the level unchanged. The server it calls routes a model id of a known family to its vendor client, as Penguin Go does, so for such a model the levels and default MUST be the vendor client's, and it MUST list no level where that client takes no thinking parameter (`deepseek-tts`, `deepseek-asr`, `deepseek-search`, `deepseek-fetch`); a model of no known family lists all six with the median default.
- **Model listing**: Each entry of `GET /v1/models` MUST carry `thinking`, the `ThinkingInfo` of its upstream, derived from the row's `model_id` and `client_type`, and MUST omit it when no level is listed. An `openai-chat` upstream lists none, since no level is verified for it.

### 3.8 Consistency test

Both packages MUST test, for every client type and every registry row, by building the request for each of the six levels:

- **Listed levels differ**: The requests of any two listed levels differ.
- **Unlisted levels collapse**: Each unlisted level's request equals that of its applied level.
- **The listed name**: Each listed level is its group's lowest member or names a string value of its request.
- **Empty means one group**: `thinking` is absent exactly when the six requests are equal and name no level.
- **Through the relay**: An `mmsp` row is checked against the requests of its vendor client.
- **`openai-chat` rows**: Each listed level sends its own `reasoning_effort`, and every other level sends the request without one.
- **`thinking`**: Every row's `default` is listed and derived; `applies_as` names every unlisted level, except on an `openai-chat` row, where it is empty; an override is a subset of the derived levels; each Penguin Go row's `thinking` equals that of the same model's vendor row.

### 3.9 Defaults

| Default | Families |
| --- | --- |
| Documented | GPT-5.5, GPT-5.6, GPT-6 Luna, GPT-6.1 Sol and Terra; Claude 4.6–4.8, Opus 5, Fable 5 and 5.1, Opus, Sonnet and Haiku 5.5; Gemini 3 Flash, 3.1 Pro, 3.6–3.8 Flash, Nano Banana, Gemini 4; DeepSeek V4; GLM; Kimi K2.6, K3; MiniMax M3, M3.1-Flash, M4; the vLLM profiles; the Fireworks, SiliconFlow and DashScope `openai-chat` rows; the gateway and Penguin Go rows that serve these models |
| Median, odd count | GPT-5.4 and its Mini and Nano (`medium`); Gemini Flash-Lite (`low`, `medium`, `high` gives `medium`) and Flash Image (`high` only), whose documented `minimal` no level sends; GPT-5.4 Pro, GPT-5.5 Pro, GPT-6 Astra, GPT-6.2 Astra and Sol, MiniMax M2.x and every gateway row whose vendor cannot turn thinking off and documents no default (`high`) |
| Median, even count (higher middle) | Claude Sonnet 5 and every `openai-responses`, `ant-messages` and unknown-family `mmsp` row listing all six whose vendor documents no default (`high`); Gemini 2.5 and Omni (`low`, `high` gives `high`); Kimi K2.5 (`none`, `low` gives `low`) |
| Median, `openai-chat` | A model and endpoint whose row states no default, all six listed (`high`) |

## 4. Drawbacks

- **Gateways of unknown families list every level**: `openai-responses` and `ant-messages` forward the level, so a model the vendor clients do not know lists all six even where it runs fewer.
- **Median defaults are not the vendor's**: A median default is a preselection only; a request without a level still runs at whatever the endpoint applies.
- **Changed requests**: GLM-5.2 receives `high` for `low` and `medium` and `max` for `xhigh`, the GLM generations before 5.2 no longer receive `reasoning_effort`, GPT-5.4 and 5.5 and their Pro models receive only the efforts they accept, gateways send `low` for `none` on models that cannot turn thinking off, `none` no longer sends Gemini's `minimal` or Claude Sonnet 5.5's `between_tools`, so it thinks more there than before, and `openai-chat` sends `reasoning_effort` on request (§3.6).

## 5. Rationale and Alternatives

- **A list per row**: Writing levels into each of hundreds of rows would drift from the mappings the requests actually use, and would leave user-added models without levels.
- **The vendor's own values**: Listing `minimal` or `between_tools` would make every host map vendor vocabularies again; hosts speak MMSP levels.
- **A least-thinking `none` with a flag**: Listing `minimal` and `between_tools` as `none`, with a field saying whether `none` turns thinking off, made a host label `none` two ways. The owner chose instead to list `none` only where it is off (2026-12-14), so a listed `none` always means off.
- **Separate functions and flat fields**: An earlier draft had a function each for the levels, the default and the applied level, a level method on every client class, and flat row fields. The owner asked for a simpler API (2026-12-14): one function and one object carry the same answers.
- **Raising for an unlisted level**: That would break every stored level that is not listed; the degrade stays, and `MMSP_DEBUG` shows it.
- **`reasoning_effort` by default on `openai-chat`**: Many compatible endpoints refuse or ignore the field, and SiliconFlow accepts any value without effect (`bogus` returns 200, verified live 2026-12-13), so it is sent only on request and listed only where verified.

## 6. Unresolved Questions

None.
