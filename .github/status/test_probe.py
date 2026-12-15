"""The probe's checks, judged on fake streams: no provider is called.

Run from src_py with mmsp installed: `uv run python -m unittest discover -s ../.github/status -p 'test_*.py'`.
"""

import asyncio
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from mmsp import EmptyResponseError, ThinkingLevel, text_counts


sys.path.insert(0, str(Path(__file__).resolve().parent))

import probe  # noqa: E402


SETTINGS = json.loads(Path(probe.DEFAULT_TARGETS).read_text(encoding="utf-8"))
TOOL = SETTINGS["tool"]
STORY = "The keeper climbed the stair at dusk. " * 20
GOOD_ARGUMENTS = json.dumps({"title": "The Bottle", "story": STORY, "mood": "hopeful"})
USAGE = {
    "cached_tokens": text_counts(0),
    "prompt_tokens": text_counts(200),
    "thoughts_tokens": text_counts(40),
    "response_tokens": text_counts(500),
}


def thinking(text: str) -> dict[str, Any]:
    return {"event_type": "delta", "content_items": [{"type": "thinking.delta", "thinking": text}]}


def call(arguments: str, name: str = "save_story") -> list[dict[str, Any]]:
    """A tool call as the stream carries it: its argument deltas, then the item closed."""
    return [
        {
            "event_type": "delta",
            "content_items": [{"type": "tool_call.delta", "name": name, "arguments": arguments, "tool_call_id": "c1"}],
        },
        {
            "event_type": "delta",
            "content_items": [{"type": "tool_call.done", "name": name, "arguments": arguments, "tool_call_id": "c1"}],
        },
    ]


def stop(usage: dict[str, Any] = USAGE, finish_reason: str = "tool_call") -> dict[str, Any]:
    return {"event_type": "stop", "content_items": [], "usage_metadata": usage, "finish_reason": finish_reason}


class FakeClient:
    """Streams the events of one answer per call, in turn; an exception in the list is raised."""

    def __init__(self, *answers: list[Any]):
        self.answers = list(answers)
        self.configs: list[dict[str, Any]] = []

    async def streaming_response(self, messages: list[Any], config: dict[str, Any]):
        self.configs.append(config)
        for event in self.answers.pop(0):
            if isinstance(event, Exception):
                raise event
            yield event


def answer(client: FakeClient, expect: dict[str, Any] | None = None) -> dict[str, Any]:
    expect = expect or {"thinking": "text", "tool": TOOL}
    with mock.patch.object(probe, "RETRY_GAP_S", 0):
        return asyncio.run(probe.probe_sample(client, "prompt", {"max_tokens": 100}, expect, []))


class ThinkingCheckTest(unittest.TestCase):
    def test_an_answer_with_thinking_text_passes(self):
        sample = answer(FakeClient([thinking("Plan the story."), *call(GOOD_ARGUMENTS), stop()]))
        self.assertEqual(sample["checks"], {"completion": "pass", "thinking": "pass", "tool_args": "pass"})

    def test_an_answer_without_thinking_fails_with_no_thinking(self):
        sample = answer(FakeClient([*call(GOOD_ARGUMENTS), stop()]))
        self.assertEqual(sample["checks"]["thinking"], "no_thinking")

    def test_whitespace_is_not_thinking(self):
        sample = answer(FakeClient([thinking("  \n"), *call(GOOD_ARGUMENTS), stop()]))
        self.assertEqual(sample["checks"]["thinking"], "no_thinking")

    def test_thinking_tokens_alone_do_not_pass_a_target_that_must_show_its_thinking(self):
        sample = answer(FakeClient([*call(GOOD_ARGUMENTS), stop()]), {"thinking": "text", "tool": TOOL})
        self.assertEqual(sample["usage"]["thoughts_tokens"], text_counts(40))
        self.assertEqual(sample["checks"]["thinking"], "no_thinking")

    def test_a_hidden_thinking_provider_passes_on_thinking_tokens(self):
        sample = answer(FakeClient([*call(GOOD_ARGUMENTS), stop()]), {"thinking": "tokens", "tool": TOOL})
        self.assertEqual(sample["checks"]["thinking"], "pass")

    def test_a_hidden_thinking_provider_without_thinking_tokens_fails(self):
        usage = USAGE | {"thoughts_tokens": text_counts(0)}
        sample = answer(FakeClient([*call(GOOD_ARGUMENTS), stop(usage)]), {"thinking": "tokens", "tool": TOOL})
        self.assertEqual(sample["checks"]["thinking"], "no_thinking")

    def test_a_target_not_checked_for_thinking_is_not_judged(self):
        sample = answer(FakeClient([*call(GOOD_ARGUMENTS), stop()]), {"thinking": False, "tool": TOOL})
        self.assertIsNone(sample["checks"]["thinking"])


