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

import json
import re

import pytest
from flask import Flask

from mmsp import list_supported_models
from mmsp.abort_signal import AbortSignal
from mmsp.integration import playground
from mmsp.integration.playground import create_chat_app
from mmsp.types import text_counts


EVENTS = [
    {
        "role": "assistant",
        "event_type": "delta",
        "content_items": [{"type": "text.delta", "text": "Hi"}],
        "usage_metadata": None,
        "finish_reason": None,
        "created_at": 0,
    },
    {
        "role": "assistant",
        "event_type": "delta",
        "content_items": [{"type": "text.done", "text": "Hi"}],
        "usage_metadata": None,
        "finish_reason": None,
        "created_at": 0,
    },
    {
        "role": "assistant",
        "event_type": "stop",
        "content_items": [],
        "usage_metadata": {
            "cached_tokens": None,
            "prompt_tokens": text_counts(3),
            "thoughts_tokens": None,
            "response_tokens": text_counts(1),
        },
        "finish_reason": "stop",
        "created_at": 0,
    },
]


def _sse_events(body: bytes) -> list[str]:
    return [chunk.removeprefix("data: ") for chunk in body.decode().split("\n\n") if chunk]


def test_create_chat_app():
    """Test chat app creation."""
    app = create_chat_app()
    assert app is not None
    assert isinstance(app, Flask)


