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
The thinking-level mapping of openai-responses: the reasoning effort each level sends, after the
plugins a model id alone enables (MMSP-RFC-0014). It imports no SDK, mirroring thinking.ts.
"""

from typing import Any

from ..types import ThinkingLevel
from ..upstream_thinking import upstream_none_level, upstream_thinking
from .plugins import PLUGINS


def convert_thinking_level_to_effort(model: str, thinking_level: ThinkingLevel) -> str:
    """Convert ThinkingLevel enum to the Responses API reasoning effort. ``none`` runs at the level the model's
    vendor runs it at where that vendor cannot turn thinking off (MMSP-RFC-0014 §3.7)."""
    level = upstream_none_level(model) if thinking_level == ThinkingLevel.NONE else thinking_level
    mapping = {
        ThinkingLevel.NONE: "none",
        ThinkingLevel.LOW: "low",
        ThinkingLevel.MEDIUM: "medium",
        ThinkingLevel.HIGH: "high",
        ThinkingLevel.XHIGH: "xhigh",
        ThinkingLevel.MAX: "max",
    }
    return mapping.get(level)


def thinking_params(model: str, level: ThinkingLevel) -> dict[str, Any]:
    """The reasoning config a request at this level sends. A plugin enabled by a host is not run: no base
    URL is given."""
    params: dict[str, Any] = {"reasoning": {"effort": convert_thinking_level_to_effort(model, level)}}
    for plugin in PLUGINS:
        if plugin.matches(model, ""):
            plugin.thinking_params(model, level, params)

    return params


def default_thinking_level(model: str) -> ThinkingLevel | None:
    """Unstated: the endpoint decides what a request without an effort runs at."""
    return None


def thinking_can_disable(model: str) -> bool:
    """Whether ``none`` turns thinking off: as on the model's vendor where its family is known."""
    upstream = upstream_thinking(model)
    if upstream is None:
        return True
    thinking, model_id = upstream
    can_disable = getattr(thinking, "thinking_can_disable", None)
    return True if can_disable is None else can_disable(model_id)
