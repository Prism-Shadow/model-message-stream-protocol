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


"""The image, speech, transcription and video clients against a local server: what each request carries and what its answer becomes."""

import asyncio
import base64
import io
import json
import socket
import threading
import time
import wave
from contextlib import suppress
from email.parser import BytesParser
from email.policy import default as email_policy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Iterator

import openai
import pytest
from stream_grammar import assert_stream_grammar

from mmsp import (
    AutoLLMClient,
    InvalidMessageError,
    ProviderStreamError,
    UnsupportedContentError,
    UnsupportedOperationError,
    UnsupportedParameterError,
    compute_cost,
    empty_modality_counts,
    list_supported_models,
    text_counts,
)
from mmsp.abort_signal import AbortSignal
from mmsp.dashscope_video.plugins import PLUGINS as VIDEO_PLUGINS
from mmsp.openai_image.plugins import PLUGINS as IMAGE_PLUGINS
from mmsp.plugin import enabled_plugins


_PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 24
_JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 24
_PCM = bytes(range(256)) * 8
_MP3 = b"ID3" + b"\x00" * 61

# Answers in the shape each live endpoint returned them (api_captures/*_images/), by model: OpenAI
# names the format of its PNGs, OpenRouter the type of each image, and TokenDance links each JPEG and
# names neither; the link is filled in with the local server's address.
_IMAGE_ANSWERS: dict[str, dict[str, Any]] = {
    "gpt-image-2.5-flare": {
        "created": 1793813590,
        "background": "opaque",
        "data": [{"b64_json": base64.b64encode(_PNG).decode(), "generation_id": "cb66cd80"}],
        "output_format": "png",
        "quality": "low",
        "size": "1024x1024",
        "usage": {
            "input_tokens": 18,
            "input_tokens_details": {"image_tokens": 0, "text_tokens": 18},
            "output_tokens": 196,
            "output_tokens_details": {"image_tokens": 196, "text_tokens": 0},
            "total_tokens": 214,
        },
    },
    # the reference edit of 2026-11-28: a 512x512 reference image and a prompt that recolors it
    "gpt-image-2.6-flare": {
        "created": 1795890000,
        "background": "opaque",
        "data": [{"b64_json": base64.b64encode(_PNG).decode()}],
        "output_format": "png",
        "quality": "low",
        "size": "1024x1024",
        "usage": {
            "input_tokens": 1071,
            "input_tokens_details": {"image_tokens": 1024, "text_tokens": 47},
            "output_tokens": 824,
            "output_tokens_details": {"image_tokens": 824, "text_tokens": 0},
            "total_tokens": 1895,
        },
    },
    "bytedance-seed/seedream-5-0-flash": {
        "created": 1793813712,
        "data": [{"b64_json": base64.b64encode(_JPEG).decode(), "media_type": "image/jpeg"}],
        "usage": {"prompt_tokens": 15, "completion_tokens": 4096, "total_tokens": 4111, "cost": 0.018},
    },
    "bytedance-seed/seedream-5-5": {
        "created": 1795900000,
        "data": [{"b64_json": base64.b64encode(_JPEG).decode(), "media_type": "image/jpeg"}],
        "usage": {"prompt_tokens": 40, "completion_tokens": 4096, "total_tokens": 4136, "cost": 0.036},
    },
    "seedream-5.0-lite": {
        "model": "doubao-seedream-5-0-260128",
        "created": 1793813961,
        "data": [{"url": "{origin}/storage/image.jpeg?X-Tos-Signature=abc", "size": "2048x2048"}],
        "usage": {"generated_images": 1, "output_tokens": 16384, "total_tokens": 16384},
    },
    "expired-link": {
        "data": [{"url": "{origin}/storage/expired.jpeg"}],
        "usage": {"generated_images": 1, "output_tokens": 16384, "total_tokens": 16384},
    },
    # OpenRouter splits Nano Banana's completion tokens: 1,120 of them the image's, 55 its thinking
    # and the rest its text; TokenDance reports a Qwen image's size alone
    "google/gemini-nano-banana-2.1": {
        "created": 0,
        "data": [{"b64_json": base64.b64encode(_JPEG).decode(), "media_type": "image/jpeg"}],
        "usage": {
            "prompt_tokens": 1152,
            "completion_tokens": 1290,
            "total_tokens": 2442,
            "cost": 0.036603,
            "prompt_tokens_details": {"cached_tokens": 0},
            "completion_tokens_details": {"reasoning_tokens": 55, "image_tokens": 1120},
        },
    },
    "qwen-image-2.1-turbo": {
        "created": 1795890959,
        "data": [{"url": "{origin}/storage/image.jpeg?Signature=abc"}],
        "usage": {"width": 2048, "height": 2048, "image_count": 1},
    },
}

# The content type of each speech model's answer: OpenRouter's PCM, OpenAI's MP3, and a stereo PCM
_SPEECH_TYPES = {
    "fish-audio/drama-3": "audio/pcm;rate=44100;channels=1",
    "google/gemini-3.8-flash-tts": "audio/pcm;rate=24000;channels=1",
    "tts-1": "audio/mpeg",
    "stereo-pcm": "audio/pcm;rate=48000;channels=2",
}

# DeepSeek's speech names its PCM in full, and DeepSeek answers a refusal in OpenAI's error format
# (api_captures/deepseek_audio/)
_DEEPSEEK_PCM = "audio/pcm; rate=24000; encoding=signed-integer; bits=16; channels=1"
_OGG = b"OggS" + b"\x00" * 60
_FLAC = b"fLaC" + b"\x00" * 60


def _deepseek_refusal(message: str) -> bytes:
    error = {"message": message, "type": "invalid_request_error", "param": None, "code": "invalid_request_error"}
    return json.dumps({"error": error}).encode()


