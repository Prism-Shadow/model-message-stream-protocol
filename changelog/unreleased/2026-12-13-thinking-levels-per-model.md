# Each model lists the thinking levels it tells apart

- **Date:** 2026-12-13
- **Type:** feature
- **Scope:** `registry`, `base_client`, `zai_official`, `integration`, `site`
- **PR:** [#383](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/383)

[中文版](2026-12-13-thinking-levels-per-model.zh.md)

## What changed

- MMSP-RFC-0014 ([#382](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/382)): `thinkingLevelsFor(model, clientType?)` / `thinking_levels_for(model, client_type=None)` list the thinking levels that send different thinking parameters to a model through a client type, from lowest to highest, for any model id; a model whose client sends no thinking parameter, or the same one for all six levels, lists none. `appliedThinkingLevelFor` / `applied_thinking_level_for` give the listed level a level runs as, and `defaultThinkingLevelFor` / `default_thinking_level_for` the listed level a request without `thinking_level` runs at, where the vendor documents it. All three route as `AutoLLMClient` does without reading `CLIENT_TYPE`, and raise `RoutingError` where it would.
- Levels that send the same parameters collapse into one, listed under the level the value is named after, else the lowest of them: `deepseek-v4-flash` lists `none`, `low`, `high`, `max`, and `xhigh` runs as `high` there.
- Each client's level mapping moved from its client class into a `thinking` module in its folder that imports no SDK, which the client calls. Every client class gained `thinkingLevels(model)`, `appliedThinkingLevel(model, level)` and `defaultThinkingLevel(model)` (classmethods `thinking_levels`, `applied_thinking_level`, `default_thinking_level` in Python), and `ClientPlugin` gained `thinkingParams` / `thinking_params`, through which a plugin a model id enables changes the parameters, as `GptPlugin` does for GPT-6's `none`.
- `SupportedModel` gained `thinking_levels` and `default_thinking_level`, filled from the row's client: 276 of the 399 entries list levels and 108 a default. Eight OpenRouter rows of models that never reason (`cohere/command-a`, `meta-llama/llama-4-maverick`, `meta-llama/llama-4-scout`, `mistralai/codestral-2508`, `mistralai/ministral-14b-2512`, `perplexity/sonar-pro`, `perplexity/sonar`, `qwen/qwen3-coder-next`) list none.
- `zai-official` sends GLM-5.2 the effort it settles on, `high` for `low` to `high` and `max` for `xhigh` and `max`, and sends the GLM generations before 5.2, which ignore the effort, no `reasoning_effort`.
- `moonshot-official` sends Kimi K2.7 Code, which always thinks and refuses `{"type": "disabled"}`, `{"type": "enabled", "keep": "all"}` for `none` too, so it lists no levels.
- With `MMSP_DEBUG` set, a request at a level that runs as another logs one line, `MMSP thinking level xhigh runs as high on deepseek-v4-flash (DeepSeekOfficialClient)`, to the console in TypeScript and stderr in Python.
- The MMSP server's `GET /v1/models` lists each model's `thinking_levels` and `default_thinking_level`, derived from the row's model id and client type.
- The site's `models.json` carries both fields; the configuration, models, client and server pages and the skills' API references describe them.
