# The status probe asked Claude Haiku 5.5 on Bedrock at `high` with 4,096 tokens and checked its thinking text

- **Date:** 2026-12-15
- **Type:** process
- **Scope:** `.github`, `tests`
- **PR:** [#396](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/396)

[中文版](2026-12-15-status-haiku-thinking-level.zh.md)

## What changed

- `.github/status/probe.py` read an optional `thinking_level` on each target in `targets.json`, sent in place of the run-wide `thinking_level` for that target alone. A level outside the `levels` that `thinking_info(model, client)` lists for the target's model and client stopped the run before any request, naming the target and, for a level that runs as another, the level it runs as.
- It read an optional `max_tokens` on each target the same way, in place of the run-wide `max_tokens`; a value that is not a positive whole number stopped the run before any request, naming the target. The retry of an answer cut at `max_tokens` doubled the target's own budget.
- `targets.json` asked `global.anthropic.claude-haiku-5-5` on Bedrock (`anthropic-official`, `bedrock://us-east-1`) at `high` with `max_tokens` 4096 and declared `"thinking": "text"`; the other 7 targets kept the run-wide `low` and 1024. With `thinking_summary` on run-wide, its request carried adaptive thinking at effort `high` with `display: "summarized"`, and the status board judged its thinking check, which it had shown as n/a.
- `.github/status/test_probe.py` checked that a target's own level and budget are sent while the others keep the run-wide ones, that its own level turns the thinking check on in a run without a level, and that an unknown level, a level the model runs as another, or a budget that is not a positive whole number stops the run when the targets are loaded.
