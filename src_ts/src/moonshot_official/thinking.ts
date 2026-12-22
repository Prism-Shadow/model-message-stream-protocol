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
 * The thinking-level mapping of moonshot-official: the thinking switch or reasoning effort each
 * level sends to a Kimi model (MMSP-RFC-0014). It imports no SDK, so the registry can read it.
 */

import { ThinkingLevel } from "../types";

// What a request without a thinking setting runs at: the K3 series reasons at reasoning_effort
// "max" (llmsdk_docs/kimi_k3_1/docs/thinking-effort.md) and K2.6 thinks
// (kimi_k3_1/docs/thinking-models.md); K2.5 is not documented, and K2.7 Code has no level to state.
const DEFAULT_THINKING: readonly (readonly [string, ThinkingLevel])[] = [
  ["k3", ThinkingLevel.MAX],
  ["k2.6", ThinkingLevel.LOW],
];

/**
 * Whether the model is of the K2 generation, which takes a top-level thinking key; the K3 series
 * uses reasoning_effort.
 */
export function isK2(model: string): boolean {
  return model.toLowerCase().includes("k2.");
}

// Kimi K2.7 Code always thinks: {"type": "disabled"} is an error (llmsdk_docs/kimi_k3/docs/
// models-overview.md; verified live 2026-12-13: "invalid thinking: only type=enabled is allowed for
// this model"), so NONE runs as every other level there.
const ALWAYS_THINKING = ["k2.7-code"];

/**
 * Convert ThinkingLevel enum to the K2-generation thinking configuration.
 */
export function convertThinkingLevelToThinkingConfig(
  model: string,
  thinkingLevel: ThinkingLevel,
): {
  [key: string]: string;
} {
  if (
    thinkingLevel === ThinkingLevel.NONE &&
    !ALWAYS_THINKING.some((version) => model.toLowerCase().includes(version))
  ) {
    return { type: "disabled" };
  }
  const mapping: { [key: string]: { [key: string]: string } } = {
    [ThinkingLevel.NONE]: { type: "enabled", keep: "all" },
    [ThinkingLevel.LOW]: { type: "enabled", keep: "all" },
    [ThinkingLevel.MEDIUM]: { type: "enabled", keep: "all" },
    [ThinkingLevel.HIGH]: { type: "enabled", keep: "all" },
    [ThinkingLevel.XHIGH]: { type: "enabled", keep: "all" },
    [ThinkingLevel.MAX]: { type: "enabled", keep: "all" },
  };
  return mapping[thinkingLevel];
}

/**
 * Convert ThinkingLevel enum to Kimi K3's reasoning_effort.
 */
export function convertThinkingLevelToReasoningEffort(
  model: string,
  thinkingLevel: ThinkingLevel,
): string {
  // K3.2 Flash always reasons and supports all five efforts (platform.kimi.com/docs/api/models-overview).
  if (model.toLowerCase().includes("k3.2-flash")) {
    return thinkingLevel === ThinkingLevel.NONE ? "low" : thinkingLevel;
  }

  const mapping: { [key: string]: string } = {
    // "none" turns reasoning off on K3 and K3.1 (verified live 2026-10-23; the docs list
    // only low/high/max)
    [ThinkingLevel.NONE]: "none",
    [ThinkingLevel.LOW]: "low",
    [ThinkingLevel.MEDIUM]: "high",
    [ThinkingLevel.HIGH]: "high",
    [ThinkingLevel.XHIGH]: "max",
    [ThinkingLevel.MAX]: "max",
  };
  return mapping[thinkingLevel];
}

/**
 * The thinking switch (K2) or reasoning effort (K3) a request at this level sends.
 */
export function thinkingParams(model: string, level: ThinkingLevel): object {
  return isK2(model)
    ? { thinking: convertThinkingLevelToThinkingConfig(model, level) }
    : { reasoning_effort: convertThinkingLevelToReasoningEffort(model, level) };
}

/**
 * The level a request without a thinking setting runs at, where documented.
 */
export function defaultThinkingLevel(model: string): ThinkingLevel | undefined {
  const lowered = model.toLowerCase();
  return DEFAULT_THINKING.find(([version]) => lowered.includes(version))?.[1];
}
