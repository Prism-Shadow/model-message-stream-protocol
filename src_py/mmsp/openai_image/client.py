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
from typing import Any, AsyncIterator

import httpx
from openai import AsyncOpenAI

from ..base_client import LLMClient
from ..errors import (
    InvalidMessageError,
    ProviderStreamError,
    UnsupportedContentError,
    UnsupportedParameterError,
)
from ..plugin import enabled_plugins
from ..types import (
    UniConfig,
    UniEvent,
    UniMessage,
    UsageMetadata,
    add_modality_counts,
    empty_modality_counts,
    text_counts,
)
from ..utils import openai_client_options, resolve_credentials
from .plugins import PLUGINS


# Gemini's 1K and 2K sizes for each aspect ratio of ImageConfig; every one keeps OpenAI's rules:
# sides divisible by 16, 655,360 to 8,294,400 pixels, no edge above 3840, no ratio beyond 3:1
_SIZES = {
    "1:1": {"1K": "1024x1024", "2K": "2048x2048"},
    "2:3": {"1K": "848x1264", "2K": "1696x2528"},
    "3:2": {"1K": "1264x848", "2K": "2528x1696"},
    "3:4": {"1K": "896x1200", "2K": "1792x2400"},
    "4:3": {"1K": "1200x896", "2K": "2400x1792"},
    "9:16": {"1K": "768x1376", "2K": "1536x2752"},
    "16:9": {"1K": "1376x768", "2K": "2752x1536"},
    "21:9": {"1K": "1584x672", "2K": "3168x1344"},
}


