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

from typing import Any, AsyncIterator

from openai import AsyncOpenAI
from openai.types.responses import ResponseInputParam, ResponseStreamEvent

from ..base_client import LLMClient
from ..errors import InvalidMessageError, UnsupportedContentError, UnsupportedParameterError
from ..plugin import enabled_plugins
from ..types import (
    EventContentItem,
    EventType,
    FinishReason,
    PromptCaching,
    ThinkingLevel,
    ToolChoice,
    UniConfig,
    UniEvent,
    UniMessage,
    UsageMetadata,
    text_counts,
)
from ..utils import (
    openai_audio_part,
    openai_client_options,
    prompt_cache_key,
    resolve_credentials,
    split_modality_counts,
)
from .plugins import PLUGINS


class OpenaiResponsesClient(LLMClient):
    """OpenAI Responses-compatible client implementation."""

    def __init__(
        self,
        model: str,
        api_key: str | None = None,
        base_url: str | None = None,
        default_headers: dict[str, str] | None = None,
    ):
        """Initialize OpenAI Responses-compatible client with model, API key, and base URL."""
        self._model = model
        key, url = resolve_credentials(self.__class__.__name__, "openai-responses", api_key, base_url)
        self._client = AsyncOpenAI(
            api_key=key,
            base_url=url,
            **openai_client_options("openai-responses", base_url, key, default_headers),
        )
        self._plugins = enabled_plugins(PLUGINS, model, str(self._client.base_url), self._client)
        self._history: list[UniMessage] = []

    def _convert_thinking_level_to_effort(self, thinking_level: ThinkingLevel) -> str:
        """Convert ThinkingLevel enum to the Responses API reasoning effort."""
        mapping = {
            ThinkingLevel.NONE: "none",
            ThinkingLevel.LOW: "low",
            ThinkingLevel.MEDIUM: "medium",
            ThinkingLevel.HIGH: "high",
            ThinkingLevel.XHIGH: "xhigh",
            ThinkingLevel.MAX: "max",
        }
        return mapping.get(thinking_level)

    def _convert_tool_choice(self, tool_choice: ToolChoice) -> str | dict[str, Any]:
        """Convert ToolChoice to the Responses API tool_choice format with allowed tools support."""
        if isinstance(tool_choice, list):
            # the documented allowed-tools object; without its type OpenAI and OpenRouter refuse it with a 400
            # (verified live 2026-11-02; DeepSeek refuses every forced tool_choice in thinking mode, and
            # MiniMax and Z.AI ignore it in either shape)
            return {
                "type": "allowed_tools",
                "mode": "required",
                "tools": [{"type": "function", "name": name} for name in tool_choice],
            }
        return tool_choice

    def _convert_image_url(self, image_url: str) -> dict[str, str]:
        """Convert an image URL to an input_image item."""
        return {"type": "input_image", "image_url": image_url}

    def transform_uni_config_to_model_config(self, config: UniConfig) -> dict[str, Any]:
        """
        Transform universal configuration to OpenAI Responses-compatible configuration.

        Args:
            config: Universal configuration dict

        Returns:
            OpenAI Responses API configuration dictionary
        """
        openai_config = {"model": self._model, "store": False}

        if config.get("system_prompt") is not None:
            openai_config["instructions"] = config["system_prompt"]

        if config.get("max_tokens") is not None:
            openai_config["max_output_tokens"] = config["max_tokens"]

        if config.get("temperature") is not None:
            openai_config["temperature"] = config["temperature"]

        # Unlike the model-specific Responses clients, the summary stays inside this branch:
        # OpenRouter reads a reasoning object carrying no effort as "reasoning disabled" and
        # refuses it on a forced-thinking model -- "Reasoning is mandatory for this endpoint
        # and cannot be disabled" (400, verified live 2026-09-03 with z-ai/glm-5.3) -- so a
        # summary sent on its own would turn a dropped value into a failed request.
        if config.get("thinking_level") is not None:
            openai_config["reasoning"] = {"effort": self._convert_thinking_level_to_effort(config["thinking_level"])}
            if config.get("thinking_summary"):
                openai_config["reasoning"]["summary"] = "concise"

        if config.get("tools") is not None:
            openai_config["tools"] = [{"type": "function", **tool} for tool in config["tools"]]

        if config.get("tool_choice") is not None:
            openai_config["tool_choice"] = self._convert_tool_choice(config["tool_choice"])

        if config.get("fast_mode"):
            openai_config["service_tier"] = "priority"

        if config.get("prompt_caching") is not None and config["prompt_caching"] != PromptCaching.ENABLE:
            raise UnsupportedParameterError(
                self.__class__.__name__, "prompt_caching", "prompt_caching must be ENABLE for the Responses API."
            )

        if config.get("session_id"):
            openai_config["prompt_cache_key"] = prompt_cache_key(config["session_id"])

        return openai_config

    def transform_uni_message_to_model_input(self, messages: list[UniMessage]) -> ResponseInputParam:
        """
        Transform universal message format to OpenAI Responses-compatible input format.

        Args:
            messages: List of universal message dictionaries

        Returns:
            List of input items for the Responses API
        """
        input_list: list[ResponseInputParam] = []

        for message_index, msg in enumerate(messages):
            message_start = len(input_list)
            content_items: list = []
            last_phase: str | None = None

            for item in msg["content_items"]:
                # anything that is not message content becomes an input item of its own, so the
                # text collected so far is flushed first to keep the original order: a server that
                # merges a function call into the adjacent assistant message rejects a call whose
                # output does not follow it (DeepSeek answers "No tool output found for tool call")
                if item["type"] not in ("text.done", "image_url.done", "inline_data.done") and content_items:
                    # Every turn goes back as a typed message item — the Responses API's EasyInputMessage
                    # shape, where type "message" is valid for any role. A vLLM-style Responses server
                    # answers a bare {"role": "assistant", "content": [...]} item with a 400 on the turn that
                    # replays it and takes the typed form for every role; OpenAI, DeepSeek and MiniMax accept
                    # either shape. Nothing beyond that minimal shape goes out: an id or a status the server
                    # never sent would be an invention.
                    entry = {"type": "message", "role": msg["role"], "content": content_items}
                    if last_phase is not None:
                        entry["phase"] = last_phase
                    input_list.append(entry)
                    content_items = []

                if item["type"] == "text.done":
                    phase = (item.get("fidelity") or {}).get("phase")
                    if msg["role"] == "assistant" and phase:  # split different phases
                        if last_phase is not None and last_phase != phase and content_items:
                            input_list.append(
                                {"type": "message", "role": msg["role"], "content": content_items, "phase": last_phase}
                            )
                            content_items = []

                        last_phase = phase

                    if msg["role"] == "user":
                        content_items.append({"type": "input_text", "text": item["text"]})
                    else:
                        content_items.append({"type": "output_text", "text": item["text"]})
                elif item["type"] == "image_url.done":
                    content_items.append(self._convert_image_url(item["image_url"]))
                elif item["type"] == "inline_data.done" and item["mime_type"].lower().startswith("audio/"):
                    # the Responses API's input_audio part, which it takes in a user message only
                    part = openai_audio_part(item["data"], item["mime_type"])
                    if msg["role"] != "user" or part is None:
                        message = (
                            "The Responses API does not support audio in assistant messages."
                            if msg["role"] != "user"
                            else f"The Responses API does not support {item['mime_type']} audio; "
                            "send WAV, MP3, M4A, WebM or Ogg."
                        )
                        raise UnsupportedContentError(self.__class__.__name__, "inline_data", message)
                    content_items.append(part)
                elif item["type"] == "thinking.done":
                    # the wire shape differs by server: OpenAI-style servers stream summaries and
                    # demand the summary key back (with encrypted_content preserved), while
                    # DeepSeek/Z.AI/MiniMax-style servers accept a reasoning item rebuilt from the
                    # thinking text alone as reasoning_text content
                    fidelity = item.get("fidelity") or {}
                    reasoning = {"type": "reasoning", "summary": []}
                    if fidelity.get("channel") == "summary":
                        if item["thinking"]:
                            reasoning["summary"] = [{"type": "summary_text", "text": item["thinking"]}]
                    elif item["thinking"]:
                        reasoning["content"] = [{"type": "reasoning_text", "text": item["thinking"]}]

                    for key in ("encrypted_content", "signature", "format"):
                        if fidelity.get(key) is not None:
                            reasoning[key] = fidelity[key]

                    input_list.append(reasoning)
                elif item["type"] == "tool_call.done":
                    input_list.append(
                        {
                            "type": "function_call",
                            "call_id": item["tool_call_id"],
                            "name": item["name"],
                            "arguments": item["arguments"],
                        }
                    )
                elif item["type"] == "tool_result.done":
                    if "tool_call_id" not in item:
                        raise InvalidMessageError(
                            self.__class__.__name__,
                            "tool_call_id is required for tool result.",
                            item_type="tool_result",
                        )

                    # NOTE: tool results are input items
                    image_parts = []
                    if "images" in item:
                        for image_url in item["images"]:
                            image_parts.append(self._convert_image_url(image_url))

                    # a plain string is the form every OpenAI-compatible server accepts for a text
                    # result; the content-part list is reserved for results carrying images, which
                    # only servers with multimodal tool messages take
                    output = (
                        [{"type": "input_text", "text": item["text"]}, *image_parts] if image_parts else item["text"]
                    )

                    input_list.append(
                        {"type": "function_call_output", "call_id": item["tool_call_id"], "output": output}
                    )
                else:
                    raise InvalidMessageError(self.__class__.__name__, f"Unknown item: {item}", item_type=item["type"])

            if content_items:
                entry = {"type": "message", "role": msg["role"], "content": content_items}
                if last_phase is not None:
                    entry["phase"] = last_phase
                input_list.append(entry)

            if all(entry["type"] == "reasoning" for entry in input_list[message_start:]):
                raise InvalidMessageError(
                    self.__class__.__name__,
                    f"message {message_index} has nothing {self.__class__.__name__} can send",
                    message_index=message_index,
                )

        return input_list

    def transform_model_output_to_uni_event(self, model_output: ResponseStreamEvent) -> UniEvent:
        """
        Transform one OpenAI Responses-compatible streaming event into a universal event, identifying items by
        output item id. An item needs no done: it is done when the next one begins or the stream ends.

        Args:
            model_output: OpenAI Responses API streaming event

        Returns:
            Universal event dictionary, an empty delta event when the wire event carries nothing universal
        """
        event_type: EventType = "delta"
        content_items: list[EventContentItem] = []
        usage_metadata: UsageMetadata | None = None
        finish_reason: FinishReason | None = None

        openai_event_type = model_output.type
        if openai_event_type in ("response.output_text.delta", "response.refusal.delta"):
            # a refusal is the answer, streamed on its own content part of the message item
            content_items.append(
                {
                    "type": "text.delta",
                    "text": model_output.delta,
                    "fidelity": {"item_id": getattr(model_output, "item_id", None)},
                }
            )

        elif openai_event_type in ("response.reasoning_text.delta", "response.reasoning_summary_text.delta"):
            content_items.append(
                {
                    "type": "thinking.delta",
                    "thinking": model_output.delta,
                    "fidelity": {"item_id": getattr(model_output, "item_id", None)},
                }
            )

        elif openai_event_type == "response.output_item.added":
            # an item begins: a delta under its id, empty unless it carries the call's name or the
            # message's phase, ends the item before it
            item = model_output.item
            if item.type == "function_call":
                content_items.append(
                    {
                        "type": "tool_call.delta",
                        "name": item.name,
                        "arguments": "",
                        "tool_call_id": item.call_id,
                        # a server that sends no item id still sends the call id
                        "fidelity": {"item_id": item.id or item.call_id},
                    }
                )
            elif item.type == "message":
                phase = getattr(item, "phase", None)
                content_items.append(
                    {
                        "type": "text.delta",
                        "text": "",
                        "fidelity": {"item_id": getattr(item, "id", None), **({"phase": phase} if phase else {})},
                    }
                )
            elif item.type == "reasoning":
                content_items.append(
                    {"type": "thinking.delta", "thinking": "", "fidelity": {"item_id": getattr(item, "id", None)}}
                )
            else:
                # an item of another type (a built-in tool's call, say) would carry output no item maps
                self._skip_unrecognized(model_output, model_output.item.type)

        elif openai_event_type == "response.output_item.done":
            item = model_output.item
            if item.type == "reasoning":
                # the last delta of a reasoning item: the wire shape of the completed item, so a
                # replay reproduces the channel that carried the thinking plus the fields the server
                # demands back
                fidelity = {"item_id": getattr(item, "id", None)}
                if getattr(item, "summary", None):
                    fidelity["channel"] = "summary"
                for key in ("encrypted_content", "signature", "format"):
                    if getattr(item, key, None) is not None:
                        fidelity[key] = getattr(item, key)

                content_items.append({"type": "thinking.delta", "thinking": "", "fidelity": fidelity})

        elif openai_event_type == "response.function_call_arguments.delta":
            content_items.append(
                {
                    "type": "tool_call.delta",
                    "name": "",
                    "arguments": model_output.delta,
                    "tool_call_id": "",
                    "fidelity": {"item_id": getattr(model_output, "item_id", None)},
                }
            )

        elif openai_event_type in ("response.completed", "response.incomplete"):
            event_type = "stop"
            finish_reason_mapping = {
                "completed": "stop",
                "incomplete": "length",
            }
            if model_output.response.status:
                finish_reason = finish_reason_mapping.get(model_output.response.status, "unknown")

            if model_output.response.usage:
                # some servers drop the detail blocks (e.g. MiniMax on truncation), so their counts stay None
                input_details = model_output.response.usage.input_tokens_details
                output_details = model_output.response.usage.output_tokens_details
                cached_tokens = input_details.cached_tokens if input_details else None
                reasoning_tokens = output_details.reasoning_tokens if output_details else None
                # the details split the input by cache and the output by reasoning; an audio_tokens a
                # server reports is the one modality read, the rest of the input being text
                usage_metadata = {
                    "cached_tokens": text_counts(cached_tokens) if cached_tokens is not None else None,
                    "prompt_tokens": split_modality_counts(
                        model_output.response.usage.input_tokens - (cached_tokens or 0),
                        audio=getattr(input_details, "audio_tokens", None),
                    ),
                    "thoughts_tokens": text_counts(reasoning_tokens) if reasoning_tokens is not None else None,
                    "response_tokens": text_counts(
                        model_output.response.usage.output_tokens - (reasoning_tokens or 0)
                    ),
                }

        elif openai_event_type in (
            "response.created",
            "response.in_progress",
            "response.output_text.done",
            "response.refusal.done",
            "response.function_call_arguments.done",
            "response.reasoning_text.done",
            "response.reasoning_summary_part.added",
            "response.reasoning_summary_part.done",
            "response.reasoning_summary_text.done",
            "response.content_part.added",
            "response.content_part.done",
            "keepalive",  # gateway heartbeat on long generations; carries no content
        ):
            # lifecycle events, and repeats of what the deltas carry
            pass

        else:
            # a gateway injects its own events (heartbeats, cost tickers) into the stream, and
            # killing a long generation over one costs more than dropping it
            self._skip_unrecognized(model_output)

        return {
            "role": "assistant",
            "event_type": event_type,
            "content_items": content_items,
            "usage_metadata": usage_metadata,
            "finish_reason": finish_reason,
        }

    async def _streaming_response_internal(
        self,
        messages: list[UniMessage],
        config: UniConfig,
    ) -> AsyncIterator[UniEvent]:
        """Stream generate using an OpenAI Responses-compatible API with unified conversion methods."""
        # Use unified config conversion
        openai_config = self.transform_uni_config_to_model_config(config)

        # Use unified message conversion
        input_list = self.transform_uni_message_to_model_input(messages)

        request = {**openai_config, "input": input_list, "stream": True}
        for plugin in self._plugins:
            await plugin.on_request(config, request)

        # Stream generate
        stream = await self._client.responses.create(**request)
        async with stream:
            async for model_event in stream:
                for plugin in self._plugins:
                    plugin.on_wire_event(model_event)

                event = self.transform_model_output_to_uni_event(model_event)
                for plugin in self._plugins:
                    plugin.on_event(event)

                yield event

    async def list_models(self) -> list[str]:
        """
        List the model ids the configured endpoint serves.

        Returns:
            list[str]: The model ids, in the order the endpoint returned them.
        """
        return [model.id async for model in self._client.models.list()]
