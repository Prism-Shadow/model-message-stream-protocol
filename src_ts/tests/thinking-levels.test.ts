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

// The thinking levels of a model are derived from what its client sends at each level
// (MMSP-RFC-0014): these tests hold the derivation to the requests the clients really build, for
// every catalog row and every client type, and pin the levels of one model per family.

import { afterEach, describe, expect, jest, test } from "@jest/globals";
import {
  AutoLLMClient,
  RoutingError,
  ThinkingLevel,
  UniConfig,
  UniMessage,
  appliedThinkingLevelFor,
  defaultThinkingLevelFor,
  listSupportedModels,
  thinkingCanDisableFor,
  thinkingLevelsFor,
} from "../src";
import { CLIENT_CREDENTIALS, routedClientType } from "../src/credentials";

const LEVELS = [
  ThinkingLevel.NONE,
  ThinkingLevel.LOW,
  ThinkingLevel.MEDIUM,
  ThinkingLevel.HIGH,
  ThinkingLevel.XHIGH,
  ThinkingLevel.MAX,
];
const ALL = ["none", "low", "medium", "high", "xhigh", "max"];

const ON = ["low", "medium", "high", "xhigh", "max"];

// One model of each family and client type: its listed levels, its default level (documented, or
// else the median of the listed levels), and whether thinking can be turned off. Mirrored in
// test_thinking_levels.py.
const FAMILY_CASES: Array<
  [string, string, string[], string | undefined, boolean | undefined]
> = [
  ["gpt-6.1-terra", "openai-official", ALL, "medium", true],
  // GPT-6 Astra has no off switch, so none runs at low; its default is the median
  ["gpt-6-astra", "openai-official", ON, "high", false],
  // GPT-5.4 stops at xhigh, so max runs as xhigh
  [
    "gpt-5.4",
    "openai-official",
    ["none", "low", "medium", "high", "xhigh"],
    "medium",
    true,
  ],
  // the Pro models take medium to xhigh only
  [
    "gpt-5.4-pro",
    "openai-official",
    ["medium", "high", "xhigh"],
    "high",
    false,
  ],
  // Claude 4.6 has no xhigh, so it runs at high
  [
    "claude-opus-4-6",
    "anthropic-official",
    ["none", "low", "medium", "high", "max"],
    "none",
    true,
  ],
  // Sonnet 5.5's none is thinking between tools only, so it does not turn thinking off
  ["claude-sonnet-5-5", "anthropic-official", ALL, "high", false],
  ["claude-opus-5-5", "anthropic-official", ON, "medium", false],
  // Haiku 5.5 takes "disabled" at high effort or below (Anthropic's docs)
  ["claude-haiku-5-5", "anthropic-official", ALL, "medium", true],
  [
    "gemini-3.1-pro-preview",
    "google-official",
    ["low", "medium", "high"],
    "high",
    false,
  ],
  [
    "gemini-4-neon",
    "google-official",
    ["low", "medium", "high", "xhigh"],
    "high",
    false,
  ],
  // "minimal" is distinct from low, so none is listed, but it still thinks
  [
    "gemini-3.1-flash-lite",
    "google-official",
    ["none", "low", "medium", "high"],
    "none",
    false,
  ],
  ["gemini-2.5-flash", "google-official", ["low", "high"], "high", false],
  // generateContent takes no level on Gemini 2.5
  ["gemini-2.5-flash", "google-genai", [], undefined, undefined],
  [
    "gemini-3.1-pro-preview",
    "google-genai",
    ["low", "medium", "high"],
    "high",
    false,
  ],
  ["gemini-embedding-2", "google-official", [], undefined, undefined],
  [
    "deepseek-v4-flash",
    "deepseek-official",
    ["none", "low", "high", "max"],
    "high",
    true,
  ],
  // served by deepseek-speech, which sends no thinking parameter
  ["deepseek-tts", "deepseek-official", [], undefined, undefined],
  ["glm-5.3", "zai-official", ["low", "high", "max"], "max", false],
  ["glm-5.2", "zai-official", ["none", "high", "max"], "max", true],
  ["glm-5.1", "zai-official", ["none", "low"], "low", true],
  ["kimi-k3", "moonshot-official", ["none", "low", "high", "max"], "max", true],
  ["kimi-k2.6", "moonshot-official", ["none", "low"], "low", true],
  // K2.5 documents no default: the median of two levels is the higher one
  ["kimi-k2.5", "moonshot-official", ["none", "low"], "low", true],
  // Kimi K2.7 Code always thinks, so no level changes what it is sent
  ["kimi-k2.7-code", "moonshot-official", [], undefined, undefined],
  [
    "MiniMax-M3",
    "minimax-official",
    ["none", "low", "medium", "high"],
    "none",
    true,
  ],
  ["MiniMax-M4", "minimax-official", ON, "max", false],
  [
    "Qwen/Qwen3.8-27B",
    "openai-chat-vllm-adapter",
    ["none", "low", "medium", "xhigh"],
    "xhigh",
    true,
  ],
  [
    "deepseek-ai/DeepSeek-V4-Pro",
    "openai-chat-vllm-adapter",
    ["none", "high", "max"],
    "none",
    true,
  ],
  ["openai/gpt-6-astra", "openai-responses", ON, "high", false],
  // a gateway runs none at low where the vendor cannot turn thinking off
  ["anthropic/claude-opus-5.5", "openai-responses", ON, "high", false],
  ["google/gemini-3.6-flash", "openai-responses", ON, "high", false],
  // a model of no known family keeps the gateway's own levels
  ["x-ai/grok-5", "openai-responses", ALL, "high", true],
  ["claude-sonnet-5-5", "ant-messages", ON, "high", false],
  // any reasoning_effort, sent only when a level is asked for
  ["qwen3.6-plus", "openai-chat", ALL, undefined, true],
  // the server routes a model of a known family to its vendor's client
  ["gpt-6.1-terra", "mmsp", ALL, "medium", true],
  [
    "gemini-3.6-flash",
    "mmsp",
    ["none", "low", "medium", "high"],
    "medium",
    false,
  ],
  ["no-such-family-1", "mmsp", ALL, "high", true],
];

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type InnerClient = any;

