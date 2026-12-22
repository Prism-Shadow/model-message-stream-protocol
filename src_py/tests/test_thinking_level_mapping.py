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

import inspect
from collections.abc import AsyncIterator
from types import SimpleNamespace
from typing import Any

import pytest
from openai.resources.chat.completions import AsyncCompletions

from mmsp import AutoLLMClient, ThinkingLevel


# Not every Gemini model accepts every thinking level (verified live 2026-07-24;
# see llmsdk_docs/gemini4/docs/thinking.md): pro models reject "minimal"
# (gemini-3-pro also "medium") and image models accept only "minimal" and
# "high". Unsupported levels must clamp to the closest supported one, never error. "minimal" is
# never sent: it still thinks, so ``none`` runs as the lowest level above it (MMSP-RFC-0014 §3.1).
GEMINI3_THINKING_LEVEL_CASES = [
    ("gemini-3.1-pro-preview", ThinkingLevel.NONE, "low"),
    ("gemini-3.1-pro-preview", ThinkingLevel.LOW, "low"),
    ("gemini-3.1-pro-preview", ThinkingLevel.MEDIUM, "medium"),
    ("gemini-3.1-pro-preview", ThinkingLevel.HIGH, "high"),
    ("gemini-3.1-pro-preview", ThinkingLevel.XHIGH, "high"),
    ("gemini-3.1-pro-preview", ThinkingLevel.MAX, "high"),
    ("gemini-3-pro-preview", ThinkingLevel.NONE, "low"),
    ("gemini-3-pro-preview", ThinkingLevel.MEDIUM, "high"),
    ("gemini-3.1-flash-image", ThinkingLevel.NONE, "high"),
    ("gemini-3.1-flash-image", ThinkingLevel.LOW, "high"),
    ("gemini-3.1-flash-image", ThinkingLevel.MEDIUM, "high"),
    ("gemini-nano-banana-2.1", ThinkingLevel.NONE, "medium"),
    ("gemini-nano-banana-2.1", ThinkingLevel.LOW, "medium"),
    ("gemini-nano-banana-2.1", ThinkingLevel.MEDIUM, "medium"),
    ("gemini-nano-banana-2.1", ThinkingLevel.HIGH, "high"),
    ("gemini-nano-banana-2.1", ThinkingLevel.XHIGH, "high"),
    ("gemini-nano-banana-2.1", ThinkingLevel.MAX, "high"),
    # "-image" wins over "gemini-3-pro" (LOW would stay LOW under the pro set).
    ("gemini-3-pro-image", ThinkingLevel.LOW, "high"),
    ("gemini-3-flash-preview", ThinkingLevel.NONE, "low"),
    ("gemini-3.5-flash", ThinkingLevel.MEDIUM, "medium"),
    # generation markers ignore case, as family routing does
    ("Gemini-3.6-Flash", ThinkingLevel.NONE, "low"),
    # A model no row matches, a future pro or flash generation, gets the low/medium/high every
    # model since 2.5 Pro takes.
    ("gemini-4-pro", ThinkingLevel.NONE, "low"),
    ("gemini-9-flash", ThinkingLevel.NONE, "low"),
    ("gemini-9-flash", ThinkingLevel.MEDIUM, "medium"),
]


def _create_gemini3_auto_client(model: str) -> AutoLLMClient:
    # client_type pins routing so hypothetical model names reach the unified
    # GoogleOfficialClient the same way an explicit override would in user code.
    return AutoLLMClient(model=model, api_key="test-key", client_type="google-official")


# Gemini 2.5 takes only "low" and "high" on the Interactions API ("Allowed values are: low, high.",
# verified live 2026-11-19); generateContent takes no level on it at all ("Thinking level is not
# supported for this model."), so the generateContent client leaves the level out.
GEMINI2_5_INTERACTIONS_CASES = [
    ("gemini-2.5-flash", ThinkingLevel.NONE, "low"),
    ("gemini-2.5-flash", ThinkingLevel.MEDIUM, "high"),
    ("gemini-2.5-pro", ThinkingLevel.MEDIUM, "high"),
    ("gemini-2.5-flash-lite", ThinkingLevel.NONE, "low"),
]
GEMINI2_5_GENERATE_CONTENT_CASES = [
    ("gemini-2.5-flash", ThinkingLevel.NONE, None),
    ("gemini-2.5-pro", ThinkingLevel.MEDIUM, None),
]


@pytest.mark.parametrize(
    ("model", "level", "expected"), [*GEMINI3_THINKING_LEVEL_CASES, *GEMINI2_5_INTERACTIONS_CASES]
)
def test_gemini3_thinking_level_clamps_to_model_support(model: str, level: ThinkingLevel, expected: str | None):
    client = _create_gemini3_auto_client(model)
    assert client._client._convert_thinking_level(level) == expected  # noqa: SLF001


def test_gemini3_thinking_config_carries_clamped_level():
    client = _create_gemini3_auto_client("gemini-3.1-pro-preview")
    config = client._client.transform_uni_config_to_model_config(  # noqa: SLF001
        {"thinking_level": ThinkingLevel.NONE}
    )
    assert config["generation_config"]["thinking_level"] == "low"


