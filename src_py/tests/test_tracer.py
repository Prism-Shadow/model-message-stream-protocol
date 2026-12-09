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
import io
import json
import os
import re
import shutil
import tempfile
import wave
from datetime import datetime, timezone
from pathlib import Path

import pytest
from flask import Flask
from markupsafe import escape

from mmsp.base_client import LLMClient
from mmsp.errors import UnsupportedParameterError
from mmsp.integration.legacy_usage import normalize_legacy_history_usage
from mmsp.integration.tracer import Tracer
from mmsp.types import empty_modality_counts, text_counts


@pytest.fixture
def temp_cache_dir():
    """Create a temporary cache directory for testing."""
    temp_dir = tempfile.mkdtemp()
    yield temp_dir
    shutil.rmtree(temp_dir, ignore_errors=True)


def test_tracer_init(temp_cache_dir):
    """Test Tracer initialization."""
    tracer = Tracer(cache_dir=temp_cache_dir)
    assert tracer.cache_dir == Path(temp_cache_dir)
    assert tracer.cache_dir.exists()


def test_save_history(temp_cache_dir):
    """Test saving conversation history to a file."""
    tracer = Tracer(cache_dir=temp_cache_dir)

    # Create sample history
    model = "fake-model"
    history = [
        {"role": "user", "content_items": [{"type": "text.done", "text": "Hello"}]},
        {"role": "assistant", "content_items": [{"type": "text.done", "text": "Hi there!"}]},
    ]

    # Save history
    file_id = "test/conversation"
    config = {"temperature": 0.7}
    tracer.save_history(model, history, file_id, config)

    # Verify files exist (both JSON and TXT)
    json_path = Path(temp_cache_dir) / (file_id + ".json")
    txt_path = Path(temp_cache_dir) / (file_id + ".txt")
    assert json_path.exists()
    assert txt_path.exists()

    # Verify TXT content
    content = txt_path.read_text()
    assert "USER:" in content
    assert "ASSISTANT:" in content
    assert "Hello" in content
    assert "Hi there!" in content
    assert "temperature" in content

    # Verify JSON content
    with open(json_path) as f:
        data = json.load(f)
    assert "history" in data
    assert "config" in data
    assert len(data["history"]) == 2


def test_save_history_creates_directories(temp_cache_dir):
    """Test that saving history creates necessary directories."""
    tracer = Tracer(cache_dir=temp_cache_dir)

    model = "fake-model"
    history = [{"role": "user", "content_items": [{"type": "text.done", "text": "Test"}]}]

    file_id = "agent1/subfolder/conversation"
    config = {}
    tracer.save_history(model, history, file_id, config)

    json_path = Path(temp_cache_dir) / (file_id + ".json")
    assert json_path.exists()
    assert json_path.parent.exists()


def test_save_history_overwrites_existing(temp_cache_dir):
    """Test that saving history overwrites existing files."""
    tracer = Tracer(cache_dir=temp_cache_dir)

    model = "fake-model"
    history1 = [{"role": "user", "content_items": [{"type": "text.done", "text": "First message"}]}]

    history2 = [
        {"role": "user", "content_items": [{"type": "text.done", "text": "First message"}]},
        {"role": "assistant", "content_items": [{"type": "text.done", "text": "Response"}]},
        {"role": "user", "content_items": [{"type": "text.done", "text": "Second message"}]},
    ]

    file_id = "test/conversation"
    config = {}

    # Save first history
    tracer.save_history(model, history1, file_id, config)
    txt_path = Path(temp_cache_dir) / (file_id + ".txt")
    content1 = txt_path.read_text()
    assert "First message" in content1
    assert "Second message" not in content1

    # Save second history (should overwrite)
    tracer.save_history(model, history2, file_id, config)
    content2 = txt_path.read_text()
    assert "First message" in content2
    assert "Second message" in content2
    assert "Response" in content2