function client(
  model: string,
  clientType: string,
  baseUrl?: string,
): InnerClient {
  const auto = new AutoLLMClient({
    model,
    apiKey: baseUrl?.startsWith("bedrock://")
      ? "test-access,test-secret"
      : "test-key",
    baseUrl,
    clientType,
  });
  return (auto as unknown as { _client: InnerClient })._client;
}

/** JSON with every object's keys sorted, so equal requests read the same. */
function canonical(value: unknown): string {
  return JSON.stringify(value, (_key, inner) =>
    inner && typeof inner === "object" && !Array.isArray(inner)
      ? Object.fromEntries(
          Object.entries(inner).sort(([a], [b]) =>
            a < b ? -1 : a > b ? 1 : 0,
          ),
        )
      : inner,
  );
}

/** The request a client builds at a level: its config transform, then its plugins. */
async function requestAt(
  inner: InnerClient,
  level: ThinkingLevel,
): Promise<string> {
  const config: UniConfig = { thinking_level: level };
  try {
    const request = {
      ...inner.transformUniConfigToModelConfig(config),
      input: [],
      messages: [],
    };
    for (const plugin of inner._plugins) {
      await plugin.onRequest(config, request, undefined);
    }
    return canonical(request);
  } catch (error) {
    return `refused: ${(error as Error).constructor.name}`;
  }
}

/**
 * Where the derivation and the requests disagree: two levels must build the same request exactly
 * when they have the same applied level, and a listed level must be the lowest of its group or name
 * a value its request sends. The mmsp client forwards the level to a server that routes a model of
 * a known family to its vendor's client, so that client's requests are the ones compared.
 */
