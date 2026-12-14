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

import base64
import copy
import json
import logging
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

import pytest
from anthropic._models import construct_type as anthropic_construct_type
from anthropic.types.beta import BetaRawMessageStreamEvent
from google.genai import interactions
from google.genai import types as genai_types
from openai._models import construct_type as openai_construct_type
from openai.types.chat import ChatCompletionChunk
from openai.types.responses import ResponseStreamEvent
from stream_grammar import assert_stream_grammar

from mmsp import AutoLLMClient, IncompleteStreamError, ProviderStreamError, UnknownEventError
from mmsp.types import text_counts


@dataclass
class StreamCase:
    expected_client: str
    model: str
    client_type: str


# Every client that parses the OpenAI Responses SSE shape.
RESPONSES_STREAM_CASES = [
    StreamCase(expected_client="OpenAIOfficialClient", model="gpt-5.6", client_type="openai-official"),
    StreamCase(expected_client="OpenaiResponsesClient", model="gpt-5.6", client_type="openai-responses"),
    StreamCase(expected_client="DeepSeekOfficialClient", model="deepseek-v4", client_type="deepseek-official"),
    StreamCase(expected_client="MiniMaxOfficialClient", model="minimax-m3", client_type="minimax-official"),
]

# Every client that parses the OpenAI Chat Completions chunk shape.
CHAT_STREAM_CASES = [
    StreamCase(expected_client="OpenaiChatClient", model="gpt-5.6", client_type="openai-chat"),
    StreamCase(expected_client="ZAIOfficialClient", model="glm-5.3", client_type="zai-official"),
    StreamCase(expected_client="MoonshotOfficialClient", model="kimi-k3", client_type="moonshot-official"),
]

# Every client that parses the Anthropic Messages event shape.
MESSAGES_STREAM_CASES = [
    StreamCase(expected_client="AnthropicOfficialClient", model="claude-sonnet-5", client_type="anthropic-official"),
    StreamCase(expected_client="AntMessagesClient", model="claude-sonnet-5", client_type="ant-messages"),
]

# Every client that parses the Gemini Interactions event shape.
GEMINI_STREAM_CASES = [
    StreamCase(expected_client="GoogleOfficialClient", model="gemini-3.8-flash", client_type="google-official"),
]

# Every client that parses the Gemini generateContent chunk shape.
GENERATE_CONTENT_STREAM_CASES = [
    StreamCase(
        expected_client="GoogleGenaiClient",
        model="gemini-3.8-flash",
        client_type="google-genai",
    ),
]

MESSAGES = [{"role": "user", "content_items": [{"type": "text.done", "text": "Create a memo."}]}]

# what a client makes of a wire event that carries nothing universal
EMPTY_EVENT = {
    "role": "assistant",
    "event_type": "delta",
    "content_items": [],
    "usage_metadata": None,
    "finish_reason": None,
}


def _create_auto_client(case: StreamCase) -> AutoLLMClient:
    return AutoLLMClient(model=case.model, api_key="test-key", client_type=case.client_type)


class _FakeStream:
    """Stands in for an SDK stream, which a client iterates inside `async with` so that it is closed."""

    def __init__(self, chunks: list[object]) -> None:
        self._chunks = iter(chunks)

    async def __aenter__(self) -> "_FakeStream":
        return self

    async def __aexit__(self, *_exc_info: object) -> None:
        await self.aclose()

    def __aiter__(self) -> "_FakeStream":
        return self

    async def __anext__(self) -> object:
        try:
            return next(self._chunks)
        except StopIteration:
            raise StopAsyncIteration from None

    async def aclose(self) -> None:
        self._chunks = iter(())


class _FakeCreateEndpoint:
    """Stands in for an SDK endpoint whose create() returns a stream."""

    def __init__(self, events: list[object]) -> None:
        self._events = events

    async def create(self, **_kwargs: object) -> AsyncIterator[object]:
        return _FakeStream(self._events)


class _FakeGenerateContentModels:
    """Stands in for the Gemini SDK's models resource, whose generate_content_stream() returns a stream."""

    def __init__(self, events: list[object]) -> None:
        self._events = events

    async def generate_content_stream(self, **_kwargs: object) -> AsyncIterator[object]:
        return _FakeStream(self._events)


def _install_fake_responses_stream(client: AutoLLMClient, events: list[object]) -> None:
    client._client._client = SimpleNamespace(responses=_FakeCreateEndpoint(events))  # noqa: SLF001


def _install_fake_chat_stream(client: AutoLLMClient, events: list[object]) -> None:
    client._client._client = SimpleNamespace(  # noqa: SLF001
        base_url="https://api.test.invalid/v1",
        chat=SimpleNamespace(completions=_FakeCreateEndpoint(events)),
    )


def _install_fake_messages_stream(client: AutoLLMClient, events: list[object]) -> None:
    client._client._client = SimpleNamespace(  # noqa: SLF001
        base_url="https://api.test.invalid",
        beta=SimpleNamespace(messages=_FakeCreateEndpoint(events)),
    )


def _install_fake_gemini_stream(client: AutoLLMClient, events: list[object]) -> None:
    client._client._client = SimpleNamespace(aio=SimpleNamespace(interactions=_FakeCreateEndpoint(events)))  # noqa: SLF001


def _install_fake_generate_content_stream(client: AutoLLMClient, events: list[object]) -> None:
    client._client._client = SimpleNamespace(aio=SimpleNamespace(models=_FakeGenerateContentModels(events)))  # noqa: SLF001


# Heartbeats come from gateways in front of the provider (one-api-style proxies), never from
# the official APIs, so the event shapes below are synthesized from the report in
# https://github.com/Prism-Shadow/penguin-harness/issues/286.
def _responses_keepalive_event(sequence_number: int) -> object:
    return SimpleNamespace(type="keepalive", sequence_number=sequence_number)


def _responses_text_delta_event(text: str) -> object:
    return SimpleNamespace(type="response.output_text.delta", delta=text)


def _responses_completed_event() -> object:
    return SimpleNamespace(
        type="response.completed",
        response=SimpleNamespace(
            status="completed",
            usage=SimpleNamespace(
                input_tokens=2,
                output_tokens=3,
                input_tokens_details=SimpleNamespace(cached_tokens=0),
                output_tokens_details=SimpleNamespace(reasoning_tokens=1),
            ),
        ),
    )


# the usage every Responses client reads from _responses_completed_event
COMPLETED_USAGE = {
    "cached_tokens": text_counts(0),
    "prompt_tokens": text_counts(2),
    "thoughts_tokens": text_counts(1),
    "response_tokens": text_counts(2),
}


def _chat_keepalive_chunk(sequence_number: int) -> object:
    # A heartbeat is not a Chat Completions chunk, so the SDK's lenient parsing leaves every
    # field it declares unset: choices arrives as None rather than an empty list.
    return SimpleNamespace(type="keepalive", sequence_number=sequence_number, choices=None, usage=None)


def _chat_text_chunk(text: str) -> object:
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                delta=SimpleNamespace(content=text, tool_calls=None, reasoning_content=None),
                finish_reason=None,
            )
        ],
        usage=None,
    )


def _chat_stop_chunk() -> object:
    return SimpleNamespace(
        choices=[SimpleNamespace(delta=SimpleNamespace(content=None, tool_calls=None), finish_reason="stop")],
        usage=SimpleNamespace(
            prompt_tokens=2,
            completion_tokens=3,
            prompt_tokens_details=None,
            completion_tokens_details=SimpleNamespace(reasoning_tokens=1),
            prompt_cache_hit_tokens=0,
            prompt_cache_miss_tokens=2,
        ),
    )


def _messages_ping_event() -> object:
    return SimpleNamespace(type="ping")


def _messages_start_event() -> object:
    return SimpleNamespace(
        type="message_start",
        message=SimpleNamespace(
            usage=SimpleNamespace(input_tokens=2, cache_creation_input_tokens=0, cache_read_input_tokens=0)
        ),
    )


def _messages_text_delta_event(text: str) -> object:
    return SimpleNamespace(type="content_block_delta", index=0, delta=SimpleNamespace(type="text_delta", text=text))


def _messages_stop_event() -> object:
    return SimpleNamespace(
        type="message_delta",
        delta=SimpleNamespace(stop_reason="end_turn"),
        usage=SimpleNamespace(
            input_tokens=2,
            cache_creation_input_tokens=0,
            cache_read_input_tokens=0,
            output_tokens=3,
            output_tokens_details=None,
        ),
    )


def _gemini_keepalive_event() -> object:
    # A heartbeat carries no event_type, and the SDK's lenient parsing lands it on its error event
    # with no error attached.
    return SimpleNamespace(event_type="error", error=None, type="keepalive", sequence_number=1)