# The 3.7 and 3.8 generations drop "minimal" (3.7 verified live 2026-08-13, see
# llmsdk_docs/gemini3_8/docs/thinking.md; 3.8 documented at
# ai.google.dev/gemini-api/docs/latest-model), and so do gemini-4-argon and gemini-4-carbon
# (Carbon's "minimal" answered 400 live on 2026-11-11); the 3.6-generation models routed to
# the same client still take it, though none is sent.
GEMINI3_7_THINKING_LEVEL_CASES = [
    ("gemini-4-argon", ThinkingLevel.NONE, "low"),
    ("gemini-4-argon", ThinkingLevel.MEDIUM, "medium"),
    ("gemini-4-argon", ThinkingLevel.MAX, "high"),
    ("gemini-4-carbon", ThinkingLevel.NONE, "low"),
    ("gemini-4-carbon", ThinkingLevel.MEDIUM, "medium"),
    ("gemini-4-carbon", ThinkingLevel.MAX, "high"),
    ("gemini-3.8-flash", ThinkingLevel.NONE, "low"),
    ("gemini-3.8-flash", ThinkingLevel.MAX, "high"),
    ("gemini-3.7-flash", ThinkingLevel.NONE, "low"),
    ("gemini-3.7-flash", ThinkingLevel.LOW, "low"),
    ("gemini-3.7-flash", ThinkingLevel.MEDIUM, "medium"),
    ("gemini-3.7-flash", ThinkingLevel.HIGH, "high"),
    ("gemini-3.7-flash", ThinkingLevel.XHIGH, "high"),
    # Gemini has no level above "high", so MAX clamps there too.
    ("gemini-3.7-flash", ThinkingLevel.MAX, "high"),
    ("gemini-3.6-flash", ThinkingLevel.NONE, "low"),
    ("gemini-3.5-flash-lite", ThinkingLevel.NONE, "low"),
    ("gemini-3.1-flash-lite", ThinkingLevel.NONE, "low"),
    ("gemini-4-neon", ThinkingLevel.NONE, "low"),
    ("gemini-4-neon", ThinkingLevel.MEDIUM, "medium"),
    ("gemini-4-hydrogen", ThinkingLevel.NONE, "low"),
]


@pytest.mark.parametrize(("model", "level", "expected"), GEMINI3_7_THINKING_LEVEL_CASES)
def test_gemini3_8_thinking_level_clamps_to_model_support(model: str, level: ThinkingLevel, expected: str):
    # These are real model ids, so automatic routing reaches GoogleOfficialClient directly.
    client = AutoLLMClient(model=model, api_key="test-key")
    assert client._client.__class__.__name__ == "GoogleOfficialClient"
    assert client._client._convert_thinking_level(level) == expected  # noqa: SLF001


# Hydrogen and Neon refuse "minimal". Helium accepts it, but it still thinks, so NONE runs
# at "low" on all three. Their highest Interactions level is "xhigh".
GEMINI_XHIGH_THINKING_LEVEL_CASES = [
    ("gemini-4-hydrogen", ThinkingLevel.NONE, "low"),
    ("gemini-4-hydrogen", ThinkingLevel.LOW, "low"),
    ("gemini-4-hydrogen", ThinkingLevel.MEDIUM, "medium"),
    ("gemini-4-hydrogen", ThinkingLevel.HIGH, "high"),
    ("gemini-4-hydrogen", ThinkingLevel.XHIGH, "xhigh"),
    ("gemini-4-hydrogen", ThinkingLevel.MAX, "xhigh"),
    ("gemini-4-neon", ThinkingLevel.NONE, "low"),
    ("gemini-4-neon", ThinkingLevel.LOW, "low"),
    ("gemini-4-neon", ThinkingLevel.MEDIUM, "medium"),
    ("gemini-4-neon", ThinkingLevel.HIGH, "high"),
    ("gemini-4-neon", ThinkingLevel.XHIGH, "xhigh"),
    ("gemini-4-neon", ThinkingLevel.MAX, "xhigh"),
    ("gemini-helium", ThinkingLevel.NONE, "low"),
    ("gemini-helium", ThinkingLevel.XHIGH, "xhigh"),
    ("gemini-helium", ThinkingLevel.MAX, "xhigh"),
]


@pytest.mark.parametrize(("model", "level", "expected"), GEMINI_XHIGH_THINKING_LEVEL_CASES)
def test_gemini_thinking_level_reaches_xhigh(model: str, level: ThinkingLevel, expected: str):
    client = AutoLLMClient(model=model, api_key="test-key")
    assert client._client.__class__.__name__ == "GoogleOfficialClient"
    assert client._client._convert_thinking_level(level) == expected  # noqa: SLF001


# Gemini Omni takes only "low" and "high" ("minimal" and "medium" are refused: "Allowed values are:
# high, low.", verified live 2026-11-06); every level lands on the closer one, a tie rounding up.
GEMINI_OMNI_THINKING_LEVEL_CASES = [
    ("gemini-omni-1.2-flash", ThinkingLevel.NONE, "low"),
    ("gemini-omni-1.2-flash", ThinkingLevel.LOW, "low"),
    ("gemini-omni-1.2-flash", ThinkingLevel.MEDIUM, "high"),
    ("gemini-omni-1.2-flash", ThinkingLevel.HIGH, "high"),
    ("gemini-omni-1.2-flash", ThinkingLevel.XHIGH, "high"),
    ("gemini-omni-1.2-flash", ThinkingLevel.MAX, "high"),
    ("gemini-omni-1.1-flash", ThinkingLevel.NONE, "low"),
]


@pytest.mark.parametrize(("model", "level", "expected"), GEMINI_OMNI_THINKING_LEVEL_CASES)
def test_gemini_omni_thinking_level_clamps_to_low_and_high(model: str, level: ThinkingLevel, expected: str):
    client = AutoLLMClient(model=model, api_key="test-key")
    assert client._client.__class__.__name__ == "GoogleOfficialClient"
    assert client._client._convert_thinking_level(level) == expected  # noqa: SLF001


# The generateContent client clamps like the Interactions client, onto the SDK's ThinkingLevel, a
# str enum whose values are the uppercase names.
def _create_generate_content_auto_client(model: str) -> AutoLLMClient:
    return AutoLLMClient(model=model, api_key="test-key", client_type="google-genai")