async function disagreements(
  model: string,
  clientType: string,
  baseUrl?: string,
): Promise<string[]> {
  const upstream =
    routedClientType(model, clientType) === "mmsp"
      ? routedClientType(model, null)
      : null;
  const inner =
    upstream === null
      ? client(model, clientType, baseUrl)
      : client(model, upstream);
  const requests = await Promise.all(
    LEVELS.map((level) => requestAt(inner, level)),
  );
  const applied = LEVELS.map((level) =>
    appliedThinkingLevelFor(model, clientType, level),
  );
  const found: string[] = [];
  for (let i = 0; i < LEVELS.length; i++) {
    for (let j = i + 1; j < LEVELS.length; j++) {
      if ((requests[i] === requests[j]) !== (applied[i] === applied[j])) {
        found.push(`${model} (${clientType}): ${LEVELS[i]} and ${LEVELS[j]}`);
      }
    }
  }
  LEVELS.forEach((level, i) => {
    const lowest = LEVELS.find((_, j) => applied[j] === level);
    if (
      applied[i] === level &&
      lowest !== level &&
      !requests[i].toLowerCase().includes(`"${level}"`)
    ) {
      found.push(
        `${model} (${clientType}): ${level} is neither its group's lowest nor a value it sends`,
      );
    }
  });
  return found;
}

describe("thinking levels per model", () => {
  test.each(FAMILY_CASES)(
    "%s through %s lists %j with default %s, off switch %s",
    (model, clientType, levels, defaultLevel, canDisable) => {
      expect(thinkingLevelsFor(model, clientType)).toEqual(levels);
      expect(defaultThinkingLevelFor(model, clientType)).toBe(defaultLevel);
      expect(thinkingCanDisableFor(model, clientType)).toBe(canDisable);
      // the client class answers the same as the module function
      const ClientClass = client(model, clientType).constructor;
      expect(ClientClass.thinkingLevels(model)).toEqual(levels);
      expect(ClientClass.defaultThinkingLevel(model)).toBe(defaultLevel);
      expect(ClientClass.thinkingCanDisable(model)).toBe(canDisable);
    },
  );

  test.each(FAMILY_CASES)(
    "%s through %s builds a distinct request for each listed level and the same one within a group",
    async (model, clientType) => {
      expect(await disagreements(model, clientType)).toEqual([]);
    },
  );

  test("an unlisted level runs as the listed level its group names", () => {
    expect(
      appliedThinkingLevelFor(
        "deepseek-v4-flash",
        "deepseek-official",
        ThinkingLevel.XHIGH,
      ),
    ).toBe(ThinkingLevel.HIGH);
    expect(
      appliedThinkingLevelFor(
        "gpt-6-astra",
        "openai-official",
        ThinkingLevel.NONE,
      ),
    ).toBe(ThinkingLevel.LOW);
    expect(
      appliedThinkingLevelFor("glm-5.1", "zai-official", ThinkingLevel.MAX),
    ).toBe(ThinkingLevel.LOW);
    // a model without listed levels applies none
    expect(
      appliedThinkingLevelFor(
        "kimi-k2.7-code",
        "moonshot-official",
        ThinkingLevel.HIGH,
      ),
    ).toBeUndefined();
  });

  test("routes a model id without a client type by its family, reading no CLIENT_TYPE", () => {
    const clientType = process.env.CLIENT_TYPE;
    process.env.CLIENT_TYPE = "openai-chat";
    try {
      expect(thinkingLevelsFor("deepseek-v4-flash")).toEqual([
        "none",
        "low",
        "high",
        "max",
      ]);
      expect(defaultThinkingLevelFor("deepseek-v4-flash")).toBe("high");
    } finally {
      if (clientType === undefined) delete process.env.CLIENT_TYPE;
      else process.env.CLIENT_TYPE = clientType;
    }
  });

  test("refuses what AutoLLMClient refuses", () => {
    expect(() => thinkingLevelsFor("no-such-family-1")).toThrow(RoutingError);
    expect(() => thinkingLevelsFor("gpt-6.1-terra", "no-such-client")).toThrow(
      RoutingError,
    );
    expect(() => defaultThinkingLevelFor("no-such-family-1")).toThrow(
      RoutingError,
    );
  });
});

