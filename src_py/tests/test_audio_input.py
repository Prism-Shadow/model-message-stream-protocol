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
from types import SimpleNamespace
from typing import Any

import pytest

from mmsp import AutoLLMClient, UnsupportedContentError
from mmsp.types import UniMessage


OPENAI = "https://api.openai.com/v1"
OPENROUTER = "https://openrouter.ai/api/v1"
# Only the bytes the clients pass through matter; none of these is a playable file.
WAV = b"RIFF\x24\x00\x00\x00WAVEfmt "
WAV_BASE64 = base64.b64encode(WAV).decode("ascii")


def _routed(model: str, client_type: str, base_url: str) -> Any:
    client = AutoLLMClient(model=model, api_key="test-key", client_type=client_type, base_url=base_url)
    return client._client  # noqa: SLF001


def _audio_message(mime_type: str, role: str = "user") -> list[UniMessage]:
    return [
        {
            "role": role,
            "content_items": [
                {"type": "text.done", "text": "What is said in this clip?"},
                {"type": "inline_data.done", "data": WAV, "mime_type": mime_type},
            ],
        }
    ]


async def _wire_input(client: Any, messages: list[UniMessage]) -> list[dict[str, Any]]:
    """The request the client sends: its transform's input, completed by its plugins (MMSP-RFC-0009 §9)."""
    request = {"input": client.transform_uni_message_to_model_input(messages), "reasoning": {}}
    for plugin in client._plugins:  # noqa: SLF001
        await plugin.on_request({}, request)
    return request["input"]


@pytest.mark.asyncio
async def test_openai_official_sends_audio_in_the_user_message_as_an_input_audio_data_url():
    client = _routed("gpt-6.3-astra", "openai-official", OPENAI)
    assert client.__class__.__name__ == "OpenAIOfficialClient"

    wire = await _wire_input(client, _audio_message("audio/x-wav"))

    assert wire == [
        {
            "type": "message",
            "role": "user",
            "content": [
                {"type": "input_text", "text": "What is said in this clip?"},
                {"type": "input_audio", "audio_url": f"data:audio/wav;base64,{WAV_BASE64}"},
            ],
        }
    ]


@pytest.mark.asyncio
async def test_openrouter_receives_the_audio_in_its_own_input_audio_shape():
    client = _routed("openai/gpt-6.3-astra", "openai-responses", OPENROUTER)
    assert client.__class__.__name__ == "OpenaiResponsesClient"

    wav = await _wire_input(client, _audio_message("audio/wav"))
    mp3 = await _wire_input(client, _audio_message("audio/mpeg"))

    assert wav[0]["content"][1] == {"type": "input_audio", "input_audio": {"data": WAV_BASE64, "format": "wav"}}
    assert mp3[0]["content"][1] == {"type": "input_audio", "input_audio": {"data": WAV_BASE64, "format": "mp3"}}


@pytest.mark.asyncio
async def test_a_responses_endpoint_other_than_openrouter_receives_openais_part():
    client = _routed("gpt-6.3-astra", "openai-responses", OPENAI)

    wire = await _wire_input(client, _audio_message("audio/ogg"))

    assert wire[0]["content"][1] == {"type": "input_audio", "audio_url": f"data:audio/ogg;base64,{WAV_BASE64}"}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("model", "client_type", "base_url", "mime_type", "role"),
    [
        ("gpt-6.2-astra", "openai-official", OPENAI, "audio/wav", "user"),
        ("openai/gpt-6.2-astra", "openai-responses", OPENROUTER, "audio/wav", "user"),
        ("gpt-6.3-astra", "openai-official", OPENAI, "audio/pcm", "user"),
        ("gpt-6.3-astra", "openai-official", OPENAI, "audio/wav", "assistant"),
        ("openai/gpt-6.3-astra", "openai-responses", OPENROUTER, "audio/ogg", "user"),
        ("openai/gpt-6.3-astra", "openai-responses", OPENROUTER, "audio/wav", "assistant"),
    ],
)
async def test_audio_the_model_or_endpoint_cannot_take_is_refused_before_anything_is_sent(
    model: str, client_type: str, base_url: str, mime_type: str, role: str
):
    client = _routed(model, client_type, base_url)

    with pytest.raises(UnsupportedContentError) as refusal:
        await _wire_input(client, _audio_message(mime_type, role))

    assert refusal.value.item_type == "inline_data"


@pytest.mark.parametrize(
    ("model", "client_type"), [("gpt-6.3-astra", "openai-official"), ("openai/gpt-6.3-astra", "openai-responses")]
)
def test_the_audio_tokens_a_server_reports_are_counted_apart_from_the_text(model: str, client_type: str):
    client = _routed(model, client_type, OPENAI)

    event = client.transform_model_output_to_uni_event(
        SimpleNamespace(
            type="response.completed",
            response=SimpleNamespace(
                status="completed",
                usage=SimpleNamespace(
                    input_tokens=1500,
                    output_tokens=40,
                    input_tokens_details=SimpleNamespace(cached_tokens=100, audio_tokens=1200),
                    output_tokens_details=SimpleNamespace(reasoning_tokens=10),
                ),
            ),
        )
    )

    assert event["usage_metadata"]["prompt_tokens"] == {"text": 200, "image": 0, "video": 0, "audio": 1200, "tool": 0}
    assert event["usage_metadata"]["cached_tokens"]["text"] == 100
