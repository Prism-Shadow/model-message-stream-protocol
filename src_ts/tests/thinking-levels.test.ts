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
  ThinkingInfo,
  UniMessage,
  listSupportedModels,
  thinkingInfo,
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

// One model of each family and client type: its listed levels and its default level (documented,
// or else the median of the listed levels). Mirrored in test_thinking_levels.py.
const FAMILY_CASES: Array<[string, string, string[], string | undefined]> = [
  ["gpt-6.1-terra", "openai-official", ALL, "medium"],
  // GPT-6 Astra has no off switch, so none runs at low; its default is the median
  ["gpt-6-astra", "openai-official", ON, "high"],
  // GPT-5.4 stops at xhigh, so max runs as xhigh
  [
    "gpt-5.4",
    "openai-official",
    ["none", "low", "medium", "high", "xhigh"],
    "medium",
  ],
  // the Pro models take medium to xhigh only
  ["gpt-5.4-pro", "openai-official", ["medium", "high", "xhigh"], "high"],
  // Claude 4.6 has no xhigh, so it runs at high
  [
    "claude-opus-4-6",
    "anthropic-official",
    ["none", "low", "medium", "high", "max"],
    "none",
  ],
  // Sonnet 5.5 cannot turn thinking off ("between_tools" still thinks), so none runs at low
  ["claude-sonnet-5-5", "anthropic-official", ON, "high"],
  ["claude-opus-5-5", "anthropic-official", ON, "medium"],
  ["claude-opus-5-6", "anthropic-official", ON, "medium"],
  ["claude-sonnet-5-6", "anthropic-official", ON, "medium"],
  // Haiku 5.5 takes "disabled" at high effort or below (Anthropic's docs)
  ["claude-haiku-5-5", "anthropic-official", ALL, "medium"],
  [
    "gemini-3.1-pro-preview",
    "google-official",
    ["low", "medium", "high"],
    "high",
  ],
  [
    "gemini-4-neon",
    "google-official",
    ["low", "medium", "high", "xhigh"],
    "high",
  ],
  [
    "gemini-helium",
    "google-official",
    ["low", "medium", "high", "xhigh"],
    "high",
  ],
  ["gemini-helium", "google-genai", ["low", "medium", "high"], "high"],
  // "minimal" still thinks, so none runs at low and is not listed; the documented default,
  // "minimal", is no level, so the default is the median
  [
    "gemini-3.1-flash-lite",
    "google-official",
    ["low", "medium", "high"],
    "medium",
  ],
  // the Flash Image models take "minimal" and "high" only, so every level runs at high
  ["gemini-3.1-flash-image", "google-official", ["high"], "high"],
  ["gemini-nano-banana-3", "google-official", ["medium", "high"], "medium"],
  ["gemini-2.5-flash", "google-official", ["low", "high"], "high"],
  // generateContent takes no level on Gemini 2.5
  ["gemini-2.5-flash", "google-genai", [], undefined],
  ["gemini-3.1-pro-preview", "google-genai", ["low", "medium", "high"], "high"],
  ["gemini-embedding-2", "google-official", [], undefined],
  [
    "deepseek-v4-flash",
    "deepseek-official",
    ["none", "low", "high", "max"],
    "high",
  ],
  // served by deepseek-speech, which sends no thinking parameter
  ["deepseek-tts", "deepseek-official", [], undefined],
  ["glm-5.3", "zai-official", ["low", "high", "max"], "max"],
  ["glm-5.2", "zai-official", ["none", "high", "max"], "max"],
  ["glm-5.1", "zai-official", ["none", "low"], "low"],
  ["kimi-k3", "moonshot-official", ["none", "low", "high", "max"], "max"],
  ["kimi-k3.2-flash", "moonshot-official", ON, "max"],
  ["kimi-k2.6", "moonshot-official", ["none", "low"], "low"],
  // K2.5 documents no default: the median of two levels is the higher one
  ["kimi-k2.5", "moonshot-official", ["none", "low"], "low"],
  // Kimi K2.7 Code always thinks, so no level changes what it is sent
  ["kimi-k2.7-code", "moonshot-official", [], undefined],
  ["MiniMax-M3", "minimax-official", ["none", "low", "medium", "high"], "none"],
  ["MiniMax-M4", "minimax-official", ON, "max"],
  [
    "Qwen/Qwen3.8-27B",
    "openai-chat-vllm-adapter",
    ["none", "low", "medium", "xhigh"],
    "xhigh",
  ],
  [
    "deepseek-ai/DeepSeek-V4-Pro",
    "openai-chat-vllm-adapter",
    ["none", "high", "max"],
    "none",
  ],
  ["openai/gpt-6-astra", "openai-responses", ON, "high"],
  // a gateway runs none at low where the vendor cannot turn thinking off
  ["anthropic/claude-opus-5.5", "openai-responses", ON, "medium"],
  ["anthropic/claude-opus-5.6", "openai-responses", ON, "medium"],
  ["anthropic/claude-sonnet-5.6", "openai-responses", ON, "medium"],
  // a gateway row defaults as the same model does on its vendor's endpoint
  ["google/gemini-3.6-flash", "openai-responses", ON, "medium"],
  [
    "google/gemini-helium",
    "openai-responses",
    ["low", "medium", "high", "xhigh"],
    "high",
  ],
  // a model of no known family keeps the gateway's own levels
  ["x-ai/grok-5", "openai-responses", ALL, "high"],
  // Hy4.1 Flash only switches thinking on and off, with or without the OpenRouter prefix.
  ["tencent/hy4.1-flash", "openai-responses", ["none", "high"], "high"],
  ["hy4.1-flash", "openai-responses", ["none", "high"], "high"],
  ["claude-sonnet-5-5", "ant-messages", ON, "high"],
  ["claude-sonnet-5-6", "ant-messages", ON, "medium"],
  // any reasoning_effort, sent only when a level is asked for
  ["qwen3.6-plus", "openai-chat", ALL, "high"],
  // the server routes a model of a known family to its vendor's client
  ["gpt-6.1-terra", "mmsp", ALL, "medium"],
  ["gemini-3.6-flash", "mmsp", ["low", "medium", "high"], "medium"],
  ["no-such-family-1", "mmsp", ALL, "high"],
  // a known family whose client takes no thinking parameter lists none through the server too
  ["deepseek-tts", "mmsp", [], undefined],
  ["deepseek-asr", "mmsp", [], undefined],
  ["deepseek-search", "mmsp", [], undefined],
  ["deepseek-fetch", "mmsp", [], undefined],
];

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type InnerClient = any;

