# 状态探测只监测 TokenDance 的四个通道：DeepSeek 最新的 Flash、GLM-5.3 Flash、Qwen3.8 Flash 与 Hy4 Flash

- **Date:** 2026-12-14
- **Type:** process
- **Scope:** `.github`
- **PR:** [#393](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/393)

[English](2026-12-14-status-tokendance-targets.md)

## 变更内容

- `.github/status/targets.json` 改为探测 TokenDance 的 `deepseek-flash-latest`（`deepseek-official`，`https://tokendance.space/gateway/v1`，`"thinking": "text"`），即该网关对 DeepSeek 最新 Flash 的别名，取代 `openai-responses` 上的 `deepseek-v4.1-flash` 与 `ant-messages` 上的 `deepseek-v4.1-flash-1017`。
- TokenDance 保留 `glm-5.3-flash`、`qwen3.8-flash` 与 `hy4-flash`，探测共 8 个目标，其中 4 个在 TokenDance 上。第一次写出不含这两个通道的 `latest.json` 的运行之后，状态面板不再显示它们。
