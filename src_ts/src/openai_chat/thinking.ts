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

/**
 * The thinking-level mapping of openai-chat: the `reasoning_effort` each level sends, whose values
 * Chat Completions names after the six (MMSP-RFC-0014 §3.6). It imports no SDK, so the registry
 * can read it.
 *
 * The endpoint behind this client varies, and many do not take the field, so a request without
 * `thinking_level` sends none, and a registry row lists levels only where it states the ones its
 * endpoint takes, with their default.
 */

import { ThinkingLevel } from "../types";
import { upstreamDefaultThinkingLevel } from "../upstreamThinking";

export const statedPerRow = true;

/**
 * The reasoning effort a request at this level sends: the level's own name.
 */
export function thinkingParams(
  _model: string,
  level: ThinkingLevel,
): { reasoning_effort: string } {
  return { reasoning_effort: level };
}

/**
 * The default the model's vendor documents where its family is known, as the same model has on the
 * vendor's endpoint; a registry row's stated default comes first, and the median serves otherwise.
 */
export function defaultThinkingLevel(model: string): ThinkingLevel | undefined {
  return upstreamDefaultThinkingLevel(model);
}
