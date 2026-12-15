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
import inspect
import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any

import pytest
from google.genai import types
from stream_grammar import assert_stream_grammar

from mmsp import AutoLLMClient, list_supported_models, text_counts
from mmsp.types import UniEvent


@dataclass
class ReasoningReplayCase:
    model: str
    client_type: str


REASONING_REPLAY_CASES = [
    ReasoningReplayCase(model="gpt-5.5", client_type="openai"),
    ReasoningReplayCase(model="glm-5.1", client_type="zai-official"),
    ReasoningReplayCase(model="kimi-k2.6", client_type="moonshot-official"),
]


@dataclass
class ResponsesReasoningCase(ReasoningReplayCase):
    expected_client: str


# The Responses-protocol clients that carry a reasoning item's encrypted_content back on the
# next turn; DeepSeek and MiniMax rebuild reasoning from text and are covered by the chat
# table's rules above. The done event is the only source of that ciphertext: the
# streaming-events reference says "For reasoning items, encrypted_content may be incomplete
# while the item is in progress. Use the reasoning item from the corresponding
# response.output_item.done event when passing it as input to a subsequent request.", and the
# live capture on 2026-09-09 (api_captures/openai_responses/gpt-6-astra/) showed the added and
# done ciphertexts differ and are not a prefix pair.
RESPONSES_REASONING_CASES = [
    ResponsesReasoningCase(expected_client="OpenAIOfficialClient", model="gpt-6-astra", client_type="openai-official"),
    ResponsesReasoningCase(
        expected_client="OpenaiResponsesClient", model="openai/gpt-6-astra", client_type="openai-responses"
    ),
]

PARTIAL_ENCRYPTED_CONTENT = "gAAAAABpartial"
FULL_ENCRYPTED_CONTENT = "gAAAAABcomplete-ciphertext"
REASONING_ITEM_ID = "rs_072e343322bd1418016aa1391d844c87"
SUMMARY_TEXT = "**Distinguishing Paris and London metro references**"


def _create_auto_client(case: ReasoningReplayCase) -> AutoLLMClient:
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


class _FakeOpenAICompatibleCompletions:
    def __init__(self, chunks: list[object]) -> None:
        self._chunks = chunks

    async def create(self, **_kwargs: object) -> AsyncIterator[object]:
        return _FakeStream(self._chunks)


class _FakeOpenAICompatibleClient:
    def __init__(self, chunks: list[object]) -> None:
        self.base_url = "https://api.test.invalid/v1"
        self.chat = SimpleNamespace(completions=_FakeOpenAICompatibleCompletions(chunks))


def _install_fake_openai_compatible_stream(client: AutoLLMClient, chunks: list[object]) -> None:
    client._client._client = _FakeOpenAICompatibleClient(chunks)  # noqa: SLF001


def _delta_chunk(text: str | None = None, **reasoning_fields: object) -> object:
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                delta=SimpleNamespace(content=text, tool_calls=None, **reasoning_fields),
                finish_reason=None,
            )
        ],
        usage=None,
    )


def _stop_chunk(finish_reason: str = "stop") -> object:
    return SimpleNamespace(
        choices=[SimpleNamespace(delta=SimpleNamespace(content=None, tool_calls=None), finish_reason=finish_reason)],
        usage=SimpleNamespace(
            prompt_tokens=1,
            completion_tokens=1,
            prompt_tokens_details=None,
            completion_tokens_details=SimpleNamespace(reasoning_tokens=1),
            prompt_cache_hit_tokens=0,
            prompt_cache_miss_tokens=1,
        ),
    )


def _user_message() -> dict[str, Any]:
    return {"role": "user", "content_items": [{"type": "text.done", "text": "Create a memo."}]}


async def _transform_history(client: AutoLLMClient, history: list[dict[str, Any]]) -> list[dict[str, Any]]:
    model_input = client.transform_uni_message_to_model_input(history)
    if inspect.isawaitable(model_input):
        model_input = await model_input

    return model_input


async def _run_turn_and_replay(
    client: AutoLLMClient,
) -> tuple[list[UniEvent], dict[str, Any], list[dict[str, Any]]]:
    """Run one fake streamed turn, then rebuild the request payload from the stored history."""
    events = [event async for event in client.streaming_response_stateful(_user_message(), {})]
    assert_stream_grammar(events)

    history = client.get_history()
    model_input = await _transform_history(client, history)
    return events, history[-1], model_input


@pytest.mark.asyncio
@pytest.mark.parametrize("case", REASONING_REPLAY_CASES, ids=[case.client_type for case in REASONING_REPLAY_CASES])
async def test_replay_preserves_reasoning_content_field(case: ReasoningReplayCase):
    client = _create_auto_client(case)
    _install_fake_openai_compatible_stream(
        client,
        [
            _delta_chunk(reasoning_content="Let me think"),
            _delta_chunk(reasoning_content=" about the memo."),
            _delta_chunk(text="Here is the memo."),
            _stop_chunk(),
        ],
    )

    _events, history_message, model_input = await _run_turn_and_replay(client)
    replayed_message = model_input[-1]
    thinking_items = [item for item in history_message["content_items"] if item["type"] == "thinking.done"]
    assert thinking_items == [
        {
            "type": "thinking.done",
            "thinking": "Let me think about the memo.",
            "fidelity": {"reasoning_field": "reasoning_content"},
        }
    ]
    assert replayed_message["reasoning_content"] == "Let me think about the memo."
    assert "reasoning" not in replayed_message


@pytest.mark.asyncio
@pytest.mark.parametrize("case", REASONING_REPLAY_CASES, ids=[case.client_type for case in REASONING_REPLAY_CASES])
async def test_replay_preserves_reasoning_field(case: ReasoningReplayCase):
    client = _create_auto_client(case)
    _install_fake_openai_compatible_stream(
        client,
        [
            _delta_chunk(reasoning="Let me think"),
            _delta_chunk(reasoning=" about the memo."),
            _delta_chunk(text="Here is the memo."),
            _stop_chunk(),
        ],
    )

    _events, history_message, model_input = await _run_turn_and_replay(client)
    replayed_message = model_input[-1]
    thinking_items = [item for item in history_message["content_items"] if item["type"] == "thinking.done"]
    assert thinking_items == [
        {
            "type": "thinking.done",
            "thinking": "Let me think about the memo.",
            "fidelity": {"reasoning_field": "reasoning"},
        }
    ]
    assert replayed_message["reasoning"] == "Let me think about the memo."
    assert "reasoning_content" not in replayed_message


