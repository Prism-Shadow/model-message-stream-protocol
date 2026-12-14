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
The thinking-level mapping of zai-official: the thinking switch and reasoning effort each level sends
to a GLM model (MMSP-RFC-0014). It imports no SDK, mirroring thinking.ts.
"""

from typing import Any

from ..types import ThinkingLevel


# The GLM generations before 5.3, which take {"type": "disabled"} (GLM-4.7 and GLM-4.5-Air verified live
# 2026-12-13). GLM-5.3 forces thinking and takes only low/high/max, and a generation matched by no row is
# sent what 5.3 takes, so a new one inherits the newest generation's contract. "glm-4" covers GLM-4.x and
# the undotted GLM-4 ids (glm-4-32b-0414-128k); GLM-5 itself is a "glm-5" no ".<minor>" follows, so its
# variants and a gateway's suffixes (glm-5-turbo, glm-5v-turbo, z-ai/glm-5:exacto) count too.
_LEGACY_THINKING_GLM = ("glm-4", "glm-5.1", "glm-5.2")


def is_legacy_thinking_model(model: str) -> bool:
    """Whether the model is a GLM generation before 5.3."""
    # Provider-hosted ids keep their own casing (e.g. SiliconFlow's zai-org/GLM-5.2),
    # so generation detection is case-insensitive.
    lowered = model.lower()
    return any(legacy in lowered for legacy in _LEGACY_THINKING_GLM) or (
        "glm-5" in lowered and "glm-5." not in lowered
    )


def convert_thinking_level_to_config(model: str, thinking_level: ThinkingLevel) -> dict[str, str | bool]:
    """Convert ThinkingLevel enum to GLM's thinking configuration.

    GLM-5.3 uses forced thinking and errors on {"type": "disabled"}, so NONE stays
    enabled there and degrades through the lightest reasoning effort instead
    (llmsdk_docs/glm5_3/docs/thinking.md); the generations before it turn thinking off.
    """
    if thinking_level == ThinkingLevel.NONE and is_legacy_thinking_model(model):
        return {"type": "disabled"}
    return {"type": "enabled", "clear_thinking": False}


def convert_thinking_level_to_reasoning_effort(model: str, thinking_level: ThinkingLevel) -> str | None:
    """Convert ThinkingLevel enum to the reasoning_effort the model accepts.

    GLM-5.3 accepts only low/high/max and errors on anything else, so the client
    clamps to the closest value; NONE rides on low because 5.3 cannot disable
    thinking. GLM-5.2 takes the whole vocabulary but settles low and medium on
    high and xhigh on max (llmsdk_docs/glm5_2/docs/concept-param.md), so it is sent
    the settled value. The generations before 5.2 accept the parameter and ignore it
    (verified live 2026-09-03 on Z.AI, OpenRouter and SiliconFlow), so they are sent
    none (MMSP-RFC-0014 §3.2). NONE disables thinking on every generation before 5.3,
    which leaves no effort to send.
    """
    if is_legacy_thinking_model(model):
        if "glm-5.2" not in model.lower():
            return None
        mapping = {
            ThinkingLevel.LOW: "high",
            ThinkingLevel.MEDIUM: "high",
            ThinkingLevel.HIGH: "high",
            ThinkingLevel.XHIGH: "max",
            ThinkingLevel.MAX: "max",
        }
        return mapping.get(thinking_level)
    mapping = {
        ThinkingLevel.NONE: "low",
        ThinkingLevel.LOW: "low",
        ThinkingLevel.MEDIUM: "high",
        ThinkingLevel.HIGH: "high",
        ThinkingLevel.XHIGH: "max",
        ThinkingLevel.MAX: "max",
    }
    return mapping.get(thinking_level)


def thinking_params(model: str, level: ThinkingLevel) -> dict[str, Any]:
    """The thinking switch and reasoning effort a request at this level sends."""
    params: dict[str, Any] = {"thinking": convert_thinking_level_to_config(model, level)}
    reasoning_effort = convert_thinking_level_to_reasoning_effort(model, level)
    if reasoning_effort is not None:
        params["reasoning_effort"] = reasoning_effort

    return params


def default_thinking_level(model: str) -> ThinkingLevel | None:
    """Without a thinking switch every GLM generation thinks; GLM-5.2 and later at reasoning_effort "max"
    (llmsdk_docs/glm5_2/docs/thinking.md, glm5_4/docs/concept-param.md), and the generations before 5.2,
    which take no effort, as LOW, the level that turns thinking on."""
    if is_legacy_thinking_model(model) and "glm-5.2" not in model.lower():
        return ThinkingLevel.LOW
    return ThinkingLevel.MAX