def test_chat_app_index_route():
    """Test that the index route serves the chat UI."""
    app = create_chat_app()

    with app.test_client() as client:
        response = client.get("/")
        assert response.status_code == 200
        assert b"MMSP Playground" in response.data
        assert b'<h1 class="brand-name">MMSP</h1>' in response.data
        assert b"messagesContainer" in response.data
        assert b"messageInput" in response.data
        assert b'id="modelCombobox"' in response.data
        assert b'id="thinkingLevelCombobox"' in response.data
        assert b'id="thinkingSummaryCombobox"' in response.data
        assert b'id="toolChoiceCombobox"' in response.data
        assert b'data-combobox-option data-value="gpt-6.2-sol"' in response.data
        assert b'data-value="text-embedding-3-large"' in response.data
        assert b"getSelectedClientType()" in response.data
        assert b'id="clientTypeCombobox"' in response.data
        # the server hands the page its client types and their default endpoints
        assert b"__PLAYGROUND_DEFAULTS__" not in response.data
        assert b'"openai-official"' in response.data
        assert b"toggleCombobox('modelCombobox')" in response.data
        assert b"selectComboboxOption('modelCombobox', this)" in response.data
        assert b"customModelInput" in response.data
        assert b"handleModelSelectChange()" in response.data
        assert b"modelDropdown" not in response.data
        assert b"toggleModelMenu()" not in response.data
        assert b"<select" not in response.data
        assert b"<datalist" not in response.data
        assert b"apiKeyInput" in response.data
        assert b'id="listModelsButton"' in response.data
        assert b'id="extraHeadersInput"' in response.data
        assert b'id="listModelsError"' in response.data
        assert b"addListedModels(" in response.data
        assert b"getSelectedClientType()" in response.data
        assert b'id="clientTypeCombobox"' in response.data
        # the server hands the page its client types and their default endpoints
        assert b"__PLAYGROUND_DEFAULTS__" not in response.data
        assert b'"openai-official"' in response.data
        assert b"handleClientTypeChange()" in response.data
        assert b"handleBaseUrlInput()" in response.data
        # an entry is a model id, a client type, an API key and a base URL, and the selected one is the element
        assert b"handleApiKeyInput()" in response.data
        assert b"entryKey(" in response.data
        assert b'[aria-selected="true"]' in response.data
        assert b">Connection</span>" in response.data
        assert b">Generation</span>" in response.data
        assert b"getExtraHeaders()" in response.data
        assert b"listModels()" in response.data
        assert b"/api/models" in response.data
        assert b"fetch('/api/registry')" in response.data
        assert b"apiKeyVisibilityToggle" in response.data
        assert b"toggleApiKeyVisibility()" in response.data
        assert b'id="stopButton"' in response.data
        assert b"stopGeneration()" in response.data
        assert b"currentAbortController.abort()" in response.data
        assert b"/api/abort" in response.data
        assert b'id="apiKeyVisibilityShowIcon" class="hidden"' in response.data
        assert b'id="apiKeyVisibilityHideIcon" xmlns=' in response.data
        assert b"baseUrlInput" in response.data
        assert b"type: 'text.done', text: message" in response.data
        assert b"type: 'image_url.done', image_url: img" in response.data
        assert b"type: 'inline_data.done', data: clip.data, mime_type: clip.mimeType" in response.data
        assert b'accept="image/*,audio/*"' in response.data
        assert b"event.event_type === 'stop'" in response.data
        assert b"item.type === 'text.delta'" in response.data
        assert b"item.type === 'thinking.done'" in response.data
        assert b"item.type === 'tool_call.done'" in response.data
        assert b"item.type.endsWith('.done')" in response.data
        assert b"event.error" in response.data
        assert b"partial_tool_call" not in response.data
        assert b"renderEmbedding" in response.data
        assert b"item.embedding.slice(0, 5)" in response.data
        assert b"appendAudioChunk(contentDiv, item, audioStream)" in response.data
        # raw PCM plays as it streams, each fragment scheduled behind the one before it
        assert b"playPcmChunk(audioStream, item.data)" in response.data
        assert b"finalizeAudioStream(audioStream)" in response.data
        assert b"renderAudioPlayer(audioStream.mimeType, audioStream.chunks)" in response.data
        assert b"finalizeAudioStream(audioStream, true)" in response.data
        assert b"audioStream.container.querySelector('audio').play()" in response.data
        assert b"assistantCard.insertAdjacentHTML('beforeend', metadataHtml)" in response.data
        assert b"mmsp.playground.config" in response.data
        assert b"restoreConfig()" in response.data
        assert b"pcmBase64ToWavDataUrl" not in response.data
        assert b"assistantCard.innerHTML +=" not in response.data
        assert b'href="/tracer/"' in response.data
        assert b'target="_blank"' in response.data
        assert b"Open Tracer" in response.data
        assert response.data.index(b'<h1 class="brand-name">') < response.data.index(b">GitHub<")
        assert response.data.index(b">GitHub<") < response.data.index(b">Open Tracer<")
        assert b'href="/server/"' in response.data
        assert b"Open Server" in response.data
        assert response.data.index(b">Open Tracer<") < response.data.index(b">Open Server<")
        assert b"temperatureInput" not in response.data
        assert b"maxTokensInput" not in response.data
        # a message sent to another entry starts a new conversation under a divider, and the hint says so first
        assert b'id="composerHint"' in response.data
        assert b"startNewConversation()" in response.data
        assert b"switchPending()" in response.data
        assert b"conversationEntry" in response.data
        assert b'class="divider"' in response.data
        assert b"the messages above are not sent" in response.data
        assert b"Enter starts a new conversation with" in response.data


def test_chat_app_api_chat_no_message():
    """Test that API returns error when no message is provided."""
    app = create_chat_app()

    with app.test_client() as client:
        response = client.post("/api/chat", json={})
        assert response.status_code == 400
        data = response.get_json()
        assert "error" in data
        assert "No message provided" in data["error"]


def test_chat_app_mounts_tracer():
    """Test that the playground app also serves tracer on the same port."""
    app = create_chat_app()

    with app.test_client() as client:
        response = client.get("/tracer/")
        assert response.status_code == 200
        assert b"Tracer" in response.data
        assert b'href="/tracer/"' in response.data


def test_chat_app_mounts_server_page():
    """Test that the playground app also serves the server page on the same port."""
    app = create_chat_app()

    with app.test_client() as client:
        response = client.get("/server/")
        assert response.status_code == 200
        assert b"MMSP Server" in response.data
        assert b'id="serverToggle"' in response.data
        assert b'href="/server/"' in response.data


