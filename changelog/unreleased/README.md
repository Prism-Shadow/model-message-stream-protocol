# Unreleased

[中文版](README.zh.md)

- [2026-12-15] On the Chinese models page, the tag before an image price read 「图像」 in place of 「图」, the whole word like the 「视频」 and 「音频」 tags; the English page kept `img`. ([details](2026-12-15-site-image-price-tag.md), [#400](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/400))
- [2026-12-15] The playground server tests checked that a stop closed the server by asking the server itself, whose accept loop ended and listening socket closed, rather than by a request to the freed port, which a test running beside them could take. ([details](2026-12-15-playground-stop-test.md), [#399](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/399))
- [2026-12-15] The home page's Quickstart button showed the release version after its label, read from `src_ts/package.json` as the site was built; a build where `src_py/pyproject.toml` named another version stopped. ([details](2026-12-15-site-home-version.md), [#397](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/397))
- [2026-12-15] The status probe let a target set its own `thinking_level`, checked against the levels `thinking_info` lists for it, and its own `max_tokens`, and asked Claude Haiku 5.5 on Bedrock at `high` with 4,096 tokens and its thinking text checked; the other targets kept the run-wide `low` and 1024. ([details](2026-12-15-status-haiku-thinking-level.md), [#396](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/396))