# The generateContent client caps both top levels at HIGH.
GEMINI_GENERATE_CONTENT_TOP_LEVEL_CASES = [
    ("gemini-4-neon", ThinkingLevel.XHIGH, "high"),
    ("gemini-4-neon", ThinkingLevel.MAX, "high"),
    ("gemini-helium", ThinkingLevel.MAX, "high"),
    ("gemini-4-hydrogen", ThinkingLevel.MAX, "high"),
]


@pytest.mark.parametrize(
    ("model", "level", "expected"),
    [
        *GEMINI3_THINKING_LEVEL_CASES,
        *GEMINI3_7_THINKING_LEVEL_CASES,
        *GEMINI_OMNI_THINKING_LEVEL_CASES,
        *GEMINI_GENERATE_CONTENT_TOP_LEVEL_CASES,
        *GEMINI2_5_GENERATE_CONTENT_CASES,
    ],
)
def test_gemini3_8_generate_content_thinking_level_clamps_to_model_support(
    model: str, level: ThinkingLevel, expected: str | None
):
    client = _create_generate_content_auto_client(model)
    assert client._client.__class__.__name__ == "GoogleGenaiClient"  # noqa: SLF001
    assert client._client._convert_thinking_level(level) == (expected.upper() if expected else None)  # noqa: SLF001


def test_gemini3_8_generate_content_thinking_config_carries_clamped_level():
    client = _create_generate_content_auto_client("gemini-3.1-pro-preview")
    config = client._client.transform_uni_config_to_model_config(  # noqa: SLF001
        {"thinking_level": ThinkingLevel.NONE}
    )
    assert config.thinking_config.thinking_level == "LOW"


# GLM-5.3 cannot disable thinking and accepts only low/high/max reasoning_effort
# (llmsdk_docs/glm5_3/docs/thinking.md), and a generation no row matches is sent the same;
# GLM-5.2 and every generation before it turn thinking off for NONE; GLM-5.2 is sent the effort it
# settles on (low and medium on high, xhigh on max), and the generations before it, which ignore
# the effort, are sent none (MMSP-RFC-0014 §3.2).
GLM_THINKING_LEVEL_CASES = [
    ("glm-5.3", ThinkingLevel.NONE, "enabled", "low"),
    ("glm-5.3", ThinkingLevel.LOW, "enabled", "low"),
    ("glm-5.3", ThinkingLevel.MEDIUM, "enabled", "high"),
    ("glm-5.3", ThinkingLevel.HIGH, "enabled", "high"),
    ("glm-5.3", ThinkingLevel.XHIGH, "enabled", "max"),
    ("glm-5.3", ThinkingLevel.MAX, "enabled", "max"),
    ("glm-5.3-flash", ThinkingLevel.MAX, "enabled", "max"),
    ("glm-6", ThinkingLevel.NONE, "enabled", "low"),
    ("glm-6", ThinkingLevel.MEDIUM, "enabled", "high"),
    ("glm-6", ThinkingLevel.XHIGH, "enabled", "max"),
    ("glm-5.2", ThinkingLevel.NONE, "disabled", None),
    ("glm-5.2", ThinkingLevel.MEDIUM, "enabled", "high"),
    ("glm-5.2", ThinkingLevel.XHIGH, "enabled", "max"),
    ("glm-5.2", ThinkingLevel.MAX, "enabled", "max"),
    ("glm-5.1", ThinkingLevel.NONE, "disabled", None),
    ("glm-5.1", ThinkingLevel.HIGH, "enabled", None),
    ("glm-5", ThinkingLevel.NONE, "disabled", None),
    ("glm-5", ThinkingLevel.HIGH, "enabled", None),
    ("glm-5-turbo", ThinkingLevel.NONE, "disabled", None),
    ("glm-5v-turbo", ThinkingLevel.XHIGH, "enabled", None),
    # a gateway's variant suffix keeps the generation
    ("z-ai/glm-5:exacto", ThinkingLevel.NONE, "disabled", None),
    ("glm-4.7", ThinkingLevel.NONE, "disabled", None),
    ("glm-4.5v", ThinkingLevel.MEDIUM, "enabled", None),
    # GLM-4 ids without a dot are GLM-4 too
    ("glm-4-32b-0414-128k", ThinkingLevel.NONE, "disabled", None),
    ("glm-4-32b-0414-128k", ThinkingLevel.MEDIUM, "enabled", None),
    # Provider-hosted ids keep their own casing (SiliconFlow), so generation
    # detection must be case-insensitive.
    ("zai-org/GLM-5.2", ThinkingLevel.XHIGH, "enabled", "max"),
    ("Pro/zai-org/GLM-5.1", ThinkingLevel.HIGH, "enabled", None),
    ("Pro/zai-org/GLM-5", ThinkingLevel.NONE, "disabled", None),
    ("zai-org/GLM-5.3", ThinkingLevel.NONE, "enabled", "low"),
]


@pytest.mark.parametrize(("model", "level", "thinking_type", "effort"), GLM_THINKING_LEVEL_CASES)
def test_glm_thinking_level_maps_per_generation(
    model: str, level: ThinkingLevel, thinking_type: str, effort: str | None
):
    # a gateway's id does not begin with the family, so it names the client
    client = AutoLLMClient(model=model, api_key="test-key", client_type="zai-official")
    assert client._client.__class__.__name__ == "ZAIOfficialClient"
    config = client._client.transform_uni_config_to_model_config({"thinking_level": level})  # noqa: SLF001
    assert config["extra_body"]["thinking"]["type"] == thinking_type
    assert config.get("reasoning_effort") == effort