@pytest.mark.asyncio
@pytest.mark.parametrize("case", REASONING_REPLAY_CASES, ids=[case.client_type for case in REASONING_REPLAY_CASES])
async def test_replay_keeps_both_fields_when_origin_is_ambiguous(case: ReasoningReplayCase):
    client = _create_auto_client(case)
    _install_fake_openai_compatible_stream(
        client,
        [
            _delta_chunk(reasoning_content="Let me think.", reasoning="Let me think."),
            _delta_chunk(text="Here is the memo."),
            _stop_chunk(),
        ],
    )

    _events, history_message, model_input = await _run_turn_and_replay(client)
    replayed_message = model_input[-1]
    thinking_items = [item for item in history_message["content_items"] if item["type"] == "thinking.done"]
    assert thinking_items == [{"type": "thinking.done", "thinking": "Let me think."}]
    assert replayed_message["reasoning_content"] == "Let me think."
    assert replayed_message["reasoning"] == "Let me think."


@pytest.mark.asyncio
@pytest.mark.parametrize("case", REASONING_REPLAY_CASES, ids=[case.client_type for case in REASONING_REPLAY_CASES])
async def test_replay_of_thinking_without_fidelity_sends_both_fields(case: ReasoningReplayCase):
    client = _create_auto_client(case)
    history = [
        _user_message(),
        {
            "role": "assistant",
            "content_items": [
                {"type": "thinking.done", "thinking": "Let me think."},
                {"type": "text.done", "text": "Here is the memo."},
            ],
        },
    ]

    model_input = await _transform_history(client, history)
    replayed_message = model_input[-1]
    assert replayed_message["reasoning_content"] == "Let me think."
    assert replayed_message["reasoning"] == "Let me think."


# The clients that share the Chat Completions transforms. A gateway streams their reasoning as
# reasoning_details blocks, shaped here as captured on 2026-10-22: GPT's summary blocks, mirrored
# in `reasoning`, then one reasoning.encrypted block holding its encrypted reasoning; Gemini's one
# reasoning.encrypted block, on the first chunk, holding the thought signature under the id of the
# call it signs. The encrypted block is recorded under the shared keys and rebuilt on replay
# without its index; a gateway drops Gemini's signature from a block without its id, so the id is
# kept.
CHAT_TRANSFORM_CASES = [
    ReasoningReplayCase(model="openai/gpt-5.6-luna", client_type="openai-chat"),
    ReasoningReplayCase(model="Qwen/Qwen3.6-35B-A3B", client_type="openai-chat-vllm-adapter"),
]

OPENAI_ENCRYPTED_BLOCK = {
    "type": "reasoning.encrypted",
    "data": "gAAAAABq2oFY-encrypted-reasoning",
    "format": "openai-responses-v1",
    "id": "rs_0158635049d48323016ada8157556487d1bc52572a9851c225",
    "index": 1,
}
GEMINI_ENCRYPTED_BLOCK = {
    "type": "reasoning.encrypted",
    "data": "AY89a1+Ob5tq-thought-signature",
    "format": "google-gemini-v1",
    "id": "call_1191618",
    "index": 0,
}


def _replayed_block(block: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in block.items() if key != "index"}


def _summary_chunk(text: str) -> object:
    block = {"type": "reasoning.summary", "summary": text, "format": "openai-responses-v1", "index": 0}
    return _delta_chunk(reasoning=text, reasoning_details=[block])


def _tool_call_chunk(tool_call_id: str) -> object:
    tool_call = SimpleNamespace(
        index=0, id=tool_call_id, function=SimpleNamespace(name="get_weather", arguments='{"city": "Paris"}')
    )
    return SimpleNamespace(
        choices=[SimpleNamespace(delta=SimpleNamespace(content=None, tool_calls=[tool_call]), finish_reason=None)],
        usage=None,
    )