def test_save_history_appends_the_suffixes_to_a_trace_id_with_a_dot(temp_cache_dir):
    """Test that a trace id keeps what follows its dot, and the viewer opens the files."""
    tracer = Tracer(cache_dir=temp_cache_dir)
    history = [{"role": "user", "content_items": [{"type": "text.done", "text": "Test"}]}]
    tracer.save_history("fake-model", history, "agent/v1.2", {})

    assert sorted(os.listdir(Path(temp_cache_dir) / "agent")) == ["v1.2.json", "v1.2.txt"]
    with tracer.create_web_app().test_client() as client:
        assert client.get("/agent/v1.2.json").status_code == 200
        assert client.get("/agent/v1.2.txt").status_code == 200


def test_save_history_writes_the_timestamp_in_utc_as_javascript_does(temp_cache_dir):
    """Test that the saved timestamp is UTC with milliseconds and a Z, as new Date().toISOString() writes it."""
    tracer = Tracer(cache_dir=temp_cache_dir)
    tracer.save_history("fake-model", [], "test/timestamp", {})

    with open(Path(temp_cache_dir) / "test" / "timestamp.json", encoding="utf-8") as f:
        timestamp = json.load(f)["timestamp"]
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z", timestamp)
    assert abs((datetime.now(timezone.utc) - datetime.fromisoformat(timestamp)).total_seconds()) < 60


@pytest.mark.parametrize(
    "trace_id",
    ["", ".", "..", "agent/..", "../outside", "agent/../../outside", "{tmp_path}/outside", "{tmp_path}/cache/inside"],
)
def test_save_history_refuses_a_trace_id_outside_the_cache_directory(tmp_path, trace_id):
    """Test that an empty, absolute or escaping trace id raises UnsupportedParameterError and writes nothing."""
    tracer = Tracer(cache_dir=str(tmp_path / "cache"))
    trace_id = trace_id.format(tmp_path=tmp_path)

    with pytest.raises(UnsupportedParameterError) as exc_info:
        tracer.save_history("fake-model", [], trace_id, {})

    assert exc_info.value.client == "Tracer"
    assert exc_info.value.parameter == "trace_id"
    assert str(exc_info.value) == (
        f"Tracer does not support trace_id '{trace_id}': "
        "it must be a relative path that stays inside the cache directory."
    )
    assert [path.name for path in tmp_path.rglob("*")] == ["cache"]


@pytest.mark.parametrize(
    ("trace_id", "files"),
    [
        ("agent/../kept", ["kept.json", "kept.txt"]),
        ("agent/run/..", ["agent.json", "agent.txt"]),
        ("trailing/", ["trailing.json", "trailing.txt"]),
    ],
)
def test_save_history_keeps_a_trace_id_that_stays_inside_the_cache_directory(temp_cache_dir, trace_id, files):
    """Test that a trace id with a .. that stays inside, or a trailing slash, saves under its normalized path."""
    tracer = Tracer(cache_dir=temp_cache_dir)
    tracer.save_history("fake-model", [], trace_id, {})

    assert sorted(os.listdir(temp_cache_dir)) == files


def test_a_symlink_leading_outside_the_cache_directory_is_refused_and_one_inside_is_followed(tmp_path):
    """Test that the writer and the viewer resolve symlinks before they check that a path stays inside."""
    cache_dir = tmp_path / "cache"
    (tmp_path / "outside").mkdir()
    (tmp_path / "outside" / "secret.txt").write_text("secret", encoding="utf-8")
    (cache_dir / "real").mkdir(parents=True)
    (cache_dir / "out").symlink_to(tmp_path / "outside")
    (cache_dir / "alias").symlink_to(cache_dir / "real")
    tracer = Tracer(cache_dir=str(cache_dir))
    history = [{"role": "user", "content_items": [{"type": "text.done", "text": "Test"}]}]

    with pytest.raises(UnsupportedParameterError):
        tracer.save_history("fake-model", history, "out/conv", {})
    tracer.save_history("fake-model", history, "alias/conv", {})

    assert sorted(os.listdir(tmp_path / "outside")) == ["secret.txt"]
    assert sorted(os.listdir(cache_dir / "real")) == ["conv.json", "conv.txt"]
    with tracer.create_web_app().test_client() as client:
        assert client.get("/out/secret.txt").status_code == 403
        assert client.get("/alias/conv.json").status_code == 200
        listing = client.get("/").data.decode()
        assert 'href="/alias"' in listing
        assert 'href="/out"' not in listing