# GLM before 5.3 and the Kimi K2 generation turn thinking on and off with a thinking switch.
# The Python client carries it in extra_body, which the SDK merges into the body at the top
# level; the TypeScript client sets the same top-level key, because openai-node posts the body
# as given. Claude's thinking block is the same switch, a keyword of the Anthropic SDK, so it
# sits at the top level in both packages: NONE disables it on the generations from 4.5 to 5 and
# Haiku 5.5, which take "disabled", Sonnet 5.5 runs it between tools, and Opus 5.5, the Fable
# models and any generation no row matches keep adaptive thinking at the lowest effort.
THINKING_SWITCH_CASES = [
    ("kimi-k2.6", "moonshot-official", ThinkingLevel.NONE, "disabled"),
    ("kimi-k2.6", "moonshot-official", ThinkingLevel.MEDIUM, "enabled"),
    ("glm-5.2", "zai-official", ThinkingLevel.NONE, "disabled"),
    ("glm-6", "zai-official", ThinkingLevel.NONE, "enabled"),
    ("claude-haiku-4-5", "anthropic-official", ThinkingLevel.NONE, "disabled"),
    ("claude-haiku-5-5", "anthropic-official", ThinkingLevel.NONE, "disabled"),
    ("claude-opus-4-5-20251101", "anthropic-official", ThinkingLevel.NONE, "disabled"),
    ("claude-sonnet-4-6", "anthropic-official", ThinkingLevel.NONE, "disabled"),
    ("claude-opus-4-8", "anthropic-official", ThinkingLevel.NONE, "disabled"),
    ("claude-sonnet-5", "anthropic-official", ThinkingLevel.NONE, "disabled"),
    ("claude-opus-5", "anthropic-official", ThinkingLevel.NONE, "disabled"),
    ("claude-sonnet-5", "anthropic-official", ThinkingLevel.LOW, "adaptive"),
    ("claude-fable-5", "anthropic-official", ThinkingLevel.NONE, "adaptive"),
    # Sonnet 5.5 cannot turn thinking off: "between_tools" keeps the thinking between tool calls
    ("claude-sonnet-5-5", "anthropic-official", ThinkingLevel.NONE, "adaptive"),
    ("claude-opus-5-5", "anthropic-official", ThinkingLevel.NONE, "adaptive"),
    ("claude-opus-5-6", "anthropic-official", ThinkingLevel.NONE, "adaptive"),
    ("claude-sonnet-5-6", "anthropic-official", ThinkingLevel.NONE, "adaptive"),
    ("claude-sonnet-6", "anthropic-official", ThinkingLevel.NONE, "adaptive"),
    ("claude-sonnet-5", "ant-messages", ThinkingLevel.NONE, "disabled"),
    ("claude-sonnet-5", "ant-messages", ThinkingLevel.LOW, "adaptive"),
]


@pytest.mark.parametrize(("model", "client_type", "level", "thinking_type"), THINKING_SWITCH_CASES)
def test_thinking_switch_reaches_the_wire(model: str, client_type: str, level: ThinkingLevel, thinking_type: str):
    client = AutoLLMClient(model=model, api_key="test-key", client_type=client_type)
    config = client._client.transform_uni_config_to_model_config({"thinking_level": level})  # noqa: SLF001
    thinking = config["thinking"] if "thinking" in config else config["extra_body"]["thinking"]
    assert thinking["type"] == thinking_type


