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
 * The thinking-level mapping of openai-official: the reasoning effort each level sends to a GPT
 * model (MMSP-RFC-0014). It imports no SDK, so the registry can read it.
 */

import { THINKING_LEVELS } from "../thinkingLevels";
import { ThinkingLevel } from "../types";

/**
 * The models that take the "none" reasoning effort: GPT-5.1 to GPT-5.6, GPT-6
 * Luna and GPT-6.1 Terra (verified live 2026-10-14 and 2026-11-02). GPT-6
 * Astra, GPT-6.1 Sol, GPT-6.2 Astra and GPT-6.2 Sol reject both "none" and
 * "minimal" with a 400 (verified live 2026-09-09 and 2026-11-18: "Unsupported
 * value: 'none' is not supported with the 'gpt-6-astra' model. Supported values
 * are: 'low', 'medium', 'high', 'xhigh', and 'max'."), so every other model
 * runs NONE at "low", which a new generation inherits. GPT-6.3 Astra documents
 * the same five efforts, "low" to "max" (its model page and OpenRouter's
 * supported_efforts, read 2026-12-11; not probed live). GPT-5 itself refuses
 * "none" too ("Supported values are: 'minimal', 'low', 'medium', and 'high'.",
 * gpt-5-mini verified live 2026-11-19), hence the dot in "gpt-5.".
 */
const NONE_EFFORT_MODELS = ["gpt-5.", "gpt-6-luna", "gpt-6.1-terra"];

/**
 * The lowest and highest effort of the models that take fewer than the others, first match
 * first. GPT-5.4 Pro and GPT-5.5 Pro take only "medium" to "xhigh", and GPT-5.4, its Mini and
 * Nano, and GPT-5.5 stop at "xhigh" ("Unsupported value: 'max' is not supported with the 'gpt-5.4'
 * model. Supported values are: 'none', 'low', 'medium', 'high', and 'xhigh'.", and "Supported
 * values are: 'medium', 'high', and 'xhigh'." for the Pro models; verified live 2026-12-13).
 */
const EFFORT_RANGES: readonly (readonly [
  readonly string[],
  readonly [ThinkingLevel, ThinkingLevel],
])[] = [
  [
    ["gpt-5.4-pro", "gpt-5.5-pro"],
    [ThinkingLevel.MEDIUM, ThinkingLevel.XHIGH],
  ],
  [
    ["gpt-5.4", "gpt-5.5"],
    [ThinkingLevel.NONE, ThinkingLevel.XHIGH],
  ],
];

/**
 * The models whose documented default effort is "medium": GPT-5.5 (llmsdk_docs/gpt5_5/docs/
 * reasoning.md), GPT-5.6 in both reasoning modes (gpt6/docs/reasoning.md), GPT-6 Luna, GPT-6.1 Sol
 * and GPT-6.1 Terra (their gpt6/docs model pages). The other models' pages name no default.
 */
const MEDIUM_DEFAULT_MODELS = [
  "gpt-5.5",
  "gpt-5.6",
  "gpt-6-luna",
  "gpt-6.1-sol",
  "gpt-6.1-terra",
];

/**
 * Convert ThinkingLevel enum to OpenAI's reasoning effort.
 */
export function convertThinkingLevelToEffort(
  model: string,
  requested: ThinkingLevel,
): string {
  // family routing ignores case, so the generation markers do too
  const lowered = model.toLowerCase();
  const effortRange = EFFORT_RANGES.find(([versions]) =>
    versions.some((version) => lowered.includes(version)),
  )?.[1];
  let level = requested;
  if (effortRange !== undefined) {
    // a level outside what the model accepts runs at the nearest end of its range
    const index = THINKING_LEVELS.indexOf(requested);
    const [lowest, highest] = effortRange.map((end) =>
      THINKING_LEVELS.indexOf(end),
    );
    level = THINKING_LEVELS[Math.min(Math.max(index, lowest), highest)];
  }
  if (
    level === ThinkingLevel.NONE &&
    NONE_EFFORT_MODELS.some((version) => lowered.includes(version))
  ) {
    return "none";
  }

  const mapping: { [key: string]: string } = {
    [ThinkingLevel.NONE]: "low",
    [ThinkingLevel.LOW]: "low",
    [ThinkingLevel.MEDIUM]: "medium",
    [ThinkingLevel.HIGH]: "high",
    [ThinkingLevel.XHIGH]: "xhigh",
    [ThinkingLevel.MAX]: "max",
  };
  return mapping[level];
}

/**
 * The reasoning config a request at this level sends.
 */
export function thinkingParams(model: string, level: ThinkingLevel): object {
  return { reasoning: { effort: convertThinkingLevelToEffort(model, level) } };
}

/**
 * The level a request without a reasoning effort runs at, where documented.
 */
export function defaultThinkingLevel(model: string): ThinkingLevel | undefined {
  const lowered = model.toLowerCase();
  return !lowered.includes("-pro") &&
    MEDIUM_DEFAULT_MODELS.some((version) => lowered.includes(version))
    ? ThinkingLevel.MEDIUM
    : undefined;
}
