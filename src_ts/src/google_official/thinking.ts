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
 * The thinking-level mapping of google-official: the Gemini thinking level each level sends,
 * clamped to what the model accepts (MMSP-RFC-0014). It imports no SDK, so the registry can read
 * it.
 */

import { ThinkingLevel } from "../types";

export type GeminiThinkingLevel =
  "minimal" | "low" | "medium" | "high" | "xhigh";

// Gemini thinking levels from weakest to strongest, used to pick the
// closest supported level when a model rejects the requested one.
const GEMINI_LEVEL_ORDER: GeminiThinkingLevel[] = [
  "minimal",
  "low",
  "medium",
  "high",
  "xhigh",
];

// The models that still take "minimal". Gemini 2.5, every Pro model, 3.7 onward and Gemini 4
// refuse it with a 400, so a model matched by no row gets the low/medium/high that all of them
// take, and a new generation inherits the newest one's levels rather than the oldest's.
const MINIMAL_THINKING_MODELS: readonly string[] = [
  "gemini-3-flash",
  "gemini-3.1-flash-lite",
  "gemini-3.5-flash",
  "gemini-3.6-flash",
  "gemini-robotics",
];

// What a request without a thinking level runs at, from each model's page: "high" on Gemini 3
// Flash, 3.1 Pro, Neon and Hydrogen, "medium" on 3.6 to 3.8 Flash, Argon, Carbon and Nano Banana,
// "minimal" on the Flash-Lite and Flash Image models (llmsdk_docs/gemini3*, gemini4,
// gemini_interactions). No level sends "minimal", so those take the median of their levels, as
// Gemini Omni does, whose default is not documented. First match wins, so an image model is
// matched before the Flash-Lite it may contain.
const DEFAULT_THINKING: readonly (readonly [
  string,
  ThinkingLevel | undefined,
])[] = [
  ["gemini-nano-banana", ThinkingLevel.MEDIUM],
  ["-image", undefined],
  ["gemini-3.1-flash-lite", undefined],
  ["gemini-3.5-flash-lite", undefined],
  ["gemini-3-flash", ThinkingLevel.HIGH],
  ["gemini-3.1-pro", ThinkingLevel.HIGH],
  ["gemini-3.6-flash", ThinkingLevel.MEDIUM],
  ["gemini-3.7-flash", ThinkingLevel.MEDIUM],
  ["gemini-3.8-flash", ThinkingLevel.MEDIUM],
  ["gemini-4-neon", ThinkingLevel.HIGH],
  ["gemini-4-hydrogen", ThinkingLevel.HIGH],
  ["gemini-4-argon", ThinkingLevel.MEDIUM],
  ["gemini-4-carbon", ThinkingLevel.MEDIUM],
];

/**
 * Thinking levels the target model accepts (llmsdk_docs/gemini4/docs/thinking.md).
 *
 * An empty array means the model rejects the thinking_level parameter
 * entirely, so it must be omitted from the request.
 */
export function supportedThinkingLevels(model: string): GeminiThinkingLevel[] {
  // family routing ignores case, so the generation markers do too
  const lowered = model.toLowerCase();
  if (["tts", "embedding"].some((kind) => lowered.includes(kind))) {
    // a speech model takes no thinking config (400, verified live 2026-08-20), and an embedding
    // model is sent none
    return [];
  }
  if (lowered.includes("gemini-omni")) {
    // "minimal" and "medium" are refused: "Allowed values are: high, low." (verified live 2026-11-06)
    return ["low", "high"];
  }
  if (lowered.includes("gemini-nano-banana")) {
    // "low" and "xhigh" are refused: "Allowed values are: high, medium, minimal." (verified live 2026-11-19)
    // on Nano Banana 2.1, and Nano Banana 3 refuses them too (verified live 2026-12-09)
    return ["minimal", "medium", "high"];
  }
  if (lowered.includes("-image")) {
    return ["minimal", "high"];
  }
  if (
    ["gemini-3-pro", "gemini-2.5"].some((version) => lowered.includes(version))
  ) {
    // "medium" is refused too: "Allowed values are: high, low." (2.5 Flash and Pro verified live 2026-11-19)
    return ["low", "high"];
  }
  if (
    ["gemini-4-hydrogen", "gemini-4-neon"].some((version) =>
      lowered.includes(version),
    )
  ) {
    // the generations with "xhigh"; "minimal" and "max" are refused (verified live 2026-11-16 and 2026-11-19)
    return ["low", "medium", "high", "xhigh"];
  }
  if (MINIMAL_THINKING_MODELS.some((version) => lowered.includes(version))) {
    return ["minimal", "low", "medium", "high"];
  }
  return ["low", "medium", "high"];
}

