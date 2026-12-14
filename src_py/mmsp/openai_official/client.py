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
from ..types import (
    EventContentItem,
    EventType,
    FinishReason,
    PromptCaching,
    Role,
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
    openai_image_detail,
    prompt_cache_key,
    resolve_credentials,
    split_modality_counts,
)


# The models that take the "none" reasoning effort: GPT-5.1 to GPT-5.6, GPT-6 Luna and GPT-6.1 Terra
# (verified live 2026-10-14 and 2026-11-02). GPT-6 Astra, GPT-6.1 Sol, GPT-6.2 Astra and GPT-6.2 Sol
# reject both "none" and "minimal" with a 400 (verified live 2026-09-09 and 2026-11-18: "Unsupported
# value: 'none' is not supported with the 'gpt-6-astra' model. Supported values are: 'low', 'medium',
# 'high', 'xhigh', and 'max'."), so every other model runs NONE at "low", which a new generation
# inherits. GPT-6.3 Astra documents the same five efforts, "low" to "max" (its model page and
# OpenRouter's supported_efforts, read 2026-12-11; not probed live). GPT-5 itself refuses "none" too
# ("Supported values are: 'minimal', 'low', 'medium', and 'high'.", gpt-5-mini verified live
# 2026-11-19), hence the dot in "gpt-5.".
_NONE_EFFORT_MODELS = ("gpt-5.", "gpt-6-luna", "gpt-6.1-terra")
# The generations that take prompt_cache_options; GPT-5.5 answers 400 "prompt_cache_options is not
# supported on this model" (verified live 2026-11-02).
_PROMPT_CACHE_OPTIONS = ("gpt-5.6", "gpt-6")
# The models that read audio: "Only GPT-6.3 Astra currently supports audio understanding in the Responses
# API" (developers.openai.com/api/docs/guides/audio-understanding, read 2026-12-11). Audio for any other
# model is refused before the request goes out.
_AUDIO_INPUT_MODELS = ("gpt-6.3-astra",)


