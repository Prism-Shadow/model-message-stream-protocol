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

from enum import StrEnum
from typing import Any, Literal, NotRequired, TypedDict


class ThinkingLevel(StrEnum):
    """Thinking level for model reasoning."""

    NONE = "none"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    XHIGH = "xhigh"
    MAX = "max"


class PromptCaching(StrEnum):
    """Prompt cache configuration for Claude models."""

    ENABLE = "enable"
    DISABLE = "disable"
    ENHANCE = "enhance"


# Tool choice can be a literal string or a list of tool names
ToolChoice = Literal["auto", "required", "none"] | list[str]
Role = Literal["user", "assistant"]
# A stream is any number of "delta" events closed by exactly one "stop" event, which carries the
# usage and the finish reason; a caller can tell a running stream from a finished one by it.
EventType = Literal["delta", "stop"]
FinishReason = Literal["stop", "length", "tool_call", "unknown"]
AspectRatio = Literal["1:1", "2:3", "3:2", "3:4", "4:3", "9:16", "16:9", "21:9"]
ImageResolution = Literal["1K", "2K"]
VideoResolution = Literal["360p", "720p", "1080p", "4K"]

# Arbitrary JSON-style payload of wire-fidelity data recorded by a client, such as
# thinking signatures, phase labels, or the upstream reasoning field name. Opaque to
# consumers: pass it back unchanged so a replay reproduces the original wire message.
Fidelity = dict[str, Any]


# Complete items. A message holds only these, and a stream closes every item it streams with one.


class TextDoneItem(TypedDict):
    type: Literal["text.done"]
    text: str
    fidelity: NotRequired[Fidelity]


class ImageUrlDoneItem(TypedDict):
    type: Literal["image_url.done"]
    image_url: str


class InlineDataDoneItem(TypedDict):
    type: Literal["inline_data.done"]
    data: bytes
    mime_type: str
    fidelity: NotRequired[Fidelity]


class ThinkingDoneItem(TypedDict):
    type: Literal["thinking.done"]
    thinking: str
    fidelity: NotRequired[Fidelity]


class InlineThinkingDoneItem(TypedDict):
    type: Literal["inline_thinking.done"]
    data: bytes
    mime_type: str
    fidelity: NotRequired[Fidelity]


class ToolCallDoneItem(TypedDict):
    type: Literal["tool_call.done"]
    name: str
    # the JSON text of the arguments, an object, as the model wrote it: a parse turns each number into
    # one of the language's own, so nothing between the model and the caller parses it
    arguments: str
    tool_call_id: str
    fidelity: NotRequired[Fidelity]


class ToolResultDoneItem(TypedDict):
    type: Literal["tool_result.done"]
    text: str
    images: NotRequired[list[str]]
    tool_call_id: str


class EmbeddingDoneItem(TypedDict):
    type: Literal["embedding.done"]
    embedding: list[float]


class WebData(TypedDict):
    """One web page a web tool returned."""

    title: str
    # the page's text: its Markdown body for a fetch, its summary for a search result
    content: str
    url: str


class WebtoolDoneItem(TypedDict):
    type: Literal["webtool.done"]
    # a search's results in rank order, or the one page a fetch read
    webdata: list[WebData]


ContentItem = (
    TextDoneItem
    | ImageUrlDoneItem
    | InlineDataDoneItem
    | ThinkingDoneItem
    | InlineThinkingDoneItem
    | ToolCallDoneItem
    | ToolResultDoneItem
    | EmbeddingDoneItem
    | WebtoolDoneItem
)


# Streamed fragments. One or more deltas of a kind are followed by the done item of that kind;
# at most one delta of an item carries fidelity, and it equals the done item's fidelity.


class TextDeltaItem(TypedDict):
    type: Literal["text.delta"]
    text: str
    fidelity: NotRequired[Fidelity]


class InlineDataDeltaItem(TypedDict):
    type: Literal["inline_data.delta"]
    data: bytes
    mime_type: str
    fidelity: NotRequired[Fidelity]


class ThinkingDeltaItem(TypedDict):
    type: Literal["thinking.delta"]
    thinking: str
    fidelity: NotRequired[Fidelity]


class InlineThinkingDeltaItem(TypedDict):
    type: Literal["inline_thinking.delta"]
    data: bytes
    mime_type: str
    fidelity: NotRequired[Fidelity]


class ToolCallDeltaItem(TypedDict):
    type: Literal["tool_call.delta"]
    # non-empty on the first delta of a call only
    name: str
    # a fragment of the raw arguments JSON string
    arguments: str
    # non-empty on the first delta of a call only
    tool_call_id: str
    fidelity: NotRequired[Fidelity]


class EmbeddingDeltaItem(TypedDict):
    type: Literal["embedding.delta"]
    embedding: list[float]


class WebtoolDeltaItem(TypedDict):
    type: Literal["webtool.delta"]
    webdata: list[WebData]


DeltaContentItem = (
    TextDeltaItem
    | InlineDataDeltaItem
    | ThinkingDeltaItem
    | InlineThinkingDeltaItem
    | ToolCallDeltaItem
    | EmbeddingDeltaItem
    | WebtoolDeltaItem
)

EventContentItem = DeltaContentItem | ContentItem


UsageModality = Literal["text", "image", "video", "audio", "tool"]
"""A modality a usage count is split by. ``tool`` counts billed calls or requests, never tokens."""


