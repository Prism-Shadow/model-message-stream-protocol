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

from typing import Literal, NotRequired, TypedDict

from .client_thinking import stated_thinking_info
from .thinking_levels import ThinkingInfo
from .types import ModalityCounts, ThinkingLevel, UsageMetadata, UsageModality


# "Embed" is an embedding vector, and "Web" the pages a web tool answers with (`webtool.done`)
Modality = Literal["Text", "Image", "Video", "Audio", "Embed", "Web"]
Currency = Literal["USD", "CNY"]
PriceSet = Literal["prompt_tokens", "response_tokens", "cached_tokens"]


class ModalityPrices(TypedDict, total=False):
    """The prices of one price set, by modality, keyed like ``ModalityCounts``.

    ``text``, ``image``, ``video`` and ``audio`` are in currency per million tokens, ``tool`` in
    currency per billed call. A key a row does not list is absent; an explicit 0 means free.
    """

    text: float
    image: float
    video: float
    audio: float
    tool: float


class ModelPricing(TypedDict):
    """A row's prices in three sets, keyed like ``usage_metadata``'s buckets.

    ``prompt_tokens`` prices input not served from cache, ``response_tokens`` the output (both the
    ``thoughts_tokens`` and the ``response_tokens`` counts) and the optional ``cached_tokens``
    input served from cache. Each set prices by modality; ``price_of`` resolves a modality a set
    does not list, and ``compute_cost`` prices a turn's usage. Values are in the currency
    requested from ``list_supported_models``.
    """

    currency: Currency
    prompt_tokens: ModalityPrices
    response_tokens: ModalityPrices
    cached_tokens: NotRequired[ModalityPrices]


_TOKEN_MODALITIES: tuple[UsageModality, ...] = ("text", "image", "video", "audio")


def price_of(pricing: ModelPricing, price_set: PriceSet, modality: UsageModality) -> float | None:
    """The price of one modality in one set, ``None`` where the row prices it nowhere.

    A token modality the prompt or response set does not list costs that set's ``text`` price. A
    cache hit costs the cached set's own price for the modality, else the cached ``text`` price,
    else what the prompt set charges for the modality. ``tool`` is per call, never per token, so
    it falls back to nothing: a row bills calls only where its response set lists ``tool``.
    """
    if modality == "tool":
        return pricing.get(price_set, {}).get("tool")
    if price_set == "cached_tokens":
        cached = pricing.get("cached_tokens") or {}
        if modality in cached:
            return cached[modality]
        if "text" in cached:
            return cached["text"]
        return price_of(pricing, "prompt_tokens", modality)
    prices = pricing[price_set]
    return prices.get(modality, prices.get("text"))


def compute_cost(usage: UsageMetadata, pricing: ModelPricing) -> float:
    """The cost of one turn in ``pricing["currency"]``.

    Every token count times its price over a million, thinking and the answer both at the
    response prices, plus each billed tool call at the response set's per-call ``tool`` price. A
    null bucket counts as zero, and so does an unpriced modality.
    """

    def count(bucket: ModalityCounts | None, modality: UsageModality) -> int:
        return bucket.get(modality, 0) if bucket else 0

    def price(price_set: PriceSet, modality: UsageModality) -> float:
        value = price_of(pricing, price_set, modality)
        return 0.0 if value is None else value

    cached, prompt = usage.get("cached_tokens"), usage.get("prompt_tokens")
    thoughts, response = usage.get("thoughts_tokens"), usage.get("response_tokens")
    tokens = 0.0
    for m in _TOKEN_MODALITIES:
        tokens += (
            count(cached, m) * price("cached_tokens", m)
            + count(prompt, m) * price("prompt_tokens", m)
            + (count(thoughts, m) + count(response, m)) * price("response_tokens", m)
        )
    return tokens / 1e6 + count(response, "tool") * price("response_tokens", "tool")


class SupportedModel(TypedDict):
    """One supported model entry.

    (model, base_url, client) maps directly onto the AutoLLMClient constructor:
    ``AutoLLMClient(model=entry["model"], base_url=entry["base_url"], client_type=entry["client"])``.
    Modalities describe what is usable through that client; ``context_window`` is omitted where
    the platform publishes no authoritative value. Every entry has ``pricing``, which prices every
    modality the row inputs and outputs, directly or through ``text``: a free endpoint stores 0, a
    model billed per image stores that price × 1,000 per million ``image`` response tokens (its
    client counts 1,000 an image), and one billed per request stores the request's price as the
    response set's per-call ``tool`` price. That per-call price is a web tool's alone: a chat or
    image row stores none for the search its vendor bills on top (Google's grounding, Anthropic's
    and Perplexity's web search), though its client still counts those calls in
    ``response_tokens.tool``.

    ``pricing`` is the standing price the row's platform publishes, which is not always the
    model vendor's list price. A vendor's own endpoint stores its list price. A gateway stores
    the rate it bills, which can be lower: the TokenDance rows store the catalog's ``items``
    rate, below the ``reference`` price it shows beside some models. A subscription gateway
    stores what a request draws from the plan's allowance, and a self-hosted server zero. A price
    tiered by prompt length stores its first tier, and a price by time of day its off-peak rate.
    A running promotion is not recorded: applying one is the consumer's job.

    ``thinking`` is what ``thinking_info`` gives for the row's model and client (MMSP-RFC-0014), omitted where
    no level is listed: the levels, ``none`` only where it turns thinking off, the default level (the one the
    vendor documents, else the median), and the level each other level runs as.
    """

    model: str
    base_url: str
    client: str
    input_modalities: list[Modality]
    output_modalities: list[Modality]
    context_window: NotRequired[int]
    pricing: ModelPricing
    thinking: NotRequired[ThinkingInfo]


class _RegistryEntry(TypedDict):
    """
    A registry row as written: an entry sets ``thinking_levels`` itself only for a model that never reasons, a
    gateway that treats the levels otherwise, or an openai-chat endpoint, with a comment saying why, and only
    to a subset of what its client derives. An openai-chat entry lists levels only where its endpoint is
    verified to take ``reasoning_effort``, and sets ``default_thinking_level`` to the one the endpoint
    documents, else leaves it to the median.
    """

    model: str
    base_url: str
    client: str
    input_modalities: list[Modality]
    output_modalities: list[Modality]
    context_window: NotRequired[int]
    pricing: ModelPricing
    thinking_levels: NotRequired[list[ThinkingLevel]]
    default_thinking_level: NotRequired[ThinkingLevel]


_GOOGLE = "https://generativelanguage.googleapis.com"
_ANTHROPIC = "https://api.anthropic.com"
_OPENAI = "https://api.openai.com/v1"
_ZAI = "https://api.z.ai/api/paas/v4/"
_MOONSHOT = "https://api.moonshot.cn/v1"
_DEEPSEEK = "https://api.deepseek.com"
_OPENROUTER = "https://openrouter.ai/api/v1"
_SILICONFLOW = "https://api.siliconflow.cn/v1"
_MINIMAX = "https://api.minimax.io/v1"
_VERTEX = "https://aiplatform.googleapis.com"
_BEDROCK = "bedrock://us-east-1"
_TOKENDANCE = "https://tokendance.space/gateway/v1"
_TOKENDANCE_ANTHROPIC = "https://tokendance.space/gateway"
_TOKENDANCE_DEEPSEEK = "https://tokendance.space/gateway/deepseek"
_TOKENDANCE_HAPPYWAN = "https://tokendance.space/gateway/alibaba/happywan/v1"
_TOKENDANCE_WAN3 = "https://tokendance.space/gateway/alibaba/wan3/v1"
_TOKENDANCE_HAPPYHORSE = "https://tokendance.space/gateway/alibaba/happyhorse/v1"
_OPENCODE_GO = "https://opencode.ai/inference/go/openai/v1"
_OPENCODE_GO_ANTHROPIC = "https://opencode.ai/inference/go/anthropic"
_OPENCODE_GO_GOOGLE = "https://opencode.ai/inference/go/google"
_FIREWORKS = "https://api.fireworks.ai/inference/v1"
_DASHSCOPE = "https://dashscope.aliyuncs.com/compatible-mode/v1"
_QWEN_TOKEN_PLAN = "https://token-plan.cn-beijing.maas.aliyuncs.com/compatible-mode/v1"
_ATLASCLOUD = "https://api.atlascloud.ai/v1"
_PENGUIN_GO = "https://go.penguin.ooo/api/v1"
_MODELSCOPE = "https://api-inference.modelscope.cn/v1"
_VLLM_LOCAL = "http://127.0.0.1:8000/v1"
_JINA_SEARCH = "https://s.jina.ai"
_JINA_READER = "https://r.jina.ai"

# Display convention shared with the MMSP apps: prices are stored in USD (CNY prices
# pre-converted at 7 CNY/USD), so requesting CNY shows the platform's numbers.
_CNY_PER_USD = 7.0


class _MediaPrices(TypedDict, total=False):
    """A media modality's prices in the three sets, as a row helper takes them."""

    prompt: float
    response: float
    cached: float


def _usd(
    prompt: float | None,
    output: float | None,
    *,
    cached: float | None = None,
    image: _MediaPrices | None = None,
    video: _MediaPrices | None = None,
    audio: _MediaPrices | None = None,
    tool: float | None = None,
) -> ModelPricing:
    # a row states only the prices the platform lists: the text input and output prices (None where
    # the platform lists none, as on a model that only outputs an image), and each media price and
    # cache-hit price that differs; price_of resolves the rest through text and the prompt set
    media = {"image": image, "video": video, "audio": audio}

    def price_set(text: float | None, key: str, per_call: float | None = None) -> ModalityPrices:
        prices: ModalityPrices = {}
        if text is not None:
            prices["text"] = text
        for name, values in media.items():
            if values is not None and key in values:
                prices[name] = values[key]
        if per_call is not None:
            prices["tool"] = per_call
        return prices

    pricing: ModelPricing = {
        "currency": "USD",
        "prompt_tokens": price_set(prompt, "prompt"),
        "response_tokens": price_set(output, "response", tool),
    }
    cached_prices = price_set(cached, "cached")
    if cached_prices:
        pricing["cached_tokens"] = cached_prices
    return pricing


# A per-million price keeps 6 decimals through the 7 CNY/USD conversion and a per-call price 9,
# the same relative precision for a price a thousand to a million times smaller.
_PRICE_DIGITS = 6
_TOOL_DIGITS = 9


def _to_usd(value: float | None, digits: int = _PRICE_DIGITS) -> float | None:
    return None if value is None else round(value / _CNY_PER_USD, digits)


def _cny(
    prompt: float | None,
    output: float | None,
    *,
    cached: float | None = None,
    image: _MediaPrices | None = None,
    video: _MediaPrices | None = None,
    audio: _MediaPrices | None = None,
    tool: float | None = None,
) -> ModelPricing:
    """Declare a CNY-denominated price; storage stays USD (converted at 7 CNY/USD)."""

    def media(values: _MediaPrices | None) -> _MediaPrices | None:
        if values is None:
            return None
        return {key: _to_usd(value) for key, value in values.items()}  # type: ignore[misc]

    return _usd(
        _to_usd(prompt),
        _to_usd(output),
        cached=_to_usd(cached),
        image=media(image),
        video=media(video),
        audio=media(audio),
        tool=_to_usd(tool, _TOOL_DIGITS),
    )


