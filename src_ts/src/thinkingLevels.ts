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
 * The thinking levels of a model, derived from the thinking parameters its client sends for each
 * of the six (MMSP-RFC-0014 §3.1).
 *
 * This module imports no client and no SDK: the registry, which the site builds without the
 * SDKs, fills its rows through it.
 */

import { ThinkingLevel } from "./types";

/**
 * The six thinking levels, from lowest to highest.
 */
export const THINKING_LEVELS: readonly ThinkingLevel[] = [
  ThinkingLevel.NONE,
  ThinkingLevel.LOW,
  ThinkingLevel.MEDIUM,
  ThinkingLevel.HIGH,
  ThinkingLevel.XHIGH,
  ThinkingLevel.MAX,
];

/**
 * A client's level mapping, as its folder's `thinking` module exports it.
 */
export interface ClientThinking {
  /**
   * The part of a request the client builds from `thinking_level` for this model, after the
   * plugins the model id alone enables; undefined where it sends nothing.
   */
  thinkingParams(model: string, level: ThinkingLevel): object | undefined;
  /**
   * The level whose thinking parameters ask for what the upstream does when a request carries
   * none, where the vendor documents it or a live call recorded it; undefined otherwise.
   */
  defaultThinkingLevel(model: string): ThinkingLevel | undefined;
}

/**
 * The JSON text of a value with its object keys sorted, so that equal parameters compare equal.
 */
function canonicalJson(value: unknown): string {
  return (
    JSON.stringify(value, (_key, inner) =>
      inner && typeof inner === "object" && !Array.isArray(inner)
        ? Object.fromEntries(
            Object.entries(inner).sort(([a], [b]) =>
              a < b ? -1 : a > b ? 1 : 0,
            ),
          )
        : inner,
    ) ?? ""
  );
}

/**
 * Every string value inside a value, lowercased.
 */
function stringValues(
  value: unknown,
  found: Set<string> = new Set(),
): Set<string> {
  if (typeof value === "string") {
    found.add(value.toLowerCase());
  } else if (value && typeof value === "object") {
    for (const inner of Object.values(value)) stringValues(inner, found);
  }

  return found;
}

/**
 * The applied level of each of the six levels: the listed level of its group (MMSP-RFC-0014 §3.1).
 *
 * @param thinking - The client's level mapping, or null for a client that sends no thinking
 *   parameter
 * @param model - The model id
 * @returns A map from each level to the level it runs as; empty when all six send the same
 */
export function appliedThinkingLevels(
  thinking: ClientThinking | null,
  model: string,
): Map<ThinkingLevel, ThinkingLevel> {
  const applied = new Map<ThinkingLevel, ThinkingLevel>();
  if (thinking === null) return applied;

  const groups = new Map<
    string,
    { levels: ThinkingLevel[]; params: unknown }
  >();
  for (const level of THINKING_LEVELS) {
    const params = thinking.thinkingParams(model, level);
    const key = canonicalJson(params);
    const group = groups.get(key) ?? { levels: [], params };
    group.levels.push(level);
    groups.set(key, group);
  }
  if (groups.size === 1) return applied;

  for (const { levels, params } of groups.values()) {
    // the level the parameters name, else the lowest of the group
    const values = stringValues(params);
    const listed = levels.find((level) => values.has(level)) ?? levels[0];
    for (const level of levels) applied.set(level, listed);
  }

  return applied;
}

/**
 * The listed levels of a model, from lowest to highest; empty where the client sends no thinking
 * parameter or the same one for every level.
 */
export function thinkingLevelsOf(
  thinking: ClientThinking | null,
  model: string,
): ThinkingLevel[] {
  const listed = new Set(appliedThinkingLevels(thinking, model).values());
  return THINKING_LEVELS.filter((level) => listed.has(level));
}

/**
 * The level a request at this level runs as; undefined where the model has no listed levels.
 */
export function appliedThinkingLevelOf(
  thinking: ClientThinking | null,
  model: string,
  level: ThinkingLevel,
): ThinkingLevel | undefined {
  return appliedThinkingLevels(thinking, model).get(level);
}

/**
 * The listed level a request without `thinking_level` runs at; undefined where the client states
 * none or the model has no listed levels.
 */
export function defaultThinkingLevelOf(
  thinking: ClientThinking | null,
  model: string,
): ThinkingLevel | undefined {
  const level = thinking?.defaultThinkingLevel(model);
  return level === undefined
    ? undefined
    : appliedThinkingLevelOf(thinking, model, level);
}