def test_chat_app_lists_the_models_the_endpoint_serves(monkeypatch):
    """Test that the playground lists models through the configured client options."""
    captured = {}

    class FakeClient:
        def __init__(
            self, model, api_key=None, base_url=None, client_type=None, default_headers=None, on_unknown_event=None
        ):
            captured["client_options"] = {
                "model": model,
                "api_key": api_key,
                "base_url": base_url,
                "client_type": client_type,
                "default_headers": default_headers,
            }

        async def list_models(self):
            return ["gpt-5.6", "claude-sonnet-5"]

    monkeypatch.setattr(playground, "AutoLLMClient", FakeClient)

    app = create_chat_app()
    with app.test_client() as client:
        response = client.post(
            "/api/models",
            json={"config": {"model": "gpt-5.6", "api_key": "test-key", "base_url": "https://relay.test/v1"}},
        )

    assert response.status_code == 200
    assert response.get_json() == {"models": ["gpt-5.6", "claude-sonnet-5"]}
    assert captured["client_options"] == {
        "model": "gpt-5.6",
        "api_key": "test-key",
        "base_url": "https://relay.test/v1",
        "client_type": None,
        "default_headers": None,
    }


def test_chat_app_reports_a_failed_model_listing(monkeypatch):
    """Test that a rejected listing reaches the UI as an error rather than an empty list."""

    class FailingClient:
        def __init__(
            self, model, api_key=None, base_url=None, client_type=None, default_headers=None, on_unknown_event=None
        ):
            pass

        async def list_models(self):
            raise RuntimeError("401 unauthorized")

    monkeypatch.setattr(playground, "AutoLLMClient", FailingClient)

    app = create_chat_app()
    with app.test_client() as client:
        response = client.post("/api/models", json={"config": {"model": "gpt-5.6"}})

    assert response.status_code == 400
    assert "401 unauthorized" in response.get_json()["error"]


def test_chat_app_names_the_key_an_empty_key_field_sends(monkeypatch):
    """Test that the key route names the variable a client reads and shows the key's last four characters only."""
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-0123456789abcd")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "short")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("MMSP_API_KEY", raising=False)

    app = create_chat_app()
    with app.test_client() as client:

        def source(config):
            response = client.post("/api/key", json={"config": config})
            assert response.status_code == 200
            assert "0123456789" not in response.get_data(as_text=True)
            return response.get_json()

        openai = {"source": "env", "variable": "OPENAI_API_KEY", "masked": "\u2022\u2022\u2022\u2022abcd"}
        assert source({"model": "gpt-6.1-sol"}) == openai
        # the client's own default endpoint takes the key as no base URL does, and a key typed in is not looked at
        assert (
            source({"model": "gpt-6.1-sol", "base_url": "https://api.openai.com/v1/", "api_key": "sk-typed"}) == openai
        )
        # a key shorter than twelve characters shows none of them
        assert source({"model": "deepseek-asr"}) == {
            "source": "env",
            "variable": "DEEPSEEK_API_KEY",
            "masked": "\u2022\u2022\u2022\u2022",
        }
        assert source({"model": "claude-opus-5-5"}) == {"source": "unset", "variable": "ANTHROPIC_API_KEY"}
        assert source({"model": "gpt-6.1-sol", "base_url": "https://relay.test/v1"}) == {"source": "required"}
        assert source({"model": "local", "client_type": "mmsp"}) == {"source": "keyless"}
        assert source({"model": "local", "client_type": "mmsp", "base_url": "http://10.0.0.2:25752/v1"}) == {
            "source": "keyless"
        }
        assert source({"model": "llama-4"}) == {"source": "unknown"}


def test_chat_app_page_records_from_the_microphone_and_asks_where_the_key_comes_from():
    """Test that the page records a WAV clip from the microphone and shows where an empty key field takes its key."""
    app = create_chat_app()
    with app.test_client() as client:
        page = client.get("/").get_data(as_text=True)

    assert 'id="micButton"' in page
    assert "toggleRecording()" in page
    assert "encodeWav(" in page
    assert "mimeType: 'audio/wav'" in page
    assert "fetch('/api/key'" in page
    assert "key-missing" in page


