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
import importlib
import json
import mimetypes
import os
import struct
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import httpx
import pytest
from stream_grammar import assert_stream_grammar

from mmsp import AutoLLMClient, RoutingError, ThinkingLevel, UnsupportedParameterError, list_supported_models


IMAGE = "https://sghimages.shobserver.com/img/catch/2022/01/22/c1ae0300-9402-4128-a7e6-1244d3874167.jpg"
IMAGE_KEYWORDS = ("flower", "narcissus", "daffodil", "bloom")
# eleven seconds of a speech, "...ask not what your country can do for you...", from the Whisper repository
AUDIO = "https://raw.githubusercontent.com/ggerganov/whisper.cpp/master/samples/jfk.wav"


@dataclass
class Model:
    name: str
    support_text: bool = True
    support_image_understanding: bool = True
    support_image_generation: bool = False
    support_image_reference: bool = False
    support_video_generation: bool = False
    support_tts: bool = False
    support_embedding: bool = False
    support_webtool: Literal["search", "fetch"] | None = None
    support_transcription: bool = False
    provider: Literal[
        "official",
        "bedrock",
        "vertex",
        "siliconflow",
        "openrouter",
        "modelverse",
        "deepseek",
        "zai",
        "minimax",
        "tokendance",
        "mmsp",
    ] = "official"
    client_type: str | None = None
    base_url: str | None = None

    def __repr__(self) -> str:
        if self.client_type is not None:
            return f"{self.name}:{self.provider}:{self.client_type}"

        return f"{self.name}:{self.provider}"


MODEL_CATALOG = json.loads(
    (Path(__file__).resolve().parents[2] / ".github/ci/models.json").read_text(encoding="utf-8")
)
SELECTED_CLIENTS = json.loads(os.getenv("MMSP_TEST_CLIENTS", '["*"]'))
if not isinstance(SELECTED_CLIENTS, list) or any(
    not isinstance(client, str) or client not in ["*", *MODEL_CATALOG] for client in SELECTED_CLIENTS
):
    raise ValueError("MMSP_TEST_CLIENTS must be a JSON array of known client types or '*'.")

RUN_SLOW_TEST = os.getenv("RUN_SLOW_TEST", "0") == "1"
AVAILABLE_MODELS: list[Model] = []
_missing_keys: set[str] = set()
for _client, _group in MODEL_CATALOG.items():
    if "*" not in SELECTED_CLIENTS and _client not in SELECTED_CLIENTS:
        continue
    for _case in _group["models"]:
        if _case.get("slow", False) and not RUN_SLOW_TEST:
            continue
        if not os.getenv(_case["api_key_env"]):
            _missing_keys.add(_case["api_key_env"])
            continue
        AVAILABLE_MODELS.append(Model(**{k: v for k, v in _case.items() if k not in ("api_key_env", "slow")}))

if os.getenv("MMSP_REQUIRE_KEYS") == "1" and _missing_keys:
    raise ValueError(f"Missing API keys for selected model tests: {', '.join(sorted(_missing_keys))}")

if (
    ("*" in SELECTED_CLIENTS or "mmsp" in SELECTED_CLIENTS)
    and os.getenv("MMSP_API_KEY")
    and os.getenv("MMSP_BASE_URL")
):
    # a running MMSP server started from a config file; MMSP_MODEL is a server_model_id of its table, MMSP_BASE_URL ends with /v1
    AVAILABLE_MODELS.append(
        Model(
            name=os.getenv("MMSP_MODEL") or "gpt-6.1-sol",
            provider="mmsp",
            client_type="mmsp",
            base_url=os.getenv("MMSP_BASE_URL"),
        )
    )


_PROVIDER_API_KEY_ENVS = {
    "bedrock": "BEDROCK_API_KEY",
    "vertex": "VERTEX_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
    "siliconflow": "SILICONFLOW_API_KEY",
    "modelverse": "MODELVERSE_API_KEY",
    "deepseek": "DEEPSEEK_API_KEY",
    "zai": "ZAI_API_KEY",
    "minimax": "MINIMAX_API_KEY",
    "tokendance": "TOKENDANCE_API_KEY",
    "mmsp": "MMSP_API_KEY",
}

_PROVIDER_BASE_URLS = {
    "bedrock": "bedrock://us-east-1",
    "openrouter": "https://openrouter.ai/api/v1",
    "siliconflow": "https://api.siliconflow.cn/v1",
    "modelverse": "https://api.modelverse.cn/v1",
    "tokendance": "https://tokendance.space/gateway/v1",
}


@pytest.mark.parametrize(
    "client_type,case",
    [(client_type, case) for client_type, group in MODEL_CATALOG.items() for case in group["models"]],
)
def test_model_catalog_routes_to_its_client_group(client_type: str, case: dict):
    client = AutoLLMClient(
        model=case["name"],
        api_key="test-access,test-secret" if case.get("provider") == "bedrock" else "test-key",
        base_url=case.get("base_url") or _PROVIDER_BASE_URLS.get(case.get("provider")),
        client_type=case.get("client_type"),
    )
    module = importlib.import_module(f"mmsp.{client_type.replace('-', '_')}")
    assert type(client._client) in vars(module).values()


async def _create_client(model: Model) -> AutoLLMClient:
    """Create a client for the given model."""
    key_env = _PROVIDER_API_KEY_ENVS.get(model.provider)
    api_key = os.getenv(key_env) if key_env else None
    base_url = model.base_url or _PROVIDER_BASE_URLS.get(model.provider)

    return AutoLLMClient(model=model.name, api_key=api_key, base_url=base_url, client_type=model.client_type)


