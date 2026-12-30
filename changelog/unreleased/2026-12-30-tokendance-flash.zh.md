# TokenDance 新增 Kimi K3.2 Flash 和 Hy4.1 Flash，更新 GLM-5.4 价格

- **Date:** 2026-12-30
- **Type:** feature
- **Scope:** `registry`
- **PR:** [#408](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/408)

[English](2026-12-30-tokendance-flash.md)

## 变更内容

- `kimi-k3.2-flash` 和 `hy4.1-flash` 加入 Python 和 TypeScript 注册表，端点为 `https://tokendance.space/gateway/v1`。两条记录均支持文本和图片输入、文本输出，上下文窗口为 1,000,000 个 token。
- `glm-5.4` 的价格从 TokenDance 的参考价改为实际计费单价。

## 注册表信息

价格取自 2026-12-30 的 [TokenDance 目录](https://tokendance.space/portal/api/models/all)，单位为元人民币/百万 token。

| 模型 | 客户端 | 输入 | 缓存命中 | 输出 |
| --- | --- | ---: | ---: | ---: |
| `kimi-k3.2-flash` | `moonshot-official` | 2 | 0.04 | 8 |
| `hy4.1-flash` | `openai-responses` | 0.5 | 0.02 | 2 |
| `glm-5.4` | `zai-official` | 7.2 | 1.8 | 25.2 |