def test_chat_app_page_declares_each_function_once():
    """Test that the page script declares no function twice, since the later one silently replaces the first."""
    app = create_chat_app()
    with app.test_client() as client:
        page = client.get("/").get_data(as_text=True)

    names = re.findall(r"^\s*(?:async\s+)?function\s+(\w+)\s*\(", page, re.MULTILINE)
    assert len(names) > 50
    assert sorted({name for name in names if names.count(name) > 1}) == []


def test_chat_app_serves_the_registry_to_the_model_menu():
    """Test that the model menu gets every registry entry, as its model id, client type and base URL only."""
    app = create_chat_app()

    with app.test_client() as client:
        response = client.get("/api/registry")

    assert response.status_code == 200
    models = response.get_json()["models"]
    assert len(models) == len(list_supported_models())
    assert {key for entry in models for key in entry} == {"model", "client", "base_url"}
    assert {"model": "gpt-6.1-sol", "client": "openai-official", "base_url": "https://api.openai.com/v1"} in models


# the level menu follows the chosen model, client type and base URL: a registry row's ``thinking`` where
# one matches, else the client's, and nothing where the client sends no level
@pytest.mark.parametrize(
    ("config", "expected"),
    [
        pytest.param(
            {"model": "gpt-6.1-terra", "client_type": "openai-official"},
            {
                "thinking": {
                    "levels": ["none", "low", "medium", "high", "xhigh", "max"],
                    "default": "medium",
                    "applies_as": {},
                }
            },
            id="a model that tells all six apart",
        ),
        pytest.param(
            {"model": "deepseek-flash", "client_type": "deepseek-official"},
            {
                "thinking": {
                    "levels": ["none", "low", "high", "max"],
                    "default": "high",
                    "applies_as": {"medium": "high", "xhigh": "high"},
                }
            },
            id="a model that runs some levels as others",
        ),
        pytest.param(
            {"model": "gemini-3.1-flash-lite", "client_type": "google-official"},
            {
                "thinking": {
                    "levels": ["low", "medium", "high"],
                    "default": "medium",
                    "applies_as": {"none": "low", "xhigh": "high", "max": "high"},
                }
            },
            id="a model that cannot turn thinking off",
        ),
        pytest.param(
            {
                "model": "accounts/fireworks/models/glm-5p3",
                "client_type": "openai-chat",
                "base_url": "https://api.fireworks.ai/inference/v1",
            },
            {},
            id="a catalog endpoint not verified to take reasoning_effort",
        ),
        pytest.param(
            {
                "model": "accounts/fireworks/models/kimi-k3",
                "client_type": "openai-chat",
                "base_url": "https://api.fireworks.ai/inference/v1/",
            },
            {"thinking": {"levels": ["none", "low", "high", "max"], "default": "max", "applies_as": {}}},
            id="a catalog endpoint that states its levels",
        ),
        pytest.param(
            {
                "model": "kimi-k3.2-flash",
                "client_type": "openai-chat",
                "base_url": "https://opencode.ai/inference/go/openai/v1",
            },
            {"thinking": {"levels": ["low", "high", "max"], "default": "high", "applies_as": {}}},
            id="OpenCode Go kimi-k3.2-flash",
        ),
        pytest.param(
            {
                "model": "minimax-m4",
                "client_type": "openai-chat",
                "base_url": "https://opencode.ai/inference/go/openai/v1",
            },
            {"thinking": {"levels": ["low", "medium", "high", "xhigh", "max"], "default": "max", "applies_as": {}}},
            id="OpenCode Go minimax-m4",
        ),
        pytest.param(
            {
                "model": "hy4-flash",
                "client_type": "openai-chat",
                "base_url": "https://opencode.ai/inference/go/openai/v1",
            },
            {"thinking": {"levels": ["none", "high"], "default": "high", "applies_as": {}}},
            id="OpenCode Go hy4-flash",
        ),
        pytest.param(
            {"model": "my-model", "client_type": "openai-chat", "base_url": "https://llm.example.test/v1"},
            {
                "thinking": {
                    "levels": ["none", "low", "medium", "high", "xhigh", "max"],
                    "default": "high",
                    "applies_as": {},
                }
            },
            id="a model id typed in for an endpoint the registry does not list",
        ),
        pytest.param({"model": "my-model"}, {}, id="a model id with no client type to route it"),
    ],
)
def test_chat_app_lists_the_thinking_levels_of_the_chosen_model(config, expected):
    app = create_chat_app()

    with app.test_client() as client:
        response = client.post("/api/thinking", json={"config": config})

    assert response.status_code == 200
    assert response.get_json() == expected