describe("thinking levels of the catalog", () => {
  const rows = listSupportedModels();
  // an openai-chat row states the levels its endpoint is verified to take
  const isStated = (row: (typeof rows)[number]) =>
    routedClientType(row.model, row.client) === "openai-chat";

  test("every row lists a subset of what its client derives, low to high, with a default", () => {
    const wrong: string[] = [];
    for (const row of rows) {
      const where = `${row.model} (${row.base_url})`;
      const derived = thinkingLevelsFor(row.model, row.client);
      const listed = row.thinking_levels ?? [];
      const ordered = derived.filter((level) => listed.includes(level));
      if (canonical(ordered) !== canonical(listed)) {
        wrong.push(`${where}: ${listed} not within ${derived}`);
      }
      if (
        row.thinking_levels !== undefined &&
        row.thinking_levels.length === 0
      ) {
        wrong.push(`${where}: an empty list is omitted`);
      }
      if (listed.length === 0) {
        if (
          row.default_thinking_level !== undefined ||
          row.thinking_can_disable !== undefined ||
          row.thinking_omitted_by_default !== undefined
        ) {
          wrong.push(`${where}: thinking fields without levels`);
        }
        continue;
      }
      const defaultLevel = row.default_thinking_level;
      if (defaultLevel !== undefined && !listed.includes(defaultLevel)) {
        wrong.push(`${where}: default ${defaultLevel} is not listed`);
      }
      if (
        !isStated(row) &&
        defaultLevel !== defaultThinkingLevelFor(row.model, row.client)
      ) {
        wrong.push(`${where}: default ${defaultLevel} is not derived`);
      }
      if (!isStated(row) && defaultLevel === undefined) {
        wrong.push(`${where}: no default`);
      }
      const canDisable = isStated(row)
        ? listed.includes(ThinkingLevel.NONE)
        : thinkingCanDisableFor(row.model, row.client);
      if (row.thinking_can_disable !== canDisable) {
        wrong.push(`${where}: off switch ${row.thinking_can_disable}`);
      }
      if ((row.thinking_omitted_by_default === true) !== isStated(row)) {
        wrong.push(`${where}: thinking_omitted_by_default`);
      }
    }
    expect(wrong).toEqual([]);
  });

  test("every row's client builds a distinct request for each derived level", async () => {
    const found: string[] = [];
    for (const row of rows.filter((entry) => !isStated(entry))) {
      found.push(...(await disagreements(row.model, row.client, row.base_url)));
    }
    expect(found).toEqual([]);
  });

  test("an openai-chat row is sent reasoning_effort for the levels it lists and nothing for any other", async () => {
    const found: string[] = [];
    for (const row of rows.filter(isStated)) {
      const inner = client(row.model, row.client, row.base_url);
      const unset = canonical({
        ...inner.transformUniConfigToModelConfig({}),
        input: [],
        messages: [],
      });
      for (const level of LEVELS) {
        const request = await requestAt(inner, level);
        const listed = (row.thinking_levels ?? []).includes(level);
        const sent = request.includes(`"reasoning_effort":"${level}"`);
        if (listed !== sent || (!listed && request !== unset)) {
          found.push(`${row.model} (${row.base_url}): ${level}`);
        }
      }
    }
    expect(found).toEqual([]);
  });

  test("a Penguin Go row lists the levels of the same model on its vendor's endpoint", () => {
    const official = new Map(
      rows
        .filter((row) => !row.base_url.includes("go.penguin.ooo"))
        .map((row) => [`${row.model}|${row.client}`, row]),
    );
    const wrong: string[] = [];
    for (const row of rows.filter((entry) => entry.client === "mmsp")) {
      const vendor = official.get(
        `${row.model}|${routedClientType(row.model, null)}`,
      );
      const fields = (entry: typeof row | undefined) =>
        canonical([
          entry?.thinking_levels,
          entry?.default_thinking_level,
          entry?.thinking_can_disable,
        ]);
      if (vendor === undefined || fields(vendor) !== fields(row)) {
        wrong.push(row.model);
      }
    }
    expect(wrong).toEqual([]);
  });

  test("the rows and the family cases reach every client type", () => {
    const reached = new Set([
      ...rows.map((row) => routedClientType(row.model, row.client)),
      ...FAMILY_CASES.map(([model, clientType]) =>
        routedClientType(model, clientType),
      ),
    ]);
    expect([...reached].sort()).toEqual(Object.keys(CLIENT_CREDENTIALS).sort());
  });
});

