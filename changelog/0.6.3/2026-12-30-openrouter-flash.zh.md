# OpenRouter 上的 Kimi K3.2 Flash 和 Hy4.1 Flash

- **Date:** 2026-12-30
- **Type:** feature
- **Scope:** `registry`, `openai_responses`, `design`, `tests`
- **PR:** [#408](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/408)

[English](2026-12-30-openrouter-flash.md)

## 变更内容

- 通过 `moonshot-official` 接入 `moonshotai/kimi-k3.2-flash`，通过 `openai-responses` 接入 `tencent/hy4.1-flash`。两者均支持文本和图片输入、文本输出，上下文窗口为 1,048,576 个 token。
- 按每百万 token 的输入、输出、缓存命中价登记美元原价。Kimi 分别为 0.30、1.20、0.006 美元，Hy4.1 Flash 分别为 0.07、0.281、0.003 美元，未计入腾讯的五折优惠。
- 在 `openai-responses` 上，`tencent/hy4.1-flash` 和 `hy4.1-flash` 保留 `none`，其他显式指定的思考等级均映射到 `high`。省略时沿用默认等级 `high`。