def test_chat_app_uses_client_connection_options(monkeypatch):
    """Test that playground client options do not leak into request config."""
    captured = {}

    class FakeClient:
        def __init__(
            self, model, api_key=None, base_url=None, client_type=None, default_headers=None, on_unknown_event=None
        ):
            captured["client_options"] = {
                "model": model,
                "api_key": api_key,
                "base_url": base_url,
                "client_type": client_type,
                "default_headers": default_headers,
            }

        async def streaming_response_stateful(self, message, config, signal=None):
            captured["request_config"] = config
            captured["signal"] = signal
            for event in EVENTS:
                yield event

        def clear_history(self):
            pass

    playground._session_clients.clear()
    playground._session_client_options.clear()
    monkeypatch.setattr(playground, "AutoLLMClient", FakeClient)

    app = create_chat_app()
    with app.test_client() as client:
        response = client.post(
            "/api/chat",
            json={
                "session_id": "connection-options",
                "message": {"role": "user", "content_items": [{"type": "text.done", "text": "Hello"}]},
                "config": {
                    "model": "gpt-5.5",
                    "api_key": "test-key",
                    "base_url": "https://example.test/v1",
                    "client_type": "openai-official",
                    "default_headers": {"X-Title": "MMSP"},
                    "thinking_level": "low",
                },
            },
        )

        assert response.status_code == 200
        assert b"data:" in response.data

    assert captured["client_options"] == {
        "model": "gpt-5.5",
        "api_key": "test-key",
        "base_url": "https://example.test/v1",
        "client_type": "openai-official",
        "default_headers": {"X-Title": "MMSP"},
    }
    assert captured["request_config"] == {"thinking_level": "low", "session_id": "connection-options"}
    assert isinstance(captured["signal"], AbortSignal)


def test_chat_app_sends_the_conversation_id_as_session_id(monkeypatch):
    """Test that the page's conversation id is the request's session_id, and the fallback session sends none."""
    configs = []

    class FakeClient:
        def __init__(
            self, model, api_key=None, base_url=None, client_type=None, default_headers=None, on_unknown_event=None
        ):
            pass

        async def streaming_response_stateful(self, message, config, signal=None):
            configs.append(config)
            for event in EVENTS:
                yield event

        def clear_history(self):
            pass

    playground._session_clients.clear()
    playground._session_client_options.clear()
    monkeypatch.setattr(playground, "AutoLLMClient", FakeClient)

    message = {"role": "user", "content_items": [{"type": "text.done", "text": "Hello"}]}
    app = create_chat_app()
    with app.test_client() as client:
        for body in (
            {"session_id": "0f8e4c3a-5b1d-4e2f-9a7c-6d5e4f3a2b1c", "message": message, "config": {"model": "gpt-5.5"}},
            {"message": message, "config": {"model": "gpt-5.5"}},
            {"session_id": "page", "message": message, "config": {"model": "gpt-5.5", "session_id": "caller"}},
        ):
            response = client.post("/api/chat", json=body)
            assert _sse_events(response.data)[-1] == "[DONE]"

    assert configs == [{"session_id": "0f8e4c3a-5b1d-4e2f-9a7c-6d5e4f3a2b1c"}, {}, {"session_id": "caller"}]
    playground._session_clients.clear()
    playground._session_client_options.clear()


