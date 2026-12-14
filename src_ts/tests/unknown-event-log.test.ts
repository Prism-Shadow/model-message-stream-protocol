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

import { expect, describe, test } from "@jest/globals";
import { UnknownEventError } from "../src";
import { UnknownEventLog } from "../src/integration/unknownEventLog";

function report(
  eventType: string | null,
  client = "OpenaiChatClient",
): UnknownEventError {
  return new UnknownEventError({
    client,
    event: `{"note":"the user's secret text"}`,
    eventType,
  });
}

describe("Unknown event log", () => {
  test("a report is one line naming client, event type and model, never the event", () => {
    const lines: string[] = [];
    const log = new UnknownEventLog((line) => lines.push(line));

    log.reporter("glm-5.2")(report("chat.completion.chunk/images"));

    expect(lines).toEqual([
      "MMSP skipped an unknown event: client OpenaiChatClient, event chat.completion.chunk/images, model glm-5.2",
    ]);
  });

  test("a repeat within the window is counted and the next line carries the count", () => {
    const lines: string[] = [];
    let now = 0;
    const log = new UnknownEventLog(
      (line) => lines.push(line),
      () => now,
      60_000,
    );
    const reporter = log.reporter("glm-5.2");

    for (let i = 0; i < 5; i += 1) {
      reporter(report("gateway.cost"));
    }
    now = 61_000;
    reporter(report("gateway.cost"));

    expect(lines).toEqual([
      "MMSP skipped an unknown event: client OpenaiChatClient, event gateway.cost, model glm-5.2",
      "MMSP skipped an unknown event: client OpenaiChatClient, event gateway.cost, model glm-5.2 (4 more since the last line)",
    ]);
  });

  test("another event type or model gets its own line", () => {
    const lines: string[] = [];
    const log = new UnknownEventLog((line) => lines.push(line));

    log.reporter("glm-5.2")(report("gateway.cost"));
    log.reporter("glm-5.2")(report("gateway.ping"));
    log.reporter("kimi-k3")(report("gateway.cost"));

    expect(lines).toHaveLength(3);
  });

  test("an event type is written as a short identifier and a missing one as unknown", () => {
    const lines: string[] = [];
    const log = new UnknownEventLog((line) => lines.push(line));

    log.record(report(`x" y\nz${"a".repeat(200)}`));
    log.record(report(null));

    expect(lines).toEqual([
      `MMSP skipped an unknown event: client OpenaiChatClient, event x??y?z${"a".repeat(74)}`,
      "MMSP skipped an unknown event: client OpenaiChatClient, event unknown",
    ]);
  });
});