class ToolCheckTest(unittest.TestCase):
    def judge(self, *events: Any) -> dict[str, Any]:
        return answer(FakeClient([thinking("Plan."), *events, stop()]))

    def test_no_tool_call_fails_with_no_tool_call(self):
        text = {"event_type": "delta", "content_items": [{"type": "text.delta", "text": STORY}]}
        self.assertEqual(self.judge(text)["checks"]["tool_args"], "no_tool_call")

    def test_a_call_of_another_tool_is_no_call_of_the_offered_one(self):
        self.assertEqual(self.judge(*call(GOOD_ARGUMENTS, name="get_weather"))["checks"]["tool_args"], "no_tool_call")

    def test_two_calls_fail_with_many_tool_calls(self):
        self.assertEqual(
            self.judge(*call(GOOD_ARGUMENTS), *call(GOOD_ARGUMENTS))["checks"]["tool_args"], "many_tool_calls"
        )

    def test_arguments_that_do_not_parse_fail_with_bad_arguments(self):
        sample = self.judge(*call('{"title": "The Bottle", "story": "cut'))
        self.assertEqual(sample["checks"]["tool_args"], "bad_arguments")
        self.assertTrue(sample["tool_args_error"].startswith("not JSON"))

    def test_arguments_off_the_schema_fail_with_bad_arguments(self):
        cases = {
            "an enum value outside the list": ({"title": "T", "story": STORY, "mood": "angry"}, "$.mood"),
            "a required field missing": ({"title": "T", "story": STORY}, "$.mood: missing"),
            "a field of the wrong type": ({"title": 7, "story": STORY, "mood": "eerie"}, "$.title: not string"),
            "a field the schema does not allow": ({"title": "T", "story": STORY, "mood": "eerie", "x": 1}, "$.x"),
            "a story too short to be the story": ({"title": "T", "story": "Short.", "mood": "eerie"}, "$.story"),
            "an array instead of an object": ([1, 2], "$: not object"),
        }
        for name, (arguments, where) in cases.items():
            with self.subTest(name):
                sample = self.judge(*call(json.dumps(arguments)))
                self.assertEqual(sample["checks"]["tool_args"], "bad_arguments")
                self.assertIn(where, sample["tool_args_error"])

    def test_a_target_without_tool_support_is_not_judged_and_is_sent_no_tool(self):
        target = {"model": "m", "client": "c", "base_url": "b", "api_key_env": "K", "thinking": "text", "tools": False}
        config = probe.uni_config(SETTINGS)
        self.assertIn("tools", config)
        self.assertNotIn("tools", probe.target_config(config, target))
        expect = probe.expectations(SETTINGS, target)
        text = {"event_type": "delta", "content_items": [{"type": "text.delta", "text": STORY}]}
        sample = answer(FakeClient([thinking("Plan."), text, stop()]), expect)
        self.assertEqual(sample["checks"], {"completion": "pass", "thinking": "pass", "tool_args": None})


class CompletionTest(unittest.TestCase):
    def test_a_failed_request_fails_completion_and_judges_nothing_else(self):
        sample = answer(FakeClient([thinking("Plan."), RuntimeError("upstream 502")]))
        self.assertEqual(sample["checks"], {"completion": "error", "thinking": None, "tool_args": None})
        self.assertEqual(sample["error"], "RuntimeError: upstream 502")

    def test_a_thinking_only_answer_cut_at_max_tokens_is_judged_on_its_retry(self):
        cut = EmptyResponseError("FakeClient", "length", USAGE)
        client = FakeClient([thinking("Plan."), cut], [thinking("Plan."), *call(GOOD_ARGUMENTS), stop()])
        sample = answer(client)
        self.assertEqual(client.configs[1]["max_tokens"], 200)
        self.assertEqual(sample["checks"], {"completion": "pass", "thinking": "pass", "tool_args": "pass"})
        self.assertEqual(sample["usage"]["response_tokens"], text_counts(1000))

    def test_ttft_counts_the_first_tool_argument_delta(self):
        sample = answer(FakeClient([*call(GOOD_ARGUMENTS), stop()]), {"thinking": False, "tool": TOOL})
        self.assertIsNotNone(sample["ttft_ms"])


TARGET = {"model": "m", "client": "c", "base_url": "b", "api_key_env": "STATUS_TEST_KEY"}


