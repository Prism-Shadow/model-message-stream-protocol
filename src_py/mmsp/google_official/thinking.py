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
The thinking-level mapping of google-official: the Gemini thinking level each level sends, clamped to
what the model accepts (MMSP-RFC-0014). It imports no SDK, mirroring thinking.ts.
"""

from typing import Any

from ..types import ThinkingLevel


# Gemini thinking levels from weakest to strongest, used to pick the
# closest supported level when a model rejects the requested one.
_GEMINI_LEVEL_ORDER = ("minimal", "low", "medium", "high", "xhigh")

# The models that still take "minimal". Gemini 2.5, every Pro model, 3.7 onward and Gemini 4
# refuse it with a 400, so a model matched by no row gets the low/medium/high that all of them
# take, and a new generation inherits the newest one's levels rather than the oldest's.
_MINIMAL_THINKING_MODELS = (
    "gemini-3-flash",
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.6-flash",
    "gemini-robotics",
)

# What a request without a thinking level runs at, from each model's page: "high" on Gemini 3
# Flash, 3.1 Pro, Neon and Hydrogen, "medium" on 3.6 to 3.8 Flash, Argon, Carbon and Nano Banana,
# "minimal" on the Flash-Lite and Flash Image models (llmsdk_docs/gemini3*, gemini4,
# gemini_interactions). No level sends "minimal", so those take the median of their levels, as
# Gemini Omni does, whose default is not documented. First match wins, so an image model is
# matched before the Flash-Lite it may contain.
_DEFAULT_THINKING: tuple[tuple[str, ThinkingLevel | None], ...] = (
    ("gemini-nano-banana", ThinkingLevel.MEDIUM),
    ("-image", None),
    ("gemini-3.1-flash-lite", None),
    ("gemini-3.5-flash-lite", None),
    ("gemini-3-flash", ThinkingLevel.HIGH),
    ("gemini-3.1-pro", ThinkingLevel.HIGH),
    ("gemini-3.6-flash", ThinkingLevel.MEDIUM),
    ("gemini-3.7-flash", ThinkingLevel.MEDIUM),
    ("gemini-3.8-flash", ThinkingLevel.MEDIUM),
    ("gemini-4-neon", ThinkingLevel.HIGH),
    ("gemini-4-hydrogen", ThinkingLevel.HIGH),
    ("gemini-4-argon", ThinkingLevel.MEDIUM),
    ("gemini-4-carbon", ThinkingLevel.MEDIUM),
)


def supported_thinking_levels(model: str) -> tuple[str, ...]:
    """Thinking levels the target model accepts (llmsdk_docs/gemini4/docs/thinking.md).

    An empty tuple means the model rejects the thinking_level parameter
    entirely, so it must be omitted from the request.
    """
    # family routing ignores case, so the generation markers do too
    model = model.lower()
    if any(kind in model for kind in ("tts", "embedding")):
        # a speech model takes no thinking config (400, verified live 2026-08-20), and an embedding
        # model is sent none
        return ()
    if "gemini-omni" in model:
        # "minimal" and "medium" are refused: "Allowed values are: high, low." (verified live 2026-11-06)
        return ("low", "high")
    if "gemini-nano-banana" in model:
        # "low" and "xhigh" are refused: "Allowed values are: high, medium, minimal." (verified live 2026-11-19)
        # on Nano Banana 2.1, and Nano Banana 3 refuses them too (verified live 2026-12-09)
        return ("minimal", "medium", "high")
    if "-image" in model:
        return ("minimal", "high")
    if any(version in model for version in ("gemini-3-pro", "gemini-2.5")):
        # "medium" is refused too: "Allowed values are: high, low." (2.5 Flash and Pro verified live 2026-11-19)
        return ("low", "high")
    if any(version in model for version in ("gemini-4-hydrogen", "gemini-4-neon")):
        # the generations with "xhigh"; "minimal" and "max" are refused (verified live 2026-11-16 and 2026-11-19)
        return ("low", "medium", "high", "xhigh")
    if any(version in model for version in _MINIMAL_THINKING_MODELS):
        return ("minimal", "low", "medium", "high")
    return ("low", "medium", "high")


def convert_thinking_level(model: str, thinking_level: ThinkingLevel | None) -> str | None:
    """Convert ThinkingLevel enum to the closest Gemini thinking level the model supports."""
    mapping = {
        # "minimal" still thinks, so ``none`` runs as the lowest level above it (MMSP-RFC-0014 §3.1)
        ThinkingLevel.NONE: "low",
        ThinkingLevel.LOW: "low",
        ThinkingLevel.MEDIUM: "medium",
        ThinkingLevel.HIGH: "high",
        ThinkingLevel.XHIGH: "xhigh",
        # Gemini stops at "xhigh", which only Hydrogen and Neon take; the clamping below runs both
        # top levels at "high" on every other model
        ThinkingLevel.MAX: "xhigh",
    }
    level = mapping.get(thinking_level)
    if level is None:
        return None
    # "minimal" is never sent: it is not a level MMSP lists
    supported = tuple(accepted for accepted in supported_thinking_levels(model) if accepted != "minimal")
    if not supported:
        # A model that takes no thinking_level at all has nothing to clamp onto, so the
        # parameter is omitted rather than turned into a failed request. thinking_summary
        # is unaffected -- thinking_summaries still rides along.
        return None
    if level in supported:
        return level
    # Degrade silently to the nearest supported level; ties round up,
    # e.g. MEDIUM becomes HIGH on gemini-3-pro and NONE runs at HIGH on the
    # Flash Image models.
    index = _GEMINI_LEVEL_ORDER.index(level)
    return min(
        supported,
        key=lambda candidate: (
            abs(_GEMINI_LEVEL_ORDER.index(candidate) - index),
            -_GEMINI_LEVEL_ORDER.index(candidate),
        ),
    )


def thinking_params(model: str, level: ThinkingLevel) -> dict[str, Any] | None:
    """The generation config a request at this level sends; nothing where the model takes no level."""
    thinking_level = convert_thinking_level(model, level)
    return None if thinking_level is None else {"generation_config": {"thinking_level": thinking_level}}


def default_thinking_level(model: str) -> ThinkingLevel | None:
    """The level a request without a thinking level runs at, where documented."""
    lowered = model.lower()
    return next((level for version, level in _DEFAULT_THINKING if version in lowered), None)
