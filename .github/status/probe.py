"""Probe the configured model channels and record their status, speed and cost.

Each target in targets.json is a registry triple (client, base_url, model) plus the environment
variable that holds its key. Every target answers the same prompt once per run, in a thinking turn
that ends in one call of the offered tool, and that one answer is judged by three checks: it
completed, it carried thinking (where the target declares it does), and its tool call's arguments
are JSON that fits the tool's schema. The run updates the files the site's status board reads;
README.md beside this script describes them.

Run from the repository root with mmsp installed:

    python -I .github/status/probe.py --out data
"""

import argparse
import asyncio
import json
import os
import re
import statistics
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from mmsp import (
    AutoLLMClient,
    EmptyResponseError,
    ThinkingLevel,
    add_modality_counts,
    compute_cost,
    empty_modality_counts,
    list_supported_models,
    sum_modality_counts,
    thinking_info,
)


HISTORY_DAYS = 365
SAMPLE_TIMEOUT_S = 120
# one answer per target per run; the files keep the count, which runs before 2026-12-10 set to 3
SAMPLES = 1
# the pause before an answer is asked again with a roomier max_tokens
RETRY_GAP_S = 2
# targets run side by side, at most this many at once
CONCURRENCY = 4
ERROR_CHARS = 200
USAGE_FIELDS = ("cached_tokens", "prompt_tokens", "thoughts_tokens", "response_tokens")
TARGET_FIELDS = ("model", "client", "base_url", "api_key_env")
# the checks of every sample, in the order the board shows them
CHECKS = ("completion", "thinking", "tool_args")
# what a target's "thinking" declares: thinking text is required, or (for a provider that bills
# thinking without always returning its text) reported thinking tokens are enough, or, by default,
# it is not checked
THINKING_EXPECTATIONS = ("text", "tokens", False)
DEFAULT_TARGETS = Path(__file__).resolve().with_name("targets.json")
# Google's SDK puts a Gemini API key in request URLs, and an error may quote the URL
KEY_PARAMETER = re.compile(r"(?i)(key=)[^&\s'\"]+")
# a provider rejecting a key quotes its last characters ("Your api key: ****cdef is invalid")
MASKED_KEY = re.compile(r"\*{3,}[\w-]*")
# a key quoted by its known prefix, whole or cut short: Penguin Go's `ep_`, OpenAI-style `sk-`
PREFIXED_KEY = re.compile(r"\b(ep_|sk-)[\w-]{8,}")


def target_key(entry: dict[str, Any]) -> str:
    """The key the status files and the site join on: the registry triple, joined by `+`."""
    return f"{entry['client']}+{entry['base_url']}+{entry['model']}"


def current_key(key: str) -> str:
    """A key as target_key writes it; a key written before 2026-10-23 joined the triple with `|`."""
    return key.replace("|", "+")


def with_current_keys(targets: dict[str, Any]) -> dict[str, Any]:
    """The targets of a status file read back, keyed as target_key writes them."""
    return {current_key(key): value for key, value in targets.items()}


def uni_config(settings: dict[str, Any]) -> dict[str, Any]:
    """The UniConfig every sample sends, so that a typo in targets.json fails the run, not each target.

    A target with its own `"thinking_level"` or `"max_tokens"` is sent that instead, and one that
    declares `"tools": false` is sent no tool (target_config).
    """
    config: dict[str, Any] = {}
    if "max_tokens" in settings:
        config["max_tokens"] = int(settings["max_tokens"])
    if "thinking_level" in settings:
        config["thinking_level"] = ThinkingLevel(settings["thinking_level"])
    if "thinking_summary" in settings:
        config["thinking_summary"] = bool(settings["thinking_summary"])
    if settings.get("tool"):
        config["tools"] = [settings["tool"]]
    return config


