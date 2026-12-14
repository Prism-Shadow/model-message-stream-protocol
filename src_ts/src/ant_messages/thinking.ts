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
 * The thinking-level mapping of ant-messages: the thinking config each level sends to an
 * Anthropic Messages endpoint (MMSP-RFC-0014). It imports no SDK, so the registry can read it.
 */

import { ThinkingLevel } from "../types";
import { upstreamNoneLevel, upstreamThinking } from "../upstreamThinking";

/**
 * Convert ThinkingLevel enum to the Messages API thinking config. `none` runs at the level the
 * model's vendor runs it at where that vendor cannot turn thinking off (MMSP-RFC-0014 §3.7).
 */
export function convertThinkingLevelToThinkingConfig(
  model: string,
  thinkingLevel: ThinkingLevel,
): {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  [key: string]: any;
} {
  // NONE is explicit rather than omitted because some servers (e.g. Z.AI) think by default
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const mapping: { [key: string]: any } = {
    [ThinkingLevel.NONE]: { thinking: { type: "disabled" } },
    [ThinkingLevel.LOW]: {
      thinking: { type: "adaptive" },
      output_config: { effort: "low" },
    },
    [ThinkingLevel.MEDIUM]: {
      thinking: { type: "adaptive" },
      output_config: { effort: "medium" },
    },
    [ThinkingLevel.HIGH]: {
      thinking: { type: "adaptive" },
      output_config: { effort: "high" },
    },
    [ThinkingLevel.XHIGH]: {
      thinking: { type: "adaptive" },
      output_config: { effort: "xhigh" },
    },
    [ThinkingLevel.MAX]: {
      thinking: { type: "adaptive" },
      output_config: { effort: "max" },
    },
  };
  return mapping[
    thinkingLevel === ThinkingLevel.NONE
      ? upstreamNoneLevel(model)
      : thinkingLevel
  ];
}

/**
 * The thinking config a request at this level sends; the plugins of ant-messages are enabled by
 * host and leave it alone.
 */
export function thinkingParams(model: string, level: ThinkingLevel): object {
  return convertThinkingLevelToThinkingConfig(model, level);
}

/**
 * Unstated: the endpoint decides what a request without a thinking config runs at.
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
