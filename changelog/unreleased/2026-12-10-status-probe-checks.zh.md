# 状态探测每次对每个目标只请求一次，并按完成、思考与工具参数三项检查评判

- **Date:** 2026-12-10
- **Type:** feature
- **Scope:** `.github`, `site`
- **PR:** [#374](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/374)

[English](2026-12-10-status-probe-checks.md)

## 改动内容

- `.github/status/probe.py` 每次运行对每个目标只请求一次，不再间隔 2 秒连续请求三次；状态文件记录 `samples: 1`。`targets.json` 去掉 `samples`，`max_tokens` 从 2048 降为 1024，保留 `thinking_level: "low"` 并新增 `thinking_summary: true`。
- 提示词要求约 50 词的故事（原为 300 词），通过一次调用每个请求都提供的工具 `save_story(title, story, mood)` 交回，工具附带 JSON schema（`mood` 取 `hopeful`、`eerie`、`bittersweet` 之一，`story` 至少 100 个字符），并要求模型先在思考中构思。
- 这一次回答按三项检查评判，记录在采样的 `checks` 中：`completion`（`pass` 或 `error`）、`thinking`（有非空的思考文本，否则为 `no_thinking`）与 `tool_args`（恰好一次调用所提供的工具，且参数能解析为符合 schema 的 JSON，否则为 `no_tool_call`、`many_tool_calls` 或 `bad_arguments`，并以 `tool_args_error` 指出参数违反 schema 的位置）。未完成的回答只评判 `completion`。
- 思考检查只适用于声明了 `"thinking": "text"` 的目标，或声明 `"thinking": "tokens"` 的目标（`thoughts_tokens > 0` 即通过，无需文本）；未作声明的目标不检查思考。`"tools": false` 的目标不发送工具，也不做工具检查。
- 目标状态改为：回答完成且通过全部适用检查时为 `up`，完成但有检查未通过时为 `degraded`，请求失败时为 `down`。`latest.json`、`history.json`、`history/YYYY.json` 与每次运行的文件为每个目标新增 `checks` 对象：`{"completion" | "thinking" | "tool_args": {"pass", "of", "reason"} | null}`；此前写入的日期保持三次采样的原有格式。
- TTFT 除文本与思考增量外也计入第一个工具调用参数增量；运行摘要表格的 `OK` 列改为 `Checks`。
- `.github/status/targets.json` 为 DeepSeek 官方 `deepseek-flash`、Vertex `gemini-3.8-flash`、TokenDance 的 `deepseek-v4.1-flash`、`deepseek-v4.1-flash-1017`、`qwen3.8-flash` 与 `mimo-v2.6-flash`、Penguin Go 的 `deepseek-flash` 声明 `"thinking": "text"`，为 TokenDance `glm-5.3-flash` 声明 `"thinking": "tokens"`。新增 Penguin Go 的 `deepseek-flash`（`mmsp`，`https://go.penguin.ooo/api/v1`，密钥 `PENGUIN_GO_API_KEY`，由 `.github/workflows/status.yml` 从仓库 secret `PENGUIN_API_KEY` 读取）与经 `ant-messages`（`https://tokendance.space/gateway`）的 TokenDance `deepseek-v4.1-flash-1017`；Bedrock 目标由 `global.anthropic.claude-sonnet-4-6` 换为 `global.anthropic.claude-haiku-5-5`，不检查思考。
- 写入状态文件的错误文本会遮盖以 `ep_` 或 `sk-` 前缀出现的密钥。
- `pytest.yml` 运行探测的离线测试 `.github/status/test_probe.py`。
- `/status/` 与 `/zh/status/` 在每个渠道的行内显示完成、思考、工具参数三个图标：检查通过时为灰色，未通过时为琥珀色或红色，不检查时为浅色。未通过的检查还会以一句简短的话说明，例如 "No thinking returned" / 「未返回思考内容」 或 "Request failed: <error>" / 「请求失败：<error>」，显示在渠道状态图标、状态文字与检查图标的悬停提示中，以及每天卡片的状态下方；通过的检查不增加说明。三次采样的日期在说明后附上次数，卡片也只为这类日期显示应答次数。没有 `checks` 的日期与 `latest.json` 条目不显示图标。
- `site/src/components/StatusBoard.astro` 在客户端脚本中导入 `PLACEHOLDER` 与 `initialOf`，没有标志的服务商（如 Penguin Go）改为显示首字母，不再因 `PLACEHOLDER is not defined` 使整个看板无法绘制。
