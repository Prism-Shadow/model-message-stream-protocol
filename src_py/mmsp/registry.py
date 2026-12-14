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

from .client_thinking import thinking_fields_for
from .types import ThinkingLevel


# "Embed" is an embedding vector, and "Web" the pages a web tool answers with (`webtool.done`)
Modality = Literal["Text", "Image", "Video", "Audio", "Embed", "Web"]
Currency = Literal["USD", "CNY"]


class ModelPricing(TypedDict):
    """Prices per million tokens for MMSP's usage buckets.

    Keys mirror ``usage_metadata``: ``cached_tokens`` (cache-hit price, absent when the
    platform publishes none), ``prompt_tokens`` (non-cached input), and ``response_tokens`` (the
    output price). Thinking has no price of its own: a turn's ``thoughts_tokens`` are output,
    billed at ``response_tokens``.
    Values are in the currency requested from ``list_supported_models``.
    """

    currency: Currency
    prompt_tokens: float
    response_tokens: float
    cached_tokens: NotRequired[float]


class SupportedModel(TypedDict):
    """One supported model entry.

    (model, base_url, client) maps directly onto the AutoLLMClient constructor:
    ``AutoLLMClient(model=entry["model"], base_url=entry["base_url"], client_type=entry["client"])``.
    Modalities describe what is usable through that client; ``context_window`` and
    ``pricing`` are omitted where the platform publishes no authoritative value.

    ``pricing`` is the standing price the row's platform publishes, which is not always the
    model vendor's list price. A vendor's own endpoint stores its list price. A gateway stores
    the rate it bills, which can be lower: the TokenDance rows store the catalog's ``items``
    rate, below the ``reference`` price it shows beside some models. A subscription gateway
    stores what a request draws from the plan's allowance, and a self-hosted server zero. A price
    tiered by prompt length stores its first tier, and a price by time of day its off-peak rate.
    A running promotion is not recorded: applying one is the consumer's job.

    The thinking fields come from the row's client (``thinking_levels_for``, MMSP-RFC-0014) and are all
    omitted where it sends no thinking parameter or the same one for every level. ``thinking_levels`` are
    the levels that send distinct thinking parameters to the model, from lowest to highest.
    ``default_thinking_level`` is the level its vendor documents for a request without ``thinking_level``,
    else the median of the listed levels (§3.3). ``thinking_can_disable`` says whether ``none`` is listed
    and turns thinking off; where it is False, a listed ``none`` only asks for the least thinking, and a
    consumer labels it so. ``thinking_omitted_by_default`` marks an openai-chat row: a request without a
    level sends no ``reasoning_effort`` and leaves the level to the endpoint, the choice to offer by
    default beside the levels; ``default_thinking_level`` is then the level the endpoint documents for
    that, where it does.

    A row sets ``thinking_levels`` itself only for a model that never reasons, a gateway that treats the
    levels otherwise, or an openai-chat endpoint, with a comment saying why, and only to a subset of what
    its client derives. An openai-chat row lists levels only where its endpoint is verified to take
    ``reasoning_effort``, and may set ``default_thinking_level`` to the one the endpoint documents.
    """

    model: str
    base_url: str
    client: str
    input_modalities: list[Modality]
    output_modalities: list[Modality]
    context_window: NotRequired[int]
    pricing: NotRequired[ModelPricing]
    thinking_levels: NotRequired[list[ThinkingLevel]]
    default_thinking_level: NotRequired[ThinkingLevel]
    thinking_can_disable: NotRequired[bool]
    thinking_omitted_by_default: NotRequired[Literal[True]]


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


def _usd(prompt: float, output: float, cached: float | None = None) -> ModelPricing:
    pricing: ModelPricing = {
        "currency": "USD",
        "prompt_tokens": prompt,
        "response_tokens": output,
    }
    if cached is not None:
        pricing["cached_tokens"] = cached
    return pricing


def _cny(prompt: float, output: float, cached: float | None = None) -> ModelPricing:
    """Declare a CNY-denominated price; storage stays USD (converted at 7 CNY/USD)."""

    def rate(value: float) -> float:
        return round(value / _CNY_PER_USD, 6)

    return _usd(rate(prompt), rate(output), rate(cached) if cached is not None else None)


