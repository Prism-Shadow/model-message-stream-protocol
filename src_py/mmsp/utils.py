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
import hashlib
import math
import os
import re
from collections.abc import Mapping
from typing import Any, Literal

from openai import Omit

from .credentials import CLIENT_CREDENTIALS, environment_credential
from .errors import ApiKeyRequiredError, InvalidMessageError
from .types import ModalityCounts, UsageMetadata, sum_modality_counts


def split_modality_counts(
    total: int, *, image: int | None = None, video: int | None = None, audio: int | None = None
) -> ModalityCounts:
    """
    One usage bucket from a vendor's total and the media tokens its details list (MMSP-RFC-0012 §3).

    Each medium goes in its own key and the rest of the total, the text, in ``text``. A total below the media it
    should hold left them out, so it is the text alone.

    Args:
        total (int): The bucket's total as the vendor reports it.
        image (int | None): The image tokens of the vendor's breakdown; None is 0.
        video (int | None): The video tokens of the vendor's breakdown; None is 0.
        audio (int | None): The audio tokens of the vendor's breakdown; None is 0.

    Returns:
        ModalityCounts: The bucket split by modality, with no tool calls.
    """
    image = image or 0
    video = video or 0
    audio = audio or 0
    media_tokens = image + video + audio
    return {
        "text": total - media_tokens if total >= media_tokens else total,
        "image": image,
        "video": video,
        "audio": audio,
        "tool": 0,
    }


def fix_openrouter_usage_metadata(usage_metadata: UsageMetadata, base_url: str) -> UsageMetadata:
    """
    Fix the usage metadata for OpenRouter.

    OpenRouter occasionally does not include the reasoning tokens to the completion tokens.

    Args:
        usage_metadata (UsageMetadata): The usage metadata.
        base_url (str): The API URL.

    Returns:
        UsageMetadata: The fixed usage metadata.
    """
    fixed_usage_metadata = usage_metadata.copy()
    # the response's text is what remains of the completion tokens after the reasoning (and any media), so it
    # falls below zero when the reasoning was left out of them
    response = fixed_usage_metadata["response_tokens"]
    if "openrouter.ai" in base_url and response and response["text"] < 0:
        fixed_usage_metadata["response_tokens"] = {
            **response,
            "text": response["text"] + sum_modality_counts(fixed_usage_metadata["thoughts_tokens"]),
        }

    return fixed_usage_metadata


def resolve_credentials(
    client: str, client_type: str, api_key: str | None, base_url: str | None
) -> tuple[str | None, str | None]:
    """The key and the endpoint a client is built with; every client resolves them here.

    A key passed in is used, with the base URL passed in, else `<P>_BASE_URL`. Without one,
    environment_credential decides: the environment's key is read for the endpoint the environment
    names or for the client's default endpoint, any other base URL is refused, and a client of an open
    server (`mmsp`, `openai-chat-vllm-adapter`) calls it keyless.

    Args:
        client: The client's class name, for the error
        client_type: The client type whose row of CLIENT_CREDENTIALS the client reads
        api_key: The key passed to the client, if any
        base_url: The base URL passed to the client, if any

    Returns:
        The key and the base URL to build the SDK client with; either may be None, and a None base URL is
        the client's default endpoint

    Raises:
        ApiKeyRequiredError: For a base URL passed without a key that the environment's key may not go to
    """
    resolved_base_url = base_url or os.getenv(CLIENT_CREDENTIALS[client_type].base_url_env) or None
    if api_key:
        return api_key, resolved_base_url

    credential = environment_credential(client_type, base_url)
    if credential is not None and credential.kind == "env":
        return os.getenv(credential.api_key_env) or None, resolved_base_url
    if credential is not None and credential.kind == "keyless":
        return None, resolved_base_url
    raise ApiKeyRequiredError(client, client_type, base_url)


def _openai_environment_header_names() -> list[str]:
    """The names of the headers OPENAI_CUSTOM_HEADERS lists, one `Name: value` per line, as the SDK parses it."""
    lines = (os.getenv("OPENAI_CUSTOM_HEADERS") or "").split("\n")
    return [line[: line.find(":")].strip() for line in lines if ":" in line]


