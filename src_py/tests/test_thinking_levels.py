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
    ThinkingInfo,
    ThinkingLevel,
    list_supported_models,
    thinking_info,
)
from mmsp.credentials import CLIENT_CREDENTIALS, routed_client_type


LEVELS = list(ThinkingLevel)
ALL = ["none", "low", "medium", "high", "xhigh", "max"]
ON = ["low", "medium", "high", "xhigh", "max"]

# One model of each family and client type: its listed levels and its default level (documented, or else the
# median of the listed levels). Mirrored in thinking-levels.test.ts.
FAMILY_CASES = [
    ("gpt-6.1-terra", "openai-official", ALL, "medium"),
    # GPT-6 Astra has no off switch, so none runs at low; its default is the median
    ("gpt-6-astra", "openai-official", ON, "high"),
    # GPT-5.4 stops at xhigh, so max runs as xhigh
    ("gpt-5.4", "openai-official", ["none", "low", "medium", "high", "xhigh"], "medium"),
    # the Pro models take medium to xhigh only
    ("gpt-5.4-pro", "openai-official", ["medium", "high", "xhigh"], "high"),
    # Claude 4.6 has no xhigh, so it runs at high
    ("claude-opus-4-6", "anthropic-official", ["none", "low", "medium", "high", "max"], "none"),
    # Sonnet 5.5 cannot turn thinking off ("between_tools" still thinks), so none runs at low
    ("claude-sonnet-5-5", "anthropic-official", ON, "high"),
    ("claude-opus-5-5", "anthropic-official", ON, "medium"),
    ("claude-opus-5-6", "anthropic-official", ON, "medium"),
    ("claude-sonnet-5-6", "anthropic-official", ON, "medium"),
    # Haiku 5.5 takes "disabled" at high effort or below (Anthropic's docs)
    ("claude-haiku-5-5", "anthropic-official", ALL, "medium"),
    ("gemini-3.1-pro-preview", "google-official", ["low", "medium", "high"], "high"),
    ("gemini-4-neon", "google-official", ["low", "medium", "high", "xhigh"], "high"),
    ("gemini-helium", "google-official", ["low", "medium", "high", "xhigh"], "high"),
    ("gemini-helium", "google-genai", ["low", "medium", "high"], "high"),
    # "minimal" still thinks, so none runs at low and is not listed; the documented default,
    # "minimal", is no level, so the default is the median
    ("gemini-3.1-flash-lite", "google-official", ["low", "medium", "high"], "medium"),
    # the Flash Image models take "minimal" and "high" only, so every level runs at high
    ("gemini-3.1-flash-image", "google-official", ["high"], "high"),
    ("gemini-nano-banana-3", "google-official", ["medium", "high"], "medium"),
    ("gemini-2.5-flash", "google-official", ["low", "high"], "high"),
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
    ("kimi-k3.2-flash", "moonshot-official", ON, "max"),
    ("kimi-k2.6", "moonshot-official", ["none", "low"], "low"),
    # K2.5 documents no default: the median of two levels is the higher one
    ("kimi-k2.5", "moonshot-official", ["none", "low"], "low"),
    # Kimi K2.7 Code always thinks, so no level changes what it is sent
    ("kimi-k2.7-code", "moonshot-official", [], None),
    ("MiniMax-M3", "minimax-official", ["none", "low", "medium", "high"], "none"),
    ("MiniMax-M4", "minimax-official", ON, "max"),
    ("Qwen/Qwen3.8-27B", "openai-chat-vllm-adapter", ["none", "low", "medium", "xhigh"], "xhigh"),
    ("deepseek-ai/DeepSeek-V4-Pro", "openai-chat-vllm-adapter", ["none", "high", "max"], "none"),
    ("openai/gpt-6-astra", "openai-responses", ON, "high"),
    # a gateway runs none at low where the vendor cannot turn thinking off
    ("anthropic/claude-opus-5.5", "openai-responses", ON, "medium"),
    ("anthropic/claude-opus-5.6", "openai-responses", ON, "medium"),
    ("anthropic/claude-sonnet-5.6", "openai-responses", ON, "medium"),
    # a gateway row defaults as the same model does on its vendor's endpoint
    ("google/gemini-3.6-flash", "openai-responses", ON, "medium"),
    ("google/gemini-helium", "openai-responses", ["low", "medium", "high", "xhigh"], "high"),
    # a model of no known family keeps the gateway's own levels
    ("x-ai/grok-5", "openai-responses", ALL, "high"),
    # Hy4.1 Flash only switches thinking on and off, with or without the OpenRouter prefix.
    ("tencent/hy4.1-flash", "openai-responses", ["none", "high"], "high"),
    ("hy4.1-flash", "openai-responses", ["none", "high"], "high"),
    ("claude-sonnet-5-5", "ant-messages", ON, "high"),
    ("claude-sonnet-5-6", "ant-messages", ON, "medium"),
    # any reasoning_effort, sent only when a level is asked for
    ("qwen3.6-plus", "openai-chat", ALL, "high"),
    # the server routes a model of a known family to its vendor's client
    ("gpt-6.1-terra", "mmsp", ALL, "medium"),
    ("gemini-3.6-flash", "mmsp", ["low", "medium", "high"], "medium"),
    ("no-such-family-1", "mmsp", ALL, "high"),
    # a known family whose client takes no thinking parameter lists none through the server too
    ("deepseek-tts", "mmsp", [], None),
    ("deepseek-asr", "mmsp", [], None),
    ("deepseek-search", "mmsp", [], None),
    ("deepseek-fetch", "mmsp", [], None),
]