async def _check_event_integrity(event: dict) -> None:
    """Check event integrity."""
    assert "role" in event
    assert "event_type" in event
    assert "usage_metadata" in event
    assert "finish_reason" in event
    assert event["role"] in ["user", "assistant"]
    assert event["event_type"] in ["delta", "stop"]
    assert event["finish_reason"] in ["stop", "length", "tool_call", "unknown", None]
    assert isinstance(event["created_at"], int) and event["created_at"] > 0
    for item in event["content_items"]:
        if item["type"] in ("text.delta", "text.done"):
            assert isinstance(item["text"], str)
        elif item["type"] == "image_url.done":
            assert isinstance(item["image_url"], str)
        elif item["type"] in ("inline_data.delta", "inline_data.done"):
            assert isinstance(item["data"], bytes)
            assert isinstance(item["mime_type"], str)
        elif item["type"] in ("thinking.delta", "thinking.done"):
            assert isinstance(item["thinking"], str)
        elif item["type"] in ("inline_thinking.delta", "inline_thinking.done"):
            assert isinstance(item["data"], bytes)
            assert isinstance(item["mime_type"], str)
        elif item["type"] == "tool_call.done":
            assert isinstance(item["name"], str)
            assert isinstance(item["arguments"], str)
            assert isinstance(item["tool_call_id"], str)
        elif item["type"] == "tool_call.delta":
            assert isinstance(item["name"], str)
            assert isinstance(item["arguments"], str)
            assert isinstance(item["tool_call_id"], str)
        elif item["type"] == "tool_result.done":
            assert isinstance(item["text"], str)
            assert isinstance(item["tool_call_id"], str)
        elif item["type"] in ("webtool.delta", "webtool.done"):
            assert isinstance(item["webdata"], list)
            for page in item["webdata"]:
                assert set(page) == {"title", "content", "url"}
                assert all(isinstance(value, str) for value in page.values())

    if event["usage_metadata"]:
        assert "cached_tokens" in event["usage_metadata"]
        assert "prompt_tokens" in event["usage_metadata"]
        assert "thoughts_tokens" in event["usage_metadata"]
        assert "response_tokens" in event["usage_metadata"]

        if event["usage_metadata"]["cached_tokens"] is not None:
            assert event["usage_metadata"]["cached_tokens"] >= 0
        if event["usage_metadata"]["prompt_tokens"] is not None:
            assert event["usage_metadata"]["prompt_tokens"] >= 0
        if event["usage_metadata"]["thoughts_tokens"] is not None:
            assert event["usage_metadata"]["thoughts_tokens"] >= 0
        if event["usage_metadata"]["response_tokens"] is not None:
            assert event["usage_metadata"]["response_tokens"] >= 0


@pytest.mark.asyncio
@pytest.mark.parametrize("model", AVAILABLE_MODELS, ids=[str(model) for model in AVAILABLE_MODELS])
async def test_streaming_response_basic(model: Model):
    """Test basic stateless stream generation."""
    if not model.support_text:
        pytest.skip(f"Text generation is not supported by {model.name}.")

    client = await _create_client(model)
    messages = [{"role": "user", "content_items": [{"type": "text.done", "text": "What is 2+3?"}]}]
    config = {}

    events = []
    text = ""
    async for event in client.streaming_response(messages=messages, config=config):
        await _check_event_integrity(event)
        events.append(event)
        for item in event["content_items"]:
            if item["type"] == "text.delta":
                text += item["text"]

    assert_stream_grammar(events)
    assert "5" in text  # 2 + 3 = 5


@pytest.mark.asyncio
@pytest.mark.parametrize("model", AVAILABLE_MODELS, ids=[str(model) for model in AVAILABLE_MODELS])
async def test_streaming_response_with_all_parameters(model: Model):
    """Test stream generation with all optional parameters."""
    if not model.support_text:
        pytest.skip(f"Text generation is not supported by {model.name}.")

    client = await _create_client(model)
    messages = [{"role": "user", "content_items": [{"type": "text.done", "text": "What is 2+3?"}]}]
    config = {"max_tokens": 8192, "thinking_summary": True, "thinking_level": ThinkingLevel.LOW}

    events = []
    text = ""
    async for event in client.streaming_response(messages=messages, config=config):
        await _check_event_integrity(event)
        events.append(event)
        for item in event["content_items"]:
            if item["type"] == "text.delta":
                text += item["text"]

    assert_stream_grammar(events)
    assert "5" in text  # 2 + 3 = 5


@pytest.mark.asyncio
@pytest.mark.parametrize("model", AVAILABLE_MODELS, ids=[str(model) for model in AVAILABLE_MODELS])
async def test_streaming_response_stateful(model: Model):
    """Test stateful stream generation."""
    if not model.support_text:
        pytest.skip(f"Text generation is not supported by {model.name}.")

    client = await _create_client(model)
    config = {}

    message1 = {"role": "user", "content_items": [{"type": "text.done", "text": "My name is Alice"}]}
    events1 = []
    async for event in client.streaming_response_stateful(message=message1, config=config):
        await _check_event_integrity(event)
        events1.append(event)

    assert_stream_grammar(events1)
    assert len(client.get_history()) == 2  # user message + assistant response

    message2 = {"role": "user", "content_items": [{"type": "text.done", "text": "What is my name?"}]}
    events2 = []
    text = ""
    async for event in client.streaming_response_stateful(message=message2, config=config):
        await _check_event_integrity(event)
        events2.append(event)
        for item in event["content_items"]:
            if item["type"] == "text.delta":
                text += item["text"]

    assert_stream_grammar(events2)
    assert "alice" in text.lower()
    assert len(client.get_history()) == 4  # 2 previous + 2 new