class ModalityCounts(TypedDict):
    """One usage bucket split by modality.

    All five keys are always present; 0 where nothing of that modality was counted. text, image,
    video and audio are tokens; tool is a number of billed calls or requests and is non-zero only in
    ``response_tokens``.
    """

    text: int
    image: int
    video: int
    audio: int
    tool: int


class UsageMetadata(TypedDict):
    """Usage metadata for model response.

    A bucket is None only when the endpoint reports nothing for it and it holds no billed quantity.
    """

    cached_tokens: ModalityCounts | None  # input served from cache
    prompt_tokens: ModalityCounts | None  # input not served from cache
    thoughts_tokens: ModalityCounts | None  # thinking (normally text only)
    response_tokens: ModalityCounts | None  # the answer, every modality, plus billed tool calls


def empty_modality_counts() -> ModalityCounts:
    """A bucket with every modality at 0."""
    return {"text": 0, "image": 0, "video": 0, "audio": 0, "tool": 0}


def text_counts(n: int) -> ModalityCounts:
    """A bucket holding ``n`` text tokens and nothing else: a vendor total with no modality breakdown."""
    return {"text": n, "image": 0, "video": 0, "audio": 0, "tool": 0}


def sum_modality_counts(c: ModalityCounts | None) -> int:
    """The tokens of a bucket: text + image + video + audio. ``tool`` (calls, not tokens) is excluded; None is 0."""
    if not c:
        return 0
    return c["text"] + c["image"] + c["video"] + c["audio"]


def add_modality_counts(a: ModalityCounts | None, b: ModalityCounts | None) -> ModalityCounts:
    """Adds two buckets key by key; a None bucket counts as all zeros."""
    x = a or empty_modality_counts()
    y = b or empty_modality_counts()
    return {
        "text": x["text"] + y["text"],
        "image": x["image"] + y["image"],
        "video": x["video"] + y["video"],
        "audio": x["audio"] + y["audio"],
        "tool": x["tool"] + y["tool"],
    }


class UniMessage(TypedDict):
    """Universal message format for LLM communication."""

    role: Role
    content_items: list[ContentItem]
    usage_metadata: NotRequired[UsageMetadata | None]
    finish_reason: NotRequired[FinishReason | None]
    created_at: NotRequired[int]


class UniEvent(TypedDict):
    """Universal event format for streaming responses.

    A "delta" event carries exactly one delta or done item and no usage or finish reason; the one
    "stop" event that ends every successful stream carries no items and both.
    """

    role: Role
    event_type: EventType
    content_items: list[EventContentItem]
    usage_metadata: UsageMetadata | None
    finish_reason: FinishReason | None
    created_at: NotRequired[int]


class ToolSchema(TypedDict):
    """Available tool schema."""

    name: str
    description: str
    parameters: NotRequired[dict[str, Any]]


class ImageConfig(TypedDict):
    """Image generation configuration for models that support image output."""

    aspect_ratio: NotRequired[AspectRatio]
    resolution: NotRequired[ImageResolution]


class VideoConfig(TypedDict):
    """Video generation configuration for models that support video output."""

    aspect_ratio: NotRequired[AspectRatio]
    resolution: NotRequired[VideoResolution]
    # whole seconds
    duration: NotRequired[int]


class SpeakerConfig(TypedDict):
    """Speaker and voice assignment for TTS."""

    voice: str
    speaker: NotRequired[str]


class EmbeddingConfig(TypedDict):
    """Embedding generation configuration."""

    dimensions: NotRequired[int]


class WebtoolConfig(TypedDict):
    """Web search configuration."""

    # how many results a search returns; a fetch reads one page whatever it is
    count: NotRequired[int]


class UniConfig(TypedDict):
    """Universal configuration format for LLM requests."""

    max_tokens: NotRequired[int]
    temperature: NotRequired[float]
    tools: NotRequired[list[ToolSchema]]
    thinking_summary: NotRequired[bool]
    thinking_level: NotRequired[ThinkingLevel]
    tool_choice: NotRequired[ToolChoice]
    system_prompt: NotRequired[str]
    prompt_caching: NotRequired[PromptCaching]
    # the conversation a request belongs to, recommended on every request since one stable id per
    # conversation raises the prompt cache hit rate: openai-official, openai-responses, openai-chat
    # (with its vLLM adapter), moonshot-official and minimax-official send it as prompt_cache_key,
    # beyond 64 characters as its SHA-256 hex digest; every other client ignores it, and so does
    # every client for an empty string
    session_id: NotRequired[str]
    # fast processing at premium pricing: openai-official, openai-responses, openai-chat (with its
    # vLLM adapter), google-official and minimax-official send service_tier="priority";
    # anthropic-official and ant-messages send speed="fast"; google-genai, deepseek-official,
    # moonshot-official, zai-official, openai-embedding, openai-image, openai-speech,
    # openai-transcription, deepseek-webtool, deepseek-speech, deepseek-transcription,
    # dashscope-video and jina-webtool raise UnsupportedParameterError, and so does a sending
    # client for a model without a fast tier
    fast_mode: NotRequired[bool]
    image_config: NotRequired[ImageConfig]
    video_config: NotRequired[VideoConfig]
    tts_config: NotRequired[list[SpeakerConfig]]
    embedding_config: NotRequired[EmbeddingConfig]
    webtool_config: NotRequired[WebtoolConfig]
    trace_id: NotRequired[str]
