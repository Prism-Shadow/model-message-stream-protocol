# 状态探测按完成、思考与工具参数三项检查评判每次采样

- **Date:** 2026-12-10
- **Type:** feature
- **Scope:** `.github`, `site`
- **PR:** [#374](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/374)

[English](2026-12-10-status-probe-checks.md)

## 改动内容

- `.github/status/targets.json` 为每次采样提供一个工具 `save_story(title, story, mood)` 及其 JSON schema（`mood` 取 `hopeful`、`eerie`、`bittersweet` 之一，`story` 至少 200 个字符），发送 `thinking_summary: true`，并要求模型通过一次工具调用交回约 300 词的故事，而不是直接作答。每次采样仍只发一个请求。
- `.github/status/probe.py` 对每次采样做三项检查，记录在采样的 `checks` 中：`completion`（`pass` 或 `error`）、`thinking`（有非空的思考文本，否则为 `no_thinking`）与 `tool_args`（恰好一次调用所提供的工具，且参数能解析为符合 schema 的 JSON，否则为 `no_tool_call`、`many_tool_calls` 或 `bad_arguments`，并以 `tool_args_error` 指出参数违反 schema 的位置）。未完成的回答只评判 `completion`。
- 目标可声明 `"thinking": "tokens"`（计费思考但不返回思考文本的服务商，`thoughts_tokens > 0` 即通过）、`"thinking": false` 或 `"tools": false`（不检查，且不发送工具）。
- 目标只有在每次采样都完成并通过全部检查时才为 `up`；部分采样未通过部分检查时为 `degraded`；没有一次采样完成时为 `down`。`latest.json`、`history.json`、`history/YYYY.json` 与每次运行的文件为每个目标新增 `checks` 对象：`{"completion" | "thinking" | "tool_args": {"pass", "of", "reason"} | null}`；此前写入的日期保持原有格式。
- TTFT 除文本与思考增量外也计入第一个工具调用参数增量；运行摘要表格的 `OK` 列改为 `Checks`。
- `.github/status/targets.json` 新增 Penguin Go 上的 `deepseek-flash`（`mmsp`，`https://go.penguin.ooo/api/v1`），密钥为 `PENGUIN_GO_API_KEY`，由 `.github/workflows/status.yml` 从同名仓库 secret 传入；并新增经 `ant-messages`（`https://tokendance.space/gateway`）探测的 TokenDance `deepseek-v4.1-flash-1017`。
- 写入状态文件的错误文本会遮盖以 `ep_` 或 `sk-` 前缀出现的密钥。
- `pytest.yml` 运行探测的离线测试 `.github/status/test_probe.py`。
- `/status/` 与 `/zh/status/` 在每个渠道的行内显示完成、思考、工具参数三个图标：检查通过时为灰色，部分或全部采样未通过时为琥珀色或红色；悬停提示给出检查项、通过的采样数与失败原因。每天的卡片显示当天的同样三个图标。没有 `checks` 的日期与 `latest.json` 条目不显示图标。
- `site/src/components/StatusBoard.astro` 在客户端脚本中导入 `PLACEHOLDER` 与 `initialOf`，没有标志的服务商（如 Penguin Go）改为显示首字母，不再因 `PLACEHOLDER is not defined` 使整个看板无法绘制。