@pytest.mark.asyncio
@pytest.mark.parametrize("model", AVAILABLE_MODELS, ids=[str(model) for model in AVAILABLE_MODELS])
async def test_set_history(model: Model):
    """Test setting conversation history."""
    client = await _create_client(model)
    new_history: list = [
        {"role": "user", "content_items": [{"type": "text.done", "text": "Hi"}]},
        {"role": "assistant", "content_items": [{"type": "text.done", "text": "Hello!"}]},
    ]

    client.set_history(new_history)
    assert client.get_history() == new_history

    # Mutating the original list must not affect the stored history
    new_history.clear()
    assert len(client.get_history()) == 2


@pytest.mark.asyncio
@pytest.mark.parametrize("model", AVAILABLE_MODELS, ids=[str(model) for model in AVAILABLE_MODELS])
async def test_clear_history(model: Model):
    """Test clearing conversation history."""
    client = await _create_client(model)
    new_history: list = [
        {"role": "user", "content_items": [{"type": "text.done", "text": "Hello"}]},
        {"role": "assistant", "content_items": [{"type": "text.done", "text": "Hello!"}]},
    ]
    client.set_history(new_history)
    assert len(client.get_history()) > 0

    client.clear_history()
    assert len(client.get_history()) == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("model", AVAILABLE_MODELS, ids=[str(model) for model in AVAILABLE_MODELS])
async def test_concat_uni_events_to_uni_message(model: Model):
    """Test concatenation of events into a single message."""
    if model.support_embedding or model.support_webtool or model.support_transcription:
        pytest.skip(f"Embedding, web tool and transcription model {model.name} do not need concatenation.")
    client = await _create_client(model)
    messages = [
        {
            "role": "user",
            "content_items": [{"type": "text.done", "text": "Say 'The quick brown fox jumps over the lazy dog.'"}],
        }
    ]
    config = {}

    events = []
    text = ""
    async for event in client.streaming_response(messages=messages, config=config):
        events.append(event)
        for item in event["content_items"]:
            if item["type"] == "text.delta":
                text += item["text"]

    assert_stream_grammar(events)
    # Concatenate events to get the full message
    message = client.concat_uni_events_to_uni_message(events)
    assert message["role"] == "assistant"
    all_text = "".join(item["text"] for item in message["content_items"] if item["type"] == "text.done")
    assert all_text == text


# A model id of a known family routes to its official client on its own; a client type names
# any client, whatever the model id, and is read in any casing.
ROUTING_CASES = [
    ("gpt-5.6-luna", None, "OpenAIOfficialClient"),
    ("GPT-5.5", None, "OpenAIOfficialClient"),
    ("text-embedding-3-large", None, "OpenaiEmbeddingClient"),
    ("text-embedding-3-large", "openai-official", "OpenaiEmbeddingClient"),
    # openai-official serves OpenAI's image and transcription models through openai-image and openai-transcription
    ("gpt-image-2.5-flare", None, "OpenaiImageClient"),
    ("gpt-image-2.5-flare", "openai-official", "OpenaiImageClient"),
    ("gpt-transcribe", None, "OpenaiTranscriptionClient"),
    ("gpt-transcribe", "openai-official", "OpenaiTranscriptionClient"),
    ("seedream-5.0-lite", "openai-image", "OpenaiImageClient"),
    ("fish-audio/drama-3", "openai-speech", "OpenaiSpeechClient"),
    ("fish-audio/transcribe-1", "openai-transcription", "OpenaiTranscriptionClient"),
    ("claude-sonnet-5", None, "AnthropicOfficialClient"),
    ("gemini-3.8-flash", None, "GoogleOfficialClient"),
    ("gemini-embedding-2", None, "GoogleOfficialClient"),
    ("gemini-3.8-flash", "gemini-official", "GoogleOfficialClient"),
    ("gemini-3.8-flash", "google-genai", "GoogleGenaiClient"),
    ("gemini-3.8-flash", "gemini-generate-content", "GoogleGenaiClient"),
    ("glm-5.3", None, "ZAIOfficialClient"),
    ("kimi-k3", None, "MoonshotOfficialClient"),
    ("deepseek-v4-pro", None, "DeepSeekOfficialClient"),
    # a version-free DeepSeek id routes on the family too
    ("deepseek-flash", None, "DeepSeekOfficialClient"),
    ("MiniMax-M3", None, "MiniMaxOfficialClient"),
    # deepseek-official serves DeepSeek's web tools through deepseek-webtool
    ("deepseek-search", None, "DeepSeekWebtoolClient"),
    ("deepseek-fetch", "deepseek-official", "DeepSeekWebtoolClient"),
    ("deepseek-search", "deepseek-webtool", "DeepSeekWebtoolClient"),
    ("jina-search", None, "JinaWebtoolClient"),
    ("jina-fetch", "jina-webtool", "JinaWebtoolClient"),
    ("deepseek-v4-pro", "OpenAI-Responses", "OpenaiResponsesClient"),
    ("qwen/qwen3.8-27b", "openai-responses", "OpenaiResponsesClient"),
    ("qwen3.6", "openai-chat", "OpenaiChatClient"),
    ("qwen3.6", "openai", "OpenaiChatClient"),
    ("qwen3.6", "openai-chat-vllm-adapter", "OpenaiChatVllmAdapterClient"),
    ("qwen3-embedding", "openai-embedding", "OpenaiEmbeddingClient"),
    ("claude-opus-5", "ant-messages", "AntMessagesClient"),
    ("gpt-5.5", "mmsp", "MmspClient"),
]