describe("thinking level debug line", () => {
  const MESSAGES: UniMessage[] = [
    { role: "user", content_items: [{ type: "text.done", text: "Hi" }] },
  ];
  const debug = process.env.MMSP_DEBUG;

  afterEach(() => {
    if (debug === undefined) delete process.env.MMSP_DEBUG;
    else process.env.MMSP_DEBUG = debug;
    jest.restoreAllMocks();
  });

  /** What MMSP_DEBUG writes for a request at this level, the request itself refused by a fake SDK. */
  async function warnings(
    level: ThinkingLevel,
    debugEnabled: boolean,
    model = "deepseek-v4-flash",
    clientType = "deepseek-official",
    baseUrl?: string,
  ): Promise<string[]> {
    if (debugEnabled) process.env.MMSP_DEBUG = "1";
    else delete process.env.MMSP_DEBUG;
    jest.restoreAllMocks();
    const warn = jest.spyOn(console, "warn").mockImplementation(() => {});
    jest.spyOn(console, "log").mockImplementation(() => {});
    const auto = new AutoLLMClient({
      model,
      apiKey: "test-key",
      baseUrl,
      clientType,
    });
    const refuse = async () => {
      throw new Error("no network in this test");
    };
    (auto as unknown as { _client: InnerClient })._client._client = {
      responses: { create: refuse },
      chat: { completions: { create: refuse } },
    };
    await expect(async () => {
      for await (const _event of auto.streamingResponse({
        messages: MESSAGES,
        config: { thinking_level: level },
      })) {
        // the fake refuses before any event
      }
    }).rejects.toThrow("no network in this test");
    return warn.mock.calls
      .map(([message]) => String(message))
      .filter((message) => message.startsWith("MMSP thinking level"));
  }

  test("names the level an unlisted level runs as", async () => {
    expect(await warnings(ThinkingLevel.XHIGH, true)).toEqual([
      "MMSP thinking level xhigh runs as high on deepseek-v4-flash (DeepSeekOfficialClient)",
    ]);
  });

  test("says nothing for a listed level, or without MMSP_DEBUG", async () => {
    expect(await warnings(ThinkingLevel.HIGH, true)).toEqual([]);
    expect(await warnings(ThinkingLevel.XHIGH, false)).toEqual([]);
  });

  test("names a level an openai-chat row does not list, which is sent nothing", async () => {
    const row: [string, string, string] = [
      "deepseek-ai/DeepSeek-V4-Flash",
      "openai-chat",
      "https://api.siliconflow.cn/v1",
    ];
    expect(await warnings(ThinkingLevel.LOW, true, ...row)).toEqual([
      "MMSP thinking level low is not sent to deepseek-ai/DeepSeek-V4-Flash (OpenaiChatClient): its registry row lists high, max",
    ]);
    expect(await warnings(ThinkingLevel.HIGH, true, ...row)).toEqual([]);
  });

  test("says nothing of reasoning_effort on the vLLM adapter", async () => {
    expect(
      await warnings(
        ThinkingLevel.LOW,
        true,
        "Qwen/Qwen3.8-27B",
        "openai-chat-vllm-adapter",
        "http://127.0.0.1:8000/v1",
      ),
    ).toEqual([]);
  });
});
