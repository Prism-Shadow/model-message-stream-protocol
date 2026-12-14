> Source: https://cloud.google.com/model-garden/pricing (snapshot 2026-12-10; https://cloud.google.com/vertex-ai/generative-ai/pricing redirects here; the page shows no update date)
>
> Plain-text extraction of the HTML pricing page, limited to its opening notes and the Gemini 4 Hydrogen rows of the "Gemini 4" tables (Standard, Priority, Batch / Deferred) with their footnotes; wording and figures unchanged, the tables laid out as Markdown.

# Gemini platform model pricing (Gemini 4 Hydrogen)

This page covers pricing for first-party Google generative AI models in Model Garden. Prices are listed in US Dollars (USD). If you pay in a currency other than USD, the prices listed in your currency on Cloud Platform SKUs apply.

You're charged only for requests that return a 200 response code. Requests returning any other response codes, such as 4xx and 5xx codes, aren't charged for the input or output.

## Gemini 4

### Standard

| Model | Type | Region | Price (/1M tokens) | Price (/1M tokens) * Cache read | Price (/1M tokens) Cache write |
| --- | --- | --- | --- | --- | --- |
| Gemini 4 Hydrogen | Input (text, image, video, audio) | Global | $1.50 | $0.075 | $1.875 *** |
| | | Non-global | $1.65 | $0.0825 | $2.0625 *** |
| | Text output (response and reasoning) | Global | $7.50 | $7.50 | $7.50 |
| | | Non-global | $8.25 | $8.25 | $8.25 |

### Priority

| Model | Type | Region | Price (/1M tokens) | Price (/1M tokens) * Cache read | Price (/1M tokens) Cache write |
| --- | --- | --- | --- | --- | --- |
| Gemini 4 Hydrogen | Input (text, image, video, audio) | Global | $2.70 | $0.135 | $3.375 *** |
| | | Non-global | $2.97 | $0.1485 | $3.7125 *** |
| | Text output (response and reasoning) | Global | $13.50 | $13.50 | $13.50 |
| | | Non-global | $14.85 | $14.85 | $14.85 |

### Batch / Deferred

| Model | Type | Region | Price (/1M tokens) | Price (/1M tokens) * Cache read | Price (/1M tokens) Cache write |
| --- | --- | --- | --- | --- | --- |
| Gemini 4 Hydrogen | Input (text, image, video, audio) | Global | $0.75 | $0.0375 | $0.9375 *** |
| | | Non-global | $0.825 | $0.04125 | $1.03125 *** |
| | Text output (response and reasoning) | Global | $3.75 | $3.75 | $3.75 |
| | | Non-global | $4.125 | $4.125 | $4.125 |

On Gemini 4, the Deferred tier supports Global endpoints for Gemini 4 Carbon, Carbon Cyber Permissive, Argon, and Argon Cyber Permissive. Non-global endpoints and Gemini 4 Hydrogen do not support the Deferred tier. For billing rules, see Deferred tier.

\* Promotional pricing provided through 50% credits back on net spend on select models within a given period. Promotional pricing does not apply to Gemini 4 Argon Cyber Permissive, Gemini 4 Carbon Cyber Permissive and Gemini 4 Neon Cyber Permissive.

\*\* Gemini 4 can generate completions up to 1 million tokens in length. When a completion exceeds 32K tokens in length, users will be charged for retrievable token usage even if the request ultimately fails due to client or server timeouts. This will take effect on November 13 2026.

\*\*\* Pricing for cache write effective January 12, 2027