def test_chat_app_accepts_large_image_payload(monkeypatch):
    """Test that playground accepts image payloads above small JSON defaults."""
    captured = {}

    class FakeClient:
        def __init__(
            self, model, api_key=None, base_url=None, client_type=None, default_headers=None, on_unknown_event=None
        ):
            pass

        async def streaming_response_stateful(self, message, config, signal=None):
            captured["message"] = message
            captured["signal"] = signal
            for event in EVENTS:
                yield event

        def clear_history(self):
            pass

    playground._session_clients.clear()
    playground._session_client_options.clear()
    monkeypatch.setattr(playground, "AutoLLMClient", FakeClient)

    large_image = f"data:image/png;base64,{'a' * 150_000}"
    app = create_chat_app()
    with app.test_client() as client:
        response = client.post(
            "/api/chat",
            json={
                "session_id": "large-image",
                "message": {"role": "user", "content_items": [{"type": "image_url.done", "image_url": large_image}]},
                "config": {"model": "gpt-5.5"},
            },
        )

        assert response.status_code == 200
        assert b"data:" in response.data

    assert captured["message"]["content_items"][0] == {"type": "image_url.done", "image_url": large_image}
    assert isinstance(captured["signal"], AbortSignal)


def test_chat_app_hands_an_attached_audio_file_to_the_client_as_bytes(monkeypatch):
    """Test that the page's base64 audio reaches the client as the item's bytes."""
    captured = {}

    class FakeClient:
        def __init__(
            self, model, api_key=None, base_url=None, client_type=None, default_headers=None, on_unknown_event=None
        ):
            pass

        async def streaming_response_stateful(self, message, config, signal=None):
            captured["message"] = message
            for event in EVENTS:
                yield event

        def get_history(self):
            return []

        def set_history(self, history):
            pass

        def clear_history(self):
            pass

    playground._session_clients.clear()
    playground._session_client_options.clear()
    monkeypatch.setattr(playground, "AutoLLMClient", FakeClient)

    app = create_chat_app()
    with app.test_client() as client:
        response = client.post(
            "/api/chat",
            json={
                "session_id": "audio",
                "message": {
                    "role": "user",
                    "content_items": [{"type": "inline_data.done", "data": "AAEC/w==", "mime_type": "audio/flac"}],
                },
                "config": {"model": "fish-audio/transcribe-1", "client_type": "openai-transcription"},
            },
        )
        assert response.status_code == 200

    assert captured["message"]["content_items"] == [
        {"type": "inline_data.done", "data": b"\x00\x01\x02\xff", "mime_type": "audio/flac"}
    ]
    playground._session_clients.clear()
    playground._session_client_options.clear()


def test_chat_app_streams_every_event_then_the_done_marker(monkeypatch):
    """Test that the chat route forwards each event of the response and then ends the stream."""

    class FakeClient:
        def __init__(
            self, model, api_key=None, base_url=None, client_type=None, default_headers=None, on_unknown_event=None
        ):
            pass

        async def streaming_response_stateful(self, message, config, signal=None):
            for event in EVENTS:
                yield event

    playground._session_clients.clear()
    playground._session_client_options.clear()
    monkeypatch.setattr(playground, "AutoLLMClient", FakeClient)

    app = create_chat_app()
    with app.test_client() as client:
        response = client.post(
            "/api/chat",
            json={
                "session_id": "stream-events",
                "message": {"role": "user", "content_items": [{"type": "text.done", "text": "Hello"}]},
                "config": {"model": "gpt-5.5"},
            },
        )

        assert response.status_code == 200
        events = _sse_events(response.data)

    assert [json.loads(event) for event in events[:-1]] == EVENTS
    assert events[-1] == "[DONE]"


def test_chat_app_reports_a_response_that_fails_midway_as_an_error_event(monkeypatch):
    """Test that a failure after the response started reaches the page as an error event."""

    class FailingClient:
        def __init__(
            self, model, api_key=None, base_url=None, client_type=None, default_headers=None, on_unknown_event=None
        ):
            pass

        async def streaming_response_stateful(self, message, config, signal=None):
            yield EVENTS[0]
            raise RuntimeError("connection reset")

    playground._session_clients.clear()
    playground._session_client_options.clear()
    monkeypatch.setattr(playground, "AutoLLMClient", FailingClient)

    app = create_chat_app()
    with app.test_client() as client:
        response = client.post(
            "/api/chat",
            json={
                "session_id": "failing-stream",
                "message": {"role": "user", "content_items": [{"type": "text.done", "text": "Hello"}]},
                "config": {"model": "gpt-5.5"},
            },
        )

        assert response.status_code == 200
        events = _sse_events(response.data)

    assert [json.loads(event) for event in events[:-1]] == [EVENTS[0], {"error": "connection reset"}]
    assert events[-1] == "[DONE]"