class OpenAIOfficialClient(LLMClient):
    """GPT-6-specific LLM client implementation (also serves GPT-5.6, GPT-5.5 and GPT-5.4)."""

    def __init__(
        self,
        model: str,
        api_key: str | None = None,
        base_url: str | None = None,
        default_headers: dict[str, str] | None = None,
    ):
        """Initialize GPT-6 client with model and API key."""
        self._model = model
        key, url = resolve_credentials(self.__class__.__name__, "openai-official", api_key, base_url)
        self._client = AsyncOpenAI(
            api_key=key,
            base_url=url,
            **openai_client_options("openai-official", base_url, key, default_headers),
        )
        self._history: list[UniMessage] = []

    def _convert_thinking_level_to_effort(self, thinking_level: ThinkingLevel) -> str:
        """Convert ThinkingLevel enum to OpenAI's reasoning effort."""
        # family routing ignores case, so the generation markers do too
        if thinking_level == ThinkingLevel.NONE and any(model in self._model.lower() for model in _NONE_EFFORT_MODELS):
            return "none"

        mapping = {
            ThinkingLevel.NONE: "low",
            ThinkingLevel.LOW: "low",
            ThinkingLevel.MEDIUM: "medium",
            ThinkingLevel.HIGH: "high",
            ThinkingLevel.XHIGH: "xhigh",
            ThinkingLevel.MAX: "max",
        }
        return mapping.get(thinking_level)

    def _convert_tool_choice(self, tool_choice: ToolChoice) -> str | dict[str, Any]:
        """Convert ToolChoice to OpenAI's tool_choice format with allowed tools support."""
        if isinstance(tool_choice, list):
            # without its type the object is refused: 400 "Missing required parameter: 'tool_choice.type'"
            # (verified live 2026-11-02 on GPT-6 Astra, GPT-6.1 Sol, GPT-6.1 Terra and GPT-6 Luna, and
            # 2026-11-18 on GPT-6.2 Astra and GPT-6.2 Sol)
            return {
                "type": "allowed_tools",
                "mode": "required",
                "tools": [{"type": "function", "name": name} for name in tool_choice],
            }
        return tool_choice

    def _convert_image_url(self, image_url: str) -> dict[str, str]:
        """Convert an image URL to an input_image item, at the detail the API needs to read it."""
        item = {"type": "input_image", "image_url": image_url}
        if detail := openai_image_detail(self._model, image_url):
            item["detail"] = detail

        return item

    def _convert_audio(self, role: Role, data: bytes, mime_type: str) -> dict[str, str]:
        """Convert an audio inline_data item to an input_audio part, which the API takes in a user message
        only and in the container types it reads."""
        if not any(version in self._model.lower() for version in _AUDIO_INPUT_MODELS):
            raise UnsupportedContentError(
                self.__class__.__name__, "inline_data", f"{self._model} does not support audio inputs."
            )
        if role != "user":
            raise UnsupportedContentError(
                self.__class__.__name__, "inline_data", "OpenAI does not support audio in assistant messages."
            )

        part = openai_audio_part(data, mime_type)
        if part is None:
            raise UnsupportedContentError(
                self.__class__.__name__,
                "inline_data",
                f"OpenAI does not support {mime_type} audio; send WAV, MP3, M4A, WebM or Ogg.",
            )
        return part

    def transform_uni_config_to_model_config(self, config: UniConfig) -> dict[str, Any]:
        """
        Transform universal configuration to OpenAI Responses API configuration.

        Args:
            config: Universal configuration dict

        Returns:
            OpenAI Responses API configuration dictionary
        """
        # Set store to False to avoid validation error
        # https://community.openai.com/t/one-potential-cause-of-item-rs-xx-of-type-reasoning-was-provided-without-its-required-following-item-error-stateless-using-agents-sdk/1370540
        openai_config = {"model": self._model, "store": False, "include": ["reasoning.encrypted_content"]}

        if config.get("system_prompt") is not None:
            openai_config["instructions"] = config["system_prompt"]

        if config.get("max_tokens") is not None:
            openai_config["max_output_tokens"] = config["max_tokens"]

        if config.get("temperature") is not None and config["temperature"] != 1.0:
            raise UnsupportedParameterError(
                self.__class__.__name__, "temperature", "GPT-6 does not support setting temperature."
            )

        if config.get("thinking_level") is not None:
            openai_config["reasoning"] = {"effort": self._convert_thinking_level_to_effort(config["thinking_level"])}

        if config.get("thinking_summary"):
            # reasoning.summary stands on its own, with or without an effort (verified live
            # 2026-09-03 on the OpenAI and OpenRouter endpoints). False needs no key: the
            # Responses API returns no summary unless one is asked for.
            openai_config.setdefault("reasoning", {})["summary"] = "concise"

        if config.get("tools") is not None:
            openai_config["tools"] = [{"type": "function", **tool} for tool in config["tools"]]

        if config.get("tool_choice") is not None:
            openai_config["tool_choice"] = self._convert_tool_choice(config["tool_choice"])

        if config.get("fast_mode"):
            openai_config["service_tier"] = "priority"

        if config.get("prompt_caching") == PromptCaching.ENHANCE and any(
            generation in self._model for generation in _PROMPT_CACHE_OPTIONS
        ):
            # the cache is written with a 30-minute minimum lifetime; enhance asks for 12 hours, at twice
            # the 30-minute write rate. Sent through extra_body: the SDK types prompt_cache_options only
            # from openai 3.0, and its ttl only as "30m", while the Responses API takes "12h" (verified
            # live 2026-11-02; the usage reports the writes under cache_write_tokens_details.ttl_12h_tokens)
            openai_config.setdefault("extra_body", {})["prompt_cache_options"] = {"ttl": "12h"}
        elif config.get("prompt_caching") is not None and config["prompt_caching"] != PromptCaching.ENABLE:
            raise UnsupportedParameterError(
                self.__class__.__name__,
                "prompt_caching",
                "OpenAI does not support this prompt_caching (disable has no equivalent; enhance needs GPT-5.6 "
                "or later).",
            )

        if config.get("session_id"):
            openai_config["prompt_cache_key"] = prompt_cache_key(config["session_id"])

        return openai_config

    def transform_uni_message_to_model_input(self, messages: list[UniMessage]) -> ResponseInputParam:
        """
        Transform universal message format to OpenAI Responses API input format.

        Args:
            messages: List of universal message dictionaries

        Returns:
            List of input items for OpenAI Responses API
        """
        input_list: list[ResponseInputParam] = []

        for message_index, msg in enumerate(messages):
            message_start = len(input_list)
            content_items: list = []
            last_phase: str | None = None

            for item in msg["content_items"]:
                # anything that is not message content becomes an input item of its own, so the
                # text collected so far is flushed first to keep the order the model produced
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
                    content_items.append(self._convert_audio(msg["role"], item["data"], item["mime_type"]))
                elif item["type"] == "thinking.done":
                    # rebuild the reasoning item from the recorded wire fields: the thinking
                    # text goes back through the channel that carried it (histories recorded
                    # by the pre-channel client carry encrypted_content and stream summaries)
                    fidelity = item.get("fidelity") or {}
                    reasoning = {"type": "reasoning", "summary": []}
                    summary_channel = fidelity.get("channel") == "summary" or (
                        "channel" not in fidelity and fidelity.get("encrypted_content") is not None
                    )
                    if summary_channel:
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

                    # a plain string is the form the Responses API documents for a text result and the
                    # one every endpoint that fronts this model accepts; the content-part list is
                    # reserved for results carrying images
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
        Transform one OpenAI Responses API streaming event into a universal event, identifying items by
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

        elif openai_event_type in ("response.reasoning_summary_text.delta", "response.reasoning_text.delta"):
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
                        "fidelity": {
                            "item_id": getattr(item, "id", None),
                            **({"phase": phase} if phase is not None else {}),
                        },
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
                # the completed item carries the canonical wire fields to send back on the
                # next turn (identical to the response.completed copy, but adjacent to the
                # thinking deltas so the fidelity lands on the item that carried the text);
                # record the channel plus the fields the server demands back. This event is the
                # only source of encrypted_content, because the streaming-events reference says
                # of response.output_item.added: "For reasoning items, encrypted_content may be
                # incomplete while the item is in progress. Use the reasoning item from the
                # corresponding response.output_item.done event when passing it as input to a
                # subsequent request."
                fidelity = {"item_id": getattr(item, "id", None)}
                if getattr(item, "summary", None):
                    fidelity["channel"] = "summary"
                elif getattr(item, "content", None):
                    fidelity["channel"] = "content"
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
                input_tokens = model_output.response.usage.input_tokens
                output_tokens = model_output.response.usage.output_tokens

                input_details = model_output.response.usage.input_tokens_details
                cached_tokens = input_details.cached_tokens
                reasoning_tokens = model_output.response.usage.output_tokens_details.reasoning_tokens

                # the details split the input by cache and the output by reasoning; the Responses
                # reference lists no audio count (read 2026-12-11), so an audio_tokens a server reports
                # is the one modality read, the rest of the input being text
                usage_metadata = {
                    "cached_tokens": text_counts(cached_tokens),
                    "prompt_tokens": split_modality_counts(
                        input_tokens - cached_tokens, audio=getattr(input_details, "audio_tokens", None)
                    ),
                    "thoughts_tokens": text_counts(reasoning_tokens),
                    "response_tokens": text_counts(output_tokens - reasoning_tokens),
                }

        elif openai_event_type in [
            "response.created",
            "response.in_progress",
            "response.output_text.done",
            "response.refusal.done",
            "response.function_call_arguments.done",
            "response.reasoning_summary_part.added",
            "response.reasoning_summary_part.done",
            "response.reasoning_summary_text.done",
            "response.reasoning_text.done",
            "response.content_part.added",
            "response.content_part.done",
            "keepalive",  # gateway heartbeat on long generations; carries no content
        ]:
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
        """Stream generate using OpenAI Responses API with unified conversion methods."""
        # Use unified config conversion
        openai_config = self.transform_uni_config_to_model_config(config)

        # Use unified message conversion
        input_list = self.transform_uni_message_to_model_input(messages)

        # Stream generate
        stream = await self._client.responses.create(**openai_config, input=input_list, stream=True)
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
