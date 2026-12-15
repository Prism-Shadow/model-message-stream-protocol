# Model status probe

`status.yml` runs `probe.py` every day at 04:30 UTC and commits the results to the `status-data` branch, which the site reads from `https://raw.githubusercontent.com/Prism-Shadow/model-message-stream-protocol/status-data/<file>`. The site bakes the files into its pages at build (`pages.yml` checks the branch out as `MMSP_STATUS_DIR`) and `status.yml` rebuilds it after every run that published; the pages then refresh from the branch in the browser. GitHub fires scheduled runs from `main` only. The first run creates the branch.

## Targets

`targets.json` lists what is probed and how:

| Field | Meaning |
| --- | --- |
| `max_tokens`, `thinking_level`, `thinking_summary` | The `UniConfig` every request sends; `low` is the lowest level at which the thinking models still think. A target's own `thinking_level` or `max_tokens` replaces the run-wide one |
| `prompt` | The user message every request sends: a story of about 50 words, saved through one call of `tool` |
| `tool` | The one tool every request is offered (`UniConfig.tools`), with the JSON schema its arguments are checked against |
| `targets[].model`, `.client`, `.base_url` | The registry entry's `model`, `client` and `base_url`, copied exactly from `list_supported_models()` |
| `targets[].api_key_env` | The environment variable that holds the key |
| `targets[].thinking_level` | Optional. The thinking level this target is sent in place of the run-wide `thinking_level`, for this target only. It must be one of the `levels` mmsp's `thinking_info(model, client)` lists for the target, so a level that runs as another one (DeepSeek's `medium` runs as `high`) or a level for a model that lists none stops the run before any request, naming the target |
| `targets[].max_tokens` | Optional. The output budget, thinking included, this target is sent in place of the run-wide `max_tokens`, for this target only: for a model whose thinking at its own `thinking_level` outgrows the run-wide budget. A positive whole number, else the run stops before any request, naming the target; an answer cut at it is asked again with twice this budget |
| `targets[].thinking` | Optional. `"text"`: the answer must carry thinking text. `"tokens"`: the provider bills thinking without always returning its text, so `thoughts_tokens > 0` is enough. `false` or absent: not checked, shown as n/a |
| `targets[].tools` | Optional. `false` for a model without tool calling: it is sent no tool, and the tool check is not judged |

The registry records prices and modalities, not whether a model thinks or calls tools, so `thinking` and `tools` are declared here, from the vendor's docs and live behaviour. A target that declares nothing is not checked for thinking, so a new target never shows as degraded for want of a declaration. A model that does not think is left undeclared; one that may skip thinking by design at the run-wide level (Claude's adaptive thinking at a low effort) is left undeclared too, or is given a `thinking_level` of its own at which it thinks and declared there. `"tokens"` is for a provider that withholds thinking text, or a model whose light thinking may carry no text (GLM-5.3 at `low`). A channel whose model returns its thinking text elsewhere but which drops it on the way stays `"text"`, so the board shows the loss. The prompt asks the model to plan in its thinking first, so that a model that thinks lightly at `low` still thinks.

To add a target, copy the triple of a registry entry and name its key variable. A key the workflow does not pass yet needs a repository secret and a line in the `env:` of the Probe step in `status.yml`. A triple the registry lacks is still probed, with a warning, and its cost is `null`.

## What a run measures

- **TTFT**: from the request to the first non-empty text, thinking or tool-call argument delta.
- **TPS**: thoughts plus response tokens, over the time from the first such delta to the last.
- **Checks**: one request per target per run, judged three ways.
  - `completion`: the answer completed. It fails (`error`) on any error, the probe's own failure to read the answer included, or after 120 s, with one exception: an answer that is all thinking and stopped at `max_tokens` (`EmptyResponseError` with finish reason `length`) means the budget was too small for that answer, not that the channel failed, so it is asked once more with twice the `max_tokens`, and only that second answer decides it.
  - `thinking`: the answer carried non-empty thinking text, or for a `"tokens"` target reported `thoughts_tokens > 0`; else `no_thinking`.
  - `tool_args`: exactly one call of `tool` came back, and its arguments parse as JSON that fits the tool's schema (`type`, `enum`, `properties`, `required`, `additionalProperties: false`, `minLength`, `items`); else `no_tool_call`, `many_tool_calls` or `bad_arguments`.
  An answer that did not complete is judged on `completion` only.
- **Status**: `up` when the answer completed and passed every check judged, `degraded` when it completed but failed a check, `down` when it failed or the client could not be built, `nokey` when the key variable is empty (configuration, not an outage). Runs before 2026-12-10 asked three times: `up` when every answer completed, `degraded` when some did.
- **Cost**: the usage at the registry's USD list price, both answers of a retried request included, by mmsp's `compute_cost` (MMSP-RFC-0012): for each of `text`, `image`, `video` and `audio`, `cached_tokens × cached price + prompt_tokens × prompt price + (thoughts_tokens + response_tokens) × response price`, summed and divided by 1,000,000, plus `response_tokens.tool × the response set's per-call tool price`. A modality a price set does not list costs that set's `text` price, a cache hit without a cached price the prompt price, and a null bucket or an unpriced call 0. Promotions and peak-hour rates are not counted.
- **Errors**: `Class: message` on one line, at most 200 characters. Every `*_API_KEY` value in the environment, every `key=` URL parameter and every masked key tail a provider quotes (`****cdef`) is replaced by `***`.