# Prices in USD per million tokens (CNY prices pre-converted at 7 CNY/USD). Each platform's
# section opens with one header, `--- <platform> (<rows>; <key>; <sources>, read <date>)`, then
# its notes. Gateway rows list only the input modalities their client can send: the
# OpenAI-protocol clients carry text and images, not video, and audio only to a transcription.
_SUPPORTED_MODELS: list[SupportedModel] = [
    # --- Official vendor endpoints (70 rows; each vendor's own key variable; list prices from each
    # vendor's pricing page, the rows added 2026-10-24 naming their page and read date)
    {
        # aistudio.google.com/docs/pricing and aistudio.google.com/docs/models/gemini-4-neon
        # (read 2026-11-19)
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
        "pricing": _usd(0.25, 1.5, cached=0.025),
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
        "pricing": _usd(0.5, 3.0, cached=0.05),
    },
    {
        # aistudio.google.com/docs/pricing and aistudio.google.com/docs/models/gemini-nano-banana-3
        # (read 2026-12-09): $1.50 input, $30.00 image output; thinking is billed as output, at $30.00,
        # although the page lists text output and thoughts at $7.50
        "model": "gemini-nano-banana-3",
        "base_url": _GOOGLE,
        "client": "google-official",
        "input_modalities": ["Text", "Image", "Video"],
        "output_modalities": ["Image"],
        "context_window": 131072,
        "pricing": _usd(1.5, 30.0),
    },
    {
        # aistudio.google.com/docs/pricing and aistudio.google.com/docs/models/gemini-nano-banana-2.1
        # (read 2026-11-19): $1.50 input, $30.00 image output; thinking is billed as output, at $30.00,
        # although the page lists text output and thoughts at $7.50
        "model": "gemini-nano-banana-2.1",
        "base_url": _GOOGLE,
        "client": "google-official",
        "input_modalities": ["Text", "Image", "Video"],
        "output_modalities": ["Image"],
        "context_window": 131072,
        "pricing": _usd(1.5, 30.0),
    },
    {
        "model": "gemini-3.1-flash-lite-image",
        "base_url": _GOOGLE,
        "client": "google-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Image"],
    },
    {
        "model": "gemini-3.1-flash-image",
        "base_url": _GOOGLE,
        "client": "google-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Image"],
    },
    {
        "model": "gemini-3.8-flash-tts",
        "base_url": _GOOGLE,
        "client": "google-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Audio"],
    },
    {
        "model": "gemini-3.8-flash-lite-tts",
        "base_url": _GOOGLE,
        "client": "google-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Audio"],
    },
    {
        # the video is billed per output token (5,792 a second at the default 720p, ~$0.70 for the default
        # 10 s); thinking is billed as output, at $12, although the page lists text output at $9; context
        # window = input token limit (pricing page and model page, read 2026-11-06)
        "model": "gemini-omni-1.2-flash",
        "base_url": _GOOGLE,
        "client": "google-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Video"],
        "context_window": 131072,
        "pricing": _usd(1.5, 12.0),
    },
    {
        "model": "gemini-embedding-2",
        "base_url": _GOOGLE,
        "client": "google-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Embed"],
    },
    {
        # cache reads are 2.5% of the input price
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
        # million text input tokens, $1.25 cached, $30 per million image output tokens; openai-image
        # sends no input image, which bills $8
        "model": "gpt-image-2.6-sunburst",
        "base_url": _OPENAI,
        "client": "openai-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Image"],
        "pricing": _usd(5.0, 30.0, cached=1.25),
    },
    {
        # developers.openai.com/api/docs/models/gpt-image-2.6-flare (read 2026-11-19): $5 per
        # million text input tokens, $1.25 cached, $30 per million image output tokens; openai-image
        # sends no input image, which bills $8
        "model": "gpt-image-2.6-flare",
        "base_url": _OPENAI,
        "client": "openai-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Image"],
        "pricing": _usd(5.0, 30.0, cached=1.25),
    },
    {
        # developers.openai.com/api/docs/models/gpt-image-2.5-sunburst (read 2026-11-19): $5 per
        # million text input tokens, $1.25 cached, $30 per million image output tokens; openai-image
        # sends no input image, which bills $8
        "model": "gpt-image-2.5-sunburst",
        "base_url": _OPENAI,
        "client": "openai-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Image"],
        "pricing": _usd(5.0, 30.0, cached=1.25),
    },
    {
        # developers.openai.com/api/docs/models/gpt-image-2.5-flare (read 2026-11-04): $5 per million
        # text input tokens, $1.25 cached, $30 per million image output tokens; openai-image sends no
        # input image, which bills $8
        "model": "gpt-image-2.5-flare",
        "base_url": _OPENAI,
        "client": "openai-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Image"],
        "pricing": _usd(5.0, 30.0, cached=1.25),
    },
    {
        # developers.openai.com/api/docs/models/gpt-transcribe (read 2026-11-19): $0.0045 per minute
        # of audio ($0.000075 a second), and openai-transcription counts the audio's seconds (rounded
        # up) as prompt tokens, so $75 per million
        "model": "gpt-transcribe",
        "base_url": _OPENAI,
        "client": "openai-official",
        "input_modalities": ["Audio"],
        "output_modalities": ["Text"],
        "pricing": _usd(75.0, 0.0),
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
        # DeepSeek-V4.1-Flash-1017 (api-docs.deepseek.com/zh-cn/quick_start/pricing, read
        # 2026-11-10)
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
        # billed only with results and a fetch only with the page's Markdown; a billed request
        # counts as 1,000 prompt tokens, so ¥5 per million
        "model": "deepseek-search",
        "base_url": _DEEPSEEK,
        "client": "deepseek-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Web"],
        "pricing": _cny(5.0, 0.0),
    },
    {
        "model": "deepseek-fetch",
        "base_url": _DEEPSEEK,
        "client": "deepseek-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Web"],
        "pricing": _cny(5.0, 0.0),
    },
    {
        # ¥3 per 10,000 billed characters, a Han character counting two (api-docs.deepseek.com/zh-cn/
        # guides/tts, read 2026-11-16); prompt tokens are the characters billed, so ¥300 per million.
        # The limited-time 50% discount (¥1.5) is not stored
        "model": "deepseek-tts",
        "base_url": _DEEPSEEK,
        "client": "deepseek-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Audio"],
        "pricing": _cny(300.0, 0.0),
    },
    {
        # ¥0.78 per hour of audio, billed by the second, a fraction rounded up (api-docs.deepseek.com/
        # zh-cn/guides/asr, read 2026-11-16); prompt tokens are the seconds, so ¥216.67 per million.
        # The limited-time 50% discount (¥0.39) is not stored
        "model": "deepseek-asr",
        "base_url": _DEEPSEEK,
        "client": "deepseek-official",
        "input_modalities": ["Audio"],
        "output_modalities": ["Text"],
        "pricing": _cny(216.666667, 0.0),
    },
    # --- Jina (2 rows; key JINA_API_KEY; Search on https://s.jina.ai and Reader on https://r.jina.ai,
    # the token price from Jina's models API https://api.jina.ai/v1/models, read 2026-11-02). The API
    # lists $0.05 per million tokens for Jina's models, and the client counts the tokens Jina bills as
    # prompt tokens: a flat 10,000 for a search, the page's tokens for a read.
    {
        "model": "jina-search",
        "base_url": _JINA_SEARCH,
        "client": "jina-webtool",
        "input_modalities": ["Text"],
        "output_modalities": ["Web"],
        "pricing": _usd(0.05, 0.0),
    },
    {
        "model": "jina-fetch",
        "base_url": _JINA_READER,
        "client": "jina-webtool",
        "input_modalities": ["Text"],
        "output_modalities": ["Web"],
        "pricing": _usd(0.05, 0.0),
    },
    # --- OpenRouter (146 rows; key OPENROUTER_API_KEY; USD prices, context windows and modalities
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
        # $0.02 per image, $0.035 for the high_resolution variant (its /api/v1/images/models
        # endpoints list, read 2026-11-16), not a price per token: the stored rate is the image_output
        # price the models API quotes, which comes to about $0.02 for a 1K image (4,096 completion
        # tokens) and four times that for a 2K one (16,384)
        "model": "bytedance-seed/seedream-5-5",
        "base_url": _OPENROUTER,
        "client": "openai-image",
        "input_modalities": ["Text"],
        "output_modalities": ["Image"],
        "pricing": _usd(0.0, 4.790419),
    },
    {
        # $0.018 per image whatever its size (the model page and /api/v1/images/models, read
        # 2026-11-04), not a price per token: the stored rate is the image_output price the models API
        # quotes, which comes to about $0.018 for a 1K image (4,096 completion tokens) and four times
        # that for a 2K one (16,384)
        "model": "bytedance-seed/seedream-5-0-flash",
        "base_url": _OPENROUTER,
        "client": "openai-image",
        "input_modalities": ["Text"],
        "output_modalities": ["Image"],
        "pricing": _usd(0.0, 4.311377),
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
        # the quoted OpenInference endpoint (fp4), no discount; DeepSeek serves none for this id
        "model": "deepseek/deepseek-v4.1-flash",
        "base_url": _OPENROUTER,
        "client": "deepseek-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.02, 1.0, cached=0.015),
    },
    {
        # DeepSeek's own endpoint; its weekday peak hours (UTC 01:00-04:00, 06:00-10:00) cost double
        "model": "deepseek/deepseek-v4.1-flash-1017",
        "base_url": _OPENROUTER,
        "client": "deepseek-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.15, 0.6, cached=0.003),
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
        # prompt tokens are the input's UTF-8 bytes, $10 per million; the endpoint runs an 80% launch
        # discount ($2, the API's 0.000002 with discount 0.8, read 2026-11-04)
        "model": "fish-audio/drama-3",
        "base_url": _OPENROUTER,
        "client": "openai-speech",
        "input_modalities": ["Text"],
        "output_modalities": ["Audio"],
        "pricing": _usd(10.0, 0.0),
    },
    {
        # prompt tokens are the audio's seconds, rounded up: $0.0001 a second (read 2026-11-04)
        "model": "fish-audio/transcribe-1",
        "base_url": _OPENROUTER,
        "client": "openai-transcription",
        "input_modalities": ["Audio"],
        "output_modalities": ["Text"],
        "pricing": _usd(100.0, 0.0),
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
        "input_modalities": ["Text"],
        "output_modalities": ["Image"],
        "pricing": _usd(1.5, 30.0),
    },
    {
        # $1.50 per 1M input tokens and $30.00 per 1M image_output tokens on /api/v1/images
        # (openrouter.ai/api/v1/models/google/gemini-nano-banana-2.1/endpoints, read 2026-11-19)
        "model": "google/gemini-nano-banana-2.1",
        "base_url": _OPENROUTER,
        "client": "openai-image",
        "input_modalities": ["Text"],
        "output_modalities": ["Image"],
        "pricing": _usd(1.5, 30.0),
    },
    {
        # billed by audio output tokens ($9 per 1M, $0.50 text input; read 2026-11-19), which the
        # raw-audio /api/v1/audio/speech response does not report, so pricing is omitted like on the
        # official Google TTS rows
        "model": "google/gemini-3.8-flash-tts",
        "base_url": _OPENROUTER,
        "client": "openai-speech",
        "input_modalities": ["Text"],
        "output_modalities": ["Audio"],
    },
    {
        # billed by audio output tokens ($6 per 1M, $0.50 text input; read 2026-11-19), omitted like
        # on the official Google TTS rows
        "model": "google/gemini-3.8-flash-lite-tts",
        "base_url": _OPENROUTER,
        "client": "openai-speech",
        "input_modalities": ["Text"],
        "output_modalities": ["Audio"],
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
        # the quoted InferenceNet endpoint (fp4), no discount; Moonshot AI's own bills $3 input, $15
        # output, $0.30 cache read
        "model": "moonshotai/kimi-k3",
        "base_url": _OPENROUTER,
        "client": "moonshot-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.239, 10.8, cached=0.21),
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
        # $5 per 1M text input tokens and $30 per 1M image_output tokens on /api/v1/images
        # (openrouter.ai/api/v1/images/models, read 2026-11-19)
        "model": "openai/gpt-image-2.6-sunburst",
        "base_url": _OPENROUTER,
        "client": "openai-image",
        "input_modalities": ["Text"],
        "output_modalities": ["Image"],
        "pricing": _usd(5.0, 30.0),
    },
    {
        "model": "openai/gpt-image-2.6-flare",
        "base_url": _OPENROUTER,
        "client": "openai-image",
        "input_modalities": ["Text"],
        "output_modalities": ["Image"],
        "pricing": _usd(5.0, 30.0),
    },
    {
        "model": "openai/gpt-image-2.5-sunburst",
        "base_url": _OPENROUTER,
        "client": "openai-image",
        "input_modalities": ["Text"],
        "output_modalities": ["Image"],
        "pricing": _usd(5.0, 30.0),
    },
    {
        "model": "openai/gpt-image-2.5-flare",
        "base_url": _OPENROUTER,
        "client": "openai-image",
        "input_modalities": ["Text"],
        "output_modalities": ["Image"],
        "pricing": _usd(5.0, 30.0),
    },
    {
        # prompt tokens are the audio's seconds, rounded up: $0.000075 a second ($0.0045 a minute;
        # openrouter.ai/api/v1/audio/models, read 2026-11-19)
        "model": "openai/gpt-transcribe",
        "base_url": _OPENROUTER,
        "client": "openai-transcription",
        "input_modalities": ["Audio"],
        "output_modalities": ["Text"],
        "pricing": _usd(75.0, 0.0),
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
        # web search is billed on top, at $5 per 1,000 requests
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
        # web search is billed on top, at $5 per 1,000 requests
        "model": "perplexity/sonar-reasoning-pro",
        "base_url": _OPENROUTER,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 128000,
        "pricing": _usd(2.0, 8.0),
    },
    {
        # web search is billed on top, at $5 per 1,000 requests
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
        # the quoted Wafer endpoint, no discount; Z.AI's own bills $1.4 input, $4.4 output, $0.26
        # cache read
        "model": "z-ai/glm-5.2",
        "base_url": _OPENROUTER,
        "client": "zai-official",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.0341, 7.0, cached=0.033),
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
    # --- SiliconFlow (14 rows; key SILICONFLOW_API_KEY; CNY list prices from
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
        # the pricing page's chat table does not list embedding models
        "model": "Qwen/Qwen3-Embedding-8B",
        "base_url": _SILICONFLOW,
        "client": "openai-embedding",
        "input_modalities": ["Text"],
        "output_modalities": ["Embed"],
        "context_window": 32768,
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
        # text and image output are billed apart ($3 and $60 per 1M), which one output rate
        # cannot carry
        "model": "gemini-3.1-flash-image",
        "base_url": _VERTEX,
        "client": "google-genai",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Image"],
    },
    {
        "model": "gemini-3.8-flash-tts",
        "base_url": _VERTEX,
        "client": "google-genai",
        "input_modalities": ["Text"],
        "output_modalities": ["Audio"],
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
    # --- TokenDance (70 rows; key TOKENDANCE_API_KEY; CNY prices at the `items` rate of the public
    # catalog https://tokendance.space/portal/api/models/all, read 2026-10-24, the rows added
    # 2026-11-16 and later naming their read date). The `items` rate is what TokenDance bills, below
    # the `reference` price the catalog shows beside some models. Each row's client speaks a
    # protocol the catalog lists for the model, and its price is that protocol's, at the lowest tier
    # where the catalog tiers it by prompt length. The two web tool rows near the end bill ¥0.005
    # per request (TokenDance's console, read 2026-11-02), stored as ¥5 per million prompt tokens,
    # 1,000 per request that returned a result; the image row after them bills by the image.
    {
        # weekday peak rates (09:00-12:00, 14:00-18:00 Beijing) are double on this row and the
        # next. This one takes the gateway's Messages path, the catalog pricing Responses for it
        # not at all; the next takes Responses through openai-responses
        "model": "deepseek-v4.1-flash-1017",
        "base_url": _TOKENDANCE_ANTHROPIC,
        "client": "ant-messages",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(0.8, 3.2, cached=0.016),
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
        # the catalog prices this model on Chat Completions and Messages (2.1/8.4 CNY below 512K
        # input tokens) but not on the Responses protocol minimax-official speaks
        "model": "minimax-m3",
        "base_url": _TOKENDANCE,
        "client": "minimax-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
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
        # read 2026-12-09
        "model": "glm-5.4",
        "base_url": _TOKENDANCE,
        "client": "zai-official",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(8.0, 28.0, cached=2.0),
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
        "pricing": _cny(5.0, 0.0),
    },
    {
        "model": "deepseek-fetch",
        "base_url": _TOKENDANCE_DEEPSEEK,
        "client": "deepseek-webtool",
        "input_modalities": ["Text"],
        "output_modalities": ["Web"],
        "pricing": _cny(5.0, 0.0),
    },
    {
        # ¥0.00011 per second of audio (the catalog's items rate, below reference ¥0.00022; read
        # 2026-11-19); prompt tokens are the audio's seconds (rounded up), so ¥110 per million
        "model": "deepseek-asr",
        "base_url": _TOKENDANCE_DEEPSEEK,
        "client": "deepseek-transcription",
        "input_modalities": ["Audio"],
        "output_modalities": ["Text"],
        "pricing": _cny(110.0, 0.0),
    },
    {
        # ¥0.22 per image (the catalog's items rate, read 2026-11-04), not a price per token: stored
        # over the 16,384 output tokens of a 2048x2048 image, the smallest square TokenDance takes and
        # its default; a larger image bills the same ¥0.22 over more tokens
        "model": "seedream-5.0-lite",
        "base_url": _TOKENDANCE,
        "client": "openai-image",
        "input_modalities": ["Text"],
        "output_modalities": ["Image"],
        "pricing": _cny(0.0, 13.427734),
    },
    # --- OpenCode Go (28 rows; key OPENCODE_API_KEY; ids and each row's protocol from the endpoints
    # table of https://opencode.ai/v2/docs/console/go/, USD per-token rates from its usage-limits
    # table, and context windows and input modalities from models.dev's `opencode-go` provider
    # (https://models.dev/api.json), all read 2026-10-24; unverified: no live call was made, for
    # want of a key). A subscription gateway: a rate is what a request draws from the Go ($10) or
    # Go Plus ($40) monthly allowance, the same on both plans. Rows on the Messages protocol, like
    # the vendors' own rows, keep the input rate in the prompt bucket; the docs price their cache
    # writes apart.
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
        "model": "longcat-2.0",
        "base_url": _OPENCODE_GO,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.3, 1.2, cached=0.006),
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
        # off-peak rate for this row and the next; weekday peak hours (UTC 01:00-04:00,
        # 06:00-10:00) cost double, and both need the Global region in the workspace's privacy
        # settings
        "model": "deepseek-v4.1-flash",
        "base_url": _OPENCODE_GO,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _usd(0.15, 0.6, cached=0.003),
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
    # --- Fireworks AI (13 rows; key FIREWORKS_API_KEY; ids, client and base URL from the
    # penguin-harness catalog, and USD serverless prices, context windows and image input from each
    # model's page at https://fireworks.ai/models/<owner>/<slug>, read 2026-10-24; unverified: no
    # live call was made, for want of a key). The pages show a 1,048,576-token window as "1040k"
    # beside the exact figure in their FAQ, so a bare "1040k" is recorded as 1048576. Six of the
    # models are on-demand only on the read date and their pages list no serverless price; those
    # rows carry the harness catalog's price.
    {
        "model": "accounts/fireworks/models/deepseek-v4p1-flash",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(0.3, 1.2, cached=0.006),
        # Fireworks documents reasoning_effort for this model (docs.fireworks.ai chat completions, read
        # 2026-12-13). DeepSeek V4.1: none turns thinking off, medium and xhigh run as high; high is
        # the default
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
        # the page also lists audio input, which openai-chat does not send
        "model": "accounts/fireworks/models/inkling",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(1.0, 4.05, cached=0.17),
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
        # the page serves a 512K window, below the model's native 1,048,576 (512,000 on
        # models.dev; the harness has 524,288), and takes no image input
        "model": "accounts/fireworks/models/minimax-m3",
        "base_url": _FIREWORKS,
        "client": "openai-chat",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 512000,
        "pricing": _usd(0.3, 1.2, cached=0.06),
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
    # --- DashScope (11 rows; key DASHSCOPE_API_KEY; ids, client and base URL from the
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
    # --- Atlas Cloud (3 rows; key ATLASCLOUD_API_KEY; ids, client and base URL from the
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
    # --- Penguin Go (8 rows; key PENGUIN_GO_API_KEY; ids, context windows, image input and the
    # relay's list prices from the penguin-harness catalog, which carries the owner-confirmed relay
    # prices of 2026-10-14, read 2026-10-24; unverified: no live call was made, for want of a key).
    # Prism Shadow's MMSP relay, reached through the mmsp client; it lists its models only to a key
    # holder. The DeepSeek rows store the off-peak rate, half the peak price billed in DeepSeek's
    # weekday windows (Beijing 9:00-12:00, 14:00-18:00).
    {
        # the relay's list price for this row and the next two is Google's introductory rate
        "model": "gemini-4-argon",
        "base_url": _PENGUIN_GO,
        "client": "mmsp",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1048576,
        "pricing": _usd(2.0, 10.0, cached=0.1),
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
        "model": "deepseek-v4-pro",
        "base_url": _PENGUIN_GO,
        "client": "mmsp",
        "input_modalities": ["Text"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
        "pricing": _cny(4.5, 13.5, cached=0.15),
    },
    # --- ModelScope API-Inference (3 rows; key MODELSCOPE_API_KEY, the account's access token; ids,
    # client and base URL from the penguin-harness catalog, all three listed by the public
    # https://api-inference.modelscope.cn/v1/models, and context windows and image input from each
    # model's card through the public model API, https://www.modelscope.cn/api/v1/models/<id>, read
    # 2026-10-24; unverified: no live call was made, for want of a key). The windows are the cards'
    # native lengths. ModelScope publishes no per-token price for API-Inference, so the rows carry
    # none.
    {
        # the card states contexts of up to one million tokens
        "model": "deepseek-ai/DeepSeek-V4.1-Flash",
        "base_url": _MODELSCOPE,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 1000000,
    },
    {
        "model": "Qwen/Qwen3.8-27B",
        "base_url": _MODELSCOPE,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
    },
    {
        "model": "Qwen/Qwen3.8-Flash-Next",
        "base_url": _MODELSCOPE,
        "client": "openai-responses",
        "input_modalities": ["Text", "Image"],
        "output_modalities": ["Text"],
        "context_window": 262144,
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
    if currency == "USD":
        return dict(pricing)

    converted: ModelPricing = {
        "currency": "CNY",
        "prompt_tokens": 0.0,
        "response_tokens": 0.0,
    }
    for key in ("prompt_tokens", "response_tokens", "cached_tokens"):
        if key in pricing:
            converted[key] = round(pricing[key] * _CNY_PER_USD, 6)
    return converted


def list_supported_models(currency: Currency = "USD") -> list[SupportedModel]:
    """List supported models with base URL, client, modalities, context window, pricing, and thinking levels.

    Covers the official vendor endpoints plus OpenRouter, SiliconFlow, Google Vertex AI, Amazon
    Bedrock, TokenDance, OpenCode Go, Fireworks AI, DashScope, Qwen Token Plan, Atlas Cloud,
    Penguin Go, ModelScope and a local vLLM server; ``client`` is the ``client_type`` token that
    routes the model to its protocol client. Prices are per million tokens for MMSP's usage
    buckets (cached_tokens, prompt_tokens, response_tokens; thoughts_tokens are billed at the
    response_tokens price), stored in USD and converted to ``currency`` at 7 CNY/USD on request;
    ``SupportedModel`` says which price each platform's rows store. Each row's thinking fields come from its
    client, or from the levels the row states (MMSP-RFC-0014).
    """
    entries: list[SupportedModel] = []
    for entry in _SUPPORTED_MODELS:
        copied = dict(entry)
        copied["input_modalities"] = list(entry["input_modalities"])
        copied["output_modalities"] = list(entry["output_modalities"])
        if "pricing" in entry:
            copied["pricing"] = _convert_pricing(entry["pricing"], currency)
        copied.pop("thinking_levels", None)
        copied.pop("default_thinking_level", None)
        copied.update(
            thinking_fields_for(
                entry["model"],
                entry["client"],
                {
                    "thinking_levels": entry.get("thinking_levels"),
                    "default_thinking_level": entry.get("default_thinking_level"),
                },
            )
        )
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
