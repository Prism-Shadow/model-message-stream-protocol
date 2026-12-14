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
The thinking-level mapping of ant-messages: the thinking config each level sends to an Anthropic
Messages endpoint (MMSP-RFC-0014). It imports no SDK, mirroring thinking.ts.
"""

from typing import Any

from ..types import ThinkingLevel
from ..upstream_thinking import upstream_none_level, upstream_thinking


def convert_thinking_level_to_thinking_config(model: str, thinking_level: ThinkingLevel) -> dict[str, Any]:
    """Convert ThinkingLevel enum to the Messages API thinking config. ``none`` runs at the level the model's
    vendor runs it at where that vendor cannot turn thinking off (MMSP-RFC-0014 §3.7)."""
    # NONE is explicit rather than omitted because some servers (e.g. Z.AI) think by default
    mapping = {
        ThinkingLevel.NONE: {"thinking": {"type": "disabled"}},
        ThinkingLevel.LOW: {"thinking": {"type": "adaptive"}, "output_config": {"effort": "low"}},
        ThinkingLevel.MEDIUM: {"thinking": {"type": "adaptive"}, "output_config": {"effort": "medium"}},
        ThinkingLevel.HIGH: {"thinking": {"type": "adaptive"}, "output_config": {"effort": "high"}},
        ThinkingLevel.XHIGH: {"thinking": {"type": "adaptive"}, "output_config": {"effort": "xhigh"}},
        ThinkingLevel.MAX: {"thinking": {"type": "adaptive"}, "output_config": {"effort": "max"}},
    }
    return mapping.get(upstream_none_level(model) if thinking_level == ThinkingLevel.NONE else thinking_level)


def thinking_params(model: str, level: ThinkingLevel) -> dict[str, Any]:
    """The thinking config a request at this level sends; the plugins of ant-messages are enabled by host and
    leave it alone."""
    return convert_thinking_level_to_thinking_config(model, level)


def default_thinking_level(model: str) -> ThinkingLevel | None:
    """Unstated: the endpoint decides what a request without a thinking config runs at."""
    return None


def thinking_can_disable(model: str) -> bool:
    """Whether ``none`` turns thinking off: as on the model's vendor where its family is known."""
    upstream = upstream_thinking(model)
    if upstream is None:
        return True
    thinking, model_id = upstream
    can_disable = getattr(thinking, "thinking_can_disable", None)
    return True if can_disable is None else can_disable(model_id)
