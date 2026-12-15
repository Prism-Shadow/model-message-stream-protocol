# The status probe watched four TokenDance channels: DeepSeek's newest Flash, GLM-5.3 Flash, Qwen3.8 Flash and Hy4 Flash

- **Date:** 2026-12-14
- **Type:** process
- **Scope:** `.github`
- **PR:** [#393](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/393)

[中文版](2026-12-14-status-tokendance-targets.zh.md)

## What changed

- `.github/status/targets.json` probed TokenDance's `deepseek-flash-latest` (`deepseek-official`, `https://tokendance.space/gateway/v1`, `"thinking": "text"`), the gateway's alias for DeepSeek's newest Flash, in place of `deepseek-v4.1-flash` on `openai-responses` and `deepseek-v4.1-flash-1017` on `ant-messages`.
- TokenDance kept `glm-5.3-flash`, `qwen3.8-flash` and `hy4-flash`, so the probe ran 8 targets, 4 of them on TokenDance. The status board dropped the two removed channels with the first run that wrote `latest.json` without them.
