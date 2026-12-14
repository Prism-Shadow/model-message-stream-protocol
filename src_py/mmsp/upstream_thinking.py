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
The level mapping of the vendor model behind a gateway or the MMSP relay (MMSP-RFC-0014 §3.7): the
official client the model id's family names, read as that client reads the id.

It reads only the official clients' thinking modules, mirroring upstreamThinking.ts, so the gateway
modules that read it stay importable by the registry.
"""

from .anthropic_official import thinking as anthropic_official
from .credentials import routed_client_type
from .deepseek_official import thinking as deepseek_official
from .google_official import thinking as google_official
from .minimax_official import thinking as minimax_official
from .moonshot_official import thinking as moonshot_official
from .openai_official import thinking as openai_official
from .thinking_levels import (
    ClientThinking,
    applied_thinking_level_of,
    thinking_can_disable_of,
    thinking_levels_of,
)
from .types import ThinkingLevel
from .zai_official import thinking as zai_official


_OFFICIAL_THINKING: dict[str, ClientThinking] = {
    "openai-official": openai_official,
    "anthropic-official": anthropic_official,
    "google-official": google_official,
    "zai-official": zai_official,
    "moonshot-official": moonshot_official,
    "deepseek-official": deepseek_official,
    "minimax-official": minimax_official,
}


def upstream_thinking(model: str) -> tuple[ClientThinking, str] | None:
    """
    The official client's mapping for the model a gateway serves under this id, with the id as that client
    knows it: without an owner prefix ("anthropic/claude-opus-5.5"), and with a Claude version's dots
    written as Anthropic's dashes ("claude-opus-5-5"). None where the id's family is not known or its
    client sends no thinking parameter.

    Returns:
        The official client's level mapping and the model id as it knows it, or None
    """
    model_id = model.rsplit("/", 1)[-1]
    if model_id.lower().startswith("claude-"):
        model_id = model_id.replace(".", "-")
    routed = routed_client_type(model_id, None)
    thinking = None if routed is None else _OFFICIAL_THINKING.get(routed)
    return None if thinking is None else (thinking, model_id)


def upstream_none_level(model: str) -> ThinkingLevel:
    """
    The level a gateway sends for ``none`` on this model: ``none`` where its vendor can turn thinking off,
    else the lowest level above it that the vendor lists. Claude Opus 5.5 always thinks, and OpenRouter
    answers its ``none`` with 400 "Reasoning is mandatory for this endpoint and cannot be disabled"
    (verified live 2026-12-13), so a gateway runs it at ``low``, as anthropic-official does; Gemini's
    "minimal" and Sonnet 5.5's "between_tools" have no gateway effort, so those run at ``low`` too. A model
    of no known family keeps ``none``.
    """
    upstream = upstream_thinking(model)
    if upstream is None:
        return ThinkingLevel.NONE

    thinking, model_id = upstream
    levels = thinking_levels_of(thinking, model_id)
    applied = applied_thinking_level_of(thinking, model_id, ThinkingLevel.NONE)
    if applied is None:
        return ThinkingLevel.NONE
    if applied != ThinkingLevel.NONE:
        return applied

    if thinking_can_disable_of(thinking, model_id, levels):
        return ThinkingLevel.NONE
    return levels[1] if len(levels) > 1 else ThinkingLevel.NONE
