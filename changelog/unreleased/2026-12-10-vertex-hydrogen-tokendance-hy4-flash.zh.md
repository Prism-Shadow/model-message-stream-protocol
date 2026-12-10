# Vertex AI 上的 Gemini 4 Hydrogen 与 TokenDance 上的 Hy4 Flash 加入注册表与状态看板

- **Date:** 2026-12-10
- **Type:** feature
- **Scope:** `registry`, `.github`, `llmsdk_docs`, `skills`
- **PR:** [#375](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/375)

[English](2026-12-10-vertex-hydrogen-tokendance-hy4-flash.md)

## 变更内容

- Vertex AI 上的 `gemini-4-hydrogen`（`google-genai`，`https://aiplatform.googleapis.com`）与 TokenDance 上的 `hy4-flash`（`openai-responses`，`https://tokendance.space/gateway/v1`）在两个包中加入注册表（条目由 397 增至 399）。
- `.github/status/targets.json` 改为探测 Vertex AI 的 `gemini-4-hydrogen`（原为 `gemini-3.8-flash`）与 TokenDance 的 `hy4-flash`（原为 `mimo-v2.6-flash`），两者均声明 `"thinking": "text"`。
- `.github/ci/models.json` 以 `gemini-4-hydrogen` 取代 `gemini-3.8-flash` 作为 Vertex AI `google-genai` 的文本用例，并新增 TokenDance `hy4-flash` 为 `slow` 的 `openai-responses` 用例。
- `llmsdk_docs/gemini4/` 新增 Hydrogen 在 Vertex AI 上的模型卡片与价格快照（`docs/vertex-gemini-4-hydrogen.md`、`docs/vertex-pricing.md`，2026-12-10 读取），以及其 Vertex AI 抓包记录。
- `mmsp-python` 与 `mmsp-typescript` skill 列出 Vertex AI 上的 Gemini 4，并把 `hy4-flash` 列入 TokenDance 的 `openai-responses` 模型。

## 注册表元数据

| 模型 | Base URL | 客户端 | 模态 | 上下文 | 每百万 Token 价格 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| `gemini-4-hydrogen` | `https://aiplatform.googleapis.com` | `google-genai` | Text, Image, Video, Audio → Text | 1,048,576 | 输入 $1.5，缓存命中 $0.075，输出 $7.5 | Vertex AI 模型卡片与 global 标准价格，2026-12-10 读取 |
| `hy4-flash` | `https://tokendance.space/gateway/v1` | `openai-responses` | Text, Image → Text | 1,000,000 | 输入 ¥0.25，缓存命中 ¥0.01，输出 ¥1 | TokenDance 目录的 `items` 价格，2026-12-10 读取 |

Hydrogen 在 Vertex AI 上支持 `low`、`medium`、`high`（默认）与 `xhigh` 四档思考等级，`google-genai` 最高发送 `high`。TokenDance 在 Messages、Chat Completions 与 Responses 上以同一价格提供 `hy4-flash`；它在 Responses 的 summary 通道上流式输出模型的思考，并接受从 `none` 到 `max` 的每一档 `reasoning.effort`。
