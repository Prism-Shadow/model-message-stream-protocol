# Registry：Penguin Go 新增 DeepSeek V4.1 Flash 1017

- **Date:** 2026-12-16
- **Type:** feature
- **Scope:** `registry`, `tests`
- **PR:** [#402](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/402)

[English](2026-12-16-registry-go-deepseek-1017.md)

## 变更内容

- Registry 新增 Penguin Go 上的 `deepseek-v4.1-flash-1017`：经 `mmsp` 客户端调用，支持文本与图像输入，上下文窗口 1,000,000 token，注册表扩充至 428 个条目。id、上下文窗口与价格取自中继自身目录 `https://go.penguin.ooo/api/client/models`（2026-12-16 用密钥读取）。该行存储输入 ¥1、输出 ¥4、缓存读取 ¥0.02（每百万 token），即标价 ¥2 / ¥8 / ¥0.04 的闲时半价，与 `deepseek-flash` 相同。
- `src_py/tests/test_thinking_levels.py` 与 `src_ts/tests/thinking-levels.test.ts` 中「Penguin Go 行列出的思考级别与同一模型在厂商端点上的一致」测试：id 没有厂商行时，不再直接判为失败，而是与厂商自身客户端为该 id 推导的级别比较：`thinking_info(model, routed_client_type(model, None))` / `thinkingInfo(model, routedClientType(model, null))`。