# Prices in USD per million tokens (CNY prices pre-converted at 7 CNY/USD). Each platform's
# section opens with one header, `--- <platform> (<rows>; <key>; <sources>, read <date>)`, then
# its notes. Gateway rows list only the input modalities their client can send: the
# OpenAI-protocol clients carry text and images, not video, and audio only to a transcription.
_SUPPORTED_MODELS: list[_RegistryEntry] = [
    # --- Official vendor endpoints (each vendor's own key variable; list prices from each
    # vendor's pricing page, the rows added 2026-10-24 naming their page and read date)
    {
        # aistudio.google.com/docs/models/gemini-helium#pricing (read 2026-12-22)
        "model": "gemini-helium",
        "base_url": _GOOGLE,
        "client": "google-official",
        "input_modalities": ["Text", "Image", "Video", "Audio"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(1.5, 7.5, cached=0.075),
    },
    {
        # aistudio.google.com/docs/pricing and aistudio.google.com/docs/models/gemini-4-neon
        # (read 2026-11-19); grounding with Google Search or Maps is deliberately not priced
        "model": "gemini-4-neon",
        "base_url": _GOOGLE,
        "client": "google-official",
        "input_modalities": ["Text", "Image", "Video", "Audio"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(3.0, 15.0, cached=0.15),
    },
    {
        # aistudio.google.com/docs/pricing (read 2026-11-16)
        "model": "gemini-4-hydrogen",
        "base_url": _GOOGLE,
        "client": "google-official",
        "input_modalities": ["Text", "Image", "Video", "Audio"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(1.5, 7.5, cached=0.075),
    },
    {
        "model": "gemini-4-argon",
        "base_url": _GOOGLE,
        "client": "google-official",
        "input_modalities": ["Text", "Image", "Video", "Audio"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(4.0, 20.0, cached=0.2),
    },
    {
        # aistudio.google.com/docs/pricing (read 2026-11-10); the introductory price runs through
        # 2026-11-30: $2 input, $10 output, $0.10 cache read
        "model": "gemini-4-carbon",
        "base_url": _GOOGLE,
        "client": "google-official",
        "input_modalities": ["Text", "Image", "Video", "Audio"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(4.0, 20.0, cached=0.2),
    },
    {
        "model": "gemini-3.8-flash",
        "base_url": _GOOGLE,
        "client": "google-official",
        "input_modalities": ["Text", "Image", "Video", "Audio"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        # Google runs a launch discount through 2026-12-31 on this row and on gemini-3.6-flash
        # below; the list price is stored regardless, because applying a running
        # promotion belongs to the consumer, not to the registry.
        "pricing": _usd(1.5, 7.5, cached=0.15),
    },
    {
        "model": "gemini-3.6-flash",
        "base_url": _GOOGLE,
        "client": "google-official",
        "input_modalities": ["Text", "Image", "Video", "Audio"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(1.5, 7.5, cached=0.15),
    },
    {
        "model": "gemini-3.5-flash-lite",
        "base_url": _GOOGLE,
        "client": "google-official",
        "input_modalities": ["Text", "Image", "Video", "Audio"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.3, 2.5, cached=0.03),
    },
    {
        # ai.google.dev/gemini-api/docs/pricing (read 2026-10-24), the tier for prompts up to 200K
        # tokens; above, $4 input, $18 output, $0.40 cache read
        "model": "gemini-3.1-pro-preview",
        "base_url": _GOOGLE,
        "client": "google-official",
        "input_modalities": ["Text", "Image", "Video", "Audio"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(2.0, 12.0, cached=0.2),
    },
    {
        # ai.google.dev/gemini-api/docs/pricing (read 2026-10-24); audio input costs $0.50 and its
        # cache read $0.05
        "model": "gemini-3.1-flash-lite",
        "base_url": _GOOGLE,
        "client": "google-official",
        "input_modalities": ["Text", "Image", "Video", "Audio"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.25, 1.5, cached=0.025, audio={"prompt": 0.5, "cached": 0.05}),
    },
    {
        # ai.google.dev/gemini-api/docs/pricing (read 2026-10-24); audio input costs $1 and its cache
        # read $0.10
        "model": "gemini-3-flash-preview",
        "base_url": _GOOGLE,
        "client": "google-official",
        "input_modalities": ["Text", "Image", "Video", "Audio"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.5, 3.0, cached=0.05, audio={"prompt": 1.0, "cached": 0.1}),
    },
    {
        # aistudio.google.com/docs/pricing and aistudio.google.com/docs/models/gemini-nano-banana-3
        # (read 2026-12-09): $1.50 input, $7.50 text output and thinking, $30.00 image output
        "model": "gemini-nano-banana-3",
        "base_url": _GOOGLE,
        "client": "google-official",
        "input_modalities": ["Text", "Image", "Video"],
        "output_modalities": ["Image"],
        "context_window": 131072,
        "pricing": _usd(1.5, 7.5, image={"response": 30.0}),
    },
    {
        # aistudio.google.com/docs/pricing and aistudio.google.com/docs/models/gemini-nano-banana-2.1
        # (read 2026-11-28): $1.50 input, $7.50 text output and thinking, $30.00 image output
        "model": "gemini-nano-banana-2.1",
        "base_url": _GOOGLE,
        "client": "google-official",
        "input_modalities": ["Text", "Image", "Video"],
        "output_modalities": ["Image"],
        "context_window": 131072,
        "pricing": _usd(1.5, 7.5, image={"response": 30.0}),
    },
    {
        # aistudio.google.com/docs/pricing (read 2026-11-28): $0.25 input, $1.50 text output and thinking,
        # $30.00 image output
        "model": "gemini-3.1-flash-lite-image",
        "base_url": _GOOGLE,
        "client": "google-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Image"],
        "pricing": _usd(0.25, 1.5, image={"response": 30.0}),
    },
    {
        # aistudio.google.com/docs/pricing (read 2026-11-28): $0.50 input, $3 text output and thinking, $60
        # image output
        "model": "gemini-3.1-flash-image",
        "base_url": _GOOGLE,
        "client": "google-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Image"],
        "pricing": _usd(0.5, 3.0, image={"response": 60.0}),
    },
    {
        # aistudio.google.com/docs/pricing (read 2026-11-28): $1.00 text input, $18.00 audio output (25
        # tokens a second); through 2026-12-31 Google bills $0.50 and $9.00
        "model": "gemini-3.8-flash-tts",
        "base_url": _GOOGLE,
        "client": "google-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Audio"],
        "pricing": _usd(1.0, None, audio={"response": 18.0}),
    },
    {
        # aistudio.google.com/docs/pricing (read 2026-11-28): $1.00 text input, $12.00 audio output (25
        # tokens a second); through 2026-12-31 Google bills $0.50 and $6.00
        "model": "gemini-3.8-flash-lite-tts",
        "base_url": _GOOGLE,
        "client": "google-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Audio"],
        "pricing": _usd(1.0, None, audio={"response": 12.0}),
    },
    {
        # aistudio.google.com/docs/pricing (read 2026-11-28): $1.50 input, $9 text output and thinking, $12
        # video output (5,792 tokens a second at the default 720p, ~$0.70 for the default 10 s); context
        # window = input token limit (model page, read 2026-11-06)
        "model": "gemini-omni-1.2-flash",
        "base_url": _GOOGLE,
        "client": "google-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Video"],
        "context_window": 131072,
        "pricing": _usd(1.5, 9.0, video={"response": 12.0}),
    },
    {
        # aistudio.google.com/docs/pricing (read 2026-11-28): $0.20 per 1M text input tokens
        "model": "gemini-embedding-2",
        "base_url": _GOOGLE,
        "client": "google-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Embed"],
        "pricing": _usd(0.2, 0.0),
    },
    {
        # cache reads are 2.5% of the input price; web search is deliberately not priced
        "model": "claude-fable-5-1",
        "base_url": _ANTHROPIC,
        "client": "anthropic-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(10.0, 50.0, cached=0.25),
    },
    {
        # cache reads are 5% of the input price
        "model": "claude-opus-5-6",
        "base_url": _ANTHROPIC,
        "client": "anthropic-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(4.0, 20.0, cached=0.2),
    },
    {
        "model": "claude-sonnet-5-6",
        "base_url": _ANTHROPIC,
        "client": "anthropic-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(2.0, 10.0, cached=0.1),
    },
    {
        "model": "claude-opus-5-5",
        "base_url": _ANTHROPIC,
        "client": "anthropic-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(4.0, 20.0, cached=0.2),
    },
    {
        "model": "claude-sonnet-5-5",
        "base_url": _ANTHROPIC,
        "client": "anthropic-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(2.0, 10.0, cached=0.1),
    },
    {
        "model": "claude-haiku-5-5",
        "base_url": _ANTHROPIC,
        "client": "anthropic-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        # official list price for prompts up to 100K tokens; every rate is 5x above it
        "pricing": _usd(0.1, 0.5, cached=0.01),
    },
    {
        "model": "claude-fable-5",
        "base_url": _ANTHROPIC,
        "client": "anthropic-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(10.0, 50.0, cached=1.0),
    },
    {
        "model": "claude-opus-5",
        "base_url": _ANTHROPIC,
        "client": "anthropic-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(5.0, 25.0, cached=0.5),
    },
    {
        "model": "claude-sonnet-5",
        "base_url": _ANTHROPIC,
        "client": "anthropic-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(2.0, 10.0, cached=0.2),
    },
    {
        "model": "claude-opus-4-8",
        "base_url": _ANTHROPIC,
        "client": "anthropic-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(5.0, 25.0, cached=0.5),
    },
    {
        # platform.claude.com/docs/en/about-claude/pricing (read 2026-10-24); the 1M window as the
        # penguin-harness catalog and OpenRouter's Anthropic endpoint list it
        "model": "claude-opus-4-7",
        "base_url": _ANTHROPIC,
        "client": "anthropic-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(5.0, 25.0, cached=0.5),
    },
    {
        "model": "claude-sonnet-4-6",
        "base_url": _ANTHROPIC,
        "client": "anthropic-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(3.0, 15.0, cached=0.3),
    },
    {
        # developers.openai.com/api/docs/models/gpt-6.3-astra and /api/docs/pricing (standard tier, read
        # 2026-12-11) per 1M tokens: $0.40 cached input, $8 uncached input, $10 cache writes ($20 with the
        # 12-hour lifetime), $40 output, above 272K input tokens 2x input and cache and 1.5x output. The
        # prompt bucket carries the 30-minute cache-write rate, as for gpt-6.1-sol. Audio input, the only
        # OpenAI model's in the Responses API (/api/docs/guides/audio-understanding), is $8 and $0.40
        # cached, 1,200 tokens a minute; the usage reports no audio count, so the audio bucket prices only
        # what a server splits out.
        "model": "gpt-6.3-astra",
        "base_url": _OPENAI,
        "client": "openai-official",
        "input_modalities": ["Text", "Image", "Audio"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(10.0, 40.0, cached=0.4, audio={"prompt": 8.0, "cached": 0.4}),
    },
    {
        # developers.openai.com/api/docs/models/gpt-6.2-astra (read 2026-11-18) per 1M tokens: $0.40
        # cached input, $8 uncached input, $10 cache writes ($20 with the 12-hour lifetime), $40 output,
        # above 272K input tokens 2x input and cache and 1.5x output. The prompt bucket carries the
        # 30-minute cache-write rate, as for gpt-6.1-sol.
        "model": "gpt-6.2-astra",
        "base_url": _OPENAI,
        "client": "openai-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(10.0, 40.0, cached=0.4),
    },
    {
        # developers.openai.com/api/docs/models/gpt-6.2-sol (read 2026-11-18) per 1M tokens: $0.10
        # cached input, $2 uncached input, $2.50 cache writes ($5 with the 12-hour lifetime), $10 output,
        # above 272K input tokens 2x input and cache and 1.5x output. The prompt bucket carries the
        # 30-minute cache-write rate, as for gpt-6.1-sol.
        "model": "gpt-6.2-sol",
        "base_url": _OPENAI,
        "client": "openai-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(2.5, 10.0, cached=0.1),
    },
    {
        # official list price per 1M tokens: $0.1 cached input, $2 uncached input, $2.5 cache
        # writes, $10 output, above 272K input tokens 2x input and cache and 1.5x output. The
        # prompt bucket carries the cache-write rate, as for gpt-6-astra.
        "model": "gpt-6.1-sol",
        "base_url": _OPENAI,
        "client": "openai-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(2.5, 10.0, cached=0.1),
    },
    {
        # developers.openai.com/api/docs/pricing (read 2026-11-02) per 1M tokens: $0.05 cached input,
        # $1 uncached input, $1.25 cache writes ($2.50 with the 12-hour lifetime), $5 output, above
        # 272K input tokens 2x input and cache and 1.5x output. The prompt bucket carries the
        # 30-minute cache-write rate, as for gpt-6.1-sol.
        "model": "gpt-6.1-terra",
        "base_url": _OPENAI,
        "client": "openai-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(1.25, 5.0, cached=0.05),
    },
    {
        # official list price per 1M tokens: $1 cached input, $10 uncached input, $12.5 cache
        # writes, $50 output, all doubled above 272K input tokens except output, which is 1.5x.
        # The prompt bucket carries the cache-write rate: the usage buckets do not separate
        # cache-written input from plain input.
        "model": "gpt-6-astra",
        "base_url": _OPENAI,
        "client": "openai-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(12.5, 50.0, cached=1.0),
    },
    {
        # Official/OpenRouter base tier, 2026-10-14; prompt includes the cache-write premium.
        "model": "gpt-6-luna",
        "base_url": _OPENAI,
        "client": "openai-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(0.125, 0.5, cached=0.01),
    },
    {
        # official standard-tier list price; the bare gpt-5.6 alias also routes here
        "model": "gpt-5.6-sol",
        "base_url": _OPENAI,
        "client": "openai-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(5.0, 30.0, cached=0.5),
    },
    {
        # the bare alias of gpt-5.6-sol, at that row's list price;
        # developers.openai.com/api/docs/pricing (read 2026-10-24) shows Sol's promotional $4 input,
        # $20 output, $0.40 cache read through at least 2026-11-21
        "model": "gpt-5.6",
        "base_url": _OPENAI,
        "client": "openai-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(5.0, 30.0, cached=0.5),
    },
    {
        "model": "gpt-5.6-terra",
        "base_url": _OPENAI,
        "client": "openai-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(2.0, 12.0, cached=0.2),
    },
    {
        "model": "gpt-5.6-luna",
        "base_url": _OPENAI,
        "client": "openai-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(0.2, 1.2, cached=0.02),
    },
    {
        "model": "gpt-5.5",
        "base_url": _OPENAI,
        "client": "openai-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(5.0, 30.0, cached=0.5),
    },
    {
        # developers.openai.com/api/docs/pricing (read 2026-10-24), the tier under 272K context ($60
        # input, $270 output above); no cache price
        "model": "gpt-5.5-pro",
        "base_url": _OPENAI,
        "client": "openai-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(30.0, 180.0),
    },
    {
        # developers.openai.com/api/docs/pricing (read 2026-10-24), the tier under 272K context ($5
        # input, $22.50 output, $0.50 cache read above)
        "model": "gpt-5.4",
        "base_url": _OPENAI,
        "client": "openai-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(2.5, 15.0, cached=0.25),
    },
    {
        # developers.openai.com/api/docs/pricing (read 2026-10-24), the tier under 272K context ($60
        # input, $270 output above); no cache price
        "model": "gpt-5.4-pro",
        "base_url": _OPENAI,
        "client": "openai-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(30.0, 180.0),
    },
    {
        # developers.openai.com/api/docs/pricing (read 2026-10-24)
        "model": "gpt-5.4-mini",
        "base_url": _OPENAI,
        "client": "openai-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 400000,
        "pricing": _usd(0.75, 4.5, cached=0.075),
    },
    {
        # developers.openai.com/api/docs/pricing (read 2026-10-24)
        "model": "gpt-5.4-nano",
        "base_url": _OPENAI,
        "client": "openai-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 400000,
        "pricing": _usd(0.2, 1.25, cached=0.02),
    },
    {
        # official pay-as-you-go list price, one tier (platform.minimax.io/docs/pricing/overview,
        # read 2026-12-09)
        "model": "MiniMax-M4",
        "base_url": _MINIMAX,
        "client": "minimax-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.8, 3.1, cached=0.05),
    },
    {
        "model": "MiniMax-M3",
        "base_url": _MINIMAX,
        "client": "minimax-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        # official list price for the <=512K-input tier; rates double above it
        "pricing": _usd(0.3, 1.2, cached=0.06),
    },
    {
        # official pay-as-you-go list price, one tier (guides/pricing-paygo, 2026-10-19)
        "model": "MiniMax-M3.1-Flash",
        "base_url": _MINIMAX,
        "client": "minimax-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.15, 0.6, cached=0.015),
    },
    {
        "model": "text-embedding-3-large",
        "base_url": _OPENAI,
        "client": "openai-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Embed"],
        "pricing": _usd(0.13, 0.0),
    },
    {
        # developers.openai.com/api/docs/models/gpt-image-2.6-sunburst (read 2026-11-19): $5 per
        # million text input tokens, $1.25 cached; $8 per million image input tokens, $2 cached; $30
        # per million image output tokens
        "model": "gpt-image-2.6-sunburst",
        "base_url": _OPENAI,
        "client": "openai-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Image"],
        "pricing": _usd(5.0, None, cached=1.25, image={"prompt": 8.0, "cached": 2.0, "response": 30.0}),
    },
    {
        # developers.openai.com/api/docs/models/gpt-image-2.6-flare (read 2026-11-19): $5 per
        # million text input tokens, $1.25 cached; $8 per million image input tokens, $2 cached; $30
        # per million image output tokens
        "model": "gpt-image-2.6-flare",
        "base_url": _OPENAI,
        "client": "openai-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Image"],
        "pricing": _usd(5.0, None, cached=1.25, image={"prompt": 8.0, "cached": 2.0, "response": 30.0}),
    },
    {
        # developers.openai.com/api/docs/models/gpt-image-2.5-sunburst (read 2026-11-19): $5 per
        # million text input tokens, $1.25 cached; $8 per million image input tokens, $2 cached; $30
        # per million image output tokens
        "model": "gpt-image-2.5-sunburst",
        "base_url": _OPENAI,
        "client": "openai-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Image"],
        "pricing": _usd(5.0, None, cached=1.25, image={"prompt": 8.0, "cached": 2.0, "response": 30.0}),
    },
    {
        # developers.openai.com/api/docs/models/gpt-image-2.5-flare (read 2026-11-04): $5 per million
        # text input tokens, $1.25 cached; $8 per million image input tokens, $2 cached; $30 per
        # million image output tokens
        "model": "gpt-image-2.5-flare",
        "base_url": _OPENAI,
        "client": "openai-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Image"],
        "pricing": _usd(5.0, None, cached=1.25, image={"prompt": 8.0, "cached": 2.0, "response": 30.0}),
    },
    {
        # developers.openai.com/api/docs/models/gpt-transcribe (read 2026-11-19): $0.0045 per minute
        # of audio ($0.000075 a second), and openai-transcription counts the audio's seconds (rounded
        # up) as audio prompt tokens, so $75 per million
        "model": "gpt-transcribe",
        "base_url": _OPENAI,
        "client": "openai-official",
        "input_modalities": ["Audio"],
        "output_modalities": ["Text"],
        "pricing": _usd(None, 0.0, audio={"prompt": 75.0}),
    },
    {
        # docs.z.ai/guides/overview/pricing and docs.z.ai/guides/llm/glm-5.4 (read 2026-12-09)
        "model": "glm-5.4",
        "base_url": _ZAI,
        "client": "zai-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(1.4, 4.4, cached=0.26),
    },
    {
        "model": "glm-5.3",
        "base_url": _ZAI,
        "client": "zai-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(1.4, 4.4, cached=0.26),
    },
    {
        "model": "glm-5.3-flash",
        "base_url": _ZAI,
        "client": "zai-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        # official list price (verified 2026-08-26); a launch discount halves all three rates
        # through 2026-09-09 (UTC+8)
        "pricing": _usd(0.15, 0.5, cached=0.03),
    },
    {
        "model": "glm-5.2",
        "base_url": _ZAI,
        "client": "zai-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(1.4, 4.4, cached=0.26),
    },
    {
        "model": "glm-5.1",
        "base_url": _ZAI,
        "client": "zai-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 200000,
        "pricing": _usd(1.4, 4.4, cached=0.26),
    },
    {
        # docs.z.ai/guides/overview/pricing (read 2026-10-24); the 200K window from the
        # penguin-harness catalog
        "model": "glm-5",
        "base_url": _ZAI,
        "client": "zai-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 200000,
        "pricing": _usd(1.0, 3.2, cached=0.2),
    },
    {
        # platform.kimi.com/docs/guide/kimi-k3-2-flash-quickstart (2026-12-22). Access by agreement.
        # Video needs a Moonshot file upload, outside this client's message transform.
        "model": "kimi-k3.2-flash",
        "base_url": _MOONSHOT,
        "client": "moonshot-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _cny(2.0, 8.0, cached=0.04),
    },
    {
        # official list price (2026-10-23); the default 5m cache write costs the input price, so
        # the prompt bucket is exact; only the 1h write of prompt_caching enhance costs 2x
        "model": "kimi-k3.1-pro",
        "base_url": _MOONSHOT,
        "client": "moonshot-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _cny(13.0, 68.0, cached=1.3),
    },
    {
        # image input verified live 2026-10-23; the cache-hit price is the standard model's
        "model": "kimi-k3.1-pro-highspeed",
        "base_url": _MOONSHOT,
        "client": "moonshot-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _cny(26.0, 136.0, cached=1.3),
    },
    {
        "model": "kimi-k3",
        "base_url": _MOONSHOT,
        "client": "moonshot-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _cny(20.0, 100.0, cached=2.0),
    },
    {
        "model": "kimi-k2.6",
        "base_url": _MOONSHOT,
        "client": "moonshot-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _cny(6.5, 27.0, cached=1.1),
    },
    {
        # Moonshot's pricing page (read 2026-10-24) no longer lists K2.5 and closes the K2 series to
        # new users from 2026-10-31; the price and window are the penguin-harness catalog's
        "model": "kimi-k2.5",
        "base_url": _MOONSHOT,
        "client": "moonshot-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _cny(4.0, 21.0, cached=0.7),
    },
    {
        # DeepSeek-V4.1-Flash-1214 since 2026-12-14, at unchanged prices
        # (api-docs.deepseek.com/zh-cn/quick_start/pricing and /zh-cn/updates, read 2026-12-14)
        "model": "deepseek-flash",
        "base_url": _DEEPSEEK,
        "client": "deepseek-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        # official off-peak list price; peak-hour rates (Beijing 9:00-12:00, 14:00-18:00,
        # weekdays) are double
        "pricing": _cny(1.0, 4.0, cached=0.02),
    },
    {
        "model": "deepseek-v4-pro",
        "base_url": _DEEPSEEK,
        "client": "deepseek-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        # official off-peak list price (verified 2026-08-18); peak-hour rates
        # (Beijing 9:00-12:00, 14:00-18:00) are double
        "pricing": _cny(4.5, 13.5, cached=0.15),
    },
    {
        # deepseek-official serves this row and the next through deepseek-webtool. ¥5 per 1,000
        # successful requests (api-docs.deepseek.com/zh-cn/guides/search, read 2026-11-02), a search
        # billed only with results and a fetch only with the page's Markdown; a billed request is one
        # response tool call at ¥0.005
        "model": "deepseek-search",
        "base_url": _DEEPSEEK,
        "client": "deepseek-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Web"],
        "pricing": _cny(0.0, None, tool=0.005),
    },
    {
        "model": "deepseek-fetch",
        "base_url": _DEEPSEEK,
        "client": "deepseek-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Web"],
        "pricing": _cny(0.0, None, tool=0.005),
    },
    {
        # ¥3 per 10,000 billed characters, a Han character counting two (api-docs.deepseek.com/zh-cn/
        # guides/tts, read 2026-11-16); text prompt tokens are the characters billed, so ¥300 per million,
        # and the audio is free.
        # The limited-time 50% discount (¥1.5) is not stored
        "model": "deepseek-tts",
        "base_url": _DEEPSEEK,
        "client": "deepseek-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Audio"],
        "pricing": _cny(300.0, None, audio={"response": 0.0}),
    },
    {
        # ¥0.78 per hour of audio, billed by the second, a fraction rounded up (api-docs.deepseek.com/
        # zh-cn/guides/asr, read 2026-11-16); audio prompt tokens are the seconds, so ¥216.67 per million.
        # The limited-time 50% discount (¥0.39) is not stored
        "model": "deepseek-asr",
        "base_url": _DEEPSEEK,
        "client": "deepseek-official",
        "input_modalities": ["Audio"],
        "output_modalities": ["Text"],
        "pricing": _cny(None, 0.0, audio={"prompt": 216.666667}),
    },
    # --- Jina (2 rows; key JINA_API_KEY; Search on https://s.jina.ai and Reader on https://r.jina.ai,
    # the token price from Jina's models API https://api.jina.ai/v1/models, read 2026-11-02). The API
    # lists $0.05 per million tokens for Jina's models, and the client counts the tokens Jina bills as
    # prompt tokens: a flat 10,000 for a search, the page's tokens for a read. A call costs nothing
    # beyond them.
    {
        "model": "jina-search",
        "base_url": _JINA_SEARCH,
        "client": "jina-webtool",
        "input_modalities": ["Text"],
        "output_modalities": ["Web"],
        "pricing": _usd(0.05, None, tool=0.0),
    },
    {
        "model": "jina-fetch",
        "base_url": _JINA_READER,
        "client": "jina-webtool",
        "input_modalities": ["Text"],
        "output_modalities": ["Web"],
        "pricing": _usd(0.05, None, tool=0.0),
    },
    # --- OpenRouter (key OPENROUTER_API_KEY; USD prices, context windows and modalities
    # from the live models API https://openrouter.ai/api/v1/models and each model's
    # /api/v1/models/{slug}/endpoints list, read 2026-10-24, the rows added 2026-11-16 naming their
    # read date). The API quotes one endpoint per model; where that endpoint runs a promotion (a
    # nonzero `discount` in its /endpoints entry), the row stores the model vendor's own endpoint at
    # its undiscounted rate, or the quoted endpoint's undiscounted rate when the vendor serves none
    # there. A vendor's own promotion that the API quotes as the plain price is not recorded either:
    # the vendor's list price is stored. Rows whose model id names a family with an official client
    # (deepseek/, moonshotai/, z-ai/) use that client; the rest use openai-responses.
    {
        "model": "amazon/nova-premier-v1",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(2.5, 12.5, cached=0.625),
    },
    {
        "model": "amazon/nova-2-lite-v1",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.3, 2.5),
    },
    {
        "model": "anthropic/claude-fable-5.1",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(10.0, 50.0, cached=0.25),
    },
    {
        # The Opus and Sonnet 5.6 standard routes use Anthropic's prices (2026-12-22).
        "model": "anthropic/claude-opus-5.6",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(4.0, 20.0, cached=0.2),
    },
    {
        "model": "anthropic/claude-sonnet-5.6",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(2.0, 10.0, cached=0.1),
    },
    {
        "model": "anthropic/claude-opus-5.5",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(4.0, 20.0, cached=0.2),
    },
    {
        "model": "anthropic/claude-sonnet-5.5",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(2.0, 10.0, cached=0.1),
    },
    {
        # rates for prompts up to 100K tokens; the listing bills every rate 5x from 100,000 prompt
        # tokens
        "model": "anthropic/claude-haiku-5.5",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.1, 0.5, cached=0.01),
    },
    {
        "model": "anthropic/claude-fable-5",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(10.0, 50.0, cached=1.0),
    },
    {
        "model": "anthropic/claude-opus-5",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(5.0, 25.0, cached=0.5),
    },
    {
        "model": "anthropic/claude-opus-4.8",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(5.0, 25.0, cached=0.5),
    },
    {
        "model": "anthropic/claude-opus-4.7",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(5.0, 25.0, cached=0.5),
    },
    {
        "model": "anthropic/claude-opus-4.6",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(5.0, 25.0, cached=0.5),
    },
    {
        "model": "anthropic/claude-sonnet-5",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(2.0, 10.0, cached=0.2),
    },
    {
        "model": "anthropic/claude-haiku-4.5",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 200000,
        "pricing": _usd(1.0, 5.0, cached=0.1),
    },
    {
        "model": "bytedance-seed/seed-2-1-turbo",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.5, 2.5),
    },
    {
        # rates for prompts up to 128K tokens ($1 input, $6 output above); the listing's
        # expiration_date is 2026-11-11
        "model": "bytedance-seed/seed-2.0-code",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.5, 3.0),
    },
    {
        # rates for prompts up to 128K tokens ($0.50 input, $4 output above)
        "model": "bytedance-seed/seed-2.0-lite",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.25, 2.0),
    },
    {
        # rates for prompts up to 128K tokens ($0.20 input, $0.80 output above)
        "model": "bytedance-seed/seed-2.0-mini",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.1, 0.4),
    },
    {
        # $0.02 per image, $0.035 for the high_resolution variant, $0.008 per reference image
        # (/api/v1/images/models/bytedance-seed/seedream-5-5/endpoints, read 2026-11-28); openai-image
        # counts 1,000 image response tokens an image and 1,000 image prompt tokens a reference, so $20
        # and $8 per million. The $0.035 tier is not modelled: such an image computes at $0.02
        "model": "bytedance-seed/seedream-5-5",
        "base_url": _OPENROUTER,
        "client": "openai-image",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Image"],
        "pricing": _usd(0.0, None, image={"prompt": 8.0, "response": 20.0}),
    },
    {
        # $0.018 per image whatever its size, a reference image free
        # (/api/v1/images/models/bytedance-seed/seedream-5-0-flash/endpoints, read 2026-11-28); openai-image
        # counts 1,000 image response tokens an image, so $18 per million
        "model": "bytedance-seed/seedream-5-0-flash",
        "base_url": _OPENROUTER,
        "client": "openai-image",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Image"],
        "pricing": _usd(0.0, None, image={"response": 18.0}),
    },
    {
        "model": "cohere/command-a-plus",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 192000,
        "pricing": _usd(0.3, 1.5, cached=0.15),
    },
    {
        "model": "cohere/command-a",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 256000,
        "pricing": _usd(2.5, 10.0),
        # never reasons: OpenRouter lists no reasoning parameter for it (read 2026-12-13)
        "thinking_levels": [],
    },
    {
        # the quoted Wafer endpoint (wafer/us, mxfp4), no discount; DeepSeek serves none for this id
        # (read 2026-12-15)
        "model": "deepseek/deepseek-v4.1-flash",
        "base_url": _OPENROUTER,
        "client": "deepseek-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.05, 0.48, cached=0.018),
    },
    {
        # DeepSeek's own endpoint (read 2026-12-14); its weekday peak hours (UTC 01:00-04:00,
        # 06:00-10:00) cost double
        "model": "deepseek/deepseek-v4.1-flash-1214",
        "base_url": _OPENROUTER,
        "client": "deepseek-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.15, 0.6, cached=0.003),
    },
    {
        # the quoted Sail Research endpoint (fp4), no discount; DeepSeek moved its own endpoint to
        # the 1214 snapshot and serves none for this id (read 2026-12-14)
        "model": "deepseek/deepseek-v4.1-flash-1017",
        "base_url": _OPENROUTER,
        "client": "deepseek-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.026, 0.26, cached=0.0013),
    },
    {
        # DeepSeek's own endpoint; its weekday peak hours (UTC 01:00-04:00, 06:00-10:00) cost double
        "model": "deepseek/deepseek-v4-pro-0813",
        "base_url": _OPENROUTER,
        "client": "deepseek-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.66, 1.98, cached=0.022),
    },
    {
        # the quoted Relace endpoint (fp4), no discount; DeepSeek serves none for this id
        "model": "deepseek/deepseek-v4-flash-0731",
        "base_url": _OPENROUTER,
        "client": "deepseek-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.0422, 0.1694, cached=0.028),
    },
    {
        # the quoted DeepInfra endpoint runs a 51% discount ($0.2156 input, $0.6468 output); DeepSeek
        # serves none for this id
        "model": "deepseek/deepseek-v4-flash-vision-exp",
        "base_url": _OPENROUTER,
        "client": "deepseek-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.44, 1.32, cached=0.014),
    },
    {
        # the quoted GMICloud endpoint runs a 35% discount ($0.091 input, $0.182 output)
        "model": "deepseek/deepseek-v4-flash",
        "base_url": _OPENROUTER,
        "client": "deepseek-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.14, 0.28, cached=0.028),
    },
    {
        # the quoted StreamLake endpoint runs an 88% discount ($0.2088 input, $0.4176 output)
        "model": "deepseek/deepseek-v4-pro",
        "base_url": _OPENROUTER,
        "client": "deepseek-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(1.74, 3.48, cached=0.145),
    },
    {
        # deepseek-official sends DeepSeek V4's request shape to every id, so this V3.2 row takes the
        # generic Responses client
        "model": "deepseek/deepseek-v3.2",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 163840,
        "pricing": _usd(0.28, 0.42, cached=0.028),
    },
    {
        # text prompt tokens are the input's UTF-8 bytes, $10 per million, and the audio is free; the
        # endpoint runs an 80% launch discount ($2, the API's 0.000002 with discount 0.8, read 2026-11-04)
        "model": "fish-audio/drama-3",
        "base_url": _OPENROUTER,
        "client": "openai-speech",
        "input_modalities": ["Text"],
        "output_modalities": ["Audio"],
        "pricing": _usd(10.0, None, audio={"response": 0.0}),
    },
    {
        # audio prompt tokens are the audio's seconds, rounded up: $0.0001 a second (read 2026-11-04)
        "model": "fish-audio/transcribe-1",
        "base_url": _OPENROUTER,
        "client": "openai-transcription",
        "input_modalities": ["Audio"],
        "output_modalities": ["Text"],
        "pricing": _usd(None, 0.0, audio={"prompt": 100.0}),
    },
    {
        # Standard route (2026-12-22). The Responses client accepts audio but cannot send video.
        "model": "google/gemini-helium",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image", "Audio"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(1.5, 7.5, cached=0.075),
    },
    {
        # the API quotes the Google AI Studio list rate, with no discount (read 2026-11-19)
        "model": "google/gemini-4-neon",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(3.0, 15.0, cached=0.15),
    },
    {
        # Google's introductory 50% off runs on every endpoint through 2026-11-30 (the API quotes $2
        # input, $10 output); the Google AI Studio list rate is stored
        "model": "google/gemini-4-argon",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(4.0, 20.0, cached=0.2),
    },
    {
        # Google's introductory 50% off runs on every endpoint through 2026-11-30 (the API quotes $2
        # input, $10 output); the Google AI Studio list rate is stored
        "model": "google/gemini-4-carbon",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(4.0, 20.0, cached=0.2),
    },
    {
        # the API quotes the Google AI Studio list rate, with no discount (read 2026-11-16)
        "model": "google/gemini-4-hydrogen",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(1.5, 7.5, cached=0.075),
    },
    {
        # Google's launch discount halves every endpoint through 2026-12-31 (the API quotes the Vertex
        # us endpoint at $0.825 input, $4.125 output); the Google AI Studio list rate is stored
        "model": "google/gemini-3.8-flash",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(1.5, 7.5, cached=0.15),
    },
    {
        # the API quotes Google's launch price ($0.75 input, $3.75 output, $0.075 cache read) with no
        # discount flag; ai.google.dev/gemini-api/docs/pricing runs it through 2026-12-31 and lists
        # the stored price from 2027-01-01
        "model": "google/gemini-3.6-flash",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(1.5, 7.5, cached=0.15),
    },
    {
        "model": "google/gemini-3.5-flash-lite",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.3, 2.5, cached=0.03),
    },
    {
        # rates for prompts up to 200K tokens; above, $4 input, $18 output, $0.40 cache read
        "model": "google/gemini-3.1-pro-preview",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(2.0, 12.0, cached=0.2),
    },
    {
        # $1.50 per 1M input tokens and $30.00 per 1M image_output tokens on /api/v1/images
        # (openrouter.ai/api/v1/models/google/gemini-nano-banana-3/endpoints, read 2026-12-09)
        "model": "google/gemini-nano-banana-3",
        "base_url": _OPENROUTER,
        "client": "openai-image",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Image"],
        "pricing": _usd(1.5, 7.5, image={"response": 30.0}),
    },
    {
        # $1.50 per 1M input tokens, $7.50 per 1M text output and thinking (completion) and $30.00 per 1M
        # image_output tokens (openrouter.ai/api/v1/models and
        # /api/v1/images/models/google/gemini-nano-banana-2.1/endpoints, read 2026-11-28)
        "model": "google/gemini-nano-banana-2.1",
        "base_url": _OPENROUTER,
        "client": "openai-image",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Image"],
        "pricing": _usd(1.5, 7.5, image={"response": 30.0}),
    },
    {
        # Google's list price, $1.00 per 1M text input and $18.00 per 1M audio output tokens; the API quotes
        # the $0.50 and $9.00 Google bills through 2026-12-31 (/api/v1/models/google/gemini-3.8-flash-tts/
        # endpoints, read 2026-11-28). The raw-audio /api/v1/audio/speech response reports no usage:
        # openai-speech counts the input's UTF-8 bytes as text prompt tokens and 25 audio response tokens
        # a second
        "model": "google/gemini-3.8-flash-tts",
        "base_url": _OPENROUTER,
        "client": "openai-speech",
        "input_modalities": ["Text"],
        "output_modalities": ["Audio"],
        "pricing": _usd(1.0, None, audio={"response": 18.0}),
    },
    {
        # Google's list price, $1.00 per 1M text input and $12.00 per 1M audio output tokens; the API quotes
        # the $0.50 and $6.00 Google bills through 2026-12-31 (read 2026-11-28), counted as on the row above
        "model": "google/gemini-3.8-flash-lite-tts",
        "base_url": _OPENROUTER,
        "client": "openai-speech",
        "input_modalities": ["Text"],
        "output_modalities": ["Audio"],
        "pricing": _usd(1.0, None, audio={"response": 12.0}),
    },
    {
        "model": "google/gemma-4-31b-it",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.2, 0.4),
    },
    {
        "model": "google/gemma-4-26b-a4b-it:free",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.0, 0.0),
    },
    {
        # Ant Digital's endpoint, the only one, serves it free (read 2026-11-16)
        "model": "inclusionai/ling-3.2-flash:free",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.0, 0.0),
    },
    {
        # the quoted DeepInfra and Novita endpoints run a 75% discount ($0.075 input, $0.225 output);
        # inclusionAI serves none
        "model": "inclusionai/ling-3.1-flash",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.3, 0.9, cached=0.06),
    },
    {
        "model": "inclusionai/ling-3.0-flash-vl",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 131072,
        "pricing": _usd(0.06, 0.18, cached=0.012),
    },
    {
        # AtlasCloud's endpoint, the only one, runs a 60% discount ($0.30 input, $1.20 output)
        "model": "meituan/longcat-2.0",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1048756,
        "pricing": _usd(0.75, 3.0, cached=0.015),
    },
    {
        "model": "meta/muse-wonder",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(4.0, 20.0, cached=0.2),
    },
    {
        "model": "meta/muse-spark-1.3",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(1.25, 4.25, cached=0.15),
    },
    {
        "model": "meta/muse-spark-open",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(1.25, 4.25, cached=0.15),
    },
    {
        "model": "meta/muse-glimmer-30b",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 131072,
        "pricing": _usd(0.3, 1.2, cached=0.04),
    },
    {
        "model": "meta-llama/llama-4-maverick",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 524288,
        "pricing": _usd(0.1875, 0.6525, cached=0.05),
        # never reasons: OpenRouter lists no reasoning parameter for it (read 2026-12-13)
        "thinking_levels": [],
    },
    {
        "model": "meta-llama/llama-4-scout",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1310720,
        "pricing": _usd(0.1, 0.3),
        # never reasons: OpenRouter lists no reasoning parameter for it (read 2026-12-13)
        "thinking_levels": [],
    },
    {
        # MiniMax's endpoint, the only one, with no discount (read 2026-12-09)
        "model": "minimax/minimax-m4",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.8, 3.1, cached=0.05),
    },
    {
        # the paid listing; the minimax-m3.1-flash:free slug has no endpoint left
        "model": "minimax/minimax-m3.1-flash",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.15, 0.6, cached=0.015),
    },
    {
        "model": "minimax/minimax-m3",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.3, 1.2, cached=0.06),
    },
    {
        "model": "minimax/minimax-m2.7",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 204800,
        "pricing": _usd(0.3, 1.2, cached=0.06),
    },
    {
        "model": "minimax/minimax-m2.5",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 204800,
        "pricing": _usd(0.3, 1.2, cached=0.03),
    },
    {
        "model": "mistralai/mistral-large-4-0",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(1.36, 4.18, cached=0.14),
    },
    {
        "model": "mistralai/mistral-medium-3-5",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(1.5, 7.5),
    },
    {
        "model": "mistralai/mistral-small-2603",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.15, 0.6, cached=0.015),
    },
    {
        "model": "mistralai/devstral-2512",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.4, 2.0, cached=0.04),
    },
    {
        "model": "mistralai/codestral-2508",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 256000,
        "pricing": _usd(0.3, 0.9, cached=0.03),
        # never reasons: OpenRouter lists no reasoning parameter for it (read 2026-12-13)
        "thinking_levels": [],
    },
    {
        "model": "mistralai/ministral-14b-2512",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.2, 0.2, cached=0.02),
        # never reasons: OpenRouter lists no reasoning parameter for it (read 2026-12-13)
        "thinking_levels": [],
    },
    {
        # Modal and Moonshot AI quote the same rates (2026-12-30). OpenRouter also takes
        # base64 video, which the Moonshot client does not send.
        "model": "moonshotai/kimi-k3.2-flash",
        "base_url": _OPENROUTER,
        "client": "moonshot-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.3, 1.2, cached=0.006),
    },
    {
        # the slug's `moonshotai/highspeed` endpoint (4/20/0.2) is a provider route, not a model id
        "model": "moonshotai/kimi-k3.1-pro",
        "base_url": _OPENROUTER,
        "client": "moonshot-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(2.0, 10.0, cached=0.2),
    },
    {
        # the quoted Wafer endpoint (mxfp4), no discount; Moonshot AI's own bills $3 input, $15
        # output, $0.30 cache read (read 2026-12-15)
        "model": "moonshotai/kimi-k3",
        "base_url": _OPENROUTER,
        "client": "moonshot-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.192, 15.9, cached=0.182),
    },
    {
        # the quoted Inceptron endpoint (int4), no discount; Moonshot AI's own bills $0.95 input, $4
        # output, $0.19 cache read
        "model": "moonshotai/kimi-k2.7-code",
        "base_url": _OPENROUTER,
        "client": "moonshot-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.6712, 3.35, cached=0.15),
    },
    {
        "model": "moonshotai/kimi-k2.6",
        "base_url": _OPENROUTER,
        "client": "moonshot-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.65, 3.41, cached=0.15),
    },
    {
        # the quoted SiliconFlow endpoint (int4), no discount; Moonshot AI serves none
        "model": "moonshotai/kimi-k2.5",
        "base_url": _OPENROUTER,
        "client": "moonshot-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.5, 2.5, cached=0.15),
    },
    {
        "model": "nvidia/nemotron-3.5-super-vl",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.15, 0.5, cached=0.02),
    },
    {
        "model": "nvidia/nemotron-3.5-super-vl:free",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.0, 0.0),
    },
    {
        "model": "nvidia/nemotron-3.5-lightning",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.07, 0.2, cached=0.04),
    },
    {
        "model": "nvidia/nemotron-3.5-lightning:free",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.0, 0.0),
    },
    {
        "model": "nvidia/nemotron-3-ultra-550b-a55b:free",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.0, 0.0),
    },
    {
        "model": "nvidia/nemotron-3-super-120b-a12b",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.3, 2.4, cached=0.15),
    },
    {
        # default OpenAI endpoint, no discount (openrouter.ai/api/v1/models/openai/gpt-6.3-astra/endpoints,
        # read 2026-12-11): $8 input, $40 output, $0.4 cache read, $10 cache write; the prompt bucket
        # carries the cache-write rate. Audio input is listed (GET /api/v1/models) and passes OpenRouter's
        # request validator as an input_audio part (checked 2026-12-11); it is priced as OpenAI prices it,
        # $8 and $0.40 cached
        "model": "openai/gpt-6.3-astra",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image", "Audio"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(10.0, 40.0, cached=0.4, audio={"prompt": 8.0, "cached": 0.4}),
    },
    {
        # $8 input, $40 output, $0.4 cache read, $10 cache write; the prompt bucket carries the
        # cache-write rate
        "model": "openai/gpt-6.2-astra",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(10.0, 40.0, cached=0.4),
    },
    {
        # $2 input, $10 output, $0.1 cache read, $2.5 cache write; the prompt bucket carries the
        # cache-write rate
        "model": "openai/gpt-6.2-sol",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(2.5, 10.0, cached=0.1),
    },
    {
        # $2 input, $10 output, $0.1 cache read, $2.5 cache write; the prompt bucket carries the
        # cache-write rate
        "model": "openai/gpt-6.1-sol",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(2.5, 10.0, cached=0.1),
    },
    {
        # $1 input, $5 output, $0.05 cache read, $1.25 cache write; the prompt bucket carries the
        # cache-write rate
        "model": "openai/gpt-6.1-terra",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(1.25, 5.0, cached=0.05),
    },
    {
        # default OpenAI endpoint, no discount: $10 input, $50 output, $1 cache read, $12.5 cache
        # write per 1M tokens; the prompt bucket carries the cache-write rate
        "model": "openai/gpt-6-astra",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(12.5, 50.0, cached=1.0),
    },
    {
        # $0.1 input, $0.5 output, $0.01 cache read, $0.125 cache write; the prompt bucket carries the
        # cache-write rate
        "model": "openai/gpt-6-luna",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(0.125, 0.5, cached=0.01),
    },
    {
        # the API quotes OpenAI's promotional $4 input, $20 output, $0.40 cache read with no discount
        # flag (developers.openai.com/api/docs/pricing runs it through at least 2026-11-21); the list
        # price of the official row is stored
        "model": "openai/gpt-5.6-sol",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(5.0, 30.0, cached=0.5),
    },
    {
        "model": "openai/gpt-5.6-terra",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(2.0, 12.0, cached=0.2),
    },
    {
        "model": "openai/gpt-5.6-luna",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(0.2, 1.2, cached=0.02),
    },
    {
        "model": "openai/gpt-5.5",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(5.0, 30.0, cached=0.5),
    },
    {
        # rates for prompts under 272K tokens ($60 input, $270 output above); no cache price
        "model": "openai/gpt-5.5-pro",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(30.0, 180.0),
    },
    {
        # rates for prompts under 272K tokens ($5 input, $22.50 output, $0.50 cache read above)
        "model": "openai/gpt-5.4",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(2.5, 15.0, cached=0.25),
    },
    {
        # rates for prompts under 272K tokens ($60 input, $270 output above); no cache price
        "model": "openai/gpt-5.4-pro",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(30.0, 180.0),
    },
    {
        "model": "openai/gpt-5.4-mini",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 400000,
        "pricing": _usd(0.75, 4.5, cached=0.075),
    },
    {
        "model": "openai/gpt-5.4-nano",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 400000,
        "pricing": _usd(0.2, 1.25, cached=0.02),
    },
    {
        "model": "openai/gpt-5.3-codex",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 400000,
        "pricing": _usd(1.75, 14.0, cached=0.175),
    },
    {
        "model": "openai/gpt-oss-120b",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 131072,
        "pricing": _usd(0.15, 0.6, cached=0.075),
    },
    {
        # $5 per 1M text input tokens, $8 per 1M image input tokens and $30 per 1M image_output tokens
        # on /api/v1/images (openrouter.ai/api/v1/images/models, read 2026-11-19, and the endpoints'
        # input_image price, read 2026-11-28); the answer reports its prompt tokens unsplit, so they
        # count as text
        "model": "openai/gpt-image-2.6-sunburst",
        "base_url": _OPENROUTER,
        "client": "openai-image",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Image"],
        "pricing": _usd(5.0, None, image={"prompt": 8.0, "response": 30.0}),
    },
    {
        "model": "openai/gpt-image-2.6-flare",
        "base_url": _OPENROUTER,
        "client": "openai-image",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Image"],
        "pricing": _usd(5.0, None, image={"prompt": 8.0, "response": 30.0}),
    },
    {
        "model": "openai/gpt-image-2.5-sunburst",
        "base_url": _OPENROUTER,
        "client": "openai-image",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Image"],
        "pricing": _usd(5.0, None, image={"prompt": 8.0, "response": 30.0}),
    },
    {
        "model": "openai/gpt-image-2.5-flare",
        "base_url": _OPENROUTER,
        "client": "openai-image",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Image"],
        "pricing": _usd(5.0, None, image={"prompt": 8.0, "response": 30.0}),
    },
    {
        # audio prompt tokens are the audio's seconds, rounded up: $0.000075 a second ($0.0045 a minute;
        # openrouter.ai/api/v1/audio/models, read 2026-11-19)
        "model": "openai/gpt-transcribe",
        "base_url": _OPENROUTER,
        "client": "openai-transcription",
        "input_modalities": ["Audio"],
        "output_modalities": ["Text"],
        "pricing": _usd(None, 0.0, audio={"prompt": 75.0}),
    },
    {
        # the Free Models Router: each request goes to a free model with the features it needs; window
        # and modalities as the models API lists them
        "model": "openrouter/free",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 200000,
        "pricing": _usd(0.0, 0.0),
    },
    {
        # web search, billed on top per request, is deliberately not priced
        "model": "perplexity/sonar-pro",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 200000,
        "pricing": _usd(3.0, 15.0),
        # never reasons: OpenRouter lists no reasoning parameter for it (read 2026-12-13)
        "thinking_levels": [],
    },
    {
        # web search, billed on top per request, is deliberately not priced
        "model": "perplexity/sonar-reasoning-pro",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 128000,
        "pricing": _usd(2.0, 8.0),
    },
    {
        # web search, billed on top per request, is deliberately not priced
        "model": "perplexity/sonar",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 127072,
        "pricing": _usd(1.0, 1.0),
        # never reasons: OpenRouter lists no reasoning parameter for it (read 2026-12-13)
        "thinking_levels": [],
    },
    {
        # Prime Intellect lists a single text-only endpoint without a discount (2026-12-31).
        "model": "prime-intellect/intellect-4",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.1, 0.4, cached=0.01),
    },
    {
        # Alibaba's endpoint, the only one, with no discount (read 2026-11-16); the prompt bucket
        # carries the input rate, not the $1.875 cache write
        "model": "qwen/qwen4-max",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(1.5, 4.5, cached=0.075),
    },
    {
        # the quoted Darkbloom endpoint (int4), no discount (read 2026-12-09); Alibaba's own bills
        # $0.06 input, $0.36 output, $0.003 cache read
        "model": "qwen/qwen4-35b-a3b",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.024, 0.144, cached=0.0012),
    },
    {
        "model": "qwen/qwen3.8-max-prime",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(4.0, 12.0, cached=0.5),
    },
    {
        "model": "qwen/qwen3.8-max-0902",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(2.0, 6.0, cached=0.25),
    },
    {
        # not in the models list: OpenRouter resolves the id to qwen/qwen3.8-max-0902, and the window,
        # modalities and price are that model's Alibaba endpoints'
        "model": "qwen/qwen3.8-max",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(2.0, 6.0, cached=0.25),
    },
    {
        "model": "qwen/qwen3.8-2.4t-a95b",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(2.0, 6.0, cached=0.25),
    },
    {
        "model": "qwen/qwen3.8-flash",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.15, 0.47, cached=0.016),
    },
    {
        "model": "qwen/qwen3.8-omni-flash",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.15, 0.47, cached=0.016),
    },
    {
        # the quoted ModelRun endpoint (fp4), no discount; Alibaba's own bills $0.425 input, $2.55
        # output, $0.085 cache read
        "model": "qwen/qwen3.8-27b",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.2, 2.5, cached=0.09),
    },
    {
        # rates for prompts up to 256K tokens ($0.96 input, $3.84 output, $0.192 cache read above)
        "model": "qwen/qwen3.7-plus",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.32, 1.28, cached=0.064),
    },
    {
        # rates for prompts up to 32K tokens; $0.10 / $0.40 / $0.02 to 256K, then $0.20 / $0.80 /
        # $0.04
        "model": "qwen/qwen3.7-flash",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.03, 0.13, cached=0.006),
    },
    {
        "model": "qwen/qwen3.6-35b-a3b",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.1, 0.95, cached=0.05),
    },
    {
        "model": "qwen/qwen3-coder-next",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.12, 0.8, cached=0.07),
        # never reasons: OpenRouter lists no reasoning parameter for it (read 2026-12-13)
        "thinking_levels": [],
    },
    {
        # absent from the chat-only models API; window and price from its /endpoints list (DeepInfra)
        "model": "qwen/qwen3-embedding-4b",
        "base_url": _OPENROUTER,
        "client": "openai-embedding",
        "input_modalities": ["Text"],
        "output_modalities": ["Embed"],
        "context_window": 32768,
        "pricing": _usd(0.02, 0.0),
    },
    {
        "model": "recursive/flint-v1.0:free",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.0, 0.0),
    },
    {
        "model": "stepfun/step-5-preview",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(1.0, 2.7, cached=0.1),
    },
    {
        # read 2026-12-09: StepFun's own endpoint and Together quote the same price
        "model": "stepfun/step-5",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(1.0, 2.7, cached=0.1),
    },
    {
        "model": "stepfun/step-3.7-flash",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.2, 1.15, cached=0.04),
    },
    {
        "model": "stepfun/step-3.5-flash",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.1, 0.3),
    },
    {
        # Tencent lists a 50% discount at $0.035 input, $0.1405 output and $0.0015 cache
        # read per million tokens (2026-12-30). Store the full rates.
        "model": "tencent/hy4.1-flash",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.07, 0.281, cached=0.003),
    },
    {
        # Tencent's endpoint, the only one, runs a 50% discount ($0.417 input, $1.2505 output, $0.021
        # cache read)
        "model": "tencent/hy4",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.834, 2.501, cached=0.042),
    },
    {
        # Tencent's endpoint, the only one, runs a 50% discount ($0.035 input, $0.1405 output,
        # $0.0015 cache read; read 2026-11-16)
        "model": "tencent/hy4-flash",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.07, 0.281, cached=0.003),
    },
    {
        # Tencent's endpoint at its UTC 16:00-24:00 rate; UTC 00:00-16:00 costs $0.834 input, $2.501
        # output, $0.042 cache read
        "model": "tencent/hy4-preview",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.7506, 2.2509, cached=0.0378),
    },
    {
        # Tencent's endpoint at its UTC 16:00-24:00 rate; UTC 00:00-16:00 costs $0.132 input, $0.528
        # output, $0.033 cache read
        "model": "tencent/hy3",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.0825, 0.33, cached=0.020625),
    },
    {
        # Together's endpoint, the only one
        "model": "thinkingmachines/inkling",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 524288,
        "pricing": _usd(1.0, 4.05, cached=0.17),
    },
    {
        # rates for prompts under 200K tokens; every rate doubles above
        "model": "x-ai/grok-4.7",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 500000,
        "pricing": _usd(2.0, 6.0, cached=0.5),
    },
    {
        # rates for prompts under 200K tokens; every rate doubles above
        "model": "x-ai/grok-4.6",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 500000,
        "pricing": _usd(2.0, 6.0, cached=0.5),
    },
    {
        "model": "x-ai/grok-4.5",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 500000,
        "pricing": _usd(2.0, 6.0, cached=0.3),
    },
    {
        # rates for prompts under 200K tokens; every rate doubles above
        "model": "x-ai/grok-4.3",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(1.25, 2.5, cached=0.2),
    },
    {
        # rates for prompts under 200K tokens; every rate doubles above
        "model": "x-ai/grok-build-0.1",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 256000,
        "pricing": _usd(1.0, 2.0, cached=0.2),
    },
    {
        "model": "xiaomi/mimo-v2.6-pro",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(0.435, 0.87, cached=0.0036),
    },
    {
        "model": "xiaomi/mimo-v2.6-pro-ultraspeed",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(4.35, 8.7, cached=0.036),
    },
    {
        "model": "xiaomi/mimo-v2.6-flash",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(0.14, 0.28, cached=0.0028),
    },
    {
        # the quoted GMICloud endpoint runs a 30% discount ($0.3045 input, $0.609 output); Xiaomi
        # serves none
        "model": "xiaomi/mimo-v2.5-pro",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(0.435, 0.87, cached=0.004),
    },
    {
        # the quoted GMICloud endpoint runs a 15% discount ($0.119 input, $0.238 output); Xiaomi
        # serves none
        "model": "xiaomi/mimo-v2.5",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(0.14, 0.28, cached=0.003),
    },
    {
        # the quoted endpoint, no discount, at Z.AI's own rates (read 2026-12-09)
        "model": "z-ai/glm-5.4",
        "base_url": _OPENROUTER,
        "client": "zai-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(1.4, 4.4, cached=0.26),
    },
    {
        # Alibaba's endpoint, the only one
        "model": "z-ai/glm-5.3-prime",
        "base_url": _OPENROUTER,
        "client": "zai-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(2.8, 8.8, cached=0.56),
    },
    {
        # the quoted Wafer endpoint, no discount; Z.AI's own bills $1.4 input, $4.4 output, $0.26
        # cache read
        "model": "z-ai/glm-5.3",
        "base_url": _OPENROUTER,
        "client": "zai-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.079, 1.4, cached=0.078),
    },
    {
        "model": "z-ai/glm-5.3-flashx",
        "base_url": _OPENROUTER,
        "client": "zai-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.37, 1.25, cached=0.09),
    },
    {
        "model": "z-ai/glm-5.3-flash",
        "base_url": _OPENROUTER,
        "client": "zai-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.15, 0.5, cached=0.03),
    },
    {
        # the quoted CoreWeave endpoint (fp4), no discount; Z.AI's own bills $1.4 input, $4.4
        # output, $0.26 cache read (read 2026-12-15)
        "model": "z-ai/glm-5.2",
        "base_url": _OPENROUTER,
        "client": "zai-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.62, 2.42, cached=0.14),
    },
    {
        "model": "z-ai/glm-5.1",
        "base_url": _OPENROUTER,
        "client": "zai-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 204800,
        "pricing": _usd(1.4, 4.4, cached=0.26),
    },
    {
        "model": "z-ai/glm-5",
        "base_url": _OPENROUTER,
        "client": "zai-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 204800,
        "pricing": _usd(1.0, 3.2, cached=0.2),
    },
    {
        # the quoted Cloudflare endpoint, no discount; no cache price
        "model": "z-ai/glm-4.7-flash",
        "base_url": _OPENROUTER,
        "client": "zai-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 200000,
        "pricing": _usd(0.0605, 0.4),
    },
    # --- SiliconFlow (15 rows; key SILICONFLOW_API_KEY; CNY list prices from
    # https://siliconflow.cn/pricing, and context windows and image input from the model records
    # that page embeds, read 2026-10-19, the row added 2026-10-24 naming its read date). There is
    # no public pricing API. Its DeepSeek Flash rows store the 02:00-08:00 (Beijing) rate, as the
    # DeepSeek rows store their off-peak rate.
    {
        # the other 18 hours cost double: 2/8/0.04 CNY
        "model": "deepseek-ai/DeepSeek-V4.1-Flash",
        "base_url": _SILICONFLOW,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _cny(1.0, 4.0, cached=0.02),
    },
    {
        # the other 18 hours cost double: 3/9/0.3 CNY
        "model": "deepseek-ai/DeepSeek-V4-Flash",
        "base_url": _SILICONFLOW,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _cny(1.5, 4.5, cached=0.15),
        # SiliconFlow documents reasoning_effort high and max for this model, low and medium running as
        # high and xhigh as max, high the default (docs.siliconflow.cn chat completions, read
        # 2026-12-13); it turns thinking off only through enable_thinking
        "thinking_levels": [ThinkingLevel.HIGH, ThinkingLevel.MAX],
        "default_thinking_level": ThinkingLevel.HIGH,
    },
    {
        "model": "deepseek-ai/DeepSeek-V4-Pro",
        "base_url": _SILICONFLOW,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _cny(12.0, 24.0, cached=1.0),
    },
    {
        "model": "meituan-longcat/LongCat-2.0",
        "base_url": _SILICONFLOW,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _cny(5.0, 20.0, cached=0.1),
    },
    {
        "model": "moonshotai/Kimi-K2.7-Code",
        "base_url": _SILICONFLOW,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _cny(6.5, 27.0, cached=1.3),
    },
    {
        "model": "zai-org/GLM-5.3",
        "base_url": _SILICONFLOW,
        "client": "zai-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _cny(8.0, 28.0, cached=2.0),
    },
    {
        "model": "zai-org/GLM-5.3-Flash",
        "base_url": _SILICONFLOW,
        "client": "zai-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _cny(0.8, 2.8, cached=0.23),
    },
    {
        "model": "zai-org/GLM-5.2",
        "base_url": _SILICONFLOW,
        "client": "zai-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _cny(8.0, 28.0, cached=2.0),
    },
    {
        "model": "Pro/zai-org/GLM-5.1",
        "base_url": _SILICONFLOW,
        "client": "zai-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 202752,
        # list price for prompts under 32K tokens; from 32K on it is 8/28/2 CNY
        "pricing": _cny(6.0, 24.0, cached=1.3),
    },
    {
        "model": "Pro/moonshotai/Kimi-K2.6",
        "base_url": _SILICONFLOW,
        "client": "moonshot-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _cny(6.5, 27.0, cached=1.1),
    },
    {
        "model": "Qwen/Qwen3.8-27B",
        "base_url": _SILICONFLOW,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _cny(3.0, 12.0),
    },
    {
        # https://www.siliconflow.cn/models/tencent%2FHy4.1-flash (2026-12-31)
        "model": "tencent/Hy4.1-flash",
        "base_url": _SILICONFLOW,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _cny(0.5, 2.0, cached=0.02),
    },
    {
        "model": "tencent/Hy4-preview",
        "base_url": _SILICONFLOW,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _cny(6.0, 18.0, cached=0.3),
    },
    {
        # added from the penguin-harness catalog: price, window and image input from
        # https://siliconflow.cn/pricing and the record it embeds, read 2026-10-24, which lists no
        # cache-hit price
        "model": "Qwen/Qwen3.6-35B-A3B",
        "base_url": _SILICONFLOW,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _cny(1.8, 10.8),
    },
    {
        # ¥0.28 per 1M input tokens (the model record https://siliconflow.cn/pricing embeds, read
        # 2026-11-28)
        "model": "Qwen/Qwen3-Embedding-8B",
        "base_url": _SILICONFLOW,
        "client": "openai-embedding",
        "input_modalities": ["Text"],
        "output_modalities": ["Embed"],
        "context_window": 32768,
        "pricing": _cny(0.28, 0.0),
    },
    # --- Google Vertex AI (7 rows; key VERTEX_API_KEY, the service-account JSON; list prices of the
    # global endpoint from https://cloud.google.com/vertex-ai/generative-ai/pricing, read
    # 2026-10-19). The rows use google-genai, which a service-account key pins to location
    # "global".
    {
        # a promotion runs through 2026-11-30: $2 input, $10 output, $0.1 cache read
        "model": "gemini-4-argon",
        "base_url": _VERTEX,
        "client": "google-genai",
        "input_modalities": ["Text", "Image", "Video", "Audio"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(4.0, 20.0, cached=0.2),
    },
    {
        # the model card https://docs.cloud.google.com/gemini/platform/models/gemini/4-hydrogen and
        # https://cloud.google.com/model-garden/pricing (read 2026-12-10); thinking takes low, medium,
        # high (default) and xhigh, and google-genai sends up to high
        "model": "gemini-4-hydrogen",
        "base_url": _VERTEX,
        "client": "google-genai",
        "input_modalities": ["Text", "Image", "Video", "Audio"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(1.5, 7.5, cached=0.075),
    },
    {
        # the intro price runs through 2026-12-31 on this row and the next: $0.75 input,
        # $3.75 output, $0.075 cache read
        "model": "gemini-3.8-flash",
        "base_url": _VERTEX,
        "client": "google-genai",
        "input_modalities": ["Text", "Image", "Video", "Audio"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(1.5, 7.5, cached=0.15),
    },
    {
        "model": "gemini-3.7-flash",
        "base_url": _VERTEX,
        "client": "google-genai",
        "input_modalities": ["Text", "Image", "Video", "Audio"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(1.5, 7.5, cached=0.15),
    },
    {
        # global endpoint (read 2026-11-28): $0.50 input, $0.05 cache read, $3 text output and thinking,
        # $60 image output
        "model": "gemini-3.1-flash-image",
        "base_url": _VERTEX,
        "client": "google-genai",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Image"],
        "pricing": _usd(0.5, 3.0, cached=0.05, image={"response": 60.0}),
    },
    {
        # $1.00 text input and $18.00 audio output per 1M (read 2026-11-28); through 2026-12-31 a
        # promotion credits half of it back
        "model": "gemini-3.8-flash-tts",
        "base_url": _VERTEX,
        "client": "google-genai",
        "input_modalities": ["Text"],
        "output_modalities": ["Audio"],
        "pricing": _usd(1.0, None, audio={"response": 18.0}),
    },
    {
        # online text-input rate; output tokens are free
        "model": "gemini-embedding-2",
        "base_url": _VERTEX,
        "client": "google-genai",
        "input_modalities": ["Text"],
        "output_modalities": ["Embed"],
        "pricing": _usd(0.2, 0.0),
    },
    # --- Amazon Bedrock (9 rows; key BEDROCK_API_KEY, "ACCESS_KEY,SECRET_KEY"; ids and context
    # windows of the Global cross-Region inference profiles from each model card, and prices of the
    # Global table for US East (N. Virginia) at https://aws.amazon.com/bedrock/pricing/, read
    # 2026-10-19). The rows use anthropic-official. The geo profiles us./eu./jp./au. cost 10% more.
    {
        "model": "global.anthropic.claude-fable-5-1",
        "base_url": _BEDROCK,
        "client": "anthropic-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(10.0, 50.0, cached=0.25),
    },
    {
        "model": "global.anthropic.claude-opus-5-5",
        "base_url": _BEDROCK,
        "client": "anthropic-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(4.0, 20.0, cached=0.2),
    },
    {
        "model": "global.anthropic.claude-sonnet-5-5",
        "base_url": _BEDROCK,
        "client": "anthropic-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(2.0, 10.0, cached=0.1),
    },
    {
        "model": "global.anthropic.claude-haiku-5-5",
        "base_url": _BEDROCK,
        "client": "anthropic-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        # list price for prompts up to 100K tokens; every rate is 5x above it
        "pricing": _usd(0.1, 0.5, cached=0.01),
    },
    {
        "model": "global.anthropic.claude-fable-5",
        "base_url": _BEDROCK,
        "client": "anthropic-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(10.0, 50.0, cached=1.0),
    },
    {
        "model": "global.anthropic.claude-opus-5",
        "base_url": _BEDROCK,
        "client": "anthropic-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(5.0, 25.0, cached=0.5),
    },
    {
        "model": "global.anthropic.claude-sonnet-5",
        "base_url": _BEDROCK,
        "client": "anthropic-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(2.0, 10.0, cached=0.2),
    },
    {
        "model": "global.anthropic.claude-opus-4-8",
        "base_url": _BEDROCK,
        "client": "anthropic-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(5.0, 25.0, cached=0.5),
    },
    {
        "model": "global.anthropic.claude-sonnet-4-6",
        "base_url": _BEDROCK,
        "client": "anthropic-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(3.0, 15.0, cached=0.3),
    },
    # --- TokenDance (key TOKENDANCE_API_KEY; CNY prices at the `items` rate of the public
    # catalog https://tokendance.space/portal/api/models/all, read 2026-10-24, the rows added or
    # repriced since naming their read date). The `items` rate is what TokenDance bills, below the
    # `reference` price the catalog shows beside some models. Each row's client speaks a protocol
    # the catalog lists for the model, and its price is that protocol's, at the lowest tier where
    # the catalog tiers it by prompt length. The two web tool rows near the end bill ¥0.005 per
    # request that returned a result (TokenDance's console, read 2026-11-02), stored as the
    # per-call tool price; the image rows after them bill by the image, stored per million image
    # response tokens at 1,000 an image; the video rows last bill by the second at the video's
    # resolution, stored at the 1080P rate, DashScope's default, per million video response tokens
    # at 1,000 a second.
    {
        # weekday peak rates (09:00-12:00, 14:00-18:00 Beijing) are double: 2/8/0.04 CNY (read
        # 2026-12-14). The gateway's Responses path relays DeepSeek's own: it streams the chain of
        # thought as reasoning_text and takes reasoning.effort from none to max, so the row takes
        # deepseek-official, as api.deepseek.com does
        "model": "deepseek-v4.1-flash-1214",
        "base_url": _TOKENDANCE,
        "client": "deepseek-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(1.0, 4.0, cached=0.02),
    },
    {
        # the gateway's alias for DeepSeek's newest Flash, DeepSeek-V4.1-Flash-1214 as of
        # 2026-12-14 by its catalog description; priced, scheduled and served exactly as the row
        # above, and a live call reports the same upstream model, deepseek-flash
        "model": "deepseek-flash-latest",
        "base_url": _TOKENDANCE,
        "client": "deepseek-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(1.0, 4.0, cached=0.02),
    },
    {
        # weekday peak rates (09:00-12:00, 14:00-18:00 Beijing) are double on this row and the
        # next. This one takes the gateway's Messages path, the catalog pricing Responses for it
        # not at all (repriced 2026-12-14); the next takes Responses through openai-responses
        "model": "deepseek-v4.1-flash-1017",
        "base_url": _TOKENDANCE_ANTHROPIC,
        "client": "ant-messages",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(0.75, 3.0, cached=0.015),
    },
    {
        # the gateway's Responses path streams DeepSeek's chain of thought on the summary channel,
        # with an encrypted_content, as the OpenAI-shaped server openai-responses speaks to
        "model": "deepseek-v4.1-flash",
        "base_url": _TOKENDANCE,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(0.8, 3.2, cached=0.016),
    },
    {
        # Chat Completions: the catalog also lists Messages but prices Chat Completions only
        "model": "deepseek-v4-pro",
        "base_url": _TOKENDANCE,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _cny(8.1, 24.3, cached=0.27),
    },
    {
        # weekday peak rates (09:00-12:00, 14:00-18:00 Beijing) are 7.2/21.6/0.24 CNY; Chat
        # Completions, the one protocol the catalog prices for it of the three it lists
        "model": "deepseek-v4-pro-0813",
        "base_url": _TOKENDANCE,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(4.5, 13.5, cached=0.15),
    },
    {
        # weekday peak rates (09:00-12:00, 14:00-18:00 Beijing) are 2.4/7.2/0.08 CNY; Responses
        # through openai-responses, as deepseek-v4.1-flash
        "model": "deepseek-v4-flash-0731",
        "base_url": _TOKENDANCE,
        "client": "openai-responses",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _cny(1.5, 4.5, cached=0.05),
    },
    {
        # the catalog's Responses rate (read 2026-12-09)
        "model": "minimax-m4",
        "base_url": _TOKENDANCE,
        "client": "minimax-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(5.0, 20.0, cached=0.3),
    },
    {
        # the catalog prices this model on Chat Completions and Messages, ¥2.1 input and ¥8.4 output below
        # 512K input tokens on both (cache hits ¥0.42 and ¥0.21), and lists no rate for the Responses
        # protocol minimax-official speaks; the Chat Completions rate is stored (read 2026-11-28)
        "model": "minimax-m3",
        "base_url": _TOKENDANCE,
        "client": "minimax-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(2.1, 8.4, cached=0.42),
    },
    {
        # its Chat Completions stream ends in a chunk without `delta`, which openai-chat cannot read
        "model": "minimax-m3.1-flash",
        "base_url": _TOKENDANCE_ANTHROPIC,
        "client": "ant-messages",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(1.0, 4.0, cached=0.1),
    },
    {
        # this row and the next follow minimax-m3.1-flash onto Messages, assuming the gateway's
        # Chat Completions stream ends without `delta` for them too
        "model": "minimax-m2.7",
        "base_url": _TOKENDANCE_ANTHROPIC,
        "client": "ant-messages",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 200000,
        "pricing": _cny(1.68, 6.72, cached=0.336),
    },
    {
        "model": "minimax-m2.5",
        "base_url": _TOKENDANCE_ANTHROPIC,
        "client": "ant-messages",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 200000,
        "pricing": _cny(1.89, 7.56, cached=0.189),
    },
    {
        # The catalog also lists video (2026-12-30), which this client cannot send.
        "model": "kimi-k3.2-flash",
        "base_url": _TOKENDANCE,
        "client": "moonshot-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(2.0, 8.0, cached=0.04),
    },
    {
        # catalog 2026-10-23, whose context window is 1000000 rather than Moonshot's 1048576
        "model": "kimi-k3.1-pro",
        "base_url": _TOKENDANCE,
        "client": "moonshot-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(13.0, 68.0, cached=1.3),
    },
    {
        # TokenDance lists video too (2026-12-31). The Moonshot client sends text and images.
        "model": "kimi-k3.1-pro-highspeed",
        "base_url": _TOKENDANCE,
        "client": "moonshot-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(26.0, 136.0, cached=1.3),
    },
    {
        "model": "kimi-k3",
        "base_url": _TOKENDANCE,
        "client": "moonshot-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _cny(20.0, 100.0, cached=2.0),
    },
    {
        "model": "kimi-k2.7-code",
        "base_url": _TOKENDANCE,
        "client": "moonshot-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _cny(5.2, 21.6, cached=1.04),
    },
    {
        "model": "kimi-k2.6",
        "base_url": _TOKENDANCE,
        "client": "moonshot-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _cny(5.2, 21.6, cached=1.04),
    },
    {
        "model": "kimi-k2.5",
        "base_url": _TOKENDANCE,
        "client": "moonshot-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 256000,
        "pricing": _cny(4.0, 21.0, cached=0.8),
    },
    {
        # The items rate is 90% of the reference price on all three protocols (2026-12-30).
        "model": "glm-5.4",
        "base_url": _TOKENDANCE,
        "client": "zai-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(7.2, 25.2, cached=1.8),
    },
    {
        "model": "glm-5.3",
        "base_url": _TOKENDANCE,
        "client": "zai-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(7.2, 25.2, cached=1.8),
    },
    {
        "model": "glm-5.3-flash",
        "base_url": _TOKENDANCE,
        "client": "zai-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(0.72, 2.52, cached=0.207),
    },
    {
        # zai-official sends images for every glm-5.3-flash id, this one included
        "model": "glm-5.3-flashx",
        "base_url": _TOKENDANCE,
        "client": "zai-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(2.0, 7.0, cached=0.57),
    },
    {
        "model": "glm-5.2",
        "base_url": _TOKENDANCE,
        "client": "zai-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(6.4, 22.4, cached=1.6),
    },
    {
        "model": "glm-5.1",
        "base_url": _TOKENDANCE,
        "client": "zai-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 202752,
        "pricing": _cny(7.2, 25.2, cached=1.8),
    },
    {
        # prompts up to 32K tokens; 6/22/1.2 CNY above
        "model": "glm-5",
        "base_url": _TOKENDANCE,
        "client": "zai-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 200000,
        "pricing": _cny(4.0, 18.0, cached=0.8),
    },
    {
        # openai-chat, which forwards images, as zai-official does only for glm-5.3-flash ids;
        # prompts up to 32K tokens, 7/26/1.8 CNY above
        "model": "glm-5v-turbo",
        "base_url": _TOKENDANCE,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 202752,
        "pricing": _cny(5.0, 22.0, cached=1.2),
    },
    {
        # prompts up to 32K tokens; 4/16/0.8 CNY above
        "model": "glm-4.7",
        "base_url": _TOKENDANCE,
        "client": "zai-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 200000,
        "pricing": _cny(3.0, 14.0, cached=0.6),
    },
    {
        # openai-chat for its images, as glm-5v-turbo; prompts up to 32K tokens, 2/6/0.4 CNY above
        "model": "glm-4.6v",
        "base_url": _TOKENDANCE,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 128000,
        "pricing": _cny(1.0, 3.0, cached=0.2),
    },
    {
        # prompts up to 32K tokens; 1.2/8/0.24 CNY above
        "model": "glm-4.5-air",
        "base_url": _TOKENDANCE,
        "client": "zai-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 128000,
        "pricing": _cny(0.8, 6.0, cached=0.16),
    },
    {
        # the catalog's items rate, read 2026-11-16
        "model": "qwen4-max",
        "base_url": _TOKENDANCE,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(10.0, 30.0, cached=0.5),
    },
    {
        "model": "qwen3.8-flash",
        "base_url": _TOKENDANCE,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(0.8, 2.7, cached=0.1),
    },
    {
        # TokenDance lists only Chat Completions (2026-12-31). The client omits audio and video.
        "model": "qwen3.8-omni-flash",
        "base_url": _TOKENDANCE,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(0.8, 2.7, cached=0.1),
    },
    {
        "model": "qwen3.8-max",
        "base_url": _TOKENDANCE,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(10.8, 32.4, cached=1.35),
    },
    {
        "model": "qwen3.8-max-0902",
        "base_url": _TOKENDANCE,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(12.0, 36.0, cached=1.5),
    },
    {
        "model": "qwen3.7-max",
        "base_url": _TOKENDANCE,
        "client": "openai-responses",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(9.6, 28.8, cached=1.92),
    },
    {
        # prompts up to 256K tokens; 4.8/19.2/0.96 CNY above
        "model": "qwen3.7-plus",
        "base_url": _TOKENDANCE,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(1.6, 6.4, cached=0.32),
    },
    {
        # prompts up to 256K tokens, 6.4/38.4/0.64 CNY above; the catalog names the output rate
        # `output_tokens`
        "model": "qwen3.6-plus",
        "base_url": _TOKENDANCE,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(1.6, 9.6, cached=0.16),
    },
    {
        # prompts up to 128K tokens; 2/12/0.2 CNY to 256K and 4/24/0.4 above, and cache writes
        # cost 1, 2.5 and 5 CNY by the same tiers
        "model": "qwen3.5-plus",
        "base_url": _TOKENDANCE,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(0.8, 4.8, cached=0.08),
    },
    {
        # prompts up to 128K tokens; 0.8/8/0.08 CNY to 256K and 1.2/12/0.12 above
        "model": "qwen3.5-flash",
        "base_url": _TOKENDANCE,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(0.2, 2.0, cached=0.02),
    },
    {
        # prompts up to 128K tokens; 1.6/12.8 CNY above
        "model": "qwen3.5-35b-a3b",
        "base_url": _TOKENDANCE,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 256000,
        "pricing": _cny(0.4, 3.2),
    },
    {
        # prompts up to 32K tokens; 1.5/15/0.3 CNY to 128K and 3/30/0.6 above
        # Chat Completions: the gateway's Messages path caps max_tokens at 32,768, below the
        # 64,000 ant-messages sends when none is set (2026-12-09)
        "model": "qwen3-vl-plus",
        "base_url": _TOKENDANCE,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 256000,
        "pricing": _cny(1.0, 10.0, cached=0.2),
    },
    {
        "model": "mimo-v2.6-flash",
        "base_url": _TOKENDANCE,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(1.0, 2.0, cached=0.02),
    },
    {
        "model": "mimo-v2.6-pro",
        "base_url": _TOKENDANCE,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(3.0, 6.0, cached=0.025),
    },
    {
        "model": "mimo-v2.6-ultraspeed",
        "base_url": _TOKENDANCE,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(30.0, 60.0, cached=0.25),
    },
    {
        "model": "mimo-v2.5-pro",
        "base_url": _TOKENDANCE,
        "client": "openai-responses",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _cny(3.0, 6.0, cached=0.025),
    },
    {
        # the Responses price names its output rate `text_output_tokens`; Chat Completions lists
        # the same 1/2/0.02 CNY
        "model": "mimo-v2.5",
        "base_url": _TOKENDANCE,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _cny(1.0, 2.0, cached=0.02),
    },
    {
        "model": "step-5-preview",
        "base_url": _TOKENDANCE,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(7.0, 20.0, cached=0.35),
    },
    {
        # the catalog's Messages rate (read 2026-12-09); cache writes (1.6875 CNY) are not stored.
        # Messages rather than Responses: a tool result carrying an image never finished on the
        # gateway's Responses path
        "model": "step-3.7-flash",
        "base_url": _TOKENDANCE_ANTHROPIC,
        "client": "ant-messages",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 256000,
        "pricing": _cny(1.35, 8.1, cached=0.135),
    },
    {
        "model": "step-3.5-flash",
        "base_url": _TOKENDANCE,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 256000,
        "pricing": _cny(0.7, 2.1, cached=0.14),
    },
    {
        "model": "hy4",
        "base_url": _TOKENDANCE,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1024000,
        "pricing": _cny(3.0, 9.0, cached=0.15),
    },
    {
        # The catalog also lists video (2026-12-30), which this client cannot send.
        "model": "hy4.1-flash",
        "base_url": _TOKENDANCE,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(0.5, 2.0, cached=0.02),
    },
    {
        # the catalog's items rate (read 2026-12-10), one rate on the Messages, Chat Completions and
        # Responses paths it lists
        "model": "hy4-flash",
        "base_url": _TOKENDANCE,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(0.25, 1.0, cached=0.01),
    },
    {
        "model": "hy4-preview",
        "base_url": _TOKENDANCE,
        "client": "openai-responses",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1024000,
        "pricing": _cny(6.0, 18.0, cached=0.3),
    },
    {
        "model": "hy3",
        "base_url": _TOKENDANCE,
        "client": "openai-responses",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 256000,
        "pricing": _cny(1.0, 4.0, cached=0.25),
    },
    {
        # the catalog's Messages rate for prompts up to 16K tokens; 1.6/6.4/0.16 CNY to 32K and
        # 2/8/0.2 above. Cache writes (1.5 CNY at this tier) are not stored
        "model": "hy3-preview",
        "base_url": _TOKENDANCE_ANTHROPIC,
        "client": "ant-messages",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 256000,
        "pricing": _cny(1.2, 4.0, cached=0.12),
    },
    {
        # the catalog serves it on Chat Completions only; its 08:00-22:00 (Beijing) rates are 1/4/0.1 CNY
        "model": "ernie-5.5-flash-preview",
        "base_url": _TOKENDANCE,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(0.5, 2.0, cached=0.05),
    },
    {
        "model": "seed-2.1-pro",
        "base_url": _TOKENDANCE,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 256000,
        "pricing": _cny(3.0, 15.0, cached=0.6),
    },
    {
        "model": "seed-2.1-turbo",
        "base_url": _TOKENDANCE,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 256000,
        "pricing": _cny(1.5, 7.5, cached=0.3),
    },
    {
        # prompts up to 32K tokens on this row and the next; 2.4/12/0.48 CNY to 128K and
        # 4.8/24/0.96 above
        "model": "seed-2.0-pro",
        "base_url": _TOKENDANCE,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 256000,
        "pricing": _cny(1.6, 8.0, cached=0.32),
    },
    {
        "model": "seed-2.0-code",
        "base_url": _TOKENDANCE,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 256000,
        "pricing": _cny(1.6, 8.0, cached=0.32),
    },
    {
        # prompts up to 32K tokens; 0.45/2.7/0.09 CNY to 128K and 0.9/5.4/0.18 above
        "model": "seed-2.0-lite",
        "base_url": _TOKENDANCE,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 256000,
        "pricing": _cny(0.3, 1.8, cached=0.06),
    },
    {
        # prompts up to 32K tokens; 0.2/2/0.04 CNY to 128K and 0.4/4/0.08 above
        "model": "seed-2.0-mini",
        "base_url": _TOKENDANCE,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 256000,
        "pricing": _cny(0.1, 1.0, cached=0.02),
    },
    {
        "model": "seed-evolving",
        "base_url": _TOKENDANCE,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(3.0, 15.0, cached=0.6),
    },
    {
        "model": "longcat-2.0",
        "base_url": _TOKENDANCE,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(2.0, 8.0, cached=0.04),
    },
    {
        # Messages and Chat Completions have equal rates (2026-12-31). The client omits video.
        "model": "ling-3.2-flash",
        "base_url": _TOKENDANCE_ANTHROPIC,
        "client": "ant-messages",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(2.0, 6.0, cached=0.4),
    },
    {
        "model": "ling-3.1-flash",
        "base_url": _TOKENDANCE_ANTHROPIC,
        "client": "ant-messages",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(0.5, 1.5, cached=0.1),
    },
    {
        # Chat Completions: the catalog also lists Messages but prices Chat Completions only
        "model": "ling-3.0-flash",
        "base_url": _TOKENDANCE,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 256000,
        "pricing": _cny(0.14, 0.42, cached=0.028),
    },
    {
        "model": "spark-x2.5-4b",
        "base_url": _TOKENDANCE_ANTHROPIC,
        "client": "ant-messages",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(0.0, 0.0, cached=0.0),
    },
    {
        "model": "spark-x2.5-1.7b",
        "base_url": _TOKENDANCE_ANTHROPIC,
        "client": "ant-messages",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(0.0, 0.0, cached=0.0),
    },
    {
        # Chat Completions: the gateway's Messages path rejected every request (2026-12-09)
        "model": "dots-3-note-preview",
        "base_url": _TOKENDANCE,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 512000,
        "pricing": _cny(0.0, 0.0, cached=0.0),
    },
    {
        "model": "qwen3.7-text-embedding",
        "base_url": _TOKENDANCE,
        "client": "openai-embedding",
        "input_modalities": ["Text"],
        "output_modalities": ["Embed"],
        "context_window": 128000,
        "pricing": _cny(0.5, 0.0),
    },
    {
        "model": "qwen-text-embedding-v4",
        "base_url": _TOKENDANCE,
        "client": "openai-embedding",
        "input_modalities": ["Text"],
        "output_modalities": ["Embed"],
        "context_window": 8000,
        "pricing": _cny(0.5, 0.0),
    },
    {
        "model": "deepseek-search",
        "base_url": _TOKENDANCE_DEEPSEEK,
        "client": "deepseek-webtool",
        "input_modalities": ["Text"],
        "output_modalities": ["Web"],
        "pricing": _cny(0.0, None, tool=0.005),
    },
    {
        "model": "deepseek-fetch",
        "base_url": _TOKENDANCE_DEEPSEEK,
        "client": "deepseek-webtool",
        "input_modalities": ["Text"],
        "output_modalities": ["Web"],
        "pricing": _cny(0.0, None, tool=0.005),
    },
    {
        # ¥0.15 per 1,000 billed characters (the catalog's items rate, below reference ¥0.3; read
        # 2026-11-28); text prompt tokens are the characters billed, so ¥150 per million, and the audio
        # is free
        "model": "deepseek-tts",
        "base_url": _TOKENDANCE_DEEPSEEK,
        "client": "deepseek-speech",
        "input_modalities": ["Text"],
        "output_modalities": ["Audio"],
        "pricing": _cny(150.0, None, audio={"response": 0.0}),
    },
    {
        # ¥0.00011 per second of audio (the catalog's items rate, below reference ¥0.00022; read
        # 2026-11-19); audio prompt tokens are the audio's seconds (rounded up), so ¥110 per million
        "model": "deepseek-asr",
        "base_url": _TOKENDANCE_DEEPSEEK,
        "client": "deepseek-transcription",
        "input_modalities": ["Audio"],
        "output_modalities": ["Text"],
        "pricing": _cny(None, 0.0, audio={"prompt": 110.0}),
    },
    {
        # ¥0.22 per image (the catalog's items rate, read 2026-11-28); openai-image counts 1,000 image
        # response tokens an image, so ¥220 per million
        "model": "seedream-5.0-lite",
        "base_url": _TOKENDANCE,
        "client": "openai-image",
        "input_modalities": ["Text"],
        "output_modalities": ["Image"],
        "pricing": _cny(0.0, None, image={"response": 220.0}),
    },
    {
        # ¥0.1 per image, the `openai:image-generations:images` rate of
        # https://tokendance.space/portal/api/models/all (read 2026-11-28), stored as ¥100 per million
        # image response tokens: openai-image counts 1,000 per generated image and no input
        "model": "qwen-image-2.1-turbo",
        "base_url": _TOKENDANCE,
        "client": "openai-image",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Image"],
        "pricing": _cny(0.0, None, image={"response": 100.0}),
    },
    {
        # ¥0.25 per image, the `openai:image-generations:images` rate of
        # https://tokendance.space/portal/api/models/all (read 2026-11-28), stored as ¥250 per million
        # image response tokens: openai-image counts 1,000 per generated image and no input
        "model": "qwen-image-2.1-pro",
        "base_url": _TOKENDANCE,
        "client": "openai-image",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Image"],
        "pricing": _cny(0.0, None, image={"response": 250.0}),
    },
    {
        # ¥0.828 a second of output video at 1080P, ¥0.414 at 720P and ¥0.207 at 480P (the catalog's
        # items rate, below reference ¥1.2, ¥0.6 and ¥0.3; read 2026-12-11); an input video, which
        # dashscope-video never sends, bills at the same rate
        "model": "happywan",
        "base_url": _TOKENDANCE_HAPPYWAN,
        "client": "dashscope-video",
        "input_modalities": ["Text", "Image", "Audio"],
        "output_modalities": ["Video"],
        "pricing": _cny(0.0, None, video={"response": 828.0}),
    },
    {
        # ¥1.422 a second of output video at 1080P, ¥0.711 at 720P and ¥0.3555 at 480P (the catalog's
        # items rate, below reference ¥1.8, ¥0.9 and ¥0.45; read 2026-12-11); an input video bills
        # ¥0.8532, ¥0.4266 and ¥0.2133 a second
        "model": "happywan-prime",
        "base_url": _TOKENDANCE_HAPPYWAN,
        "client": "dashscope-video",
        "input_modalities": ["Text", "Image", "Audio"],
        "output_modalities": ["Video"],
        "pricing": _cny(0.0, None, video={"response": 1422.0}),
    },
    {
        # ¥1.2 a second of video at 1080P, ¥0.6 at 720P and ¥0.3 at 480P (the catalog's items rate,
        # read 2026-12-11), input and output seconds together
        "model": "wan3.0-video",
        "base_url": _TOKENDANCE_WAN3,
        "client": "dashscope-video",
        "input_modalities": ["Text", "Image", "Audio"],
        "output_modalities": ["Video"],
        "pricing": _cny(0.0, None, video={"response": 1200.0}),
    },
    {
        # ¥1.8 a second of video at 1080P, ¥0.9 at 720P and ¥0.45 at 480P (the catalog's items rate,
        # read 2026-12-11), input and output seconds together
        "model": "wan3.0-video-prime",
        "base_url": _TOKENDANCE_WAN3,
        "client": "dashscope-video",
        "input_modalities": ["Text", "Image", "Audio"],
        "output_modalities": ["Video"],
        "pricing": _cny(0.0, None, video={"response": 1800.0}),
    },
    {
        # ¥0.6 a second of video at 1080P, ¥0.45 at 720P and ¥0.225 at 480P (the catalog's items rate,
        # below reference ¥1.2, ¥0.9 and ¥0.45; read 2026-12-11)
        "model": "happyhorse-1.1-t2v",
        "base_url": _TOKENDANCE_HAPPYHORSE,
        "client": "dashscope-video",
        "input_modalities": ["Text"],
        "output_modalities": ["Video"],
        "pricing": _cny(0.0, None, video={"response": 600.0}),
    },
    {
        # ¥0.6 a second of video at 1080P, ¥0.45 at 720P and ¥0.225 at 480P (the catalog's items rate,
        # below reference ¥1.2, ¥0.9 and ¥0.45; read 2026-12-11); up to 9 reference images
        "model": "happyhorse-1.1-r2v",
        "base_url": _TOKENDANCE_HAPPYHORSE,
        "client": "dashscope-video",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Video"],
        "pricing": _cny(0.0, None, video={"response": 600.0}),
    },
    # --- OpenCode Go (OPENCODE_API_KEY). Rates measure subscription allowance consumed per
    # million tokens. Source for current chat rows: https://opencode.ai/inference/go/v1/models
    # (2026-12-31). Legacy rows keep the last published rates. Messages rows use the input
    # price in the prompt bucket and exclude separate cache writes.
    # For Chat Completions, the recommended @opencode/ai openai-compatible adapter sends
    # reasoning_effort. Use the model's capabilities.reasoning.effort and documented default.
    # Limit inputs to text and images that the openai-chat client can forward.
    {
        # base tier for prompts up to 200K tokens; every rate doubles above it
        "model": "grok-4.7",
        "base_url": _OPENCODE_GO,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 500000,
        "pricing": _usd(2.0, 6.0, cached=0.5),
    },
    {
        "model": "glm-5.4",
        "base_url": _OPENCODE_GO,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(1.4, 4.4, cached=0.26),
        "thinking_levels": [ThinkingLevel.LOW, ThinkingLevel.HIGH, ThinkingLevel.MAX],
    },
    {
        "model": "glm-5.3-flash",
        "base_url": _OPENCODE_GO,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.15, 0.5, cached=0.03),
    },
    {
        "model": "glm-5.3",
        "base_url": _OPENCODE_GO,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(1.4, 4.4, cached=0.26),
    },
    {
        "model": "glm-5.2",
        "base_url": _OPENCODE_GO,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(1.4, 4.4, cached=0.26),
    },
    {
        # base tier up to 272K input tokens (0.2/0.75/0.02 above it); as on the official row, the
        # prompt bucket carries the $0.125 cache-write rate rather than the $0.10 input rate
        "model": "gpt-6-luna",
        "base_url": _OPENCODE_GO,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(0.125, 0.5, cached=0.01),
    },
    {
        # base tier up to 272K input tokens (0.4/1.8/0.04 above it); as on the official row, the
        # prompt bucket carries the input rate, not the $0.25 cache write
        "model": "gpt-5.6-luna",
        "base_url": _OPENCODE_GO,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(0.2, 1.2, cached=0.02),
    },
    {
        # base tier for prompts up to 100K tokens; every rate is 5x above it
        "model": "claude-haiku-5-5",
        "base_url": _OPENCODE_GO_ANTHROPIC,
        "client": "ant-messages",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.1, 0.5, cached=0.01),
    },
    {
        # list price; the docs' 50% discount through 2026-11-30 is not recorded
        "model": "gemini-4-argon",
        "base_url": _OPENCODE_GO_GOOGLE,
        "client": "google-genai",
        "input_modalities": ["Text", "Image", "Video", "Audio"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(4.0, 20.0, cached=0.2),
    },
    {
        "model": "kimi-k3.2-flash",
        "base_url": _OPENCODE_GO,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.3, 1.2, cached=0.006),
        "thinking_levels": [ThinkingLevel.LOW, ThinkingLevel.HIGH, ThinkingLevel.MAX],
        "default_thinking_level": ThinkingLevel.HIGH,
    },
    {
        "model": "kimi-k3.1-pro",
        "base_url": _OPENCODE_GO,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(2.0, 10.0, cached=0.2),
    },
    {
        "model": "kimi-k3",
        "base_url": _OPENCODE_GO,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(3.0, 15.0, cached=0.3),
    },
    {
        "model": "kimi-k2.7-code",
        "base_url": _OPENCODE_GO,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.95, 4.0, cached=0.19),
    },
    {
        # hosted in China, it needs Global among the workspace's allowed regions
        "model": "longcat-2.5",
        "base_url": _OPENCODE_GO,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.3, 1.2, cached=0.006),
    },
    {
        "model": "longcat-2.0",
        "base_url": _OPENCODE_GO,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.3, 1.2, cached=0.006),
    },
    {
        "model": "step-5",
        "base_url": _OPENCODE_GO,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(1.0, 2.7, cached=0.1),
        "thinking_levels": [
            ThinkingLevel.LOW,
            ThinkingLevel.MEDIUM,
            ThinkingLevel.HIGH,
            ThinkingLevel.XHIGH,
            ThinkingLevel.MAX,
        ],
    },
    {
        "model": "step-5-preview",
        "base_url": _OPENCODE_GO,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(1.0, 2.7, cached=0.1),
    },
    {
        "model": "mimo-v2.6-flash",
        "base_url": _OPENCODE_GO,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.14, 0.28, cached=0.0028),
    },
    {
        "model": "mimo-v2.6-pro",
        "base_url": _OPENCODE_GO,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.435, 0.87, cached=0.003625),
    },
    {
        "model": "mimo-v2.5",
        "base_url": _OPENCODE_GO,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.14, 0.28, cached=0.0028),
    },
    {
        "model": "mimo-v2.5-pro",
        "base_url": _OPENCODE_GO,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.435, 0.87, cached=0.003625),
    },
    {
        "model": "minimax-m4",
        "base_url": _OPENCODE_GO,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.8, 3.1, cached=0.05),
        "thinking_levels": [
            ThinkingLevel.LOW,
            ThinkingLevel.MEDIUM,
            ThinkingLevel.HIGH,
            ThinkingLevel.XHIGH,
            ThinkingLevel.MAX,
        ],
        "default_thinking_level": ThinkingLevel.MAX,
    },
    {
        "model": "minimax-m3.1-flash",
        "base_url": _OPENCODE_GO,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.15, 0.6, cached=0.015),
    },
    {
        # the docs list one rate; models.dev adds a 2x tier above 512K input tokens
        "model": "minimax-m3",
        "base_url": _OPENCODE_GO_ANTHROPIC,
        "client": "ant-messages",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.3, 1.2, cached=0.06),
    },
    {
        # this row and the next need the workspace privacy setting that allows paid endpoints
        # which train on request data
        "model": "muse-spark-1.3-contributor",
        "base_url": _OPENCODE_GO,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.1, 0.2, cached=0.002),
    },
    {
        "model": "muse-spark-1.2-contributor",
        "base_url": _OPENCODE_GO,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.1, 0.2, cached=0.002),
    },
    {
        # cache writes cost $1.875 (5 minutes) and $3 (1 hour)
        "model": "qwen4-max",
        "base_url": _OPENCODE_GO_ANTHROPIC,
        "client": "ant-messages",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(1.5, 4.5, cached=0.075),
    },
    {
        "model": "qwen3.8-max",
        "base_url": _OPENCODE_GO_ANTHROPIC,
        "client": "ant-messages",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(2.0, 6.0, cached=0.25),
    },
    {
        "model": "qwen3.8-flash",
        "base_url": _OPENCODE_GO_ANTHROPIC,
        "client": "ant-messages",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.15, 0.47, cached=0.016),
    },
    {
        # base tier for prompts up to 256K tokens; every rate is 3x above it
        "model": "qwen3.7-plus",
        "base_url": _OPENCODE_GO_ANTHROPIC,
        "client": "ant-messages",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.4, 1.6, cached=0.04),
    },
    {
        # DeepSeek shows off-peak rates. Weekday peak hours (UTC 01:00-04:00,
        # 06:00-10:00) cost double on Flash, Flash Fast and Pro.
        "model": "deepseek-v4.1-flash",
        "base_url": _OPENCODE_GO,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.15, 0.6, cached=0.003),
    },
    {
        "model": "deepseek-v4.1-flash-fast",
        "base_url": _OPENCODE_GO,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.3, 1.2, cached=0.006),
        "thinking_levels": [ThinkingLevel.LOW, ThinkingLevel.HIGH, ThinkingLevel.MAX],
    },
    {
        "model": "deepseek-v4-pro",
        "base_url": _OPENCODE_GO,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.66, 1.98, cached=0.022),
    },
    {
        "model": "hy4-flash",
        "base_url": _OPENCODE_GO,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.07, 0.281, cached=0.003),
        "thinking_levels": [ThinkingLevel.NONE, ThinkingLevel.HIGH],
    },
    {
        "model": "hy4",
        "base_url": _OPENCODE_GO,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.834, 2.501, cached=0.042),
    },
    {
        "model": "hy4-preview",
        "base_url": _OPENCODE_GO,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1024000,
        "pricing": _usd(0.834, 2.501, cached=0.042),
    },
    {
        # models.dev caps its input at 192,000 tokens of the 256,000-token window
        "model": "hy3",
        "base_url": _OPENCODE_GO,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 256000,
        "pricing": _usd(0.14, 0.58, cached=0.035),
    },
    {
        # free for a limited time, as are the next two rows
        "model": "hy4-flash-free",
        "base_url": _OPENCODE_GO,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.0, 0.0),
    },
    {
        # not served in some countries
        "model": "beam-free",
        "base_url": _OPENCODE_GO,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.0, 0.0),
    },
    {
        # free in exchange for the right to train on the prompts and completions
        "model": "iceman-contributor-free",
        "base_url": _OPENCODE_GO,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.0, 0.0),
    },
    # --- Fireworks AI (FIREWORKS_API_KEY). Serverless Chat Completions models with tool
    # calling, checked on 2026-12-31 against https://fireworks.ai/models?deployment=serverless
    # and each model card. Standard USD rates per million tokens. On-demand rows retain their
    # historical prices. Kimi K3.2 Flash describes its window as one million tokens.
    # The V4.1 effort levels follow https://docs.fireworks.ai/api-reference/post-chatcompletions.
    {
        "model": "accounts/fireworks/models/deepseek-v4p1-flash-1214",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.15, 0.6, cached=0.003),
        "thinking_levels": [ThinkingLevel.NONE, ThinkingLevel.LOW, ThinkingLevel.HIGH, ThinkingLevel.MAX],
        "default_thinking_level": ThinkingLevel.HIGH,
    },
    {
        "model": "accounts/fireworks/models/deepseek-v4p1-flash",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.3, 1.2, cached=0.006),
        "thinking_levels": [ThinkingLevel.NONE, ThinkingLevel.LOW, ThinkingLevel.HIGH, ThinkingLevel.MAX],
        "default_thinking_level": ThinkingLevel.HIGH,
    },
    {
        "model": "accounts/fireworks/models/deepseek-v4p1-flash-1017",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.3, 1.2, cached=0.006),
        "thinking_levels": [ThinkingLevel.NONE, ThinkingLevel.LOW, ThinkingLevel.HIGH, ThinkingLevel.MAX],
        "default_thinking_level": ThinkingLevel.HIGH,
    },
    {
        # on-demand only; the harness catalog's price
        "model": "accounts/fireworks/models/deepseek-v4-flash-0731",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.14, 0.28, cached=0.028),
        # Fireworks documents reasoning_effort for this model (docs.fireworks.ai chat completions, read
        # 2026-12-13). DeepSeek V4: none turns thinking off, medium runs as high and xhigh as max; low
        # is the default tier
        "thinking_levels": [ThinkingLevel.NONE, ThinkingLevel.LOW, ThinkingLevel.HIGH, ThinkingLevel.MAX],
        "default_thinking_level": ThinkingLevel.LOW,
    },
    {
        # on-demand only; the harness catalog's price
        "model": "accounts/fireworks/models/deepseek-v4-flash",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.14, 0.28, cached=0.03),
        # Fireworks documents reasoning_effort for this model (docs.fireworks.ai chat completions, read
        # 2026-12-13). DeepSeek V4: none turns thinking off, medium runs as high and xhigh as max; low
        # is the default tier
        "thinking_levels": [ThinkingLevel.NONE, ThinkingLevel.LOW, ThinkingLevel.HIGH, ThinkingLevel.MAX],
        "default_thinking_level": ThinkingLevel.LOW,
    },
    {
        # on-demand only; the harness catalog's price
        "model": "accounts/fireworks/models/deepseek-v4-pro-0813",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(1.32, 3.96, cached=0.044),
        # Fireworks documents reasoning_effort for this model (docs.fireworks.ai chat completions, read
        # 2026-12-13). DeepSeek V4: none turns thinking off, medium runs as high and xhigh as max; low
        # is the default tier
        "thinking_levels": [ThinkingLevel.NONE, ThinkingLevel.LOW, ThinkingLevel.HIGH, ThinkingLevel.MAX],
        "default_thinking_level": ThinkingLevel.LOW,
    },
    {
        # on-demand only; the harness catalog's price
        "model": "accounts/fireworks/models/deepseek-v4-pro",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(1.74, 3.48, cached=0.15),
        # Fireworks documents reasoning_effort for this model (docs.fireworks.ai chat completions, read
        # 2026-12-13). DeepSeek V4: none turns thinking off, medium runs as high and xhigh as max; low
        # is the default tier
        "thinking_levels": [ThinkingLevel.NONE, ThinkingLevel.LOW, ThinkingLevel.HIGH, ThinkingLevel.MAX],
        "default_thinking_level": ThinkingLevel.LOW,
    },
    {
        "model": "accounts/fireworks/models/ember-1",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(3, 15, cached=0.3),
    },
    {
        "model": "accounts/fireworks/models/glm-5p4",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(1.4, 4.4, cached=0.26),
    },
    {
        "model": "accounts/fireworks/models/glm-5p3",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(1.4, 4.4, cached=0.26),
    },
    {
        "model": "accounts/fireworks/models/glm-5p3-flash",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.15, 0.5, cached=0.03),
    },
    {
        # on-demand only; the harness catalog's price
        "model": "accounts/fireworks/models/glm-5p2",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(1.4, 4.4, cached=0.14),
        # Fireworks documents reasoning_effort for this model (docs.fireworks.ai chat completions, read
        # 2026-12-13). GLM 5.2: none turns thinking off, low and medium run as high, xhigh as max; max
        # is the default
        "thinking_levels": [ThinkingLevel.NONE, ThinkingLevel.HIGH, ThinkingLevel.MAX],
        "default_thinking_level": ThinkingLevel.MAX,
    },
    {
        "model": "accounts/fireworks/models/hy4p1-flash",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 524288,
        "pricing": _usd(0.07, 0.281, cached=0.003),
    },
    {
        "model": "accounts/fireworks/models/hy4-flash",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 524288,
        "pricing": _usd(0.07, 0.281, cached=0.003),
    },
    {
        "model": "accounts/fireworks/models/inkling-2-small",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.3, 1, cached=0.03),
    },
    {
        "model": "accounts/fireworks/models/inkling-2-mini",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.15, 0.5, cached=0.015),
    },
    {
        # on-demand only; the harness catalog's price. openai-chat does not send audio input
        "model": "accounts/fireworks/models/inkling",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(1.0, 4.05, cached=0.17),
    },
    {
        "model": "accounts/fireworks/models/kimi-k3p2-flash",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.3, 1.2, cached=0.006),
    },
    {
        "model": "accounts/fireworks/models/kimi-k3p1-pro",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(2, 10, cached=0.2),
    },
    {
        "model": "accounts/fireworks/models/kimi-k3",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(3.0, 15.0, cached=0.3),
        # Fireworks documents reasoning_effort for this model (docs.fireworks.ai chat completions, read
        # 2026-12-13). Kimi K3: none turns thinking off, medium runs as high and xhigh as max; max is
        # the default
        "thinking_levels": [ThinkingLevel.NONE, ThinkingLevel.LOW, ThinkingLevel.HIGH, ThinkingLevel.MAX],
        "default_thinking_level": ThinkingLevel.MAX,
    },
    {
        # on-demand only; the harness catalog's price, and its 262,144-token window for the
        # page's "262k"
        "model": "accounts/fireworks/models/kimi-k2p7-code",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.95, 4.0, cached=0.19),
    },
    {
        "model": "accounts/fireworks/models/minimax-m4",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.8, 3.1, cached=0.05),
    },
    {
        "model": "accounts/fireworks/models/minimax-m3p1-flash",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.15, 0.6, cached=0.015),
    },
    {
        # The Serverless endpoint takes text only and lists 512,000 tokens.
        "model": "accounts/fireworks/models/minimax-m3",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 512000,
        "pricing": _usd(0.3, 1.2, cached=0.06),
    },
    {
        "model": "accounts/fireworks/models/muse-spark-open",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(1.25, 4.25, cached=0.15),
    },
    {
        "model": "accounts/fireworks/models/nemotron-3p5-super-vl",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.2, 0.5, cached=0.04),
    },
    {
        "model": "accounts/fireworks/models/nemotron-lightning-3p5-30b-a3b",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.05, 0.2, cached=0.01),
    },
    {
        "model": "accounts/fireworks/models/nemotron-3-ultra-nvfp4",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.6, 2.4, cached=0.12),
    },
    {
        "model": "accounts/fireworks/models/qwen4-max",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(1.5, 4.5, cached=0.075),
    },
    {
        # the page gives no context length; the window is the harness catalog's, the vendor's
        # 1M (models.dev lists 262,144)
        "model": "accounts/fireworks/models/qwen3p8-max",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(2.0, 6.0, cached=0.25),
    },
    # --- DashScope (12 rows; key DASHSCOPE_API_KEY; ids, client and base URL from the
    # penguin-harness catalog, and CNY list prices and input modalities from each model's page at
    # https://www.qianwenai.com/models/<id>, read 2026-10-24, the row added 2026-11-16 naming its
    # sources and read date; unverified: no live call was made, for want of a key). Alibaba Cloud
    # Model Studio's pay-as-you-go OpenAI-compatible endpoint. The pages round every window to "1M",
    # so the rows keep the harness catalog's exact figures.
    {
        # off-peak rate (22:00-08:00 Beijing, every day); the other hours cost double:
        # 2/8/0.2 CNY
        "model": "deepseek-v4.1-flash",
        "base_url": _DASHSCOPE,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(1.0, 4.0, cached=0.1),
    },
    {
        # https://www.qianwenai.com/models/kimi%2Fkimi-k3.2-flash (2026-12-31)
        "model": "kimi/kimi-k3.2-flash",
        "base_url": _DASHSCOPE,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(2.0, 8.0, cached=0.04),
    },
    {
        "model": "kimi/kimi-k3",
        "base_url": _DASHSCOPE,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _cny(20.0, 100.0, cached=2.0),
    },
    {
        "model": "kimi/kimi-k2.8-preview",
        "base_url": _DASHSCOPE,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _cny(6.5, 27.0, cached=1.7),
    },
    {
        # id, list price and input modalities from https://www.qianwenai.com/models/qwen4-max (read
        # 2026-11-16); explicit cache creation (¥12.5 for 5 minutes, ¥20 for an hour) is not stored
        "model": "qwen4-max",
        "base_url": _DASHSCOPE,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(10.0, 30.0, cached=0.5),
    },
    {
        "model": "qwen3.8-flash",
        "base_url": _DASHSCOPE,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(0.8, 2.7, cached=0.1),
    },
    {
        "model": "qwen3.8-max",
        "base_url": _DASHSCOPE,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(12.0, 36.0, cached=1.5),
    },
    {
        # list price for prompts up to 256K tokens; a limited-time 20% discount is not
        # recorded
        "model": "qwen3.7-plus",
        "base_url": _DASHSCOPE,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(2.0, 8.0, cached=0.4),
    },
    {
        "model": "ZHIPU/GLM-5.3-Flash",
        "base_url": _DASHSCOPE,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(0.8, 2.8, cached=0.23),
    },
    {
        # this row and the next two: ids exactly as Qianwen lists them, and CNY list prices, windows and
        # input modalities from https://www.qianwenai.com/models/<id> (read 2026-12-09; unverified: no
        # live call was made, for want of a key). Each page shows only Chat Completions examples, and
        # Qianwen turns thinking on with its own `enable_thinking` body field, which no MMSP client
        # sends, so these rows take openai-chat like the rest of the group
        "model": "glm-5.4",
        "base_url": _DASHSCOPE,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(8.0, 28.0, cached=2.0),
    },
    {
        "model": "MiniMax/MiniMax-M4",
        "base_url": _DASHSCOPE,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(5.0, 20.0, cached=0.3),
        # DashScope documents reasoning_effort low to max for this model, max the default
        # (help.aliyun.com model-studio deep-thinking, read 2026-12-13); it cannot turn thinking off
        "thinking_levels": [
            ThinkingLevel.LOW,
            ThinkingLevel.MEDIUM,
            ThinkingLevel.HIGH,
            ThinkingLevel.XHIGH,
            ThinkingLevel.MAX,
        ],
        "default_thinking_level": ThinkingLevel.MAX,
    },
    {
        "model": "stepfun/step-5",
        "base_url": _DASHSCOPE,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(7.0, 20.0, cached=0.7),
    },
    # --- Qwen Token Plan (7 rows; key QWEN_TOKEN_PLAN_API_KEY; ids, client and base URL from the
    # penguin-harness catalog, all seven on the plan's model list at
    # https://platform.qianwenai.com/docs/token-plan/personal/token-plan-personal-overview, and CNY
    # pay-as-you-go list prices and input modalities from https://www.qianwenai.com/models/<id>,
    # read 2026-10-24, the row added 2026-11-16 naming its sources and read date; unverified: no
    # live call was made, for want of a key). A subscription gateway billed in Credits that publishes
    # no per-token rate, so, as in the harness catalog, the rows carry each model's pay-as-you-go list
    # price, with the harness's exact windows where the pages round to "1M". The plan's limited-time
    # night discount on Qwen 3.8 Max and Flash is not recorded.
    {
        # off-peak rate (22:00-08:00 Beijing, every day) for this row and the next; the other
        # hours cost double: 2/8/0.2 CNY here, 9/27/0.9 CNY below
        "model": "deepseek-v4.1-flash",
        "base_url": _QWEN_TOKEN_PLAN,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(1.0, 4.0, cached=0.1),
    },
    {
        "model": "deepseek-v4-pro-0813",
        "base_url": _QWEN_TOKEN_PLAN,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(4.5, 13.5, cached=0.45),
    },
    {
        "model": "glm-5.3",
        "base_url": _QWEN_TOKEN_PLAN,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _cny(8.0, 28.0, cached=2.0),
    },
    {
        # id from the plan's model list, and the pay-as-you-go list price and input modalities from
        # https://www.qianwenai.com/models/qwen4-max, both read 2026-11-16
        "model": "qwen4-max",
        "base_url": _QWEN_TOKEN_PLAN,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(10.0, 30.0, cached=0.5),
    },
    {
        "model": "qwen3.8-flash",
        "base_url": _QWEN_TOKEN_PLAN,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(0.8, 2.7, cached=0.1),
    },
    {
        "model": "qwen3.8-max",
        "base_url": _QWEN_TOKEN_PLAN,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(12.0, 36.0, cached=1.5),
    },
    {
        # list price for prompts up to 256K tokens; a limited-time 20% discount is not
        # recorded
        "model": "qwen3.7-plus",
        "base_url": _QWEN_TOKEN_PLAN,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(2.0, 8.0, cached=0.4),
    },
    # --- Atlas Cloud (5 rows; key ATLASCLOUD_API_KEY; ids, client and base URL from the
    # penguin-harness catalog, USD prices, context windows and input modalities from the public
    # catalog API, https://api.atlascloud.ai/v1/models, and list prices from
    # https://www.atlascloud.ai/pricing/models, read 2026-10-24; unverified: no live call was made,
    # for want of a key)
    {
        "model": "deepseek-ai/deepseek-v4.1-flash",
        "base_url": _ATLASCLOUD,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.3, 1.2, cached=0.03),
    },
    {
        "model": "deepseek-ai/deepseek-v4-pro-0813",
        "base_url": _ATLASCLOUD,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(1.32, 3.96, cached=0.132),
    },
    {
        # list price; a 25% model discount bills 0.186/1.11375, and no cache-read price is
        # published
        "model": "qwen/qwen3.6-35b-a3b",
        "base_url": _ATLASCLOUD,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.248, 1.485),
    },
    {
        # https://www.atlascloud.ai/pricing/models (2026-12-31), this row and the next.
        # As on the direct route, the prompt rate is the 30-minute cache-write rate up to 272K input.
        "model": "openai/gpt-6.3-astra",
        "base_url": _ATLASCLOUD,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1050000,
        "pricing": _usd(10.0, 40.0, cached=0.4),
    },
    {
        "model": "zai-org/glm-5.4",
        "base_url": _ATLASCLOUD,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(1.4, 4.4, cached=0.26),
    },
    # --- Penguin Go (17 rows; key PENGUIN_GO_API_KEY; ids, context windows, image input and the
    # relay's list prices from the penguin-harness catalog, which carries the owner-confirmed relay
    # prices of 2026-10-14, read 2026-10-24, the eight rows added 2026-11-28 read that day; the
    # prices checked against the relay's own catalog, https://go.penguin.ooo/api/client/models,
    # read with a key 2026-12-15, which states one flat price per set and a row's list price in
    # `listPricing` where a promotion runs). Prism Shadow's MMSP relay, reached
    # through the mmsp client; it lists its models only to a key holder. The DeepSeek chat rows store
    # the off-peak rate, half the peak price billed in DeepSeek's weekday windows (Beijing
    # 9:00-12:00, 14:00-18:00).
    {
        # the relay's catalog price is Google's standard rate, the introductory half price having
        # ended 2026-11-30; on the next two rows it is still Google's introductory rate
        "model": "gemini-4-argon",
        "base_url": _PENGUIN_GO,
        "client": "mmsp",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(4.0, 20.0, cached=0.2),
    },
    {
        "model": "gemini-3.8-flash",
        "base_url": _PENGUIN_GO,
        "client": "mmsp",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.75, 3.75, cached=0.075),
    },
    {
        "model": "gemini-3.6-flash",
        "base_url": _PENGUIN_GO,
        "client": "mmsp",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.75, 3.75, cached=0.075),
    },
    {
        "model": "gemini-4-hydrogen",
        "base_url": _PENGUIN_GO,
        "client": "mmsp",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(1.5, 7.5, cached=0.075),
    },
    {
        "model": "gemini-3.5-flash-lite",
        "base_url": _PENGUIN_GO,
        "client": "mmsp",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.3, 2.5, cached=0.03),
    },
    {
        "model": "gemini-3.1-flash-lite",
        "base_url": _PENGUIN_GO,
        "client": "mmsp",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.25, 1.5, cached=0.025),
    },
    {
        "model": "gemini-3.1-pro-preview",
        "base_url": _PENGUIN_GO,
        "client": "mmsp",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(2.0, 12.0, cached=0.2),
    },
    {
        "model": "deepseek-flash",
        "base_url": _PENGUIN_GO,
        "client": "mmsp",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(1.0, 4.0, cached=0.02),
    },
    {
        # id, context window, image input and peak list price (¥2 input, ¥8 output, ¥0.04 cache
        # read) from the relay's catalog, read with a key 2026-12-16, stored at the off-peak half
        # like the row above; its running 40% discount is not recorded
        "model": "deepseek-v4.1-flash-1017",
        "base_url": _PENGUIN_GO,
        "client": "mmsp",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(1.0, 4.0, cached=0.02),
    },
    {
        "model": "deepseek-v4-pro",
        "base_url": _PENGUIN_GO,
        "client": "mmsp",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(4.5, 13.5, cached=0.15),
    },
    {
        # $1.50 input, $7.50 text output and thinking, $30 image output
        "model": "gemini-nano-banana-2.1",
        "base_url": _PENGUIN_GO,
        "client": "mmsp",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Image"],
        "context_window": 131072,
        "pricing": _usd(1.5, 7.5, image={"response": 30.0}),
    },
    {
        # Google's prices by modality, as on the gemini-official row: $1.50 input, $9 text output and
        # thinking, $12 video output; the relay's catalog states one flat $12 output rate, which
        # cannot say the split (owner decision 2026-12-16); context window from the relay's catalog
        "model": "gemini-omni-1.2-flash",
        "base_url": _PENGUIN_GO,
        "client": "mmsp",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Video"],
        "context_window": 131072,
        "pricing": _usd(1.5, 9.0, video={"response": 12.0}),
    },
    {
        # the relay's catalog bills a cache hit at 0, on this row and the next
        "model": "gemini-3.8-flash-tts",
        "base_url": _PENGUIN_GO,
        "client": "mmsp",
        "input_modalities": ["Text"],
        "output_modalities": ["Audio"],
        "pricing": _usd(0.5, None, cached=0.0, audio={"response": 9.0}),
    },
    {
        # the relay counts the billed characters as text prompt tokens, and the billed audio seconds on the
        # next row as audio prompt tokens
        "model": "deepseek-tts",
        "base_url": _PENGUIN_GO,
        "client": "mmsp",
        "input_modalities": ["Text"],
        "output_modalities": ["Audio"],
        "pricing": _cny(300.0, None, cached=0.0, audio={"response": 0.0}),
    },
    {
        "model": "deepseek-asr",
        "base_url": _PENGUIN_GO,
        "client": "mmsp",
        "input_modalities": ["Audio"],
        "output_modalities": ["Text"],
        "pricing": _cny(None, 0.0, audio={"prompt": 216.666667}),
    },
    {
        # the relay counts one response tool call for each ¥0.005 search or fetch that returned a result
        "model": "deepseek-search",
        "base_url": _PENGUIN_GO,
        "client": "mmsp",
        "input_modalities": ["Text"],
        "output_modalities": ["Web"],
        "pricing": _cny(0.0, None, tool=0.005),
    },
    {
        "model": "deepseek-fetch",
        "base_url": _PENGUIN_GO,
        "client": "mmsp",
        "input_modalities": ["Text"],
        "output_modalities": ["Web"],
        "pricing": _cny(0.0, None, tool=0.005),
    },
    # --- ModelScope API-Inference (3 rows; key MODELSCOPE_API_KEY, the account's access token; ids,
    # client and base URL from the penguin-harness catalog, all three listed by the public
    # https://api-inference.modelscope.cn/v1/models, and context windows and image input from each
    # model's card through the public model API, https://www.modelscope.cn/api/v1/models/<id>, read
    # 2026-10-24; unverified: no live call was made, for want of a key). The windows are the cards'
    # native lengths. API-Inference is free within the limits ModelScope sets
    # (https://www.modelscope.cn/docs/model-service/API-Inference/limits, read 2026-11-28), so the
    # rows store 0.
    {
        # the card states contexts of up to one million tokens
        "model": "deepseek-ai/DeepSeek-V4.1-Flash",
        "base_url": _MODELSCOPE,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.0, 0.0),
    },
    {
        "model": "Qwen/Qwen3.8-27B",
        "base_url": _MODELSCOPE,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.0, 0.0),
    },
    {
        "model": "Qwen/Qwen3.8-Flash-Next",
        "base_url": _MODELSCOPE,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.0, 0.0),
    },
    # --- vLLM (8 rows; key VLLM_API_KEY, only when the server is started with one; ids, native
    # context windows and image input from the penguin-harness catalog, which reads them from
    # https://recipes.vllm.ai/, read 2026-10-24; unverified: no server was called). Self-hosted: the
    # rows use the openai-chat-vllm-adapter client at http://127.0.0.1:8000/v1, where `vllm serve`
    # answers by default and the client's own default endpoint. A local server bills no one per
    # token, so every row is priced at zero.
    {
        "model": "deepseek-ai/DeepSeek-V4-Flash",
        "base_url": _VLLM_LOCAL,
        "client": "openai-chat-vllm-adapter",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.0, 0.0),
    },
    {
        "model": "deepseek-ai/DeepSeek-V4-Flash-Vision-Exp",
        "base_url": _VLLM_LOCAL,
        "client": "openai-chat-vllm-adapter",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.0, 0.0),
    },
    {
        "model": "deepseek-ai/DeepSeek-V4-Pro",
        "base_url": _VLLM_LOCAL,
        "client": "openai-chat-vllm-adapter",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.0, 0.0),
    },
    {
        "model": "Qwen/Qwen3.5-0.8B",
        "base_url": _VLLM_LOCAL,
        "client": "openai-chat-vllm-adapter",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.0, 0.0),
    },
    {
        "model": "Qwen/Qwen3.5-9B",
        "base_url": _VLLM_LOCAL,
        "client": "openai-chat-vllm-adapter",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.0, 0.0),
    },
    {
        "model": "Qwen/Qwen3.6-35B-A3B",
        "base_url": _VLLM_LOCAL,
        "client": "openai-chat-vllm-adapter",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.0, 0.0),
    },
    {
        "model": "Qwen/Qwen3.8-27B",
        "base_url": _VLLM_LOCAL,
        "client": "openai-chat-vllm-adapter",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.0, 0.0),
    },
    {
        "model": "Qwen/Qwen3.8-Flash-Next",
        "base_url": _VLLM_LOCAL,
        "client": "openai-chat-vllm-adapter",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
        "pricing": _usd(0.0, 0.0),
    },
]


