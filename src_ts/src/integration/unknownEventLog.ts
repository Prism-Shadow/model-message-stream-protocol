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
 * One log line per unknown event a client skipped, for the MMSP server and the playground
 * (MMSP-RFC-0013 §3.3).
 */

import type { UnknownEventError } from "../errors";

// a repeat of one client, event type and model within this window is counted, not written
export const REPEAT_WINDOW_MS = 60_000;
// the most distinct (client, event type, model) keys remembered before the memory starts over
const MAX_KEYS = 1024;
const UNSAFE = /[^A-Za-z0-9_.:/@+-]/g;

/**
 * An identifier as it may appear in a log line: no spaces, control characters or quotes, and
 * short.
 */
function identifier(text: string, limit = 80): string {
  return text.replace(UNSAFE, "?").slice(0, limit) || "?";
}

/**
 * Writes a line naming the client, the event type and the model of each report, never the
 * event's content. A gateway that sends the same unknown event on every chunk gets one line per
 * window, which counts the repeats since the line before.
 */
export class UnknownEventLog {
  // key -> when its last line was written, and the repeats counted since
  private readonly seen = new Map<string, { at: number; repeats: number }>();

  constructor(
    private readonly write: (line: string) => void = (line) =>
      console.warn(line),
    private readonly clock: () => number = () => performance.now(),
    private readonly windowMs = REPEAT_WINDOW_MS,
  ) {}

  /**
   * The onUnknownEvent callback of a client serving `model`.
   */
  reporter(model?: string | null): (error: UnknownEventError) => void {
    return (error) => this.record(error, model);
  }

  /**
   * Write the report's line, or count it as a repeat of a line written within the window.
   */
  record(error: UnknownEventError, model?: string | null): void {
    const client = identifier(error.client);
    const eventType = identifier(error.eventType || "unknown");
    const key = JSON.stringify([client, eventType, model || ""]);
    const now = this.clock();
    const seen = this.seen.get(key);
    if (seen && now - seen.at < this.windowMs) {
      seen.repeats += 1;
      return;
    }
    if (!seen && this.seen.size >= MAX_KEYS) {
      this.seen.clear();
    }
    const repeats = seen?.repeats ?? 0;
    this.seen.set(key, { at: now, repeats: 0 });
    let line = `MMSP skipped an unknown event: client ${client}, event ${eventType}`;
    if (model) {
      line += `, model ${identifier(model)}`;
    }
    if (repeats) {
      line += ` (${repeats} more since the last line)`;
    }
    this.write(line);
  }
}