# What each remaining client puts on the wire for a level, per its vendor's effort
# vocabulary: OpenAI takes "none" only on GPT-5.1 to 5.6, GPT-6 Luna and GPT-6.1 Terra, and
# every other model, GPT-5 itself and a new generation included, runs NONE at low; Claude tops
# out at max (xhigh only from 4.7), DeepSeek and Kimi accept low/high/max, DeepSeek and the
# Kimi K3 series turn thinking off with none, MiniMax-M3 has no level above high, and
# MiniMax-M3.1-Flash, M2.x and a new generation cannot turn thinking off but take low through max.
THINKING_EFFORT_CASES = [
    ("gpt-6-astra", None, ThinkingLevel.NONE, "low"),
    ("gpt-6-astra", None, ThinkingLevel.LOW, "low"),
    ("gpt-6-astra", None, ThinkingLevel.MAX, "max"),
    # a gateway serving GPT-6 forwards the effort to OpenAI, so the generic Responses
    # client degrades NONE the same way
    ("gpt-6-astra", "openai-responses", ThinkingLevel.NONE, "low"),
    ("gpt-6-astra", "openai-responses", ThinkingLevel.LOW, "low"),
    ("gpt-6-astra", "openai-responses", ThinkingLevel.MAX, "max"),
    ("gpt-6.1-sol", None, ThinkingLevel.NONE, "low"),
    ("gpt-6.1-sol", None, ThinkingLevel.MAX, "max"),
    ("gpt-6.2-astra", None, ThinkingLevel.NONE, "low"),
    ("gpt-6.2-sol", None, ThinkingLevel.NONE, "low"),
    ("gpt-6.2-sol", None, ThinkingLevel.MAX, "max"),
    ("openai/gpt-6.2-sol", "openai-responses", ThinkingLevel.NONE, "low"),
    ("gpt-6.3-astra", None, ThinkingLevel.NONE, "low"),
    ("gpt-6.3-astra", None, ThinkingLevel.MAX, "max"),
    ("openai/gpt-6.3-astra", "openai-responses", ThinkingLevel.NONE, "low"),
    ("gpt-7", None, ThinkingLevel.NONE, "low"),
    ("gpt-6.3", "openai-responses", ThinkingLevel.NONE, "low"),
    # GPT-5 itself takes "minimal" to "high", not "none"
    ("gpt-5-mini", None, ThinkingLevel.NONE, "low"),
    ("gpt-5.4", None, ThinkingLevel.NONE, "none"),
    # generation markers ignore case, as family routing and plugin matching do
    ("GPT-6-Astra", None, ThinkingLevel.NONE, "low"),
    ("openai/GPT-6-Astra", "openai-responses", ThinkingLevel.NONE, "low"),
    ("gpt-6-luna", None, ThinkingLevel.NONE, "none"),
    ("gpt-6-luna", "openai-responses", ThinkingLevel.NONE, "none"),
    ("gpt-6.1-terra", None, ThinkingLevel.NONE, "none"),
    ("gpt-6.1-terra", None, ThinkingLevel.MAX, "max"),
    ("gpt-6.1-terra", "openai-responses", ThinkingLevel.NONE, "none"),
    ("openai/gpt-6.1-terra", "openai-responses", ThinkingLevel.NONE, "none"),
    ("gpt-5.6", None, ThinkingLevel.NONE, "none"),
    ("gpt-5.6", None, ThinkingLevel.XHIGH, "xhigh"),
    ("gpt-5.6", None, ThinkingLevel.MAX, "max"),
    ("gpt-5.6", "openai-responses", ThinkingLevel.MAX, "max"),
    # the Chat Completions client sends the level's own name as reasoning_effort to an endpoint with no
    # registry row
    ("gpt-5.6", "openai-chat", ThinkingLevel.NONE, "none"),
    ("gpt-5.6", "openai-chat", ThinkingLevel.MAX, "max"),
    # GPT-5.4 and GPT-5.5 stop at xhigh, and their Pro models take medium to xhigh only
    ("gpt-5.4", None, ThinkingLevel.MAX, "xhigh"),
    ("gpt-5.4-mini", None, ThinkingLevel.MAX, "xhigh"),
    ("gpt-5.5", None, ThinkingLevel.MAX, "xhigh"),
    ("gpt-5.5", None, ThinkingLevel.NONE, "none"),
    ("gpt-5.4-pro", None, ThinkingLevel.NONE, "medium"),
    ("gpt-5.4-pro", None, ThinkingLevel.LOW, "medium"),
    ("gpt-5.5-pro", None, ThinkingLevel.HIGH, "high"),
    ("gpt-5.5-pro", None, ThinkingLevel.MAX, "xhigh"),
    # a gateway sends none only where the vendor can turn thinking off
    ("openai/gpt-5.4-pro", "openai-responses", ThinkingLevel.NONE, "medium"),
    ("anthropic/claude-opus-5.5", "openai-responses", ThinkingLevel.NONE, "low"),
    ("anthropic/claude-sonnet-5.5", "openai-responses", ThinkingLevel.NONE, "low"),
    ("anthropic/claude-opus-4.8", "openai-responses", ThinkingLevel.NONE, "none"),
    ("google/gemini-3.6-flash", "openai-responses", ThinkingLevel.NONE, "low"),
    ("x-ai/grok-4.7", "openai-responses", ThinkingLevel.NONE, "none"),
    ("claude-sonnet-5", None, ThinkingLevel.LOW, "low"),
    ("claude-sonnet-5", None, ThinkingLevel.MEDIUM, "medium"),
    ("claude-sonnet-5", None, ThinkingLevel.HIGH, "high"),
    ("claude-sonnet-5", None, ThinkingLevel.XHIGH, "xhigh"),
    ("claude-sonnet-5", None, ThinkingLevel.MAX, "max"),
    # 4.6 has no xhigh but does take max.
    ("claude-sonnet-4-6", None, ThinkingLevel.XHIGH, "high"),
    ("claude-sonnet-4-6", None, ThinkingLevel.MAX, "max"),
    ("claude-sonnet-5", "ant-messages", ThinkingLevel.LOW, "low"),
    ("claude-sonnet-5", "ant-messages", ThinkingLevel.MEDIUM, "medium"),
    ("claude-sonnet-5", "ant-messages", ThinkingLevel.HIGH, "high"),
    ("claude-sonnet-5", "ant-messages", ThinkingLevel.XHIGH, "xhigh"),
    ("claude-sonnet-5", "ant-messages", ThinkingLevel.MAX, "max"),
    # Opus 5.5, Sonnet 5.5, Fable 5 and Fable 5.1 cannot turn thinking off, so NONE is the lowest
    # effort; Haiku 5.5 disables thinking, which carries no effort.
    ("claude-opus-5-5", None, ThinkingLevel.NONE, "low"),
    ("claude-opus-5-6", None, ThinkingLevel.NONE, "low"),
    ("claude-sonnet-5-6", None, ThinkingLevel.NONE, "low"),
    ("claude-opus-5-5", None, ThinkingLevel.MAX, "max"),
    ("claude-fable-5", None, ThinkingLevel.NONE, "low"),
    ("claude-fable-5-1", None, ThinkingLevel.NONE, "low"),
    ("claude-fable-5-1", None, ThinkingLevel.XHIGH, "xhigh"),
    ("claude-haiku-5-5", None, ThinkingLevel.NONE, None),
    ("claude-haiku-5-5", None, ThinkingLevel.MAX, "max"),
    ("claude-sonnet-5-5", None, ThinkingLevel.NONE, "low"),
    ("claude-sonnet-5-5", None, ThinkingLevel.XHIGH, "xhigh"),
    ("claude-sonnet-6", None, ThinkingLevel.NONE, "low"),
    ("claude-sonnet-6", None, ThinkingLevel.XHIGH, "xhigh"),
    # Claude 4.5 has no adaptive thinking, so NONE disables thinking and carries no effort
    ("claude-haiku-4-5", None, ThinkingLevel.NONE, None),
    ("deepseek-v4", None, ThinkingLevel.NONE, "none"),
    ("deepseek-v4", None, ThinkingLevel.LOW, "low"),
    ("deepseek-v4", None, ThinkingLevel.MEDIUM, "high"),
    ("deepseek-v4", None, ThinkingLevel.HIGH, "high"),
    # DeepSeek maps xhigh onto high server-side, so the client sends high.
    ("deepseek-v4", None, ThinkingLevel.XHIGH, "high"),
    ("deepseek-v4", None, ThinkingLevel.MAX, "max"),
    ("deepseek-flash", None, ThinkingLevel.NONE, "none"),
    ("deepseek-flash", None, ThinkingLevel.MAX, "max"),
    ("kimi-k3", None, ThinkingLevel.NONE, "none"),
    ("kimi-k3", None, ThinkingLevel.LOW, "low"),
    ("kimi-k3", None, ThinkingLevel.MEDIUM, "high"),
    ("kimi-k3", None, ThinkingLevel.HIGH, "high"),
    ("kimi-k3", None, ThinkingLevel.XHIGH, "max"),
    ("kimi-k3", None, ThinkingLevel.MAX, "max"),
    ("kimi-k3.1-pro", None, ThinkingLevel.NONE, "none"),
    ("kimi-k3.1-pro", None, ThinkingLevel.LOW, "low"),
    ("kimi-k3.1-pro", None, ThinkingLevel.MEDIUM, "high"),
    ("kimi-k3.1-pro", None, ThinkingLevel.XHIGH, "max"),
    ("kimi-k3.1-pro-highspeed", None, ThinkingLevel.MAX, "max"),
    ("kimi-k3.2-flash", None, ThinkingLevel.NONE, "low"),
    ("kimi-k3.2-flash", None, ThinkingLevel.MEDIUM, "medium"),
    ("kimi-k3.2-flash", None, ThinkingLevel.XHIGH, "xhigh"),
    ("MiniMax-M3", None, ThinkingLevel.NONE, "none"),
    ("MiniMax-M3", None, ThinkingLevel.LOW, "low"),
    ("MiniMax-M3", None, ThinkingLevel.MEDIUM, "medium"),
    ("MiniMax-M3", None, ThinkingLevel.HIGH, "high"),
    ("MiniMax-M3", None, ThinkingLevel.XHIGH, "high"),
    ("MiniMax-M3", None, ThinkingLevel.MAX, "high"),
    ("MiniMax-M3.1-Flash", None, ThinkingLevel.NONE, "low"),
    ("MiniMax-M3.1-Flash", None, ThinkingLevel.LOW, "low"),
    ("MiniMax-M3.1-Flash", None, ThinkingLevel.MEDIUM, "medium"),
    ("MiniMax-M3.1-Flash", None, ThinkingLevel.HIGH, "high"),
    ("MiniMax-M3.1-Flash", None, ThinkingLevel.XHIGH, "xhigh"),
    ("MiniMax-M3.1-Flash", None, ThinkingLevel.MAX, "max"),
    ("MiniMax-M4", None, ThinkingLevel.NONE, "low"),
    ("MiniMax-M4", None, ThinkingLevel.XHIGH, "xhigh"),
    ("MiniMax-M4", None, ThinkingLevel.MAX, "max"),
    ("MiniMax-M2.7", None, ThinkingLevel.NONE, "low"),
    ("MiniMax-M2.7", None, ThinkingLevel.MAX, "max"),
]


