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


"""
The thinking-level mapping of openai-official: the reasoning effort each level sends to a GPT model
(MMSP-RFC-0014). It imports no SDK, mirroring thinking.ts.
"""

from typing import Any

from ..thinking_levels import THINKING_LEVELS
from ..types import ThinkingLevel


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

# The lowest and highest effort of the models that take fewer than the others, first match first. GPT-5.4
# Pro and GPT-5.5 Pro take only "medium" to "xhigh", and GPT-5.4, its Mini and Nano, and GPT-5.5 stop at
# "xhigh" ("Unsupported value: 'max' is not supported with the 'gpt-5.4' model. Supported values are:
# 'none', 'low', 'medium', 'high', and 'xhigh'.", and "Supported values are: 'medium', 'high', and
# 'xhigh'." for the Pro models; verified live 2026-12-13).
_EFFORT_RANGES: tuple[tuple[tuple[str, ...], tuple[ThinkingLevel, ThinkingLevel]], ...] = (
    (("gpt-5.4-pro", "gpt-5.5-pro"), (ThinkingLevel.MEDIUM, ThinkingLevel.XHIGH)),
    (("gpt-5.4", "gpt-5.5"), (ThinkingLevel.NONE, ThinkingLevel.XHIGH)),
)

# The models whose documented default effort is "medium": GPT-5.5 (llmsdk_docs/gpt5_5/docs/reasoning.md),
# GPT-5.6 in both reasoning modes (gpt6/docs/reasoning.md), GPT-6 Luna, GPT-6.1 Sol and GPT-6.1 Terra
# (their gpt6/docs model pages). The other models' pages name no default.
_MEDIUM_DEFAULT_MODELS = ("gpt-5.5", "gpt-5.6", "gpt-6-luna", "gpt-6.1-sol", "gpt-6.1-terra")


def convert_thinking_level_to_effort(model: str, requested: ThinkingLevel) -> str:
    """Convert ThinkingLevel enum to OpenAI's reasoning effort."""
    # family routing ignores case, so the generation markers do too
    lowered = model.lower()
    effort_range = next(
        (ends for versions, ends in _EFFORT_RANGES if any(version in lowered for version in versions)), None
    )
    level = requested
    if effort_range is not None:
        # a level outside what the model accepts runs at the nearest end of its range
        index = THINKING_LEVELS.index(requested)
        lowest, highest = (THINKING_LEVELS.index(end) for end in effort_range)
        level = THINKING_LEVELS[min(max(index, lowest), highest)]
    if level == ThinkingLevel.NONE and any(version in lowered for version in _NONE_EFFORT_MODELS):
        return "none"

    mapping = {
        ThinkingLevel.NONE: "low",
        ThinkingLevel.LOW: "low",
        ThinkingLevel.MEDIUM: "medium",
        ThinkingLevel.HIGH: "high",
        ThinkingLevel.XHIGH: "xhigh",
        ThinkingLevel.MAX: "max",
    }
    return mapping.get(level)


def thinking_params(model: str, level: ThinkingLevel) -> dict[str, Any]:
    """The reasoning config a request at this level sends."""
    return {"reasoning": {"effort": convert_thinking_level_to_effort(model, level)}}


def default_thinking_level(model: str) -> ThinkingLevel | None:
    """The level a request without a reasoning effort runs at, where documented."""
    lowered = model.lower()
    if "-pro" not in lowered and any(version in lowered for version in _MEDIUM_DEFAULT_MODELS):
        return ThinkingLevel.MEDIUM
    return None
