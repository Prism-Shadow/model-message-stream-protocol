# Chat and image rows stopped pricing the search their vendor bills on top

- **Date:** 2026-12-14
- **Type:** fix
- **Scope:** `registry`, `tests`, `site`, `skills`
- **PR:** [#389](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/389)

[中文版](2026-12-14-drop-search-surcharge.zh.md)

## What changed

- 59 registry rows dropped the per-call `response_tokens.tool` price of the search their vendor bills on top of the tokens ([MMSP-RFC-0012](../../design/rfcs/MMSP-RFC-0012-thinking-priced-as-output.md) §4): the Gemini 3+ text and image rows on `google-official` (14, $0.014 a grounding query) and on Penguin Go (8); every `anthropic-official` row on Anthropic and Amazon Bedrock (19, $0.01 a web search); every `ant-messages` row on TokenDance and OpenCode Go (15, Anthropic's web-search price, ¥0.07 or $0.01, stored where the gateway published none); and OpenRouter's `perplexity/sonar-pro`, `perplexity/sonar-reasoning-pro` and `perplexity/sonar` (3, $0.005 a request). Their token prices did not change.
- `google-official` kept counting grounding queries, and `anthropic-official` and `ant-messages` `server_tool_use.web_search_requests`, in `response_tokens.tool`; `computeCost` / `compute_cost` priced those calls at 0.
- The web tool rows kept their per-call price: `deepseek-search` and `deepseek-fetch` on DeepSeek, TokenDance and Penguin Go (¥0.005 a request), and `jina-search` and `jina-fetch` (0).
- On the Model Index, the output price of those rows stopped listing a per-call price in its hover text and in the integration kit. The usage docs, the skills' data-model references and the dev skill said that a chat or image model's search calls are counted but not priced.
