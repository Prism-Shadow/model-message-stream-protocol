# MiniMax-M4、GLM-5.4、Step 5、Qwen4-35B-A3B 与 Gemini Nano Banana 3

- **Date:** 2026-12-09
- **Type:** feature
- **Scope:** `minimax_official`, `zai_official`, `google_official`, `registry`, `ci`
- **PR:** [#370](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/370)

[English](2026-12-09-minimax-m4-glm-5-4-qwen4-nano-banana-3.md)

## 变更内容

- `minimax-official` 按 MiniMax-M3.1-Flash 的约定支持 `MiniMax-M4`：`ThinkingLevel.NONE` → `"low"`，`LOW`..`MAX` 原样传递（`reasoning.effort: "none"` 返回 400 错误 2013）；`fast_mode` 与 `tool_choice: "none"` 抛出 `UnsupportedParameterError`，在 `"m3.1"` 之外再匹配 `"minimax-m4"`（M4 对 priority 请求回 `service_tier: null`，在 `tool_choice: "none"` 下仍会调用工具）。它的工具调用与 M3.1-Flash 一样从 `response.output_item.done` 读取；只由思考文本重建的 reasoning 条目在回放时被接受。
- `zai-official` 除 `glm-5.3-flash` 外也向 `glm-5.4` 发送图像条目，按小写后的 ID 匹配；GLM-5.4 沿用 GLM-5.3 的强制思考与 `("low", "high", "max")` 档位（`none`、`minimal`、`medium`、`xhigh` 与 `thinking.type: "disabled"` 返回错误 1210）。
- `google-official` 通过现有的 `"gemini-nano-banana"` 思考档位 `("minimal", "medium", "high")` 支持 `gemini-nano-banana-3`；`low` 与 `xhigh` 返回 400。
- 注册表新增 13 个条目，共 397 个：
  - MiniMax 上的 `MiniMax-M4`（`minimax-official`，输入 Text/Image，输出 Text，上下文 1,000,000，每 1M token 输入 $0.80 / 输出 $3.10 / 缓存 $0.05），OpenRouter 上的 `minimax/minimax-m4`（`openai-responses`，窗口与价格相同），TokenDance 上的 `minimax-m4`（`minimax-official`，`https://tokendance.space/gateway/v1`，上下文 1,000,000，¥5.00 / ¥20.00 / ¥0.30）。
  - Z.AI 上的 `glm-5.4`（`zai-official`，输入 Text/Image，输出 Text，上下文 1,000,000，$1.40 / $4.40 / $0.26），OpenRouter 上的 `z-ai/glm-5.4`（`zai-official`，上下文 1,048,576，$1.40 / $4.40 / $0.26），TokenDance 上的 `glm-5.4`（`zai-official`，上下文 1,000,000，¥8.00 / ¥28.00 / ¥2.00）。
  - OpenRouter 上的 `qwen/qwen4-35b-a3b`（`openai-responses`，输入 Text/Image，输出 Text，上下文 1,048,576，$0.024 / $0.144 / $0.0012）。
  - DashScope 上的 `glm-5.4`（¥8.00 / ¥28.00 / ¥2.00）、`MiniMax/MiniMax-M4`（¥5.00 / ¥20.00 / ¥0.30）与 `stepfun/step-5`（¥7.00 / ¥20.00 / ¥0.70）（`openai-chat`，输入 Text/Image，输出 Text，上下文 1,000,000；千问用自己的 `enable_thinking` 字段开启思考，没有客户端发送它），以及 OpenRouter 上的 `stepfun/step-5`（`openai-responses`，输入 Text/Image，输出 Text，上下文 1,048,576，$1.00 / $2.70 / $0.10）。
  - Gemini API 上的 `gemini-nano-banana-3`（`google-official`，输入 Text/Image/Video，输出 Image，上下文 131,072，输入 $1.50 / 输出 $30.00），OpenRouter 上的 `google/gemini-nano-banana-3`（`openai-image`，输入 Text，输出 Image，$1.50 / $30.00）。
- 注册表各分节标题重新统计了行数：官方 70、OpenRouter 146、TokenDance 69、DashScope 11。
- 公开目录为模型定价了其他协议且实测可用的 TokenDance 条目不再使用不发送思考等级的 `openai-chat`：`deepseek-v4.1-flash` 与 `deepseek-v4-flash-0731` 改用 `https://tokendance.space/gateway/v1` 上的 `deepseek-official`；`deepseek-v4.1-flash-1017`、`hy3-preview`、`ling-3.1-flash`、`spark-x2.5-4b` 与 `spark-x2.5-1.7b` 改用 `https://tokendance.space/gateway` 上的 `ant-messages`，`hy3-preview` 按 Messages 的缓存命中价 ¥0.12 计。`step-3.7-flash` 同样改用 `ant-messages`，按目录当前的 Messages 价格 ¥1.35 / ¥8.10 / ¥0.135（2026-12-09 读取）计，因为 Responses 路径上带图像的工具结果始终无法完成。`deepseek-v4-pro`、`deepseek-v4-pro-0813` 与 `ling-3.0-flash` 保持不变，目录只为它们定价了 Chat Completions；`qwen3-vl-plus` 保持不变，因为 Messages 路径把 `max_tokens` 上限设为 32,768，低于 `ant-messages` 默认发送的 64,000；`dots-3-note-preview` 保持不变，因为 Messages 路径拒绝了所有请求。
- `.github/ci/models.json` 换成最新一代：`minimax-official`、`ant-messages`、`openai-chat`、`openai-responses` 下的 `MiniMax-M3.1-Flash` 换为 `MiniMax-M4`；`zai-official` 下的 `glm-5.3-flash` 与 `openai-chat`、`openai-responses` 下的 `glm-5.3` 换为 `glm-5.4`，并测试图像理解；`zai-official` 下的 `z-ai/glm-5.3` 换为 `z-ai/glm-5.4`，并测试图像理解；`google-official` 下的 `gemini-nano-banana-2.1` 换为 `gemini-nano-banana-3`；`openai-responses` 下的 `qwen/qwen3.8-27b` 换为 `qwen/qwen4-35b-a3b`。`openai-chat` 下的 TokenDance 用例由 `deepseek-v4.1-flash` 换为 `qwen3.5-flash`，`.github/status/targets.json` 改用 `deepseek-official` 探测 TokenDance 上的 `deepseek-v4.1-flash`。
- `llmsdk_docs/` 新增 `glm5_4/` 快照，刷新 `minimax_m3/`（现含 M4、M3.1-Flash 与 M3）、`gemini4/docs/pricing.md` 与 `gemini_interactions/docs/image-generation.md`，新增 `gemini_interactions/docs/gemini-nano-banana-3.md`，并在 `openrouter_media/` 中加入 OpenRouter 的 `google/gemini-nano-banana-3` 记录。
- `llmsdk_docs/minimax_m3/README.md` 与 `llmsdk_docs/gemini_interactions/README.md` 记录了实测与文档不一致之处：M4 接受 `reasoning.effort: "minimal"` 与 `temperature: 1.5`，其 reasoning 条目带 `encrypted_content`，思考文本经过 HTML 转义；Nano Banana 3 接受 `service_tier: "priority"` 并会返回函数调用，而模型卡把这两项列为不支持。MMSP 仍拒绝 0 到 1 以外的温度，思考文本原样透传。
- README、`site/src/docs/models.{en,zh}.md`、`configuration.{en,zh}.md` 与 MMSP 技能的模型参考列出了新模型。