def _gemini_status_update_event() -> object:
    return SimpleNamespace(event_type="interaction.status_update", interaction_id="", status="in_progress")


def _gemini_unknown_delta_event() -> object:
    # a delta of a type the client does not know, e.g. a modality added after this client, which
    # the SDK hands over as its UnknownStepDeltaData
    return SimpleNamespace(
        event_type="step.delta",
        index=0,
        delta=SimpleNamespace(type="UNKNOWN", raw={"type": "hologram"}, is_unknown=True),
    )


def _gemini_text_delta_event(text: str) -> object:
    return SimpleNamespace(event_type="step.delta", index=0, delta=SimpleNamespace(type="text", text=text))


def _gemini_delta_event(index: int, delta: object) -> object:
    return SimpleNamespace(event_type="step.delta", index=index, delta=delta)


def _gemini_error_event() -> object:
    # the error event the streaming reference documents, as the SDK parses it
    return SimpleNamespace(
        event_type="error",
        error=SimpleNamespace(code="gateway_timeout", message="Deadline expired before operation could complete."),
    )


def _gemini_completed_event(status: str = "completed") -> object:
    return SimpleNamespace(
        event_type="interaction.completed",
        interaction=SimpleNamespace(
            status=status,
            usage=interactions.Usage(
                total_input_tokens=2,
                total_cached_tokens=0,
                total_thought_tokens=1,
                total_output_tokens=3,
                output_tokens_by_modality=None,
            ),
        ),
    )


def _generate_content_keepalive_chunk() -> object:
    # The SDK maps only the fields it knows onto the response, so a heartbeat reaches the
    # client as a chunk carrying neither candidates nor usage.
    return SimpleNamespace(candidates=None, usage_metadata=None)


def _generate_content_unknown_part_chunk() -> object:
    # a part the client recognizes by none of its fields, e.g. a modality added after this client
    part = SimpleNamespace(function_call=None, thought=None, text=None, inline_data=None, thought_signature=None)
    return SimpleNamespace(
        candidates=[SimpleNamespace(content=SimpleNamespace(parts=[part]), finish_reason=None)], usage_metadata=None
    )


def _generate_content_text_chunk(text: str) -> object:
    part = SimpleNamespace(function_call=None, thought=None, text=text, inline_data=None, thought_signature=None)
    return SimpleNamespace(
        candidates=[SimpleNamespace(content=SimpleNamespace(parts=[part]), finish_reason=None)],
        usage_metadata=None,
    )


def _generate_content_stop_chunk() -> object:
    return SimpleNamespace(
        # FinishReason is a string enum, so the raw value keys the client's mapping
        candidates=[SimpleNamespace(content=SimpleNamespace(parts=[]), finish_reason="STOP")],
        usage_metadata=genai_types.GenerateContentResponseUsageMetadata(
            prompt_token_count=2,
            cached_content_token_count=0,
            thoughts_token_count=1,
            candidates_token_count=3,
            candidates_tokens_details=None,
        ),
    )


# Events belonging to no protocol the clients parse. A gateway injects the first two on long
# generations -- the ping shape a relay sent into a Responses stream, carrying its own cost field,
# and a bare heartbeat -- while the last two carry something a client would otherwise drop.
def _foreign_ping_event() -> object:
    return SimpleNamespace(type="ping", cost="@")


def _foreign_heartbeat_event() -> object:
    return SimpleNamespace(type="heartbeat")


def _foreign_error_event() -> object:
    return SimpleNamespace(type="gateway_error", message="upstream 502")


def _foreign_payload_event() -> object:
    return SimpleNamespace(type="relay_frame", data=SimpleNamespace(text="dropped"))


def _responses_unknown_event() -> object:
    return SimpleNamespace(type="response.mystery_event")


def _messages_unknown_event() -> object:
    return SimpleNamespace(type="message_mystery")


# One shape per reason an event can be unrecognized: inside the protocol's own namespace, an
# error the gateway reports, and a frame carrying a payload.
UNKNOWN_RESPONSES_EVENTS = [_responses_unknown_event, _foreign_error_event, _foreign_payload_event]
UNKNOWN_MESSAGES_EVENTS = [_messages_unknown_event, _foreign_error_event, _foreign_payload_event]
UNKNOWN_EVENT_IDS = ["in-protocol", "error", "payload"]


def _collected_texts(events: list[dict]) -> list[str]:
    return [item["text"] for event in events for item in event["content_items"] if item["type"] == "text.delta"]


@pytest.mark.asyncio
@pytest.mark.parametrize("case", RESPONSES_STREAM_CASES, ids=[case.client_type for case in RESPONSES_STREAM_CASES])
async def test_responses_clients_skip_keepalive_heartbeats(case: StreamCase):
    client = _create_auto_client(case)
    assert type(client._client).__name__ == case.expected_client  # noqa: SLF001
    _install_fake_responses_stream(
        client,
        [
            _responses_keepalive_event(1),
            _responses_text_delta_event("Here is"),
            _responses_keepalive_event(2),
            _responses_text_delta_event(" the memo."),
            _responses_completed_event(),
            _responses_keepalive_event(3),
        ],
    )

    events = [event async for event in client.streaming_response(MESSAGES, {})]
    assert_stream_grammar(events)
    assert _collected_texts(events) == ["Here is", " the memo."]
    assert events[-1]["finish_reason"] == "stop"


@pytest.mark.asyncio
@pytest.mark.parametrize("case", RESPONSES_STREAM_CASES, ids=[case.client_type for case in RESPONSES_STREAM_CASES])
async def test_responses_clients_skip_foreign_gateway_events(case: StreamCase):
    client = _create_auto_client(case)
    _install_fake_responses_stream(
        client,
        [
            _foreign_ping_event(),
            _responses_text_delta_event("Here is"),
            _foreign_heartbeat_event(),
            _responses_text_delta_event(" the memo."),
            _responses_completed_event(),
        ],
    )

    events = [event async for event in client.streaming_response(MESSAGES, {})]
    assert_stream_grammar(events)
    assert _collected_texts(events) == ["Here is", " the memo."]
    assert events[-1]["finish_reason"] == "stop"


@pytest.mark.asyncio
@pytest.mark.parametrize("event_factory", UNKNOWN_RESPONSES_EVENTS, ids=UNKNOWN_EVENT_IDS)
@pytest.mark.parametrize("case", RESPONSES_STREAM_CASES, ids=[case.client_type for case in RESPONSES_STREAM_CASES])
async def test_responses_clients_skip_unknown_events(case: StreamCase, event_factory: Callable[[], object]):
    client = _create_auto_client(case)
    assert client.transform_model_output_to_uni_event(event_factory()) == EMPTY_EVENT
    _install_fake_responses_stream(
        client,
        [event_factory(), *[_responses_text_delta_event("Here is"), _responses_completed_event()]],
    )

    events = [event async for event in client.streaming_response(MESSAGES, {})]
    assert_stream_grammar(events)
    assert _collected_texts(events) == ["Here is"]
    assert events[-1]["finish_reason"] == "stop"


@pytest.mark.asyncio
@pytest.mark.parametrize("event_factory", UNKNOWN_RESPONSES_EVENTS, ids=UNKNOWN_EVENT_IDS)
@pytest.mark.parametrize("case", RESPONSES_STREAM_CASES, ids=[case.client_type for case in RESPONSES_STREAM_CASES])
async def test_responses_clients_reject_unknown_events_in_debug_mode(
    case: StreamCase, event_factory: Callable[[], object], monkeypatch
):
    monkeypatch.setenv("MMSP_DEBUG", "1")
    client = _create_auto_client(case)
    _install_fake_responses_stream(
        client, [event_factory(), *[_responses_text_delta_event("Here is"), _responses_completed_event()]]
    )

    with pytest.raises(UnknownEventError, match="does not recognize the event") as exc_info:
        async for _event in client.streaming_response(MESSAGES, {}):
            pass

    assert isinstance(exc_info.value, ValueError)
    assert exc_info.value.client == case.expected_client


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "dropped, missing, finish_reason, usage_metadata",
    [
        pytest.param("usage", ("usage_metadata",), "stop", None, id="usage"),
        pytest.param("status", ("finish_reason",), None, COMPLETED_USAGE, id="status"),
    ],
)
@pytest.mark.parametrize("case", RESPONSES_STREAM_CASES, ids=[case.client_type for case in RESPONSES_STREAM_CASES])
async def test_responses_clients_raise_incomplete_stream_error_for_a_completed_event_without_usage_or_status(
    case: StreamCase,
    dropped: str,
    missing: tuple[str, ...],
    finish_reason: str | None,
    usage_metadata: dict[str, int] | None,
):
    client = _create_auto_client(case)
    completed = _responses_completed_event()
    setattr(completed.response, dropped, None)
    _install_fake_responses_stream(client, [_responses_text_delta_event("Here is"), completed])

    with pytest.raises(IncompleteStreamError) as exc_info:
        async for _event in client.streaming_response(MESSAGES, {}):
            pass

    assert exc_info.value.missing == missing
    assert exc_info.value.finish_reason == finish_reason
    assert exc_info.value.usage_metadata == usage_metadata