@pytest.mark.parametrize(
    ("model", "client_type", "client_name"), ROUTING_CASES, ids=[f"{m}:{c or 'auto'}" for m, c, _ in ROUTING_CASES]
)
def test_client_type_or_model_family_names_the_client(model: str, client_type: str | None, client_name: str):
    client = AutoLLMClient(model=model, api_key="test-key", client_type=client_type)

    assert client._client.__class__.__name__ == client_name


@pytest.mark.parametrize("client_type", [None, "google-official"])
def test_google_official_refuses_a_vertex_service_account_key(client_type: str | None):
    with pytest.raises(RoutingError, match="google-genai") as exc_info:
        AutoLLMClient(model="gemini-3.8-flash", api_key='{"project_id": "test-project"}', client_type=client_type)

    assert isinstance(exc_info.value, ValueError)
    assert (exc_info.value.model, exc_info.value.client_type) == ("gemini-3.8-flash", "google-official")


@pytest.mark.asyncio
@pytest.mark.parametrize("client_type", ["google-official", "google-genai"])
@pytest.mark.parametrize(
    "tts_config",
    [
        [
            {"voice": "Kore", "speaker": "Joe"},
            {"voice": "Puck", "speaker": "Jane"},
            {"voice": "Charon", "speaker": "Jim"},
        ],
        [{"voice": "Kore", "speaker": "Joe"}, {"voice": "Puck"}],
    ],
    ids=["three speakers", "two speakers, one unnamed"],
)
async def test_gemini_tts_config_rejects_a_speaker_list_it_cannot_voice(
    client_type: str, tts_config: list[dict[str, str]]
):
    client = AutoLLMClient(model="gemini-3.8-flash-tts", api_key="test-key", client_type=client_type)

    with pytest.raises(UnsupportedParameterError) as exc_info:
        async for _ in client.streaming_response(
            messages=[{"role": "user", "content_items": [{"type": "text.done", "text": "Joe: Hi.\nJane: Hello."}]}],
            config={"tts_config": tts_config},
        ):
            pass

    assert exc_info.value.parameter == "tts_config"


def test_a_model_of_no_known_family_asks_for_a_client_type():
    with pytest.raises(RoutingError, match="Pass client_type.*openai-official.*openai-responses") as exc_info:
        AutoLLMClient(model="qwen3.6", api_key="test-key")

    assert isinstance(exc_info.value, ValueError)
    assert (exc_info.value.model, exc_info.value.client_type) == ("qwen3.6", None)


def test_an_unknown_client_type_is_refused_whatever_the_model():
    # a model id is not a client type, and neither are the names of the clients before 0.5.0
    with pytest.raises(RoutingError, match="Unknown client type 'gpt-5.5'") as exc_info:
        AutoLLMClient(model="gpt-5.5", api_key="test-key", client_type="gpt-5.5")

    assert isinstance(exc_info.value, ValueError)
    assert (exc_info.value.model, exc_info.value.client_type) == ("gpt-5.5", "gpt-5.5")


def test_the_environment_names_the_client_when_the_code_does_not(monkeypatch):
    monkeypatch.setenv("CLIENT_TYPE", "openai-chat")

    assert AutoLLMClient(model="gpt-5.5", api_key="test-key")._client.__class__.__name__ == "OpenaiChatClient"
    assert (
        AutoLLMClient(model="gpt-5.5", api_key="test-key", client_type="openai-responses")._client.__class__.__name__
        == "OpenaiResponsesClient"
    )


@pytest.mark.asyncio
async def test_list_supported_models():
    """Test that the registry lists model entries accepted by AutoLLMClient."""
    entries = list_supported_models()
    kimi = next(entry for entry in entries if entry["model"] == "kimi-k3")
    assert kimi["base_url"] == "https://api.moonshot.cn/v1"
    assert kimi["client"] == "moonshot-official"
    assert kimi["context_window"] == 1048576
    assert kimi["input_modalities"] == ["Text", "Image"]
    assert kimi["output_modalities"] == ["Text"]
    # stored in USD (official CNY prices pre-converted at 7 CNY/USD)
    assert kimi["pricing"] == {
        "currency": "USD",
        "prompt_tokens": 2.857143,
        "response_tokens": 14.285714,
        "cached_tokens": 0.285714,
    }

    # Pricing is always the list price: Google's launch discount on the two Gemini flash
    # rows is not recorded here, so the catalog rate is what every entry reports.
    for model in ("gemini-3.8-flash", "gemini-3.6-flash"):
        gemini = next(entry for entry in entries if entry["model"] == model)
        assert gemini["client"] == "google-official"
        assert gemini["pricing"]["prompt_tokens"] == 1.5
        assert gemini["pricing"]["response_tokens"] == 7.5
        assert gemini["pricing"]["cached_tokens"] == 0.15

    kimi_cny = next(entry for entry in list_supported_models(currency="CNY") if entry["model"] == "kimi-k3")
    assert kimi_cny["pricing"]["currency"] == "CNY"
    assert kimi_cny["pricing"]["prompt_tokens"] == pytest.approx(20.0, abs=1e-4)
    assert kimi_cny["pricing"]["response_tokens"] == pytest.approx(100.0, abs=1e-4)
    assert kimi_cny["pricing"]["cached_tokens"] == pytest.approx(2.0, abs=1e-4)

    glm_5_2 = next(entry for entry in entries if entry["model"] == "z-ai/glm-5.2")
    assert glm_5_2["base_url"] == "https://openrouter.ai/api/v1"
    assert glm_5_2["client"] == "zai-official"

    for entry in entries:
        assert {"model", "base_url", "client", "input_modalities", "output_modalities"} <= set(entry)
        client = AutoLLMClient(
            model=entry["model"],
            api_key="test-access,test-secret" if entry["base_url"].startswith("bedrock://") else "test-key",
            base_url=entry["base_url"],
            client_type=entry["client"],
        )
        assert client._client is not None


