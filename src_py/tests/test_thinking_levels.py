# Copyright 2025 Prism Shadow. and/or its affiliates
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.


# The thinking levels of a model are derived from what its client sends at each level
# (MMSP-RFC-0014): these tests hold the derivation to the requests the clients really build, for
# every catalog row and every client type, and pin the levels of one model per family.

import json
from types import SimpleNamespace
from typing import Any

import pytest

from mmsp import (
    AutoLLMClient,
    RoutingError,
    ThinkingLevel,
    applied_thinking_level_for,
    default_thinking_level_for,
    list_supported_models,
    thinking_levels_for,
)
from mmsp.credentials import CLIENT_CREDENTIALS, routed_client_type


LEVELS = list(ThinkingLevel)
ALL = ["none", "low", "medium", "high", "xhigh", "max"]

# One model of each family and client type: its listed levels and its default level. Mirrored in
# thinking-levels.test.ts.
FAMILY_CASES = [
    ("gpt-6.1-terra", "openai-official", ALL, "medium"),
    # GPT-6 Astra has no off switch, so none runs at low
    ("gpt-6-astra", "openai-official", ["low", "medium", "high", "xhigh", "max"], None),
    ("gpt-5.4", "openai-official", ALL, None),
    # Claude 4.6 has no xhigh, so it runs at high
    ("claude-opus-4-6", "anthropic-official", ["none", "low", "medium", "high", "max"], "none"),
    # Sonnet 5.5's none is thinking between tools only
    ("claude-sonnet-5-5", "anthropic-official", ALL, "high"),
    ("claude-opus-5-5", "anthropic-official", ["low", "medium", "high", "xhigh", "max"], "medium"),
    ("gemini-3.1-pro-preview", "google-official", ["low", "medium", "high"], "high"),
    ("gemini-4-neon", "google-official", ["low", "medium", "high", "xhigh"], "high"),
    # "minimal" is distinct from low, so none is listed
    ("gemini-3.1-flash-lite", "google-official", ["none", "low", "medium", "high"], "none"),
    ("gemini-2.5-flash", "google-official", ["low", "high"], None),
    # generateContent takes no level on Gemini 2.5
    ("gemini-2.5-flash", "google-genai", [], None),
    ("gemini-3.1-pro-preview", "google-genai", ["low", "medium", "high"], "high"),
    ("gemini-embedding-2", "google-official", [], None),
    ("deepseek-v4-flash", "deepseek-official", ["none", "low", "high", "max"], "high"),
    # served by deepseek-speech, which sends no thinking parameter
    ("deepseek-tts", "deepseek-official", [], None),
    ("glm-5.3", "zai-official", ["low", "high", "max"], "max"),
    ("glm-5.2", "zai-official", ["none", "high", "max"], "max"),
    ("glm-5.1", "zai-official", ["none", "low"], "low"),
    ("kimi-k3", "moonshot-official", ["none", "low", "high", "max"], "max"),
    ("kimi-k2.6", "moonshot-official", ["none", "low"], "low"),
    # Kimi K2.7 Code always thinks, so no level changes what it is sent
    ("kimi-k2.7-code", "moonshot-official", [], None),
    ("MiniMax-M3", "minimax-official", ["none", "low", "medium", "high"], "none"),
    ("MiniMax-M4", "minimax-official", ["low", "medium", "high", "xhigh", "max"], "max"),
    ("Qwen/Qwen3.8-27B", "openai-chat-vllm-adapter", ["none", "low", "medium", "xhigh"], "xhigh"),
    ("deepseek-ai/DeepSeek-V4-Pro", "openai-chat-vllm-adapter", ["none", "high", "max"], "none"),
    ("openai/gpt-6-astra", "openai-responses", ["low", "medium", "high", "xhigh", "max"], None),
    ("x-ai/grok-5", "openai-responses", ALL, None),
    ("claude-sonnet-5-5", "ant-messages", ALL, None),
    ("qwen3.6-plus", "openai-chat", [], None),
    # the server applies its upstream's levels
    ("gpt-6.1-terra", "mmsp", ALL, None),
]

