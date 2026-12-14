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
The thinking levels of any model id and client type (MMSP-RFC-0014 §3.4): the client is picked as
AutoLLMClient picks it, and its folder's thinking module says what each level sends.
"""

from collections.abc import Mapping
from typing import Any

from .ant_messages import thinking as ant_messages
from .anthropic_official import thinking as anthropic_official
from .credentials import routed_client_type
from .deepseek_official import thinking as deepseek_official
from .errors import RoutingError
from .google_genai import thinking as google_genai
from .google_official import thinking as google_official
from .minimax_official import thinking as minimax_official
from .mmsp import thinking as mmsp
from .moonshot_official import thinking as moonshot_official
from .openai_chat import thinking as openai_chat
from .openai_chat_vllm_adapter import thinking as openai_chat_vllm_adapter
from .openai_official import thinking as openai_official
from .openai_responses import thinking as openai_responses
from .thinking_levels import (
    ClientThinking,
    ThinkingFields,
    applied_thinking_level_of,
    default_thinking_level_of,
    thinking_can_disable_of,
    thinking_fields_of,
    thinking_levels_of,
)
from .types import ThinkingLevel
from .zai_official import thinking as zai_official


# The level mapping of each client type that sends a thinking parameter; every other client type sends
# none.
_CLIENT_THINKING: dict[str, ClientThinking] = {
    "openai-official": openai_official,
    "anthropic-official": anthropic_official,
    "google-official": google_official,
    "zai-official": zai_official,
    "moonshot-official": moonshot_official,
    "deepseek-official": deepseek_official,
    "minimax-official": minimax_official,
    "openai-responses": openai_responses,
    "openai-chat": openai_chat,
    "openai-chat-vllm-adapter": openai_chat_vllm_adapter,
    "ant-messages": ant_messages,
    "google-genai": google_genai,
    "mmsp": mmsp,
}


def _client_thinking(model: str, client_type: str | None) -> ClientThinking | None:
    """
    The level mapping of the client AutoLLMClient would build for this model id and client type, reading
    no CLIENT_TYPE; None for a client that sends no thinking parameter.

    Raises:
        RoutingError: The client type is unknown, or none is given and the model id's family is not known.
    """
    routed = routed_client_type(model, client_type)
    if routed is None:
        if client_type:
            raise RoutingError(model, client_type, f"Unknown client type {client_type!r}.")
        raise RoutingError(model, None, f"No client for model {model!r}: its family is not known. Pass a client type.")

    return _CLIENT_THINKING.get(routed)


def thinking_levels_for(model: str, client_type: str | None = None) -> list[ThinkingLevel]:
    """
    The thinking levels that send distinct thinking parameters to this model through this client type,
    from lowest to highest; empty where the client sends no thinking parameter or the same one for every
    level. Works for any model id, not only registry rows.

    Args:
        model: The model id
        client_type: The client type, or None to route by the model id's family

    Raises:
        RoutingError: Where AutoLLMClient would raise it.
    """
    return thinking_levels_of(_client_thinking(model, client_type), model)


def applied_thinking_level_for(model: str, client_type: str | None, level: ThinkingLevel) -> ThinkingLevel | None:
    """
    The listed level a request at this level runs as on this model and client type; None where the model
    has no listed levels.

    Raises:
        RoutingError: Where AutoLLMClient would raise it.
    """
    return applied_thinking_level_of(_client_thinking(model, client_type), model, level)


def default_thinking_level_for(model: str, client_type: str | None = None) -> ThinkingLevel | None:
    """
    The default level of this model through this client type (MMSP-RFC-0014 §3.3): the listed level of the
    one its vendor documents, else the median of its listed levels, the higher middle one for an even count.
    None where the model has no listed levels, and for openai-chat, whose request without a level sends
    nothing.

    Raises:
        RoutingError: Where AutoLLMClient would raise it.
    """
    return default_thinking_level_of(_client_thinking(model, client_type), model)


def thinking_can_disable_for(model: str, client_type: str | None = None) -> bool | None:
    """
    Whether thinking can be turned off on this model through this client type: True where ``none`` is listed
    and turns it off; False where ``none`` is missing or only asks for the least thinking (Gemini's
    "minimal", Claude Sonnet 5.5's "between_tools"); None where no level is listed.

    Raises:
        RoutingError: Where AutoLLMClient would raise it.
    """
    return thinking_can_disable_of(_client_thinking(model, client_type), model)


def thinking_fields_for(
    model: str, client_type: str | None, stated: Mapping[str, Any] | None = None
) -> ThinkingFields:
    """
    The thinking fields of a registry or server row: what its client derives, or the levels and default the
    row states (MMSP-RFC-0014 §3.5).

    Raises:
        RoutingError: Where AutoLLMClient would raise it.
    """
    return thinking_fields_of(_client_thinking(model, client_type), model, stated)