def test_an_empty_mmsp_cache_dir_means_the_default_directory(tmp_path, monkeypatch):
    """Test that an empty MMSP_CACHE_DIR is taken as unset: the cache directory under the working directory."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("MMSP_CACHE_DIR", "")
    Tracer().save_history("fake-model", [], "conv", {})

    assert sorted(os.listdir(tmp_path)) == ["cache"]
    assert sorted(os.listdir(tmp_path / "cache")) == ["conv.json", "conv.txt"]


def test_format_history_with_different_content_types(temp_cache_dir):
    """Test formatting history with different content item types."""
    tracer = Tracer(cache_dir=temp_cache_dir)

    model = "fake-model"
    history = [
        {"role": "user", "content_items": [{"type": "text.done", "text": "What's in this image?"}]},
        {
            "role": "assistant",
            "content_items": [
                {"type": "thinking.done", "thinking": "Let me analyze..."},
                {"type": "inline_thinking.done", "data": b"abc", "mime_type": "image/png"},
                {"type": "text.done", "text": "This is a flower."},
                {"type": "embedding.done", "embedding": [0.1, 0.2, 0.3, 0.4, 0.5, 0.6]},
            ],
        },
        {
            "role": "assistant",
            "content_items": [{"type": "inline_data.done", "data": b"\x00\x01\x02\x03", "mime_type": "audio/pcm"}],
        },
        {
            "role": "user",
            "content_items": [{"type": "tool_result.done", "text": "Temperature is 20C", "tool_call_id": "call_123"}],
        },
    ]

    relative_path = "test/multi_content"
    config = {"temperature": 0.8}
    tracer.save_history(model, history, relative_path, config)

    file_path = Path(temp_cache_dir) / (relative_path + ".txt")
    content = file_path.read_text()

    assert "What's in this image?" in content
    assert "Thinking:" in content
    assert "Let me analyze..." in content
    assert "Thinking Inline Image: image/png" in content
    assert "This is a flower." in content
    assert "Embedding: [0.1, 0.2, 0.3, 0.4, 0.5]" in content
    assert "0.6" not in content
    assert "Inline Audio: audio/pcm" in content
    assert "Tool Result" in content
    assert "Temperature is 20C" in content

    app = tracer.create_web_app()
    with app.test_client() as client:
        response = client.get("/test/multi_content.json")
        assert response.status_code == 200
        html = response.data.decode()
        assert "Embedding: [0.1, 0.2, 0.3, 0.4, 0.5]" in html
        assert "0.6" not in html


def test_a_pcm_clip_plays_at_the_rate_and_channels_its_mime_type_names(temp_cache_dir):
    """Test that PCM audio is wrapped as WAV of its own rate and channels, Fish Audio's 44.1 kHz included."""
    tracer = Tracer(cache_dir=temp_cache_dir)
    history = [
        {
            "role": "assistant",
            "content_items": [
                {"type": "inline_data.done", "data": b"\x00\x01" * 8, "mime_type": "audio/l16; rate=44100; channels=2"}
            ],
        }
    ]
    tracer.save_history("fake-model", history, "test/pcm_rate", {})

    with tracer.create_web_app().test_client() as client:
        html = client.get("/test/pcm_rate.json").data.decode()
    wav = base64.b64decode(re.search(r"data:audio/wav;base64,([A-Za-z0-9+/=]+)", html).group(1))
    with wave.open(io.BytesIO(wav)) as clip:
        assert (clip.getframerate(), clip.getnchannels(), clip.readframes(4)) == (44100, 2, b"\x00\x01" * 8)