/**
 * Convert ThinkingLevel enum to the closest Gemini thinking level the model supports.
 */
export function convertThinkingLevel(
  model: string,
  thinkingLevel: ThinkingLevel | undefined,
): GeminiThinkingLevel | undefined {
  if (!thinkingLevel) return undefined;

  const mapping: { [key: string]: GeminiThinkingLevel } = {
    // "minimal" still thinks, so `none` runs as the lowest level above it (MMSP-RFC-0014 §3.1)
    [ThinkingLevel.NONE]: "low",
    [ThinkingLevel.LOW]: "low",
    [ThinkingLevel.MEDIUM]: "medium",
    [ThinkingLevel.HIGH]: "high",
    [ThinkingLevel.XHIGH]: "xhigh",
    // Gemini stops at "xhigh", which only Hydrogen and Neon take; the clamping below runs both
    // top levels at "high" on every other model
    [ThinkingLevel.MAX]: "xhigh",
  };
  const level = mapping[thinkingLevel];
  if (level === undefined) {
    return undefined;
  }
  // "minimal" is never sent: it is not a level MMSP lists
  const supported: GeminiThinkingLevel[] = supportedThinkingLevels(
    model,
  ).filter((accepted) => accepted !== "minimal");
  if (supported.length === 0) {
    // A model that takes no thinking_level at all has nothing to clamp onto, so the
    // parameter is omitted rather than turned into a failed request. thinking_summary
    // is unaffected -- thinking_summaries still rides along.
    return undefined;
  }
  if (supported.includes(level)) {
    return level;
  }
  // Degrade silently to the nearest supported level; ties round up,
  // e.g. MEDIUM becomes HIGH on gemini-3-pro and NONE runs at HIGH on the
  // Flash Image models. `supported` is non-empty here, so the
  // initial-value-less reduce cannot throw.
  const index = GEMINI_LEVEL_ORDER.indexOf(level);
  return supported.reduce((best, candidate) => {
    const bestDistance = Math.abs(GEMINI_LEVEL_ORDER.indexOf(best) - index);
    const candidateDistance = Math.abs(
      GEMINI_LEVEL_ORDER.indexOf(candidate) - index,
    );
    if (candidateDistance !== bestDistance) {
      return candidateDistance < bestDistance ? candidate : best;
    }
    return GEMINI_LEVEL_ORDER.indexOf(candidate) >
      GEMINI_LEVEL_ORDER.indexOf(best)
      ? candidate
      : best;
  });
}

/**
 * The generation config a request at this level sends; nothing where the model takes no level.
 */
export function thinkingParams(
  model: string,
  level: ThinkingLevel,
): object | undefined {
  const thinkingLevel = convertThinkingLevel(model, level);
  return thinkingLevel === undefined
    ? undefined
    : { generation_config: { thinking_level: thinkingLevel } };
}

/**
 * The level a request without a thinking level runs at, where documented.
 */
export function defaultThinkingLevel(model: string): ThinkingLevel | undefined {
  const lowered = model.toLowerCase();
  return DEFAULT_THINKING.find(([version]) => lowered.includes(version))?.[1];
}
