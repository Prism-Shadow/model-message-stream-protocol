# MMSP-RFC-0012 stopped pricing a chat model's search

- **Date:** 2026-12-14
- **Type:** process
- **Scope:** `design`
- **PR:** [#390](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/390)

[中文版](2026-12-14-rfc-0012-search-unpriced.zh.md)

## What changed

- [MMSP-RFC-0012](../../design/rfcs/MMSP-RFC-0012-thinking-priced-as-output.md) Usage and Prices by Modality, edited in place in both languages, with the owner's decision of 2026-12-14 added to its Introduction. §4 kept the per-call `response_tokens.tool` price for a row billed by the call, one that outputs `Web`, and forbade it on a chat or image row for the search its vendor bills on top of the tokens (Google's grounding, Anthropic's and Perplexity's web search); the client kept counting those calls (§3), and §5 priced them at 0. §6's per-call row, a drawback in §9 (the cost computed for a turn that searched is below the bill) and a rationale in §10 followed.
