# 未发布

[English](README.md)

- [2026-12-14] `mmsp` 客户端把 Penguin Go 等 MMSP 0.5 服务器的数字用量读作文本 token（这些数字曾让 0.6.0 上的第一次状态运行中止），状态探测在无法读取某个目标的回答时把该目标记为 `down`，不再中止整次运行。([详情](2026-12-14-status-probe-0-6-0.zh.md), [#391](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/391))
- [2026-12-14] 在 1.0 之前，MMSP 0.6 的客户端与服务器把 MMSP 0.5 对端经由线路发来的数字用量分桶（事件、错误与历史中的）读作文本 token。([详情](2026-12-14-backward-compatibility.zh.md), [#391](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/391))