@pytest.mark.asyncio
@pytest.mark.parametrize("case", RESPONSES_STREAM_CASES, ids=[case.client_type for case in RESPONSES_STREAM_CASES])
async def test_responses_clients_finish_a_completed_event_of_an_unmapped_status_as_unknown(case: StreamCase):
    client = _create_auto_client(case)
    completed = _responses_completed_event()
    completed.response.status = "cancelled"
    _install_fake_responses_stream(client, [_responses_text_delta_event("Here is"), completed])

    events = [event async for event in client.streaming_response(MESSAGES, {})]
    assert events[-1]["finish_reason"] == "unknown"


@pytest.mark.asyncio
@pytest.mark.parametrize("case", CHAT_STREAM_CASES, ids=[case.client_type for case in CHAT_STREAM_CASES])
async def test_chat_clients_skip_keepalive_heartbeats(case: StreamCase):
    client = _create_auto_client(case)
    assert type(client._client).__name__ == case.expected_client  # noqa: SLF001
    _install_fake_chat_stream(
        client,
        [
            _chat_keepalive_chunk(1),
            _chat_text_chunk("Here is"),
            _chat_keepalive_chunk(2),
            _chat_text_chunk(" the memo."),
            _chat_stop_chunk(),
            _chat_keepalive_chunk(3),
        ],
    )

    events = [event async for event in client.streaming_response(MESSAGES, {})]
    assert_stream_grammar(events)
    assert _collected_texts(events) == ["Here is", " the memo."]
    assert events[-1]["finish_reason"] == "stop"


@pytest.mark.asyncio
@pytest.mark.parametrize("case", MESSAGES_STREAM_CASES, ids=[case.client_type for case in MESSAGES_STREAM_CASES])
async def test_messages_clients_skip_ping_heartbeats(case: StreamCase):
    client = _create_auto_client(case)
    assert type(client._client).__name__ == case.expected_client  # noqa: SLF001
    _install_fake_messages_stream(
        client,
        [
            _messages_ping_event(),
            _messages_start_event(),
            _messages_text_delta_event("Here is"),
            _messages_ping_event(),
            _messages_text_delta_event(" the memo."),
            _messages_stop_event(),
            _messages_ping_event(),
        ],
    )

    events = [event async for event in client.streaming_response(MESSAGES, {})]
    assert_stream_grammar(events)
    assert _collected_texts(events) == ["Here is", " the memo."]
    assert events[-1]["finish_reason"] == "stop"


@pytest.mark.asyncio
@pytest.mark.parametrize("case", MESSAGES_STREAM_CASES, ids=[case.client_type for case in MESSAGES_STREAM_CASES])
async def test_messages_clients_skip_foreign_gateway_events(case: StreamCase):
    client = _create_auto_client(case)
    _install_fake_messages_stream(
        client,
        [
            _messages_start_event(),
            # the Responses-protocol spelling, injected into a Messages stream
            _responses_keepalive_event(1),
            _messages_text_delta_event("Here is"),
            _foreign_heartbeat_event(),
            _messages_text_delta_event(" the memo."),
            _messages_stop_event(),
        ],
    )

    events = [event async for event in client.streaming_response(MESSAGES, {})]
    assert_stream_grammar(events)
    assert _collected_texts(events) == ["Here is", " the memo."]
    assert events[-1]["finish_reason"] == "stop"


@pytest.mark.asyncio
@pytest.mark.parametrize("event_factory", UNKNOWN_MESSAGES_EVENTS, ids=UNKNOWN_EVENT_IDS)
@pytest.mark.parametrize("case", MESSAGES_STREAM_CASES, ids=[case.client_type for case in MESSAGES_STREAM_CASES])
async def test_messages_clients_skip_unknown_events(case: StreamCase, event_factory: Callable[[], object]):
    client = _create_auto_client(case)
    assert client.transform_model_output_to_uni_event(event_factory()) == EMPTY_EVENT
    _install_fake_messages_stream(
        client,
        [event_factory(), *[_messages_start_event(), _messages_text_delta_event("Here is"), _messages_stop_event()]],
    )

    events = [event async for event in client.streaming_response(MESSAGES, {})]
    assert_stream_grammar(events)
    assert _collected_texts(events) == ["Here is"]
    assert events[-1]["finish_reason"] == "stop"


@pytest.mark.asyncio
@pytest.mark.parametrize("event_factory", UNKNOWN_MESSAGES_EVENTS, ids=UNKNOWN_EVENT_IDS)
@pytest.mark.parametrize("case", MESSAGES_STREAM_CASES, ids=[case.client_type for case in MESSAGES_STREAM_CASES])
async def test_messages_clients_reject_unknown_events_in_debug_mode(
    case: StreamCase, event_factory: Callable[[], object], monkeypatch
):
    monkeypatch.setenv("MMSP_DEBUG", "1")
    client = _create_auto_client(case)
    _install_fake_messages_stream(
        client,
        [event_factory(), *[_messages_start_event(), _messages_text_delta_event("Here is"), _messages_stop_event()]],
    )

    with pytest.raises(UnknownEventError, match="does not recognize the event") as exc_info:
        async for _event in client.streaming_response(MESSAGES, {}):
            pass

    assert isinstance(exc_info.value, ValueError)
    assert exc_info.value.client == case.expected_client


@pytest.mark.asyncio
@pytest.mark.parametrize("case", GEMINI_STREAM_CASES, ids=[case.client_type for case in GEMINI_STREAM_CASES])
async def test_gemini_client_skips_keepalive_heartbeats(case: StreamCase):
    client = _create_auto_client(case)
    assert type(client._client).__name__ == case.expected_client  # noqa: SLF001
    _install_fake_gemini_stream(
        client,
        [
            _gemini_keepalive_event(),
            _gemini_text_delta_event("Here is"),
            _gemini_keepalive_event(),
            _gemini_text_delta_event(" the memo."),
            _gemini_completed_event(),
            _gemini_keepalive_event(),
        ],
    )

    events = [event async for event in client.streaming_response(MESSAGES, {})]
    assert_stream_grammar(events)
    assert _collected_texts(events) == ["Here is", " the memo."]
    # a heartbeat must not surface as an event of its own: two text deltas, their done item, the stop
    assert len(events) == 4
    assert events[-1]["finish_reason"] == "stop"


@pytest.mark.asyncio
@pytest.mark.parametrize("case", GEMINI_STREAM_CASES, ids=[case.client_type for case in GEMINI_STREAM_CASES])
async def test_gemini_client_skips_unknown_deltas(case: StreamCase):
    client = _create_auto_client(case)
    assert client.transform_model_output_to_uni_event(_gemini_unknown_delta_event()) == EMPTY_EVENT
    _install_fake_gemini_stream(
        client,
        [_gemini_unknown_delta_event(), _gemini_text_delta_event("Here is"), _gemini_completed_event()],
    )

    events = [event async for event in client.streaming_response(MESSAGES, {})]
    assert_stream_grammar(events)
    assert _collected_texts(events) == ["Here is"]
    assert events[-1]["finish_reason"] == "stop"


@pytest.mark.asyncio
@pytest.mark.parametrize("case", GEMINI_STREAM_CASES, ids=[case.client_type for case in GEMINI_STREAM_CASES])
async def test_gemini_client_rejects_unknown_deltas_in_debug_mode(case: StreamCase, monkeypatch):
    monkeypatch.setenv("MMSP_DEBUG", "1")
    client = _create_auto_client(case)
    _install_fake_gemini_stream(client, [_gemini_unknown_delta_event(), _gemini_completed_event()])

    with pytest.raises(UnknownEventError, match="does not recognize the event") as exc_info:
        async for _event in client.streaming_response(MESSAGES, {}):
            pass

    assert isinstance(exc_info.value, ValueError)
    assert exc_info.value.client == case.expected_client


@pytest.mark.asyncio
@pytest.mark.parametrize("case", GEMINI_STREAM_CASES, ids=[case.client_type for case in GEMINI_STREAM_CASES])
async def test_gemini_client_raises_provider_error_events(case: StreamCase):
    client = _create_auto_client(case)
    _install_fake_gemini_stream(
        client, [_gemini_text_delta_event("Here is"), _gemini_error_event(), _gemini_completed_event("failed")]
    )

    with pytest.raises(
        ProviderStreamError,
        match="Gemini stream error gateway_timeout: Deadline expired before operation could complete.",
    ) as exc_info:
        async for _event in client.streaming_response(MESSAGES, {}):
            pass

    assert isinstance(exc_info.value, RuntimeError)
    assert exc_info.value.code == "gateway_timeout"