MESSAGES = [{"role": "user", "content_items": [{"type": "text.done", "text": "Hi"}]}]


def _client(model: str, client_type: str, base_url: str | None = None) -> Any:
    api_key = "test-access,test-secret" if base_url and base_url.startswith("bedrock://") else "test-key"
    return AutoLLMClient(model=model, api_key=api_key, base_url=base_url, client_type=client_type)._client  # noqa: SLF001


def _jsonable(value: Any) -> Any:
    """An SDK object as JSON: a pydantic model by its fields, a sentinel by its type."""
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json", exclude_none=True)
    return type(value).__name__


async def _request_at(inner: Any, level: ThinkingLevel) -> str:
    """The request a client builds at a level: its config transform, then its plugins."""
    config = {"thinking_level": level}
    try:
        request = inner.transform_uni_config_to_model_config(config)
        if isinstance(request, dict):
            request = {**request, "input": [], "messages": []}
            for plugin in inner._plugins:  # noqa: SLF001
                await plugin.on_request(config, request)
        return json.dumps(request, sort_keys=True, default=_jsonable)
    except Exception as exc:
        return f"refused: {type(exc).__name__}"


async def _disagreements(model: str, client_type: str, base_url: str | None = None) -> list[str]:
    """Where the derivation and the requests disagree: two levels must build the same request exactly when
    they have the same applied level, and a listed level must be the lowest of its group or name a value its
    request sends."""
    inner = _client(model, client_type, base_url)
    requests = [await _request_at(inner, level) for level in LEVELS]
    applied = [applied_thinking_level_for(model, client_type, level) for level in LEVELS]
    found = []
    for i in range(len(LEVELS)):
        for j in range(i + 1, len(LEVELS)):
            if (requests[i] == requests[j]) != (applied[i] == applied[j]):
                found.append(f"{model} ({client_type}): {LEVELS[i].value} and {LEVELS[j].value}")
    for i, level in enumerate(LEVELS):
        lowest = next((other for j, other in enumerate(LEVELS) if applied[j] == level), None)
        if applied[i] == level and lowest != level and f'"{level.value}"' not in requests[i].lower():
            found.append(f"{model} ({client_type}): {level.value} is neither its group's lowest nor a value it sends")
    return found


@pytest.mark.parametrize(("model", "client_type", "levels", "default_level"), FAMILY_CASES)
def test_a_family_lists_its_levels_and_default(
    model: str, client_type: str, levels: list[str], default_level: str | None
):
    assert thinking_levels_for(model, client_type) == levels
    assert default_thinking_level_for(model, client_type) == default_level
    # the client class answers the same as the module function
    client_class = type(_client(model, client_type))
    assert client_class.thinking_levels(model) == levels
    assert client_class.default_thinking_level(model) == default_level


@pytest.mark.asyncio
@pytest.mark.parametrize(("model", "client_type", "levels", "default_level"), FAMILY_CASES)
async def test_a_family_builds_a_distinct_request_for_each_listed_level(
    model: str, client_type: str, levels: list[str], default_level: str | None
):
    assert await _disagreements(model, client_type) == []


def test_an_unlisted_level_runs_as_the_listed_level_its_group_names():
    assert applied_thinking_level_for("deepseek-v4-flash", "deepseek-official", ThinkingLevel.XHIGH) == "high"
    assert applied_thinking_level_for("gpt-6-astra", "openai-official", ThinkingLevel.NONE) == "low"
    assert applied_thinking_level_for("glm-5.1", "zai-official", ThinkingLevel.MAX) == "low"
    # a model without listed levels applies none
    assert applied_thinking_level_for("qwen3.6-plus", "openai-chat", ThinkingLevel.HIGH) is None


