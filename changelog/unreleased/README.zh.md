# 未发布

[English](README.md)

- [2026-12-15] 模型索引页上图像价格前的标签由「图」与 `img` 改为「图像」与 `image`，与视频、音频标签一样写全。([详情](2026-12-15-site-image-price-tag.zh.md), [#400](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/400))
- [2026-12-15] Playground 服务端测试改为由服务器自身确认停止后已关闭（接收循环已结束、监听 socket 已关闭），不再向空出的端口发送请求，因为并行运行的其他测试可能占用该端口。([详情](2026-12-15-playground-stop-test.zh.md), [#399](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/399))
- [2026-12-15] 首页的「快速开始」按钮在文字后显示发布版本，构建站点时从 `src_ts/package.json` 读取；`src_py/pyproject.toml` 的版本与之不同时构建失败。([详情](2026-12-15-site-home-version.zh.md), [#397](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/397))
- [2026-12-15] 状态探测允许目标设置自己的 `thinking_level`（按 `thinking_info` 为其列出的级别校验）与 `max_tokens`；Bedrock 上的 Claude Haiku 5.5 以 `high` 与 4,096 token 询问并检查其思考文本，其他目标沿用全局的 `low` 与 1024。([详情](2026-12-15-status-haiku-thinking-level.zh.md), [#396](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/396))
