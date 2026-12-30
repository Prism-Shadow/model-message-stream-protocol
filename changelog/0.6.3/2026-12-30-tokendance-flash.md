# Kimi K3.2 Flash, Hy4.1 Flash and GLM-5.4 pricing on TokenDance

- **Date:** 2026-12-30
- **Type:** feature
- **Scope:** `registry`
- **PR:** [#408](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/408)

[中文版](2026-12-30-tokendance-flash.zh.md)

## What changed

- `kimi-k3.2-flash` and `hy4.1-flash` joined the Python and TypeScript registries at `https://tokendance.space/gateway/v1`. Both entries accepted text and images, returned text and listed a 1,000,000-token context window.
- `glm-5.4` changed from TokenDance's reference prices to the rates it billed.

## Registry metadata

Prices from the [TokenDance catalog](https://tokendance.space/portal/api/models/all) on 2026-12-30, in CNY per million tokens.

| Model | Client | Input | Cache hit | Output |
| --- | --- | ---: | ---: | ---: |
| `kimi-k3.2-flash` | `moonshot-official` | 2 | 0.04 | 8 |
| `hy4.1-flash` | `openai-responses` | 0.5 | 0.02 | 2 |
| `glm-5.4` | `zai-official` | 7.2 | 1.8 | 25.2 |
