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
The thinking levels of a model, derived from the thinking parameters its client sends for each of
the six (MMSP-RFC-0014 §3.1).

This module imports no client and no SDK, mirroring thinkingLevels.ts, which the registry and the
site read without the SDKs.
"""

import json
from typing import Any, Protocol

from .types import ThinkingLevel


THINKING_LEVELS: tuple[ThinkingLevel, ...] = (
    ThinkingLevel.NONE,
    ThinkingLevel.LOW,
    ThinkingLevel.MEDIUM,
    ThinkingLevel.HIGH,
    ThinkingLevel.XHIGH,
    ThinkingLevel.MAX,
)
"""The six thinking levels, from lowest to highest."""


class ClientThinking(Protocol):
    """A client's level mapping, as its folder's ``thinking`` module provides it."""

    def thinking_params(self, model: str, level: ThinkingLevel) -> dict[str, Any] | None:
        """The part of a request the client builds from ``thinking_level`` for this model, after the plugins
        the model id alone enables; None where it sends nothing."""
        ...

    def default_thinking_level(self, model: str) -> ThinkingLevel | None:
        """The level whose thinking parameters ask for what the upstream does when a request carries none,
        where the vendor documents it or a live call recorded it; None otherwise."""
        ...


def _string_values(value: Any, found: set[str]) -> set[str]:
    """Every string value inside a value, lowercased."""
    if isinstance(value, str):
        found.add(value.lower())
    elif isinstance(value, dict):
        for inner in value.values():
            _string_values(inner, found)
    elif isinstance(value, (list, tuple)):
        for inner in value:
            _string_values(inner, found)

    return found


def applied_thinking_levels(thinking: ClientThinking | None, model: str) -> dict[ThinkingLevel, ThinkingLevel]:
    """
    The applied level of each of the six levels: the listed level of its group (MMSP-RFC-0014 §3.1).

    Args:
        thinking: The client's level mapping, or None for a client that sends no thinking parameter
        model: The model id

    Returns:
        A dict from each level to the level it runs as; empty when all six send the same
    """
    if thinking is None:
        return {}

    groups: dict[str, tuple[list[ThinkingLevel], Any]] = {}
    for level in THINKING_LEVELS:
        params = thinking.thinking_params(model, level)
        key = json.dumps(params, sort_keys=True)
        groups.setdefault(key, ([], params))[0].append(level)
    if len(groups) == 1:
        return {}

    applied: dict[ThinkingLevel, ThinkingLevel] = {}
    for levels, params in groups.values():
        # the level the parameters name, else the lowest of the group
        values = _string_values(params, set())
        listed = next((level for level in levels if level.value in values), levels[0])
        for level in levels:
            applied[level] = listed

    return applied


def thinking_levels_of(thinking: ClientThinking | None, model: str) -> list[ThinkingLevel]:
    """The listed levels of a model, from lowest to highest; empty where the client sends no thinking
    parameter or the same one for every level."""
    listed = set(applied_thinking_levels(thinking, model).values())
    return [level for level in THINKING_LEVELS if level in listed]


def applied_thinking_level_of(
    thinking: ClientThinking | None, model: str, level: ThinkingLevel
) -> ThinkingLevel | None:
    """The level a request at this level runs as; None where the model has no listed levels."""
    return applied_thinking_levels(thinking, model).get(level)


def default_thinking_level_of(thinking: ClientThinking | None, model: str) -> ThinkingLevel | None:
    """The listed level a request without ``thinking_level`` runs at; None where the client states none or
    the model has no listed levels."""
    level = thinking.default_thinking_level(model) if thinking is not None else None
    return None if level is None else applied_thinking_level_of(thinking, model, level)