def _replayed_tool_calls(tool_call_id: str) -> list[dict[str, Any]]:
    return [
        {
            "id": tool_call_id,
            "type": "function",
            "function": {"name": "get_weather", "arguments": '{"city": "Paris"}'},
        }
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize("case", CHAT_TRANSFORM_CASES, ids=[case.client_type for case in CHAT_TRANSFORM_CASES])
async def test_chat_records_an_encrypted_block_as_encrypted_content_and_rebuilds_it(case: ReasoningReplayCase):
    client = _create_auto_client(case)
    _install_fake_openai_compatible_stream(
        client,
        [
            _summary_chunk("**Checking the parity"),
            _summary_chunk(" of 17*3**"),
            _delta_chunk(reasoning=None, reasoning_details=[OPENAI_ENCRYPTED_BLOCK]),
            _tool_call_chunk("call_OTl4knsttXTxmrXjFY5DPCSM"),
            _stop_chunk("tool_calls"),
        ],
    )

    events, history_message, model_input = await _run_turn_and_replay(client)
    fidelity = {
        "encrypted_content": OPENAI_ENCRYPTED_BLOCK["data"],
        "format": "openai-responses-v1",
        "reasoning_id": "rs_0158635049d48323016ada8157556487d1bc52572a9851c225",
    }
    # the encrypted block's delta carries the item's one fidelity, the block's fields under the shared keys
    streamed_items = [item for event in events for item in event["content_items"]]
    assert [item for item in streamed_items if item["type"] == "thinking.delta" and item.get("fidelity")] == [
        {"type": "thinking.delta", "thinking": "", "fidelity": fidelity}
    ]
    # one thinking item: the summary text, with that fidelity
    assert [item for item in history_message["content_items"] if item["type"] == "thinking.done"] == [
        {"type": "thinking.done", "thinking": "**Checking the parity of 17*3**", "fidelity": fidelity}
    ]
    # the block is rebuilt without its index; the summary blocks never reach the model
    assert model_input[-1] == {
        "role": "assistant",
        "tool_calls": _replayed_tool_calls("call_OTl4knsttXTxmrXjFY5DPCSM"),
        "reasoning_content": "**Checking the parity of 17*3**",
        "reasoning": "**Checking the parity of 17*3**",
        "reasoning_details": [_replayed_block(OPENAI_ENCRYPTED_BLOCK)],
    }


@pytest.mark.asyncio
@pytest.mark.parametrize("case", CHAT_TRANSFORM_CASES, ids=[case.client_type for case in CHAT_TRANSFORM_CASES])
async def test_chat_records_an_encrypted_block_without_text_and_rebuilds_it_with_its_id(case: ReasoningReplayCase):
    client = _create_auto_client(case)
    _install_fake_openai_compatible_stream(
        client,
        [
            _delta_chunk(reasoning=None, reasoning_details=[GEMINI_ENCRYPTED_BLOCK]),
            _tool_call_chunk("call_1191618"),
            _stop_chunk("tool_calls"),
        ],
    )

    _events, history_message, model_input = await _run_turn_and_replay(client)
    assert [item for item in history_message["content_items"] if item["type"] == "thinking.done"] == [
        {
            "type": "thinking.done",
            "thinking": "",
            "fidelity": {
                "encrypted_content": GEMINI_ENCRYPTED_BLOCK["data"],
                "format": "google-gemini-v1",
                "reasoning_id": "call_1191618",
            },
        }
    ]
    assert model_input[-1] == {
        "role": "assistant",
        "tool_calls": _replayed_tool_calls("call_1191618"),
        "reasoning_details": [_replayed_block(GEMINI_ENCRYPTED_BLOCK)],
    }


# A model that reasons in plain text gets reasoning.text blocks that repeat `reasoning`; they carry
# nothing the text does not, so the item records no fidelity and the text goes back through both
# fields, which the gateway reads as one.
@pytest.mark.asyncio
@pytest.mark.parametrize("case", CHAT_TRANSFORM_CASES, ids=[case.client_type for case in CHAT_TRANSFORM_CASES])
async def test_chat_replays_reasoning_text_blocks_as_the_text(case: ReasoningReplayCase):
    client = _create_auto_client(case)
    block = {"type": "reasoning.text", "format": "unknown", "index": 0}
    _install_fake_openai_compatible_stream(
        client,
        [
            _delta_chunk(reasoning="Let me think", reasoning_details=[{**block, "text": "Let me think"}]),
            _delta_chunk(reasoning=" about the memo.", reasoning_details=[{**block, "text": " about the memo."}]),
            _delta_chunk(text="Here is the memo."),
            _stop_chunk(),
        ],
    )

    _events, history_message, model_input = await _run_turn_and_replay(client)
    assert [item for item in history_message["content_items"] if item["type"] == "thinking.done"] == [
        {"type": "thinking.done", "thinking": "Let me think about the memo."}
    ]
    replayed_message = model_input[-1]
    assert replayed_message["reasoning_content"] == "Let me think about the memo."
    assert replayed_message["reasoning"] == "Let me think about the memo."
    assert "reasoning_details" not in replayed_message


@pytest.mark.asyncio
@pytest.mark.parametrize("case", CHAT_TRANSFORM_CASES, ids=[case.client_type for case in CHAT_TRANSFORM_CASES])
async def test_chat_replays_a_block_recorded_by_0_5_5_as_received(case: ReasoningReplayCase):
    """0.5.5 kept the encrypted block whole as fidelity.reasoning_details; it is read until 0.6.0."""
    client = _create_auto_client(case)
    history = [
        _user_message(),
        {
            "role": "assistant",
            "content_items": [
                {"type": "thinking.done", "thinking": "", "fidelity": {"reasoning_details": [GEMINI_ENCRYPTED_BLOCK]}},
                {
                    "type": "tool_call.done",
                    "name": "get_weather",
                    "arguments": '{"city": "Paris"}',
                    "tool_call_id": "call_1191618",
                },
            ],
        },
    ]

    model_input = await _transform_history(client, history)
    assert model_input[-1]["reasoning_details"] == [GEMINI_ENCRYPTED_BLOCK]


# A Responses client records encrypted reasoning off its own server with no format; that data is
# not a block of this protocol, so only its text goes back.
@pytest.mark.asyncio
@pytest.mark.parametrize("case", CHAT_TRANSFORM_CASES, ids=[case.client_type for case in CHAT_TRANSFORM_CASES])
async def test_chat_sends_no_block_for_encrypted_content_without_a_format(case: ReasoningReplayCase):
    client = _create_auto_client(case)
    history = [
        _user_message(),
        {
            "role": "assistant",
            "content_items": [
                {
                    "type": "thinking.done",
                    "thinking": "Let me think.",
                    "fidelity": {"channel": "summary", "encrypted_content": FULL_ENCRYPTED_CONTENT},
                },
                {"type": "text.done", "text": "Here is the memo."},
            ],
        },
    ]

    model_input = await _transform_history(client, history)
    replayed_message = model_input[-1]
    assert "reasoning_details" not in replayed_message
    assert replayed_message["reasoning_content"] == "Let me think."
    assert replayed_message["reasoning"] == "Let me think."


class _FakeCreateEndpoint:
    """Stands in for an SDK endpoint whose create() returns a stream."""

    def __init__(self, events: list[object]) -> None:
        self._events = events

    async def create(self, **_kwargs: object) -> AsyncIterator[object]:
        return _FakeStream(self._events)


def _install_fake_responses_stream(client: AutoLLMClient, events: list[object]) -> None:
    client._client._client = SimpleNamespace(responses=_FakeCreateEndpoint(events))  # noqa: SLF001


def _reasoning_item_added_event() -> object:
    return SimpleNamespace(
        type="response.output_item.added",
        output_index=0,
        item=SimpleNamespace(
            id=REASONING_ITEM_ID,
            type="reasoning",
            content=[],
            encrypted_content=PARTIAL_ENCRYPTED_CONTENT,
            summary=[],
        ),
    )


def _reasoning_summary_delta_event(text: str) -> object:
    return SimpleNamespace(
        type="response.reasoning_summary_text.delta",
        item_id=REASONING_ITEM_ID,
        summary_index=0,
        delta=text,
    )


def _reasoning_item_done_event() -> object:
    return SimpleNamespace(
        type="response.output_item.done",
        output_index=0,
        item=SimpleNamespace(
            id=REASONING_ITEM_ID,
            type="reasoning",
            content=[],
            encrypted_content=FULL_ENCRYPTED_CONTENT,
            summary=[SimpleNamespace(type="summary_text", text=SUMMARY_TEXT)],
        ),
    )


def _responses_text_delta_event(text: str) -> object:
    return SimpleNamespace(type="response.output_text.delta", delta=text)


def _completed_event() -> object:
    return SimpleNamespace(
        type="response.completed",
        response=SimpleNamespace(
            status="completed",
            usage=SimpleNamespace(
                input_tokens=139,
                output_tokens=109,
                input_tokens_details=SimpleNamespace(cached_tokens=0, cache_write_tokens=0),
                output_tokens_details=SimpleNamespace(reasoning_tokens=21),
            ),
        ),
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "case", RESPONSES_REASONING_CASES, ids=[case.client_type for case in RESPONSES_REASONING_CASES]
)
async def test_responses_replay_carries_done_encrypted_content_only(case: ResponsesReasoningCase):
    client = _create_auto_client(case)
    assert client._client.__class__.__name__ == case.expected_client  # noqa: SLF001
    _install_fake_responses_stream(
        client,
        [
            _reasoning_item_added_event(),
            _reasoning_summary_delta_event("**Distinguishing Paris"),
            _reasoning_summary_delta_event(" and London metro references**"),
            _reasoning_item_done_event(),
            _responses_text_delta_event("Paris."),
            _completed_event(),
        ],
    )

    events, history_message, model_input = await _run_turn_and_replay(client)

    # the fidelity goes out once, on the empty delta the completed item yields, and the done item
    # carries it
    streamed_items = [item for event in events for item in event["content_items"]]
    assert [item for item in streamed_items if item["type"] == "thinking.delta" and item.get("fidelity")] == [
        {
            "type": "thinking.delta",
            "thinking": "",
            "fidelity": {"channel": "summary", "encrypted_content": FULL_ENCRYPTED_CONTENT},
        }
    ]
    # one thinking item, carrying the streamed summary and the completed item's fields
    assert [item for item in history_message["content_items"] if item["type"] == "thinking.done"] == [
        {
            "type": "thinking.done",
            "thinking": SUMMARY_TEXT,
            "fidelity": {"channel": "summary", "encrypted_content": FULL_ENCRYPTED_CONTENT},
        }
    ]

    reasoning_input = next(item for item in model_input if item.get("type") == "reasoning")
    assert reasoning_input == {
        "type": "reasoning",
        "summary": [{"type": "summary_text", "text": SUMMARY_TEXT}],
        "encrypted_content": FULL_ENCRYPTED_CONTENT,
    }
    # the in-progress ciphertext never reaches the replay, and the provider's item id is
    # not replayed either
    assert PARTIAL_ENCRYPTED_CONTENT not in json.dumps(model_input)
    assert "id" not in reasoning_input


def _message_item_added_event(item_id: str, phase: str) -> object:
    return SimpleNamespace(
        type="response.output_item.added",
        item=SimpleNamespace(
            id=item_id, type="message", role="assistant", status="in_progress", content=[], phase=phase
        ),
    )


def _message_text_delta_event(item_id: str, text: str) -> object:
    return SimpleNamespace(type="response.output_text.delta", item_id=item_id, content_index=0, delta=text)


def _message_item_done_event(item_id: str, phase: str, text: str) -> object:
    return SimpleNamespace(
        type="response.output_item.done",
        item=SimpleNamespace(
            id=item_id,
            type="message",
            role="assistant",
            status="completed",
            content=[SimpleNamespace(type="output_text", text=text, annotations=[])],
            phase=phase,
        ),
    )


# A gateway serving DeepSeek on its own Responses path streams the raw chain of thought on the
# summary channel, never as reasoning_text: the TokenDance capture of 2026-12-10
# (api_captures/deepseek_responses/tokendance/, deepseek-v4.1-flash), trimmed to two deltas, with
# the item ids and the encrypted_content shortened.
DEEPSEEK_REASONING_ID = "rs_0217969192185340000ffffac18038f670e12"
DEEPSEEK_THOUGHT = "Need compute: 37*43 = 1480 +111 = 1591."


def _deepseek_summary_channel_events() -> list[object]:
    def reasoning_item(summary: list[object], status: str) -> object:
        return SimpleNamespace(
            id=DEEPSEEK_REASONING_ID,
            type="reasoning",
            summary=summary,
            status=status,
            encrypted_content="5954b20b-f782-434c-a786-bd58626c9625-0",
        )

    def summary_event(event_type: str, **fields: object) -> object:
        return SimpleNamespace(
            type=event_type, item_id=DEEPSEEK_REASONING_ID, output_index=0, summary_index=0, **fields
        )

    part = SimpleNamespace(type="summary_text", text=DEEPSEEK_THOUGHT)
    message_id = "msg_02179691922006200000ffffac18038f468072"
    return [
        SimpleNamespace(type="response.output_item.added", output_index=0, item=reasoning_item([], "in_progress")),
        summary_event("response.reasoning_summary_part.added", part=SimpleNamespace(type="summary_text", text="")),
        summary_event("response.reasoning_summary_text.delta", delta="Need compute: 37*43"),
        summary_event("response.reasoning_summary_text.delta", delta=" = 1480 +111 = 1591."),
        summary_event("response.reasoning_summary_text.done", text=DEEPSEEK_THOUGHT),
        summary_event("response.reasoning_summary_part.done", part=part),
        SimpleNamespace(type="response.output_item.done", output_index=0, item=reasoning_item([part], "completed")),
        _message_item_added_event(message_id, "final_answer"),
        _message_text_delta_event(message_id, "1591"),
        _completed_event(),
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize("model", ["deepseek-v4.1-flash", "deepseek-v4-flash-0731"])
async def test_tokendance_registry_rows_read_deepseek_summary_reasoning_with_openai_responses_and_replay_it(
    monkeypatch: pytest.MonkeyPatch, model: str
):
    # a debug run raises on any event the client does not know
    monkeypatch.setenv("MMSP_DEBUG", "1")
    row = next(
        entry
        for entry in list_supported_models()
        if entry["model"] == model and entry["base_url"] == "https://tokendance.space/gateway/v1"
    )
    client = AutoLLMClient(model=row["model"], api_key="test-key", client_type=row["client"], base_url=row["base_url"])
    assert client._client.__class__.__name__ == "OpenaiResponsesClient"  # noqa: SLF001
    _install_fake_responses_stream(client, _deepseek_summary_channel_events())

    _events, history_message, model_input = await _run_turn_and_replay(client)

    fidelity = {"channel": "summary", "encrypted_content": "5954b20b-f782-434c-a786-bd58626c9625-0"}
    assert [item for item in history_message["content_items"] if item["type"] == "thinking.done"] == [
        {"type": "thinking.done", "thinking": DEEPSEEK_THOUGHT, "fidelity": fidelity}
    ]
    assert history_message["usage_metadata"] == {
        "cached_tokens": text_counts(0),
        "prompt_tokens": text_counts(139),
        "thoughts_tokens": text_counts(21),
        "response_tokens": text_counts(88),
    }
    assert next(item for item in model_input if item.get("type") == "reasoning") == {
        "type": "reasoning",
        "summary": [{"type": "summary_text", "text": DEEPSEEK_THOUGHT}],
        "encrypted_content": fidelity["encrypted_content"],
    }


@pytest.mark.asyncio
async def test_deepseek_official_reads_summary_channel_reasoning_as_thinking_and_sends_it_back_as_reasoning_text(
    monkeypatch: pytest.MonkeyPatch,
):
    # a debug run raises on any event the client does not know
    monkeypatch.setenv("MMSP_DEBUG", "1")
    client = AutoLLMClient(
        model="deepseek-v4.1-flash",
        api_key="test-key",
        client_type="deepseek-official",
        base_url="https://gateway.example/v1",
    )
    _install_fake_responses_stream(client, _deepseek_summary_channel_events())

    _events, history_message, model_input = await _run_turn_and_replay(client)

    assert [item for item in history_message["content_items"] if item["type"] == "thinking.done"] == [
        {"type": "thinking.done", "thinking": DEEPSEEK_THOUGHT}
    ]
    assert next(item for item in model_input if item.get("type") == "reasoning") == {
        "type": "reasoning",
        "summary": [],
        "content": [{"type": "reasoning_text", "text": DEEPSEEK_THOUGHT}],
    }


# DeepSeek-V4.1-Flash-1214 streams its chain of thought as reasoning_text on DeepSeek's own Responses
# API and on the two gateways that relay it: live captures of 2026-12-14 (one round with thinking and a
# tool call), trimmed to two deltas per item, the response lifecycle events kept. OpenRouter's items
# carry no encrypted_content, and it names the call again on function_call_arguments.done; DeepSeek
# and TokenDance add a message item before the call whose phase goes from "final_answer" when added
# to "commentary" when done. TokenDance is captured twice: its dated id and its deepseek-flash-latest
# alias, which reports the same upstream model.
@dataclass(frozen=True)
class DeepseekReasoningTextCapture:
    endpoint: str
    model: str
    base_url: str
    response_id: str
    response_model: str
    reasoning_id: str
    encrypted_content: str | None
    thought_deltas: tuple[str, str]
    message: tuple[str, tuple[str, str]] | None
    call_item_id: str
    call_id: str
    argument_deltas: tuple[str, str]
    repeats_call_name: bool
    usage: dict[str, int]


DEEPSEEK_REASONING_TEXT_CAPTURES = [
    DeepseekReasoningTextCapture(
        endpoint="DeepSeek",
        model="deepseek-flash",
        base_url="https://api.deepseek.com",
        response_id="5515c9cc-78ed-4b68-a9ba-4ac1bb5016cb",
        response_model="deepseek-flash",
        reasoning_id="01cf0891-7dfd-4bea-ad5c-e3c4e31c3d19",
        encrypted_content="5515c9cc-78ed-4b68-a9ba-4ac1bb5016cb-0",
        thought_deltas=("09:47 + 3h = 12:47;", " +38 min = 13:25."),
        message=("4ccb242c-708b-43d4-8322-a1a719c2471e", ("Arrival time: ", "**13:25**.")),
        call_item_id="f32ea24d-30d1-4b88-87d9-690ee431548d",
        call_id="call_00_9nNreBkeR7lk8foHXgZV0090",
        argument_deltas=('{"location": ', '"Hangzhou"}'),
        repeats_call_name=False,
        usage={"input_tokens": 356, "cached_tokens": 0, "output_tokens": 213, "reasoning_tokens": 132},
    ),
    DeepseekReasoningTextCapture(
        endpoint="TokenDance",
        model="deepseek-v4.1-flash-1214",
        base_url="https://tokendance.space/gateway/v1",
        response_id="242ea72f-3d64-4d6b-a713-5ff0bf821785",
        response_model="deepseek-flash",
        reasoning_id="4a8a9347-d56f-4114-bfa7-c64118e1c034",
        encrypted_content="242ea72f-3d64-4d6b-a713-5ff0bf821785-0",
        thought_deltas=("Add hours: 09:47 +3h =12:47.", " Add 38 min = 13:25."),
        message=("0a4b5dea-139f-4be4-9996-bf8fd5f32a8e", ("Arrival time is ", "**13:25**.")),
        call_item_id="2b7fcf3a-8860-4f2f-b877-234666ee8730",
        call_id="call_00_VwJsVpDWCsSozO1OQVHl8305",
        argument_deltas=('{"location": ', '"Hangzhou"}'),
        repeats_call_name=False,
        usage={"input_tokens": 356, "cached_tokens": 0, "output_tokens": 249, "reasoning_tokens": 167},
    ),
    DeepseekReasoningTextCapture(
        endpoint="TokenDance deepseek-flash-latest",
        model="deepseek-flash-latest",
        base_url="https://tokendance.space/gateway/v1",
        response_id="5ffaa97e-2f77-4e17-9fdb-cd70b42943db",
        response_model="deepseek-flash",
        reasoning_id="533d8a6c-cf37-4b80-ad71-9283ede40608",
        encrypted_content="5ffaa97e-2f77-4e17-9fdb-cd70b42943db-0",
        thought_deltas=(
            "Need compute arrival time step by step: 09:47 + 3h38 = 13:25.",
            " Then call get_weather Hangzhou.",
        ),
        message=("6f2d027d-66e5-46bd-9ca7-799768149b3a", ("Arrival time: ", "**13:25**.")),
        call_item_id="7272c095-e071-43dd-918b-42c1ab109cfe",
        call_id="call_00_CkJLt0RDOCv0bYd7p4xf1049",
        argument_deltas=('{"location": ', '"Hangzhou"}'),
        repeats_call_name=False,
        usage={"input_tokens": 356, "cached_tokens": 128, "output_tokens": 171, "reasoning_tokens": 90},
    ),
    DeepseekReasoningTextCapture(
        endpoint="OpenRouter",
        model="deepseek/deepseek-v4.1-flash-1214",
        base_url="https://openrouter.ai/api/v1",
        response_id="gen-1797256259-3Dbw6JKqb6QrEmdr20qU",
        response_model="deepseek/deepseek-v4.1-flash-1214",
        reasoning_id="rs_tmp_l0c786lg0qo",
        encrypted_content=None,
        thought_deltas=("Need compute arrival 09:47 + 3h38 = 13:25.", " Then call get_weather Hangzhou."),
        message=None,
        call_item_id="fc_tmp_b3e6l5bb1",
        call_id="chatcmpl-tool-9472e0f1e8cc78b4",
        argument_deltas=('{"location": "', 'Hangzhou"}'),
        repeats_call_name=True,
        usage={"input_tokens": 356, "cached_tokens": 192, "output_tokens": 86, "reasoning_tokens": 38},
    ),
]


def _deepseek_reasoning_text_events(capture: DeepseekReasoningTextCapture) -> list[object]:
    thought = "".join(capture.thought_deltas)
    encrypted = {} if capture.encrypted_content is None else {"encrypted_content": capture.encrypted_content}

    def reasoning_item(status: str, content: list[object]) -> object:
        return SimpleNamespace(
            type="reasoning", id=capture.reasoning_id, status=status, content=content, summary=[], **encrypted
        )

    def item_event(event_type: str, item_id: str, output_index: int, **fields: object) -> object:
        return SimpleNamespace(type=event_type, item_id=item_id, output_index=output_index, **fields)

    def response(status: str, usage: object = None) -> object:
        return SimpleNamespace(
            id=capture.response_id, object="response", model=capture.response_model, status=status, usage=usage
        )

    reasoning_part = SimpleNamespace(type="reasoning_text", text=thought)
    rid = capture.reasoning_id
    events: list[object] = [
        SimpleNamespace(type="response.created", response=response("in_progress")),
        SimpleNamespace(type="response.in_progress", response=response("in_progress")),
        SimpleNamespace(type="response.output_item.added", item=reasoning_item("in_progress", []), output_index=0),
        item_event(
            "response.content_part.added",
            rid,
            0,
            content_index=0,
            part=SimpleNamespace(type="reasoning_text", text=""),
        ),
        *[
            item_event("response.reasoning_text.delta", rid, 0, content_index=0, delta=delta)
            for delta in capture.thought_deltas
        ],
        item_event("response.reasoning_text.done", rid, 0, content_index=0, text=thought),
        item_event("response.content_part.done", rid, 0, content_index=0, part=reasoning_part),
        SimpleNamespace(
            type="response.output_item.done", item=reasoning_item("completed", [reasoning_part]), output_index=0
        ),
    ]

    call_index = 1
    if capture.message is not None:
        message_id, deltas = capture.message
        text = "".join(deltas)

        def text_part(value: str) -> object:
            return SimpleNamespace(type="output_text", annotations=[], logprobs=[], text=value)

        def message_item(status: str, content: list[object], phase: str) -> object:
            return SimpleNamespace(
                type="message", id=message_id, status=status, content=content, phase=phase, role="assistant"
            )

        events += [
            SimpleNamespace(
                type="response.output_item.added", item=message_item("in_progress", [], "final_answer"), output_index=1
            ),
            item_event("response.content_part.added", message_id, 1, content_index=0, part=text_part("")),
            *[
                item_event("response.output_text.delta", message_id, 1, content_index=0, delta=delta, logprobs=[])
                for delta in deltas
            ],
            item_event("response.output_text.done", message_id, 1, content_index=0, text=text, logprobs=[]),
            item_event("response.content_part.done", message_id, 1, content_index=0, part=text_part(text)),
            SimpleNamespace(
                type="response.output_item.done",
                item=message_item("completed", [text_part(text)], "commentary"),
                output_index=1,
            ),
        ]
        call_index = 2

    arguments = "".join(capture.argument_deltas)

    def call_item(status: str, value: str) -> object:
        return SimpleNamespace(
            type="function_call",
            id=capture.call_item_id,
            status=status,
            arguments=value,
            call_id=capture.call_id,
            name="get_weather",
        )

    named = {"name": "get_weather"} if capture.repeats_call_name else {}
    usage = capture.usage
    events += [
        SimpleNamespace(type="response.output_item.added", item=call_item("in_progress", ""), output_index=call_index),
        *[
            item_event("response.function_call_arguments.delta", capture.call_item_id, call_index, delta=delta)
            for delta in capture.argument_deltas
        ],
        item_event(
            "response.function_call_arguments.done", capture.call_item_id, call_index, arguments=arguments, **named
        ),
        SimpleNamespace(
            type="response.output_item.done", item=call_item("completed", arguments), output_index=call_index
        ),
        SimpleNamespace(
            type="response.completed",
            response=response(
                "completed",
                SimpleNamespace(
                    input_tokens=usage["input_tokens"],
                    input_tokens_details=SimpleNamespace(cached_tokens=usage["cached_tokens"]),
                    output_tokens=usage["output_tokens"],
                    output_tokens_details=SimpleNamespace(reasoning_tokens=usage["reasoning_tokens"]),
                    total_tokens=usage["input_tokens"] + usage["output_tokens"],
                ),
            ),
        ),
    ]
    return events


@pytest.mark.asyncio
@pytest.mark.parametrize("capture", DEEPSEEK_REASONING_TEXT_CAPTURES, ids=lambda capture: capture.endpoint)
async def test_deepseek_1214_rows_read_reasoning_text_with_deepseek_official_and_replay_it(
    monkeypatch: pytest.MonkeyPatch, capture: DeepseekReasoningTextCapture
):
    # a debug run raises on any event the client does not know
    monkeypatch.setenv("MMSP_DEBUG", "1")
    row = next(
        entry
        for entry in list_supported_models()
        if entry["model"] == capture.model and entry["base_url"] == capture.base_url
    )
    client = AutoLLMClient(model=row["model"], api_key="test-key", client_type=row["client"], base_url=row["base_url"])
    assert client._client.__class__.__name__ == "DeepSeekOfficialClient"  # noqa: SLF001
    _install_fake_responses_stream(client, _deepseek_reasoning_text_events(capture))

    _events, history_message, model_input = await _run_turn_and_replay(client)

    thought = "".join(capture.thought_deltas)
    text = None if capture.message is None else "".join(capture.message[1])
    arguments = "".join(capture.argument_deltas)
    assert history_message["content_items"] == [
        {"type": "thinking.done", "thinking": thought},
        *([] if text is None else [{"type": "text.done", "text": text}]),
        {"type": "tool_call.done", "name": "get_weather", "arguments": arguments, "tool_call_id": capture.call_id},
    ]
    usage = capture.usage
    assert history_message["usage_metadata"] == {
        "cached_tokens": text_counts(usage["cached_tokens"]),
        "prompt_tokens": text_counts(usage["input_tokens"] - usage["cached_tokens"]),
        "thoughts_tokens": text_counts(usage["reasoning_tokens"]),
        "response_tokens": text_counts(usage["output_tokens"] - usage["reasoning_tokens"]),
    }
    assert model_input[1:] == [
        {"type": "reasoning", "summary": [], "content": [{"type": "reasoning_text", "text": thought}]},
        *(
            []
            if text is None
            else [{"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": text}]}]
        ),
        {"type": "function_call", "call_id": capture.call_id, "name": "get_weather", "arguments": arguments},
    ]


