# Unreleased

[中文版](README.zh.md)

- [2026-12-14] 59 chat and image rows (Gemini, Claude on Anthropic and Bedrock, the `ant-messages` gateway rows, Perplexity Sonar) dropped the per-call price of the search their vendor bills on top; their clients kept counting the calls in `response_tokens.tool`, priced at 0, and the web tool rows kept theirs. ([details](2026-12-14-drop-search-surcharge.md), [#389](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/389))
