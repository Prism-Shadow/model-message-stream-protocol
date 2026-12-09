# MiniMax-M4, GLM-5.4, Qwen4-35B-A3B and Gemini Nano Banana 3

- **Date:** 2026-12-09
- **Type:** feature
- **Scope:** `minimax_official`, `zai_official`, `google_official`, `registry`, `ci`
- **PR:** [#370](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/370)

[中文版](2026-12-09-minimax-m4-glm-5-4-qwen4-nano-banana-3.zh.md)

## What changed

- `minimax-official` served `MiniMax-M4` on MiniMax-M3.1-Flash's contract: `ThinkingLevel.NONE` → `"low"` and `LOW`..`MAX` as given (`reasoning.effort: "none"` answers 400 error 2013), and `fast_mode` and `tool_choice: "none"` raise `UnsupportedParameterError`, matched on `"minimax-m4"` beside `"m3.1"` (M4 answers `service_tier: null` to a priority request and calls the tools under `tool_choice: "none"`). Its tool calls are read from `response.output_item.done`, as on M3.1-Flash, and a replayed reasoning item rebuilt from the thinking text alone is accepted.
- `zai-official` sent image items to `glm-5.4` as well as `glm-5.3-flash`, matched on the lowercased id; GLM-5.4 keeps GLM-5.3's forced thinking and `("low", "high", "max")` effort (`none`, `minimal`, `medium`, `xhigh` and `thinking.type: "disabled"` answer error 1210).
- `google-official` served `gemini-nano-banana-3` through the existing `"gemini-nano-banana"` thinking tier, `("minimal", "medium", "high")`; `low` and `xhigh` answer 400.
- The registry added 9 entries, expanding to 393 entries:
  - `MiniMax-M4` on MiniMax (`minimax-official`, Text/Image in, Text out, 1,000,000 context, $0.80 prompt / $3.10 output / $0.05 cached per 1M tokens), `minimax/minimax-m4` on OpenRouter (`openai-responses`, the same window and rates), and `minimax-m4` on TokenDance (`minimax-official` at `https://tokendance.space/gateway/v1`, 1,000,000 context, ¥5.00 / ¥20.00 / ¥0.30).
  - `glm-5.4` on Z.AI (`zai-official`, Text/Image in, Text out, 1,000,000 context, $1.40 / $4.40 / $0.26), `z-ai/glm-5.4` on OpenRouter (`zai-official`, 1,048,576 context, $1.40 / $4.40 / $0.26), and `glm-5.4` on TokenDance (`zai-official`, 1,000,000 context, ¥8.00 / ¥28.00 / ¥2.00).
  - `qwen/qwen4-35b-a3b` on OpenRouter (`openai-responses`, Text/Image in, Text out, 1,048,576 context, $0.024 / $0.144 / $0.0012).
  - `gemini-nano-banana-3` on the Gemini API (`google-official`, Text/Image/Video in, Image out, 131,072 context, $1.50 prompt / $30.00 output) and `google/gemini-nano-banana-3` on OpenRouter (`openai-image`, Text in, Image out, $1.50 / $30.00).
- The section headers of the registry counted their rows again: 70 official, 145 OpenRouter, 69 TokenDance.
- `.github/ci/models.json` moved to the newest generations: `MiniMax-M4` replaced `MiniMax-M3.1-Flash` under `minimax-official`, `ant-messages`, `openai-chat` and `openai-responses`; `glm-5.4` replaced `glm-5.3-flash` under `zai-official` and `glm-5.3` under `openai-chat` and `openai-responses`, with image understanding; `z-ai/glm-5.4` replaced `z-ai/glm-5.3` under `zai-official`, with image understanding; `gemini-nano-banana-3` replaced `gemini-nano-banana-2.1` under `google-official`; and `qwen/qwen4-35b-a3b` replaced `qwen/qwen3.8-27b` under `openai-responses`.
- `llmsdk_docs/` added the `glm5_4/` snapshot, refreshed `minimax_m3/` (now M4, M3.1-Flash and M3), `gemini4/docs/pricing.md` and `gemini_interactions/docs/image-generation.md`, and added `gemini_interactions/docs/gemini-nano-banana-3.md` and OpenRouter's `google/gemini-nano-banana-3` records to `openrouter_media/`.
- The README, `site/src/docs/models.{en,zh}.md`, `configuration.{en,zh}.md` and the MMSP skills' model references listed the new models.
