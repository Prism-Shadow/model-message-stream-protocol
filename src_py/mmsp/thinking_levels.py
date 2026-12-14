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
from collections.abc import Mapping, Sequence
from typing import Any, Protocol, TypedDict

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
        the model id alone enables; None where it sends nothing. Where the model cannot turn thinking off,
        ``none`` sends what the lowest level above it sends, so ``none`` is listed exactly where it turns
        thinking off (MMSP-RFC-0014 §3.1)."""
        ...

    def default_thinking_level(self, model: str) -> ThinkingLevel | None:
        """The level whose thinking parameters ask for what the upstream does when a request carries none,
        where the vendor documents it or a live call recorded it; None otherwise."""
        ...

    # Optional: ``STATED_PER_ROW = True`` for a client whose endpoint varies (openai-chat): a registry row
    # lists levels only where it states the ones its endpoint takes, with their default.


class ThinkingInfo(TypedDict):
    """
    The thinking levels of a model through a client (MMSP-RFC-0014 §3.4).

    Attributes:
        levels: The levels that send distinct thinking parameters, from lowest to highest; ``none`` is among
            them only where it turns thinking off.
        default: The level a host preselects: the one the vendor documents for a request without a level,
            else the median of ``levels`` (the higher middle one for an even count). Always one of ``levels``.
        appliesAs: Each level not in ``levels`` that runs as one of them, with the level it runs as. A level in
            neither is not sent (an ``openai-chat`` catalog row sends only the levels it lists). The key is
            spelled as in TypeScript, so that both servers list the same JSON.
    """

    levels: list[ThinkingLevel]
    default: ThinkingLevel
    appliesAs: dict[ThinkingLevel, ThinkingLevel]


def _stated_per_row(thinking: ClientThinking | None) -> bool:
    """Whether a registry row states the levels this client's endpoint takes."""
    return thinking is not None and bool(getattr(thinking, "STATED_PER_ROW", False))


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
        A dict from each level to the level it runs as; empty when all six send the same parameters and
        those name no level
    """
    if thinking is None:
        return {}

    groups: dict[str, tuple[list[ThinkingLevel], Any]] = {}
    for level in THINKING_LEVELS:
        params = thinking.thinking_params(model, level)
        key = json.dumps(params, sort_keys=True)
        groups.setdefault(key, ([], params))[0].append(level)
    applied: dict[ThinkingLevel, ThinkingLevel] = {}
    if len(groups) == 1:
        # a model that runs every level alike lists that level where its parameters name it (Gemini
        # Flash Image's "high"), and none otherwise
        ((levels, params),) = groups.values()
        values = _string_values(params, set())
        named = next((level for level in levels if level.value in values), None)
        if named is not None:
            for level in levels:
                applied[level] = named
        return applied

    for levels, params in groups.values():
        # the level the parameters name, else the lowest of the group
        values = _string_values(params, set())
        listed = next((level for level in levels if level.value in values), levels[0])
        for level in levels:
            applied[level] = listed

    return applied


def thinking_levels_of(thinking: ClientThinking | None, model: str) -> list[ThinkingLevel]:
    """The listed levels of a model, from lowest to highest; empty where the client sends no thinking
    parameter, or the same parameters naming no level for every level."""
    listed = set(applied_thinking_levels(thinking, model).values())
    return [level for level in THINKING_LEVELS if level in listed]


def applied_thinking_level_of(
    thinking: ClientThinking | None, model: str, level: ThinkingLevel
) -> ThinkingLevel | None:
    """The level a request at this level runs as; None where the model has no listed levels."""
    return applied_thinking_levels(thinking, model).get(level)


def median_thinking_level(levels: Sequence[ThinkingLevel]) -> ThinkingLevel | None:
    """The middle one of listed levels, the higher of the two middle ones for an even count: the default of a
    model whose default is not documented (MMSP-RFC-0014 §3.3)."""
    return levels[len(levels) // 2] if levels else None


def _documented_thinking_level_of(thinking: ClientThinking | None, model: str) -> ThinkingLevel | None:
    """The listed level of the default the vendor documents, a gateway's included; None where none is
    documented or the model has no listed levels."""
    documented = thinking.default_thinking_level(model) if thinking is not None else None
    return None if documented is None else applied_thinking_level_of(thinking, model, documented)


def thinking_info_of(
    thinking: ClientThinking | None, model: str, stated: Mapping[str, Any] | None = None
) -> ThinkingInfo | None:
    """
    The thinking levels of a model through a client, or the ones a registry row states; None where no level
    is listed, so that nothing is sent. Given a row's fields, a client that sends a level only where a row
    lists it (openai-chat) lists nothing for a row that states no levels.

    Args:
        thinking: The client's level mapping, or None for a client that sends no thinking parameter
        model: The model id
        stated: The levels and default a registry row states (``levels``, ``default``), for a registry or server
            row
    """
    stated_levels = None if stated is None else stated.get("levels")
    if stated_levels is not None:
        levels = list(stated_levels)
    elif stated is not None and _stated_per_row(thinking):
        levels = []
    else:
        levels = thinking_levels_of(thinking, model)
    if len(levels) == 0:
        return None

    # the stated default, else the documented one where the row lists it, else the median of the row's own
    # levels
    documented = None if stated is None else stated.get("default")
    if documented is None:
        documented = _documented_thinking_level_of(thinking, model)
    default_level = documented if documented is not None and documented in levels else median_thinking_level(levels)
    applies_as: dict[ThinkingLevel, ThinkingLevel] = {}
    for level in THINKING_LEVELS:
        if level in levels:
            continue
        applied = applied_thinking_level_of(thinking, model, level)
        if applied is not None and applied in levels:
            applies_as[level] = applied
    return {"levels": levels, "default": default_level or levels[0], "appliesAs": applies_as}
