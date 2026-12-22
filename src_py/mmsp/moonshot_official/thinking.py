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
The thinking-level mapping of moonshot-official: the thinking switch or reasoning effort each level
sends to a Kimi model (MMSP-RFC-0014). It imports no SDK, mirroring thinking.ts.
"""

from typing import Any

from ..types import ThinkingLevel


# What a request without a thinking setting runs at: the K3 series reasons at reasoning_effort "max"
# (llmsdk_docs/kimi_k3_1/docs/thinking-effort.md) and K2.6 thinks (kimi_k3_1/docs/thinking-models.md);
# K2.5 is not documented, and K2.7 Code has no level to state.
_DEFAULT_THINKING: tuple[tuple[str, ThinkingLevel], ...] = (
    ("k3", ThinkingLevel.MAX),
    ("k2.6", ThinkingLevel.LOW),
)


def is_k2(model: str) -> bool:
    """Whether the model is of the K2 generation, which takes a top-level thinking key; the K3 series uses
    reasoning_effort."""
    return "k2." in model.lower()


# Kimi K2.7 Code always thinks: {"type": "disabled"} is an error (llmsdk_docs/kimi_k3/docs/models-overview.md;
# verified live 2026-12-13: "invalid thinking: only type=enabled is allowed for this model"), so NONE runs as
# every other level there.
_ALWAYS_THINKING = ("k2.7-code",)


def convert_thinking_level_to_thinking_config(model: str, thinking_level: ThinkingLevel) -> dict[str, str]:
    """Convert ThinkingLevel enum to the K2-generation thinking configuration."""
    if thinking_level == ThinkingLevel.NONE and not any(version in model.lower() for version in _ALWAYS_THINKING):
        return {"type": "disabled"}
    mapping = {
        ThinkingLevel.NONE: {"type": "enabled", "keep": "all"},
        ThinkingLevel.LOW: {"type": "enabled", "keep": "all"},
        ThinkingLevel.MEDIUM: {"type": "enabled", "keep": "all"},
        ThinkingLevel.HIGH: {"type": "enabled", "keep": "all"},
        ThinkingLevel.XHIGH: {"type": "enabled", "keep": "all"},
        ThinkingLevel.MAX: {"type": "enabled", "keep": "all"},
    }
    return mapping.get(thinking_level)


def convert_thinking_level_to_reasoning_effort(model: str, thinking_level: ThinkingLevel) -> str:
    """Convert ThinkingLevel enum to Kimi K3's reasoning_effort."""
    # K3.2 Flash always reasons and supports all five efforts (platform.kimi.com/docs/api/models-overview).
    if "k3.2-flash" in model.lower():
        return "low" if thinking_level == ThinkingLevel.NONE else thinking_level

    mapping = {
        # "none" turns reasoning off on K3 and K3.1 (verified live 2026-10-23; the docs list only low/high/max)
        ThinkingLevel.NONE: "none",
        ThinkingLevel.LOW: "low",
        ThinkingLevel.MEDIUM: "high",
        ThinkingLevel.HIGH: "high",
        ThinkingLevel.XHIGH: "max",
        ThinkingLevel.MAX: "max",
    }
    return mapping.get(thinking_level)


def thinking_params(model: str, level: ThinkingLevel) -> dict[str, Any]:
    """The thinking switch (K2) or reasoning effort (K3) a request at this level sends."""
    if is_k2(model):
        return {"thinking": convert_thinking_level_to_thinking_config(model, level)}
    return {"reasoning_effort": convert_thinking_level_to_reasoning_effort(model, level)}


def default_thinking_level(model: str) -> ThinkingLevel | None:
    """The level a request without a thinking setting runs at, where documented."""
    lowered = model.lower()
    return next((level for version, level in _DEFAULT_THINKING if version in lowered), None)