def _wire_effort(config: dict) -> str | None:
    """Read the effort out of whichever config key the client used."""
    if "reasoning" in config:
        return config["reasoning"].get("effort")
    if "output_config" in config:
        return config["output_config"].get("effort")
    return config.get("reasoning_effort")


@pytest.mark.asyncio
@pytest.mark.parametrize(("model", "client_type", "level", "expected"), THINKING_EFFORT_CASES)
async def test_thinking_level_maps_to_vendor_effort(
    model: str, client_type: str | None, level: ThinkingLevel, expected: str | None
):
    client = AutoLLMClient(model=model, api_key="test-key", client_type=client_type)
    config = {"thinking_level": level}
    request = {
        **client._client.transform_uni_config_to_model_config(config),  # noqa: SLF001
        "input": [],
        "messages": [],
    }
    # the client's plugins complete the request before it is sent (MMSP-RFC-0009 §9)
    for plugin in client._client._plugins:  # noqa: SLF001
        await plugin.on_request(config, request)

    assert _wire_effort(request) == expected


# thinking_summary reaches the wire on its own, not only when a thinking_level rides with
# it. Each protocol spells the switch differently: Anthropic puts it on thinking.display,
# the Responses API on reasoning.summary, the Gemini Interactions API on
# generation_config.thinking_summaries, and generateContent on thinking_config.include_thoughts.
THINKING_SUMMARY_CASES: list[tuple[str, str | None, dict[str, Any], Any]] = [
    ("claude-sonnet-5", None, {"thinking_summary": True}, "summarized"),
    ("claude-sonnet-5", None, {"thinking_summary": False}, "omitted"),
    # NONE disables thinking where the model takes "disabled", and a disabled block takes no
    # display, so that one combination leaves no thinking to summarize, as on the Messages API below.
    ("claude-sonnet-5", None, {"thinking_summary": True, "thinking_level": ThinkingLevel.NONE}, None),
    ("claude-sonnet-4-6", None, {"thinking_summary": True, "thinking_level": ThinkingLevel.NONE}, None),
    ("claude-sonnet-5", None, {"thinking_summary": True, "thinking_level": ThinkingLevel.MAX}, "summarized"),
    ("claude-sonnet-5", "ant-messages", {"thinking_summary": True}, "summarized"),
    ("claude-sonnet-5", "ant-messages", {"thinking_summary": False}, "omitted"),
    # The Messages API disables thinking for NONE and rejects display on a disabled block,
    # so that one combination leaves no thinking to summarize.
    ("claude-sonnet-5", "ant-messages", {"thinking_summary": True, "thinking_level": ThinkingLevel.NONE}, None),
    ("claude-sonnet-5-5", None, {"thinking_summary": True, "thinking_level": ThinkingLevel.NONE}, "summarized"),
    ("claude-sonnet-5-5", None, {"thinking_summary": True}, "summarized"),
    ("claude-opus-5-5", None, {"thinking_summary": True, "thinking_level": ThinkingLevel.NONE}, "summarized"),
    ("claude-fable-5", None, {"thinking_summary": True, "thinking_level": ThinkingLevel.NONE}, "summarized"),
    ("claude-haiku-5-5", None, {"thinking_summary": True, "thinking_level": ThinkingLevel.NONE}, None),
    ("claude-sonnet-6", None, {"thinking_summary": True, "thinking_level": ThinkingLevel.NONE}, "summarized"),
    ("deepseek-v4", None, {"thinking_summary": True}, "concise"),
    ("deepseek-v4", None, {"thinking_summary": True, "thinking_level": ThinkingLevel.NONE}, "concise"),
    ("gpt-5.6", None, {"thinking_summary": True}, "concise"),
    # OpenRouter reads an effort-less reasoning object as "reasoning disabled", so the
    # generic Responses client alone keeps the summary tied to a level.
    ("gpt-5.6", "openai-responses", {"thinking_summary": True}, None),
    ("gemini-3.8-flash", None, {"thinking_summary": True}, "auto"),
    ("gemini-3.8-flash", None, {"thinking_summary": False}, "none"),
    ("gemini-3.8-flash", "google-genai", {"thinking_summary": True}, True),
    ("gemini-3.8-flash", "google-genai", {"thinking_summary": False}, False),
]


