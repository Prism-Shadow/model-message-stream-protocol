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
from openai.types.responses import ResponseStreamEvent

from ..base_client import LLMClient
from ..credentials import CLIENT_CREDENTIALS
from ..errors import ApiKeyRequiredError, InvalidMessageError, UnknownEventError, UnsupportedParameterError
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
)
from ..utils import is_debug_enabled, openai_client_options, prompt_cache_key, resolve_credentials


class MiniMaxOfficialClient(LLMClient):
    """MiniMax M-series (M4, M3.1-Flash, M3) client using MiniMax's Responses API."""

    def __init__(
        self,
        model: str,
        api_key: str | None = None,
        base_url: str | None = None,
        default_headers: dict[str, str] | None = None,
    ):
        """Initialize a MiniMax M-series Responses client with a Subscription Key or API key."""
        self._model = model
        key, url = resolve_credentials(self.__class__.__name__, "minimax-official", api_key, base_url)
        # The wrapped OpenAI SDK falls back to OPENAI_API_KEY when handed None, which would send an
        # OpenAI credential to the MiniMax host, so fail loudly instead.
        if not key:
            raise ApiKeyRequiredError(self.__class__.__name__, "minimax-official", None)
        self._client = AsyncOpenAI(
            api_key=key,
            base_url=url or CLIENT_CREDENTIALS["minimax-official"].default_base_url,
            **openai_client_options("minimax-official", base_url, key, default_headers),
        )
        self._history: list[UniMessage] = []

    def _convert_thinking_level_to_effort(self, thinking_level: ThinkingLevel) -> str:
        """Map MMSP thinking levels to the MiniMax reasoning effort vocabulary."""
        model = self._model.lower()
        if "minimax-m3" in model and "minimax-m3." not in model:
            # Older MiniMax-M3 (3.0) accepts "none" and stops at "high".
            mapping = {
                ThinkingLevel.NONE: "none",
                ThinkingLevel.LOW: "low",
                ThinkingLevel.MEDIUM: "medium",
                ThinkingLevel.HIGH: "high",
                ThinkingLevel.XHIGH: "high",
                ThinkingLevel.MAX: "high",
            }
        else:
            # M3.1-Flash and M4 always reason and tune their depth from low to max; "none" is a 400
            # (verified live 2026-10-19 and 2026-12-09: "requires adaptive thinking; ...
            # reasoning.effort=none is not allowed (2013)"), so NONE degrades to the lowest effort. A
            # new generation inherits this, and M2.x take it too: they always reason and accept low,
            # xhigh and max (MiniMax-M2.7 verified live 2026-11-19).
            mapping = {
                ThinkingLevel.NONE: "low",
                ThinkingLevel.LOW: "low",
                ThinkingLevel.MEDIUM: "medium",
                ThinkingLevel.HIGH: "high",
                ThinkingLevel.XHIGH: "xhigh",
                ThinkingLevel.MAX: "max",
            }
        return mapping[thinking_level]

    def _convert_tool_choice(self, tool_choice: ToolChoice) -> str:
        """Validate MiniMax's supported automatic tool-selection modes."""
        if tool_choice == "none" and any(version in self._model.lower() for version in ("m3.1", "minimax-m4")):
            # M3.1-Flash and M4 echo "none" back and call the tools anyway (verified live 2026-10-19
            # and 2026-12-09).
            raise UnsupportedParameterError(
                self.__class__.__name__,
                "tool_choice",
                f"{self._model} does not support tool_choice 'none'.",
            )
        if tool_choice in ("auto", "none"):
            return tool_choice
        raise UnsupportedParameterError(
            self.__class__.__name__,
            "tool_choice",
            "MiniMax Responses API does not support required or named tool selection.",
        )

    def transform_uni_config_to_model_config(self, config: UniConfig) -> dict[str, Any]:
        """Transform universal configuration to MiniMax's Responses API payload."""
        minimax_config: dict[str, Any] = {"model": self._model, "store": False}

        if config.get("system_prompt") is not None:
            minimax_config["instructions"] = config["system_prompt"]
        if config.get("max_tokens") is not None:
            minimax_config["max_output_tokens"] = config["max_tokens"]
        if config.get("temperature") is not None:
            temperature = config["temperature"]
            if not 0 <= temperature <= 1:
                raise UnsupportedParameterError(
                    self.__class__.__name__,
                    "temperature",
                    "MiniMax Responses API does not support temperatures outside the range 0 to 1.",
                )
            minimax_config["temperature"] = temperature
        if config.get("thinking_level") is not None:
            minimax_config["reasoning"] = {"effort": self._convert_thinking_level_to_effort(config["thinking_level"])}
        if config.get("tools") is not None:
            minimax_config["tools"] = [{"type": "function", **tool} for tool in config["tools"]]
        if config.get("tool_choice") is not None:
            minimax_config["tool_choice"] = self._convert_tool_choice(config["tool_choice"])
        if config.get("fast_mode"):
            if any(version in self._model.lower() for version in ("m3.1", "minimax-m4")):
                # M3.1-Flash and M4 ignore service_tier: a priority request runs at the standard tier
                # and answers service_tier null (verified live 2026-10-19 and 2026-12-09).
                raise UnsupportedParameterError(
                    self.__class__.__name__,
                    "fast_mode",
                    f"{self._model} does not support the priority service tier.",
                )
            minimax_config["service_tier"] = "priority"

        if config.get("prompt_caching") == PromptCaching.DISABLE:
            raise UnsupportedParameterError(
                self.__class__.__name__,
                "prompt_caching",
                "MiniMax Responses API does not support disabling its automatic prompt cache.",
            )
        if config.get("prompt_caching") == PromptCaching.ENHANCE:
            raise UnsupportedParameterError(
                self.__class__.__name__,
                "prompt_caching",
                "MiniMax Responses API does not support enhancing its automatic prompt cache.",
            )

        if config.get("session_id"):
            minimax_config["prompt_cache_key"] = prompt_cache_key(config["session_id"])

        return minimax_config

    def transform_uni_message_to_model_input(self, messages: list[UniMessage]) -> list[dict[str, Any]]:
        """Transform universal messages to MiniMax Responses input items."""
        input_list: list[dict[str, Any]] = []

        for message_index, message in enumerate(messages):
            message_start = len(input_list)
            content_items: list[dict[str, Any]] = []
            for item in message["content_items"]:
                # anything that is not message content becomes an input item of its own, so the
                # text collected so far is flushed first to keep the order the model produced
                if item["type"] not in ("text.done", "image_url.done") and content_items:
                    # Every turn goes back as a typed message item — the Responses API's EasyInputMessage
                    # shape, where type "message" is valid for any role. A vLLM-style Responses server
                    # answers a bare {"role": "assistant", "content": [...]} item with a 400 on the turn that
                    # replays it and takes the typed form for every role; OpenAI, DeepSeek and MiniMax accept
                    # either shape. Nothing beyond that minimal shape goes out: an id or a status the server
                    # never sent would be an invention.
                    input_list.append({"type": "message", "role": message["role"], "content": content_items})
                    content_items = []

                if item["type"] == "text.done":
                    content_items.append(
                        {
                            "type": "input_text" if message["role"] == "user" else "output_text",
                            "text": item["text"],
                        }
                    )
                elif item["type"] == "image_url.done":
                    content_items.append({"type": "input_image", "image_url": item["image_url"]})
                elif item["type"] == "thinking.done":
                    # MiniMax accepts a reasoning item rebuilt from the thinking text alone, so no
                    # fidelity is recorded for it.
                    input_list.append(
                        {
                            "type": "reasoning",
                            "content": [{"type": "reasoning_text", "text": item["thinking"]}]
                            if item["thinking"]
                            else [],
                        }
                    )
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

                    output: str | list[dict[str, Any]] = item["text"]
                    if item.get("images"):
                        output = [{"type": "input_text", "text": item["text"]}]
                        output.extend({"type": "input_image", "image_url": image_url} for image_url in item["images"])
                    input_list.append(
                        {
                            "type": "function_call_output",
                            "call_id": item["tool_call_id"],
                            "output": output,
                        }
                    )
                else:
                    raise InvalidMessageError(self.__class__.__name__, f"Unknown item: {item}", item_type=item["type"])

            if content_items:
                input_list.append({"type": "message", "role": message["role"], "content": content_items})

            if all(entry["type"] == "reasoning" for entry in input_list[message_start:]):
                raise InvalidMessageError(
                    self.__class__.__name__,
                    f"message {message_index} has nothing {self.__class__.__name__} can send",
                    message_index=message_index,
                )

        return input_list

    def transform_model_output_to_uni_event(self, model_output: ResponseStreamEvent) -> UniEvent:
        """Transform one MiniMax streaming event into a universal event, identifying items by output item id."""
        event_type: EventType = "delta"
        content_items: list[EventContentItem] = []
        usage_metadata: UsageMetadata | None = None
        finish_reason: FinishReason | None = None

        minimax_event_type = model_output.type
        if minimax_event_type in ("response.output_text.delta", "response.refusal.delta"):
            # a refusal is the answer, streamed on its own content part of the message item
            content_items.append(
                {
                    "type": "text.delta",
                    "text": model_output.delta,
                    "fidelity": {"item_id": getattr(model_output, "item_id", None)},
                }
            )

        elif minimax_event_type in ("response.reasoning_text.delta", "response.reasoning_summary_text.delta"):
            # api.minimax.io and TokenDance (live captures 2026-12-11) stream the chain of thought as
            # reasoning_text; a gateway that streams it on the summary channel, as TokenDance does for
            # DeepSeek, sends the same thinking, so both spellings are read
            content_items.append(
                {
                    "type": "thinking.delta",
                    "thinking": model_output.delta,
                    "fidelity": {"item_id": getattr(model_output, "item_id", None)},
                }
            )

        elif minimax_event_type == "response.output_item.added":
            # a message or reasoning item begins: an empty delta under its id ends the item before it
            if model_output.item.type == "message":
                content_items.append(
                    {"type": "text.delta", "text": "", "fidelity": {"item_id": getattr(model_output.item, "id", None)}}
                )
            elif model_output.item.type == "reasoning":
                content_items.append(
                    {
                        "type": "thinking.delta",
                        "thinking": "",
                        "fidelity": {"item_id": getattr(model_output.item, "id", None)},
                    }
                )
            elif model_output.item.type != "function_call" and is_debug_enabled():
                # a call is read whole from response.output_item.done
                raise UnknownEventError(self.__class__.__name__, str(model_output))

        elif minimax_event_type == "response.output_item.done":
            # MiniMax's tool calls are read from the completed item alone: the argument deltas are
            # left unread rather than reconciled against this item, and the call streams as one
            # delta carrying the whole arguments, so what a consumer streams and the call it is
            # handed are one and the same.
            item = model_output.item
            if item.type == "function_call":
                content_items.append(
                    {
                        "type": "tool_call.delta",
                        "name": item.name,
                        # a server may complete a call without its arguments field
                        "arguments": item.arguments or "",
                        "tool_call_id": item.call_id,
                        # a server that sends no item id still sends the call id
                        "fidelity": {"item_id": item.id or item.call_id},
                    }
                )
            elif item.type not in ("message", "reasoning") and is_debug_enabled():
                # only a call is read here: a completed message or reasoning item repeats what its
                # deltas carried. TokenDance also puts encrypted_content on the reasoning item, left
                # unread because a replay of the thinking text alone is billed the same input and cached
                # tokens as one carrying it (replay probe 2026-12-11)
                raise UnknownEventError(self.__class__.__name__, str(model_output))

        elif minimax_event_type in ("response.completed", "response.incomplete"):
            event_type = "stop"
            response = model_output.response
            finish_reason_mapping: dict[str, FinishReason] = {"completed": "stop", "incomplete": "length"}
            if response.status:
                finish_reason = finish_reason_mapping.get(response.status, "unknown")

            if response.usage:
                # MiniMax drops the detail blocks on truncated responses, so their counts stay None.
                input_details = response.usage.input_tokens_details
                output_details = response.usage.output_tokens_details
                cached_tokens = input_details.cached_tokens if input_details else None
                reasoning_tokens = output_details.reasoning_tokens if output_details else None
                usage_metadata = {
                    "cached_tokens": cached_tokens,
                    "prompt_tokens": response.usage.input_tokens - (cached_tokens or 0),
                    "thoughts_tokens": reasoning_tokens,
                    "response_tokens": response.usage.output_tokens - (reasoning_tokens or 0),
                }

        elif (
            minimax_event_type
            not in (
                "response.created",
                "response.in_progress",
                "response.output_text.done",
                "response.refusal.done",
                "response.reasoning_text.done",
                "response.reasoning_summary_part.added",
                "response.reasoning_summary_part.done",
                "response.reasoning_summary_text.done",
                "response.function_call_arguments.delta",
                "response.function_call_arguments.done",
                "response.content_part.added",
                "response.content_part.done",
                "keepalive",  # gateway heartbeat on long generations; carries no content
            )
            and is_debug_enabled()
        ):
            raise UnknownEventError(self.__class__.__name__, str(model_output))

        return {
            "role": "assistant",
            "event_type": event_type,
            "content_items": content_items,
            "usage_metadata": usage_metadata,
            "finish_reason": finish_reason,
        }

    async def _streaming_response_internal(
        self, messages: list[UniMessage], config: UniConfig
    ) -> AsyncIterator[UniEvent]:
        """Stream MiniMax Responses events with unified conversion methods."""
        minimax_config = self.transform_uni_config_to_model_config(config)
        input_list = self.transform_uni_message_to_model_input(messages)

        stream = await self._client.responses.create(**minimax_config, input=input_list, stream=True)
        async with stream:
            async for model_event in stream:
                yield self.transform_model_output_to_uni_event(model_event)

    async def list_models(self) -> list[str]:
        """
        List the model ids the configured endpoint serves.

        Returns:
            list[str]: The model ids, in the order the endpoint returned them.
        """
        return [model.id async for model in self._client.models.list()]