# A message item's phase is known when the item is added, so it goes out once, on an empty delta,
# and the item's done carries it. Nothing merges items after the fact: the message keeps one text
# item per message item, and the replay starts a new message only where the phase changes.
@pytest.mark.asyncio
@pytest.mark.parametrize(
    "case", RESPONSES_REASONING_CASES, ids=[case.client_type for case in RESPONSES_REASONING_CASES]
)
async def test_responses_message_items_keep_their_phase_and_replay_splits_only_on_phase_change(
    case: ResponsesReasoningCase,
):
    client = _create_auto_client(case)
    assert client._client.__class__.__name__ == case.expected_client  # noqa: SLF001
    _install_fake_responses_stream(
        client,
        [
            _message_item_added_event("msg_1", "commentary"),
            _message_text_delta_event("msg_1", "I'll inspect the logs."),
            _message_item_done_event("msg_1", "commentary", "I'll inspect the logs."),
            _message_item_added_event("msg_2", "final_answer"),
            _message_text_delta_event("msg_2", "Root cause:"),
            _message_text_delta_event("msg_2", " cache invalidation race."),
            _message_item_done_event("msg_2", "final_answer", "Root cause: cache invalidation race."),
            _message_item_added_event("msg_3", "final_answer"),
            _message_text_delta_event("msg_3", " Remediation follows."),
            _message_item_done_event("msg_3", "final_answer", " Remediation follows."),
            _completed_event(),
        ],
    )

    events, history_message, model_input = await _run_turn_and_replay(client)

    commentary = {"phase": "commentary"}
    final_answer = {"phase": "final_answer"}
    streamed_items = [item for event in events for item in event["content_items"]]
    assert streamed_items == [
        {"type": "text.delta", "text": "", "fidelity": commentary},
        {"type": "text.delta", "text": "I'll inspect the logs."},
        {"type": "text.done", "text": "I'll inspect the logs.", "fidelity": commentary},
        {"type": "text.delta", "text": "", "fidelity": final_answer},
        {"type": "text.delta", "text": "Root cause:"},
        {"type": "text.delta", "text": " cache invalidation race."},
        {"type": "text.done", "text": "Root cause: cache invalidation race.", "fidelity": final_answer},
        {"type": "text.delta", "text": "", "fidelity": final_answer},
        {"type": "text.delta", "text": " Remediation follows."},
        {"type": "text.done", "text": " Remediation follows.", "fidelity": final_answer},
    ]

    done_items = [item for item in streamed_items if item["type"] == "text.done"]
    assert history_message["content_items"] == done_items
    assert client.concat_uni_events_to_uni_message(events)["content_items"] == done_items

    assert model_input[1:] == [
        {
            "type": "message",
            "role": "assistant",
            "content": [{"type": "output_text", "text": "I'll inspect the logs."}],
            "phase": "commentary",
        },
        {
            "type": "message",
            "role": "assistant",
            "content": [
                {"type": "output_text", "text": "Root cause: cache invalidation race."},
                {"type": "output_text", "text": " Remediation follows."},
            ],
            "phase": "final_answer",
        },
    ]