@pytest.mark.asyncio
@pytest.mark.parametrize("case", GEMINI_STREAM_CASES, ids=[case.client_type for case in GEMINI_STREAM_CASES])
async def test_gemini_client_streams_every_image_as_an_item_and_audio_chunks_as_one(case: StreamCase):
    def data(text: str) -> str:
        return base64.b64encode(text.encode()).decode()

    client = _create_auto_client(case)
    _install_fake_gemini_stream(
        client,
        [
            # an image model's thought summary showing two drafts in a row, closed by its signature
            _gemini_delta_event(
                0,
                SimpleNamespace(
                    type="thought_summary",
                    content=SimpleNamespace(type="image", data=data("draft 1"), mime_type="image/png"),
                ),
            ),
            _gemini_delta_event(
                0,
                SimpleNamespace(
                    type="thought_summary",
                    content=SimpleNamespace(type="image", data=data("draft 2"), mime_type="image/png"),
                ),
            ),
            _gemini_delta_event(0, SimpleNamespace(type="thought_signature", signature="sig-1")),
            SimpleNamespace(event_type="step.stop", index=0),
            # two images in a row in the model's output
            _gemini_delta_event(1, SimpleNamespace(type="image", data=data("image 1"), mime_type="image/png")),
            _gemini_delta_event(1, SimpleNamespace(type="image", data=data("image 2"), mime_type="image/png")),
            SimpleNamespace(event_type="step.stop", index=1),
            # speech a TTS model streams in chunks
            _gemini_delta_event(
                2,
                SimpleNamespace(
                    type="audio", data=data("pcm 1"), mime_type="audio/l16", sample_rate=24000, channels=1
                ),
            ),
            _gemini_delta_event(
                2,
                SimpleNamespace(
                    type="audio", data=data("pcm 2"), mime_type="audio/l16", sample_rate=24000, channels=1
                ),
            ),
            SimpleNamespace(event_type="step.stop", index=2),
            _gemini_completed_event(),
        ],
    )

    events = [event async for event in client.streaming_response(MESSAGES, {})]
    assert_stream_grammar(events)
    assert [item for event in events for item in event["content_items"] if item["type"].endswith(".done")] == [
        {"type": "inline_thinking.done", "data": b"draft 1", "mime_type": "image/png"},
        {
            "type": "inline_thinking.done",
            "data": b"draft 2",
            "mime_type": "image/png",
            "fidelity": {"signature": "sig-1"},
        },
        {"type": "inline_data.done", "data": b"image 1", "mime_type": "image/png"},
        {"type": "inline_data.done", "data": b"image 2", "mime_type": "image/png"},
        {"type": "inline_data.done", "data": b"pcm 1pcm 2", "mime_type": "audio/l16; rate=24000; channels=1"},
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize("case", GEMINI_STREAM_CASES, ids=[case.client_type for case in GEMINI_STREAM_CASES])
async def test_gemini_client_labels_audio_deltas_without_a_mime_type_as_l16(case: StreamCase):
    def audio(text: str) -> object:
        # the audio delta as the API streams it since 2026-11-02: no mime_type, which the SDK
        # leaves None
        return SimpleNamespace(
            type="audio", data=base64.b64encode(text.encode()).decode(), mime_type=None, sample_rate=24000, channels=1
        )

    client = _create_auto_client(case)
    _install_fake_gemini_stream(
        client,
        [
            SimpleNamespace(event_type="step.start", index=0, step=SimpleNamespace(type="model_output")),
            _gemini_delta_event(0, audio("pcm 1")),
            _gemini_delta_event(0, audio("pcm 2")),
            SimpleNamespace(event_type="step.stop", index=0),
            _gemini_completed_event(),
        ],
    )

    events = [event async for event in client.streaming_response(MESSAGES, {})]
    assert_stream_grammar(events)
    items = [item for event in events for item in event["content_items"]]
    assert items == [
        {"type": "inline_data.delta", "data": b"pcm 1", "mime_type": "audio/l16; rate=24000; channels=1"},
        {"type": "inline_data.delta", "data": b"pcm 2", "mime_type": "audio/l16; rate=24000; channels=1"},
        {"type": "inline_data.done", "data": b"pcm 1pcm 2", "mime_type": "audio/l16; rate=24000; channels=1"},
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize("case", GEMINI_STREAM_CASES, ids=[case.client_type for case in GEMINI_STREAM_CASES])
async def test_gemini_client_streams_every_video_as_an_item_and_a_video_uri_as_text(case: StreamCase):
    uri = "https://generativelanguage.googleapis.com/v1beta/files/abc123:download?alt=media"

    def video(text: str, mime_type: str | None) -> object:
        # Gemini Omni's whole MP4 in one delta, as the SDK parses it
        return SimpleNamespace(
            type="video", data=base64.b64encode(text.encode()).decode(), mime_type=mime_type, uri=None
        )

    client = _create_auto_client(case)
    _install_fake_gemini_stream(
        client,
        [
            SimpleNamespace(event_type="step.start", index=1, step=SimpleNamespace(type="model_output")),
            _gemini_delta_event(1, video("mp4 1", "video/mp4")),
            # a second video under the same step is an item of its own; one without a MIME type is an MP4
            _gemini_delta_event(1, video("mp4 2", None)),
            SimpleNamespace(event_type="step.stop", index=1),
            # a video delivered by URI goes out as its URI
            _gemini_delta_event(2, SimpleNamespace(type="video", data=None, mime_type="video/mp4", uri=uri)),
            SimpleNamespace(event_type="step.stop", index=2),
            _gemini_completed_event(),
        ],
    )

    events = [event async for event in client.streaming_response(MESSAGES, {})]
    assert_stream_grammar(events)
    assert [item for event in events for item in event["content_items"] if item["type"].endswith(".done")] == [
        {"type": "inline_data.done", "data": b"mp4 1", "mime_type": "video/mp4"},
        {"type": "inline_data.done", "data": b"mp4 2", "mime_type": "video/mp4"},
        {"type": "text.done", "text": uri},
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "case", GENERATE_CONTENT_STREAM_CASES, ids=[case.client_type for case in GENERATE_CONTENT_STREAM_CASES]
)
async def test_generate_content_client_skips_keepalive_heartbeats(case: StreamCase):
    client = _create_auto_client(case)
    assert type(client._client).__name__ == case.expected_client  # noqa: SLF001
    _install_fake_generate_content_stream(
        client,
        [
            _generate_content_keepalive_chunk(),
            _generate_content_text_chunk("Here is"),
            _generate_content_keepalive_chunk(),
            _generate_content_text_chunk(" the memo."),
            _generate_content_stop_chunk(),
            _generate_content_keepalive_chunk(),
        ],
    )

    events = [event async for event in client.streaming_response(MESSAGES, {})]
    assert_stream_grammar(events)
    assert _collected_texts(events) == ["Here is", " the memo."]
    # a heartbeat must not surface as an event of its own: two text deltas, their done item, the stop
    assert len(events) == 4
    assert events[-1]["finish_reason"] == "stop"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "case", GENERATE_CONTENT_STREAM_CASES, ids=[case.client_type for case in GENERATE_CONTENT_STREAM_CASES]
)
async def test_generate_content_client_skips_unknown_parts(case: StreamCase):
    client = _create_auto_client(case)
    assert client.transform_model_output_to_uni_event(_generate_content_unknown_part_chunk()) == EMPTY_EVENT
    _install_fake_generate_content_stream(
        client,
        [
            _generate_content_unknown_part_chunk(),
            _generate_content_text_chunk("Here is"),
            _generate_content_stop_chunk(),
        ],
    )

    events = [event async for event in client.streaming_response(MESSAGES, {})]
    assert_stream_grammar(events)
    assert _collected_texts(events) == ["Here is"]
    assert events[-1]["finish_reason"] == "stop"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "case", GENERATE_CONTENT_STREAM_CASES, ids=[case.client_type for case in GENERATE_CONTENT_STREAM_CASES]
)
async def test_generate_content_client_rejects_unknown_parts_in_debug_mode(case: StreamCase, monkeypatch):
    monkeypatch.setenv("MMSP_DEBUG", "1")
    client = _create_auto_client(case)
    _install_fake_generate_content_stream(
        client, [_generate_content_unknown_part_chunk(), _generate_content_stop_chunk()]
    )

    with pytest.raises(UnknownEventError, match="does not recognize the event") as exc_info:
        async for _event in client.streaming_response(MESSAGES, {}):
            pass

    assert isinstance(exc_info.value, ValueError)
    assert exc_info.value.client == case.expected_client


