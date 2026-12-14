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
The thinking-level mapping of minimax-official: the reasoning effort each level sends to a MiniMax
model (MMSP-RFC-0014). It imports no SDK, mirroring thinking.ts.
"""

from typing import Any

from ..types import ThinkingLevel


def _is_m3(model: str) -> bool:
    """Whether the model is the older MiniMax-M3 (3.0), not M3.1 or later."""
    lowered = model.lower()
    return "minimax-m3" in lowered and "minimax-m3." not in lowered


def convert_thinking_level_to_effort(model: str, thinking_level: ThinkingLevel) -> str:
    """Map MMSP thinking levels to the MiniMax reasoning effort vocabulary."""
    if _is_m3(model):
        # Older MiniMax-M3 (3.0) accepts "none" (verified live 2026-12-13) and stops at "high".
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


def thinking_params(model: str, level: ThinkingLevel) -> dict[str, Any]:
    """The reasoning config a request at this level sends."""
    return {"reasoning": {"effort": convert_thinking_level_to_effort(model, level)}}


def default_thinking_level(model: str) -> ThinkingLevel | None:
    """Without an effort, M3.1-Flash and M4 reason at "max" and M3 does not reason
    (llmsdk_docs/minimax_m3/docs/responses-create.md); M2.x is not documented."""
    if _is_m3(model):
        return ThinkingLevel.NONE
    if any(version in model.lower() for version in ("minimax-m3.1", "minimax-m4")):
        return ThinkingLevel.MAX
    return None