def _wire_thinking_summary(config: Any) -> Any:
    """Read the thinking-summary switch out of whichever field the client used."""
    thinking_config = getattr(config, "thinking_config", None)
    if thinking_config is not None:
        return thinking_config.include_thoughts
    if "generation_config" in config:
        return config["generation_config"].get("thinking_summaries")
    if "reasoning" in config:
        return config["reasoning"].get("summary")
    return (config.get("thinking") or {}).get("display")


@pytest.mark.parametrize(("model", "client_type", "uni_config", "expected"), THINKING_SUMMARY_CASES)
def test_thinking_summary_reaches_the_wire(
    model: str, client_type: str | None, uni_config: dict[str, Any], expected: Any
):
    client = AutoLLMClient(model=model, api_key="test-key", client_type=client_type)
    config = client._client.transform_uni_config_to_model_config(uni_config)  # noqa: SLF001
    assert _wire_thinking_summary(config) == expected


# vLLM hands chat_template_kwargs to the served model's own chat template, so the switch
# differs per model. The shapes come from the artifacts snapshotted in
# llmsdk_docs/openai_chat_vllm_adapter/: Qwen3 reads a single enable_thinking boolean; the
# two Qwen3.8 models share one template that takes reasoning_effort (low/medium/xhigh
# only); and DeepSeek V4 reads a thinking flag paired with reasoning_effort, which its Pro
# and Flash encoder narrows to high/max while Flash-Vision-Exp also accepts low. Absent
# kwargs are how DeepSeek reads as off. Levels the model does not offer clamp to the
# closest one it does; a model outside the table falls back to Qwen3's boolean. None as
# the expectation means the request carries no kwargs at all.
VLLM_THINKING_LEVEL_CASES = [
    ("Qwen/Qwen3.6-35B-A3B", ThinkingLevel.NONE, {"enable_thinking": False}),
    ("Qwen/Qwen3.6-35B-A3B", ThinkingLevel.LOW, {"enable_thinking": True}),
    ("Qwen/Qwen3.6-35B-A3B", ThinkingLevel.MAX, {"enable_thinking": True}),
    ("Qwen/Qwen3.8-Flash-Next", ThinkingLevel.NONE, {"enable_thinking": False}),
    ("Qwen/Qwen3.8-Flash-Next", ThinkingLevel.LOW, {"reasoning_effort": "low"}),
    ("Qwen/Qwen3.5-0.8B", ThinkingLevel.NONE, {"enable_thinking": False}),
    ("Qwen/Qwen3.5-9B", ThinkingLevel.MEDIUM, {"enable_thinking": True}),
    ("Qwen/Qwen3.8-27B", ThinkingLevel.NONE, {"enable_thinking": False}),
    ("Qwen/Qwen3.8-27B", ThinkingLevel.LOW, {"reasoning_effort": "low"}),
    ("Qwen/Qwen3.8-27B", ThinkingLevel.MEDIUM, {"reasoning_effort": "medium"}),
    ("Qwen/Qwen3.8-27B", ThinkingLevel.HIGH, {"reasoning_effort": "xhigh"}),
    ("Qwen/Qwen3.8-27B", ThinkingLevel.XHIGH, {"reasoning_effort": "xhigh"}),
    ("Qwen/Qwen3.8-27B", ThinkingLevel.MAX, {"reasoning_effort": "xhigh"}),
    ("deepseek-ai/DeepSeek-V4-Pro", ThinkingLevel.NONE, None),
    ("deepseek-ai/DeepSeek-V4-Pro", ThinkingLevel.LOW, {"thinking": True, "reasoning_effort": "high"}),
    ("deepseek-ai/DeepSeek-V4-Pro", ThinkingLevel.MEDIUM, {"thinking": True, "reasoning_effort": "high"}),
    ("deepseek-ai/DeepSeek-V4-Pro", ThinkingLevel.HIGH, {"thinking": True, "reasoning_effort": "high"}),
    ("deepseek-ai/DeepSeek-V4-Pro", ThinkingLevel.XHIGH, {"thinking": True, "reasoning_effort": "high"}),
    ("deepseek-ai/DeepSeek-V4-Pro", ThinkingLevel.MAX, {"thinking": True, "reasoning_effort": "max"}),
    ("deepseek-ai/DeepSeek-V4-Flash", ThinkingLevel.LOW, {"thinking": True, "reasoning_effort": "high"}),
    ("deepseek-ai/DeepSeek-V4-Flash-Vision-Exp", ThinkingLevel.NONE, None),
    ("deepseek-ai/DeepSeek-V4-Flash-Vision-Exp", ThinkingLevel.LOW, {"thinking": True, "reasoning_effort": "low"}),
    ("deepseek-ai/DeepSeek-V4-Flash-Vision-Exp", ThinkingLevel.HIGH, {"thinking": True, "reasoning_effort": "high"}),
    ("meta-llama/Llama-4-70B", ThinkingLevel.NONE, {"enable_thinking": False}),
    ("meta-llama/Llama-4-70B", ThinkingLevel.HIGH, {"enable_thinking": True}),
]