@pytest.mark.asyncio
async def test_gemini_replays_a_bytes_signature_on_a_thinking_item_as_base64():
    """The generateContent client recorded every thought signature as bytes, a thinking item's included."""
    client = AutoLLMClient(model="gemini-3.8-flash", api_key="test-key")
    assert client._client.__class__.__name__ == "GoogleOfficialClient"  # noqa: SLF001
    history = [
        _user_message(),
        {
            "role": "assistant",
            "content_items": [
                {"type": "thinking.done", "thinking": "Let me think.", "fidelity": {"signature": b"sig-1"}},
                {"type": "text.done", "text": "Here is the memo."},
            ],
        },
    ]

    model_input = await _transform_history(client, history)
    assert model_input[1] == {
        "type": "thought",
        "summary": [{"type": "text", "text": "Let me think."}],
        "signature": base64.b64encode(b"sig-1").decode(),
    }


class _FakeGenerateContentModels:
    """Stands in for the Gemini SDK's models resource, whose generate_content_stream() returns a stream."""

    def __init__(self, chunks: list[object]) -> None:
        self._chunks = chunks

    async def generate_content_stream(self, **_kwargs: object) -> AsyncIterator[object]:
        return _FakeStream(self._chunks)


def _install_fake_generate_content_stream(client: AutoLLMClient, chunks: list[object]) -> None:
    client._client._client = SimpleNamespace(aio=SimpleNamespace(models=_FakeGenerateContentModels(chunks)))  # noqa: SLF001