# Every client, driven over a stream opening with an ignorable event of its own protocol.
IGNORABLE_EVENT_CASES = [
    *[
        (
            case,
            _install_fake_responses_stream,
            [_responses_keepalive_event(1), _responses_text_delta_event("Here is"), _responses_completed_event()],
        )
        for case in RESPONSES_STREAM_CASES
    ],
    *[
        (case, _install_fake_chat_stream, [_chat_keepalive_chunk(1), _chat_text_chunk("Here is"), _chat_stop_chunk()])
        for case in CHAT_STREAM_CASES
    ],
    *[
        (
            case,
            _install_fake_messages_stream,
            [
                _messages_ping_event(),
                _messages_start_event(),
                _messages_text_delta_event("Here is"),
                _messages_stop_event(),
            ],
        )
        for case in MESSAGES_STREAM_CASES
    ],
    *[
        (
            case,
            _install_fake_gemini_stream,
            [_gemini_status_update_event(), _gemini_text_delta_event("Here is"), _gemini_completed_event()],
        )
        for case in GEMINI_STREAM_CASES
    ],
    *[
        (
            case,
            _install_fake_generate_content_stream,
            [
                _generate_content_keepalive_chunk(),
                _generate_content_text_chunk("Here is"),
                _generate_content_stop_chunk(),
            ],
        )
        for case in GENERATE_CONTENT_STREAM_CASES
    ],
]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("case", "installer", "stream"),
    IGNORABLE_EVENT_CASES,
    ids=[case.client_type for case, _installer, _stream in IGNORABLE_EVENT_CASES],
)
async def test_clients_turn_ignorable_events_into_empty_events(
    case: StreamCase, installer: Callable[[AutoLLMClient, list[object]], None], stream: list[object], monkeypatch
):
    # with the debug guard on, an event the client did not know would raise instead of passing
    monkeypatch.setenv("MMSP_DEBUG", "1")
    client = _create_auto_client(case)
    assert client.transform_model_output_to_uni_event(stream[0]) == EMPTY_EVENT
    installer(client, stream)

    events = [event async for event in client.streaming_response(MESSAGES, {})]
    assert_stream_grammar(events)
    assert _collected_texts(events) == ["Here is"]


def _responses_stream_reporting(usage: object) -> list[object]:
    completed = _responses_completed_event()
    completed.response.usage = usage
    return [_responses_text_delta_event("Here is"), completed]


def _chat_stream_reporting(usage: object) -> list[object]:
    stop = _chat_stop_chunk()
    stop.usage = usage
    return [_chat_text_chunk("Here is"), stop]


def _messages_stream_reporting(start_usage: object, stop_usage: object) -> list[object]:
    start = _messages_start_event()
    start.message.usage = start_usage
    stop = _messages_stop_event()
    stop.usage = stop_usage
    return [start, _messages_text_delta_event("Here is"), stop]


def _gemini_stream_reporting(usage: object) -> list[object]:
    completed = _gemini_completed_event()
    completed.interaction.usage = usage
    return [_gemini_text_delta_event("Here is"), completed]


def _generate_content_stream_reporting(usage: object) -> list[object]:
    stop = _generate_content_stop_chunk()
    stop.usage_metadata = usage
    return [_generate_content_text_chunk("Here is"), stop]


ZERO_USAGE = {
    "cached_tokens": text_counts(0),
    "prompt_tokens": text_counts(0),
    "thoughts_tokens": text_counts(0),
    "response_tokens": text_counts(0),
}

# Every client over a stream whose usage sends each count as 0, then over one leaving out each count the
# provider may leave out: a count is reported as sent, 0 included, and a count not sent is None.
USAGE_CASES = [
    *[
        pytest.param(
            case,
            _install_fake_responses_stream,
            _responses_stream_reporting(
                SimpleNamespace(
                    input_tokens=0,
                    output_tokens=0,
                    input_tokens_details=SimpleNamespace(cached_tokens=0),
                    output_tokens_details=SimpleNamespace(reasoning_tokens=0),
                )
            ),
            ZERO_USAGE,
            id=f"{case.client_type}-zero",
        )
        for case in RESPONSES_STREAM_CASES
    ],
    *[
        pytest.param(
            case,
            _install_fake_responses_stream,
            _responses_stream_reporting(
                SimpleNamespace(input_tokens=2, output_tokens=3, input_tokens_details=None, output_tokens_details=None)
            ),
            {
                "cached_tokens": None,
                "prompt_tokens": text_counts(2),
                "thoughts_tokens": None,
                "response_tokens": text_counts(3),
            },
            id=f"{case.client_type}-absent",
        )
        # OpenAI always sends the detail blocks, and OpenAIOfficialClient reads them as sent
        for case in RESPONSES_STREAM_CASES
        if case.client_type != "openai-official"
    ],
    *[
        pytest.param(
            case,
            _install_fake_chat_stream,
            _chat_stream_reporting(
                SimpleNamespace(
                    prompt_tokens=0,
                    completion_tokens=0,
                    prompt_tokens_details=SimpleNamespace(cached_tokens=0),
                    completion_tokens_details=SimpleNamespace(reasoning_tokens=0),
                )
            ),
            ZERO_USAGE,
            id=f"{case.client_type}-zero",
        )
        for case in CHAT_STREAM_CASES
    ],
    *[
        pytest.param(
            case,
            _install_fake_chat_stream,
            _chat_stream_reporting(
                SimpleNamespace(
                    prompt_tokens=2, completion_tokens=3, prompt_tokens_details=None, completion_tokens_details=None
                )
            ),
            {
                "cached_tokens": None,
                "prompt_tokens": text_counts(2),
                "thoughts_tokens": None,
                "response_tokens": text_counts(3),
            },
            id=f"{case.client_type}-absent",
        )
        for case in CHAT_STREAM_CASES
    ],
    *[
        pytest.param(
            case,
            _install_fake_messages_stream,
            _messages_stream_reporting(
                SimpleNamespace(input_tokens=0, cache_creation_input_tokens=0, cache_read_input_tokens=0),
                SimpleNamespace(
                    input_tokens=0,
                    cache_creation_input_tokens=0,
                    cache_read_input_tokens=0,
                    output_tokens=0,
                    output_tokens_details=None,
                ),
            ),
            # the Messages usage carries no thinking count
            {
                "cached_tokens": text_counts(0),
                "prompt_tokens": text_counts(0),
                "thoughts_tokens": None,
                "response_tokens": text_counts(0),
            },
            id=f"{case.client_type}-zero",
        )
        for case in MESSAGES_STREAM_CASES
    ],
    *[
        pytest.param(
            case,
            _install_fake_messages_stream,
            _messages_stream_reporting(
                SimpleNamespace(input_tokens=2, cache_creation_input_tokens=None, cache_read_input_tokens=None),
                SimpleNamespace(
                    input_tokens=2,
                    cache_creation_input_tokens=None,
                    cache_read_input_tokens=None,
                    output_tokens=3,
                    output_tokens_details=None,
                ),
            ),
            {
                "cached_tokens": None,
                "prompt_tokens": text_counts(2),
                "thoughts_tokens": None,
                "response_tokens": text_counts(3),
            },
            id=f"{case.client_type}-absent",
        )
        for case in MESSAGES_STREAM_CASES
    ],
    *[
        pytest.param(
            case,
            _install_fake_gemini_stream,
            _gemini_stream_reporting(
                interactions.Usage(
                    total_input_tokens=0,
                    total_cached_tokens=0,
                    total_thought_tokens=0,
                    total_output_tokens=0,
                    output_tokens_by_modality=None,
                )
            ),
            ZERO_USAGE,
            id=f"{case.client_type}-zero",
        )
        for case in GEMINI_STREAM_CASES
    ],
    *[
        pytest.param(
            case,
            _install_fake_gemini_stream,
            _gemini_stream_reporting(
                interactions.Usage(
                    total_input_tokens=None,
                    total_cached_tokens=None,
                    total_thought_tokens=None,
                    total_output_tokens=None,
                    output_tokens_by_modality=None,
                )
            ),
            {"cached_tokens": None, "prompt_tokens": None, "thoughts_tokens": None, "response_tokens": None},
            id=f"{case.client_type}-absent",
        )
        for case in GEMINI_STREAM_CASES
    ],
    *[
        pytest.param(
            case,
            _install_fake_generate_content_stream,
            _generate_content_stream_reporting(
                genai_types.GenerateContentResponseUsageMetadata(
                    prompt_token_count=0,
                    cached_content_token_count=0,
                    thoughts_token_count=0,
                    candidates_token_count=0,
                    candidates_tokens_details=None,
                )
            ),
            ZERO_USAGE,
            id=f"{case.client_type}-zero",
        )
        for case in GENERATE_CONTENT_STREAM_CASES
    ],
    *[
        pytest.param(
            case,
            _install_fake_generate_content_stream,
            _generate_content_stream_reporting(
                genai_types.GenerateContentResponseUsageMetadata(
                    prompt_token_count=2,
                    cached_content_token_count=None,
                    thoughts_token_count=None,
                    candidates_token_count=None,
                    candidates_tokens_details=None,
                )
            ),
            {"cached_tokens": None, "prompt_tokens": text_counts(2), "thoughts_tokens": None, "response_tokens": None},
            id=f"{case.client_type}-absent",
        )
        for case in GENERATE_CONTENT_STREAM_CASES
    ],
]


