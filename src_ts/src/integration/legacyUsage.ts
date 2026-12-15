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

// Compatibility for usage written by MMSP 0.5.x and earlier, whose buckets are numbers: each
// number is read as text tokens. Applied where saved trace files are read back (the tracer's file
// viewer) and where a record arrives over the MMSP wire from a peer of 0.5 (decodeWire, and the
// errors the mmsp client throws); kept until MMSP 1.0, then removed with every call to it.

import { textCounts, UniMessage, UsageMetadata } from "../types";

const BUCKETS = [
  "cached_tokens",
  "prompt_tokens",
  "thoughts_tokens",
  "response_tokens",
] as const;

/**
 * Read the usage of a saved message in the current shape.
 *
 * @param usage - The `usage_metadata` as saved: buckets that are numbers (MMSP 0.5.x and
 *   earlier), `ModalityCounts`, or null
 * @returns The usage with every number read as `textCounts(n)`; null buckets stay null and
 *   `ModalityCounts` pass through. A missing or null usage is returned as it is.
 */
export function normalizeLegacyUsage(
  usage: UsageMetadata | null | undefined,
): UsageMetadata | null | undefined {
  if (!usage) {
    return usage;
  }
  const normalized = { ...usage };
  for (const bucket of BUCKETS) {
    const value: unknown = usage[bucket];
    if (typeof value === "number") {
      normalized[bucket] = textCounts(value);
    }
  }
  return normalized;
}

/**
 * Read the usage of every message of a saved history in the current shape.
 *
 * @param messages - The history as saved
 * @returns The messages, each with its usage read by `normalizeLegacyUsage`
 */
export function normalizeLegacyHistoryUsage(
  messages: UniMessage[],
): UniMessage[] {
  return messages.map((message) =>
    message.usage_metadata == null
      ? message
      : {
          ...message,
          usage_metadata: normalizeLegacyUsage(message.usage_metadata),
        },
  );
}