def test_a_count_holding_media_lists_its_modalities_and_the_tool_calls_apart(temp_cache_dir):
    tracer = Tracer(cache_dir=temp_cache_dir)
    history = [
        {
            "role": "assistant",
            "content_items": [{"type": "text.done", "text": "Here it is."}],
            "usage_metadata": {
                "cached_tokens": None,
                "prompt_tokens": {**text_counts(20), "image": 1120},
                "thoughts_tokens": text_counts(40),
                "response_tokens": {**empty_modality_counts(), "text": 130, "image": 1120, "tool": 2},
            },
            "finish_reason": "stop",
        }
    ]
    tracer.save_history("fake-model", history, "test/modality_test", {})

    txt_content = (Path(temp_cache_dir) / "test/modality_test.txt").read_text()
    assert "Prompt Tokens: 1140 (text 20, image 1120)" in txt_content
    assert "Thoughts Tokens: 40\n" in txt_content
    assert "Response Tokens: 1250 (text 130, image 1120)" in txt_content
    assert "Tool Calls: 2" in txt_content
    # tool calls are not tokens
    assert "Total Tokens: 2430" in txt_content

    with tracer.create_web_app().test_client() as client:
        page = client.get("/test/modality_test.json").data.decode()
    assert '<span title="text 130, image 1,120">Response <b>1,250</b></span>' in page
    assert "<span>Thoughts <b>40</b></span>" in page
    assert "<span>Tool calls <b>2</b></span>" in page
    assert "<span>Total <b>2,430</b></span>" in page


def test_web_app_creation(temp_cache_dir):
    """Test web application creation."""
    tracer = Tracer(cache_dir=temp_cache_dir)
    app = tracer.create_web_app()
    assert app is not None
    assert isinstance(app, Flask)


def test_web_app_browse_empty_directory(temp_cache_dir):
    """Test browsing an empty cache directory."""
    tracer = Tracer(cache_dir=temp_cache_dir)
    app = tracer.create_web_app()

    with app.test_client() as client:
        response = client.get("/")
        assert response.status_code == 200
        assert b"Tracer" in response.data


def test_web_app_browse_with_files(temp_cache_dir):
    """Test browsing cache directory with files."""
    tracer = Tracer(cache_dir=temp_cache_dir)

    # Create some test files
    model = "fake-model"
    history = [{"role": "user", "content_items": [{"type": "text.done", "text": "Test"}]}]
    config = {}
    tracer.save_history(model, history, "agent1/conv1", config)
    tracer.save_history(model, history, "agent1/conv2", config)
    tracer.save_history(model, history, "agent2/conv1", config)

    app = tracer.create_web_app()

    with app.test_client() as client:
        # Browse root
        response = client.get("/")
        assert response.status_code == 200
        assert b"agent1" in response.data
        assert b"agent2" in response.data

        # Browse agent1 directory
        response = client.get("/agent1")
        assert response.status_code == 200
        # Should see both .json and .txt files
        assert b"conv1" in response.data
        assert b"conv2" in response.data

        # View a JSON file
        response = client.get("/agent1/conv1.json")
        assert response.status_code == 200
        assert b"Test" in response.data


def test_web_app_security_check(temp_cache_dir):
    """Test that web app prevents access outside cache directory."""
    tracer = Tracer(cache_dir=temp_cache_dir)
    app = tracer.create_web_app()

    with app.test_client() as client:
        # Try to access parent directory
        response = client.get("/../")
        assert response.status_code == 403


def test_web_app_refuses_a_sibling_whose_name_begins_with_the_cache_directory_name(tmp_path):
    """Test that a directory beside the cache directory stays out of reach though its name begins the same."""
    (tmp_path / "cache2").mkdir()
    (tmp_path / "cache2" / "secret.txt").write_text("secret", encoding="utf-8")
    tracer = Tracer(cache_dir=str(tmp_path / "cache"))

    with tracer.create_web_app().test_client() as client:
        for url in ["/../cache2/secret.txt", "/..%2Fcache2/secret.txt"]:
            assert client.get(url).status_code == 403