## Data files

The key of every target is `<client>+<base_url>+<model>`, the registry triple joined by `+` (files written before 2026-10-23 joined it with `|`; the probe rewrites them on its next run and the site reads both).

```jsonc
// latest.json: the last result of every configured target
{"generated_at": "2026-10-19T04:35:12Z", "run_id": "123456", "samples": 1, // 3 before 2026-12-10
 "targets": {"<key>": {
   "model": "...", "client": "...", "base_url": "...",
   "status": "up",                       // "up" | "degraded" | "down" | "nokey"
   "ok": 1, "ttft_ms": 412, "tps": 87.3, // answers that completed; their medians, null when none did
   "usage": {"cached_tokens": {"text": 0, "image": 0, "video": 0, "audio": 0, "tool": 0},
             "prompt_tokens": {"text": 60, "...": 0}, "thoughts_tokens": {"text": 40, "...": 0},
             "response_tokens": {"text": 1230, "...": 0}}, // summed by bucket and modality; files written before 2026-12-09 hold one number a bucket
   "cost_usd": 0.00031,                  // null when the registry has no price for the key
   "error": null,                        // the last error when a sample failed
   "checks": {                           // null without a key; a check the target is not judged on is null
     "completion": {"pass": 1, "of": 1, "reason": null},           // of: the answers asked for (1)
     "thinking": {"pass": 0, "of": 1, "reason": "no_thinking"},    // of: the answers that completed
     "tool_args": {"pass": 1, "of": 1, "reason": null}},           // reason: the failure's, null when it passed
   "checked_at": "2026-10-19T04:35:02Z"}}}
// history.json: one entry per UTC day per target, the day's last run, the last 365 days; a day
// written before ok, samples and error were recorded lacks them, and one written before 2026-12-10
// lacks checks (its status then says only whether the samples answered)
{"days": 365, "targets": {"<key>": {"2026-10-19": {"status": "up", "ok": 1, "ttft_ms": 412, "tps": 87.3, "cost_usd": 0.00031, "error": null, "checks": {"...": "..."}, "samples": 1}}}}
// history/2026.json: every day of one UTC year per target, the same day entries, never pruned; each
// run also copies in every day history.json holds, so the archive is never missing one of them
{"year": "2026", "targets": {"<key>": {"2026-10-19": {"status": "up", "...": "..."}}}}
// monthly.json: every run of the month counted, manual ones included; a target without a price is left out
{"months": {"2026-10": {"runs": 19, "total_usd": 0.0093, "targets": {"<key>": 0.0046}}}}
// runs/2026-10-19.json: every run of the day, each the latest.json shape plus its samples
{"date": "2026-10-19", "runs": [{"generated_at": "...", "run_id": "...", "samples": 1, "targets": {"<key>": {
   "...": "...", "samples": [{"ttft_ms": 405, "tps": 88.1, "elapsed_ms": 14520, "usage": {}, "finish_reason": "tool_call", "error": null,
     "checks": {"completion": "pass", "thinking": "no_thinking", "tool_args": "pass"}}]}}}]}
// a sample's check is "pass", its failure reason, or null when not judged; a bad_arguments sample
// also has "tool_args_error", where the arguments broke the schema ("$.mood: not one of ...")
// a retried sample is its second answer, with the usage of both and "retried": "<the first answer's error>"
```

A run that probes some targets only keeps the other targets' `latest.json` entries. `monthly.json` recounts the current month from its run files on every run.

## Running it

From the site, **Run a check now** on `/status/` opens this workflow's Run workflow page; only people with write access to the repository can start a run, and the run uses the repository secrets. The page then reads the `status-data` head from the GitHub API once a minute, for up to 30 minutes, and once a new `run_id` lands redraws itself from the new commit's files, read through raw.githubusercontent.com or, where raw is unreachable, through the GitHub contents API. A run on a day that already has one appends to that day's `runs/` file, replaces that day's `history.json` and `history/YYYY.json` entries of each target it probes, and is counted in `monthly.json`. The `status` concurrency group makes it wait for a run in progress, such as the scheduled one, so two runs never push at once; the group holds one waiting run, and a newer one replaces it. A run that fails before the probe writes anything, such as one whose `targets` names no target, pushes no commit, and the page stops waiting after 30 minutes.

```sh
# from main; targets is optional, a comma-separated list of model ids or keys
gh workflow run status.yml --ref main -f targets=deepseek-flash
```

Locally, from the repository root (it calls the providers and spends real money):

```sh
uv venv && uv pip install ./src_py
.venv/bin/python -I .github/status/probe.py --out /tmp/status --only deepseek-flash
```
