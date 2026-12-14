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
from typing import Any, Literal, Protocol, TypedDict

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

    # Optional: ``thinking_can_disable(model) -> bool``, whether the parameters ``none`` sends turn
    # thinking off; absent means they do. False where the lowest level only asks for the least thinking
    # the model does (Gemini's "minimal", Claude Sonnet 5.5's "between_tools").
    #
    # Optional: ``OMITTED_BY_DEFAULT = True`` for a client whose endpoint varies, so that a request without
    # ``thinking_level`` sends no thinking parameter and leaves the level to the endpoint (openai-chat): it
    # has no default level, and a registry row lists levels only where it states the ones its endpoint
    # takes.


class ThinkingFields(TypedDict, total=False):
    """The thinking fields of a model row (MMSP-RFC-0014 §3.5), each omitted where it does not apply."""

    thinking_levels: list[ThinkingLevel]
    default_thinking_level: ThinkingLevel
    thinking_can_disable: bool
    thinking_omitted_by_default: Literal[True]


def _omitted_by_default(thinking: ClientThinking | None) -> bool:
    """Whether a request without ``thinking_level`` sends nothing through this client."""
    return thinking is not None and bool(getattr(thinking, "OMITTED_BY_DEFAULT", False))


def _client_can_disable(thinking: ClientThinking | None, model: str) -> bool:
    """Whether the parameters ``none`` sends turn thinking off; a client that does not say means they do."""
    can_disable = getattr(thinking, "thinking_can_disable", None) if thinking is not None else None
    return True if can_disable is None else can_disable(model)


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


def median_thinking_level(levels: Sequence[ThinkingLevel]) -> ThinkingLevel | None:
    """The middle one of listed levels, the lower of the two middle ones for an even count: the default of a
    model whose default is not documented (MMSP-RFC-0014 §3.3)."""
    return levels[(len(levels) - 1) // 2] if levels else None


def default_thinking_level_of(thinking: ClientThinking | None, model: str) -> ThinkingLevel | None:
    """
    The default level of a model (MMSP-RFC-0014 §3.3): the listed level of the one its vendor documents,
    else the median of its listed levels. None where the model has no listed levels, and for a client that
    sends nothing without ``thinking_level`` (openai-chat).
    """
    if thinking is None or _omitted_by_default(thinking):
        return None

    documented = thinking.default_thinking_level(model)
    if documented is None:
        return median_thinking_level(thinking_levels_of(thinking, model))
    return applied_thinking_level_of(thinking, model, documented)


def thinking_can_disable_of(
    thinking: ClientThinking | None, model: str, levels: Sequence[ThinkingLevel] | None = None
) -> bool | None:
    """Whether thinking can be turned off on this model, with ``none`` among these levels: False where
    ``none`` is missing or only asks for the least thinking; None where no level is listed."""
    if levels is None:
        levels = thinking_levels_of(thinking, model)
    if len(levels) == 0:
        return None

    return ThinkingLevel.NONE in levels and _client_can_disable(thinking, model)


def thinking_fields_of(
    thinking: ClientThinking | None, model: str, stated: Mapping[str, Any] | None = None
) -> ThinkingFields:
    """
    The thinking fields of a model through a client: its listed levels, or the ones a registry row states,
    with the default level, whether thinking can be turned off, and whether a request without a level sends
    nothing.

    Args:
        thinking: The client's level mapping, or None for a client that sends no thinking parameter
        model: The model id
        stated: The levels and default a registry row states (``thinking_levels``,
            ``default_thinking_level``), where it states them
    """
    stated = stated or {}
    stated_levels = stated.get("thinking_levels")
    if stated_levels is not None:
        levels = list(stated_levels)
    elif _omitted_by_default(thinking):
        levels = []
    else:
        levels = thinking_levels_of(thinking, model)
    if len(levels) == 0:
        return {}

    default_level = stated.get("default_thinking_level")
    if default_level is None:
        default_level = default_thinking_level_of(thinking, model)
    fields: ThinkingFields = {"thinking_levels": levels}
    if default_level is not None and default_level in levels:
        fields["default_thinking_level"] = default_level
    fields["thinking_can_disable"] = thinking_can_disable_of(thinking, model, levels)
    if _omitted_by_default(thinking):
        fields["thinking_omitted_by_default"] = True

    return fields