def openai_client_options(
    client_type: str, base_url: str | None, api_key: str | None, default_headers: Mapping[str, str] | None
) -> dict[str, Any]:
    """The options besides its key and its endpoint that a client hands the OpenAI SDK.

    The SDK fills what it is not handed from OpenAI's environment: the organization (OPENAI_ORG_ID), the project
    (OPENAI_PROJECT_ID), the admin key (OPENAI_ADMIN_KEY), the webhook secret (OPENAI_WEBHOOK_SECRET), and every
    header OPENAI_CUSTOM_HEADERS lists. Like OPENAI_API_KEY, all of it goes only where the environment's key goes:
    to the endpoint of an OpenAI client handed no base URL or OpenAI's own default endpoint (environment_credential
    says `env`). For any other endpoint (a gateway, a vLLM server, another vendor's API) each is handed explicitly so
    that none is sent: an empty string for the four options, so the SDK reads none of them, `Omit()` for the
    organization and project headers, so neither goes out, and `Omit()` for each header the variable lists, except an
    Authorization header, which would replace the client's own key and is handed that key instead. The headers
    passed to the client win over all of these.

    Args:
        client_type: The client type whose row of CLIENT_CREDENTIALS the client reads
        base_url: The base URL passed to the client, if any
        api_key: The key the client builds the SDK with
        default_headers: The headers passed to the client, if any

    Returns:
        The keyword arguments to pass to the OpenAI SDK's client
    """
    credential = environment_credential(client_type, base_url)
    environment_endpoint = credential is not None and credential.kind == "env"
    if environment_endpoint and CLIENT_CREDENTIALS[client_type].api_key_env == "OPENAI_API_KEY":
        return {"default_headers": default_headers}

    headers: dict[str, str | Omit] = {"OpenAI-Organization": Omit(), "OpenAI-Project": Omit()}
    for name in _openai_environment_header_names():
        headers[name] = f"Bearer {api_key}" if name.lower() == "authorization" and api_key else Omit()
    return {
        "organization": "",
        "project": "",
        "admin_api_key": "",
        "webhook_secret": "",
        "default_headers": {**headers, **(default_headers or {})},
    }


def is_debug_enabled() -> bool:
    """
    Whether MMSP_DEBUG asks the clients to fail loudly on output they do not recognize.

    Streaming clients skip an unrecognized event so that a gateway's own frames cannot kill a
    long generation. The same silence hides a genuinely new provider event, so the guards stay
    one environment variable away.

    Returns:
        bool: Whether debug mode is on.
    """
    return os.getenv("MMSP_DEBUG", "").strip().lower() not in ("", "0", "false", "no", "off")


def prompt_cache_key(session_id: str) -> str:
    """
    The prompt cache key a session id goes out as (MMSP-RFC-0011).

    OpenAI's Responses API refuses a key of more than 64 characters, counted in code points, and so
    do OpenAI's models behind OpenRouter. A longer id goes out as its SHA-256 hex digest, which has
    64 and keeps one session on one key.

    Args:
        session_id: The session id of the request, not empty

    Returns:
        str: The session id when it has at most 64 characters, else its SHA-256 hex digest.
    """
    if len(session_id) <= 64:
        return session_id
    return hashlib.sha256(session_id.encode("utf-8")).hexdigest()


def image_dimensions(data: bytes) -> tuple[int, int] | None:
    """
    Read the pixel dimensions from the header of a PNG, JPEG, GIF or WebP image.

    Only the header is inspected, so the bytes may be a prefix of the file; a prefix that ends
    before the dimensions are reached reads as unrecognized.

    Args:
        data (bytes): The image bytes, or a prefix of them.

    Returns:
        tuple[int, int] | None: The width and height, or None when the bytes are not a recognized image.
    """
    # PNG: an 8-byte signature, then the IHDR chunk with width and height
    if len(data) >= 24 and data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR":
        return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")

    # GIF: the logical screen size follows the 6-byte signature
    if len(data) >= 10 and data[:6] in (b"GIF87a", b"GIF89a"):
        return int.from_bytes(data[6:8], "little"), int.from_bytes(data[8:10], "little")

    # WebP: a RIFF container whose first chunk names the bitstream flavour
    if len(data) >= 30 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        chunk = data[12:16]
        if chunk == b"VP8 " and data[23:26] == b"\x9d\x01\x2a":
            # lossy: a 3-byte frame tag and the key frame start code precede the size, whose top
            # two bits are a scaling hint
            width = int.from_bytes(data[26:28], "little") & 0x3FFF
            height = int.from_bytes(data[28:30], "little") & 0x3FFF
            return width, height
        if chunk == b"VP8L" and data[20] == 0x2F:
            # lossless: 14 bits of width minus one, then 14 bits of height minus one
            bits = int.from_bytes(data[21:25], "little")
            return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
        if chunk == b"VP8X":
            # extended: the canvas size minus one, 24 bits each, after the flags
            return int.from_bytes(data[24:27], "little") + 1, int.from_bytes(data[27:30], "little") + 1
        return None

    # JPEG: walk the marker segments to the first frame header (SOFn)
    if len(data) >= 4 and data[:2] == b"\xff\xd8":
        offset = 2
        while offset + 3 < len(data):
            if data[offset] != 0xFF:
                return None
            marker = data[offset + 1]
            if marker == 0xFF:  # fill byte ahead of a marker
                offset += 1
                continue
            if marker in (0x01, 0xD8) or 0xD0 <= marker <= 0xD7:  # TEM, SOI and RSTn stand alone, without a length
                offset += 2
                continue
            if marker in (0xD9, 0xDA):  # end of image, or scan data before any frame header
                return None
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                if offset + 8 >= len(data):
                    return None
                # length, precision, then height before width
                height = int.from_bytes(data[offset + 5 : offset + 7], "big")
                width = int.from_bytes(data[offset + 7 : offset + 9], "big")
                return width, height
            offset += 2 + int.from_bytes(data[offset + 2 : offset + 4], "big")
        return None

    return None


