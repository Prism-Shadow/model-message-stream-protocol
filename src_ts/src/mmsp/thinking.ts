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
 * The thinking-level mapping of the mmsp client, which forwards the level unchanged. The server
 * it calls routes a model id of a known family to its vendor's official client, as Penguin Go
 * does, so such a model's levels and default are that client's, and none where that client takes no
 * thinking parameter; a model of no known family lists all six, which the server's upstream applies
 * (MMSP-RFC-0014 §3.7).
 */

import { routedClientType } from "../credentials";
import { ThinkingLevel } from "../types";
import {
  upstreamDefaultThinkingLevel,
  upstreamThinking,
} from "../upstreamThinking";

/**
 * The thinking parameters the server's upstream sends for the level: its vendor client's where
 * the model's family is known, none where that client takes no thinking parameter (a speech,
 * transcription, web tool, embedding or image model), else the level itself, as the request
 * carries it to the server.
 */
export function thinkingParams(
  model: string,
  level: ThinkingLevel,
): object | undefined {
  const upstream = upstreamThinking(model);
  if (upstream !== null) {
    return upstream.thinking.thinkingParams(upstream.model, level);
  }
  const family = routedClientType(
    model.slice(model.lastIndexOf("/") + 1),
    null,
  );
  return family === null ? { thinking_level: level } : undefined;
}

/**
 * The vendor's documented default where the model's family is known.
 */
export function defaultThinkingLevel(model: string): ThinkingLevel | undefined {
  return upstreamDefaultThinkingLevel(model);
}