def test_web_app_opens_traces_whose_names_need_encoding(temp_cache_dir):
    """Test that the viewer links a trace named with a space, a #, a % or CJK so that the link opens it."""
    tracer = Tracer(cache_dir=temp_cache_dir)
    history = [{"role": "user", "content_items": [{"type": "text.done", "text": "Test"}]}]
    for trace_id in ["run #1", "100%", "会话/001"]:
        tracer.save_history("fake-model", history, trace_id, {})

    with tracer.create_web_app().test_client() as client:
        listing = client.get("/").data.decode()
        for href in ["/run%20%231.json", "/100%25.txt", "/%E4%BC%9A%E8%AF%9D"]:
            assert f'href="{href}"' in listing
        assert 'href="/%E4%BC%9A%E8%AF%9D/001.json"' in client.get("/%E4%BC%9A%E8%AF%9D").data.decode()
        for url in ["/run%20%231.json", "/100%25.txt", "/%E4%BC%9A%E8%AF%9D/001.json"]:
            response = client.get(url)
            assert response.status_code == 200
            assert "Test" in response.data.decode()


def test_web_app_nonexistent_path(temp_cache_dir):
    """Test accessing a nonexistent path."""
    tracer = Tracer(cache_dir=temp_cache_dir)
    app = tracer.create_web_app()

    with app.test_client() as client:
        response = client.get("/nonexistent")
        assert response.status_code == 404


class ScriptedClient(LLMClient):
    """A client whose provider stream is a fixed list of events.

    The tracer hook under test lives in the base class's streaming_response (trace_id ->
    save_history), above this seam — so the integration runs for real while no network or
    API key is involved.
    """

    def __init__(self, events):
        self._model = "fake-model"
        self._history = []
        self._events = events

    def transform_uni_config_to_model_config(self, config):
        return None

    def transform_uni_message_to_model_input(self, messages):
        return messages

    def transform_model_output_to_uni_event(self, model_output):
        return model_output

    async def _streaming_response_internal(self, messages, config):
        for event in self._events:
            yield self.transform_model_output_to_uni_event(event)

    async def list_models(self):
        return []


def _delta(item):
    return {
        "role": "assistant",
        "event_type": "delta",
        "content_items": [item],
        "usage_metadata": None,
        "finish_reason": None,
    }


_STOP = {
    "role": "assistant",
    "event_type": "stop",
    "content_items": [],
    "usage_metadata": {
        "cached_tokens": text_counts(0),
        "prompt_tokens": text_counts(1),
        "thoughts_tokens": None,
        "response_tokens": text_counts(2),
    },
    "finish_reason": "stop",
}


def _fake_llm_client() -> ScriptedClient:
    return ScriptedClient(
        [
            _delta({"type": "text.delta", "text": "Hello ", "fidelity": {"item_id": "0"}}),
            _delta({"type": "text.delta", "text": "there!", "fidelity": {"item_id": "0"}}),
            _STOP,
        ]
    )


@pytest.mark.asyncio
async def test_monitoring_integration(temp_cache_dir):
    """Test monitoring integration with a client stream (scripted parts, no real model)."""

    os.environ["MMSP_CACHE_DIR"] = temp_cache_dir
    client = _fake_llm_client()
    config = {"trace_id": "integration_test/conversation"}

    message = {"role": "user", "content_items": [{"type": "text.done", "text": "Say hello"}]}
    async for _ in client.streaming_response_stateful(message=message, config=config):
        pass

    # Verify file was created
    file_path = Path(temp_cache_dir) / "integration_test/conversation.txt"
    assert file_path.exists()

    # Verify content
    content = file_path.read_text()
    assert "Say hello" in content
    assert "USER:" in content
    assert "ASSISTANT:" in content


@pytest.mark.asyncio
async def test_monitoring_updates_on_multiple_messages(temp_cache_dir):
    """Test that monitoring file is updated with each new message."""

    os.environ["MMSP_CACHE_DIR"] = temp_cache_dir
    client = _fake_llm_client()
    config = {"trace_id": "multi_message_test/conversation"}

    # First message
    message1 = {"role": "user", "content_items": [{"type": "text.done", "text": "First question"}]}
    async for _ in client.streaming_response_stateful(message=message1, config=config):
        pass

    file_path = Path(temp_cache_dir) / "multi_message_test/conversation.txt"
    content1 = file_path.read_text()
    assert "First question" in content1

    # Second message
    message2 = {"role": "user", "content_items": [{"type": "text.done", "text": "Second question"}]}
    async for _ in client.streaming_response_stateful(message=message2, config=config):
        pass

    content2 = file_path.read_text()
    assert "First question" in content2
    assert "Second question" in content2


