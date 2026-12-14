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
The thinking-level mapping of the mmsp client, which forwards the level unchanged: the server it calls
applies its upstream's levels (MMSP-RFC-0014 §3.7).
"""

from typing import Any

from ..types import ThinkingLevel


def thinking_params(model: str, level: ThinkingLevel) -> dict[str, Any]:
    """The level itself, as the request carries it to the server."""
    return {"thinking_level": ThinkingLevel(level).value}


def default_thinking_level(model: str) -> ThinkingLevel | None:
    """Unstated: the server's upstream decides."""
    return None