def probe_once(events: list[Any] | Exception, **declared: Any) -> tuple[dict[str, Any], list[FakeClient]]:
    """Probe one target whose client answers with the events (or fails to be built with the exception)."""
    built: list[FakeClient] = []

    def client(**_: Any) -> FakeClient:
        if isinstance(events, Exception):
            raise events
        built.append(FakeClient(list(events)))
        return built[-1]

    target = TARGET | declared
    with (
        mock.patch.object(probe, "AutoLLMClient", client),
        mock.patch.dict(os.environ, {"STATUS_TEST_KEY": "not-a-real-key"}),
    ):
        entry = asyncio.run(
            probe.probe_target(target, SETTINGS, probe.uni_config(SETTINGS), None, [], asyncio.Semaphore(1))
        )
    return entry, built


GOOD = [thinking("Plan the story."), *call(GOOD_ARGUMENTS), stop()]


class TargetStatusTest(unittest.TestCase):
    def test_a_run_asks_each_target_once_and_judges_every_check_on_that_answer(self):
        entry, built = probe_once(GOOD, thinking="text")
        self.assertEqual(len(built[0].configs), 1)
        self.assertEqual(entry["status"], "up")
        self.assertEqual(
            entry["checks"],
            {
                "completion": {"pass": 1, "of": 1, "reason": None},
                "thinking": {"pass": 1, "of": 1, "reason": None},
                "tool_args": {"pass": 1, "of": 1, "reason": None},
            },
        )

    def test_a_target_declared_to_think_that_returns_no_thinking_is_degraded(self):
        entry, _ = probe_once([*call(GOOD_ARGUMENTS), stop()], thinking="text")
        self.assertEqual(entry["status"], "degraded")
        self.assertEqual(entry["checks"]["thinking"], {"pass": 0, "of": 1, "reason": "no_thinking"})

    def test_a_target_that_declares_nothing_is_not_checked_for_thinking(self):
        entry, _ = probe_once([*call(GOOD_ARGUMENTS), stop()])
        self.assertEqual(entry["status"], "up")
        self.assertIsNone(entry["checks"]["thinking"])

    def test_a_target_declared_by_tokens_passes_on_billed_thinking_without_text(self):
        entry, _ = probe_once([*call(GOOD_ARGUMENTS), stop()], thinking="tokens")
        self.assertEqual(entry["status"], "up")

    def test_bad_tool_arguments_are_degraded(self):
        entry, _ = probe_once([thinking("Plan."), *call('{"title": "T"}'), stop()], thinking="text")
        self.assertEqual(entry["status"], "degraded")
        self.assertEqual(entry["checks"]["tool_args"], {"pass": 0, "of": 1, "reason": "bad_arguments"})

    def test_a_failed_request_is_down_and_judges_nothing_else(self):
        entry, _ = probe_once([thinking("Plan."), RuntimeError("upstream 502")], thinking="text")
        self.assertEqual(entry["status"], "down")
        self.assertEqual(entry["checks"]["completion"], {"pass": 0, "of": 1, "reason": "error"})
        self.assertEqual(entry["checks"]["thinking"], {"pass": 0, "of": 0, "reason": None})
        self.assertEqual(entry["error"], "RuntimeError: upstream 502")

    def test_a_client_that_cannot_be_built_is_down(self):
        entry, _ = probe_once(ValueError("no such client"), thinking="text")
        self.assertEqual(entry["status"], "down")
        self.assertEqual(entry["checks"]["completion"], {"pass": 0, "of": 1, "reason": "error"})

    def test_an_answer_the_probe_cannot_read_fails_that_target_alone(self):
        # usage buckets that are numbers, as mmsp 0.6.0 passed them on from a server of MMSP 0.5
        numbers = {"cached_tokens": 0, "prompt_tokens": 200, "thoughts_tokens": 40, "response_tokens": 500}
        answers = {"unreadable": [thinking("Plan."), *call(GOOD_ARGUMENTS), stop(numbers)], "fine": GOOD}
        targets = [TARGET | {"model": model, "thinking": "text"} for model in answers]

        def client(model: str, **_: Any) -> FakeClient:
            return FakeClient(list(answers[model]))

        with (
            mock.patch.object(probe, "AutoLLMClient", client),
            mock.patch.dict(os.environ, {"STATUS_TEST_KEY": "not-a-real-key"}),
        ):
            entries = asyncio.run(probe.probe_all(targets, SETTINGS, probe.uni_config(SETTINGS), {}))

        unreadable, fine = entries["c+b+unreadable"], entries["c+b+fine"]
        self.assertEqual(unreadable["status"], "down")
        self.assertEqual(unreadable["checks"]["completion"], {"pass": 0, "of": 1, "reason": "error"})
        self.assertTrue(unreadable["error"].startswith("TypeError: "))
        self.assertEqual(fine["status"], "up")

    def test_a_target_without_a_key_is_nokey_and_not_judged(self):
        entry = asyncio.run(
            probe.probe_target(TARGET, SETTINGS, probe.uni_config(SETTINGS), None, [], asyncio.Semaphore(1))
        )
        self.assertEqual(entry["status"], "nokey")
        self.assertIsNone(entry["checks"])


