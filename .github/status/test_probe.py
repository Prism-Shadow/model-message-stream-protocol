"""The probe's checks, judged on fake streams: no provider is called.

Run from src_py with mmsp installed: `uv run python -m unittest discover -s ../.github/status -p 'test_*.py'`.
"""

import asyncio
import json
import sys
import unittest
from pathlib import Path
from typing import Any
from unittest import mock


sys.path.insert(0, str(Path(__file__).resolve().parent))

import probe  # noqa: E402
from mmsp import EmptyResponseError  # noqa: E402


SETTINGS = json.loads(Path(probe.DEFAULT_TARGETS).read_text(encoding="utf-8"))
TOOL = SETTINGS["tool"]
STORY = "The keeper climbed the stair at dusk. " * 20
GOOD_ARGUMENTS = json.dumps({"title": "The Bottle", "story": STORY, "mood": "hopeful"})
USAGE = {"cached_tokens": 0, "prompt_tokens": 200, "thoughts_tokens": 40, "response_tokens": 500}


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


def stop(usage: dict[str, int] = USAGE, finish_reason: str = "tool_call") -> dict[str, Any]:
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
    with mock.patch.object(probe, "SAMPLE_GAP_S", 0):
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
        self.assertEqual(sample["usage"]["thoughts_tokens"], 40)
        self.assertEqual(sample["checks"]["thinking"], "no_thinking")

    def test_a_hidden_thinking_provider_passes_on_thinking_tokens(self):
        sample = answer(FakeClient([*call(GOOD_ARGUMENTS), stop()]), {"thinking": "tokens", "tool": TOOL})
        self.assertEqual(sample["checks"]["thinking"], "pass")

    def test_a_hidden_thinking_provider_without_thinking_tokens_fails(self):
        usage = USAGE | {"thoughts_tokens": 0}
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
        target = {"model": "m", "client": "c", "base_url": "b", "api_key_env": "K", "tools": False}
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
        self.assertEqual(sample["usage"]["response_tokens"], 1000)

    def test_ttft_counts_the_first_tool_argument_delta(self):
        sample = answer(FakeClient([*call(GOOD_ARGUMENTS), stop()]), {"thinking": False, "tool": TOOL})
        self.assertIsNotNone(sample["ttft_ms"])


def sample_with(**checks: str | None) -> dict[str, Any]:
    return {"checks": {"completion": "pass", "thinking": "pass", "tool_args": "pass"} | checks}


class TargetStatusTest(unittest.TestCase):
    EXPECT = {"thinking": "text", "tool": TOOL}

    def status(self, samples: list[dict[str, Any]], attempted: int = 3, expect: dict[str, Any] | None = None):
        checks = probe.summarize_checks(samples, attempted, expect or self.EXPECT)
        return probe.target_status(checks), checks

    def test_every_check_passing_on_every_sample_is_up(self):
        status, checks = self.status([sample_with()] * 3)
        self.assertEqual(status, "up")
        self.assertEqual(checks["thinking"], {"pass": 3, "of": 3, "reason": None})

    def test_missing_thinking_on_every_sample_is_degraded_with_its_reason(self):
        status, checks = self.status([sample_with(thinking="no_thinking")] * 3)
        self.assertEqual(status, "degraded")
        self.assertEqual(checks["thinking"], {"pass": 0, "of": 3, "reason": "no_thinking"})
        self.assertEqual(checks["completion"], {"pass": 3, "of": 3, "reason": None})

    def test_one_bad_tool_call_is_degraded(self):
        status, checks = self.status([sample_with(), sample_with(tool_args="bad_arguments"), sample_with()])
        self.assertEqual(status, "degraded")
        self.assertEqual(checks["tool_args"], {"pass": 2, "of": 3, "reason": "bad_arguments"})

    def test_a_failed_sample_counts_against_completion_only(self):
        failed = {"checks": {"completion": "error", "thinking": None, "tool_args": None}}
        status, checks = self.status([sample_with(), failed, sample_with()])
        self.assertEqual(status, "degraded")
        self.assertEqual(checks["completion"], {"pass": 2, "of": 3, "reason": "error"})
        self.assertEqual(checks["thinking"], {"pass": 2, "of": 2, "reason": None})

    def test_no_sample_completing_is_down(self):
        failed = {"checks": {"completion": "error", "thinking": None, "tool_args": None}}
        status, checks = self.status([failed] * 3)
        self.assertEqual(status, "down")
        self.assertEqual(checks["thinking"], {"pass": 0, "of": 0, "reason": None})

    def test_a_client_that_could_not_be_built_fails_every_sample(self):
        status, checks = self.status([])
        self.assertEqual(status, "down")
        self.assertEqual(checks["completion"], {"pass": 0, "of": 3, "reason": "error"})

    def test_checks_a_target_does_not_take_are_left_out(self):
        samples = [sample_with(thinking=None, tool_args=None)] * 3
        status, checks = self.status(samples, expect={"thinking": False, "tool": None})
        self.assertEqual(status, "up")
        self.assertIsNone(checks["thinking"])
        self.assertIsNone(checks["tool_args"])


class RedactionTest(unittest.TestCase):
    def test_a_prefixed_key_quoted_in_an_error_is_masked(self):
        text = probe.describe_error(RuntimeError("invalid key ep_abcdef123456 for this route"), [])
        self.assertEqual(text, "RuntimeError: invalid key ep_*** for this route")


if __name__ == "__main__":
    unittest.main()