def test_chat_app_names_an_error_without_a_message_by_its_class(monkeypatch):
    """Test that a failure carrying no message still reaches the page as an error it shows."""

    class TimingOutClient:
        def __init__(
            self, model, api_key=None, base_url=None, client_type=None, default_headers=None, on_unknown_event=None
        ):
            pass

        async def streaming_response_stateful(self, message, config, signal=None):
            yield EVENTS[0]
            raise TimeoutError()

    playground._session_clients.clear()
    playground._session_client_options.clear()
    monkeypatch.setattr(playground, "AutoLLMClient", TimingOutClient)

    app = create_chat_app()
    with app.test_client() as client:
        response = client.post(
            "/api/chat",
            json={
                "session_id": "timing-out-stream",
                "message": {"role": "user", "content_items": [{"type": "text.done", "text": "Hello"}]},
                "config": {"model": "gpt-5.5"},
            },
        )

        assert response.status_code == 200
        events = _sse_events(response.data)

    assert [json.loads(event) for event in events[:-1]] == [EVENTS[0], {"error": "TimeoutError"}]
    assert events[-1] == "[DONE]"


def test_chat_app_keeps_a_session_history_across_a_client_rebuild(monkeypatch):
    """Test that a key edit rebuilds the session's client with its history, and that only a clear ends it."""
    built = []

    class FakeClient:
        def __init__(
            self, model, api_key=None, base_url=None, client_type=None, default_headers=None, on_unknown_event=None
        ):
            self.api_key = api_key
            self.history = []
            built.append(self)

        async def streaming_response_stateful(self, message, config, signal=None):
            for event in EVENTS:
                yield event
            self.history.append(message)

        def get_history(self):
            return list(self.history)

        def set_history(self, history):
            self.history = list(history)

        def clear_history(self):
            self.history.clear()

    playground._session_clients.clear()
    playground._session_client_options.clear()
    monkeypatch.setattr(playground, "AutoLLMClient", FakeClient)

    def message(text):
        return {"role": "user", "content_items": [{"type": "text.done", "text": text}]}

    app = create_chat_app()
    with app.test_client() as client:
        for text, api_key in (("first", "k1"), ("second", "k2")):
            response = client.post(
                "/api/chat",
                json={
                    "session_id": "rebuild",
                    "message": message(text),
                    "config": {"model": "gpt-5.5", "api_key": api_key},
                },
            )
            assert response.status_code == 200
            assert _sse_events(response.data)[-1] == "[DONE]"

        assert [c.api_key for c in built] == ["k1", "k2"]
        assert built[1].history[0] == message("first")
        assert len(built[1].history) == 2

        assert client.post("/api/clear", json={"session_id": "rebuild"}).status_code == 200
        response = client.post(
            "/api/chat",
            json={
                "session_id": "rebuild",
                "message": message("third"),
                "config": {"model": "gpt-5.5", "api_key": "k2"},
            },
        )
        assert response.status_code == 200
        assert _sse_events(response.data)[-1] == "[DONE]"

    assert len(built) == 3
    assert built[2].history == [message("third")]
    playground._session_clients.clear()
    playground._session_client_options.clear()


def test_chat_app_abort_route_interrupts_active_signal():
    """Test that the abort route interrupts the active request signal."""
    playground._session_abort_signals.clear()
    signal = AbortSignal()
    playground._session_abort_signals["abort-session"] = signal

    app = create_chat_app()
    with app.test_client() as client:
        response = client.post("/api/abort", json={"session_id": "abort-session"})

        assert response.status_code == 200
        assert response.get_json() == {"status": "aborted"}

    assert signal.aborted
    playground._session_abort_signals.clear()