def _generate_content_chunk(*parts: types.Part) -> types.GenerateContentResponse:
    # Vertex AI attaches a usage_metadata carrying no counts to every chunk before the last one
    return types.GenerateContentResponse(
        candidates=[types.Candidate(content=types.Content(role="model", parts=list(parts)))],
        usage_metadata=types.GenerateContentResponseUsageMetadata(traffic_type="ON_DEMAND"),
    )


def _generate_content_stop_chunk(*parts: types.Part) -> types.GenerateContentResponse:
    return types.GenerateContentResponse(
        candidates=[
            types.Candidate(
                content=types.Content(role="model", parts=list(parts)), finish_reason=types.FinishReason.STOP
            )
        ],
        usage_metadata=types.GenerateContentResponseUsageMetadata(
            prompt_token_count=77, candidates_token_count=87, thoughts_token_count=377, traffic_type="ON_DEMAND"
        ),
    )


def _generate_content_client() -> AutoLLMClient:
    client = AutoLLMClient(model="gemini-3.8-flash", api_key="test-key", client_type="google-genai")
    assert client._client.__class__.__name__ == "GoogleGenaiClient"  # noqa: SLF001
    return client


def _wire_parts(content: types.Content) -> list[dict[str, Any]]:
    """The parts of a content as the SDK sends them, signatures as base64."""
    return [part.model_dump(mode="json", exclude_none=True) for part in content.parts]