@pytest.mark.asyncio
async def test_traced_response_is_saved_before_its_stop_event(temp_cache_dir, monkeypatch):
    """Test that the trace is on disk by the time the stop event reaches the caller."""
    monkeypatch.setenv("MMSP_CACHE_DIR", temp_cache_dir)
    client = _fake_llm_client()
    message = {"role": "user", "content_items": [{"type": "text.done", "text": "Say hello"}]}

    saved = None
    transcript = ""
    async for event in client.streaming_response_stateful(
        message=message, config={"trace_id": "integration/conversation"}
    ):
        if event["event_type"] == "stop":
            file_base = Path(temp_cache_dir) / "integration" / "conversation"
            with open(file_base.with_suffix(".json"), encoding="utf-8") as f:
                saved = json.load(f)
            transcript = file_base.with_suffix(".txt").read_text(encoding="utf-8")
            break

    assert [saved_message["content_items"] for saved_message in saved["history"]] == [
        [{"type": "text.done", "text": "Say hello"}],
        [{"type": "text.done", "text": "Hello there!"}],
    ]
    assert "Text: Hello there!" in transcript
    assert "Finish Reason: stop" in transcript


@pytest.mark.asyncio
async def test_traced_response_saves_its_fidelity_without_the_item_id(temp_cache_dir, monkeypatch):
    """Test that the trace keeps a response's fidelity but not the item_id its client identified the item with."""
    monkeypatch.setenv("MMSP_CACHE_DIR", temp_cache_dir)
    client = ScriptedClient(
        [
            _delta({"type": "text.delta", "text": "Hello", "fidelity": {"item_id": "0", "signature": "s"}}),
            _STOP,
        ]
    )
    message = {"role": "user", "content_items": [{"type": "text.done", "text": "Say hello"}]}
    async for _ in client.streaming_response(messages=[message], config={"trace_id": "integration/fidelity"}):
        pass

    with open(Path(temp_cache_dir) / "integration" / "fidelity.json", encoding="utf-8") as f:
        saved = json.load(f)
    assert saved["history"][1]["content_items"] == [
        {"type": "text.done", "text": "Hello", "fidelity": {"signature": "s"}}
    ]


def test_web_app_shows_the_usage_of_a_trace_saved_by_0_5_with_each_count_read_as_text_tokens(temp_cache_dir):
    """A trace saved by MMSP 0.5, whose usage counts are numbers, shows them as text tokens."""
    tracer = Tracer(cache_dir=temp_cache_dir)
    v05_dir = Path(temp_cache_dir) / "v05"
    v05_dir.mkdir()
    v05_trace = {
        "history": [
            {"role": "user", "content_items": [{"type": "text.done", "text": "Hello"}]},
            {
                "role": "assistant",
                "content_items": [{"type": "text.done", "text": "Hi there."}],
                "usage_metadata": {
                    "cached_tokens": 100,
                    "prompt_tokens": 12,
                    "thoughts_tokens": None,
                    "response_tokens": 8,
                },
                "finish_reason": "stop",
            },
        ],
        "config": {"model": "fake-model"},
        "timestamp": "2026-11-01T00:00:00Z",
    }
    (v05_dir / "conversation.json").write_text(json.dumps(v05_trace), encoding="utf-8")

    with tracer.create_web_app().test_client() as client:
        response = client.get("/v05/conversation.json")
        assert response.status_code == 200
        html = response.data.decode()

    assert "<span>Cached <b>100</b></span>" in html
    assert "<span>Prompt <b>12</b></span>" in html
    assert "<span>Response <b>8</b></span>" in html
    assert "Thoughts <b>" not in html
    assert "<span>Total <b>120</b></span>" in html


