# The status probe judged every sample on completion, thinking and tool arguments

- **Date:** 2026-12-10
- **Type:** feature
- **Scope:** `.github`, `site`
- **PR:** [#374](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/374)

[中文版](2026-12-10-status-probe-checks.zh.md)

## What changed

- `.github/status/targets.json` offered every sample one tool, `save_story(title, story, mood)` with a JSON schema (`mood` an enum of `hopeful`, `eerie`, `bittersweet`; `story` at least 200 characters), sent `thinking_summary: true`, and asked for the 300-word story through one call of that tool instead of as the reply. Each sample stayed one request.
- `.github/status/probe.py` judged every sample on three checks, recorded as `checks` on the sample: `completion` (`pass` or `error`), `thinking` (non-empty thinking text, else `no_thinking`) and `tool_args` (exactly one call of the offered tool whose arguments parse as JSON and fit the schema, else `no_tool_call`, `many_tool_calls` or `bad_arguments`, with `tool_args_error` naming where the arguments broke the schema). An answer that did not complete was judged on `completion` only.
- A target could declare `"thinking": "tokens"` (a provider that bills thinking without returning its text passed on `thoughts_tokens > 0`), `"thinking": false` or `"tools": false` (not checked, and sent no tool).
- A target's status became `up` only when every sample completed and passed every check, `degraded` when some sample failed some check, and `down` when no sample completed. `latest.json`, `history.json`, `history/YYYY.json` and the run files gained a per-target `checks` object, `{"completion" | "thinking" | "tool_args": {"pass", "of", "reason"} | null}`; days written earlier keep their old shape.
- TTFT counted the first tool-call argument delta as well as text and thinking deltas, and the run's step summary replaced its `OK` column with `Checks`.
- `.github/status/targets.json` probed `deepseek-flash` on Penguin Go (`mmsp`, `https://go.penguin.ooo/api/v1`) with `PENGUIN_GO_API_KEY`, which `.github/workflows/status.yml` passed from the repository secret of that name, and TokenDance's `deepseek-v4.1-flash-1017` through `ant-messages` (`https://tokendance.space/gateway`).
- Error text written to the status files masked keys quoted by their `ep_` or `sk-` prefix.
- `pytest.yml` ran the probe's offline tests, `.github/status/test_probe.py`.
- `/status/` and `/zh/status/` showed three icons in each channel's line, completion, thinking and tool arguments, grey while a check passed and amber or red when some or every sample failed it, with the check, the samples that passed and the failure reason in the tooltip; each day's card showed the same icons for that day. Days and `latest.json` entries without `checks` showed no icons.
- `site/src/components/StatusBoard.astro` imported `PLACEHOLDER` and `initialOf` into its client script, so a provider without a mark, such as Penguin Go, drew its initial instead of stopping the board with `PLACEHOLDER is not defined`.