def test_routes_a_model_id_without_a_client_type_by_its_family_reading_no_client_type(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setenv("CLIENT_TYPE", "openai-chat")
    assert thinking_levels_for("deepseek-v4-flash") == ["none", "low", "high", "max"]
    assert default_thinking_level_for("deepseek-v4-flash") == "high"


def test_refuses_what_auto_llm_client_refuses():
    with pytest.raises(RoutingError):
        thinking_levels_for("no-such-family-1")
    with pytest.raises(RoutingError):
        thinking_levels_for("gpt-6.1-terra", "no-such-client")
    with pytest.raises(RoutingError):
        default_thinking_level_for("no-such-family-1")


def test_every_row_lists_a_subset_of_what_its_client_derives_with_a_listed_default():
    wrong = []
    for row in list_supported_models():
        derived = thinking_levels_for(row["model"], row["client"])
        listed = row.get("thinking_levels", [])
        if [level for level in derived if level in listed] != listed:
            wrong.append(f"{row['model']} ({row['base_url']}): {listed} not within {derived}")
        if "thinking_levels" in row and not row["thinking_levels"]:
            wrong.append(f"{row['model']} ({row['base_url']}): an empty list is omitted")
        default_level = row.get("default_thinking_level")
        if default_level is not None:
            if default_level not in listed:
                wrong.append(f"{row['model']} ({row['base_url']}): default {default_level} is not listed")
            if default_level != default_thinking_level_for(row["model"], row["client"]):
                wrong.append(f"{row['model']} ({row['base_url']}): default {default_level} is not derived")
    assert wrong == []


@pytest.mark.asyncio
async def test_every_row_s_client_builds_a_distinct_request_for_each_derived_level():
    found = []
    for row in list_supported_models():
        found.extend(await _disagreements(row["model"], row["client"], row["base_url"]))
    assert found == []


def test_the_rows_and_the_family_cases_reach_every_client_type():
    reached = {routed_client_type(row["model"], row["client"]) for row in list_supported_models()}
    reached |= {routed_client_type(model, client_type) for model, client_type, _levels, _default in FAMILY_CASES}
    assert sorted(reached) == sorted(CLIENT_CREDENTIALS)


class _RefusingResponses:
    async def create(self, **_kwargs: Any) -> Any:
        raise RuntimeError("no network in this test")


async def _debug_lines(level: ThinkingLevel, capsys: pytest.CaptureFixture[str]) -> list[str]:
    """What MMSP_DEBUG writes for a request at this level, the request itself refused by a fake SDK."""
    auto = AutoLLMClient(model="deepseek-v4-flash", api_key="test-key", client_type="deepseek-official")
    auto._client._client = SimpleNamespace(responses=_RefusingResponses())  # noqa: SLF001
    capsys.readouterr()
    with pytest.raises(RuntimeError, match="no network in this test"):
        async for _event in auto.streaming_response(MESSAGES, {"thinking_level": level}):
            pass
    captured = capsys.readouterr()
    return [line for line in captured.err.splitlines() if line.startswith("MMSP thinking level")]


@pytest.mark.asyncio
async def test_the_debug_line_names_the_level_an_unlisted_level_runs_as(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    monkeypatch.setenv("MMSP_DEBUG", "1")
    assert await _debug_lines(ThinkingLevel.XHIGH, capsys) == [
        "MMSP thinking level xhigh runs as high on deepseek-v4-flash (DeepSeekOfficialClient)"
    ]


@pytest.mark.asyncio
async def test_the_debug_line_says_nothing_for_a_listed_level_or_without_mmsp_debug(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    monkeypatch.setenv("MMSP_DEBUG", "1")
    assert await _debug_lines(ThinkingLevel.HIGH, capsys) == []
    monkeypatch.delenv("MMSP_DEBUG")
    assert await _debug_lines(ThinkingLevel.XHIGH, capsys) == []
