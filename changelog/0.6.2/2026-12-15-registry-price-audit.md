# Registry: Penguin Go and OpenRouter price corrections

- **Date:** 2026-12-15
- **Type:** fix
- **Scope:** `registry`
- **PR:** [#401](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/401)

[中文版](2026-12-15-registry-price-audit.zh.md)

## What changed

- Three Penguin Go rows took the prices of the relay's own catalog, `https://go.penguin.ooo/api/client/models`, read with a key on 2026-12-15:

  | Row | Before | After |
  | --- | --- | --- |
  | `gemini-4-argon` | $2 input, $10 output, $0.10 cache read | $4 input, $20 output, $0.20 cache read |
  | `gemini-3.8-flash-tts` | cache read at the $0.50 input price | cache read $0 |
  | `deepseek-tts` | cache read at the ¥300 input price | cache read ¥0 |

- The Penguin Go `gemini-omni-1.2-flash` row took Google's prices by modality, those of its `gemini-official` row: $1.50 input, $9 text output and thinking, $12 video output, in place of one $12 output rate for all three; the relay's catalog states the one $12 rate. The row gained the catalog's context window, 131,072.

- Three OpenRouter rows took the endpoint the live models API quotes, read from `https://openrouter.ai/api/v1/models` and each model's `/endpoints` list on 2026-12-15; none of the three runs a discount:

  | Row | Quoted endpoint | Before | After |
  | --- | --- | --- | --- |
  | `z-ai/glm-5.2` | CoreWeave (fp4) | $0.0341 / $7.00 / $0.033 | $0.62 / $2.42 / $0.14 |
  | `moonshotai/kimi-k3` | Wafer (mxfp4) | $0.239 / $10.80 / $0.21 | $0.192 / $15.90 / $0.182 |
  | `deepseek/deepseek-v4.1-flash` | Wafer (`wafer/us`, mxfp4) | $0.02 / $1.00 / $0.015 | $0.05 / $0.48 / $0.018 |

  The prices read input / output / cache read, per million tokens.
- The Penguin Go section's source note named the relay's catalog as the source the prices were checked against.