def test_each_numeric_usage_count_of_a_saved_message_is_read_as_text_tokens_and_the_rest_is_left():
    counts = {**text_counts(30), "image": 1120}
    history = [
        {"role": "user", "content_items": []},
        {
            "role": "assistant",
            "content_items": [],
            "usage_metadata": {
                "cached_tokens": None,
                "prompt_tokens": 12,
                "thoughts_tokens": counts,
                "response_tokens": 8,
            },
        },
    ]

    assert normalize_legacy_history_usage(history) == [
        {"role": "user", "content_items": []},
        {
            "role": "assistant",
            "content_items": [],
            "usage_metadata": {
                "cached_tokens": None,
                "prompt_tokens": text_counts(12),
                "thoughts_tokens": counts,
                "response_tokens": text_counts(8),
            },
        },
    ]


@pytest.mark.filterwarnings("ignore:Content item types without the .done suffix")
@pytest.mark.filterwarnings("ignore:A tool call whose arguments is an object")
def test_web_app_shows_trace_files_saved_before_0_5_with_current_item_types(temp_cache_dir):
    """Test that a trace file with the item types used before 0.5.0 renders as the current types."""
    tracer = Tracer(cache_dir=temp_cache_dir)
    legacy_dir = Path(temp_cache_dir) / "legacy"
    legacy_dir.mkdir()
    legacy_trace = {
        "history": [
            {"role": "user", "content_items": [{"type": "text", "text": "Weather in Paris?"}]},
            {
                "role": "assistant",
                "content_items": [
                    {"type": "thinking", "thinking": "Look it up."},
                    {
                        "type": "partial_tool_call",
                        "name": "get_weather",
                        "arguments": '{"city": "Paris"}',
                        "tool_call_id": "call_1",
                    },
                    {
                        "type": "tool_call",
                        "name": "get_weather",
                        "arguments": {"city": "Paris"},
                        "tool_call_id": "call_1",
                    },
                ],
            },
            {"role": "user", "content_items": [{"type": "tool_result", "text": "22 C", "tool_call_id": "call_1"}]},
        ],
        "config": {"model": "fake-model"},
        "timestamp": "2026-01-01T00:00:00",
    }
    (legacy_dir / "conversation.json").write_text(json.dumps(legacy_trace), encoding="utf-8")

    app = tracer.create_web_app()
    with app.test_client() as client:
        response = client.get("/legacy/conversation.json")
        assert response.status_code == 200
        html = response.data.decode()

    for item_type in ["text.done", "thinking.done", "tool_call.done", "tool_result.done"]:
        assert f'class="item-type">{item_type}</div>' in html
    assert "Weather in Paris?" in html
    assert "Look it up." in html
    # the 0.4 trace recorded the arguments as an object, which reads back as its JSON text
    assert f"get_weather({escape(json.dumps({'city': 'Paris'}))})" in html
    assert "22 C" in html
    assert "<span>2 items</span>" in html
    assert "partial_tool_call" not in html


def test_format_config_with_system_and_tools(temp_cache_dir):
    """Test formatting config with system prompt and tools."""
    tracer = Tracer(cache_dir=temp_cache_dir)

    model = "fake-model"
    history = [{"role": "user", "content_items": [{"type": "text.done", "text": "Hello"}]}]

    config = {
        "system_prompt": "You are a helpful assistant.",
        "tools": [
            {
                "name": "get_weather",
                "description": "Get the weather for a location",
                "parameters": {
                    "type": "object",
                    "properties": {"location": {"type": "string", "description": "City name"}},
                },
            }
        ],
        "temperature": 0.7,
    }
    file_id = "test/config_render"
    tracer.save_history(model, history, file_id, config)

    # Check TXT file
    txt_path = Path(temp_cache_dir) / (file_id + ".txt")
    txt_content = txt_path.read_text()

    # Check that system_prompt is rendered properly
    assert "system_prompt:" in txt_content
    assert "You are a helpful assistant" in txt_content

    # Check that tools are rendered as JSON
    assert "tools:" in txt_content
    assert "get_weather" in txt_content
    assert "parameters" in txt_content