def test_thinking_tokens_are_billed_at_the_output_price():
    """A turn's thoughts_tokens are output: no row, in either currency, stores a price for them apart."""
    buckets = {"currency", "cached_tokens", "prompt_tokens", "response_tokens"}
    for currency in ("USD", "CNY"):
        priced_apart = [
            entry["model"]
            for entry in list_supported_models(currency=currency)
            if "pricing" in entry and not set(entry["pricing"]) <= buckets
        ]
        assert priced_apart == []

    # Google lists Gemini Omni's text output at $9 beside its $12 video; its thinking costs the $12
    omni = next(entry for entry in list_supported_models() if entry["model"] == "gemini-omni-1.2-flash")
    assert omni["pricing"] == {"currency": "USD", "prompt_tokens": 1.5, "response_tokens": 12.0}


@pytest.mark.asyncio
@pytest.mark.parametrize("model", AVAILABLE_MODELS, ids=[str(model) for model in AVAILABLE_MODELS])
async def test_tool_use(model: Model):
    """Test tool use capability."""
    if not model.support_text:
        pytest.skip(f"Text generation is not supported by {model.name}.")

    client = await _create_client(model)

    # Define a simple weather tool
    weather_tool = {
        "name": "get_weather",
        "description": "Get the current weather in a given location",
        "parameters": {
            "type": "object",
            "properties": {
                "location": {
                    "type": "string",
                    "description": "The city name, e.g. San Francisco",
                },
            },
            "required": ["location"],
        },
    }

    config = {"tools": [weather_tool]}
    tool_call_id = None
    partial_tool_call_data = {}

    message1 = {
        "role": "user",
        "content_items": [
            {
                "type": "text.done",
                "text": "Call get_weather for San Francisco to retrieve the current weather. Do not answer without using the tool.",
            }
        ],
    }
    events1 = []
    async for event in client.streaming_response_stateful(message=message1, config=config):
        await _check_event_integrity(event)
        events1.append(event)
        for item in event["content_items"]:
            if item["type"] == "tool_call.delta":
                if not partial_tool_call_data:
                    partial_tool_call_data = {
                        "name": item["name"],
                        "arguments": item["arguments"],
                        "tool_call_id": item["tool_call_id"],
                    }
                else:
                    partial_tool_call_data["arguments"] += item["arguments"]
            elif item["type"] == "tool_call.done":
                tool_name = item["name"]
                tool_arguments = item["arguments"]
                tool_call_id = item["tool_call_id"]

    assert_stream_grammar(events1)
    # Check if a function call was made
    assert tool_name == weather_tool["name"]
    assert "location" in json.loads(tool_arguments)
    assert tool_call_id is not None
    assert partial_tool_call_data["name"] == tool_name
    assert partial_tool_call_data["tool_call_id"] == tool_call_id
    assert partial_tool_call_data["arguments"] == tool_arguments

    message2 = {
        "role": "user",
        "content_items": [
            {"type": "tool_result.done", "text": "It's 20 degrees in San Francisco.", "tool_call_id": tool_call_id}
        ],
    }
    events2 = []
    text = ""
    async for event in client.streaming_response_stateful(message=message2, config=config):
        await _check_event_integrity(event)
        events2.append(event)
        for item in event["content_items"]:
            if item["type"] == "text.delta":
                text += item["text"]

    assert_stream_grammar(events2)
    assert "20" in text


@pytest.mark.asyncio
@pytest.mark.parametrize("model", AVAILABLE_MODELS, ids=[str(model) for model in AVAILABLE_MODELS])
async def test_tool_result_mixed_with_text(model: Model):
    """A user message mixing a tool result with follow-up text.

    An agent resends an interrupted turn's tool output together with the user's next
    prompt. Protocols that carry tool results and user text as separate entries (Gemini's
    function_result and user_input steps, say) split the message; the model must still see
    both halves.
    """
    if not model.support_text:
        pytest.skip(f"Text generation is not supported by {model.name}.")

    client = await _create_client(model)

    weather_tool = {
        "name": "get_weather",
        "description": "Get the current weather in a given location",
        "parameters": {
            "type": "object",
            "properties": {
                "location": {
                    "type": "string",
                    "description": "The city name, e.g. San Francisco",
                },
            },
            "required": ["location"],
        },
    }

    config = {"tools": [weather_tool]}
    tool_call_id = None

    message1 = {
        "role": "user",
        "content_items": [
            {
                "type": "text.done",
                "text": "Call get_weather for San Francisco to retrieve the current weather. Do not answer without using the tool.",
            }
        ],
    }
    events1 = []
    async for event in client.streaming_response_stateful(message=message1, config=config):
        await _check_event_integrity(event)
        events1.append(event)
        for item in event["content_items"]:
            if item["type"] == "tool_call.done":
                tool_call_id = item["tool_call_id"]
    assert_stream_grammar(events1)
    assert tool_call_id is not None

    message2 = {
        "role": "user",
        "content_items": [
            {"type": "tool_result.done", "text": "It's 20 degrees in San Francisco.", "tool_call_id": tool_call_id},
            {
                "type": "text.done",
                "text": "Answer with the temperature, and end your reply with the exact word BANANA.",
            },
        ],
    }
    events2 = []
    text = ""
    async for event in client.streaming_response_stateful(message=message2, config=config):
        await _check_event_integrity(event)
        events2.append(event)
        for item in event["content_items"]:
            if item["type"] == "text.delta":
                text += item["text"]

    assert_stream_grammar(events2)
    # "20" proves the tool result reached the model; "BANANA" proves the text riding
    # in the same universal message reached it too.
    assert "20" in text
    assert "BANANA" in text.upper()