def own_thinking_level(target: dict[str, Any]) -> ThinkingLevel | None:
    """The thinking level a target sets for itself in place of the run-wide one; None when it sets none.

    The level must be one that mmsp's thinking_info lists for the target's model and client, so that the
    target runs at the level it names: a level that runs as another (DeepSeek's `medium` runs as `high`),
    and any level of a model that lists none, are refused.

    Raises:
        ValueError: The value is not a thinking level, or not one the model lists through its client.
    """
    if "thinking_level" not in target:
        return None
    value = target["thinking_level"]
    try:
        level = ThinkingLevel(value)
    except ValueError:
        names = ", ".join(each.value for each in ThinkingLevel)
        raise ValueError(f"thinking_level {value!r} is not a thinking level ({names})") from None
    info = thinking_info(target["model"], target["client"])
    if info is None:
        raise ValueError(f"thinking_level {value!r}: {target['client']} lists no thinking level for this model")
    if level not in info["levels"]:
        listed = ", ".join(each.value for each in info["levels"])
        runs_as = info["applies_as"].get(level)
        note = f"; it runs as {runs_as.value}" if runs_as is not None else ""
        raise ValueError(
            f"thinking_level {value!r} is not one of the levels {target['client']} lists for it ({listed}){note}"
        )
    return level


def own_max_tokens(target: dict[str, Any]) -> int | None:
    """The max_tokens a target sets for itself in place of the run-wide one; None when it sets none.

    A model asked at a higher thinking level of its own may think past the run-wide budget, so it can be
    given a larger one; the retry of an answer cut at max_tokens then doubles this budget.

    Raises:
        ValueError: The value is not a positive whole number.
    """
    if "max_tokens" not in target:
        return None
    value = target["max_tokens"]
    # a JSON true is not a number, though Python's bool is an int
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise ValueError(f"max_tokens {value!r} is not a positive whole number")
    return value


def target_config(config: dict[str, Any], target: dict[str, Any]) -> dict[str, Any]:
    """The config one target is sent.

    Its own thinking level and max_tokens replace the run-wide ones where it sets them, and the tool is
    left out where it declares no tool support.
    """
    sent = dict(config)
    if (level := own_thinking_level(target)) is not None:
        sent["thinking_level"] = level
    if (limit := own_max_tokens(target)) is not None:
        sent["max_tokens"] = limit
    if not target.get("tools", True):
        sent.pop("tools", None)
    return sent


def expectations(settings: dict[str, Any], target: dict[str, Any]) -> dict[str, Any]:
    """What the checks of one target's answer require.

    The registry records no thinking or tool capability, so targets.json declares them per target:
    `"thinking"` is "text" (the answer must carry non-empty thinking text), "tokens" (a provider that
    bills thinking without always returning its text passes on thoughts_tokens > 0) or false, the
    default (not checked: a model that does not think, or may skip thinking by design, never shows as
    degraded for it); `"thinking_level"` replaces the run-wide level for that target alone, so a model
    that thinks only at a higher level than the run's (Claude's adaptive thinking) can be asked at
    one, and must be a level mmsp's thinking_info lists for its model and client (own_thinking_level);
    `"tools": false` sends no tool and leaves the tool check out. A target sent no thinking level, its
    own or the run's, is not checked for thinking, and a run without a tool checks no tool.
    """
    level = target.get("thinking_level", settings.get("thinking_level"))
    thinking = target.get("thinking", False) if level else False
    tool = settings.get("tool") if target.get("tools", True) else None
    return {"thinking": thinking, "tool": tool}


