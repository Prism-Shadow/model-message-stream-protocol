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

import asyncio
import base64
import time
from typing import Any, AsyncIterator

import httpx
from openai import AsyncOpenAI

from ..base_client import LLMClient
from ..credentials import CLIENT_CREDENTIALS
from ..errors import (
    ApiKeyRequiredError,
    InvalidMessageError,
    ProviderStreamError,
    UnsupportedContentError,
    UnsupportedOperationError,
    UnsupportedParameterError,
)
from ..plugin import enabled_plugins
from ..types import UniConfig, UniEvent, UniMessage, empty_modality_counts
from ..utils import openai_client_options, resolve_credentials
from .plugins import PLUGINS


# DashScope's resolution tiers for VideoConfig's: 360p takes the lowest tier, 480P, so that a video
# is never sharper than asked for by less than a tier; no tier reaches 4K
_RESOLUTIONS = {"360p": "480P", "720p": "720P", "1080p": "1080P"}

# VideoConfig's aspect ratios DashScope takes; it has no 2:3 or 3:2
_RATIOS = ("1:1", "3:4", "4:3", "9:16", "16:9", "21:9")


class DashscopeVideoClient(LLMClient):
    """DashScope's asynchronous video synthesis: `POST /services/aigc/video-generation/video-synthesis`
    creates a task, `GET /tasks/{task_id}` reports it until it ends, and the video is downloaded from
    the link its answer gives.

    Each message is one task, its text the prompt and its images and audio the references. The OpenAI
    SDK carries the requests, as TokenDance answers errors in OpenAI's format and DashScope's answers
    are plain JSON.

    Of a task's answer the client does not read `request_id` and `model` (the answer's own
    bookkeeping), `output.submit_time`, `scheduled_time`, `end_time` and `orig_prompt` (the task's
    history), `output.last_frame_url` (never asked for), and of the usage `duration` (input and output
    seconds together), `input_video_duration` (the client sends no video, so it is 0), `video_count`
    (always 1), `fps`, `SR` and `ratio` (the video's own format, which its bytes carry).
    """

    # seconds between two reads of a task, as DashScope suggests, and before giving it up
    poll_interval = 15.0
    poll_timeout = 1800.0

    def __init__(
        self,
        model: str,
        api_key: str | None = None,
        base_url: str | None = None,
        default_headers: dict[str, str] | None = None,
    ):
        """Initialize the DashScope video synthesis client with model, API key, and base URL."""
        self._model = model
        key, url = resolve_credentials(self.__class__.__name__, "dashscope-video", api_key, base_url)
        # The wrapped OpenAI SDK falls back to OPENAI_API_KEY when handed None, which would send an
        # OpenAI credential to the DashScope host, so fail loudly instead.
        if not key:
            raise ApiKeyRequiredError(self.__class__.__name__, "dashscope-video", None)
        self._client = AsyncOpenAI(
            api_key=key,
            base_url=url or CLIENT_CREDENTIALS["dashscope-video"].default_base_url,
            **openai_client_options("dashscope-video", base_url, key, default_headers),
        )
        self._plugins = enabled_plugins(PLUGINS, model, str(self._client.base_url), self._client)
        self._history: list[UniMessage] = []

    def transform_uni_config_to_model_config(self, config: UniConfig) -> dict[str, Any]:
        """Transform universal configuration to the task's `parameters`.

        Without a video_config the task takes DashScope's defaults: 1080P, an adaptive ratio and a
        duration the model decides.
        """
        if config.get("fast_mode"):
            raise UnsupportedParameterError(
                self.__class__.__name__, "fast_mode", "DashScope video synthesis does not support fast mode."
            )

        parameters: dict[str, Any] = {}
        video_config = config.get("video_config") or {}
        if video_config.get("resolution") is not None:
            resolution = _RESOLUTIONS.get(video_config["resolution"])
            if resolution is None:
                raise UnsupportedParameterError(
                    self.__class__.__name__,
                    "video_config",
                    f"DashScope video synthesis does not support the resolution {video_config['resolution']}; "
                    "it takes 360p, 720p or 1080p.",
                )
            parameters["resolution"] = resolution
        if video_config.get("aspect_ratio") is not None:
            if video_config["aspect_ratio"] not in _RATIOS:
                raise UnsupportedParameterError(
                    self.__class__.__name__,
                    "video_config",
                    f"DashScope video synthesis does not support the aspect ratio {video_config['aspect_ratio']}; "
                    f"it takes {', '.join(_RATIOS)}.",
                )
            parameters["ratio"] = video_config["aspect_ratio"]
        if video_config.get("duration") is not None:
            parameters["duration"] = video_config["duration"]
        return parameters

    def transform_uni_message_to_model_input(
        self, messages: list[UniMessage]
    ) -> list[tuple[str, list[dict[str, str]]]]:
        """Transform universal messages to the tasks to create, one per message.

        Each task is the message's text, the prompt, and its media: each image a `reference_image` and
        each audio a `reference_audio`, an image URL as it is and inline bytes as a data URL. The task
        type is left to the model (`auto`), which takes references with or without a prompt.
        """
        tasks = []
        for message_index, msg in enumerate(messages):
            msg_text = ""
            media = []
            for item in msg["content_items"]:
                if item["type"] == "text.done":
                    msg_text += item["text"]
                elif item["type"] == "image_url.done":
                    media.append({"type": "reference_image", "url": item["image_url"]})
                elif item["type"] == "inline_data.done" and item["mime_type"].lower().startswith(("image/", "audio/")):
                    data = base64.b64encode(item["data"]).decode()
                    media_type = (
                        "reference_image" if item["mime_type"].lower().startswith("image/") else "reference_audio"
                    )
                    media.append({"type": media_type, "url": f"data:{item['mime_type']};base64,{data}"})
                else:
                    # a reference video goes by a public URL only, which no content item carries
                    raise UnsupportedContentError(
                        self.__class__.__name__,
                        item["type"],
                        "DashScope video synthesis only supports text, image and audio content items.",
                    )
            if not msg_text and not media:
                raise InvalidMessageError(
                    self.__class__.__name__,
                    f"message {message_index} has nothing {self.__class__.__name__} can send",
                    message_index=message_index,
                )
            tasks.append((msg_text, media))
        return tasks

    def transform_model_output_to_uni_event(self, model_output: tuple[dict[str, Any], bytes | None]) -> UniEvent:
        """Transform one answer about a task into a universal event: the video once it has succeeded,
        nothing while it waits or runs.

        model_output pairs the answer with the video's bytes, None before it succeeded. The MIME type
        is the answer's `output_format`: `mov` is QuickTime, and `mp4`, the default, MP4.
        """
        task, video = model_output
        content_items = []
        if video is not None:
            mime_type = "video/quicktime" if task["output"].get("output_format") == "mov" else "video/mp4"
            content_items.append({"type": "inline_data.delta", "data": video, "mime_type": mime_type})

        return {
            "role": "assistant",
            "event_type": "delta",
            "content_items": content_items,
            "usage_metadata": None,
            "finish_reason": None,
        }

    async def _video_bytes(self, url: str) -> bytes:
        """The bytes of a task's video, downloaded from its `video_url`.

        The link points at object storage, not at the endpoint, so the download goes through a client
        of its own and carries no credential, neither the key nor the default headers (MMSP-RFC-0006
        §7).

        Raises:
            ProviderStreamError: The download answered with an HTTP error, whose status is the code.
        """
        async with httpx.AsyncClient(follow_redirects=True) as client:
            response = await client.get(url)
        if response.is_error:
            raise ProviderStreamError(
                self.__class__.__name__,
                response.status_code,
                f"The generated video could not be downloaded: {response.status_code} {response.reason_phrase}",
            )
        return response.content

    async def _streaming_response_internal(
        self,
        messages: list[UniMessage],
        config: UniConfig,
    ) -> AsyncIterator[UniEvent]:
        """Generate a video for each message: create its task, read the task until it ends, and
        download the video of a task that succeeded.

        Raises:
            ProviderStreamError: A task failed, was canceled or is unknown (the code is the task's
                `code`, else its status), or it still runs after poll_timeout seconds.
        """
        parameters = self.transform_uni_config_to_model_config(config)
        video_tokens = 0
        for prompt, media in self.transform_uni_message_to_model_input(messages):
            task_input: dict[str, Any] = {}
            if prompt:
                task_input["prompt"] = prompt
            if media:
                task_input["media"] = media
            request = {
                "path": "/services/aigc/video-generation/video-synthesis",
                "body": {"model": self._model, "input": task_input, "parameters": parameters},
            }
            for plugin in self._plugins:
                await plugin.on_request(config, request)
            # a create request the SDK retried after a lost answer would create and bill a second task
            task = await self._client.post(
                request["path"],
                cast_to=object,
                body=request["body"],
                options={"headers": {"X-DashScope-Async": "enable"}, "max_retries": 0},
            )
            deadline = time.monotonic() + self.poll_timeout
            while True:
                for plugin in self._plugins:
                    plugin.on_wire_event(task)
                status = task["output"]["task_status"]
                if status == "SUCCEEDED":
                    break
                if status not in ("PENDING", "RUNNING"):
                    raise ProviderStreamError(
                        self.__class__.__name__,
                        task["output"].get("code") or status,
                        f"The video task {task['output']['task_id']} ended {status}: "
                        f"{task['output'].get('message') or 'no message'}",
                    )
                event = self.transform_model_output_to_uni_event((task, None))
                for plugin in self._plugins:
                    plugin.on_event(event)
                yield event

                if time.monotonic() >= deadline:
                    raise ProviderStreamError(
                        self.__class__.__name__,
                        status,
                        f"The video task {task['output']['task_id']} is still {status} after {self.poll_timeout:g} s.",
                    )
                # an abort cancels the sleep with the task reading this stream (base_client)
                await asyncio.sleep(self.poll_interval)
                task = await self._client.get(f"/tasks/{task['output']['task_id']}", cast_to=object)

            video = await self._video_bytes(task["output"]["video_url"])
            event = self.transform_model_output_to_uni_event((task, video))
            for plugin in self._plugins:
                plugin.on_event(event)
            yield event
            # 1,000 video tokens a second of the video, which is what DashScope bills (MMSP-RFC-0012 §6)
            video_tokens += round((task.get("usage") or {}).get("output_video_duration", 0) * 1000)

        yield {
            "role": "assistant",
            "event_type": "stop",
            "content_items": [],
            "usage_metadata": {
                "cached_tokens": None,
                "prompt_tokens": empty_modality_counts(),
                "thoughts_tokens": None,
                "response_tokens": {**empty_modality_counts(), "video": video_tokens},
            },
            "finish_reason": "stop",
        }

    async def list_models(self) -> list[str]:
        """DashScope's video synthesis has no models endpoint.

        Raises:
            UnsupportedOperationError: Always.
        """
        raise UnsupportedOperationError(
            self.__class__.__name__, "list_models", "DashScope's video synthesis has no models endpoint."
        )