HAIKU = {
    "model": "global.anthropic.claude-haiku-5-5",
    "client": "anthropic-official",
    "base_url": "bedrock://us-east-1",
    "api_key_env": "STATUS_TEST_KEY",
}
DEEPSEEK = {
    "model": "deepseek-flash",
    "client": "deepseek-official",
    "base_url": "https://api.deepseek.com",
    "api_key_env": "STATUS_TEST_KEY",
}


def probe_sent(targets: list[dict[str, Any]]) -> tuple[dict[str, dict[str, Any]], list[str]]:
    """Probe the targets with good answers: the config each model was sent, and each target's status."""
    built: dict[str, FakeClient] = {}

    def client(model: str, **_: Any) -> FakeClient:
        built[model] = FakeClient(list(GOOD))
        return built[model]

    with (
        mock.patch.object(probe, "AutoLLMClient", client),
        mock.patch.dict(os.environ, {"STATUS_TEST_KEY": "not-a-real-key"}),
    ):
        entries = asyncio.run(probe.probe_all(targets, SETTINGS, probe.uni_config(SETTINGS), {}))
    return {model: fake.configs[0] for model, fake in built.items()}, [e["status"] for e in entries.values()]


class TargetOverrideTest(unittest.TestCase):
    def test_a_target_with_its_own_level_is_sent_it_and_the_others_keep_the_run_wide_level(self):
        sent, statuses = probe_sent(
            [HAIKU | {"thinking_level": "high", "thinking": "text"}, DEEPSEEK | {"thinking": "text"}]
        )
        self.assertEqual(sent[HAIKU["model"]]["thinking_level"], ThinkingLevel.HIGH)
        self.assertEqual(sent[DEEPSEEK["model"]]["thinking_level"], ThinkingLevel(SETTINGS["thinking_level"]))
        self.assertEqual(statuses, ["up", "up"])

    def test_a_target_with_its_own_max_tokens_is_sent_it_and_the_others_keep_the_run_wide_budget(self):
        sent, _ = probe_sent([HAIKU | {"max_tokens": 4096}, DEEPSEEK])
        self.assertEqual(sent[HAIKU["model"]]["max_tokens"], 4096)
        self.assertEqual(sent[DEEPSEEK["model"]]["max_tokens"], SETTINGS["max_tokens"])

    def test_a_target_with_its_own_level_is_checked_for_thinking_in_a_run_without_one(self):
        run = {name: value for name, value in SETTINGS.items() if name != "thinking_level"}
        own = probe.expectations(run, HAIKU | {"thinking_level": "high", "thinking": "text"})
        other = probe.expectations(run, DEEPSEEK | {"thinking": "text"})
        self.assertEqual((own["thinking"], other["thinking"]), ("text", False))

    def test_a_setting_the_target_cannot_run_with_stops_the_run_before_any_request_naming_the_target(self):
        cases = {
            "not a thinking level": (HAIKU | {"thinking_level": "ultra"}, "is not a thinking level"),
            "a level the model runs as another": (DEEPSEEK | {"thinking_level": "medium"}, "it runs as high"),
            "a budget of no tokens": (HAIKU | {"max_tokens": 0}, "max_tokens 0 is not a positive whole number"),
            "a budget written as text": (HAIKU | {"max_tokens": "4096"}, "is not a positive whole number"),
            "a budget that is a JSON true": (HAIKU | {"max_tokens": True}, "is not a positive whole number"),
        }
        for name, (target, reason) in cases.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "targets.json"
                path.write_text(json.dumps(SETTINGS | {"targets": [target]}), encoding="utf-8")
                with self.assertRaises(SystemExit) as stopped:
                    probe.load_settings(path, [])
                self.assertIn(probe.target_key(target), str(stopped.exception))
                self.assertIn(reason, str(stopped.exception))

    def test_a_level_the_model_lists_and_a_positive_budget_load(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "targets.json"
            target = HAIKU | {"thinking_level": "high", "max_tokens": 4096}
            path.write_text(json.dumps(SETTINGS | {"targets": [target]}), encoding="utf-8")
            _, targets = probe.load_settings(path, [])
        self.assertEqual(targets, [target])


class RedactionTest(unittest.TestCase):
    def test_a_prefixed_key_quoted_in_an_error_is_masked(self):
        text = probe.describe_error(RuntimeError("invalid key ep_abcdef123456 for this route"), [])
        self.assertEqual(text, "RuntimeError: invalid key ep_*** for this route")


if __name__ == "__main__":
    unittest.main()
