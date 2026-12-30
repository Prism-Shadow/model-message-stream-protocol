# Home page: the release version in the Quickstart button

- **Date:** 2026-12-15
- **Type:** feature
- **Scope:** `site`
- **PR:** [#397](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/397)

[中文版](2026-12-15-site-home-version.zh.md)

## What changed

- The Quickstart button of the home page, at `/` and `/zh/`, showed the release version after its label (`Quickstart v0.6.1`) in small, muted, tabular figures, as penguin.ooo's Download button shows its own; the button still opened the quickstart.
- `site/src/shared/version.ts` read the version from `src_ts/package.json` as the site was built and stopped the build when the `[project]` version of `src_py/pyproject.toml` differed; `.github/workflows/pages.yml` built the site when either file changed.
- The two hero buttons narrowed their side padding from 20 px to 16 px, so they kept one row in the hero column of the 1024 px layout, and below 640 px they stacked at full width.