/** The listed level a request at this level runs as; undefined where nothing is sent for it. */
function appliedOf(
  info: ThinkingInfo | undefined,
  level: ThinkingLevel,
): ThinkingLevel | undefined {
  if (info === undefined) return undefined;
  return info.levels.includes(level) ? level : info.applies_as[level];
}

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
  const info = thinkingInfo(model, clientType);
  const applied = LEVELS.map((level) => appliedOf(info, level));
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
    "%s through %s lists %j with default %s",
    (model, clientType, levels, defaultLevel) => {
      const info = thinkingInfo(model, clientType);
      expect(info?.levels ?? []).toEqual(levels);
      expect(info?.default).toBe(defaultLevel);
      if (info !== undefined) {
        // every level a model does not list runs as one it lists
        expect(Object.keys(info.applies_as).sort()).toEqual(
          ALL.filter((level) => !levels.includes(level)).sort(),
        );
      } else {
        expect(defaultLevel).toBeUndefined();
      }
    },
  );

  test.each(FAMILY_CASES)(
    "%s through %s builds a distinct request for each listed level and the same one within a group",
    async (model, clientType) => {
      expect(await disagreements(model, clientType)).toEqual([]);
    },
  );

  test("an unlisted level runs as the listed level its group names", () => {
    expect(thinkingInfo("deepseek-v4-flash", "deepseek-official")).toEqual({
      levels: ["none", "low", "high", "max"],
      default: "high",
      applies_as: { medium: "high", xhigh: "high" },
    });
    expect(thinkingInfo("gpt-6-astra", "openai-official")?.applies_as).toEqual({
      none: "low",
    });
    expect(
      thinkingInfo("google/gemini-helium", "openai-responses")?.applies_as,
    ).toEqual({ none: "low", max: "xhigh" });
    expect(thinkingInfo("glm-5.1", "zai-official")?.applies_as).toEqual({
      medium: "low",
      high: "low",
      xhigh: "low",
      max: "low",
    });
    expect(
      thinkingInfo("tencent/hy4.1-flash", "openai-responses")?.applies_as,
    ).toEqual({ low: "high", medium: "high", xhigh: "high", max: "high" });
    // a model without listed levels has no thinking info: nothing is sent
    expect(thinkingInfo("kimi-k2.7-code", "moonshot-official")).toBeUndefined();
  });

  test("routes a model id without a client type by its family, reading no CLIENT_TYPE", () => {
    const clientType = process.env.CLIENT_TYPE;
    process.env.CLIENT_TYPE = "openai-chat";
    try {
      expect(thinkingInfo("deepseek-v4-flash")?.levels).toEqual([
        "none",
        "low",
        "high",
        "max",
      ]);
      expect(thinkingInfo("deepseek-v4-flash")?.default).toBe("high");
    } finally {
      if (clientType === undefined) delete process.env.CLIENT_TYPE;
      else process.env.CLIENT_TYPE = clientType;
    }
  });

  test("refuses what AutoLLMClient refuses", () => {
    expect(() => thinkingInfo("no-such-family-1")).toThrow(RoutingError);
    expect(() => thinkingInfo("gpt-6.1-terra", "no-such-client")).toThrow(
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
      const derived = thinkingInfo(row.model, row.client);
      const listed = row.thinking?.levels ?? [];
      const ordered = (derived?.levels ?? []).filter((level) =>
        listed.includes(level),
      );
      if (canonical(ordered) !== canonical(listed)) {
        wrong.push(`${where}: ${listed} not within ${derived?.levels}`);
      }
      if (row.thinking === undefined) continue;
      if (listed.length === 0) {
        wrong.push(`${where}: thinking without levels`);
        continue;
      }
      const defaultLevel = row.thinking.default;
      if (!listed.includes(defaultLevel)) {
        wrong.push(`${where}: default ${defaultLevel} is not listed`);
      }
      if (!isStated(row) && defaultLevel !== derived?.default) {
        wrong.push(`${where}: default ${defaultLevel} is not derived`);
      }
      // every level runs as a listed one, except on an openai-chat row, which sends nothing for a
      // level it does not list
      const covered = LEVELS.filter(
        (level) => appliedOf(row.thinking, level) !== undefined,
      );
      if (!isStated(row) && covered.length !== LEVELS.length) {
        wrong.push(`${where}: only ${covered} run as a listed level`);
      }
      if (isStated(row) && Object.keys(row.thinking.applies_as).length > 0) {
        wrong.push(`${where}: an openai-chat row runs no level as another`);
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
        const listed = (row.thinking?.levels ?? []).includes(level);
        const sent = request.includes(`"reasoning_effort":"${level}"`);
        if (listed !== sent || (!listed && request !== unset)) {
          found.push(`${row.model} (${row.base_url}): ${level}`);
        }
      }
    }
    expect(found).toEqual([]);
  });

  test("a Penguin Go row lists the levels of the same model on its vendor's endpoint", () => {
    // without a vendor row for the id, the levels the vendor's own client derives for it stand in
    const official = new Map(
      rows
        .filter((row) => !row.base_url.includes("go.penguin.ooo"))
        .map((row) => [`${row.model}|${row.client}`, row]),
    );
    const wrong: string[] = [];
    for (const row of rows.filter((entry) => entry.client === "mmsp")) {
      const vendorClient = routedClientType(row.model, null);
      const vendor = official.get(`${row.model}|${vendorClient}`);
      const expected =
        vendor !== undefined
          ? vendor.thinking
          : thinkingInfo(row.model, vendorClient);
      if (canonical(expected ?? null) !== canonical(row.thinking ?? null)) {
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
