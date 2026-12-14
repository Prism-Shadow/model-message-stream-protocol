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
 * The thinking-level mapping of google-genai: the generateContent thinking level each level
 * sends, clamped to what the model accepts (MMSP-RFC-0014). It imports no SDK, so the registry can
 * read it; its levels are the values of @google/genai's ThinkingLevel.
 */

import { defaultThinkingLevel as googleDefaultThinkingLevel } from "../google_official/thinking";
import { ThinkingLevel } from "../types";

export type GenaiThinkingLevel = "MINIMAL" | "LOW" | "MEDIUM" | "HIGH";

// Gemini thinking levels from weakest to strongest, used to pick the
// closest supported level when a model rejects the requested one.
const GEMINI_LEVEL_ORDER: GenaiThinkingLevel[] = [
  "MINIMAL",
  "LOW",
  "MEDIUM",
  "HIGH",
];

// The models that still take "minimal". Gemini 2.5, every Pro model, 3.7 onward and Gemini 4
// refuse it with a 400, so a model matched by no row gets the LOW/MEDIUM/HIGH that all of them
// take, and a new generation inherits the newest one's levels rather than the oldest's.
const MINIMAL_THINKING_MODELS: readonly string[] = [
  "gemini-3-flash",
  "gemini-3.1-flash-lite",
  "gemini-3.5-flash",
  "gemini-3.6-flash",
  "gemini-robotics",
];

/**
 * Thinking levels the target model accepts (llmsdk_docs/gemini4/docs/thinking.md).
 *
 * An empty array means the model rejects the thinking_level parameter
 * entirely, so it must be omitted from the request. The levels stop at HIGH
 * even on Hydrogen and Neon: @google/genai 2.x, which this package accepts,
 * has no XHIGH, and both packages send the same levels.
 */
export function supportedThinkingLevels(model: string): GenaiThinkingLevel[] {
  // family routing ignores case, so the generation markers do too
  const lowered = model.toLowerCase();
  if (["tts", "embedding"].some((kind) => lowered.includes(kind))) {
    // a speech model takes no thinking config (400, verified live 2026-08-20), and an embedding
    // model is sent none
    return [];
  }
  if (lowered.includes("gemini-omni")) {
    // "minimal" and "medium" are refused: "Allowed values are: high, low." (verified live 2026-11-06)
    return ["LOW", "HIGH"];
  }
  if (lowered.includes("gemini-nano-banana")) {
    // "low" and "xhigh" are refused: "Allowed values are: high, medium, minimal." (verified live 2026-11-19)
    return ["MINIMAL", "MEDIUM", "HIGH"];
  }
  if (lowered.includes("-image")) {
    return ["MINIMAL", "HIGH"];
  }
  if (lowered.includes("gemini-2.5")) {
    // generateContent refuses any level on 2.5, which takes a thinking budget instead: "Thinking level is
    // not supported for this model." (verified live 2026-11-19)
    return [];
  }
  if (lowered.includes("gemini-3-pro")) {
    // The only pro generation without "medium".
    return ["LOW", "HIGH"];
  }
  if (MINIMAL_THINKING_MODELS.some((version) => lowered.includes(version))) {
    return GEMINI_LEVEL_ORDER;
  }
  return ["LOW", "MEDIUM", "HIGH"];
}

/**
 * Convert ThinkingLevel enum to the closest Gemini ThinkingLevel the model supports.
 */
export function convertThinkingLevel(
  model: string,
  thinkingLevel: ThinkingLevel | undefined,
): GenaiThinkingLevel | undefined {
  if (!thinkingLevel) return undefined;

  const mapping: { [key: string]: GenaiThinkingLevel } = {
    // "minimal" still thinks, so `none` runs as the lowest level above it (MMSP-RFC-0014 §3.1)
    [ThinkingLevel.NONE]: "LOW",
    [ThinkingLevel.LOW]: "LOW",
    [ThinkingLevel.MEDIUM]: "MEDIUM",
    [ThinkingLevel.HIGH]: "HIGH",
    [ThinkingLevel.XHIGH]: "HIGH",
    // Gemini stops at "high", so both top levels land there before per-model clamping
    [ThinkingLevel.MAX]: "HIGH",
  };
  const level = mapping[thinkingLevel];
  if (level === undefined) {
    return undefined;
  }
  // "minimal" is never sent: it is not a level MMSP lists
  const supported: GenaiThinkingLevel[] = supportedThinkingLevels(model).filter(
    (accepted) => accepted !== "MINIMAL",
  );
  if (supported.length === 0) {
    // A model that takes no thinking_level at all has nothing to clamp onto, so the
    // parameter is omitted rather than turned into a failed request. thinking_summary
    // is unaffected -- includeThoughts still rides along.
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
 * The thinking config a request at this level sends; nothing where the model takes no level.
 */
export function thinkingParams(
  model: string,
  level: ThinkingLevel,
): object | undefined {
  const thinkingLevel = convertThinkingLevel(model, level);
  return thinkingLevel === undefined
    ? undefined
    : { thinkingConfig: { thinkingLevel } };
}

/**
 * The level a request without a thinking level runs at: Google's models default alike on
 * generateContent and the Interactions API.
 */
export function defaultThinkingLevel(model: string): ThinkingLevel | undefined {
  return googleDefaultThinkingLevel(model);
}