def load_settings(path: Path, only: list[str]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Read targets.json and the targets this run probes.

    Args:
        path: The targets file.
        only: Target keys or model ids to probe; empty probes every target.

    Returns:
        The settings, with every configured target, and the targets to probe.
    """
    settings = json.loads(path.read_text(encoding="utf-8"))
    targets = settings["targets"]
    for target in targets:
        missing = [field for field in TARGET_FIELDS if not target.get(field)]
        if missing:
            raise SystemExit(f"{path}: target {target} lacks {', '.join(missing)}")
        if target.get("thinking", False) not in THINKING_EXPECTATIONS:
            raise SystemExit(f"{path}: target {target['model']} has thinking {target['thinking']!r}")
        try:
            own_thinking_level(target)
            own_max_tokens(target)
        except ValueError as exc:
            raise SystemExit(f"{path}: target {target_key(target)}: {exc}") from None
    keys = [target_key(target) for target in targets]
    if len(set(keys)) != len(keys):
        raise SystemExit(f"{path}: a target is listed twice")
    tool = settings.get("tool")
    if tool is not None and not (tool.get("name") and isinstance(tool.get("parameters"), dict)):
        raise SystemExit(f"{path}: tool needs a name and a parameters schema")
    if not settings.get("prompt"):
        raise SystemExit(f"{path}: prompt is empty")
    if not only:
        return settings, targets

    unknown = [name for name in only if not any(name in (target_key(t), t["model"]) for t in targets)]
    if unknown:
        raise SystemExit(f"--only names no target: {', '.join(unknown)}")
    return settings, [t for t in targets if target_key(t) in only or t["model"] in only]


def known_secrets() -> list[str]:
    """Every key in the environment, so that no error string written to the data branch quotes one."""
    secrets: set[str] = set()
    for name, value in os.environ.items():
        if not name.endswith("_API_KEY") or len(value) < 8:
            continue
        secrets.add(value)
        # a service-account key is JSON; its private key could be quoted on its own
        if value.lstrip().startswith("{"):
            try:
                info = json.loads(value)
            except ValueError:
                continue
            if isinstance(info, dict):
                secrets.update(info[field] for field in ("private_key", "private_key_id") if info.get(field))
    # longest first, so that a key containing another is replaced whole
    return sorted(secrets, key=len, reverse=True)


def describe_error(exc: Exception, secrets: list[str]) -> str:
    """The error as "Class: message" on one line, keys replaced, at most ERROR_CHARS long."""
    message = str(exc)
    if not message and isinstance(exc, TimeoutError):
        message = f"no complete response within {SAMPLE_TIMEOUT_S} s"
    for secret in secrets:
        message = message.replace(secret, "***")
    message = KEY_PARAMETER.sub(r"\1***", " ".join(message.split()))
    message = MASKED_KEY.sub("***", message)
    message = PREFIXED_KEY.sub(r"\1***", message)
    text = f"{type(exc).__name__}: {message}" if message else type(exc).__name__
    return text[:ERROR_CHARS]


def zero_usage() -> dict[str, dict[str, int]]:
    return {field: empty_modality_counts() for field in USAGE_FIELDS}


def add_usage(a: dict[str, Any], b: dict[str, Any]) -> dict[str, dict[str, int]]:
    """Two usages summed bucket by bucket and modality by modality."""
    return {field: add_modality_counts(a.get(field), b.get(field)) for field in USAGE_FIELDS}


def cost_usd(usage: dict[str, Any], pricing: dict[str, Any] | None) -> float | None:
    """The cost of the usage at the registry's USD list price, by mmsp's compute_cost."""
    if pricing is None:
        return None
    return round(compute_cost(usage, pricing), 8)


def utc_stamp(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def schema_error(value: Any, schema: dict[str, Any], path: str = "$") -> str | None:
    """Where the value breaks the schema, or None when it fits.

    The JSON Schema keywords a tool's parameters use: type, enum, properties, required,
    additionalProperties (false), minLength and items. Any other keyword is not checked.
    """
    kinds = {
        "object": dict,
        "array": list,
        "string": str,
        "boolean": bool,
        "integer": int,
        "number": (int, float),
        "null": type(None),
    }
    kind = schema.get("type")
    if kind is not None:
        # a JSON true is not a number, though Python's bool is an int
        if not isinstance(value, kinds[kind]) or (kind in ("integer", "number") and isinstance(value, bool)):
            return f"{path}: not {kind}"
    if "enum" in schema and value not in schema["enum"]:
        return f"{path}: not one of {', '.join(map(str, schema['enum']))}"
    if isinstance(value, str) and len(value) < schema.get("minLength", 0):
        return f"{path}: shorter than {schema['minLength']}"
    if isinstance(value, dict):
        properties = schema.get("properties", {})
        for name in schema.get("required", []):
            if name not in value:
                return f"{path}.{name}: missing"
        for name, item in value.items():
            if name in properties:
                if found := schema_error(item, properties[name], f"{path}.{name}"):
                    return found
            elif schema.get("additionalProperties") is False:
                return f"{path}.{name}: not allowed"
    if isinstance(value, list) and isinstance(schema.get("items"), dict):
        for index, item in enumerate(value):
            if found := schema_error(item, schema["items"], f"{path}[{index}]"):
                return found
    return None


def judge_thinking(expect: str | bool, thinking: str, usage: dict[str, Any] | None) -> str | None:
    """The thinking check of an answer that completed: "pass", "no_thinking", or None when not checked."""
    if not expect:
        return None
    if thinking.strip():
        return "pass"
    if expect == "tokens" and usage is not None and sum_modality_counts(usage["thoughts_tokens"]) > 0:
        return "pass"
    return "no_thinking"


def judge_tool_args(tool: dict[str, Any] | None, calls: list[dict[str, Any]]) -> tuple[str | None, str | None]:
    """The tool check of an answer that completed, and what was wrong with the arguments.

    It passes when exactly one call of the offered tool came back and its arguments parse as JSON that
    fits the tool's schema: "no_tool_call" when none did, "many_tool_calls" for more than one, and
    "bad_arguments" for arguments that do not parse or do not fit. None when the tool is not checked.
    """
    if tool is None:
        return None, None
    ours = [call for call in calls if call["name"] == tool["name"]]
    if not ours:
        return "no_tool_call", None
    if len(ours) > 1:
        return "many_tool_calls", None
    try:
        arguments = json.loads(ours[0]["arguments"] or "")
    except ValueError as exc:
        return "bad_arguments", f"not JSON: {exc}"[:ERROR_CHARS]
    if found := schema_error(arguments, tool["parameters"]):
        return "bad_arguments", found[:ERROR_CHARS]
    return "pass", None


async def probe_answer(
    client: AutoLLMClient,
    prompt: str,
    config: dict[str, Any],
    expect: dict[str, Any],
    secrets: list[str],
) -> tuple[dict[str, Any], Exception | None]:
    """Stream one answer, measure it and judge its checks; the error is returned too, for probe_sample.

    TTFT runs from the request to the first non-empty text, thinking or tool-call argument delta; TPS
    is the output tokens (thoughts and response) over the time from that delta to the last one.
    """
    sample: dict[str, Any] = {
        "ttft_ms": None,
        "tps": None,
        "elapsed_ms": None,
        "usage": None,
        "finish_reason": None,
        "error": None,
        "checks": dict.fromkeys(CHECKS),
    }
    messages = [{"role": "user", "content_items": [{"type": "text.done", "text": prompt}]}]
    usage = None
    first = last = None
    thinking: list[str] = []
    calls: list[dict[str, Any]] = []
    failure: Exception | None = None
    start = time.perf_counter()
    try:
        async with asyncio.timeout(SAMPLE_TIMEOUT_S):
            async for event in client.streaming_response(messages=messages, config=dict(config)):
                if event["event_type"] == "stop":
                    usage = event["usage_metadata"]
                    sample["finish_reason"] = event["finish_reason"]
                    continue
                for item in event["content_items"]:
                    kind = item["type"]
                    if kind == "thinking.delta" and item.get("thinking"):
                        thinking.append(item["thinking"])
                    elif kind == "tool_call.done":
                        calls.append(item)
                    if kind in ("text.delta", "thinking.delta", "tool_call.delta") and (
                        item.get("text") or item.get("thinking") or item.get("arguments")
                    ):
                        last = time.perf_counter()
                        if first is None:
                            first = last
    except Exception as exc:
        failure = exc
        # a thinking-only answer is rejected, but its tokens were still billed
        if isinstance(exc, EmptyResponseError):
            usage = exc.usage_metadata
            sample["finish_reason"] = exc.finish_reason
        sample["error"] = describe_error(exc, secrets)
    sample["elapsed_ms"] = round((time.perf_counter() - start) * 1000)
    if first is not None:
        sample["ttft_ms"] = round((first - start) * 1000)
    if usage is not None:
        sample["usage"] = add_usage(zero_usage(), usage)
        tokens = sum_modality_counts(sample["usage"]["thoughts_tokens"]) + sum_modality_counts(
            sample["usage"]["response_tokens"]
        )
        if first is not None and last > first and tokens:
            sample["tps"] = round(tokens / (last - first), 1)
    # an answer that did not complete fails the completion check only: its thinking and its tool
    # call are not judged
    if failure is not None:
        sample["checks"]["completion"] = "error"
        return sample, failure
    sample["checks"]["completion"] = "pass"
    sample["checks"]["thinking"] = judge_thinking(expect["thinking"], "".join(thinking), sample["usage"])
    sample["checks"]["tool_args"], note = judge_tool_args(expect["tool"], calls)
    if note is not None:
        sample["tool_args_error"] = note
    return sample, failure


async def probe_sample(
    client: AutoLLMClient,
    prompt: str,
    config: dict[str, Any],
    expect: dict[str, Any],
    secrets: list[str],
) -> dict[str, Any]:
    """One sample: an answer, asked once more when the thinking took every token it was allowed.

    A thinking-only answer cut at max_tokens says the probe's budget was too small for that answer,
    not that the channel failed, so the sample is asked again with twice the max_tokens and is the
    second answer, measured and judged on its own. Both answers' tokens were billed, so its usage is
    their sum, and `retried` keeps the first answer's error.
    """
    sample, failure = await probe_answer(client, prompt, config, expect, secrets)
    if not (isinstance(failure, EmptyResponseError) and failure.finish_reason == "length"):
        return sample
    roomier = dict(config)
    if "max_tokens" in roomier:
        roomier["max_tokens"] = 2 * roomier["max_tokens"]
    await asyncio.sleep(RETRY_GAP_S)
    retry, _ = await probe_answer(client, prompt, roomier, expect, secrets)
    if sample["usage"] is not None:
        spent = retry["usage"] or zero_usage()
        retry["usage"] = add_usage(sample["usage"], spent)
    retry["retried"] = sample["error"]
    return retry


def summarize_checks(samples: list[dict[str, Any]], attempted: int, expect: dict[str, Any]) -> dict[str, Any]:
    """Each check over a target's samples: how many passed of how many were judged, and why one failed.

    The completion check judges every sample asked for, so a client that could not be built fails
    them all; the thinking and tool checks judge the samples that completed, and are None where the
    target is not checked for them. `reason` is the last failure's, or None when every judged sample
    passed.
    """
    applies = {"completion": True, "thinking": bool(expect["thinking"]), "tool_args": expect["tool"] is not None}
    summary: dict[str, Any] = {}
    for check in CHECKS:
        if not applies[check]:
            summary[check] = None
            continue
        results = [sample["checks"][check] for sample in samples if sample["checks"][check] is not None]
        failures = [result for result in results if result != "pass"]
        judged = len(results)
        if check == "completion":
            failures = ["error"] * (attempted - len(samples)) + failures
            judged = attempted
        summary[check] = {"pass": results.count("pass"), "of": judged, "reason": failures[-1] if failures else None}
    return summary


def target_status(checks: dict[str, Any]) -> str:
    """Up when every check passed on every sample, down when no sample completed, degraded otherwise."""
    if checks["completion"]["pass"] == 0:
        return "down"
    judged = [summary for summary in checks.values() if summary is not None]
    return "up" if all(summary["pass"] == summary["of"] for summary in judged) else "degraded"


async def probe_target(
    target: dict[str, Any],
    settings: dict[str, Any],
    config: dict[str, Any],
    pricing: dict[str, Any] | None,
    secrets: list[str],
    semaphore: asyncio.Semaphore,
) -> dict[str, Any]:
    """Sample one target and summarize it in the latest.json entry shape, plus its samples.

    A client that cannot be built, or an answer the probe fails to measure or judge, fails this
    target's completion with the error; the run and the other targets go on.
    """
    entry: dict[str, Any] = {
        "model": target["model"],
        "client": target["client"],
        "base_url": target["base_url"],
        "status": "nokey",
        "ok": 0,
        "ttft_ms": None,
        "tps": None,
        "usage": zero_usage(),
        "cost_usd": cost_usd(zero_usage(), pricing),
        "error": None,
        "checks": None,
        "checked_at": None,
        "samples": [],
    }
    api_key = os.environ.get(target["api_key_env"], "").strip()
    if not api_key:
        entry["checked_at"] = utc_stamp(datetime.now(timezone.utc))
        return entry

    expect = expectations(settings, target)
    sent = target_config(config, target)
    async with semaphore:
        errors: list[str] = []
        try:
            client = AutoLLMClient(
                model=target["model"],
                api_key=api_key,
                base_url=target["base_url"],
                client_type=target["client"],
            )
        except Exception as exc:
            errors.append(describe_error(exc, secrets))
        else:
            try:
                entry["samples"].append(await probe_sample(client, settings["prompt"], sent, expect, secrets))
            except Exception as exc:
                # probe_answer records a failed request; this is the probe failing to measure or judge an answer
                errors.append(describe_error(exc, secrets))

    for sample in entry["samples"]:
        if sample["usage"] is not None:
            entry["usage"] = add_usage(entry["usage"], sample["usage"])
        if sample["error"] is not None:
            errors.append(sample["error"])
    succeeded = [sample for sample in entry["samples"] if sample["error"] is None]
    ttfts = [sample["ttft_ms"] for sample in succeeded if sample["ttft_ms"] is not None]
    rates = [sample["tps"] for sample in succeeded if sample["tps"] is not None]
    entry["ok"] = len(succeeded)
    entry["checks"] = summarize_checks(entry["samples"], SAMPLES, expect)
    entry["status"] = target_status(entry["checks"])
    entry["ttft_ms"] = round(statistics.median(ttfts)) if ttfts else None
    entry["tps"] = round(statistics.median(rates), 1) if rates else None
    entry["cost_usd"] = cost_usd(entry["usage"], pricing)
    entry["error"] = errors[-1] if errors else None
    entry["checked_at"] = utc_stamp(datetime.now(timezone.utc))
    return entry


async def probe_all(
    targets: list[dict[str, Any]], settings: dict[str, Any], config: dict[str, Any], prices: dict[str, Any]
) -> dict[str, dict[str, Any]]:
    secrets = known_secrets()
    semaphore = asyncio.Semaphore(CONCURRENCY)
    entries = await asyncio.gather(
        *(
            probe_target(target, settings, config, prices.get(target_key(target)), secrets, semaphore)
            for target in targets
        )
    )
    return {target_key(entry): entry for entry in entries}


def read_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(f".{path.name}.partial")
    partial.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    partial.replace(path)


def write_run(out: Path, run: dict[str, Any], date: str) -> None:
    """Append the run to its day's file, which keeps every run of the day for the monthly cost."""
    path = out / "runs" / f"{date}.json"
    day = read_json(path, {"date": date, "runs": []})
    day["runs"].append(run)
    write_json(path, day)


def write_latest(out: Path, run: dict[str, Any], configured: list[str]) -> None:
    """Rewrite latest.json; a target this run skipped keeps its previous entry while it is configured."""
    previous = with_current_keys(read_json(out / "latest.json", {}).get("targets", {}))
    targets = {}
    for key in configured:
        if key in run["targets"]:
            targets[key] = {name: value for name, value in run["targets"][key].items() if name != "samples"}
        elif key in previous:
            targets[key] = previous[key]
    latest = {"generated_at": run["generated_at"], "run_id": run["run_id"], "samples": run["samples"]}
    write_json(out / "latest.json", {**latest, "targets": targets})


def day_entry(entry: dict[str, Any], run: dict[str, Any]) -> dict[str, Any]:
    """A target's result as one day of history.json and of the yearly archive."""
    fields = ("status", "ok", "ttft_ms", "tps", "cost_usd", "error", "checks")
    return {field: entry[field] for field in fields} | {"samples": run["samples"]}


def write_history(out: Path, run: dict[str, Any], today: datetime) -> None:
    """Upsert today's entry per probed target (the day's last run wins) and drop days past the window."""
    history = read_json(out / "history.json", {"days": HISTORY_DAYS, "targets": {}})
    history["targets"] = with_current_keys(history["targets"])
    date = today.strftime("%Y-%m-%d")
    for key, entry in run["targets"].items():
        history["targets"].setdefault(key, {})[date] = day_entry(entry, run)
    oldest = (today - timedelta(days=HISTORY_DAYS - 1)).strftime("%Y-%m-%d")
    kept = {}
    for key, days in history["targets"].items():
        recent = {day: days[day] for day in sorted(days) if day >= oldest}
        if recent:
            kept[key] = recent
    write_json(out / "history.json", {"days": HISTORY_DAYS, "targets": kept})


def write_archive(out: Path, run: dict[str, Any], today: datetime) -> None:
    """Keep every day for good in history/YYYY.json, one file per UTC year.

    Today's entries of the run go in, and so does every day history.json holds, so the first run
    backfills the archive and a day the rolling file knew is never missing from it. Writing the same
    days again leaves the files as they are.
    """
    rolling = with_current_keys(read_json(out / "history.json", {"targets": {}})["targets"])
    date = today.strftime("%Y-%m-%d")
    for key, entry in run["targets"].items():
        rolling.setdefault(key, {})[date] = day_entry(entry, run)
    years: dict[str, dict[str, dict[str, Any]]] = {}
    for key, days in rolling.items():
        for day, value in days.items():
            years.setdefault(day[:4], {}).setdefault(key, {})[day] = value
    for year, targets in sorted(years.items()):
        path = out / "history" / f"{year}.json"
        archive = with_current_keys(read_json(path, {"targets": {}})["targets"])
        for key, days in targets.items():
            archive[key] = dict(sorted((archive.get(key, {}) | days).items()))
        write_json(path, {"year": year, "targets": archive})


def write_monthly(out: Path, month: str) -> dict[str, Any]:
    """Recount this month's probe cost from its run files; earlier months keep their sums.

    A target the registry has no price for is left out, as its cost is unknown rather than zero.
    """
    runs = 0
    targets: dict[str, float] = {}
    for path in sorted((out / "runs").glob(f"{month}-*.json")):
        # the run files are a log and keep the keys they were written with
        for run in read_json(path, {"runs": []})["runs"]:
            runs += 1
            for key, entry in with_current_keys(run["targets"]).items():
                if entry["cost_usd"] is not None:
                    targets[key] = round(targets.get(key, 0.0) + entry["cost_usd"], 8)
    summary = {"runs": runs, "total_usd": round(sum(targets.values(), 0.0), 8), "targets": targets}
    monthly = read_json(out / "monthly.json", {"months": {}})
    for earlier in monthly["months"].values():
        earlier["targets"] = with_current_keys(earlier["targets"])
    monthly["months"][month] = summary
    write_json(out / "monthly.json", {"months": dict(sorted(monthly["months"].items()))})
    return summary


def summary_table(run: dict[str, Any], month: str, monthly: dict[str, Any]) -> str:
    def cell(value: Any, suffix: str = "") -> str:
        return "" if value is None else f"{value}{suffix}"

    def checks(entry: dict[str, Any]) -> str:
        """Each check as `name pass/of`, with the reason of a failure: `thinking 0/3 no_thinking`."""
        parts = []
        for check, summary in (entry.get("checks") or {}).items():
            if summary is None:
                parts.append(f"{check} n/a")
                continue
            reason = f" {summary['reason']}" if summary["reason"] else ""
            parts.append(f"{check} {summary['pass']}/{summary['of']}{reason}")
        return ", ".join(parts)

    lines = [
        f"### Model status, run {run['run_id']}",
        "",
        "| Target | Status | Checks | TTFT | TPS | Cost (USD) | Error |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for key, entry in run["targets"].items():
        error = cell(entry["error"]).replace("|", "\\|")
        lines.append(
            f"| `{key}` | {entry['status']} | {checks(entry)} | {cell(entry['ttft_ms'], ' ms')} "
            f"| {cell(entry['tps'])} | {cell(entry['cost_usd'])} | {error} |"
        )
    lines += ["", f"{month}: {monthly['runs']} runs, {monthly['total_usd']} USD", ""]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Probe the configured model channels.")
    parser.add_argument("--targets", type=Path, default=DEFAULT_TARGETS, help="the targets file")
    parser.add_argument("--out", type=Path, default=Path("data"), help="the status data directory")
    parser.add_argument("--run-id", default=os.getenv("GITHUB_RUN_ID", "local"), help="recorded with the run")
    parser.add_argument("--only", default="", help="comma-separated target keys or model ids; empty probes all")
    args = parser.parse_args()

    only = [name.strip() for name in args.only.split(",") if name.strip()]
    settings, targets = load_settings(args.targets, only)
    config = uni_config(settings)
    prices = {target_key(entry): entry.get("pricing") for entry in list_supported_models("USD")}
    for target in targets:
        if prices.get(target_key(target)) is None:
            print(f"warning: the registry has no price for {target_key(target)}; its cost is null", file=sys.stderr)

    entries = asyncio.run(probe_all(targets, settings, config, prices))
    now = datetime.now(timezone.utc)
    date, month = now.strftime("%Y-%m-%d"), now.strftime("%Y-%m")
    run = {
        "generated_at": utc_stamp(now),
        "run_id": str(args.run_id),
        "samples": SAMPLES,
        "targets": entries,
    }
    write_run(args.out, run, date)
    write_history(args.out, run, now)
    write_archive(args.out, run, now)
    monthly = write_monthly(args.out, month)
    write_latest(args.out, run, [target_key(target) for target in settings["targets"]])

    table = summary_table(run, month, monthly)
    print(table)
    if summary := os.getenv("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as stream:
            stream.write(table + "\n")


if __name__ == "__main__":
    main()