# The patch count above which the OpenAI vision API rejects an image instead of resizing it
# (Images and vision guide, "Choose an image detail level":
# https://developers.openai.com/api/docs/guides/images-vision).
_OPENAI_PATCH_LIMIT = 30000

# The longest side the OpenAI vision API keeps at `original` detail; a larger image is scaled
# down to fit it before the patches are counted (the same guide, model sizing table).
_OPENAI_ORIGINAL_MAX_SIDE = 65535

# The OpenAI generations whose default `auto` detail sizes an image as `original`.
_ORIGINAL_DETAIL_BY_DEFAULT = ("gpt-5.6", "gpt-6")

# Base64 characters decoded first: 48 bytes, enough for any PNG, GIF or WebP header. A JPEG's
# frame header may sit behind metadata segments, so its window grows by the factor below until
# the header is found or the payload runs out.
_HEADER_PROBE_CHARS = 64
_HEADER_WINDOW_GROWTH = 4

# Characters outside the base64 alphabet, URL-safe variant included, and the map from that
# variant back to the standard alphabet.
_NOT_BASE64 = re.compile(r"[^A-Za-z0-9+/_-]")
_URL_SAFE_TO_STANDARD = str.maketrans("-_", "+/")


def _base64_payload_start(data_url: str) -> int:
    """
    Locate the payload of a base64 data URL.

    Args:
        data_url (str): The URL.

    Returns:
        int: The index of the payload's first character, or -1 when the URL is not a base64 data URL.
    """
    if not data_url.startswith("data:"):
        return -1
    comma = data_url.find(",")
    if comma < 0:
        return -1
    # the token is case-insensitive and may follow a space, as a browser reads it
    params = [param.strip().lower() for param in data_url[5:comma].split(";")]
    return comma + 1 if "base64" in params else -1


def _decode_base64_prefix(text: str) -> bytes:
    """
    Decode a prefix of a base64 payload the way Node's Buffer does.

    Whitespace and other stray characters are skipped, the URL-safe alphabet is accepted, and a
    cut inside a 4-character group or missing padding yields the bytes that are complete, so the
    Python and TypeScript clients measure the same image alike.

    Args:
        text (str): The leading characters of the payload.

    Returns:
        bytes: The decoded bytes.
    """
    chars = _NOT_BASE64.sub("", text).translate(_URL_SAFE_TO_STANDARD)
    if len(chars) % 4 == 1:  # a lone trailing character carries no whole byte
        chars = chars[:-1]
    return base64.b64decode(chars + "=" * (-len(chars) % 4))


def exceeds_openai_patch_limit(image_url: str) -> bool:
    """
    Whether the OpenAI vision API would reject an image at `original` detail.

    The API covers an image with 32-pixel patches and rejects one that needs more than 30,000 of
    them after its own resizing; at `original` detail the only resizing is the 65,535-pixel cap
    on either side. Only a base64 data URL can be measured here: an HTTP(S) URL answers False.
    The Responses clients pass such a URL through for the API to fetch; the Chat client fetches
    it into a data URL first, so it measures the fetched bytes.

    Args:
        image_url (str): The image URL.

    Returns:
        bool: Whether the API would reject the image.
    """
    start = _base64_payload_start(image_url)
    if start < 0:
        return False
    # decode a growing prefix rather than the whole payload
    chars = _HEADER_PROBE_CHARS
    while True:
        data = _decode_base64_prefix(image_url[start : start + chars])
        size = image_dimensions(data)
        if size is not None or data[:2] != b"\xff\xd8" or start + chars >= len(image_url):
            break
        chars *= _HEADER_WINDOW_GROWTH
    if size is None:
        return False

    width, height = size
    longest = max(width, height)
    if longest > _OPENAI_ORIGINAL_MAX_SIDE:
        width = math.floor(width * _OPENAI_ORIGINAL_MAX_SIDE / longest + 0.5)
        height = math.floor(height * _OPENAI_ORIGINAL_MAX_SIDE / longest + 0.5)
    return math.ceil(width / 32) * math.ceil(height / 32) > _OPENAI_PATCH_LIMIT


