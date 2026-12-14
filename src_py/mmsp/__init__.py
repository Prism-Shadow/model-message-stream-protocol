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

from .auto_client import AutoLLMClient
from .client_thinking import (
    applied_thinking_level_for,
    default_thinking_level_for,
    thinking_can_disable_for,
    thinking_levels_for,
)
from .errors import (
    ApiKeyRequiredError,
    ConcurrentCallError,
    EmptyResponseError,
    IncompleteStreamError,
    InvalidMessageError,
    MMSPError,
    ProviderStreamError,
    RoutingError,
    StreamProtocolError,
    ToolCallArgumentParseError,
    UnknownEventError,
    UnsupportedContentError,
    UnsupportedOperationError,
    UnsupportedParameterError,
    UpstreamError,
)
from .legacy import normalize_legacy_messages
from .registry import Currency, Modality, ModelPricing, SupportedModel, list_supported_models
from .types import PromptCaching, ThinkingLevel


__all__ = [
    "ApiKeyRequiredError",
    "AutoLLMClient",
    "ConcurrentCallError",
    "Currency",
    "EmptyResponseError",
    "IncompleteStreamError",
    "InvalidMessageError",
    "MMSPError",
    "Modality",
    "ModelPricing",
    "PromptCaching",
    "ProviderStreamError",
    "RoutingError",
    "StreamProtocolError",
    "SupportedModel",
    "ThinkingLevel",
    "ToolCallArgumentParseError",
    "UnknownEventError",
    "UnsupportedContentError",
    "UnsupportedOperationError",
    "UnsupportedParameterError",
    "UpstreamError",
    "applied_thinking_level_for",
    "default_thinking_level_for",
    "list_supported_models",
    "normalize_legacy_messages",
    "thinking_can_disable_for",
    "thinking_levels_for",
]