@pytest.mark.asyncio
@pytest.mark.parametrize("model", AVAILABLE_MODELS, ids=[str(model) for model in AVAILABLE_MODELS])
async def test_system_prompt(model: Model):
    """Test system prompt capability."""
    if not model.support_text:
        pytest.skip(f"Text generation is not supported by {model.name}.")

    client = await _create_client(model)
    messages = [{"role": "user", "content_items": [{"type": "text.done", "text": "Hello"}]}]
    config = {
        "system_prompt": "You are a kitten. Every reply MUST contain the exact word 'meow' — "
        "never a variant like 'mreow' or a *purrs* action instead."
    }

    events = []
    text = ""
    async for event in client.streaming_response(messages=messages, config=config):
        await _check_event_integrity(event)
        events.append(event)
        for item in event["content_items"]:
            if item["type"] == "text.delta":
                text += item["text"]

    assert_stream_grammar(events)
    assert "meow" in text.lower()


@pytest.mark.asyncio
@pytest.mark.parametrize("model", AVAILABLE_MODELS, ids=[str(model) for model in AVAILABLE_MODELS])
async def test_image_understanding(model: Model):
    """Test image understanding with a URL."""
    if not model.support_image_understanding:
        pytest.skip(f"Image understanding is not supported by {model.name}.")

    client = await _create_client(model)
    config = {}
    messages = [
        {
            "role": "user",
            "content_items": [
                {"type": "text.done", "text": "What's in this image? Describe it briefly."},
                {"type": "image_url.done", "image_url": IMAGE},
            ],
        }
    ]
    events = []
    text = ""
    async for event in client.streaming_response(messages=messages, config=config):
        await _check_event_integrity(event)
        events.append(event)
        for item in event["content_items"]:
            if item["type"] == "text.delta":
                text += item["text"]

    assert_stream_grammar(events)
    assert any(keyword in text.lower() for keyword in IMAGE_KEYWORDS)


@pytest.mark.asyncio
@pytest.mark.parametrize("model", AVAILABLE_MODELS, ids=[str(model) for model in AVAILABLE_MODELS])
async def test_image_understanding_base64(model: Model):
    """Test image understanding with base64 encoded image."""
    if not model.support_image_understanding:
        pytest.skip(f"Image understanding is not supported by {model.name}.")

    client = await _create_client(model)
    config = {}

    async with httpx.AsyncClient() as http_client:
        response = await http_client.get(IMAGE)
        image_bytes = response.content
    base64_image = base64.b64encode(image_bytes).decode("utf-8")
    mime_type, _ = mimetypes.guess_type(IMAGE)

    # Create data URI
    data_uri = f"data:{mime_type};base64,{base64_image}"
    messages = [
        {
            "role": "user",
            "content_items": [
                {"type": "text.done", "text": "What's in this image? Describe it briefly."},
                {"type": "image_url.done", "image_url": data_uri},
            ],
        }
    ]
    events = []
    text = ""
    async for event in client.streaming_response(messages=messages, config=config):
        await _check_event_integrity(event)
        events.append(event)
        for item in event["content_items"]:
            if item["type"] == "text.delta":
                text += item["text"]

    assert_stream_grammar(events)
    assert any(keyword in text.lower() for keyword in IMAGE_KEYWORDS)


@pytest.mark.asyncio
@pytest.mark.parametrize("model", AVAILABLE_MODELS, ids=[str(model) for model in AVAILABLE_MODELS])
async def test_tool_result_with_image(model: Model):
    """Test tool result with image_url."""
    if not model.support_image_understanding:
        pytest.skip(f"Image in tool result is not supported by {model.name}.")

    client = await _create_client(model)

    # Define a tool that returns an image
    image_tool = {
        "name": "get_image",
        "description": "Get an image URL",
        "parameters": {
            "type": "object",
            "properties": {
                "seed": {
                    "type": "integer",
                    "description": "The random seed to retrieve the image.",
                },
            },
            "required": ["seed"],
        },
    }

    config = {"tools": [image_tool]}
    tool_call_id = None

    # Prescriptive on purpose: this test covers a tool *result* carrying an image, so reaching
    # that state is setup. Natural tool selection is covered by test_tool_use.
    tool_prompt = (
        "Call get_image exactly once with seed 42. Make that function call your only action "
        "this turn, then describe the returned image briefly."
    )
    message1 = {"role": "user", "content_items": [{"type": "text.done", "text": tool_prompt}]}
    events1 = []
    async for event in client.streaming_response_stateful(message=message1, config=config):
        await _check_event_integrity(event)
        events1.append(event)
        for item in event["content_items"]:
            if item["type"] == "tool_call.done":
                tool_name = item["name"]
                tool_call_id = item["tool_call_id"]

    assert_stream_grammar(events1)
    assert tool_name == image_tool["name"]
    assert tool_call_id is not None

    message2 = {
        "role": "user",
        "content_items": [
            {
                "type": "tool_result.done",
                "text": "Here is the result image:",
                "images": [IMAGE],
                "tool_call_id": tool_call_id,
            }
        ],
    }
    events2 = []
    text = ""
    async for event in client.streaming_response_stateful(message=message2, config=config):
        await _check_event_integrity(event)
        events2.append(event)
        for item in event["content_items"]:
            if item["type"] == "text.delta":
                text += item["text"]

    assert_stream_grammar(events2)
    assert any(keyword in text.lower() for keyword in IMAGE_KEYWORDS)


