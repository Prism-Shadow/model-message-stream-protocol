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
The thinking-level mapping of anthropic-official: the thinking config each level sends to a Claude
model (MMSP-RFC-0014). It imports no SDK, mirroring thinking.ts.
"""

from typing import Any

from ..types import ThinkingLevel


# Generations told apart by explicit version, matched anywhere in the id so Bedrock's
# anthropic.claude-opus-5-5 counts too. NONE takes "disabled" only on the generations listed for
# it: Opus 5.5 and Fable 5.1 always think, "disabled" and "between_tools" returning 400, and
# Fable 5 returns 400 for "disabled" too (verified live 2026-10-23), so the default is adaptive
# thinking at the lowest effort, which every generation from 4.6 on takes. Haiku 5.5 is listed:
# "you can still turn thinking off with `thinking: {"type": "disabled"}` at `high` effort or below"
# (llmsdk_docs/claude5_5/docs/whats-new-haiku-5-5.md). Claude 4.5 has no adaptive thinking
# ("adaptive thinking is not supported on this model", Opus 4.5 and Haiku 4.5 verified live
# 2026-11-19), so it is listed.
# Sonnet 5.5 drops only up-front thinking, with "between_tools".
_BETWEEN_TOOLS = ("sonnet-5-5",)
_DISABLED_THINKING = ("4-5", "4-6", "4-7", "4-8", "haiku-5-5")
# Opus 5 and Sonnet 5, told from their 5.5 successors by the "-5-5" those carry
_DISABLED_THINKING_5_0 = ("opus-5", "sonnet-5")
_CLAUDE_5_5 = ("opus-5-5", "sonnet-5-5")

# What a request without a thinking config runs at. Claude 4.6 through 4.8 do not think
# (llmsdk_docs/claude4_7/docs/whats-new-claude-4-7.md, claude5/docs/migration-guide.md); every
# later generation runs adaptive thinking at its default effort: high on Opus 5 (adaptive without
# a thinking block verified live 2026-10-23), Fable 5, Fable 5.1 and Sonnet 5.5, medium on
# Opus 5.5 and Haiku 5.5 (claude5_5/docs/models-overview.md, claude5/docs/migration-guide.md).
# Sonnet 5's default effort is not documented. First match wins, so a 5.5 or 5.1 id is matched
# before the 5 it contains.
_DEFAULT_THINKING: tuple[tuple[str, ThinkingLevel | None], ...] = (
    ("4-6", ThinkingLevel.NONE),
    ("4-7", ThinkingLevel.NONE),
    ("4-8", ThinkingLevel.NONE),
    ("opus-5-5", ThinkingLevel.MEDIUM),
    ("sonnet-5-5", ThinkingLevel.HIGH),
    ("haiku-5-5", ThinkingLevel.MEDIUM),
    ("fable-5-1", ThinkingLevel.HIGH),
    ("opus-5", ThinkingLevel.HIGH),
    ("sonnet-5", None),
    ("fable-5", ThinkingLevel.HIGH),
)


def _generation(model: str, versions: tuple[str, ...]) -> bool:
    # family routing ignores case, so the generation markers do too
    return any(version in model.lower() for version in versions)


def convert_thinking_level_to_thinking_config(model: str, thinking_level: ThinkingLevel) -> dict[str, Any]:
    """Convert ThinkingLevel enum to Claude's adaptive thinking config."""
    if _generation(model, _BETWEEN_TOOLS):
        none: dict[str, Any] = {"thinking": {"type": "between_tools"}}
    elif _generation(model, _DISABLED_THINKING) or (
        _generation(model, _DISABLED_THINKING_5_0) and not _generation(model, _CLAUDE_5_5)
    ):
        # without a thinking block Opus 5 still runs adaptive thinking (verified live 2026-10-23)
        none = {"thinking": {"type": "disabled"}}
    else:
        none = {"thinking": {"type": "adaptive"}, "output_config": {"effort": "low"}}
    mapping = {
        ThinkingLevel.NONE: none,
        ThinkingLevel.LOW: {"thinking": {"type": "adaptive"}, "output_config": {"effort": "low"}},
        ThinkingLevel.MEDIUM: {"thinking": {"type": "adaptive"}, "output_config": {"effort": "medium"}},
        ThinkingLevel.HIGH: {"thinking": {"type": "adaptive"}, "output_config": {"effort": "high"}},
        # Claude 4.6 has no xhigh effort, so XHIGH degrades to the closest supported level
        ThinkingLevel.XHIGH: {
            "thinking": {"type": "adaptive"},
            "output_config": {"effort": "high" if _generation(model, ("4-6",)) else "xhigh"},
        },
        # every model this client serves is 4.6 or later, and max spans that whole range
        ThinkingLevel.MAX: {"thinking": {"type": "adaptive"}, "output_config": {"effort": "max"}},
    }
    return mapping.get(thinking_level)


def thinking_params(model: str, level: ThinkingLevel) -> dict[str, Any]:
    """The thinking config a request at this level sends."""
    return convert_thinking_level_to_thinking_config(model, level)


def default_thinking_level(model: str) -> ThinkingLevel | None:
    """The level a request without a thinking config runs at, where documented."""
    lowered = model.lower()
    return next((level for version, level in _DEFAULT_THINKING if version in lowered), None)


def thinking_can_disable(model: str) -> bool:
    """Whether ``none`` turns thinking off: Sonnet 5.5's "between_tools" only drops the thinking before the
    first tool call."""
    return not _generation(model, _BETWEEN_TOOLS)
