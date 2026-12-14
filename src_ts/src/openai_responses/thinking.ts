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
 * The thinking-level mapping of openai-responses: the reasoning effort each level sends, after
 * the plugins a model id alone enables (MMSP-RFC-0014). It imports no SDK, so the registry can
 * read it.
 */

import { ThinkingLevel } from "../types";
import { upstreamNoneLevel, upstreamThinking } from "../upstreamThinking";
import { PLUGINS } from "./plugins";

/**
 * Convert ThinkingLevel enum to the Responses API reasoning effort. `none` runs at the level the
 * model's vendor runs it at where that vendor cannot turn thinking off (MMSP-RFC-0014 §3.7).
 */
export function convertThinkingLevelToEffort(
  model: string,
  thinkingLevel: ThinkingLevel,
): string {
  const level =
    thinkingLevel === ThinkingLevel.NONE
      ? upstreamNoneLevel(model)
      : thinkingLevel;
  const mapping: { [key: string]: string } = {
    [ThinkingLevel.NONE]: "none",
    [ThinkingLevel.LOW]: "low",
    [ThinkingLevel.MEDIUM]: "medium",
    [ThinkingLevel.HIGH]: "high",
    [ThinkingLevel.XHIGH]: "xhigh",
    [ThinkingLevel.MAX]: "max",
  };
  return mapping[level];
}

/**
 * The reasoning config a request at this level sends. A plugin enabled by a host is not run: no
 * base URL is given.
 */
export function thinkingParams(model: string, level: ThinkingLevel): object {
  const params = {
    reasoning: { effort: convertThinkingLevelToEffort(model, level) },
  };
  for (const plugin of PLUGINS) {
    if (plugin.matches(model, "")) plugin.thinkingParams(model, level, params);
  }

  return params;
}

/**
 * Unstated: the endpoint decides what a request without an effort runs at.
 */
export function defaultThinkingLevel(): ThinkingLevel | undefined {
  return undefined;
}

/**
 * Whether `none` turns thinking off: as on the model's vendor where its family is known.
 */
export function thinkingCanDisable(model: string): boolean {
  const upstream = upstreamThinking(model);
  return upstream?.thinking.thinkingCanDisable?.(upstream.model) ?? true;
}
