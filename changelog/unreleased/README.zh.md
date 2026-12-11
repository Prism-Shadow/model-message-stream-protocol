# 未发布

[English](README.md)

- [2026-12-11] 新增 `dashscope-video` 客户端，通过 DashScope 的异步视频生成为每条消息生成一段视频（创建任务、读到任务结束、下载视频），按每秒 1,000 个 `response_tokens.video` 计量；注册表新增 TokenDance 的 `happywan`、`happywan-prime`、`wan3.0-video`、`wan3.0-video-prime`、`happyhorse-1.1-t2v` 与 `happyhorse-1.1-r2v`。([详情](2026-12-11-dashscope-video.zh.md), PR_LINK)
- [2026-11-28] `openai-image` 把消息中的图片作为参考图发送（OpenAI 走 `/images/edits`，OpenRouter 用 `input_references`，TokenDance 用 `image`），并把用量填为 `ModalityCounts`：图像 token 计入 `image` 键，推理计入 `thoughts_tokens.text`，端点按张计费时每张图计 1,000 个 `response_tokens.image`（OpenRouter 的 Seedream 每张参考图另计 1,000 个 `prompt_tokens.image`）；注册表新增 TokenDance 的 `qwen-image-2.1-turbo` 与 `qwen-image-2.1-pro`。([详情](2026-11-28-image-references.zh.md), [#369](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/369))
- [2026-12-09] `ModelPricing` 改为按模态分三组定价：`prompt_tokens`、`response_tokens` 与可选的 `cached_tokens`，每组是一个 `ModalityPrices`（`text`、`image`、`video`、`audio` 按每百万 token，`tool` 按次），不再有思考价格；导出 `price_of` / `priceOf` 与 `compute_cost` / `computeCost`，注册表每一行按厂商的模态价格重新表达，补全 14 个无价格的行，从 PenguinHarness 目录新增 16 行，模型索引恢复为显示文本价格的三个价格列。([详情](2026-12-09-modality-prices.zh.md), [#367](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/367))
- [2026-12-09] 在 1.0 之前，tracer 把 MMSP 0.5.x 保存的 trace 文件中的数字用量分桶读作文本 token。([详情](2026-12-09-backward-compatibility.zh.md), [#366](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/366))
- [2026-11-28] 每个 `UsageMetadata` 分桶改为 `ModalityCounts`（`text`、`image`、`video`、`audio` 的 token 数与计费的 `tool` 调用次数），由各客户端按厂商的模态细分填写，`sumModalityCounts` / `sum_modality_counts` 给出分桶的 token 数；不兼容变更，随 0.6.0 发布。([详情](2026-11-28-modality-usage.zh.md), [#366](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/366))
