# MiniMax-M4、GLM-5.4、Qwen4-35B-A3B 与 Gemini Nano Banana 3

- **Date:** 2026-12-09
- **Type:** feature
- **Scope:** `minimax_official`, `zai_official`, `google_official`, `registry`, `ci`
- **PR:** [#370](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/370)

[English](2026-12-09-minimax-m4-glm-5-4-qwen4-nano-banana-3.md)

## 变更内容

- `minimax-official` 按 MiniMax-M3.1-Flash 的约定支持 `MiniMax-M4`：`ThinkingLevel.NONE` → `"low"`，`LOW`..`MAX` 原样传递（`reasoning.effort: "none"` 返回 400 错误 2013）；`fast_mode` 与 `tool_choice: "none"` 抛出 `UnsupportedParameterError`，在 `"m3.1"` 之外再匹配 `"minimax-m4"`（M4 对 priority 请求回 `service_tier: null`，在 `tool_choice: "none"` 下仍会调用工具）。它的工具调用与 M3.1-Flash 一样从 `response.output_item.done` 读取；只由思考文本重建的 reasoning 条目在回放时被接受。
- `zai-official` 除 `glm-5.3-flash` 外也向 `glm-5.4` 发送图像条目，按小写后的 ID 匹配；GLM-5.4 沿用 GLM-5.3 的强制思考与 `("low", "high", "max")` 档位（`none`、`minimal`、`medium`、`xhigh` 与 `thinking.type: "disabled"` 返回错误 1210）。
- `google-official` 通过现有的 `"gemini-nano-banana"` 思考档位 `("minimal", "medium", "high")` 支持 `gemini-nano-banana-3`；`low` 与 `xhigh` 返回 400。
- 注册表新增 9 个条目，共 393 个：
  - MiniMax 上的 `MiniMax-M4`（`minimax-official`，输入 Text/Image，输出 Text，上下文 1,000,000，每 1M token 输入 $0.80 / 输出 $3.10 / 缓存 $0.05），OpenRouter 上的 `minimax/minimax-m4`（`openai-responses`，窗口与价格相同），TokenDance 上的 `minimax-m4`（`minimax-official`，`https://tokendance.space/gateway/v1`，上下文 1,000,000，¥5.00 / ¥20.00 / ¥0.30）。
  - Z.AI 上的 `glm-5.4`（`zai-official`，输入 Text/Image，输出 Text，上下文 1,000,000，$1.40 / $4.40 / $0.26），OpenRouter 上的 `z-ai/glm-5.4`（`zai-official`，上下文 1,048,576，$1.40 / $4.40 / $0.26），TokenDance 上的 `glm-5.4`（`zai-official`，上下文 1,000,000，¥8.00 / ¥28.00 / ¥2.00）。
  - OpenRouter 上的 `qwen/qwen4-35b-a3b`（`openai-responses`，输入 Text/Image，输出 Text，上下文 1,048,576，$0.024 / $0.144 / $0.0012）。
  - Gemini API 上的 `gemini-nano-banana-3`（`google-official`，输入 Text/Image/Video，输出 Image，上下文 131,072，输入 $1.50 / 输出 $30.00），OpenRouter 上的 `google/gemini-nano-banana-3`（`openai-image`，输入 Text，输出 Image，$1.50 / $30.00）。
- 注册表各分节标题重新统计了行数：官方 70、OpenRouter 145、TokenDance 69。
- `.github/ci/models.json` 换成最新一代：`minimax-official`、`ant-messages`、`openai-chat`、`openai-responses` 下的 `MiniMax-M3.1-Flash` 换为 `MiniMax-M4`；`zai-official` 下的 `glm-5.3-flash` 与 `openai-chat`、`openai-responses` 下的 `glm-5.3` 换为 `glm-5.4`，并测试图像理解；`zai-official` 下的 `z-ai/glm-5.3` 换为 `z-ai/glm-5.4`，并测试图像理解；`google-official` 下的 `gemini-nano-banana-2.1` 换为 `gemini-nano-banana-3`；`openai-responses` 下的 `qwen/qwen3.8-27b` 换为 `qwen/qwen4-35b-a3b`。
- `llmsdk_docs/` 新增 `glm5_4/` 快照，刷新 `minimax_m3/`（现含 M4、M3.1-Flash 与 M3）、`gemini4/docs/pricing.md` 与 `gemini_interactions/docs/image-generation.md`，新增 `gemini_interactions/docs/gemini-nano-banana-3.md`，并在 `openrouter_media/` 中加入 OpenRouter 的 `google/gemini-nano-banana-3` 记录。
- README、`site/src/docs/models.{en,zh}.md`、`configuration.{en,zh}.md` 与 MMSP 技能的模型参考列出了新模型。