MESSAGES = [{"role": "user", "content_items": [{"type": "text.done", "text": "Hi"}]}]


def _applied_of(info: ThinkingInfo | None, level: ThinkingLevel) -> ThinkingLevel | None:
    """The listed level a request at this level runs as; None where nothing is sent for it."""
    if info is None:
        return None
    return level if level in info["levels"] else info["applies_as"].get(level)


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
    request sends. The mmsp client forwards the level to a server that routes a model of a known family to
    its vendor's client, so that client's requests are the ones compared."""
    upstream = routed_client_type(model, None) if routed_client_type(model, client_type) == "mmsp" else None
    inner = _client(model, client_type, base_url) if upstream is None else _client(model, upstream)
    requests = [await _request_at(inner, level) for level in LEVELS]
    info = thinking_info(model, client_type)
    applied = [_applied_of(info, level) for level in LEVELS]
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
    info = thinking_info(model, client_type)
    assert (info["levels"] if info else []) == levels
    assert (info["default"] if info else None) == default_level
    if info is not None:
        # every level a model does not list runs as one it lists
        assert sorted(info["applies_as"]) == sorted(level for level in ALL if level not in levels)


@pytest.mark.asyncio
@pytest.mark.parametrize(("model", "client_type", "levels", "default_level"), FAMILY_CASES)
async def test_a_family_builds_a_distinct_request_for_each_listed_level(
    model: str, client_type: str, levels: list[str], default_level: str | None
):
    assert await _disagreements(model, client_type) == []


def test_an_unlisted_level_runs_as_the_listed_level_its_group_names():
    assert thinking_info("deepseek-v4-flash", "deepseek-official") == {
        "levels": ["none", "low", "high", "max"],
        "default": "high",
        "applies_as": {"medium": "high", "xhigh": "high"},
    }
    assert thinking_info("gpt-6-astra", "openai-official")["applies_as"] == {"none": "low"}
    assert thinking_info("google/gemini-helium", "openai-responses")["applies_as"] == {
        "none": "low",
        "max": "xhigh",
    }
    assert thinking_info("glm-5.1", "zai-official")["applies_as"] == {
        "medium": "low",
        "high": "low",
        "xhigh": "low",
        "max": "low",
    }
    assert thinking_info("tencent/hy4.1-flash", "openai-responses")["applies_as"] == {
        "low": "high",
        "medium": "high",
        "xhigh": "high",
        "max": "high",
    }
    # a model without listed levels has no thinking info: nothing is sent
    assert thinking_info("kimi-k2.7-code", "moonshot-official") is None


def test_routes_a_model_id_without_a_client_type_by_its_family_reading_no_client_type(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setenv("CLIENT_TYPE", "openai-chat")
    assert thinking_info("deepseek-v4-flash")["levels"] == ["none", "low", "high", "max"]
    assert thinking_info("deepseek-v4-flash")["default"] == "high"


def test_refuses_what_auto_llm_client_refuses():
    with pytest.raises(RoutingError):
        thinking_info("no-such-family-1")
    with pytest.raises(RoutingError):
        thinking_info("gpt-6.1-terra", "no-such-client")


def _is_stated(row: dict[str, Any]) -> bool:
    """An openai-chat row states the levels its endpoint is verified to take."""
    return routed_client_type(row["model"], row["client"]) == "openai-chat"


def test_every_row_lists_a_subset_of_what_its_client_derives_low_to_high_with_a_default():
    wrong = []
    for row in list_supported_models():
        where = f"{row['model']} ({row['base_url']})"
        derived = thinking_info(row["model"], row["client"])
        derived_levels = derived["levels"] if derived else []
        thinking = row.get("thinking")
        listed = thinking["levels"] if thinking else []
        if [level for level in derived_levels if level in listed] != listed:
            wrong.append(f"{where}: {listed} not within {derived_levels}")
        if thinking is None:
            continue
        if not listed:
            wrong.append(f"{where}: thinking without levels")
            continue
        default_level = thinking["default"]
        if default_level not in listed:
            wrong.append(f"{where}: default {default_level} is not listed")
        if not _is_stated(row) and default_level != (derived["default"] if derived else None):
            wrong.append(f"{where}: default {default_level} is not derived")
        # every level runs as a listed one, except on an openai-chat row, which sends nothing for a level it
        # does not list
        covered = [level for level in LEVELS if _applied_of(thinking, level) is not None]
        if not _is_stated(row) and len(covered) != len(LEVELS):
            wrong.append(f"{where}: only {covered} run as a listed level")
        if _is_stated(row) and thinking["applies_as"]:
            wrong.append(f"{where}: an openai-chat row runs no level as another")
    assert wrong == []


@pytest.mark.asyncio
async def test_every_row_s_client_builds_a_distinct_request_for_each_derived_level():
    found = []
    for row in list_supported_models():
        if not _is_stated(row):
            found.extend(await _disagreements(row["model"], row["client"], row["base_url"]))
    assert found == []


@pytest.mark.asyncio
async def test_an_openai_chat_row_is_sent_reasoning_effort_for_the_levels_it_lists_and_nothing_for_any_other():
    found = []
    for row in list_supported_models():
        if not _is_stated(row):
            continue
        inner = _client(row["model"], row["client"], row["base_url"])
        unset = json.dumps(
            {**inner.transform_uni_config_to_model_config({}), "input": [], "messages": []},
            sort_keys=True,
            default=_jsonable,
        )
        for level in LEVELS:
            request = await _request_at(inner, level)
            listed = level in (row["thinking"]["levels"] if "thinking" in row else [])
            sent = f'"reasoning_effort": "{level.value}"' in request
            if listed != sent or (not listed and request != unset):
                found.append(f"{row['model']} ({row['base_url']}): {level.value}")
    assert found == []


def test_a_penguin_go_row_lists_the_levels_of_the_same_model_on_its_vendor_s_endpoint():
    # without a vendor row for the id, the levels the vendor's own client derives for it stand in
    rows = list_supported_models()
    official = {f"{row['model']}|{row['client']}": row for row in rows if "go.penguin.ooo" not in row["base_url"]}

    wrong = []
    for row in rows:
        if row["client"] != "mmsp":
            continue
        vendor_client = routed_client_type(row["model"], None)
        vendor = official.get(f"{row['model']}|{vendor_client}")
        expected = vendor.get("thinking") if vendor is not None else thinking_info(row["model"], vendor_client)
        if expected != row.get("thinking"):
            wrong.append(row["model"])
    assert wrong == []


def test_the_rows_and_the_family_cases_reach_every_client_type():
    reached = {routed_client_type(row["model"], row["client"]) for row in list_supported_models()}
    reached |= {routed_client_type(model, client_type) for model, client_type, _levels, _default in FAMILY_CASES}
    assert sorted(reached) == sorted(CLIENT_CREDENTIALS)


class _Refusing:
    async def create(self, **_kwargs: Any) -> Any:
        raise RuntimeError("no network in this test")


async def _debug_lines(
    level: ThinkingLevel,
    capsys: pytest.CaptureFixture[str],
    model: str = "deepseek-v4-flash",
    client_type: str = "deepseek-official",
    base_url: str | None = None,
) -> list[str]:
    """What MMSP_DEBUG writes for a request at this level, the request itself refused by a fake SDK."""
    auto = AutoLLMClient(model=model, api_key="test-key", base_url=base_url, client_type=client_type)
    auto._client._client = SimpleNamespace(  # noqa: SLF001
        responses=_Refusing(), chat=SimpleNamespace(completions=_Refusing())
    )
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


@pytest.mark.asyncio
async def test_the_debug_line_names_a_level_an_openai_chat_row_does_not_list_which_is_sent_nothing(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    monkeypatch.setenv("MMSP_DEBUG", "1")
    row = ("deepseek-ai/DeepSeek-V4-Flash", "openai-chat", "https://api.siliconflow.cn/v1")
    assert await _debug_lines(ThinkingLevel.LOW, capsys, *row) == [
        "MMSP thinking level low is not sent to deepseek-ai/DeepSeek-V4-Flash (OpenaiChatClient): its registry "
        "row lists high, max"
    ]
    assert await _debug_lines(ThinkingLevel.HIGH, capsys, *row) == []


@pytest.mark.asyncio
async def test_the_debug_line_says_nothing_of_reasoning_effort_on_the_vllm_adapter(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    monkeypatch.setenv("MMSP_DEBUG", "1")
    row = ("Qwen/Qwen3.8-27B", "openai-chat-vllm-adapter", "http://127.0.0.1:8000/v1")
    assert await _debug_lines(ThinkingLevel.LOW, capsys, *row) == []