@pytest.mark.asyncio
@pytest.mark.parametrize(("case", "installer", "stream", "usage_metadata"), USAGE_CASES)
async def test_clients_report_each_count_as_sent_and_a_count_not_sent_as_none(
    case: StreamCase,
    installer: Callable[[AutoLLMClient, list[object]], None],
    stream: list[object],
    usage_metadata: dict[str, int | None],
):
    client = _create_auto_client(case)
    installer(client, stream)

    events = [event async for event in client.streaming_response(MESSAGES, {})]
    assert_stream_grammar(events)
    assert events[-1]["usage_metadata"] == usage_metadata


# The streams each endpoint a registry row routes to was seen sending, every one replayed through
# each client that reads that endpoint's protocol; a fixture's source says whether it was captured,
# documented or synthesized
STREAM_FIXTURES = json.loads(
    (Path(__file__).resolve().parents[2] / ".github/ci/stream-fixtures.json").read_text(encoding="utf-8")
)["fixtures"]
STREAM_FIXTURE_CASES = [
    (fixture, client_type) for fixture in STREAM_FIXTURES for client_type in fixture["client_types"]
]


def _sdk_event(protocol: str, event: dict) -> object:
    # each SDK builds a stream event from its JSON with construct_type, which keeps the fields it does
    # not declare, so the client reads the event as it would from the wire
    if protocol == "responses":
        return openai_construct_type(type_=ResponseStreamEvent, value=copy.deepcopy(event))
    if protocol == "chat":
        return openai_construct_type(type_=ChatCompletionChunk, value=copy.deepcopy(event))
    return anthropic_construct_type(type_=BetaRawMessageStreamEvent, value=copy.deepcopy(event))


def _done_item_summary(events: list[dict]) -> list[list[str]]:
    summary = []
    for event in events:
        for item in event["content_items"]:
            if item["type"] == "thinking.done":
                summary.append(["thinking", item["thinking"]])
            elif item["type"] == "text.done":
                summary.append(["text", item["text"]])
            elif item["type"] == "tool_call.done":
                summary.append(["tool_call", item["name"], item["arguments"]])
    return summary


def _install_fixture_stream(client: AutoLLMClient, fixture: dict) -> None:
    events = [_sdk_event(fixture["protocol"], event) for event in fixture["events"]]
    endpoint = _FakeCreateEndpoint(events)
    if fixture["protocol"] == "responses":
        fake = SimpleNamespace(base_url=fixture["base_url"], responses=endpoint)
    elif fixture["protocol"] == "chat":
        fake = SimpleNamespace(base_url=fixture["base_url"], chat=SimpleNamespace(completions=endpoint))
    else:
        fake = SimpleNamespace(base_url=fixture["base_url"], beta=SimpleNamespace(messages=endpoint))
    client._client._client = fake  # noqa: SLF001


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("fixture", "client_type"),
    STREAM_FIXTURE_CASES,
    ids=[f"{client_type}-{fixture['name']}" for fixture, client_type in STREAM_FIXTURE_CASES],
)
async def test_clients_map_or_deliberately_ignore_every_recorded_upstream_event(
    fixture: dict, client_type: str, monkeypatch: pytest.MonkeyPatch
):
    # a debug run raises on any event, item or field the client neither maps nor lists as ignored
    monkeypatch.setenv("MMSP_DEBUG", "1")
    client = AutoLLMClient(
        model=fixture["model"], api_key="test-key", client_type=client_type, base_url=fixture["base_url"]
    )
    _install_fixture_stream(client, fixture)

    streamed = [event async for event in client.streaming_response(MESSAGES, {})]

    assert_stream_grammar(streamed)
    assert _done_item_summary(streamed) == fixture["expected"]["items"]
    assert streamed[-1]["finish_reason"] == fixture["expected"]["finish_reason"]
    assert streamed[-1]["usage_metadata"] == fixture["expected"]["usage_metadata"]


# A content-bearing shape inside each protocol that no client maps: an item of a built-in tool, a
# block of a server tool, a citations delta, an image field
UNMAPPED_CONTENT = [
    (
        "responses-item",
        "responses",
        RESPONSES_STREAM_CASES,
        {
            "type": "response.output_item.added",
            "output_index": 0,
            "item": {"id": "ws_1", "type": "web_search_call", "status": "in_progress"},
        },
    ),
    (
        "chat-delta-field",
        "chat",
        CHAT_STREAM_CASES,
        {
            "id": "chatcmpl-1",
            "object": "chat.completion.chunk",
            "choices": [
                {
                    "index": 0,
                    # OpenRouter's image output, as llmsdk_docs/openrouter_media records it
                    "delta": {
                        "role": "assistant",
                        "content": "",
                        "images": [{"type": "image_url", "image_url": {"url": "data:image/png;base64,iVBORw0KGgo="}}],
                    },
                    "finish_reason": None,
                }
            ],
        },
    ),
    (
        "messages-block",
        "messages",
        MESSAGES_STREAM_CASES,
        {
            "type": "content_block_start",
            "index": 0,
            "content_block": {"type": "server_tool_use", "id": "srvtoolu_1", "name": "web_search", "input": {}},
        },
    ),
    (
        "messages-delta",
        "messages",
        MESSAGES_STREAM_CASES,
        {
            "type": "content_block_delta",
            "index": 0,
            "delta": {"type": "citations_delta", "citation": {"type": "char_location", "cited_text": "Paris"}},
        },
    ),
]
UNMAPPED_CONTENT_CASES = [
    (protocol, case, wire_event) for _label, protocol, cases, wire_event in UNMAPPED_CONTENT for case in cases
]
UNMAPPED_CONTENT_IDS = [f"{case.client_type}-{label}" for label, _p, cases, _e in UNMAPPED_CONTENT for case in cases]


@pytest.mark.parametrize(("protocol", "case", "wire_event"), UNMAPPED_CONTENT_CASES, ids=UNMAPPED_CONTENT_IDS)
def test_clients_skip_unmapped_content_inside_a_known_event(protocol: str, case: StreamCase, wire_event: dict):
    client = _create_auto_client(case)
    assert client.transform_model_output_to_uni_event(_sdk_event(protocol, wire_event)) == EMPTY_EVENT


