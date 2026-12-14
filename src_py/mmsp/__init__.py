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
from .client_thinking import thinking_info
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
from .registry import (
    Currency,
    Modality,
    ModalityPrices,
    ModelPricing,
    PriceSet,
    SupportedModel,
    compute_cost,
    list_supported_models,
    price_of,
)
from .thinking_levels import ThinkingInfo
from .types import (
    ModalityCounts,
    PromptCaching,
    ThinkingLevel,
    UsageMetadata,
    UsageModality,
    add_modality_counts,
    empty_modality_counts,
    sum_modality_counts,
    text_counts,
)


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
    "ModalityCounts",
    "ModalityPrices",
    "ModelPricing",
    "PriceSet",
    "PromptCaching",
    "ProviderStreamError",
    "RoutingError",
    "StreamProtocolError",
    "SupportedModel",
    "ThinkingInfo",
    "ThinkingLevel",
    "ToolCallArgumentParseError",
    "UnknownEventError",
    "UnsupportedContentError",
    "UnsupportedOperationError",
    "UnsupportedParameterError",
    "UpstreamError",
    "UsageMetadata",
    "UsageModality",
    "add_modality_counts",
    "compute_cost",
    "empty_modality_counts",
    "list_supported_models",
    "normalize_legacy_messages",
    "price_of",
    "sum_modality_counts",
    "text_counts",
    "thinking_info",
]