class OpenaiImageClient(LLMClient):
    """OpenAI Images-compatible client: image generation by `POST /images/generations`, and from
    reference images by `POST /images/edits`.

    The endpoint answers each request with one JSON, whatever `stream` says: OpenAI sends a single
    `image_generation.completed` event, OpenRouter ignores the flag, and TokenDance sends events of
    its own. Each message is one request, its text the prompt and its images the references.
    """

    def __init__(
        self,
        model: str,
        api_key: str | None = None,
        base_url: str | None = None,
        default_headers: dict[str, str] | None = None,
    ):
        """Initialize OpenAI-compatible image generation client with model, API key, and base URL."""
        self._model = model
        key, url = resolve_credentials(self.__class__.__name__, "openai-image", api_key, base_url)
        self._client = AsyncOpenAI(
            api_key=key,
            base_url=url,
            **openai_client_options("openai-image", base_url, key, default_headers),
        )
        self._plugins = enabled_plugins(PLUGINS, model, str(self._client.base_url), self._client)
        self._history: list[UniMessage] = []

    def transform_uni_config_to_model_config(self, config: UniConfig) -> dict[str, Any]:
        """Transform universal configuration to the image generation request fields besides the prompt.

        `response_format` is never sent: OpenAI refuses it on its GPT Image models, and every
        endpoint answers with `b64_json` or `url` without it.
        """
        if config.get("fast_mode"):
            raise UnsupportedParameterError(
                self.__class__.__name__, "fast_mode", "OpenAI image generation does not support fast mode."
            )

        params: dict[str, Any] = {"model": self._model}
        image_config = config.get("image_config") or {}
        aspect_ratio = image_config.get("aspect_ratio")
        resolution = image_config.get("resolution")
        if aspect_ratio is not None or resolution is not None:
            size = _SIZES.get(aspect_ratio or "1:1", {}).get(resolution or "1K")
            if size is None:
                raise UnsupportedParameterError(
                    self.__class__.__name__,
                    "image_config",
                    "OpenAI image generation does not support this image_config: aspect_ratio takes 1:1, 2:3, "
                    "3:2, 3:4, 4:3, 9:16, 16:9 or 21:9, and resolution 1K or 2K.",
                )
            params["size"] = size
        return params

    def transform_uni_message_to_model_input(
        self, messages: list[UniMessage]
    ) -> list[tuple[str, list[dict[str, str]]]]:
        """Transform universal messages to the requests to send, one per message.

        Each request is the message's text, the prompt, and its images, the references, each an
        `images` entry of OpenAI's JSON edit request: an image URL goes as it is, and inline image
        bytes as a data URL.
        """
        requests = []
        for message_index, msg in enumerate(messages):
            msg_text = ""
            images = []
            for item in msg["content_items"]:
                if item["type"] == "text.done":
                    msg_text += item["text"]
                elif item["type"] == "image_url.done":
                    images.append({"image_url": item["image_url"]})
                elif item["type"] == "inline_data.done" and item["mime_type"].lower().startswith("image/"):
                    data = base64.b64encode(item["data"]).decode()
                    images.append({"image_url": f"data:{item['mime_type']};base64,{data}"})
                else:
                    raise UnsupportedContentError(
                        self.__class__.__name__,
                        item["type"],
                        "OpenAI image generation only supports text and image content items.",
                    )
            if not msg_text:
                raise InvalidMessageError(
                    self.__class__.__name__,
                    f"message {message_index} has no text {self.__class__.__name__} can send as its prompt",
                    message_index=message_index,
                )
            requests.append((msg_text, images))
        return requests

    def transform_model_output_to_uni_event(self, model_output: tuple[dict[str, Any], list[bytes]]) -> UniEvent:
        """Transform one image generation answer into a universal event carrying its images.

        model_output pairs the JSON the endpoint answered with the bytes of each image it lists. An
        image's MIME type is its `media_type` (OpenRouter), else the answer's `output_format` (OpenAI),
        else the type its bytes show (TokenDance names neither).
        """
        answer, images = model_output
        content_items = []
        for image, data in zip(answer["data"], images):
            if image.get("media_type"):
                mime_type = image["media_type"]
            elif answer.get("output_format"):
                mime_type = f"image/{answer['output_format']}"
            elif data.startswith(b"\x89PNG\r\n\x1a\n"):
                mime_type = "image/png"
            elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
                mime_type = "image/webp"
            elif data[:6] in (b"GIF87a", b"GIF89a"):
                mime_type = "image/gif"
            else:
                mime_type = "image/jpeg"
            content_items.append({"type": "inline_data.delta", "data": data, "mime_type": mime_type})

        return {
            "role": "assistant",
            "event_type": "delta",
            "content_items": content_items,
            "usage_metadata": None,
            "finish_reason": None,
        }

    @staticmethod
    def _usage(answer: dict[str, Any]) -> UsageMetadata:
        """
        The usage of one answer, split by modality as its details report it.

        OpenAI reports input and output tokens, OpenRouter prompt and completion tokens. The input's
        `cached_tokens` are the cached bucket and its `image_tokens` the prompt's images, the rest of
        the input its text; the output's `reasoning_tokens` are the thoughts, its `image_tokens` the
        response's images and the rest of the output the response's text. An output that names no
        `image_tokens` is images, all an image endpoint answers with. A split larger than the total
        it is part of is not read: the total is text alone. A bucket the answer reports nothing for
        is None (MMSP-RFC-0012 §3).
        """
        usage = answer.get("usage") or {}
        counted: UsageMetadata = {
            "cached_tokens": None,
            "prompt_tokens": None,
            "thoughts_tokens": None,
            "response_tokens": None,
        }

        input_count = usage.get("input_tokens")
        if input_count is None:
            input_count = usage.get("prompt_tokens")
        if input_count is not None:
            details = usage.get("input_tokens_details") or usage.get("prompt_tokens_details") or {}
            cached = details.get("cached_tokens") or 0
            if cached > input_count:
                cached = 0
            image = details.get("image_tokens") or 0
            if image > input_count - cached:
                image = 0
            if details.get("cached_tokens") is not None:
                counted["cached_tokens"] = text_counts(cached)
            counted["prompt_tokens"] = {
                **empty_modality_counts(),
                "text": input_count - cached - image,
                "image": image,
            }

        output_count = usage.get("output_tokens")
        if output_count is None:
            output_count = usage.get("completion_tokens")
        if output_count is not None:
            details = usage.get("output_tokens_details") or usage.get("completion_tokens_details") or {}
            reasoning = details.get("reasoning_tokens") or 0
            if reasoning > output_count:
                reasoning = 0
            image = details.get("image_tokens")
            if image is None:
                image = output_count - reasoning
            if image > output_count - reasoning:
                image = 0
            if details.get("reasoning_tokens") is not None:
                counted["thoughts_tokens"] = text_counts(reasoning)
            counted["response_tokens"] = {
                **empty_modality_counts(),
                "text": output_count - image - reasoning,
                "image": image,
            }
        return counted

    async def _image_bytes(self, image: dict[str, Any]) -> bytes:
        """The bytes of one image an answer lists: its `b64_json` decoded, else its `url` downloaded.

        The `url` points at the gateway's object storage, not at the endpoint, so the download goes
        through a client of its own and carries no credential, neither the key nor the default
        headers (MMSP-RFC-0006 §7).

        Raises:
            ProviderStreamError: The download answered with an HTTP error, whose status is the code.
        """
        if image.get("b64_json"):
            return base64.b64decode(image["b64_json"])

        async with httpx.AsyncClient(follow_redirects=True) as client:
            response = await client.get(image["url"])
        if response.is_error:
            raise ProviderStreamError(
                self.__class__.__name__,
                response.status_code,
                f"The generated image could not be downloaded: {response.status_code} {response.reason_phrase}",
            )
        return response.content

    async def _streaming_response_internal(
        self,
        messages: list[UniMessage],
        config: UniConfig,
    ) -> AsyncIterator[UniEvent]:
        """Generate images using an OpenAI Images-compatible API, one request per message."""
        params = self.transform_uni_config_to_model_config(config)
        usage: UsageMetadata = {
            "cached_tokens": None,
            "prompt_tokens": None,
            "thoughts_tokens": None,
            "response_tokens": None,
        }
        for prompt, references in self.transform_uni_message_to_model_input(messages):
            # a message with images edits them on OpenAI's JSON edit request; the generations
            # endpoint refuses `images` ("Unknown parameter: 'images'.", verified live 2026-11-28)
            if references:
                request = {"path": "/images/edits", "body": {**params, "prompt": prompt, "images": references}}
            else:
                request = {"path": "/images/generations", "body": {**params, "prompt": prompt}}
            for plugin in self._plugins:
                await plugin.on_request(config, request)
            answer = await self._client.post(request["path"], cast_to=object, body=request["body"])
            # not on the wire: the number of reference images the request sent, for the plugins of an
            # endpoint that bills each reference by the image
            answer["reference_images"] = len(references)
            for plugin in self._plugins:
                plugin.on_wire_event(answer)
            images = [await self._image_bytes(image) for image in answer["data"]]
            event = self.transform_model_output_to_uni_event((answer, images))
            for plugin in self._plugins:
                plugin.on_event(event)
            yield event

            # each bucket summed over the requests (MMSP-RFC-0012 §3)
            counted = self._usage(answer)
            for key, bucket in counted.items():
                if bucket is not None:
                    usage[key] = add_modality_counts(usage[key], bucket)

        yield {
            "role": "assistant",
            "event_type": "stop",
            "content_items": [],
            "usage_metadata": usage,
            "finish_reason": "stop",
        }

    async def list_models(self) -> list[str]:
        """
        List the model ids the configured endpoint serves.

        Returns:
            list[str]: The model ids, in the order the endpoint returned them.
        """
        return [model.id async for model in self._client.models.list()]
