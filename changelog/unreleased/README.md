# Unreleased

[中文版](README.zh.md)

- [2026-12-14] MMSP-RFC-0012 §4 kept a per-call price for web tools alone: a chat or image row stores none for the search its vendor bills on top, whose calls its client still counts in `response_tokens.tool`. ([details](2026-12-14-rfc-0012-search-unpriced.md), [#390](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/390))
- [2026-12-14] The `mmsp` client read the numeric usage of an MMSP 0.5 server such as Penguin Go as text tokens, which had stopped the first status run on 0.6.0, and the status probe failed a target whose answer it could not read as that target's `down` instead of stopping the run. ([details](2026-12-14-status-probe-0-6-0.md), [#391](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/391))
- [2026-12-14] Until 1.0, an MMSP 0.6 client or server read the numeric usage buckets an MMSP 0.5 peer sends over the wire, in events, errors and histories, as text tokens. ([details](2026-12-14-backward-compatibility.md), [#391](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/391))
- [2026-12-14] MMSP-RFC-0012 §8 made the wire a second read-side exception until 1.0: a reader of 0.6 reads the numeric usage buckets a peer of 0.5 sends, in events, request messages and error objects, as text tokens; the other direction stays unconverted. ([details](2026-12-14-rfc-0012-wire-usage.md), [#392](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/392))