def test_web_app_sort_by_name(temp_cache_dir):
    """Test directory listing sorted by name."""
    tracer = Tracer(cache_dir=temp_cache_dir)

    model = "fake-model"
    history = [{"role": "user", "content_items": [{"type": "text.done", "text": "Test"}]}]
    config = {}
    tracer.save_history(model, history, "zebra/conv", config)
    tracer.save_history(model, history, "apple/conv", config)
    tracer.save_history(model, history, "mango/conv", config)

    app = tracer.create_web_app()

    with app.test_client() as client:
        response = client.get("/?sort=name")
        assert response.status_code == 200
        html = response.data.decode()

        # Dirs should appear alphabetically: apple, mango, zebra
        pos_apple = html.index("apple")
        pos_mango = html.index("mango")
        pos_zebra = html.index("zebra")
        assert pos_apple < pos_mango < pos_zebra

        # Sort controls should be present
        assert "sort=name" in html
        assert "sort=mtime" in html


def test_web_app_filters_ds_store(temp_cache_dir):
    """Test that macOS metadata files are hidden from directory listings."""
    tracer = Tracer(cache_dir=temp_cache_dir)

    model = "fake-model"
    history = [{"role": "user", "content_items": [{"type": "text.done", "text": "Test"}]}]
    config = {}
    tracer.save_history(model, history, "agent/conv", config)
    (Path(temp_cache_dir) / ".DS_Store").write_text("metadata")
    (Path(temp_cache_dir) / "agent" / ".DS_Store").write_text("metadata")

    app = tracer.create_web_app()

    with app.test_client() as client:
        root_response = client.get("/")
        assert root_response.status_code == 200
        assert ".DS_Store" not in root_response.data.decode()

        nested_response = client.get("/agent")
        assert nested_response.status_code == 200
        assert ".DS_Store" not in nested_response.data.decode()


def test_web_app_sort_by_mtime(temp_cache_dir):
    """Test directory listing sorted by modification time (most recent first)."""
    tracer = Tracer(cache_dir=temp_cache_dir)

    model = "fake-model"
    history = [{"role": "user", "content_items": [{"type": "text.done", "text": "Test"}]}]
    config = {}

    tracer.save_history(model, history, "alpha/conv", config)
    tracer.save_history(model, history, "beta/conv", config)
    tracer.save_history(model, history, "gamma/conv", config)

    # Explicitly set directory mtimes so the order is deterministic
    alpha_dir = Path(temp_cache_dir) / "alpha"
    beta_dir = Path(temp_cache_dir) / "beta"
    gamma_dir = Path(temp_cache_dir) / "gamma"
    os.utime(alpha_dir, (1000, 1000))
    os.utime(beta_dir, (2000, 2000))
    os.utime(gamma_dir, (3000, 3000))

    app = tracer.create_web_app()

    with app.test_client() as client:
        response = client.get("/?sort=mtime")
        assert response.status_code == 200
        html = response.data.decode()

        # Most recently modified directory (gamma, mtime=3000) should appear before alpha (mtime=1000)
        pos_gamma = html.index("gamma")
        pos_alpha = html.index("alpha")
        assert pos_gamma < pos_alpha

        # Sort controls should be present
        assert "sort=name" in html
        assert "sort=mtime" in html


def test_web_app_sort_default_is_name(temp_cache_dir):
    """Test that the default sort order is by name."""
    tracer = Tracer(cache_dir=temp_cache_dir)

    model = "fake-model"
    history = [{"role": "user", "content_items": [{"type": "text.done", "text": "Test"}]}]
    config = {}
    tracer.save_history(model, history, "zebra/conv", config)
    tracer.save_history(model, history, "apple/conv", config)

    app = tracer.create_web_app()

    with app.test_client() as client:
        response = client.get("/")
        assert response.status_code == 200
        html = response.data.decode()

        pos_apple = html.index("apple")
        pos_zebra = html.index("zebra")
        assert pos_apple < pos_zebra