# generateContent carries no item identity and no end-of-item signal; the chunk shapes follow the
# Vertex AI captures of 2026-09-17 (api_captures/gemini_interactions/vertex/generate_content/).
@pytest.mark.asyncio
async def test_generate_content_closes_an_item_with_its_signature_and_replays_it_on_the_same_part():
    client = _generate_content_client()
    _install_fake_generate_content_stream(
        client,
        [
            _generate_content_chunk(types.Part(text="**Checking the weather**", thought=True)),
            _generate_content_chunk(types.Part(text="The capital")),
            _generate_content_chunk(types.Part(text=" of China")),
            _generate_content_chunk(types.Part(text=" is Beijing.")),
            _generate_content_chunk(
                types.Part(
                    function_call=types.FunctionCall(name="get_weather", args={"city": "Beijing"}, id="call_1"),
                    thought_signature=b"sig-1",
                )
            ),
            _generate_content_stop_chunk(types.Part(text="")),
        ],
    )

    events, _history_message, model_input = await _run_turn_and_replay(client)

    # the SDK hands a signature over as bytes, which the client records as base64 text
    fidelity = {"signature": base64.b64encode(b"sig-1").decode()}
    assert [item for event in events for item in event["content_items"]] == [
        {"type": "thinking.delta", "thinking": "**Checking the weather**"},
        {"type": "thinking.done", "thinking": "**Checking the weather**"},
        {"type": "text.delta", "text": "The capital"},
        {"type": "text.delta", "text": " of China"},
        {"type": "text.delta", "text": " is Beijing."},
        {"type": "text.done", "text": "The capital of China is Beijing."},
        {
            "type": "tool_call.delta",
            "name": "get_weather",
            "arguments": '{"city": "Beijing"}',
            "tool_call_id": "call_1",
            "fidelity": fidelity,
        },
        {
            "type": "tool_call.done",
            "name": "get_weather",
            "arguments": '{"city": "Beijing"}',
            "tool_call_id": "call_1",
            "fidelity": fidelity,
        },
    ]
    # the API reports STOP for a turn that stopped to call a tool
    assert events[-1]["finish_reason"] == "tool_call"

    # the empty text part that ended the stream is not replayed
    assert model_input[1].role == "model"
    assert _wire_parts(model_input[1]) == [
        {"text": "**Checking the weather**", "thought": True},
        {"text": "The capital of China is Beijing."},
        {
            "function_call": {"id": "call_1", "name": "get_weather", "args": {"city": "Beijing"}},
            "thought_signature": fidelity["signature"],
        },
    ]