@pytest.mark.asyncio
@pytest.mark.parametrize("model", AVAILABLE_MODELS, ids=[str(model) for model in AVAILABLE_MODELS])
async def test_image_generation(model: Model):
    """Test streamed image generation output."""
    if not model.support_image_generation:
        pytest.skip(f"Image generation is not supported by {model.name}.")

    client = await _create_client(model)
    events = []
    async for event in client.streaming_response(
        messages=[
            {
                "role": "user",
                "content_items": [
                    {
                        "type": "text.done",
                        "text": "Generate a cozy watercolor illustration of two white flowers with raindrops.",
                    }
                ],
            }
        ],
        config={"image_config": {"aspect_ratio": "1:1", "resolution": "2K"}},
    ):
        await _check_event_integrity(event)
        events.append(event)

    assert_stream_grammar(events)
    inline_items = [item for event in events for item in event["content_items"] if item["type"] == "inline_data.done"]
    assert inline_items, f"No inline data returned for generated image by {model.name}"
    assert any("image/" in item["mime_type"] for item in inline_items)
    assert all(isinstance(item["data"], bytes) and item["data"] for item in inline_items)


def _reference_png() -> bytes:
    """A 512x512 PNG, a red circle top left and a blue square bottom right on white, built here."""
    rows = bytearray()
    for y in range(512):
        rows.append(0)
        for x in range(512):
            if (x - 154) ** 2 + (y - 154) ** 2 <= 102**2:
                rows += b"\xd0\x20\x20"
            elif 307 <= x < 461 and 307 <= y < 461:
                rows += b"\x20\x40\xd0"
            else:
                rows += b"\xff\xff\xff"

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 512, 512, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(bytes(rows)))
        + chunk(b"IEND", b"")
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("model", AVAILABLE_MODELS, ids=[str(model) for model in AVAILABLE_MODELS])
async def test_image_generation_with_reference(model: Model):
    """Test image generation from a reference image sent with the prompt."""
    if not model.support_image_reference:
        pytest.skip(f"Reference images are not supported by {model.name}.")

    client = await _create_client(model)
    events = []
    async for event in client.streaming_response(
        messages=[
            {
                "role": "user",
                "content_items": [
                    {
                        "type": "text.done",
                        "text": "Redraw this image with the same two shapes in the same places, but swap their colors.",
                    },
                    {"type": "inline_data.done", "data": _reference_png(), "mime_type": "image/png"},
                ],
            }
        ],
        config={"image_config": {"aspect_ratio": "1:1", "resolution": "2K"}},
    ):
        await _check_event_integrity(event)
        events.append(event)

    assert_stream_grammar(events)
    inline_items = [item for event in events for item in event["content_items"] if item["type"] == "inline_data.done"]
    assert len(inline_items) == 1, f"Expected one image from the reference by {model.name}"
    assert inline_items[0]["mime_type"].startswith("image/")
    assert isinstance(inline_items[0]["data"], bytes) and inline_items[0]["data"]


@pytest.mark.asyncio
@pytest.mark.parametrize("model", AVAILABLE_MODELS, ids=[str(model) for model in AVAILABLE_MODELS])
async def test_video_generation(model: Model):
    """Test a generated video, which arrives whole as one inline data item."""
    if not model.support_video_generation:
        pytest.skip(f"Video generation is not supported by {model.name}.")

    client = await _create_client(model)
    events = []
    async for event in client.streaming_response(
        messages=[
            {
                "role": "user",
                "content_items": [
                    {
                        "type": "text.done",
                        "text": "A paper boat drifting down a calm forest stream. One continuous shot, no dialogue.",
                    }
                ],
            }
        ],
        config={"video_config": {"aspect_ratio": "9:16", "resolution": "360p", "duration": 3}},
    ):
        await _check_event_integrity(event)
        events.append(event)

    assert_stream_grammar(events)
    inline_items = [item for event in events for item in event["content_items"] if item["type"] == "inline_data.done"]
    assert inline_items, f"No inline data returned for generated video by {model.name}"
    assert any("video/" in item["mime_type"] for item in inline_items)
    assert all(isinstance(item["data"], bytes) and item["data"] for item in inline_items)


