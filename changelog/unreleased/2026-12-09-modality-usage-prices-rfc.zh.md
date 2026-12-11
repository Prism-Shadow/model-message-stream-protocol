# MMSP-RFC-0012 规定按模态计量与计价

- **Date:** 2026-12-09
- **Type:** process
- **Scope:** `design`
- **PR:** [#365](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/365)
- **Breaking:** yes — `UsageMetadata` 的每个分桶改为 `ModalityCounts`，`ModelPricing` 的每个单价改为一套 `ModalityPrices`，随 MMSP 0.6.0 发布

[English](2026-12-09-modality-usage-prices-rfc.md)

## 变更内容

- [MMSP-RFC-0012](../../design/rfcs/MMSP-RFC-0012-thinking-priced-as-output.zh.md) 思考按输出计价在原文上修改（中英文），连同 `design/README.md` 的索引改题为按模态计量与计价，并在引言中写入相关案例与负责人 2026-12-09 的决定。`UsageMetadata` 的每个分桶（`cached_tokens`、`prompt_tokens`、`thoughts_tokens`、`response_tokens`）都是带五个整数键 `text`、`image`、`video`、`audio` 与 `tool` 的 `ModalityCounts`，只在未报告且不计费时为 `null`。只报告总数的分桶把总数计入 `text`，唯图像生成端点（`openai-image`）的输出总数计入 `image`；上游模态明细拆分的分桶把每种媒体模态计入其键，余数计入 `text`。`thoughts_tokens` 只含思考，回答的文本与媒体计入 `response_tokens`，`tool` 计计费调用次数，只计入 `response_tokens`。两个包都导出 `emptyModalityCounts`、`textCounts`、`sumModalityCounts` 与 `addModalityCounts`（`empty_modality_counts`、`text_counts`、`sum_modality_counts`、`add_modality_counts`）。
- `ModelPricing` 含 `currency` 与三套 `ModalityPrices`：必填的 `prompt_tokens` 与 `response_tokens`，以及可选的 `cached_tokens`，不设思考单价；token 模态回退到该套的 `text` 单价，缓存命中回退到其模态的输入单价，按次计价的 `tool` 不回退。行可输入与输出的每种模态都有价格，由注册表测试检查。同一个公式以 `computeCost` / `compute_cost` 导出，把各模态计数乘以每百万单价，再加上 `response_tokens.tool` 乘以每次单价。
- 按张、按秒、按字节与按字符计费仍计推算的 token，各自计入其所度量的模态的键：每张图像记 1,000 个 `response_tokens.image`，按张计费的参考图（OpenRouter 的 `bytedance-seed/seedream-5-5`）每张记 1,000 个 `prompt_tokens.image`，`openai-speech` 上的 Gemini TTS 记 ⌈秒数 × 25⌉ 个 `response_tokens.audio`，语音合成的 `prompt_tokens.text` 计 UTF-8 字节或计费字符，语音转写的 `prompt_tokens.audio` 计秒数，`dashscope-video` 的输出视频每秒记 1,000 个 `response_tokens.video`，按默认的 1080P 档位定价。DeepSeek Search 与 Fetch 每次计费请求记 1 个 `response_tokens.tool`，不再记 1,000 个提示 token。
- 模型索引列出缓存 / 输入 / 输出三列价格，各为该套价格的 `text` 单价；某套价格没有 `text` 单价时，显示第一个有定价的媒体模态的单价并加以标注。`/models.json` 带有每套价格及其模态键。
- [MMSP-RFC-0003](../../design/rfcs/MMSP-RFC-0003-message-requests.zh.md) 消息请求在原文上修改（中英文），并在引言中写入相关案例。§3.2 规定 `openai-image` 把消息中的图像项作为参考图随提示词发送（OpenAI 协议上经 `POST /images/edits`，经 `openrouter` 插件以 `input_references`、经 `tokendance` 插件以 `image` 发送），按模态拆分图像 token，经 `tokendance` 与 `openrouter` 插件按每张图像记 1,000 个 `response_tokens.image`，并为发给 `bytedance-seed/seedream-5-5` 的每张参考图记 1,000 个 `prompt_tokens.image`；规定 `openai-speech` 的 `gemini` 插件把 Gemini TTS 的音频 token 计入 `response_tokens.audio`，按次计费的网页工具把调用次数计入 `response_tokens.tool`，语音转写把秒数计入 `prompt_tokens.audio`。§4.2 逐个分桶合并用量，§5 写明四个分桶及其模态键，并要求计入每一项计费数量。

## 兼容性

- `UsageMetadata` 的使用方在原先读取计数处改读 `sumModalityCounts(bucket)` / `sum_modality_counts(bucket)`；`ModelPricing` 的使用方在原先读取单价处改读 `pricing.<价格套>.text`，计算费用时调用 `computeCost` / `compute_cost`。MMSP 0.6.0 的 API 不为 0.5 的标量形状提供兼容层；唯有 tracer 的文件查看器读取 0.5.x 及更早版本的 trace 文件，把每个数字读作文本，直至 1.0（`2026-12-09-backward-compatibility`，随 [#366](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/366) 提交）。
