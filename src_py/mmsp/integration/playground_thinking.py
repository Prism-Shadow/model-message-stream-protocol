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
The thinking levels the playground offers for the model, client type and base URL its page has chosen
(MMSP-RFC-0014): a registry row's ``thinking`` where one matches, else what the client derives, so a model
id typed in gets it too. Mirrors playgroundThinking.ts.
"""

import os
from typing import Any

from ..client_thinking import thinking_info
from ..credentials import CLIENT_CREDENTIALS, routed_client_type
from ..registry import list_supported_models


def _trimmed_url(url: str) -> str:
    return url.strip().rstrip("/")


def thinking_choices(model: str | None, client_type: str | None, base_url: str | None) -> dict[str, Any]:
    """
    The thinking choices of a model through a client type and base URL: the row's ``thinking``, left out
    where no level is listed, so that the client sends nothing for any level.

    Args:
        model: The model id
        client_type: The client type the request goes through
        base_url: The base URL typed in, else the client's default endpoint
    """
    if not model or not client_type:
        return {}
    routed = routed_client_type(model, client_type)
    if routed is None:
        return {}

    credentials = CLIENT_CREDENTIALS[routed]
    endpoint = _trimmed_url(base_url or os.getenv(credentials.base_url_env) or credentials.default_base_url)
    for entry in list_supported_models():
        if entry["model"] == model and entry["client"] == client_type and _trimmed_url(entry["base_url"]) == endpoint:
            return {"thinking": entry["thinking"]} if "thinking" in entry else {}

    thinking = thinking_info(model, client_type)
    return {} if thinking is None else {"thinking": thinking}