@pytest.mark.parametrize(("protocol", "case", "wire_event"), UNMAPPED_CONTENT_CASES, ids=UNMAPPED_CONTENT_IDS)
def test_clients_reject_unmapped_content_inside_a_known_event_with_mmsp_debug_set(
    protocol: str, case: StreamCase, wire_event: dict, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setenv("MMSP_DEBUG", "1")
    client = _create_auto_client(case)
    with pytest.raises(UnknownEventError):
        client.transform_model_output_to_uni_event(_sdk_event(protocol, wire_event))


# MMSP-RFC-0013: without MMSP_DEBUG a skipped unknown event is reported, not raised


# the wire type, then the unknown item, block or delta type, or field, each case names
UNMAPPED_CONTENT_EVENT_TYPES = {
    ("responses", "response.output_item.added"): "response.output_item.added/web_search_call",
    ("chat", None): "chat.completion.chunk/images",
    ("messages", "content_block_start"): "content_block_start/server_tool_use",
    ("messages", "content_block_delta"): "content_block_delta/citations_delta",
}


def _reporting_client(case: StreamCase, reports: list[UnknownEventError]) -> AutoLLMClient:
    return AutoLLMClient(
        model=case.model, api_key="test-key", client_type=case.client_type, on_unknown_event=reports.append
    )


@pytest.mark.parametrize(("protocol", "case", "wire_event"), UNMAPPED_CONTENT_CASES, ids=UNMAPPED_CONTENT_IDS)
def test_clients_report_unmapped_content_they_skip_to_on_unknown_event(
    protocol: str, case: StreamCase, wire_event: dict, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.delenv("MMSP_DEBUG", raising=False)
    reports: list[UnknownEventError] = []
    client = _reporting_client(case, reports)

    assert client.transform_model_output_to_uni_event(_sdk_event(protocol, wire_event)) == EMPTY_EVENT
    assert len(reports) == 1
    assert isinstance(reports[0], UnknownEventError)
    assert reports[0].client == case.expected_client
    assert reports[0].event_type == UNMAPPED_CONTENT_EVENT_TYPES[protocol, wire_event.get("type")]
    assert "does not recognize the event" in str(reports[0])


@pytest.mark.parametrize(("protocol", "case", "wire_event"), UNMAPPED_CONTENT_CASES, ids=UNMAPPED_CONTENT_IDS)
def test_clients_raise_instead_of_reporting_with_mmsp_debug_set(
    protocol: str, case: StreamCase, wire_event: dict, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setenv("MMSP_DEBUG", "1")
    reports: list[UnknownEventError] = []
    client = _reporting_client(case, reports)

    with pytest.raises(UnknownEventError):
        client.transform_model_output_to_uni_event(_sdk_event(protocol, wire_event))
    assert reports == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("fixture", "client_type"),
    STREAM_FIXTURE_CASES,
    ids=[f"{client_type}-{fixture['name']}" for fixture, client_type in STREAM_FIXTURE_CASES],
)
async def test_clients_report_nothing_for_a_recorded_upstream_stream(
    fixture: dict, client_type: str, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.delenv("MMSP_DEBUG", raising=False)
    reports: list[UnknownEventError] = []
    client = AutoLLMClient(
        model=fixture["model"],
        api_key="test-key",
        client_type=client_type,
        base_url=fixture["base_url"],
        on_unknown_event=reports.append,
    )
    _install_fixture_stream(client, fixture)

    streamed = [event async for event in client.streaming_response(MESSAGES, {})]

    assert reports == []
    assert _done_item_summary(streamed) == fixture["expected"]["items"]


@pytest.mark.asyncio
async def test_a_stream_keeps_its_output_when_an_unknown_event_is_reported(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("MMSP_DEBUG", raising=False)
    case = RESPONSES_STREAM_CASES[0]
    reports: list[UnknownEventError] = []
    client = _reporting_client(case, reports)
    _install_fake_responses_stream(
        client, [_responses_unknown_event(), _responses_text_delta_event("Here is"), _responses_completed_event()]
    )

    streamed = [event async for event in client.streaming_response(MESSAGES, {})]

    assert_stream_grammar(streamed)
    assert _collected_texts(streamed) == ["Here is"]
    assert streamed[-1]["finish_reason"] == "stop"
    assert [report.client for report in reports] == [case.expected_client]


@pytest.mark.asyncio
async def test_an_error_raised_by_on_unknown_event_reaches_the_stream_consumer(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("MMSP_DEBUG", raising=False)
    case = RESPONSES_STREAM_CASES[0]

    def reject(report: UnknownEventError) -> None:
        raise RuntimeError(f"stopped on {report.client}")

    client = AutoLLMClient(model=case.model, api_key="test-key", client_type=case.client_type, on_unknown_event=reject)
    _install_fake_responses_stream(
        client, [_responses_unknown_event(), _responses_text_delta_event("Here is"), _responses_completed_event()]
    )

    with pytest.raises(RuntimeError, match=f"stopped on {case.expected_client}"):
        [event async for event in client.streaming_response(MESSAGES, {})]


@pytest.mark.parametrize(("protocol", "case", "wire_event"), UNMAPPED_CONTENT_CASES, ids=UNMAPPED_CONTENT_IDS)
def test_clients_log_unmapped_content_they_skip_at_debug_on_the_mmsp_logger(
    protocol: str,
    case: StreamCase,
    wire_event: dict,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
):
    monkeypatch.delenv("MMSP_DEBUG", raising=False)
    client = _create_auto_client(case)

    with caplog.at_level(logging.DEBUG, logger="mmsp"):
        client.transform_model_output_to_uni_event(_sdk_event(protocol, wire_event))

    [record] = caplog.records
    assert record.name == "mmsp"
    assert record.levelno == logging.DEBUG
    assert record.getMessage().startswith(f"{case.expected_client} does not recognize the event")


@pytest.mark.parametrize(("protocol", "case", "wire_event"), UNMAPPED_CONTENT_CASES, ids=UNMAPPED_CONTENT_IDS)
def test_clients_log_nothing_while_the_mmsp_logger_is_unconfigured(
    protocol: str,
    case: StreamCase,
    wire_event: dict,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
):
    monkeypatch.delenv("MMSP_DEBUG", raising=False)
    client = _create_auto_client(case)

    with caplog.at_level(logging.WARNING):
        client.transform_model_output_to_uni_event(_sdk_event(protocol, wire_event))

    assert caplog.records == []


def _counts(text: int, **others: int) -> dict[str, int]:
    """One usage bucket: text plus the named modalities, every other key 0."""
    return {**text_counts(text), **others}


def _modality_tokens(entries: list[tuple[str, int]]) -> list[interactions.ModalityTokens]:
    return [interactions.ModalityTokens(modality=modality, tokens=tokens) for modality, tokens in entries]


def _modality_token_counts(entries: list[tuple[str, int]]) -> list[genai_types.ModalityTokenCount]:
    return [genai_types.ModalityTokenCount(modality=modality, token_count=tokens) for modality, tokens in entries]


# The usage of media answers as the live APIs reported it (api_captures/, 2026-11-06 and 2026-11-28), and of input
# served partly from cache, with each count split by the modality details beside it (MMSP-RFC-0012 §3): the image,
# video or audio tokens in their own keys, the rest in text, the thoughts as text, and each grounding query a tool
# call.
_INTERACTIONS_MODALITY_CASES = [
    # Nano Banana streamed with thought summaries: total_output_tokens leaves the image out
    (
        "image-left-out",
        interactions.Usage(
            total_input_tokens=25,
            total_cached_tokens=0,
            total_thought_tokens=898,
            total_output_tokens=193,
            output_tokens_by_modality=_modality_tokens([("image", 1120)]),
        ),
        {
            "cached_tokens": _counts(0),
            "prompt_tokens": _counts(25),
            "thoughts_tokens": _counts(898),
            "response_tokens": _counts(193, image=1120),
        },
    ),
    (
        "image",
        interactions.Usage(
            total_input_tokens=25,
            total_cached_tokens=0,
            total_thought_tokens=0,
            total_output_tokens=1253,
            output_tokens_by_modality=_modality_tokens([("image", 1120)]),
        ),
        {
            "cached_tokens": _counts(0),
            "prompt_tokens": _counts(25),
            "thoughts_tokens": _counts(0),
            "response_tokens": _counts(133, image=1120),
        },
    ),
    (
        "video",
        interactions.Usage(
            total_input_tokens=25,
            total_cached_tokens=0,
            total_thought_tokens=586,
            total_output_tokens=57920,
            output_tokens_by_modality=_modality_tokens([("video", 57920)]),
        ),
        {
            "cached_tokens": _counts(0),
            "prompt_tokens": _counts(25),
            "thoughts_tokens": _counts(586),
            "response_tokens": _counts(0, video=57920),
        },
    ),
    (
        "audio",
        interactions.Usage(
            total_input_tokens=25,
            total_cached_tokens=0,
            total_thought_tokens=0,
            total_output_tokens=68,
            output_tokens_by_modality=_modality_tokens([("audio", 68)]),
        ),
        {
            "cached_tokens": _counts(0),
            "prompt_tokens": _counts(25),
            "thoughts_tokens": _counts(0),
            "response_tokens": _counts(0, audio=68),
        },
    ),
    (
        "text",
        interactions.Usage(
            total_input_tokens=25,
            total_cached_tokens=0,
            total_thought_tokens=230,
            total_output_tokens=27,
            output_tokens_by_modality=_modality_tokens([("text", 27)]),
        ),
        {
            "cached_tokens": _counts(0),
            "prompt_tokens": _counts(25),
            "thoughts_tokens": _counts(230),
            "response_tokens": _counts(27),
        },
    ),
    # an image read partly from cache: the input and cached lists both count the cached image
    (
        "cached-image-input",
        interactions.Usage(
            total_input_tokens=1300,
            total_cached_tokens=1150,
            total_thought_tokens=40,
            total_output_tokens=12,
            input_tokens_by_modality=_modality_tokens([("text", 180), ("image", 1120)]),
            cached_tokens_by_modality=_modality_tokens([("text", 30), ("image", 1120)]),
        ),
        {
            "cached_tokens": _counts(30, image=1120),
            "prompt_tokens": _counts(150),
            "thoughts_tokens": _counts(40),
            "response_tokens": _counts(12),
        },
    ),
    (
        "audio-and-video-input",
        interactions.Usage(
            total_input_tokens=900,
            total_cached_tokens=0,
            total_thought_tokens=0,
            total_output_tokens=20,
            input_tokens_by_modality=_modality_tokens([("text", 10), ("audio", 290), ("video", 600)]),
        ),
        {
            "cached_tokens": _counts(0),
            "prompt_tokens": _counts(10, audio=290, video=600),
            "thoughts_tokens": _counts(0),
            "response_tokens": _counts(20),
        },
    ),
    (
        "grounding",
        interactions.Usage(
            total_input_tokens=25,
            total_cached_tokens=0,
            total_thought_tokens=0,
            total_output_tokens=27,
            grounding_tool_count=[
                interactions.GroundingToolCount(type="google_search", count=2),
                interactions.GroundingToolCount(type="google_maps", count=1),
            ],
        ),
        {
            "cached_tokens": _counts(0),
            "prompt_tokens": _counts(25),
            "thoughts_tokens": _counts(0),
            "response_tokens": _counts(27, tool=3),
        },
    ),
]

_GENERATE_CONTENT_MODALITY_CASES = [
    (
        "image",
        genai_types.GenerateContentResponseUsageMetadata(
            prompt_token_count=25,
            cached_content_token_count=0,
            thoughts_token_count=633,
            candidates_token_count=1154,
            candidates_tokens_details=_modality_token_counts([("TEXT", 34), ("IMAGE", 1120)]),
        ),
        {
            "cached_tokens": _counts(0),
            "prompt_tokens": _counts(25),
            "thoughts_tokens": _counts(633),
            "response_tokens": _counts(34, image=1120),
        },
    ),
    (
        "audio",
        genai_types.GenerateContentResponseUsageMetadata(
            prompt_token_count=25,
            cached_content_token_count=0,
            candidates_token_count=76,
            candidates_tokens_details=_modality_token_counts([("AUDIO", 76)]),
        ),
        {
            "cached_tokens": _counts(0),
            "prompt_tokens": _counts(25),
            "thoughts_tokens": None,
            "response_tokens": _counts(0, audio=76),
        },
    ),
    (
        "text",
        genai_types.GenerateContentResponseUsageMetadata(
            prompt_token_count=25,
            cached_content_token_count=0,
            thoughts_token_count=230,
            candidates_token_count=27,
            candidates_tokens_details=_modality_token_counts([("TEXT", 27)]),
        ),
        {
            "cached_tokens": _counts(0),
            "prompt_tokens": _counts(25),
            "thoughts_tokens": _counts(230),
            "response_tokens": _counts(27),
        },
    ),
    (
        "cached-image-input",
        genai_types.GenerateContentResponseUsageMetadata(
            prompt_token_count=1300,
            cached_content_token_count=1150,
            thoughts_token_count=40,
            candidates_token_count=12,
            prompt_tokens_details=_modality_token_counts([("TEXT", 180), ("IMAGE", 1120)]),
            cache_tokens_details=_modality_token_counts([("TEXT", 30), ("IMAGE", 1120)]),
        ),
        {
            "cached_tokens": _counts(30, image=1120),
            "prompt_tokens": _counts(150),
            "thoughts_tokens": _counts(40),
            "response_tokens": _counts(12),
        },
    ),
    (
        "audio-and-video-input",
        genai_types.GenerateContentResponseUsageMetadata(
            prompt_token_count=900,
            cached_content_token_count=0,
            candidates_token_count=20,
            prompt_tokens_details=_modality_token_counts([("TEXT", 10), ("AUDIO", 290), ("VIDEO", 600)]),
        ),
        {
            "cached_tokens": _counts(0),
            "prompt_tokens": _counts(10, audio=290, video=600),
            "thoughts_tokens": None,
            "response_tokens": _counts(20),
        },
    ),
]

# OpenAI details the audio of either side; OpenRouter the video of the prompt and the images of the completion. The
# cached tokens come with no modality, so they are text.
_OPENAI_CHAT_MODALITY_CASES = [
    (
        "cached-and-audio",
        SimpleNamespace(
            prompt_tokens=400,
            completion_tokens=120,
            prompt_tokens_details=SimpleNamespace(cached_tokens=100, audio_tokens=50),
            completion_tokens_details=SimpleNamespace(reasoning_tokens=10, audio_tokens=80),
        ),
        {
            "cached_tokens": _counts(100),
            "prompt_tokens": _counts(250, audio=50),
            "thoughts_tokens": _counts(10),
            "response_tokens": _counts(30, audio=80),
        },
    ),
    (
        "image-output-and-video-input",
        SimpleNamespace(
            prompt_tokens=3010,
            completion_tokens=1400,
            prompt_tokens_details=SimpleNamespace(cached_tokens=0, video_tokens=3000),
            completion_tokens_details=SimpleNamespace(reasoning_tokens=100, image_tokens=1290),
        ),
        {
            "cached_tokens": _counts(0),
            "prompt_tokens": _counts(10, video=3000),
            "thoughts_tokens": _counts(100),
            "response_tokens": _counts(10, image=1290),
        },
    ),
]

# the counts of a turn the endpoint reports as totals only: every count is text
_TOTALS_ONLY_USAGE = {
    "cached_tokens": _counts(100),
    "prompt_tokens": _counts(300),
    "thoughts_tokens": _counts(70),
    "response_tokens": _counts(50),
}

MODALITY_USAGE_CASES = [
    *[
        pytest.param(
            case,
            _install_fake_gemini_stream,
            _gemini_stream_reporting(usage),
            expected,
            id=f"{case.client_type}-{name}",
        )
        for case in GEMINI_STREAM_CASES
        for name, usage, expected in _INTERACTIONS_MODALITY_CASES
    ],
    *[
        pytest.param(
            case,
            _install_fake_generate_content_stream,
            _generate_content_stream_reporting(usage),
            expected,
            id=f"{case.client_type}-{name}",
        )
        for case in GENERATE_CONTENT_STREAM_CASES
        for name, usage, expected in _GENERATE_CONTENT_MODALITY_CASES
    ],
    *[
        pytest.param(
            case, _install_fake_chat_stream, _chat_stream_reporting(usage), expected, id=f"{case.client_type}-{name}"
        )
        for case in CHAT_STREAM_CASES
        if case.client_type == "openai-chat"
        for name, usage, expected in _OPENAI_CHAT_MODALITY_CASES
    ],
    # Z.AI and Moonshot report totals only
    *[
        pytest.param(
            case,
            _install_fake_chat_stream,
            _chat_stream_reporting(
                SimpleNamespace(
                    prompt_tokens=400,
                    completion_tokens=120,
                    prompt_tokens_details=SimpleNamespace(cached_tokens=100),
                    completion_tokens_details=SimpleNamespace(reasoning_tokens=70),
                )
            ),
            _TOTALS_ONLY_USAGE,
            id=f"{case.client_type}-totals-only",
        )
        for case in CHAT_STREAM_CASES
        if case.client_type != "openai-chat"
    ],
    # the Responses details split the input by cache and the output by reasoning only
    *[
        pytest.param(
            case,
            _install_fake_responses_stream,
            _responses_stream_reporting(
                SimpleNamespace(
                    input_tokens=400,
                    output_tokens=120,
                    input_tokens_details=SimpleNamespace(cached_tokens=100),
                    output_tokens_details=SimpleNamespace(reasoning_tokens=70),
                )
            ),
            _TOTALS_ONLY_USAGE,
            id=f"{case.client_type}-totals-only",
        )
        for case in RESPONSES_STREAM_CASES
    ],
    # a web search is billed per call, a web fetch only by its tokens
    *[
        pytest.param(
            case,
            _install_fake_messages_stream,
            _messages_stream_reporting(
                SimpleNamespace(input_tokens=40, cache_creation_input_tokens=0, cache_read_input_tokens=0),
                SimpleNamespace(
                    input_tokens=40,
                    cache_creation_input_tokens=0,
                    cache_read_input_tokens=0,
                    output_tokens=90,
                    server_tool_use=SimpleNamespace(web_search_requests=2, web_fetch_requests=1),
                ),
            ),
            {
                "cached_tokens": _counts(0),
                "prompt_tokens": _counts(40),
                "thoughts_tokens": None,
                "response_tokens": _counts(90, tool=2),
            },
            id=f"{case.client_type}-server-tools",
        )
        for case in MESSAGES_STREAM_CASES
    ],
]


@pytest.mark.asyncio
@pytest.mark.parametrize(("case", "installer", "stream", "expected"), MODALITY_USAGE_CASES)
async def test_clients_split_each_count_by_the_modality_details_beside_it(
    case: StreamCase,
    installer: Callable[[AutoLLMClient, list[object]], None],
    stream: list[object],
    expected: dict[str, dict[str, int] | None],
):
    client = _create_auto_client(case)
    installer(client, stream)

    events = [event async for event in client.streaming_response(MESSAGES, {})]
    assert_stream_grammar(events)
    assert events[-1]["usage_metadata"] == expected
