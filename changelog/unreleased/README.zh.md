# 未发布

[English](README.md)

- [2026-12-15] 首页的「快速开始」按钮在文字后显示发布版本，构建站点时从 `src_ts/package.json` 读取；`src_py/pyproject.toml` 的版本与之不同时构建失败。([详情](2026-12-15-site-home-version.zh.md), [#397](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/397))
- [2026-12-15] 状态探测允许目标设置自己的 `thinking_level`（按 `thinking_info` 为其列出的级别校验）与 `max_tokens`；Bedrock 上的 Claude Haiku 5.5 以 `high` 与 4,096 token 询问并检查其思考文本，其他目标沿用全局的 `low` 与 1024。([详情](2026-12-15-status-haiku-thinking-level.zh.md), [#396](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/396))
