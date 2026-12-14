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
  /**
   * Whether the parameters `none` sends turn thinking off; absent means they do. False where the
   * lowest level only asks for the least thinking the model does (Gemini's "minimal", Claude Sonnet
   * 5.5's "between_tools").
   */
  thinkingCanDisable?(model: string): boolean;
  /**
   * True for a client whose endpoint varies, so that a request without `thinking_level` sends no
   * thinking parameter and leaves the level to the endpoint (openai-chat): it has no default level,
   * and a registry row lists levels only where it states the ones its endpoint takes.
   */
  readonly omittedByDefault?: boolean;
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
 * The middle one of listed levels, the higher of the two middle ones for an even count: the
 * default of a model whose default is not documented (MMSP-RFC-0014 §3.3).
 */
export function medianThinkingLevel(
  levels: readonly ThinkingLevel[],
): ThinkingLevel | undefined {
  return levels[Math.ceil((levels.length - 1) / 2)];
}

/**
 * The default level of a model (MMSP-RFC-0014 §3.3): the listed level of the one its vendor
 * documents, else the median of its listed levels. Undefined where the model has no listed levels,
 * and for a client that sends nothing without `thinking_level` (openai-chat).
 */
export function defaultThinkingLevelOf(
  thinking: ClientThinking | null,
  model: string,
): ThinkingLevel | undefined {
  if (thinking === null || thinking.omittedByDefault) return undefined;

  const documented = thinking.defaultThinkingLevel(model);
  return documented === undefined
    ? medianThinkingLevel(thinkingLevelsOf(thinking, model))
    : appliedThinkingLevelOf(thinking, model, documented);
}

/**
 * Whether thinking can be turned off on this model, with `none` among these levels: false where
 * `none` is missing or only asks for the least thinking; undefined where no level is listed.
 */
export function thinkingCanDisableOf(
  thinking: ClientThinking | null,
  model: string,
  levels: readonly ThinkingLevel[] = thinkingLevelsOf(thinking, model),
): boolean | undefined {
  if (levels.length === 0) return undefined;

  return (
    levels.includes(ThinkingLevel.NONE) &&
    (thinking?.thinkingCanDisable?.(model) ?? true)
  );
}

/**
 * The thinking fields of a model row (MMSP-RFC-0014 §3.5), each omitted where it does not apply.
 */
export interface ThinkingFields {
  thinking_levels?: ThinkingLevel[];
  default_thinking_level?: ThinkingLevel;
  thinking_can_disable?: boolean;
  thinking_omitted_by_default?: true;
}

/**
 * The thinking fields of a model through a client: its listed levels, or the ones a registry row
 * states, with the default level, whether thinking can be turned off, and whether a request
 * without a level sends nothing.
 *
 * @param thinking - The client's level mapping, or null for a client that sends no thinking
 *   parameter
 * @param model - The model id
 * @param stated - The levels and default a registry row states, where it states them
 */
export function thinkingFieldsOf(
  thinking: ClientThinking | null,
  model: string,
  stated: {
    thinking_levels?: readonly ThinkingLevel[];
    default_thinking_level?: ThinkingLevel;
  } = {},
): ThinkingFields {
  const levels = [
    ...(stated.thinking_levels ??
      (thinking?.omittedByDefault ? [] : thinkingLevelsOf(thinking, model))),
  ];
  if (levels.length === 0) return {};

  const defaultLevel =
    stated.default_thinking_level ?? defaultThinkingLevelOf(thinking, model);
  return {
    thinking_levels: levels,
    ...(defaultLevel !== undefined && levels.includes(defaultLevel)
      ? { default_thinking_level: defaultLevel }
      : {}),
    thinking_can_disable: thinkingCanDisableOf(thinking, model, levels),
    ...(thinking?.omittedByDefault
      ? { thinking_omitted_by_default: true as const }
      : {}),
  };
}
