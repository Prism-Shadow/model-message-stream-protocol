// Copyright 2025 Prism Shadow. and/or its affiliates
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

export { AutoLLMClient } from "./autoClient";
export {
  MMSPError,
  ApiKeyRequiredError,
  ConcurrentCallError,
  EmptyResponseError,
  IncompleteStreamError,
  InvalidMessageError,
  ProviderStreamError,
  RoutingError,
  StreamProtocolError,
  ToolCallArgumentParseError,
  UnknownEventError,
  UnsupportedContentError,
  UnsupportedOperationError,
  UnsupportedParameterError,
  UpstreamError,
} from "./errors";
export {
  listSupportedModels,
  computeCost,
  priceOf,
  Currency,
  Modality,
  ModalityPrices,
  ModelPricing,
  PriceSet,
  SupportedModel,
} from "./registry";
export { thinkingInfo } from "./clientThinking";
export type { ThinkingInfo } from "./thinkingLevels";
export { normalizeLegacyMessages } from "./legacy";
export * from "./types";