@pytest.mark.parametrize(("model", "level", "expected"), VLLM_THINKING_LEVEL_CASES)
def test_openai_chat_vllm_adapter_thinking_level_maps_to_chat_template_kwargs(
    model: str, level: ThinkingLevel, expected: dict | None
):
    client = AutoLLMClient(
        model=model,
        api_key="test-key",
        base_url="http://localhost:8000/v1",
        client_type="openai-chat-vllm-adapter",
    )
    config = client._client.transform_uni_config_to_model_config({"thinking_level": level})  # noqa: SLF001
    assert (config.get("extra_body") or {}).get("chat_template_kwargs") == expected
    assert set(config) <= set(inspect.signature(AsyncCompletions.create).parameters)


def test_openai_chat_vllm_adapter_omits_chat_template_kwargs_without_thinking_level():
    client = AutoLLMClient(
        model="Qwen/Qwen3.6-35B-A3B",
        api_key="test-key",
        client_type="openai-chat-vllm-adapter",
    )
    config = client._client.transform_uni_config_to_model_config({})  # noqa: SLF001
    assert "chat_template_kwargs" not in config
    assert "extra_body" not in config


def test_openai_chat_does_not_receive_the_vllm_extension():
    client = AutoLLMClient(
        model="Qwen/Qwen3.6-35B-A3B",
        api_key="test-key",
        client_type="openai-chat",
    )
    config = client._client.transform_uni_config_to_model_config(  # noqa: SLF001
        {"thinking_level": ThinkingLevel.NONE}
    )
    assert "chat_template_kwargs" not in config
    assert "extra_body" not in config


# Mistral's endpoint validates `reasoning_effort` per model and refuses the whole request over a value
# a model does not take, so the `mistral` plugin of openai-chat sends the parameter only to a model
# whose entry in the model list says `capabilities.reasoning`, and `medium`, absent from that scale,
# goes out as `high` (ported from #323).
class _FakeModels:
    def __init__(self, entries: list[SimpleNamespace]) -> None:
        self._entries = entries
        self.reads = 0

    async def _iterate(self) -> AsyncIterator[SimpleNamespace]:
        self.reads += 1
        for entry in self._entries:
            yield entry

    def list(self) -> AsyncIterator[SimpleNamespace]:
        return self._iterate()


def _mistral_client(
    reasoning: bool | None, base_url: str = "https://api.mistral.ai/v1"
) -> tuple[AutoLLMClient, _FakeModels]:
    client = AutoLLMClient(model="glm-5.3", api_key="test-key", base_url=base_url, client_type="openai-chat")
    entry = SimpleNamespace(id="glm-5.3")
    if reasoning is not None:
        entry.capabilities = {"reasoning": reasoning}

    models = _FakeModels([SimpleNamespace(id="mistral-small-latest"), entry])
    for plugin in client._client._plugins:  # noqa: SLF001
        plugin.sdk = SimpleNamespace(models=models)

    return client, models


async def _mistral_effort(client: AutoLLMClient, level: ThinkingLevel) -> str | None:
    config = {"thinking_level": level}
    request = {**client._client.transform_uni_config_to_model_config(config), "messages": []}  # noqa: SLF001
    for plugin in client._client._plugins:  # noqa: SLF001
        await plugin.on_request(config, request)

    return request.get("reasoning_effort")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("level", "expected"),
    [
        (ThinkingLevel.LOW, "low"),
        (ThinkingLevel.MEDIUM, "high"),
        (ThinkingLevel.HIGH, "high"),
        (ThinkingLevel.XHIGH, "xhigh"),
        (ThinkingLevel.MAX, "max"),
        (ThinkingLevel.NONE, None),
    ],
)
async def test_openai_chat_sends_mistral_the_mapped_reasoning_effort(level: ThinkingLevel, expected: str | None):
    client, models = _mistral_client(True)
    assert await _mistral_effort(client, level) == expected
    await _mistral_effort(client, level)
    # the model list is read once per client, and not at all for a level that sends nothing
    assert models.reads == (1 if expected else 0)


@pytest.mark.asyncio
@pytest.mark.parametrize("reasoning", [False, None])
async def test_openai_chat_sends_mistral_no_reasoning_effort_where_the_model_does_not_reason(reasoning: bool | None):
    client, _ = _mistral_client(reasoning)
    assert await _mistral_effort(client, ThinkingLevel.MEDIUM) is None


@pytest.mark.asyncio
async def test_openai_chat_sends_another_endpoint_the_level_s_own_reasoning_effort_with_no_model_list_read():
    client, models = _mistral_client(True, base_url="https://api.test.invalid/v1")
    assert client._client._plugins == ()  # noqa: SLF001
    assert await _mistral_effort(client, ThinkingLevel.MEDIUM) == "medium"
    assert models.reads == 0
