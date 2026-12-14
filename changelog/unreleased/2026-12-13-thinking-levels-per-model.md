# Each model lists the thinking levels it tells apart

- **Date:** 2026-12-13
- **Type:** feature
- **Scope:** `registry`, `base_client`, `openai_chat`, `integration`, `site`
- **PR:** [#383](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/383)
- **Breaking:** yes — `openai-chat` sends `reasoning_effort` for a requested `thinking_level` to an endpoint with no registry row

[中文版](2026-12-13-thinking-levels-per-model.zh.md)

## What changed

- MMSP-RFC-0014 ([#382](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/382)): `thinkingLevelsFor(model, clientType?)` / `thinking_levels_for(model, client_type=None)` list the thinking levels that send different thinking parameters to a model through a client type, from lowest to highest, for any model id; a model whose client sends no thinking parameter, or the same one for all six levels, lists none. `appliedThinkingLevelFor` / `applied_thinking_level_for` give the listed level a level runs as, `defaultThinkingLevelFor` / `default_thinking_level_for` the default level, and `thinkingCanDisableFor` / `thinking_can_disable_for` whether `none` turns thinking off. All four route as `AutoLLMClient` does without reading `CLIENT_TYPE`, and raise `RoutingError` where it would.
- Levels that send the same parameters collapse into one, listed under the level the value is named after, else the lowest of them: `deepseek-v4-flash` lists `none`, `low`, `high`, `max`, and `xhigh` runs as `high` there.
- The default level is the one the vendor documents for a request without `thinking_level`, else the median of the listed levels, the higher middle one for an even count: GPT-6 Astra's is `high`, GPT-5.4's `medium`. Every model with levels has one, `openai-chat` included, so a host always stores an explicit level; a request without a level still sends nothing.
- `thinking_can_disable` is false where `none` only asks for the least thinking: Gemini's `minimal` and Claude Sonnet 5.5's `between_tools` stay listed as `none`.
- Each client's level mapping moved from its client class into a `thinking` module in its folder that imports no SDK, which the client calls. Every client class gained `thinkingLevels(model)`, `appliedThinkingLevel(model, level)`, `defaultThinkingLevel(model)` and `thinkingCanDisable(model)` (classmethods `thinking_levels`, `applied_thinking_level`, `default_thinking_level`, `thinking_can_disable` in Python), and `ClientPlugin` gained `thinkingParams` / `thinking_params`, through which a plugin a model id enables changes the parameters, as `GptPlugin` does for GPT-6's `none`.
- `SupportedModel` gained `thinking_levels`, `default_thinking_level`, and `thinking_can_disable`, filled from the row's client: 283 of the 399 entries list levels, each with a default. Eight OpenRouter rows of models that never reason (`cohere/command-a`, `meta-llama/llama-4-maverick`, `meta-llama/llama-4-scout`, `mistralai/codestral-2508`, `mistralai/ministral-14b-2512`, `perplexity/sonar-pro`, `perplexity/sonar`, `qwen/qwen3-coder-next`) list none.
- The `mmsp` client takes the levels of the vendor client a model id's family names, so the eight Penguin Go rows list the same levels, default and off switch as the same models on Google's and DeepSeek's endpoints.
- `openai-responses` and `ant-messages` send `low` for `none` where the vendor model cannot turn thinking off: OpenRouter refuses `none` on `anthropic/claude-opus-5.5` with 400 "Reasoning is mandatory for this endpoint and cannot be disabled". The Claude 5 and 5.5 models other than Opus 5 and Sonnet 5, the Gemini 3 and 4 models, MiniMax M2.x, M3.1-Flash and M4, GPT-6 Astra, GPT-6.1 Sol and GPT-6.2, `gpt-oss-120b` and the GPT Pro models no longer list `none` there.
- `openai-chat` sends `reasoning_effort`, named after the requested level, when `thinking_level` is set, and nothing when it is not. To a model and endpoint with a registry row it sends only a level the row lists, logging any other under `MMSP_DEBUG`. Nine catalog rows list levels from their endpoint's documentation: the Fireworks DeepSeek V4 and V4.1, GLM 5.2 and Kimi K3 rows, SiliconFlow's `deepseek-ai/DeepSeek-V4-Flash` and DashScope's `MiniMax/MiniMax-M4`. The vLLM adapter keeps its chat template switch, and the `mistral` plugin its own mapping.
- Request fixes:
  - `zai-official` sends GLM-5.2 the effort it settles on, `high` for `low` to `high` and `max` for `xhigh` and `max`, and sends the GLM generations before 5.2, which ignore the effort, no `reasoning_effort`.
  - `moonshot-official` sends Kimi K2.7 Code, which always thinks and refuses `{"type": "disabled"}`, `{"type": "enabled", "keep": "all"}` for `none` too, so it lists no levels.
  - `openai-official` sends GPT-5.4, GPT-5.4 Mini and Nano and GPT-5.5 `xhigh` for `max`, and GPT-5.4 Pro and GPT-5.5 Pro, which take `medium` to `xhigh` only, `medium` for `none` and `low` and `xhigh` for `max`.
  - `anthropic-official` sends Claude Haiku 5.5 `{"type": "disabled"}` for `none`, which Anthropic documents it accepts at `high` effort or below, where it sent adaptive thinking at `low` effort.
- With `MMSP_DEBUG` set, a request at a level that runs as another logs one line, `MMSP thinking level xhigh runs as high on deepseek-v4-flash (DeepSeekOfficialClient)`, to the console in TypeScript and stderr in Python.
- The MMSP server's `GET /v1/models` lists each model's thinking fields, derived from the row's model id and client type.
- The site's `models.json` carries the fields; the configuration, models, client and server pages and the skills' API references describe them.
- The site's model index has a Thinking column from 1280 pixels wide: a ladder of the six levels with the listed ones drawn, the default darkest and `none` a ring where it turns thinking off, beside the default's name; the code dialog lists the levels in words at any width.
- The playground's thinking level menu lists only the chosen model's levels, from a new `POST /api/thinking` route that answers for typed-in model ids too, and preselects the default, so every message carries an explicit level. `none` reads "None (off)" where it turns thinking off and "Minimal" where it does not; a model that lists no levels shows a disabled "Not sent". The "Default" option is gone.

## Compatibility

- A caller that sets `thinking_level` on `openai-chat` for an endpoint with no registry row now sends `reasoning_effort`. An endpoint that refuses the field fails the request; leave `thinking_level` unset there to send what was sent before.
