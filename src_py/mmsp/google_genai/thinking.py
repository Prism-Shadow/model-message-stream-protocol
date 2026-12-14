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
The thinking-level mapping of google-genai: the generateContent thinking level each level sends,
clamped to what the model accepts (MMSP-RFC-0014). It imports no SDK, mirroring thinking.ts; its
levels are the values of google-genai's ThinkingLevel.
"""

from typing import Any

from ..google_official.thinking import default_thinking_level as _google_default_thinking_level
from ..google_official.thinking import thinking_can_disable as _google_thinking_can_disable
from ..types import ThinkingLevel


# Gemini thinking levels from weakest to strongest, used to pick the
# closest supported level when a model rejects the requested one.
_GEMINI_LEVEL_ORDER = ("MINIMAL", "LOW", "MEDIUM", "HIGH")

# The models that still take "minimal". Gemini 2.5, every Pro model, 3.7 onward and Gemini 4
# refuse it with a 400, so a model matched by no row gets the LOW/MEDIUM/HIGH that all of them
# take, and a new generation inherits the newest one's levels rather than the oldest's.
_MINIMAL_THINKING_MODELS = (
    "gemini-3-flash",
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.6-flash",
    "gemini-robotics",
)


def supported_thinking_levels(model: str) -> tuple[str, ...]:
    """Thinking levels the target model accepts (llmsdk_docs/gemini4/docs/thinking.md).

    An empty tuple means the model rejects the thinking_level parameter
    entirely, so it must be omitted from the request. The levels stop at HIGH
    even on Hydrogen and Neon: @google/genai 2.x, which the TypeScript package
    accepts, has no XHIGH, and both packages send the same levels.
    """
    # family routing ignores case, so the generation markers do too
    model = model.lower()
    if any(kind in model for kind in ("tts", "embedding")):
        # a speech model takes no thinking config (400, verified live 2026-08-20), and an embedding
        # model is sent none
        return ()
    if "gemini-omni" in model:
        # "minimal" and "medium" are refused: "Allowed values are: high, low." (verified live 2026-11-06)
        return ("LOW", "HIGH")
    if "gemini-nano-banana" in model:
        # "low" and "xhigh" are refused: "Allowed values are: high, medium, minimal." (verified live 2026-11-19)
        return ("MINIMAL", "MEDIUM", "HIGH")
    if "-image" in model:
        return ("MINIMAL", "HIGH")
    if "gemini-2.5" in model:
        # generateContent refuses any level on 2.5, which takes a thinking budget instead: "Thinking level is
        # not supported for this model." (verified live 2026-11-19)
        return ()
    if "gemini-3-pro" in model:
        # The only pro generation without "medium".
        return ("LOW", "HIGH")
    if any(version in model for version in _MINIMAL_THINKING_MODELS):
        return _GEMINI_LEVEL_ORDER
    return ("LOW", "MEDIUM", "HIGH")


def convert_thinking_level(model: str, thinking_level: ThinkingLevel | None) -> str | None:
    """Convert ThinkingLevel enum to the closest Gemini ThinkingLevel the model supports."""
    mapping = {
        ThinkingLevel.NONE: "MINIMAL",
        ThinkingLevel.LOW: "LOW",
        ThinkingLevel.MEDIUM: "MEDIUM",
        ThinkingLevel.HIGH: "HIGH",
        ThinkingLevel.XHIGH: "HIGH",
        # Gemini stops at "high", so both top levels land there before per-model clamping
        ThinkingLevel.MAX: "HIGH",
    }
    level = mapping.get(thinking_level)
    if level is None:
        return None
    supported = supported_thinking_levels(model)
    if not supported:
        # A model that takes no thinking_level at all has nothing to clamp onto, so the
        # parameter is omitted rather than turned into a failed request. thinking_summary
        # is unaffected -- include_thoughts still rides along.
        return None
    if level in supported:
        return level
    # Degrade silently to the nearest supported level; ties round up,
    # e.g. MEDIUM becomes HIGH on gemini-3-pro and NONE maps to LOW on
    # gemini-3.7-flash.
    index = _GEMINI_LEVEL_ORDER.index(level)
    return min(
        supported,
        key=lambda candidate: (
            abs(_GEMINI_LEVEL_ORDER.index(candidate) - index),
            -_GEMINI_LEVEL_ORDER.index(candidate),
        ),
    )


def thinking_params(model: str, level: ThinkingLevel) -> dict[str, Any] | None:
    """The thinking config a request at this level sends; nothing where the model takes no level."""
    thinking_level = convert_thinking_level(model, level)
    return None if thinking_level is None else {"thinking_config": {"thinking_level": thinking_level}}


def default_thinking_level(model: str) -> ThinkingLevel | None:
    """The level a request without a thinking level runs at: Google's models default alike on
    generateContent and the Interactions API."""
    return _google_default_thinking_level(model)


def thinking_can_disable(model: str) -> bool:
    """Whether ``none`` turns thinking off: never, as on the Interactions API."""
    return _google_thinking_can_disable(model)