class _MediaServer(BaseHTTPRequestHandler):
    """Records every request and answers it as the endpoint of its path does."""

    requests: list[dict[str, Any]] = []

    def _record(self, body: Any) -> None:
        type(self).requests.append(
            {
                "method": self.command,
                "path": self.path,
                "headers": {name.lower(): value for name, value in self.headers.items()},
                "body": body,
            }
        )

    def _send(self, status: int, content_type: str, payload: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self) -> None:  # noqa: N802 - the name is BaseHTTPRequestHandler's
        self._record(None)
        if self.path.startswith("/storage/image.jpeg"):
            self._send(200, "image/jpeg", _JPEG)
        else:
            self._send(403, "application/xml", b"<Error><Code>AccessDenied</Code></Error>")

    def do_POST(self) -> None:  # noqa: N802 - the name is BaseHTTPRequestHandler's
        raw = self.rfile.read(int(self.headers["Content-Length"]))
        if self.path in ("/v1/audio/transcriptions", "/v1/tools/asr"):
            message = BytesParser(policy=email_policy).parsebytes(
                f"Content-Type: {self.headers['Content-Type']}\r\n\r\n".encode() + raw
            )
            form = {}
            for part in message.iter_parts():
                name = part.get_param("name", header="content-disposition")
                if part.get_filename():
                    form[name] = (part.get_filename(), part.get_content_type(), part.get_payload(decode=True))
                else:
                    form[name] = part.get_content()
            self._record(form)
            if self.path == "/v1/audio/transcriptions":
                answer = {"text": "Hello.", "usage": {"seconds": 7.6}}
                self._send(200, "application/json", json.dumps(answer).encode())
            elif form["file"][2].startswith(b"fLaC"):
                refusal = "Unsupported audio format: expected 16-bit PCM WAV or Ogg Opus, mono or stereo"
                self._send(400, "application/json", _deepseek_refusal(f"{refusal} (request_id: 1)"))
            else:
                answer = {"request_id": "d53308ea", "text": "Hello.", "duration_ms": 5720}
                self._send(200, "application/json", json.dumps(answer).encode())
            return

        body = json.loads(raw)
        self._record(body)
        if self.path in ("/v1/images/generations", "/v1/images/edits"):
            origin = f"http://127.0.0.1:{self.server.server_address[1]}"
            answer = json.dumps(_IMAGE_ANSWERS[body["model"]]).replace("{origin}", origin).encode()
            self._send(200, "application/json", answer)
        elif self.path == "/v1/tools/tts" and body.get("voice_id") == "Kore":
            refusal = "Invalid voice_id 'Kore': supported values are 'stella' (default), 'tide' (request_id: 2)"
            self._send(400, "application/json", _deepseek_refusal(refusal))
        else:
            # the audio arrives in pieces of an odd size, as DeepSeek's do, splitting 16-bit samples;
            # DeepSeek's speech takes no model, and the text "cut" answers PCM whose last frame is cut
            if self.path == "/v1/tools/tts":
                payload, content_type = (_PCM[:-1] if body["text"] == "cut" else _PCM), _DEEPSEEK_PCM
            else:
                payload = _MP3 if body["model"] == "tts-1" else _PCM
                content_type = _SPEECH_TYPES[body["model"]]
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.end_headers()
            for start in range(0, len(payload), 333):
                self.wfile.write(payload[start : start + 333])
                self.wfile.flush()
                # a pause lets each piece reach the client by itself
                time.sleep(0.005)

    def log_message(self, *args: object) -> None:
        """Keep the request log out of the test output."""


@pytest.fixture
def media_server() -> Iterator[str]:
    _MediaServer.requests = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), _MediaServer)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}/v1"
    finally:
        server.shutdown()
        server.server_close()


def _text(text: str) -> dict[str, Any]:
    return {"role": "user", "content_items": [{"type": "text.done", "text": text}]}


def _audio(data: bytes, mime_type: str) -> dict[str, Any]:
    return {"role": "user", "content_items": [{"type": "inline_data.done", "data": data, "mime_type": mime_type}]}


async def _run(
    model: str, client_type: str, base_url: str, messages: list[dict[str, Any]], config: dict[str, Any], **options: Any
) -> list[Any]:
    client = AutoLLMClient(model=model, client_type=client_type, api_key="sk-PROBE", base_url=base_url, **options)
    events = [event async for event in client.streaming_response(messages=messages, config=config)]
    assert_stream_grammar(events)
    return events


def _done(events: list[Any], item_type: str) -> list[dict[str, Any]]:
    return [item for event in events for item in event["content_items"] if item["type"] == item_type]


# --- openai-image: the size table, the request, the image's bytes and type, the usage

_SIZE_TABLE = [
    ("1:1", "1024x1024", "2048x2048"),
    ("2:3", "848x1264", "1696x2528"),
    ("3:2", "1264x848", "2528x1696"),
    ("3:4", "896x1200", "1792x2400"),
    ("4:3", "1200x896", "2400x1792"),
    ("9:16", "768x1376", "1536x2752"),
    ("16:9", "1376x768", "2752x1536"),
    ("21:9", "1584x672", "3168x1344"),
]


def _image_params(config: dict[str, Any]) -> dict[str, Any]:
    client = AutoLLMClient(model="gpt-image-2.5-flare", api_key="sk-PROBE")
    return client.transform_uni_config_to_model_config(config)


@pytest.mark.parametrize(("aspect_ratio", "size_1k", "size_2k"), _SIZE_TABLE)
def test_an_image_config_is_sent_as_the_size_of_geminis_table(aspect_ratio: str, size_1k: str, size_2k: str):
    for resolution, size in (("1K", size_1k), ("2K", size_2k)):
        assert _image_params({"image_config": {"aspect_ratio": aspect_ratio, "resolution": resolution}}) == {
            "model": "gpt-image-2.5-flare",
            "size": size,
        }
        # every size keeps OpenAI's rules for GPT Image sizes
        width, height = map(int, size.split("x"))
        assert width % 16 == 0 and height % 16 == 0
        assert 655_360 <= width * height <= 8_294_400
        assert max(width, height) <= 3840
        assert max(width, height) / min(width, height) <= 3
    # an aspect ratio alone takes its 1K size
    assert _image_params({"image_config": {"aspect_ratio": aspect_ratio}})["size"] == size_1k


def test_a_resolution_alone_is_square_and_no_image_config_sends_no_size():
    assert _image_params({"image_config": {"resolution": "2K"}})["size"] == "2048x2048"
    assert _image_params({}) == {"model": "gpt-image-2.5-flare"}
    assert _image_params({"image_config": {}}) == {"model": "gpt-image-2.5-flare"}


def test_an_image_config_outside_the_table_is_refused():
    with pytest.raises(UnsupportedParameterError) as exc_info:
        _image_params({"image_config": {"aspect_ratio": "5:4", "resolution": "1K"}})
    assert exc_info.value.parameter == "image_config"


@pytest.mark.asyncio
async def test_an_image_request_carries_the_model_prompt_and_size_alone(media_server: str):
    events = await _run(
        "gpt-image-2.5-flare",
        "openai-official",
        media_server,
        [_text("A red "), _text("A paper boat")],
        {"image_config": {"aspect_ratio": "16:9", "resolution": "2K"}, "thinking_level": "high", "max_tokens": 10},
    )

    # one request per message, with neither response_format nor stream
    assert [(request["path"], request["body"]) for request in _MediaServer.requests] == [
        ("/v1/images/generations", {"model": "gpt-image-2.5-flare", "size": "2752x1536", "prompt": "A red "}),
        ("/v1/images/generations", {"model": "gpt-image-2.5-flare", "size": "2752x1536", "prompt": "A paper boat"}),
    ]
    assert _MediaServer.requests[0]["headers"]["authorization"] == "Bearer sk-PROBE"
    assert [(item["data"], item["mime_type"]) for item in _done(events, "inline_data.done")] == [
        (_PNG, "image/png"),
        (_PNG, "image/png"),
    ]
    # OpenAI's input and output tokens split by modality, summed over the requests
    assert events[-1]["usage_metadata"] == {
        "cached_tokens": None,
        "prompt_tokens": text_counts(36),
        "thoughts_tokens": None,
        "response_tokens": {**empty_modality_counts(), "image": 392},
    }
    assert events[-1]["finish_reason"] == "stop"


@pytest.mark.asyncio
async def test_an_image_takes_its_media_type_and_openrouters_prompt_and_completion_tokens(media_server: str):
    events = await _run("bytedance-seed/seedream-5-0-flash", "openai-image", media_server, [_text("A boat")], {})

    assert "size" not in _MediaServer.requests[0]["body"]
    assert [(item["data"], item["mime_type"]) for item in _done(events, "inline_data.done")] == [(_JPEG, "image/jpeg")]
    # an input total without a split is text, an output total the images'
    assert (events[-1]["usage_metadata"]["prompt_tokens"], events[-1]["usage_metadata"]["response_tokens"]) == (
        text_counts(15),
        {**empty_modality_counts(), "image": 4096},
    )


