# The status probe judged one answer per target on completion, thinking and tool arguments

- **Date:** 2026-12-10
- **Type:** feature
- **Scope:** `.github`, `site`
- **PR:** [#374](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/374)

[中文版](2026-12-10-status-probe-checks.zh.md)

## What changed

- `.github/status/probe.py` asked each target once per run instead of three times, 2 s apart; the status files record `samples: 1`. `targets.json` dropped `samples`, lowered `max_tokens` from 2048 to 1024, kept `thinking_level: "low"` and added `thinking_summary: true`.
- The prompt asked for a story of about 50 words instead of 300, saved through one call of a tool every request is offered, `save_story(title, story, mood)` with a JSON schema (`mood` an enum of `hopeful`, `eerie`, `bittersweet`; `story` at least 100 characters), and asked the model to plan it in its thinking first.
- That one answer was judged on three checks, recorded as `checks` on the sample: `completion` (`pass` or `error`), `thinking` (non-empty thinking text, else `no_thinking`) and `tool_args` (exactly one call of the offered tool whose arguments parse as JSON and fit the schema, else `no_tool_call`, `many_tool_calls` or `bad_arguments`, with `tool_args_error` naming where the arguments broke the schema). An answer that did not complete was judged on `completion` only.
- The thinking check applied only to a target that declares `"thinking": "text"`, or `"thinking": "tokens"`, which passes on `thoughts_tokens > 0` without text; a target that declares nothing was not checked for thinking. `"tools": false` sent a target no tool and left the tool check out.
- A target's status became `up` when its answer completed and passed every check judged, `degraded` when it completed but failed a check, and `down` when it failed. `latest.json`, `history.json`, `history/YYYY.json` and the run files gained a per-target `checks` object, `{"completion" | "thinking" | "tool_args": {"pass", "of", "reason"} | null}`; days written earlier keep their three-sample shape.
- TTFT counted the first tool-call argument delta as well as text and thinking deltas, and the run's step summary replaced its `OK` column with `Checks`.
- `.github/status/targets.json` declared `"thinking": "text"` for DeepSeek official `deepseek-flash`, Vertex `gemini-3.8-flash`, TokenDance `deepseek-v4.1-flash`, `deepseek-v4.1-flash-1017`, `qwen3.8-flash` and `mimo-v2.6-flash`, and Penguin Go `deepseek-flash`, and `"thinking": "tokens"` for TokenDance `glm-5.3-flash`. It probed Penguin Go's `deepseek-flash` (`mmsp`, `https://go.penguin.ooo/api/v1`, key `PENGUIN_GO_API_KEY`, which `.github/workflows/status.yml` read from the `PENGUIN_API_KEY` repository secret) and TokenDance's `deepseek-v4.1-flash-1017` through `ant-messages` (`https://tokendance.space/gateway`), and replaced Bedrock's `global.anthropic.claude-sonnet-4-6` with `global.anthropic.claude-haiku-5-5`, not checked for thinking.
- Error text written to the status files masked keys quoted by their `ep_` or `sk-` prefix.
- `pytest.yml` ran the probe's offline tests, `.github/status/test_probe.py`.
- `/status/` and `/zh/status/` showed three icons in each channel's line, completion, thinking and tool arguments: grey when a check passed, amber or red when it failed, faint when not checked. A failed check also read as one short line, such as "No thinking returned" / 「未返回思考内容」 or "Request failed: <error>" / 「请求失败：<error>」, in the tooltips of the channel's state icon, its state word and its check icons, and under the state in each day's card; a check that passed added no line. A day probed three times added the count to the line, and the card showed the answered count only for such a day. Days and `latest.json` entries without `checks` showed no icons.
- `site/src/components/StatusBoard.astro` imported `PLACEHOLDER` and `initialOf` into its client script, so a provider without a mark, such as Penguin Go, drew its initial instead of stopping the board with `PLACEHOLDER is not defined`.
