# artspec on the RFC pages

- **Date:** 2026-11-30
- **Type:** process
- **Scope:** `site`, `ci`
- **PR:** [#368](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/368)

[中文版](2026-11-30-artspec-rfc-pages.zh.md)

## What changed

- `site/` built its RFC pages with `artspec` and `@artspec/ui-astro` 0.2.2, both installed from their GitHub release tarballs and pinned by lockfile integrity. At build time `artspec/vite` read the pull requests labelled `request-for-comments` into `virtual:mmsp-rfc-prs`; `MMSP_RFCS_OFFLINE=1` skipped the read and `MMSP_RFCS_REFRESH=1` repeated it.
- An RFC page showed artspec's `RfcMeta` bar, labelled in English and Chinese, with the RFC's version, last update and latest pull request, below the RFC's own header list and only when artspec had one of them. `RfcChanges` rendered an RFC's `## Changes` section where one existed.
- `pages.yml` checked out the full history, passed the workflow's read-only `GH_TOKEN` to the site build, and cached artspec's pull-request data between builds.
