# Registry：修正 Penguin Go 与 OpenRouter 的价格

- **Date:** 2026-12-15
- **Type:** fix
- **Scope:** `registry`
- **PR:** [#401](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/401)

[English](2026-12-15-registry-price-audit.md)

## 变更内容

- 三个 Penguin Go 行改用中继自身目录 `https://go.penguin.ooo/api/client/models` 的价格（2026-12-15 用密钥读取）：

  | 行 | 修改前 | 修改后 |
  | --- | --- | --- |
  | `gemini-4-argon` | 输入 $2、输出 $10、缓存读取 $0.10 | 输入 $4、输出 $20、缓存读取 $0.20 |
  | `gemini-3.8-flash-tts` | 缓存读取按输入价 $0.50 计 | 缓存读取 $0 |
  | `deepseek-tts` | 缓存读取按输入价 ¥300 计 | 缓存读取 ¥0 |

- Penguin Go 的 `gemini-omni-1.2-flash` 行改用 Google 的分模态价格（即其 `gemini-official` 行的价格）：输入 $1.50，文本输出与思考 $9，视频输出 $12，取代三者统一的 $12 输出价；中继目录给出的是统一的 $12。该行补上目录中的上下文窗口 131,072。

- 三个 OpenRouter 行改用实时模型 API 报价的 endpoint，读自 `https://openrouter.ai/api/v1/models` 与各模型的 `/endpoints` 列表（2026-12-15）；三者均无折扣：

  | 行 | 报价 endpoint | 修改前 | 修改后 |
  | --- | --- | --- | --- |
  | `z-ai/glm-5.2` | CoreWeave（fp4） | $0.0341 / $7.00 / $0.033 | $0.62 / $2.42 / $0.14 |
  | `moonshotai/kimi-k3` | Wafer（mxfp4） | $0.239 / $10.80 / $0.21 | $0.192 / $15.90 / $0.182 |
  | `deepseek/deepseek-v4.1-flash` | Wafer（`wafer/us`，mxfp4） | $0.02 / $1.00 / $0.015 | $0.05 / $0.48 / $0.018 |

  价格依次为输入 / 输出 / 缓存读取，单位为每百万 token。
- Penguin Go 一节的来源说明写明价格已与中继自身目录核对。
