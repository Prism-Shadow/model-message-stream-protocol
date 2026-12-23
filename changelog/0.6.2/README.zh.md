# 0.6.2

[English](README.md)

- [2026-12-23] TypeScript 包改为在首次创建某类型的客户端时才加载该厂商客户端及其 SDK，导入时不再加载全部客户端；Python 包原本就是如此。([详情](2026-12-23-load-clients-on-first-use.zh.md), [#410](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/410))
- [2026-12-18] 更正了按模态统计用量、工具调用计数和费用估算的示例。([详情](2026-12-18-usage-and-cost-examples.zh.md), [#406](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/406))
- [2026-12-16] Registry 新增 Penguin Go 上的 `deepseek-v4.1-flash-1017`，按中继标价 ¥2 / ¥8 / ¥0.04 的闲时半价存储，注册表扩充至 428 个条目；Go 行思考级别的测试对没有厂商行的 id 改与厂商客户端为其推导的级别比较。([详情](2026-12-16-registry-go-deepseek-1017.zh.md), [#402](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/402))
- [2026-12-15] 中文模型索引页上图像价格前的标签由「图」改为「图像」，与「视频」「音频」标签一样写全；英文页仍为 `img`。([详情](2026-12-15-site-image-price-tag.zh.md), [#400](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/400))
- [2026-12-15] Playground 服务端测试改为由服务器自身确认停止后已关闭（接收循环已结束、监听 socket 已关闭），不再向空出的端口发送请求，因为并行运行的其他测试可能占用该端口。([详情](2026-12-15-playground-stop-test.zh.md), [#399](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/399))
- [2026-12-15] Registry 中 Penguin Go 的 `gemini-4-argon` 改用中继自身目录的价格（$4 / $20 / $0.20），`gemini-3.8-flash-tts` 与 `deepseek-tts` 的缓存命中价改为 $0 / ¥0，`gemini-omni-1.2-flash` 按 Google 的分模态价格计（文本输出 $9、视频输出 $12）；OpenRouter 的 `z-ai/glm-5.2`、`moonshotai/kimi-k3` 与 `deepseek/deepseek-v4.1-flash` 改用实时 API 报价的 endpoint。([详情](2026-12-15-registry-price-audit.zh.md), [#401](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/401))
- [2026-12-15] 首页的「快速开始」按钮在文字后显示发布版本，构建站点时从 `src_ts/package.json` 读取；`src_py/pyproject.toml` 的版本与之不同时构建失败。([详情](2026-12-15-site-home-version.zh.md), [#397](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/397))
- [2026-12-15] 状态探测允许目标设置自己的 `thinking_level`（按 `thinking_info` 为其列出的级别校验）与 `max_tokens`；Bedrock 上的 Claude Haiku 5.5 以 `high` 与 4,096 token 询问并检查其思考文本，其他目标沿用全局的 `low` 与 1024。([详情](2026-12-15-status-haiku-thinking-level.zh.md), [#396](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/396))