@pytest.mark.asyncio
async def test_a_linked_image_is_downloaded_without_any_credential_and_typed_by_its_bytes(media_server: str):
    events = await _run(
        "seedream-5.0-lite",
        "openai-image",
        media_server,
        [_text("A boat")],
        {"image_config": {"resolution": "2K"}},
        default_headers={"X-Gateway-Probe": "secret"},
    )

    post, download = _MediaServer.requests
    assert (post["headers"]["authorization"], post["headers"]["x-gateway-probe"]) == ("Bearer sk-PROBE", "secret")
    assert (download["method"], download["path"]) == ("GET", "/storage/image.jpeg?X-Tos-Signature=abc")
    # neither the key nor the default headers nor anything of OpenAI's go with the download
    assert not {"authorization", "x-gateway-probe", "openai-organization", "openai-project"} & set(download["headers"])
    assert [(item["data"], item["mime_type"]) for item in _done(events, "inline_data.done")] == [(_JPEG, "image/jpeg")]
    # TokenDance reports its output tokens alone
    assert (events[-1]["usage_metadata"]["prompt_tokens"], events[-1]["usage_metadata"]["response_tokens"]) == (
        None,
        {**empty_modality_counts(), "image": 16384},
    )


@pytest.mark.asyncio
async def test_the_images_of_a_message_are_its_references_on_openais_json_edit_request(media_server: str):
    reference = {
        "role": "user",
        "content_items": [
            {"type": "text.done", "text": "Swap "},
            {"type": "image_url.done", "image_url": "https://example.com/a.png"},
            {"type": "text.done", "text": "the colors"},
            {"type": "inline_data.done", "data": _PNG, "mime_type": "image/png"},
        ],
    }
    events = await _run("gpt-image-2.6-flare", "openai-official", media_server, [reference, _text("A boat")], {})

    # a URL goes as it is and inline bytes as a data URL; a message without images is generated
    png_url = "data:image/png;base64," + base64.b64encode(_PNG).decode()
    assert [(request["path"], request["body"]) for request in _MediaServer.requests] == [
        (
            "/v1/images/edits",
            {
                "model": "gpt-image-2.6-flare",
                "prompt": "Swap the colors",
                "images": [{"image_url": "https://example.com/a.png"}, {"image_url": png_url}],
            },
        ),
        ("/v1/images/generations", {"model": "gpt-image-2.6-flare", "prompt": "A boat"}),
    ]
    assert len(_done(events, "inline_data.done")) == 2
    # the reference's tokens are the prompt's images, summed over the two requests
    assert events[-1]["usage_metadata"] == {
        "cached_tokens": None,
        "prompt_tokens": {**empty_modality_counts(), "text": 94, "image": 2048},
        "thoughts_tokens": None,
        "response_tokens": {**empty_modality_counts(), "image": 1648},
    }


@pytest.mark.parametrize(
    ("content_items", "error"),
    [
        ([{"type": "image_url.done", "image_url": "https://example.com/a.png"}], InvalidMessageError),
        (
            [
                {"type": "text.done", "text": "Draw it"},
                {"type": "inline_data.done", "data": _MP3, "mime_type": "audio/mpeg"},
            ],
            UnsupportedContentError,
        ),
    ],
    ids=["image-without-prompt", "audio-beside-text"],
)
@pytest.mark.asyncio
async def test_an_image_request_refuses_a_message_without_a_prompt_or_with_other_media(
    content_items: list[dict[str, Any]], error: type[Exception], media_server: str
):
    client = AutoLLMClient(model="gpt-image-2.5-flare", api_key="sk-PROBE", base_url=media_server)

    with pytest.raises(error):
        [
            event
            async for event in client.streaming_response(
                messages=[{"role": "user", "content_items": content_items}], config={}
            )
        ]
    assert _MediaServer.requests == []


async def _run_with_plugins_of(endpoint: str, model: str, base_url: str, messages: list[dict[str, Any]]) -> list[Any]:
    """Run openai-image against the local server with the plugins the given endpoint enables."""
    client = AutoLLMClient(model=model, client_type="openai-image", api_key="sk-PROBE", base_url=base_url)
    sdk = client._client._client  # noqa: SLF001
    client._client._plugins = enabled_plugins(IMAGE_PLUGINS, model, endpoint, sdk)  # noqa: SLF001
    assert client._client._plugins  # noqa: SLF001
    events = [event async for event in client.streaming_response(messages=messages, config={})]
    assert_stream_grammar(events)
    return events


_REFERENCE = {
    "role": "user",
    "content_items": [
        {"type": "text.done", "text": "Swap the colors"},
        {"type": "image_url.done", "image_url": "https://example.com/a.png"},
    ],
}


@pytest.mark.asyncio
async def test_openrouter_takes_the_references_as_input_references_and_counts_seedreams_images(media_server: str):
    events = await _run_with_plugins_of(
        "https://openrouter.ai/api/v1", "bytedance-seed/seedream-5-0-flash", media_server, [_REFERENCE]
    )

    assert [(request["path"], request["body"]) for request in _MediaServer.requests] == [
        (
            "/v1/images/generations",
            {
                "model": "bytedance-seed/seedream-5-0-flash",
                "prompt": "Swap the colors",
                "input_references": [{"type": "image_url", "image_url": {"url": "https://example.com/a.png"}}],
            },
        )
    ]
    # Seedream bills by the image, generated and referenced, whatever tokens are reported
    assert events[-1]["usage_metadata"] == {
        "cached_tokens": None,
        "prompt_tokens": {**empty_modality_counts(), "image": 1000},
        "thoughts_tokens": None,
        "response_tokens": {**empty_modality_counts(), "image": 1000},
    }


@pytest.mark.asyncio
async def test_seedream_5_5s_reference_images_are_counted_and_priced_as_openrouter_bills_them(media_server: str):
    two_references = {
        "role": "user",
        "content_items": [
            *_REFERENCE["content_items"],
            {"type": "image_url.done", "image_url": "https://example.com/b.png"},
        ],
    }
    events = await _run_with_plugins_of(
        "https://openrouter.ai/api/v1", "bytedance-seed/seedream-5-5", media_server, [two_references, _text("A boat")]
    )

    usage = events[-1]["usage_metadata"]
    assert usage == {
        "cached_tokens": None,
        "prompt_tokens": {**empty_modality_counts(), "image": 2000},
        "thoughts_tokens": None,
        "response_tokens": {**empty_modality_counts(), "image": 2000},
    }
    # $0.02 per generated image and $0.008 per reference
    row = next(
        model
        for model in list_supported_models()
        if model["model"] == "bytedance-seed/seedream-5-5" and model["client"] == "openai-image"
    )
    assert compute_cost(usage, row["pricing"]) == pytest.approx(2 * 0.02 + 2 * 0.008)


@pytest.mark.asyncio
async def test_openrouters_output_splits_into_the_responses_image_and_text_and_the_thoughts(media_server: str):
    events = await _run_with_plugins_of(
        "https://openrouter.ai/api/v1", "google/gemini-nano-banana-2.1", media_server, [_text("A boat")]
    )

    assert _MediaServer.requests[0]["path"] == "/v1/images/generations"
    assert events[-1]["usage_metadata"] == {
        "cached_tokens": text_counts(0),
        "prompt_tokens": text_counts(1152),
        "thoughts_tokens": text_counts(55),
        "response_tokens": {**empty_modality_counts(), "text": 115, "image": 1120},
    }