@pytest.mark.asyncio
@pytest.mark.parametrize("model", AVAILABLE_MODELS, ids=[str(model) for model in AVAILABLE_MODELS])
async def test_tts_generation_single_speaker(model: Model):
    """Test single-speaker TTS output."""
    if not model.support_tts:
        pytest.skip(f"TTS is not supported by {model.name}.")

    client = await _create_client(model)
    events = []
    async for event in client.streaming_response(
        messages=[
            {
                "role": "user",
                "content_items": [
                    {
                        "type": "text.done",
                        "text": "Say cheerfully: Have a wonderful day!",
                    }
                ],
            }
        ],
        config={},
    ):
        await _check_event_integrity(event)
        events.append(event)

    assert_stream_grammar(events)
    inline_items = [item for event in events for item in event["content_items"] if item["type"] == "inline_data.done"]
    assert inline_items, f"No inline data returned for TTS output by {model.name}"
    assert any("audio/" in item["mime_type"] for item in inline_items)
    assert all(isinstance(item["data"], bytes) and item["data"] for item in inline_items)


@pytest.mark.asyncio
@pytest.mark.parametrize("model", AVAILABLE_MODELS, ids=[str(model) for model in AVAILABLE_MODELS])
async def test_transcription(model: Model):
    """Test transcription: one message of audio, answered by its text."""
    if not model.support_transcription:
        pytest.skip(f"Transcription is not supported by {model.name}.")

    async with httpx.AsyncClient(follow_redirects=True) as http:
        response = await http.get(AUDIO)
        response.raise_for_status()

    client = await _create_client(model)
    events = []
    async for event in client.streaming_response(
        messages=[
            {
                "role": "user",
                "content_items": [{"type": "inline_data.done", "data": response.content, "mime_type": "audio/wav"}],
            }
        ],
        config={},
    ):
        await _check_event_integrity(event)
        events.append(event)

    assert_stream_grammar(events)
    text = "".join(item["text"] for event in events for item in event["content_items"] if item["type"] == "text.done")
    assert "country" in text.lower()
    assert events[-1]["finish_reason"] == "stop"
    assert events[-1]["usage_metadata"]["prompt_tokens"] > 0


@pytest.mark.asyncio
@pytest.mark.parametrize("model", AVAILABLE_MODELS, ids=[str(model) for model in AVAILABLE_MODELS])
async def test_embedding(model: Model):
    """Test streamed text embedding with dimensions configuration."""
    if not model.support_embedding:
        pytest.skip(f"Embedding is not supported by {model.name}.")

    client = await _create_client(model)
    messages = [
        {"role": "user", "content_items": [{"type": "text.done", "text": "Hello world"}]},
        {
            "role": "user",
            "content_items": [{"type": "text.done", "text": "Goodbye "}, {"type": "text.done", "text": "world"}],
        },
    ]

    events = []
    async for event in client.streaming_response(
        messages=messages,
        config={"embedding_config": {"dimensions": 768}},
    ):
        await _check_event_integrity(event)
        events.append(event)

    assert_stream_grammar(events)
    embedding_items = [item for event in events for item in event["content_items"] if item["type"] == "embedding.done"]
    assert len(embedding_items) == 2
    for item in embedding_items:
        assert len(item["embedding"]) == 768
        assert all(isinstance(v, float) for v in item["embedding"])


@pytest.mark.asyncio
@pytest.mark.parametrize("model", AVAILABLE_MODELS, ids=[str(model) for model in AVAILABLE_MODELS])
async def test_web_search(model: Model):
    """Test web search: one request per message, each answered by one web tool item of at most count results."""
    if model.support_webtool != "search":
        pytest.skip(f"Web search is not supported by {model.name}.")

    client = await _create_client(model)
    messages = [
        {"role": "user", "content_items": [{"type": "text.done", "text": "Python programming language"}]},
        {
            "role": "user",
            "content_items": [{"type": "text.done", "text": "TypeScript "}, {"type": "text.done", "text": "handbook"}],
        },
    ]

    events = []
    async for event in client.streaming_response(messages=messages, config={"webtool_config": {"count": 3}}):
        await _check_event_integrity(event)
        events.append(event)

    assert_stream_grammar(events)
    webtool_items = [item for event in events for item in event["content_items"] if item["type"] == "webtool.done"]
    assert len(webtool_items) == 2
    for item in webtool_items:
        assert 1 <= len(item["webdata"]) <= 3
        for page in item["webdata"]:
            assert page["url"].startswith("http")
            assert page["title"] or page["content"]
    assert events[-1]["finish_reason"] == "stop"
    assert events[-1]["usage_metadata"]["prompt_tokens"] > 0


@pytest.mark.asyncio
@pytest.mark.parametrize("model", AVAILABLE_MODELS, ids=[str(model) for model in AVAILABLE_MODELS])
async def test_web_fetch(model: Model):
    """Test page fetch: the one page read, as one web tool item."""
    if model.support_webtool != "fetch":
        pytest.skip(f"Page fetch is not supported by {model.name}.")

    client = await _create_client(model)
    messages = [{"role": "user", "content_items": [{"type": "text.done", "text": "https://example.com"}]}]

    events = []
    async for event in client.streaming_response(messages=messages, config={}):
        await _check_event_integrity(event)
        events.append(event)

    assert_stream_grammar(events)
    webtool_items = [item for event in events for item in event["content_items"] if item["type"] == "webtool.done"]
    assert len(webtool_items) == 1
    [page] = webtool_items[0]["webdata"]
    assert page["url"].startswith("https://example.com")
    assert "Example Domain" in page["title"]
    assert page["content"]
    assert events[-1]["finish_reason"] == "stop"
    assert events[-1]["usage_metadata"]["prompt_tokens"] > 0


if __name__ == "__main__":
    import asyncio

    asyncio.run(test_tool_use(Model(name=os.getenv("MODEL", "gpt-5.5"))))
