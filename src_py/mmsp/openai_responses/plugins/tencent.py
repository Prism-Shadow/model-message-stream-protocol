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

from typing import Any

from ...plugin import ClientPlugin
from ...types import ThinkingLevel, UniConfig


class TencentPlugin(ClientPlugin):
    """Hy4.1 Flash takes none or high on Responses (OpenRouter GET /api/v1/models, 2026-12-30)."""

    models = r"^(?:tencent/)?hy4\.1-flash$"

    @classmethod
    def thinking_params(cls, model: str, level: ThinkingLevel, params: dict[str, Any]) -> None:
        if level != ThinkingLevel.NONE:
            params["reasoning"]["effort"] = "high"

    async def on_request(self, config: UniConfig, request: dict[str, Any]) -> None:
        if config.get("thinking_level") is not None:
            self.thinking_params(self.model, config["thinking_level"], request)