@pytest.mark.asyncio
async def test_tokendance_takes_the_references_as_image_and_counts_its_images(media_server: str):
    events = await _run_with_plugins_of(
        "https://tokendance.space/gateway/v1", "qwen-image-2.1-turbo", media_server, [_REFERENCE, _text("A boat")]
    )

    post_reference, _, post_text, _ = _MediaServer.requests
    assert (post_reference["path"], post_reference["body"]) == (
        "/v1/images/generations",
        {"model": "qwen-image-2.1-turbo", "prompt": "Swap the colors", "image": ["https://example.com/a.png"]},
    )
    assert (post_text["path"], post_text["body"]) == (
        "/v1/images/generations",
        {"model": "qwen-image-2.1-turbo", "prompt": "A boat"},
    )
    # every image of TokenDance's is billed per image and its input not at all, summed over the requests
    assert events[-1]["usage_metadata"] == {
        "cached_tokens": None,
        "prompt_tokens": empty_modality_counts(),
        "thoughts_tokens": None,
        "response_tokens": {**empty_modality_counts(), "image": 2000},
    }


@pytest.mark.asyncio
async def test_a_link_that_cannot_be_downloaded_raises_with_its_status(media_server: str):
    client = AutoLLMClient(model="expired-link", client_type="openai-image", api_key="sk-PROBE", base_url=media_server)

    with pytest.raises(ProviderStreamError) as exc_info:
        [event async for event in client.streaming_response(messages=[_text("A boat")], config={})]
    assert exc_info.value.code == 403


# --- openai-speech: the voice, the audio's chunks and type, the bytes billed


def test_a_voice_is_sent_only_from_one_speaker():
    client = AutoLLMClient(model="fish-audio/drama-3", client_type="openai-speech", api_key="sk-PROBE")

    assert client.transform_uni_config_to_model_config({"tts_config": [{"voice": "Adrian"}]}) == {
        "model": "fish-audio/drama-3",
        "voice": "Adrian",
    }
    with pytest.raises(UnsupportedParameterError) as exc_info:
        client.transform_uni_config_to_model_config(
            {"tts_config": [{"voice": "Adrian", "speaker": "A"}, {"voice": "Delia", "speaker": "B"}]}
        )
    assert exc_info.value.parameter == "tts_config"


@pytest.mark.asyncio
async def test_speech_streams_its_pcm_as_one_item_per_message_and_counts_the_inputs_bytes(media_server: str):
    texts = ["Héllo, wörld.", "你好，世界。"]
    events = await _run("fish-audio/drama-3", "openai-speech", media_server, [_text(text) for text in texts], {})

    # no voice without tts_config, and the endpoint's default format
    assert [request["body"] for request in _MediaServer.requests] == [
        {"model": "fish-audio/drama-3", "input": text} for text in texts
    ]
    assert _MediaServer.requests[0]["headers"]["authorization"] == "Bearer sk-PROBE"
    deltas = _done(events, "inline_data.delta")
    assert len(deltas) >= 2
    assert {delta["mime_type"] for delta in deltas} == {"audio/l16; rate=44100; channels=1"}
    assert [(item["data"], item["mime_type"]) for item in _done(events, "inline_data.done")] == [
        (_PCM, "audio/l16; rate=44100; channels=1"),
        (_PCM, "audio/l16; rate=44100; channels=1"),
    ]
    # 15 + 18 UTF-8 bytes, as Fish Audio bills them
    assert events[-1]["usage_metadata"] == {
        "cached_tokens": None,
        "prompt_tokens": text_counts(33),
        "thoughts_tokens": None,
        "response_tokens": empty_modality_counts(),
    }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("model", "client_type", "deepseek", "frame_size"),
    [
        ("fish-audio/drama-3", "openai-speech", False, 2),
        ("stereo-pcm", "openai-speech", False, 4),
        ("deepseek-tts", "deepseek-official", True, 2),
    ],
)
async def test_speech_sends_pcm_in_whole_frames_whatever_the_chunks_split(
    media_server: str, model: str, client_type: str, deepseek: bool, frame_size: int
):
    base_url = _deepseek(media_server) if deepseek else media_server
    events = await _run(model, client_type, base_url, [_text("Hi")], {})

    # the endpoint's 333-byte pieces split samples; every fragment holds whole frames, so it plays alone
    deltas = _done(events, "inline_data.delta")
    assert len(deltas) >= 2
    assert all(len(delta["data"]) % frame_size == 0 for delta in deltas)
    assert b"".join(delta["data"] for delta in deltas) == _PCM


@pytest.mark.asyncio
async def test_speech_sends_the_bytes_of_a_cut_last_frame_as_the_last_fragment(media_server: str):
    events = await _run("deepseek-tts", "deepseek-official", _deepseek(media_server), [_text("cut")], {})

    deltas = _done(events, "inline_data.delta")
    assert all(len(delta["data"]) % 2 == 0 for delta in deltas[:-1])
    assert len(deltas[-1]["data"]) % 2 == 1
    assert [item["data"] for item in _done(events, "inline_data.done")] == [_PCM[:-1]]


@pytest.mark.parametrize("model", ["fish-audio/drama-3", "deepseek-tts"])
def test_a_speech_chunk_with_no_whole_frame_is_the_empty_delta_event(model: str):
    client = AutoLLMClient(model=model, client_type="openai-speech" if "/" in model else None, api_key="sk-PROBE")

    event = client.transform_model_output_to_uni_event((0, "audio/pcm;rate=24000;channels=1", b""))

    assert event["content_items"] == []
    assert event["event_type"] == "delta"


@pytest.mark.asyncio
async def test_speech_in_another_format_keeps_its_content_type_and_sends_the_voice(media_server: str):
    events = await _run("tts-1", "openai-speech", media_server, [_text("Hi")], {"tts_config": [{"voice": "alloy"}]})

    assert _MediaServer.requests[0]["body"] == {"model": "tts-1", "input": "Hi", "voice": "alloy"}
    assert [(item["data"], item["mime_type"]) for item in _done(events, "inline_data.done")] == [(_MP3, "audio/mpeg")]


@pytest.mark.asyncio
async def test_gemini_speech_on_an_openai_compatible_endpoint_defaults_its_voice_to_kore(media_server: str):
    await _run("google/gemini-3.8-flash-tts", "openai-speech", media_server, [_text("Hi")], {})
    await _run(
        "google/gemini-3.8-flash-tts",
        "openai-speech",
        media_server,
        [_text("Hi")],
        {"tts_config": [{"voice": "Puck"}]},
    )

    assert [request["body"] for request in _MediaServer.requests] == [
        {"model": "google/gemini-3.8-flash-tts", "input": "Hi", "voice": "Kore"},
        {"model": "google/gemini-3.8-flash-tts", "input": "Hi", "voice": "Puck"},
    ]


@pytest.mark.asyncio
async def test_gemini_speech_counts_25_audio_tokens_a_second_of_each_answer_rounded_up(media_server: str):
    events = await _run(
        "google/gemini-3.8-flash-tts", "openai-speech", media_server, [_text("Hi"), _text("Héllo")], {}
    )

    # each answer is 2,048 bytes of 16-bit PCM at 24 kHz mono, 0.043 s or 1.07 audio tokens, which counts 2; the
    # input is still counted in UTF-8 bytes, 2 + 6
    assert events[-1]["usage_metadata"] == {
        "cached_tokens": None,
        "prompt_tokens": text_counts(8),
        "thoughts_tokens": None,
        "response_tokens": {**empty_modality_counts(), "audio": 4},
    }


