# Model Index: marked multi-price sets, a readable thinking cell, and one site tooltip

- **Date:** 2026-12-14
- **Type:** feature
- **Scope:** `site`
- **PR:** [#387](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/387)

[中文版](2026-12-14-site-catalog-polish.zh.md)

## What changed

- **Prices:** a price set with more than one modality price marked the figure the Model Index shows with a small asterisk, hung in the cell's padding so the column stayed aligned; hovering, focusing or tapping the figure listed every price of the set, in the currency the switch showed. A set with one price, a tagged one included, carried no tooltip.
- **Thinking:** the six-rung ladder gave way to a power mark where `none` is listed (only then does the model turn thinking off), a pip for each of `low`, `medium`, `high`, `xhigh` and `max`, filled where the model lists the level and a dot where it does not. The default, pip or mark, took the new `--accent` token (`brand-600`, `brand-400` in the dark theme), which the column header's legend named, and the cell wrote no level's name; the header's "default" unit gave way to that legend. The cell's accessible text and its tooltip named the levels and the default, and the tooltip added what each level not listed runs as.
- **Tooltips:** every `title` hover hint of the site (the catalog, its kit dialog, the status page, the top bar, the search, the home page) moved to one `Tooltip.astro`, rendered once by `Base.astro` and driven by `data-tip` / `data-tip-overflow` attributes: styled with the site's tokens in both themes, opened on hover and keyboard focus, closed on Esc, blur, a press and a scroll, flipped and shifted inside the window, moved into an open dialog, and linked by `aria-describedby` while open. A model id or base URL got one only when cut short, and a hint that repeated visible text was dropped.
- **Model Status:** each channel's strip of days ended on the day of the newest run, by the UTC date the probe keys its days with, rather than on yesterday, probed or not, until a run reached today. A day no run had reached yet, today before its run or a day whose run failed, drew no square, and the window moved back a day to keep its length; a day skipped between two runs still showed as a grey gap once a later run landed. The visitor's clock no longer chose the last day, so a page built one day and opened the next grew no grey square.
- From 1280 px the modalities column widened to its icons and the thinking column narrowed to its header (in Chinese, to its pips), so a row's output icons kept their distance from its thinking cell; on a phone a row with thinking kept a gap after its output price.