def _convert_pricing(pricing: ModelPricing, currency: Currency) -> ModelPricing:
    def convert(prices: ModalityPrices) -> ModalityPrices:
        if currency == "USD":
            return dict(prices)  # type: ignore[return-value]
        return {  # type: ignore[return-value]
            m: round(v * _CNY_PER_USD, _TOOL_DIGITS if m == "tool" else _PRICE_DIGITS) for m, v in prices.items()
        }

    converted: ModelPricing = {
        "currency": currency,
        "prompt_tokens": convert(pricing["prompt_tokens"]),
        "response_tokens": convert(pricing["response_tokens"]),
    }
    if "cached_tokens" in pricing:
        converted["cached_tokens"] = convert(pricing["cached_tokens"])
    return converted


def list_supported_models(currency: Currency = "USD") -> list[SupportedModel]:
    """List supported models with base URL, client, modalities, context window, pricing, and thinking levels.

    Covers the official vendor endpoints plus OpenRouter, SiliconFlow, Google Vertex AI, Amazon
    Bedrock, TokenDance, OpenCode Go, Fireworks AI, DashScope, Qwen Token Plan, Atlas Cloud,
    Penguin Go, ModelScope and a local vLLM server; ``client`` is the ``client_type`` token that
    routes the model to its protocol client. Every entry is priced by modality in three sets
    (prompt_tokens, response_tokens and the optional cached_tokens; see ``ModelPricing``), stored
    in USD and converted to ``currency`` at 7 CNY/USD on request; ``SupportedModel`` says which
    price each platform's rows store, and ``compute_cost`` prices a turn. Each row's
    ``thinking`` comes from its client, or from the levels the row states (MMSP-RFC-0014).
    """
    entries: list[SupportedModel] = []
    for entry in _SUPPORTED_MODELS:
        copied = dict(entry)
        copied["input_modalities"] = list(entry["input_modalities"])
        copied["output_modalities"] = list(entry["output_modalities"])
        copied["pricing"] = _convert_pricing(entry["pricing"], currency)
        copied.pop("thinking_levels", None)
        copied.pop("default_thinking_level", None)
        thinking = stated_thinking_info(
            entry["model"],
            entry["client"],
            {"levels": entry.get("thinking_levels"), "default": entry.get("default_thinking_level")},
        )
        if thinking is not None:
            copied["thinking"] = thinking
        entries.append(copied)
    return entries


def stated_thinking_levels(model: str, base_url: str, client: str) -> list[ThinkingLevel] | None:
    """
    The thinking levels the registry row of this model, endpoint and client states: [] for a row that
    states none, None where no row matches. The openai-chat client sends a level only where a row lists it,
    so a catalog endpoint never gets a ``reasoning_effort`` it was not verified to take (MMSP-RFC-0014 §3.6).
    """
    endpoint = base_url.rstrip("/")
    row = next(
        (
            entry
            for entry in _SUPPORTED_MODELS
            if entry["model"] == model and entry["client"] == client and entry["base_url"].rstrip("/") == endpoint
        ),
        None,
    )
    return None if row is None else list(row.get("thinking_levels") or [])