# The container types the OpenAI Responses API reads audio in, by the MIME types that name them: WAV,
# MP3, M4A, WebM and Ogg, whose container carries its own format
# (developers.openai.com/api/docs/guides/audio-understanding and the `input_audio` part of the
# Responses reference, read 2026-12-11). Raw PCM is left out: the API needs its sample rate, which a
# MIME type need not carry.
_OPENAI_AUDIO_TYPES = {
    "audio/wav": "audio/wav",
    "audio/wave": "audio/wav",
    "audio/x-wav": "audio/wav",
    "audio/mpeg": "audio/mpeg",
    "audio/mp3": "audio/mpeg",
    "audio/mp4": "audio/mp4",
    "audio/m4a": "audio/mp4",
    "audio/x-m4a": "audio/mp4",
    "audio/webm": "audio/webm",
    "audio/ogg": "audio/ogg",
}


def openai_audio_part(data: bytes, mime_type: str) -> dict[str, str] | None:
    """
    The OpenAI Responses API's audio input part for audio bytes: an `input_audio` part holding a base64
    data URL, which the API takes in a user message only.

    Args:
        data (bytes): The audio file's bytes.
        mime_type (str): The MIME type of the `inline_data` item.

    Returns:
        dict[str, str] | None: The part, or None for a type the API does not read.
    """
    audio_type = _OPENAI_AUDIO_TYPES.get(mime_type.split(";")[0].strip().lower())
    if audio_type is None:
        return None
    return {"type": "input_audio", "audio_url": f"data:{audio_type};base64,{base64.b64encode(data).decode('ascii')}"}


def openai_image_detail(model: str, image_url: str) -> Literal["high"] | None:
    """
    The `detail` an OpenAI image part needs so that the API reads the image.

    GPT-5.6 and GPT-6 read the default `auto` detail as `original`, which keeps the image's own
    dimensions and rejects one over 30,000 patches instead of resizing it; `high` has the API
    fit it into 2,500 patches, so the image is read instead of refused (verified live 2026-11-02
    on every GPT-6 model, on Responses, Chat Completions and through OpenRouter). Every other
    model keeps a patch budget at every detail level, so no other model gets the field.

    Args:
        model (str): The model id the request is sent with.
        image_url (str): The image URL as it goes on the wire.

    Returns:
        Literal["high"] | None: "high" when the image needs it, otherwise None.
    """
    reads_original = any(generation in model.lower() for generation in _ORIGINAL_DETAIL_BY_DEFAULT)
    if reads_original and exceeds_openai_patch_limit(image_url):
        return "high"

    return None


def speaker_turns(text: str, speakers: list[str], client: str) -> list[tuple[str, str]]:
    """
    Split a two-speaker TTS script into turns, for the TTS models that take each turn's speaker
    as metadata rather than as a label in the text.

    A line that starts with a configured speaker's name and a colon ("Joe: How's it going?")
    begins that speaker's turn; any other line continues the turn before it.

    Args:
        text: The script, one "Name: line" per turn.
        speakers: The speaker names the request configures.
        client: The client the script is sent through, named in the error.

    Returns:
        list[tuple[str, str]]: (speaker, text) per turn, in order.

    Raises:
        InvalidMessageError: When the script does not begin with a speaker's label.
    """
    turns: list[tuple[str, list[str]]] = []
    for line in text.splitlines():
        name, sep, rest = line.partition(":")
        if sep and name.strip() in speakers:
            turns.append((name.strip(), [rest.strip()]))
        elif turns:
            turns[-1][1].append(line)
        elif line.strip():
            raise InvalidMessageError(
                client,
                f"A two-speaker script must start each turn with a speaker's name and a colon, one of {speakers}.",
                item_type="text",
            )
    return [(speaker, "\n".join(lines).strip()) for speaker, lines in turns]
