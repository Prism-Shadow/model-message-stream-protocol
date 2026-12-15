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

# Compatibility for usage written by MMSP 0.5.x and earlier, whose buckets are numbers: each number is
# read as text tokens. Applied where saved trace files are read back (the tracer's file viewer) and
# where a record arrives over the MMSP wire from a peer of 0.5 (decode_wire, and the errors the mmsp
# client raises); kept until MMSP 1.0, then removed with every call to it.

from typing import Any

from ..types import UniMessage, UsageMetadata, text_counts


_BUCKETS = ("cached_tokens", "prompt_tokens", "thoughts_tokens", "response_tokens")


def normalize_legacy_usage(usage: UsageMetadata | dict[str, Any] | None) -> UsageMetadata | None:
    """
    Read the usage of a saved message in the current shape.

    Args:
        usage: The ``usage_metadata`` as saved: buckets that are numbers (MMSP 0.5.x and earlier),
            ``ModalityCounts``, or None.

    Returns:
        The usage with every number read as ``text_counts(n)``; None buckets stay None and
        ``ModalityCounts`` pass through. A missing usage is returned as it is.
    """
    if not usage:
        return usage
    normalized = dict(usage)
    for bucket in _BUCKETS:
        value = usage.get(bucket)
        # bool is an int in Python, and no saved bucket is one
        if isinstance(value, int) and not isinstance(value, bool):
            normalized[bucket] = text_counts(value)
    return normalized


def normalize_legacy_history_usage(messages: list[UniMessage]) -> list[UniMessage]:
    """
    Read the usage of every message of a saved history in the current shape.

    Args:
        messages: The history as saved.

    Returns:
        The messages, each with its usage read by ``normalize_legacy_usage``.
    """
    return [
        message
        if message.get("usage_metadata") is None
        else {**message, "usage_metadata": normalize_legacy_usage(message["usage_metadata"])}
        for message in messages
    ]
