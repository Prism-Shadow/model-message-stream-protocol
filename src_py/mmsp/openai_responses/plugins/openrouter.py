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

from typing import Any

from ...errors import UnsupportedContentError
from ...plugin import ClientPlugin
from ...types import UniConfig


# OpenRouter's Responses API names the audio formats it takes for an audio part's `input_audio.format`:
# WAV and MP3 (openrouter.ai/docs/guides/overview/multimodal/audio, read 2026-12-11).
_AUDIO_FORMATS = {"audio/wav": "wav", "audio/mpeg": "mp3"}


class OpenRouterPlugin(ClientPlugin):
    """
    What OpenRouter's Responses API needs of an audio part.

    It takes audio as `{"type": "input_audio", "input_audio": {"data": <base64>, "format": "wav" |
    "mp3"}}`; its request validator answers OpenAI's `audio_url` part, and any other format, with 400
    "Invalid Responses API request" before routing (verified 2026-12-11 with openai/gpt-6.3-astra).
    """

    hosts = ("openrouter.ai",)

    async def on_request(self, config: UniConfig, request: dict[str, Any]) -> None:
        for entry in request["input"]:
            if entry.get("type") != "message" or not isinstance(entry.get("content"), list):
                continue

            for index, part in enumerate(entry["content"]):
                if part.get("type") != "input_audio" or not isinstance(part.get("audio_url"), str):
                    continue

                # the part holds data:<type>;base64,<data>, as the transform writes it
                header, _, data = part["audio_url"].partition(",")
                audio_type = header[5:].split(";")[0]
                audio_format = _AUDIO_FORMATS.get(audio_type)
                if audio_format is None:
                    raise UnsupportedContentError(
                        "OpenaiResponsesClient",
                        "inline_data",
                        f"OpenRouter does not support {audio_type} audio; send WAV or MP3.",
                    )
                entry["content"][index] = {
                    "type": "input_audio",
                    "input_audio": {"data": data, "format": audio_format},
                }