@pytest.mark.parametrize("config", [{}, {"tts_config": None}, {"tts_config": []}], ids=["absent", "none", "empty"])
@pytest.mark.parametrize(
    ("model", "client_type", "base_path", "sent"),
    [
        (
            "fish-audio/drama-3",
            "openai-speech",
            "/v1",
            ("/v1/audio/speech", {"model": "fish-audio/drama-3", "input": "Hi"}),
        ),
        ("deepseek-tts", "deepseek-official", "", ("/v1/tools/tts", {"text": "Hi", "format": "pcm"})),
    ],
)
@pytest.mark.asyncio
async def test_speech_without_a_speaker_sends_no_voice(
    media_server: str,
    model: str,
    client_type: str,
    base_path: str,
    sent: tuple[str, dict[str, Any]],
    config: dict[str, Any],
):
    await _run(model, client_type, f"{media_server.removesuffix('/v1')}{base_path}", [_text("Hi")], config)

    assert [(request["path"], request["body"]) for request in _MediaServer.requests] == [sent]


@pytest.fixture
def cut_speech_server() -> Iterator[str]:
    """A speech endpoint whose chunked answer breaks off before its last chunk, as DeepSeek's does when
    synthesis fails after the audio has begun."""
    listener = socket.create_server(("127.0.0.1", 0))

    def serve() -> None:
        while True:
            try:
                connection, _ = listener.accept()
            except OSError:
                return
            with connection:
                request = b""
                while b"\r\n\r\n" not in request:
                    request += connection.recv(65536)
                head, _, body = request.partition(b"\r\n\r\n")
                length = next(
                    int(line.split(b":")[1])
                    for line in head.split(b"\r\n")
                    if line.lower().startswith(b"content-length")
                )
                while len(body) < length:
                    body += connection.recv(65536)
                connection.sendall(
                    b"HTTP/1.1 200 OK\r\nContent-Type: audio/pcm; rate=24000; channels=1\r\n"
                    b"Transfer-Encoding: chunked\r\n\r\n200\r\n" + _PCM[:512] + b"\r\n"
                )

    threading.Thread(target=serve, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{listener.getsockname()[1]}"
    finally:
        listener.close()


@pytest.mark.parametrize(
    ("model", "client_type", "base_path"),
    [("fish-audio/drama-3", "openai-speech", "/v1"), ("deepseek-tts", "deepseek-official", "")],
)
@pytest.mark.asyncio
async def test_a_speech_answer_cut_off_mid_way_raises_and_never_stops(
    cut_speech_server: str, model: str, client_type: str, base_path: str
):
    client = AutoLLMClient(
        model=model, client_type=client_type, api_key="sk-PROBE", base_url=f"{cut_speech_server}{base_path}"
    )
    events = []

    # DeepSeek: "如果音频已经开始返回后合成失败，响应会中途断开，请把提前结束的响应视为失败"
    with pytest.raises(Exception, match="incomplete chunked read"):
        async for event in client.streaming_response(messages=[_text("Hi")], config={}):
            events.append(event)

    assert _done(events, "inline_data.delta")
    assert all(event["event_type"] == "delta" for event in events)


@pytest.mark.parametrize("stop", ["aclose", "abort"])
@pytest.mark.parametrize(
    ("model", "client_type", "base_path"),
    [("fish-audio/drama-3", "openai-speech", "/v1"), ("deepseek-tts", "deepseek-speech", "")],
)
@pytest.mark.asyncio
async def test_stopping_a_speech_stream_closes_its_connection(
    stop: str, model: str, client_type: str, base_path: str, monkeypatch: pytest.MonkeyPatch
):
    # the client under test reaches the local endpoint directly
    for name in ("http_proxy", "https_proxy", "all_proxy", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
        monkeypatch.delenv(name, raising=False)
    closed = asyncio.Event()

    async def speak(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        head = (await reader.readuntil(b"\r\n\r\n")).decode().lower()
        await reader.readexactly(int(head.split("content-length:")[1].split("\r\n")[0]))
        writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: audio/pcm;rate=44100;channels=1\r\n")
        writer.write(b"Transfer-Encoding: chunked\r\n\r\n%x\r\n%s\r\n" % (len(_PCM), _PCM))
        await writer.drain()
        # the endpoint is still speaking: nothing more arrives until the client closes the connection
        with suppress(ConnectionError):
            while await reader.read(1024):
                pass
        closed.set()
        writer.close()

    server = await asyncio.start_server(speak, "127.0.0.1", 0)
    try:
        client = AutoLLMClient(
            model=model,
            client_type=client_type,
            api_key="sk-PROBE",
            base_url=f"http://127.0.0.1:{server.sockets[0].getsockname()[1]}{base_path}",
        )
        signal = AbortSignal()
        stream = client.streaming_response(messages=[_text("Count to a thousand.")], config={}, signal=signal)
        first = await anext(stream)
        assert first["content_items"][0]["type"] == "inline_data.delta"

        if stop == "aclose":
            await stream.aclose()
        else:
            reading = asyncio.create_task(anext(stream))
            await asyncio.sleep(0.05)
            signal.abort("stop")
            with pytest.raises(asyncio.CancelledError):
                await reading
        await asyncio.wait_for(closed.wait(), 0.5)
    finally:
        server.close()
        await server.wait_closed()


# --- openai-transcription: the upload, PCM wrapped as WAV, the refusals, the seconds billed


@pytest.mark.asyncio
async def test_a_transcription_uploads_the_audio_as_it_is_and_counts_its_seconds_rounded_up(media_server: str):
    events = await _run(
        "fish-audio/transcribe-1",
        "openai-transcription",
        media_server,
        [_audio(_MP3, "audio/mpeg"), _audio(_MP3, "audio/mpeg")],
        {},
    )

    request = _MediaServer.requests[0]
    assert request["headers"]["authorization"] == "Bearer sk-PROBE"
    assert request["headers"]["content-type"].startswith("multipart/form-data; boundary=")
    # the model and the file, and no prompt
    assert request["body"] == {"model": "fish-audio/transcribe-1", "file": ("audio.mp3", "audio/mpeg", _MP3)}
    assert [item["text"] for item in _done(events, "text.done")] == ["Hello.", "Hello."]
    assert events[-1]["usage_metadata"] == {
        "cached_tokens": None,
        "prompt_tokens": {**empty_modality_counts(), "audio": 16},
        "thoughts_tokens": None,
        "response_tokens": empty_modality_counts(),
    }


@pytest.mark.parametrize("mime_type", ["audio/l16; rate=24000; channels=1", "audio/pcm;rate=24000;channels=2"])
@pytest.mark.asyncio
async def test_headerless_pcm_is_uploaded_as_wav_of_its_rate_and_channels(mime_type: str, media_server: str):
    await _run("fish-audio/transcribe-1", "openai-transcription", media_server, [_audio(_PCM, mime_type)], {})

    name, content_type, data = _MediaServer.requests[0]["body"]["file"]
    assert (name, content_type) == ("audio.wav", "audio/wav")
    with wave.open(io.BytesIO(data)) as wav:
        channels = 2 if "channels=2" in mime_type else 1
        assert (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) == (24000, channels, 2)
        assert wav.readframes(wav.getnframes()) == _PCM


@pytest.mark.parametrize(
    ("content_items", "error"),
    [
        ([{"type": "inline_data.done", "data": _PCM, "mime_type": "audio/l16"}], InvalidMessageError),
        (
            [
                {"type": "inline_data.done", "data": _MP3, "mime_type": "audio/mpeg"},
                {"type": "inline_data.done", "data": _MP3, "mime_type": "audio/mpeg"},
            ],
            InvalidMessageError,
        ),
        (
            [
                {"type": "inline_data.done", "data": _MP3, "mime_type": "audio/mpeg"},
                {"type": "text.done", "text": "Transcribe this."},
            ],
            UnsupportedContentError,
        ),
        ([{"type": "inline_data.done", "data": _PNG, "mime_type": "image/png"}], UnsupportedContentError),
        ([{"type": "image_url.done", "image_url": "https://example.com/a.png"}], UnsupportedContentError),
    ],
    ids=["pcm-without-rate", "two-audio-items", "text-beside-audio", "image-inline-data", "image-url"],
)
@pytest.mark.parametrize(
    ("model", "client_type"),
    [("fish-audio/transcribe-1", "openai-transcription"), ("deepseek-asr", "deepseek-transcription")],
)
@pytest.mark.asyncio
async def test_a_transcription_refuses_a_message_that_is_not_one_audio_item(
    content_items: list[dict[str, Any]], error: type[Exception], model: str, client_type: str, media_server: str
):
    client = AutoLLMClient(model=model, client_type=client_type, api_key="sk-PROBE", base_url=media_server)

    with pytest.raises(error):
        [
            event
            async for event in client.streaming_response(
                messages=[{"role": "user", "content_items": content_items}], config={}
            )
        ]
    assert _MediaServer.requests == []


# --- deepseek-speech: PCM asked for, the voice, the audio's chunks and type, the characters billed


def _deepseek(media_server: str) -> str:
    """The base URL DeepSeek's tools sit under, at /v1/tools/."""
    return media_server.removesuffix("/v1")


def test_deepseek_speech_asks_for_pcm_and_sends_a_voice_only_from_one_speaker():
    client = AutoLLMClient(model="deepseek-tts", api_key="sk-PROBE")

    assert client.transform_uni_config_to_model_config({"thinking_level": "high", "max_tokens": 10}) == {
        "format": "pcm"
    }
    assert client.transform_uni_config_to_model_config({"tts_config": [{"voice": "tide"}]}) == {
        "format": "pcm",
        "voice_id": "tide",
    }
    with pytest.raises(UnsupportedParameterError) as exc_info:
        client.transform_uni_config_to_model_config(
            {"tts_config": [{"voice": "stella", "speaker": "A"}, {"voice": "tide", "speaker": "B"}]}
        )
    assert exc_info.value.parameter == "tts_config"


@pytest.mark.asyncio
async def test_deepseek_speech_streams_its_pcm_as_one_item_per_message_and_counts_the_characters_billed(
    media_server: str,
):
    # a Han character outside the Basic Multilingual Plane, two inside it, a space and a
    # compatibility ideograph, escaped so that no editor normalizes the last one away
    texts = [
        "Hello, world.",
        "\U00004f60\U0000597d\U0000ff0c\U00004e16\U0000754c\U00003002",
        "\U00020bb7\U000091ce\U00005bb6 \U0000f900",
    ]
    events = await _run("deepseek-tts", "deepseek-official", _deepseek(media_server), [_text(t) for t in texts], {})

    # the text and the format alone: no voice without tts_config, no model, no filter_markdown
    assert [(request["path"], request["body"]) for request in _MediaServer.requests] == [
        ("/v1/tools/tts", {"text": text, "format": "pcm"}) for text in texts
    ]
    assert _MediaServer.requests[0]["headers"]["authorization"] == "Bearer sk-PROBE"
    deltas = _done(events, "inline_data.delta")
    assert len(deltas) >= 3
    assert {delta["mime_type"] for delta in deltas} == {"audio/l16; rate=24000; channels=1"}
    assert [(item["data"], item["mime_type"]) for item in _done(events, "inline_data.done")] == [
        (_PCM, "audio/l16; rate=24000; channels=1")
    ] * 3
    # 13 characters, then 4 Han characters and 2 others, then 4 Han characters and a space
    assert events[-1]["usage_metadata"] == {
        "cached_tokens": None,
        "prompt_tokens": text_counts(13 + 10 + 9),
        "thoughts_tokens": None,
        "response_tokens": empty_modality_counts(),
    }
    assert events[-1]["finish_reason"] == "stop"


@pytest.mark.asyncio
async def test_deepseek_speech_refuses_a_message_with_no_text_before_any_request(media_server: str):
    client = AutoLLMClient(model="deepseek-tts", api_key="sk-PROBE", base_url=_deepseek(media_server))

    with pytest.raises(InvalidMessageError) as exc_info:
        [event async for event in client.streaming_response(messages=[_text("Hi"), _text("")], config={})]
    assert exc_info.value.message_index == 1
    assert _MediaServer.requests == []


@pytest.mark.parametrize(
    ("content_type", "mime_type"),
    [
        (_DEEPSEEK_PCM, "audio/l16; rate=24000; channels=1"),
        ("Audio/PCM;channels=2;rate=16000", "audio/l16; rate=16000; channels=2"),
        ("audio/wav", "audio/wav"),
    ],
)
def test_deepseek_speech_names_pcm_audio_l16_of_its_rate_and_channels_and_keeps_any_other_type(
    content_type: str, mime_type: str
):
    client = AutoLLMClient(model="deepseek-tts", api_key="sk-PROBE")

    assert client.transform_model_output_to_uni_event((1, content_type, b"\x00\x01"))["content_items"] == [
        {"type": "inline_data.delta", "data": b"\x00\x01", "mime_type": mime_type, "fidelity": {"item_id": "1"}}
    ]


# --- deepseek-transcription: the file alone, PCM wrapped as WAV, the seconds billed


@pytest.mark.asyncio
async def test_deepseek_transcription_uploads_the_file_alone_and_counts_its_seconds_rounded_up(media_server: str):
    events = await _run(
        "deepseek-asr",
        "deepseek-official",
        _deepseek(media_server),
        [_audio(_OGG, "audio/ogg"), _audio(_PCM, "audio/l16; rate=24000; channels=1")],
        {"thinking_level": "high"},
    )

    first, second = _MediaServer.requests
    assert (first["path"], first["headers"]["authorization"]) == ("/v1/tools/asr", "Bearer sk-PROBE")
    assert first["headers"]["content-type"].startswith("multipart/form-data; boundary=")
    # the file alone, sent as it is: no model and no prompt
    assert first["body"] == {"file": ("audio.ogg", "audio/ogg", _OGG)}
    # headerless PCM goes as WAV of its rate and channels
    assert list(second["body"]) == ["file"]
    name, content_type, data = second["body"]["file"]
    assert (name, content_type) == ("audio.wav", "audio/wav")
    with wave.open(io.BytesIO(data)) as wav:
        assert (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) == (24000, 1, 2)
        assert wav.readframes(wav.getnframes()) == _PCM
    assert [item["text"] for item in _done(events, "text.done")] == ["Hello.", "Hello."]
    # 5,720 ms is billed as 6 seconds, for each request
    assert events[-1]["usage_metadata"] == {
        "cached_tokens": None,
        "prompt_tokens": {**empty_modality_counts(), "audio": 12},
        "thoughts_tokens": None,
        "response_tokens": empty_modality_counts(),
    }
    assert events[-1]["finish_reason"] == "stop"


# --- DeepSeek's audio clients: its refusals as the SDK raises them, no models endpoint


@pytest.mark.asyncio
async def test_a_refusal_of_deepseeks_is_the_sdks_error_with_deepseeks_message(media_server: str):
    speech = AutoLLMClient(model="deepseek-tts", api_key="sk-PROBE", base_url=_deepseek(media_server))
    transcription = AutoLLMClient(model="deepseek-asr", api_key="sk-PROBE", base_url=_deepseek(media_server))

    with pytest.raises(openai.BadRequestError, match="Invalid voice_id 'Kore'") as exc_info:
        [
            event
            async for event in speech.streaming_response(
                messages=[_text("Hi")], config={"tts_config": [{"voice": "Kore"}]}
            )
        ]
    assert exc_info.value.status_code == 400
    with pytest.raises(openai.BadRequestError, match="Unsupported audio format") as exc_info:
        [event async for event in transcription.streaming_response(messages=[_audio(_FLAC, "audio/flac")], config={})]
    assert exc_info.value.status_code == 400


@pytest.mark.parametrize(
    ("model", "client_type"),
    [
        ("deepseek-tts", None),
        ("deepseek-tts", "deepseek-speech"),
        ("deepseek-asr", None),
        ("deepseek-asr", "deepseek-transcription"),
    ],
)
@pytest.mark.asyncio
async def test_deepseeks_audio_endpoints_list_no_models(model: str, client_type: str | None, media_server: str):
    client = AutoLLMClient(model=model, client_type=client_type, api_key="sk-PROBE", base_url=_deepseek(media_server))

    with pytest.raises(UnsupportedOperationError):
        await client.list_models()
    assert _MediaServer.requests == []


# --- all of them: what they cannot send is refused before any request


@pytest.mark.parametrize(
    ("model", "client_type"),
    [
        ("gpt-image-2.5-flare", "openai-image"),
        ("fish-audio/drama-3", "openai-speech"),
        ("fish-audio/transcribe-1", "openai-transcription"),
        ("deepseek-tts", "deepseek-speech"),
        ("deepseek-asr", "deepseek-transcription"),
    ],
)
@pytest.mark.asyncio
async def test_a_media_client_refuses_fast_mode_and_what_it_cannot_send_before_any_request(
    model: str, client_type: str, media_server: str
):
    client = AutoLLMClient(model=model, client_type=client_type, api_key="sk-PROBE", base_url=media_server)
    pdf = {
        "role": "user",
        "content_items": [{"type": "inline_data.done", "data": b"%PDF-", "mime_type": "application/pdf"}],
    }

    with pytest.raises(UnsupportedContentError):
        [event async for event in client.streaming_response(messages=[pdf], config={})]
    with pytest.raises(UnsupportedParameterError):
        [event async for event in client.streaming_response(messages=[_text("x")], config={"fast_mode": True})]
    assert _MediaServer.requests == []


# --- dashscope-video: the task created, read until it ends, its video downloaded, the seconds billed

_MP4 = b"\x00\x00\x00\x18ftypisom" + b"\x00" * 52

# TokenDance's answers for happywan in the shape they returned live (api_captures/dashscope-video/,
# 2026-12-11): the created task, the task while it runs and once it has succeeded; the failed task
# is DashScope's documented one. The link is filled in with the local server's address.
_TASK_ID = "30f6976e-d7c0-4a31-8b7d-44480ed9c73f"
_CREATED = {"output": {"task_id": _TASK_ID, "task_status": "PENDING"}, "request_id": "72fb3f26"}
_RUNNING = {
    "request_id": "a5426942",
    "model": "happywan",
    "output": {
        "task_id": _TASK_ID,
        "task_status": "RUNNING",
        "submit_time": "2026-12-12 05:23:32.877",
        "scheduled_time": "2026-12-12 05:23:32.925",
    },
}
_SUCCEEDED = {
    "request_id": "bef45f0d",
    "model": "happywan",
    "output": {
        "task_id": _TASK_ID,
        "task_status": "SUCCEEDED",
        "submit_time": "2026-12-12 05:23:32.877",
        "scheduled_time": "2026-12-12 05:23:32.925",
        "end_time": "2026-12-12 05:25:48.860",
        "video_url": "{origin}/storage/video.mp4?Expires=1797110746&Signature=abc",
        "orig_prompt": "A paper plane glides from left to right across a clear blue sky.",
        "output_format": "mp4",
    },
    "usage": {
        "duration": 2.0,
        "SR": 480,
        "video_count": 1,
        "output_video_duration": 2.0,
        "input_video_duration": 0.0,
        "fps": 24,
        "ratio": "16:9",
    },
}
_FAILED = {
    "request_id": "e5e57877",
    "output": {
        "task_id": _TASK_ID,
        "task_status": "FAILED",
        "code": "InvalidParameter",
        "message": "The two modes are mutually exclusive.",
    },
}


class _VideoServer(BaseHTTPRequestHandler):
    """Records every request and answers as TokenDance's DashScope gateway does: the task runs for
    one read and then succeeds, fails for the prompt "fail" and runs forever for the prompt "slow"."""

    requests: list[dict[str, Any]] = []
    prompt = ""

    def _send(self, status: int, content_type: str, payload: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_POST(self) -> None:  # noqa: N802 - the name is BaseHTTPRequestHandler's
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        headers = {name.lower(): value for name, value in self.headers.items()}
        type(self).requests.append({"method": "POST", "path": self.path, "headers": headers, "body": body})
        type(self).prompt = body["input"].get("prompt", "")
        self._send(200, "application/json", json.dumps(_CREATED).encode())

    def do_GET(self) -> None:  # noqa: N802 - the name is BaseHTTPRequestHandler's
        headers = {name.lower(): value for name, value in self.headers.items()}
        reads = [request for request in type(self).requests if request["path"].endswith(f"/tasks/{_TASK_ID}")]
        type(self).requests.append({"method": "GET", "path": self.path, "headers": headers, "body": None})
        if self.path.startswith("/storage/video.mp4"):
            self._send(200, "video/mp4", _MP4)
            return
        if type(self).prompt == "slow" or not reads:
            task = _RUNNING
        elif type(self).prompt == "fail":
            task = _FAILED
        else:
            task = _SUCCEEDED
        origin = f"http://127.0.0.1:{self.server.server_address[1]}"
        self._send(200, "application/json", json.dumps(task).replace("{origin}", origin).encode())

    def log_message(self, *args: object) -> None:
        """Keep the request log out of the test output."""


@pytest.fixture
def video_server(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    # the client under test reaches the local endpoint directly
    for name in ("http_proxy", "https_proxy", "all_proxy", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
        monkeypatch.delenv(name, raising=False)
    _VideoServer.requests = []
    _VideoServer.prompt = ""
    server = ThreadingHTTPServer(("127.0.0.1", 0), _VideoServer)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}/v1"
    finally:
        server.shutdown()
        server.server_close()


def _video_client(base_url: str, endpoint: str | None = None) -> AutoLLMClient:
    """happywan on the local server, read every 10 ms, with the plugins of the given endpoint."""
    client = AutoLLMClient(model="happywan", client_type="dashscope-video", api_key="sk-PROBE", base_url=base_url)
    client._client.poll_interval = 0.01  # noqa: SLF001
    if endpoint is not None:
        sdk = client._client._client  # noqa: SLF001
        client._client._plugins = enabled_plugins(VIDEO_PLUGINS, "happywan", endpoint, sdk)  # noqa: SLF001
        assert client._client._plugins  # noqa: SLF001
    return client


@pytest.mark.parametrize(
    ("video_config", "parameters"),
    [
        (
            {"aspect_ratio": "9:16", "resolution": "360p", "duration": 3},
            {"resolution": "480P", "ratio": "9:16", "duration": 3},
        ),
        ({"resolution": "720p"}, {"resolution": "720P"}),
        ({"resolution": "1080p", "aspect_ratio": "21:9"}, {"resolution": "1080P", "ratio": "21:9"}),
        (None, {}),
    ],
)
def test_a_video_config_is_sent_as_dashscopes_resolution_tier_ratio_and_duration(
    video_config: dict[str, Any] | None, parameters: dict[str, Any]
):
    client = AutoLLMClient(model="happywan", client_type="dashscope-video", api_key="sk-PROBE")
    config = {} if video_config is None else {"video_config": video_config}

    assert client.transform_uni_config_to_model_config(config) == parameters


@pytest.mark.parametrize("video_config", [{"resolution": "4K"}, {"aspect_ratio": "2:3"}, {"aspect_ratio": "3:2"}])
def test_a_video_config_dashscope_has_no_tier_or_ratio_for_is_refused(video_config: dict[str, Any]):
    client = AutoLLMClient(model="happywan", client_type="dashscope-video", api_key="sk-PROBE")

    with pytest.raises(UnsupportedParameterError):
        client.transform_uni_config_to_model_config({"video_config": video_config})


@pytest.mark.asyncio
async def test_a_tokendance_video_task_is_created_read_until_it_succeeds_and_its_video_downloaded(video_server: str):
    client = _video_client(video_server, "https://tokendance.space/gateway/alibaba/happywan/v1")

    events = [
        event
        async for event in client.streaming_response(
            messages=[_text("A paper plane")],
            config={"video_config": {"resolution": "360p", "duration": 2}},
        )
    ]

    assert_stream_grammar(events)
    create, *reads, download = _VideoServer.requests
    assert create["path"] == "/v1/video-synthesis"
    assert create["headers"]["authorization"] == "Bearer sk-PROBE"
    assert create["headers"]["x-dashscope-async"] == "enable"
    assert create["body"] == {
        "model": "happywan",
        "input": {"prompt": "A paper plane"},
        "parameters": {"resolution": "480P", "duration": 2},
    }
    assert [read["path"] for read in reads] == [f"/v1/tasks/{_TASK_ID}"] * 2
    # the link points at object storage: no credential goes there
    assert download["path"].startswith("/storage/video.mp4?")
    assert "authorization" not in download["headers"]
    assert _done(events, "inline_data.done") == [{"type": "inline_data.done", "data": _MP4, "mime_type": "video/mp4"}]
    usage = events[-1]["usage_metadata"]
    assert usage == {
        "cached_tokens": None,
        "prompt_tokens": empty_modality_counts(),
        "thoughts_tokens": None,
        "response_tokens": {**empty_modality_counts(), "video": 2000},
    }
    assert events[-1]["finish_reason"] == "stop"
    # TokenDance bills ¥0.828 a second at 1080P, the rate the row stores
    row = next(model for model in list_supported_models(currency="CNY") if model["model"] == "happywan")
    assert compute_cost(usage, row["pricing"]) == pytest.approx(2 * 0.828)


@pytest.mark.asyncio
async def test_a_video_task_on_dashscope_itself_is_created_on_dashscopes_path(video_server: str):
    client = _video_client(video_server)

    [event async for event in client.streaming_response(messages=[_text("A paper plane")], config={})]

    assert _VideoServer.requests[0]["path"] == "/v1/services/aigc/video-generation/video-synthesis"
    assert _VideoServer.requests[0]["body"]["parameters"] == {}


@pytest.mark.asyncio
async def test_the_images_and_audio_of_a_message_are_its_reference_media(video_server: str):
    client = _video_client(video_server)
    message = {
        "role": "user",
        "content_items": [
            {"type": "text.done", "text": "The ball in image 1 bounces to audio 1"},
            {"type": "image_url.done", "image_url": "https://example.com/ball.png"},
            {"type": "inline_data.done", "data": _PNG, "mime_type": "image/png"},
            {"type": "inline_data.done", "data": b"RIFF", "mime_type": "audio/wav"},
        ],
    }

    [event async for event in client.streaming_response(messages=[message], config={})]

    assert _VideoServer.requests[0]["body"]["input"] == {
        "prompt": "The ball in image 1 bounces to audio 1",
        "media": [
            {"type": "reference_image", "url": "https://example.com/ball.png"},
            {"type": "reference_image", "url": f"data:image/png;base64,{base64.b64encode(_PNG).decode()}"},
            {"type": "reference_audio", "url": f"data:audio/wav;base64,{base64.b64encode(b'RIFF').decode()}"},
        ],
    }
    assert "reference_task_type" not in _VideoServer.requests[0]["body"]["parameters"]


@pytest.mark.asyncio
async def test_a_video_reference_is_refused_before_any_request(video_server: str):
    client = _video_client(video_server)
    video = {"role": "user", "content_items": [{"type": "inline_data.done", "data": _MP4, "mime_type": "video/mp4"}]}

    with pytest.raises(UnsupportedContentError):
        [event async for event in client.streaming_response(messages=[video], config={})]
    assert _VideoServer.requests == []


@pytest.mark.asyncio
async def test_a_failed_video_task_raises_with_its_code_and_message(video_server: str):
    client = _video_client(video_server)

    with pytest.raises(ProviderStreamError, match="FAILED: The two modes are mutually exclusive") as exc_info:
        [event async for event in client.streaming_response(messages=[_text("fail")], config={})]
    assert exc_info.value.code == "InvalidParameter"


@pytest.mark.asyncio
async def test_a_video_task_still_running_after_the_timeout_raises(video_server: str):
    client = _video_client(video_server)
    client._client.poll_timeout = 0.05  # noqa: SLF001

    with pytest.raises(ProviderStreamError, match="still RUNNING") as exc_info:
        [event async for event in client.streaming_response(messages=[_text("slow")], config={})]
    assert exc_info.value.code == "RUNNING"


@pytest.mark.asyncio
async def test_an_abort_stops_reading_a_video_task(video_server: str):
    client = _video_client(video_server)
    client._client.poll_interval = 30.0  # noqa: SLF001
    signal = AbortSignal()

    reading = asyncio.create_task(anext(client.streaming_response(messages=[_text("slow")], config={}, signal=signal)))
    await asyncio.sleep(0.2)
    signal.abort("stop")

    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(reading, 1.0)
    assert [request["method"] for request in _VideoServer.requests] == ["POST"]


@pytest.mark.asyncio
async def test_dashscope_video_refuses_fast_mode_and_lists_no_models(video_server: str):
    client = _video_client(video_server)

    with pytest.raises(UnsupportedParameterError):
        [event async for event in client.streaming_response(messages=[_text("x")], config={"fast_mode": True})]
    with pytest.raises(UnsupportedOperationError):
        await client.list_models()
    assert _VideoServer.requests == []
