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
The thinking-level mapping of deepseek-official: the reasoning effort each level sends to DeepSeek V4
(MMSP-RFC-0014). It imports no SDK, mirroring thinking.ts.
"""

from typing import Any

from ..types import ThinkingLevel


def convert_thinking_level_to_effort(thinking_level: ThinkingLevel) -> str:
    """Convert ThinkingLevel enum to DeepSeek's reasoning effort.

    DeepSeek accepts low/high/max and maps medium and xhigh onto high server-side
    (llmsdk_docs/deepseek_v4/docs/thinking-mode.md), so this sends the value the
    server would settle on anyway. Effort "none" is what turns thinking off on this
    endpoint: the Chat Completions `thinking` toggle is ignored here (verified live
    2026-08-21).
    """
    mapping = {
        ThinkingLevel.NONE: "none",
        ThinkingLevel.LOW: "low",
        ThinkingLevel.MEDIUM: "high",
        ThinkingLevel.HIGH: "high",
        ThinkingLevel.XHIGH: "high",
        ThinkingLevel.MAX: "max",
    }
    return mapping.get(thinking_level)


def thinking_params(model: str, level: ThinkingLevel) -> dict[str, Any]:
    """The reasoning config a request at this level sends."""
    return {"reasoning": {"effort": convert_thinking_level_to_effort(level)}}


def default_thinking_level(model: str) -> ThinkingLevel | None:
    """Without an effort, V4 thinks at "high" (llmsdk_docs/deepseek_v4/docs/thinking-mode.md)."""
    return ThinkingLevel.HIGH