@pytest.mark.asyncio
async def test_generate_content_closes_a_text_answer_with_the_signature_of_its_last_empty_part():
    client = _generate_content_client()
    _install_fake_generate_content_stream(
        client,
        [
            _generate_content_chunk(types.Part(text="The weather in Beijing")),
            _generate_content_chunk(types.Part(text=" is sunny.")),
            _generate_content_stop_chunk(types.Part(text="", thought_signature=b"sig-2")),
        ],
    )

    events, history_message, model_input = await _run_turn_and_replay(client)

    signature = base64.b64encode(b"sig-2").decode()
    assert history_message["content_items"] == [
        {"type": "text.done", "text": "The weather in Beijing is sunny.", "fidelity": {"signature": signature}}
    ]
    assert events[-1]["finish_reason"] == "stop"
    assert _wire_parts(model_input[1]) == [
        {"text": "The weather in Beijing is sunny.", "thought_signature": signature}
    ]


@pytest.mark.asyncio
async def test_generate_content_replays_a_bytes_signature_of_a_thinking_item_on_the_text():
    """The generateContent client recorded every thought signature as bytes before 0.5.0, a thinking item's included."""
    client = _generate_content_client()
    history = [
        _user_message(),
        {
            "role": "assistant",
            "content_items": [
                {"type": "thinking.done", "thinking": "Let me think.", "fidelity": {"signature": b"sig-1"}},
                {"type": "text.done", "text": "Here is the memo."},
            ],
        },
    ]

    model_input = await _transform_history(client, history)
    assert model_input[1].parts[0].thought_signature is None
    assert model_input[1].parts[1].thought_signature == b"sig-1"


@pytest.mark.asyncio
async def test_mistral_thinking_chunks_are_read_as_thinking_and_go_back_as_a_chunk():
    # Mistral streams the thinking inside `delta.content` as content chunks and refuses a replayed
    # reasoning field; the `mistral` plugin of openai-chat reads the chunks as `reasoning_content`
    # and writes that field back as a chunk (ported from #322)
    client = AutoLLMClient(
        model="magistral-medium-latest",
        api_key="test-key",
        base_url="https://api.mistral.ai/v1",
        client_type="openai-chat",
    )
    _install_fake_openai_compatible_stream(
        client,
        [
            _delta_chunk(
                [{"type": "thinking", "thinking": [{"type": "text", "text": "Let me think "}], "closed": True}]
            ),
            _delta_chunk(
                [
                    {"type": "thinking", "thinking": [{"type": "text", "text": "about the memo."}], "closed": True},
                    {"type": "text", "text": "Here is"},
                ]
            ),
            _delta_chunk(" the memo."),
            _stop_chunk(),
        ],
    )

    events = [event async for event in client.streaming_response_stateful(_user_message(), {})]
    assert_stream_grammar(events)
    assert "".join(
        item["text"] for event in events for item in event["content_items"] if item["type"] == "text.delta"
    ) == ("Here is the memo.")
    assert [item for item in client.get_history()[-1]["content_items"] if item["type"] == "thinking.done"] == [
        {
            "type": "thinking.done",
            "thinking": "Let me think about the memo.",
            "fidelity": {"reasoning_field": "reasoning_content"},
        }
    ]

    requests: list[dict[str, Any]] = []

    async def create(**kwargs: Any) -> _FakeStream:
        requests.append(kwargs)
        return _FakeStream([_delta_chunk("Done."), _stop_chunk()])

    client._client._client.chat.completions.create = create  # noqa: SLF001
    async for _event in client.streaming_response_stateful(_user_message(), {}):
        pass

    replayed_message = requests[0]["messages"][1]
    assert "reasoning_content" not in replayed_message
    assert "reasoning" not in replayed_message
    assert replayed_message["content"] == [
        {"type": "thinking", "thinking": [{"type": "text", "text": "Let me think about the memo."}], "closed": True},
        {"type": "text", "text": "Here is the memo."},
    ]
