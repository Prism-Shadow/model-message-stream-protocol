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

import { AutoLLMClient } from "../src/autoClient";
import { listSupportedModels } from "../src/registry";
import {
  IncompleteStreamError,
  RoutingError,
  UnsupportedParameterError,
} from "../src/errors";
import {
  EmbeddingDoneItem,
  EventContentItem,
  WebtoolDoneItem,
  ThinkingLevel,
  UniMessage,
  UniConfig,
  UniEvent,
} from "../src/types";
import { beforeAll, expect, describe, test } from "@jest/globals";
import { Gaxios } from "gaxios";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { crc32, deflateSync } from "node:zlib";
import { assertStreamGrammar } from "./streamGrammar";

const IMAGE =
  "https://sghimages.shobserver.com/img/catch/2022/01/22/c1ae0300-9402-4128-a7e6-1244d3874167.jpg";
const IMAGE_KEYWORDS = ["flower", "narcissus", "daffodil", "bloom"];
// eleven seconds of a speech, "...ask not what your country can do for you...", from the Whisper repository
const AUDIO =
  "https://raw.githubusercontent.com/ggerganov/whisper.cpp/master/samples/jfk.wav";

interface Model {
  name: string;
  supportTextGeneration: boolean;
  supportImageUnderstanding: boolean;
  supportImageGeneration: boolean;
  supportImageReference: boolean;
  supportVideoGeneration: boolean;
  supportAudioGeneration: boolean;
  supportEmbedding: boolean;
  supportWebtool?: "search" | "fetch";
  supportTranscription: boolean;
  clientType?: string;
  baseUrl?: string;
  provider:
    | "official"
    | "bedrock"
    | "vertex"
    | "siliconflow"
    | "openrouter"
    | "modelverse"
    | "deepseek"
    | "zai"
    | "minimax"
    | "tokendance"
    | "mmsp";
}

interface ModelCase {
  name: string;
  api_key_env: string;
  slow?: boolean;
  provider?: Model["provider"];
  client_type?: string;
  base_url?: string;
  support_text?: boolean;
  support_image_understanding?: boolean;
  support_image_generation?: boolean;
  support_image_reference?: boolean;
  support_video_generation?: boolean;
  support_tts?: boolean;
  support_embedding?: boolean;
  support_webtool?: "search" | "fetch";
  support_transcription?: boolean;
}

const MODEL_CATALOG: Record<string, { models: ModelCase[] }> = JSON.parse(
  readFileSync(resolve(__dirname, "../../.github/ci/models.json"), "utf8"),
);
const SELECTED_CLIENTS: string[] = JSON.parse(
  process.env.MMSP_TEST_CLIENTS ?? '["*"]',
);
if (
  !Array.isArray(SELECTED_CLIENTS) ||
  SELECTED_CLIENTS.some(
    (client) =>
      typeof client !== "string" ||
      !["*", ...Object.keys(MODEL_CATALOG)].includes(client),
  )
) {
  throw new Error(
    "MMSP_TEST_CLIENTS must be a JSON array of known client types or '*'.",
  );
}

const RUN_SLOW_TEST = process.env.RUN_SLOW_TEST === "1";
const AVAILABLE_MODELS: Model[] = [];
const missingKeys = new Set<string>();
for (const [client, group] of Object.entries(MODEL_CATALOG)) {
  if (!SELECTED_CLIENTS.includes("*") && !SELECTED_CLIENTS.includes(client))
    continue;
  for (const entry of group.models) {
    if (entry.slow && !RUN_SLOW_TEST) continue;
    if (!process.env[entry.api_key_env]) {
      missingKeys.add(entry.api_key_env);
      continue;
    }
    AVAILABLE_MODELS.push({
      name: entry.name,
      provider: entry.provider ?? "official",
      clientType: entry.client_type,
      baseUrl: entry.base_url,
      supportTextGeneration: entry.support_text ?? true,
      supportImageUnderstanding: entry.support_image_understanding ?? true,
      supportImageGeneration: entry.support_image_generation ?? false,
      supportImageReference: entry.support_image_reference ?? false,
      supportVideoGeneration: entry.support_video_generation ?? false,
      supportAudioGeneration: entry.support_tts ?? false,
      supportEmbedding: entry.support_embedding ?? false,
      supportWebtool: entry.support_webtool,
      supportTranscription: entry.support_transcription ?? false,
    });
  }
}
if (process.env.MMSP_REQUIRE_KEYS === "1" && missingKeys.size > 0) {
  throw new Error(
    `Missing API keys for selected model tests: ${[...missingKeys].sort().join(", ")}`,
  );
}

if (
  (SELECTED_CLIENTS.includes("*") || SELECTED_CLIENTS.includes("mmsp")) &&
  process.env.MMSP_API_KEY &&
  process.env.MMSP_BASE_URL
) {
  // a running MMSP server started from a config file; MMSP_MODEL is a server_model_id of its table, MMSP_BASE_URL ends with /v1
  AVAILABLE_MODELS.push({
    name: process.env.MMSP_MODEL || "gpt-6.1-sol",
    supportTextGeneration: true,
    supportImageUnderstanding: true,
    supportImageGeneration: false,
    supportImageReference: false,
    supportVideoGeneration: false,
    supportAudioGeneration: false,
    supportEmbedding: false,
    supportTranscription: false,
    provider: "mmsp",
    clientType: "mmsp",
    baseUrl: process.env.MMSP_BASE_URL,
  });
}

const PROVIDER_API_KEY_ENVS: { [provider: string]: string } = {
  bedrock: "BEDROCK_API_KEY",
  vertex: "VERTEX_API_KEY",
  openrouter: "OPENROUTER_API_KEY",
  siliconflow: "SILICONFLOW_API_KEY",
  modelverse: "MODELVERSE_API_KEY",
  deepseek: "DEEPSEEK_API_KEY",
  zai: "ZAI_API_KEY",
  minimax: "MINIMAX_API_KEY",
  tokendance: "TOKENDANCE_API_KEY",
  mmsp: "MMSP_API_KEY",
};

const PROVIDER_BASE_URLS: { [provider: string]: string } = {
  bedrock: "bedrock://us-east-1",
  openrouter: "https://openrouter.ai/api/v1",
  siliconflow: "https://api.siliconflow.cn/v1",
  modelverse: "https://api.modelverse.cn/v1",
  tokendance: "https://tokendance.space/gateway/v1",
};

test.each(
  Object.entries(MODEL_CATALOG).flatMap(([client, group]) =>
    group.models.map((entry): [string, ModelCase] => [client, entry]),
  ),
)("model catalog routes to its client group (%s, %j)", (clientType, entry) => {
  const client = new AutoLLMClient({
    model: entry.name,
    apiKey:
      entry.provider === "bedrock" ? "test-access,test-secret" : "test-key",
    baseUrl: entry.base_url || PROVIDER_BASE_URLS[entry.provider ?? "official"],
    clientType: entry.client_type,
  });
  const module = require(`../src/${clientType.replace(/-/g, "_")}`);
  expect(Object.values(module)).toContain(
    (client as unknown as { _client: object })._client.constructor,
  );
});

/**
 * A 512x512 PNG, a red circle top left and a blue square bottom right on white, built here.
 */
function referencePng(): Buffer {
  const rows = Buffer.alloc(512 * (1 + 512 * 3));
  for (let y = 0; y < 512; y++) {
    for (let x = 0; x < 512; x++) {
      const pixel =
        (x - 154) ** 2 + (y - 154) ** 2 <= 102 ** 2
          ? [0xd0, 0x20, 0x20]
          : x >= 307 && x < 461 && y >= 307 && y < 461
            ? [0x20, 0x40, 0xd0]
            : [0xff, 0xff, 0xff];
      rows.set(pixel, y * (1 + 512 * 3) + 1 + x * 3);
    }
  }
  const chunk = (kind: string, data: Buffer): Buffer => {
    const length = Buffer.alloc(4);
    length.writeUInt32BE(data.length);
    const body = Buffer.concat([Buffer.from(kind, "latin1"), data]);
    const crc = Buffer.alloc(4);
    crc.writeUInt32BE(crc32(body));
    return Buffer.concat([length, body, crc]);
  };
  const header = Buffer.alloc(13);
  header.writeUInt32BE(512, 0);
  header.writeUInt32BE(512, 4);
  header.set([8, 2, 0, 0, 0], 8);
  return Buffer.concat([
    Buffer.from("\x89PNG\r\n\x1a\n", "latin1"),
    chunk("IHDR", header),
    chunk("IDAT", deflateSync(rows)),
    chunk("IEND", Buffer.alloc(0)),
  ]);
}

function createClient(model: Model): AutoLLMClient {
  const keyEnv = PROVIDER_API_KEY_ENVS[model.provider];
  const apiKey = keyEnv ? process.env[keyEnv] : undefined;
  const baseUrl = model.baseUrl || PROVIDER_BASE_URLS[model.provider];

  return new AutoLLMClient({
    model: model.name,
    apiKey,
    baseUrl,
    clientType: model.clientType,
  });
}

function checkEventIntegrity(event: UniEvent): void {
  expect(event).toHaveProperty("role");
  expect(event).toHaveProperty("event_type");
  expect(event).toHaveProperty("usage_metadata");
  expect(event).toHaveProperty("finish_reason");

  expect(["user", "assistant"]).toContain(event.role);
  expect(["delta", "stop"]).toContain(event.event_type);
  expect(["stop", "length", "tool_call", "unknown", null]).toContain(
    event.finish_reason,
  );
  expect(event).toHaveProperty("created_at");
  expect(event.created_at).toBeGreaterThan(0);

  for (const item of event.content_items) {
    if (item.type === "text.delta" || item.type === "text.done") {
      expect(typeof item.text).toBe("string");
    } else if (item.type === "image_url.done") {
      expect(typeof item.image_url).toBe("string");
    } else if (
      item.type === "inline_data.delta" ||
      item.type === "inline_data.done"
    ) {
      expect(Buffer.isBuffer(item.data)).toBe(true);
      expect(item.data.length).toBeGreaterThan(0);
      expect(typeof item.mime_type).toBe("string");
    } else if (
      item.type === "thinking.delta" ||
      item.type === "thinking.done"
    ) {
      expect(typeof item.thinking).toBe("string");
    } else if (
      item.type === "inline_thinking.delta" ||
      item.type === "inline_thinking.done"
    ) {
      expect(Buffer.isBuffer(item.data)).toBe(true);
      expect(item.data.length).toBeGreaterThan(0);
      expect(typeof item.mime_type).toBe("string");
    } else if (item.type === "tool_call.done") {
      expect(typeof item.name).toBe("string");
      expect(typeof item.arguments).toBe("string");
      expect(typeof item.tool_call_id).toBe("string");
    } else if (item.type === "tool_call.delta") {
      expect(typeof item.name).toBe("string");
      expect(typeof item.arguments).toBe("string");
      expect(typeof item.tool_call_id).toBe("string");
    } else if (item.type === "tool_result.done") {
      expect(typeof item.text).toBe("string");
      expect(typeof item.tool_call_id).toBe("string");
    } else if (item.type === "webtool.delta" || item.type === "webtool.done") {
      expect(Array.isArray(item.webdata)).toBe(true);
      for (const page of item.webdata) {
        expect(Object.keys(page).sort()).toEqual(["content", "title", "url"]);
        expect(Object.values(page).every((v) => typeof v === "string")).toBe(
          true,
        );
      }
    }
  }

  if (event.usage_metadata) {
    expect(event.usage_metadata).toHaveProperty("cached_tokens");
    expect(event.usage_metadata).toHaveProperty("prompt_tokens");
    expect(event.usage_metadata).toHaveProperty("thoughts_tokens");
    expect(event.usage_metadata).toHaveProperty("response_tokens");

    if (event.usage_metadata.cached_tokens !== null) {
      expect(event.usage_metadata.cached_tokens).toBeGreaterThanOrEqual(0);
    }
    if (event.usage_metadata.prompt_tokens !== null) {
      expect(event.usage_metadata.prompt_tokens).toBeGreaterThanOrEqual(0);
    }
    if (event.usage_metadata.thoughts_tokens !== null) {
      expect(event.usage_metadata.thoughts_tokens).toBeGreaterThanOrEqual(0);
    }
    if (event.usage_metadata.response_tokens !== null) {
      expect(event.usage_metadata.response_tokens).toBeGreaterThanOrEqual(0);
    }
  }
}

const MODEL_CASES = AVAILABLE_MODELS.map((m): [string, Model] => [
  m.clientType
    ? `${m.name}:${m.provider}:${m.clientType}`
    : `${m.name}:${m.provider}`,
  m,
]);

// Providers throttle live E2E traffic, an overloaded one answers 529 (MiniMax, Anthropic),
// and a provider sometimes cuts a stream short (Z.AI ends it with finish_reason
// "network_error" and no usage); a 429, a 529 or an IncompleteStreamError says "later",
// not "broken", so retry it rather than failing the run. Every other error propagates on
// the first attempt.
// mirrors the pytest job's --reruns 5 --reruns-delay 30
const TRANSIENT_RETRIES = 5;
const TRANSIENT_RETRY_DELAY_MS = 30_000;

function isTransient(error: unknown): boolean {
  if (error instanceof IncompleteStreamError) {
    return true;
  }
  const status = (error as { status?: number })?.status;
  const message = (error as { message?: string })?.message ?? "";
  return (
    status === 429 || status === 529 || /rate limit|429|529/i.test(message)
  );
}

async function withTransientRetry(run: () => Promise<void>): Promise<void> {
  for (let attempt = 0; ; attempt++) {
    try {
      await run();
      return;
    } catch (error) {
      if (attempt >= TRANSIENT_RETRIES || !isTransient(error)) {
        throw error;
      }
      await new Promise((resolve) =>
        setTimeout(resolve, TRANSIENT_RETRY_DELAY_MS),
      );
    }
  }
}

/**
 * Declare one check across every available model.
 *
 * Each check becomes its own describe block, and jest-circus runs describe blocks one
 * after another, so a single model never has two checks in flight — providers rate-limit
 * per client. Inside a block the models run concurrently, which is the wall-clock saving.
 */
function modelTest(
  name: string,
  // ahead of the body so Prettier keeps the body hugged against the call
  timeout: number,
  body: (model: Model) => void | Promise<void>,
): void {
  // the deadline covers every retried attempt plus the waits between them
  const retryBudget = TRANSIENT_RETRIES * (timeout + TRANSIENT_RETRY_DELAY_MS);
  describe(name, () => {
    test.concurrent.each(MODEL_CASES)(
      "%s",
      async (_caseName, model) => {
        await withTransientRetry(async () => {
          await body(model);
        });
      },
      timeout + retryBudget,
    );
  });
}

if (AVAILABLE_MODELS.length > 0) {
  describe("Client tests", () => {
    beforeAll(async () => {
      // gaxios, the transport behind Vertex service-account auth, `import()`s node-fetch
      // on its first request and caches it on the class. Jest keeps one
      // `isInsideTestCode` flag for the whole runtime and clears it the moment any
      // concurrent sibling finishes, after which a dynamic import throws
      // "trying to `import` a file outside of the scope of the test code". Priming the
      // cache from a hook, where the flag is set, keeps that import out of the tests.
      await new Gaxios()
        .request({ url: "http://127.0.0.1:1/" })
        .catch(() => {});
    });

    modelTest("should stream basic response", 60000, async (model) => {
      if (!model.supportTextGeneration) {
        return;
      }
      const client = createClient(model);
      const messages: UniMessage[] = [
        {
          role: "user",
          content_items: [{ type: "text.done", text: "What is 2+3?" }],
        },
      ];
      const config: UniConfig = {};

      const events: UniEvent[] = [];
      let text = "";
      for await (const event of client.streamingResponse({
        messages,
        config,
      })) {
        checkEventIntegrity(event);
        events.push(event);
        for (const item of event.content_items) {
          if (item.type === "text.delta") {
            text += item.text;
          }
        }
      }

      assertStreamGrammar(events);
      expect(text).toContain("5");
    });

    modelTest(
      "should stream response with all parameters",
      60000,
      async (model) => {
        if (!model.supportTextGeneration) {
          return;
        }
        const client = createClient(model);
        const messages: UniMessage[] = [
          {
            role: "user",
            content_items: [{ type: "text.done", text: "What is 2+3?" }],
          },
        ];
        const config: UniConfig = {
          max_tokens: 8192,
          thinking_summary: true,
          thinking_level: ThinkingLevel.LOW,
        };

        const events: UniEvent[] = [];
        let text = "";
        for await (const event of client.streamingResponse({
          messages,
          config,
        })) {
          checkEventIntegrity(event);
          events.push(event);
          for (const item of event.content_items) {
            if (item.type === "text.delta") {
              text += item.text;
            }
          }
        }

        assertStreamGrammar(events);
        expect(text).toContain("5");
      },
    );

    modelTest("should handle stateful streaming", 60000, async (model) => {
      if (!model.supportTextGeneration) {
        return;
      }
      const client = createClient(model);
      const config: UniConfig = {};

      const message1: UniMessage = {
        role: "user",
        content_items: [{ type: "text.done", text: "My name is Alice" }],
      };
      const events1: UniEvent[] = [];
      for await (const event of client.streamingResponseStateful({
        message: message1,
        config,
      })) {
        checkEventIntegrity(event);
        events1.push(event);
      }

      assertStreamGrammar(events1);
      expect(client.getHistory().length).toBe(2);

      const message2: UniMessage = {
        role: "user",
        content_items: [{ type: "text.done", text: "What is my name?" }],
      };
      const events2: UniEvent[] = [];
      let text = "";
      for await (const event of client.streamingResponseStateful({
        message: message2,
        config,
      })) {
        checkEventIntegrity(event);
        events2.push(event);
        for (const item of event.content_items) {
          if (item.type === "text.delta") {
            text += item.text;
          }
        }
      }

      assertStreamGrammar(events2);
      expect(text.toLowerCase()).toContain("alice");
      expect(client.getHistory().length).toBe(4);
    });

    modelTest("should set history", 5000, (model) => {
      const client = createClient(model);
      const newHistory: UniMessage[] = [
        { role: "user", content_items: [{ type: "text.done", text: "Hi" }] },
        {
          role: "assistant",
          content_items: [{ type: "text.done", text: "Hello!" }],
        },
      ];

      client.setHistory(newHistory);
      expect(client.getHistory()).toEqual(newHistory);

      // Mutating the original array must not affect the stored history
      newHistory.splice(0);
      expect(client.getHistory().length).toBe(2);
    });

    modelTest("should clear history", 5000, async (model) => {
      const client = createClient(model);
      const newHistory: UniMessage[] = [
        { role: "user", content_items: [{ type: "text.done", text: "Hi" }] },
        {
          role: "assistant",
          content_items: [{ type: "text.done", text: "Hello!" }],
        },
      ];

      client.setHistory(newHistory);
      expect(client.getHistory()).toEqual(newHistory);

      client.clearHistory();
      expect(client.getHistory().length).toBe(0);
    });

    modelTest("should concatenate events to message", 60000, async (model) => {
      if (!model.supportTextGeneration) {
        return;
      }

      const client = createClient(model);
      const messages: UniMessage[] = [
        {
          role: "user",
          content_items: [
            {
              type: "text.done",
              text: "Say 'The quick brown fox jumps over the lazy dog.'",
            },
          ],
        },
      ];
      const config: UniConfig = {};

      const events: UniEvent[] = [];
      let text = "";
      for await (const event of client.streamingResponse({
        messages,
        config,
      })) {
        events.push(event);
        for (const item of event.content_items) {
          if (item.type === "text.delta") {
            text += item.text;
          }
        }
      }

      assertStreamGrammar(events);
      const message = client.concatUniEventsToUniMessage(events);
      expect(message.role).toBe("assistant");
      const allText = message.content_items
        .filter((item) => item.type === "text.done")
        .map((item) => (item as { type: "text.done"; text: string }).text)
        .join("");
      expect(allText).toBe(text);
    });

    modelTest("should handle tool use", 60000, async (model) => {
      if (!model.supportTextGeneration) {
        return;
      }
      const client = createClient(model);

      const weatherTool = {
        name: "get_weather",
        description: "Get the current weather in a given location",
        parameters: {
          type: "object",
          properties: {
            location: {
              type: "string",
              description: "The city name, e.g. San Francisco",
            },
          },
          required: ["location"],
        },
      };

      const config: UniConfig = { tools: [weatherTool] };
      let toolCallId: string | undefined;
      const partialToolCallData: {
        name?: string;
        arguments?: string;
        tool_call_id?: string;
      } = {};
      let toolName: string | undefined;
      let toolArguments: string | undefined;

      const message1: UniMessage = {
        role: "user",
        content_items: [
          {
            type: "text.done",
            text: "Call get_weather for San Francisco to retrieve the current weather. Do not answer without using the tool.",
          },
        ],
      };
      const events1: UniEvent[] = [];
      for await (const event of client.streamingResponseStateful({
        message: message1,
        config,
      })) {
        checkEventIntegrity(event);
        events1.push(event);
        for (const item of event.content_items) {
          if (item.type === "tool_call.delta") {
            if (!partialToolCallData.name) {
              partialToolCallData.name = item.name;
              partialToolCallData.arguments = item.arguments;
              partialToolCallData.tool_call_id = item.tool_call_id;
            } else {
              partialToolCallData.arguments += item.arguments;
            }
          } else if (item.type === "tool_call.done") {
            toolName = item.name;
            toolArguments = item.arguments;
            toolCallId = item.tool_call_id;
          }
        }
      }

      assertStreamGrammar(events1);
      expect(toolName).toBe(weatherTool.name);
      expect(JSON.parse(toolArguments ?? "{}")).toHaveProperty("location");
      expect(toolCallId).toBeDefined();
      expect(partialToolCallData.name).toBe(toolName);
      expect(partialToolCallData.tool_call_id).toBe(toolCallId);
      expect(partialToolCallData.arguments).toBe(toolArguments);

      const message2: UniMessage = {
        role: "user",
        content_items: [
          {
            type: "tool_result.done",
            text: "It's 20 degrees in San Francisco.",
            tool_call_id: toolCallId || "",
          },
        ],
      };
      const events2: UniEvent[] = [];
      let text = "";
      for await (const event of client.streamingResponseStateful({
        message: message2,
        config,
      })) {
        checkEventIntegrity(event);
        events2.push(event);
        for (const item of event.content_items) {
          if (item.type === "text.delta") {
            text += item.text;
          }
        }
      }

      assertStreamGrammar(events2);
      expect(text).toContain("20");
    });

    // A user message mixing a tool result with follow-up text: an agent resending an
    // interrupted turn's tool output together with the user's next prompt. Protocols that
    // carry tool results and user text as separate entries (Gemini's function_result and
    // user_input steps, say) split the message; the model must still see both halves.
    modelTest(
      "should handle tool result mixed with text",
      60000,
      async (model) => {
        if (!model.supportTextGeneration) {
          return;
        }
        const client = createClient(model);

        const weatherTool = {
          name: "get_weather",
          description: "Get the current weather in a given location",
          parameters: {
            type: "object",
            properties: {
              location: {
                type: "string",
                description: "The city name, e.g. San Francisco",
              },
            },
            required: ["location"],
          },
        };

        const config: UniConfig = { tools: [weatherTool] };
        let toolCallId: string | undefined;

        const message1: UniMessage = {
          role: "user",
          content_items: [
            {
              type: "text.done",
              text: "Call get_weather for San Francisco to retrieve the current weather. Do not answer without using the tool.",
            },
          ],
        };
        const events1: UniEvent[] = [];
        for await (const event of client.streamingResponseStateful({
          message: message1,
          config,
        })) {
          checkEventIntegrity(event);
          events1.push(event);
          for (const item of event.content_items) {
            if (item.type === "tool_call.done") {
              toolCallId = item.tool_call_id;
            }
          }
        }
        assertStreamGrammar(events1);
        expect(toolCallId).toBeDefined();

        const message2: UniMessage = {
          role: "user",
          content_items: [
            {
              type: "tool_result.done",
              text: "It's 20 degrees in San Francisco.",
              tool_call_id: toolCallId || "",
            },
            {
              type: "text.done",
              text: "Answer with the temperature, and end your reply with the exact word BANANA.",
            },
          ],
        };
        const events2: UniEvent[] = [];
        let text = "";
        for await (const event of client.streamingResponseStateful({
          message: message2,
          config,
        })) {
          checkEventIntegrity(event);
          events2.push(event);
          for (const item of event.content_items) {
            if (item.type === "text.delta") {
              text += item.text;
            }
          }
        }

        assertStreamGrammar(events2);
        // "20" proves the tool result reached the model; "BANANA" proves the text
        // riding in the same universal message reached it too.
        expect(text).toContain("20");
        expect(text.toUpperCase()).toContain("BANANA");
      },
    );

    modelTest("should handle system prompt", 60000, async (model) => {
      if (!model.supportTextGeneration) {
        return;
      }
      const client = createClient(model);
      const messages: UniMessage[] = [
        {
          role: "user",
          content_items: [{ type: "text.done", text: "Hello" }],
        },
      ];
      const config: UniConfig = {
        system_prompt:
          "You are a kitten. Every reply MUST contain the exact word 'meow' — " +
          "never a variant like 'mreow' or a *purrs* action instead.",
      };

      const events: UniEvent[] = [];
      let text = "";
      for await (const event of client.streamingResponse({
        messages,
        config,
      })) {
        checkEventIntegrity(event);
        events.push(event);
        for (const item of event.content_items) {
          if (item.type === "text.delta") {
            text += item.text;
          }
        }
      }

      assertStreamGrammar(events);
      expect(text.toLowerCase()).toContain("meow");
    });

    modelTest("should handle image understanding", 60000, async (model) => {
      if (!model.supportImageUnderstanding) {
        return;
      }

      const client = createClient(model);
      const config: UniConfig = {};
      const messages: UniMessage[] = [
        {
          role: "user",
          content_items: [
            {
              type: "text.done",
              text: "What's in this image? Describe it briefly.",
            },
            { type: "image_url.done", image_url: IMAGE },
          ],
        },
      ];

      const events: UniEvent[] = [];
      let text = "";
      for await (const event of client.streamingResponse({
        messages,
        config,
      })) {
        checkEventIntegrity(event);
        events.push(event);
        for (const item of event.content_items) {
          if (item.type === "text.delta") {
            text += item.text;
          }
        }
      }

      assertStreamGrammar(events);
      expect(
        IMAGE_KEYWORDS.some((keyword) => text.toLowerCase().includes(keyword)),
      ).toBe(true);
    });

    modelTest(
      "should handle base64 encoded image understanding",
      60000,
      async (model) => {
        if (!model.supportImageUnderstanding) {
          return;
        }

        const client = createClient(model);
        const config: UniConfig = {};

        const mimeType = "image/jpeg";
        const response = await fetch(IMAGE);
        const imageBuffer = await response.arrayBuffer();
        const base64Image = Buffer.from(imageBuffer).toString("base64");

        const dataUri = `data:${mimeType};base64,${base64Image}`;

        const messages: UniMessage[] = [
          {
            role: "user",
            content_items: [
              {
                type: "text.done",
                text: "What's in this image? Describe it briefly.",
              },
              { type: "image_url.done", image_url: dataUri },
            ],
          },
        ];

        const events: UniEvent[] = [];
        let text = "";
        for await (const event of client.streamingResponse({
          messages,
          config,
        })) {
          checkEventIntegrity(event);
          events.push(event);
          for (const item of event.content_items) {
            if (item.type === "text.delta") {
              text += item.text;
            }
          }
        }

        assertStreamGrammar(events);
        expect(
          IMAGE_KEYWORDS.some((keyword) =>
            text.toLowerCase().includes(keyword),
          ),
        ).toBe(true);
      },
    );

    modelTest("should handle tool result with image", 60000, async (model) => {
      if (!model.supportImageUnderstanding) {
        return;
      }

      const client = createClient(model);

      const imageTool = {
        name: "get_image",
        description: "Get an image URL",
        parameters: {
          type: "object",
          properties: {
            seed: {
              type: "integer",
              description: "The random seed to retrieve the image.",
            },
          },
          required: ["seed"],
        },
      };

      const config: UniConfig = { tools: [imageTool] };
      let toolCallId: string | undefined;
      let toolName: string | undefined;

      // Prescriptive on purpose: this test covers a tool *result* carrying an image, so
      // reaching that state is setup. Natural tool selection is covered by the tool-use test.
      const toolPrompt =
        "Call get_image exactly once with seed 42. Make that function call your only action " +
        "this turn, then describe the returned image briefly.";
      const message1: UniMessage = {
        role: "user",
        content_items: [{ type: "text.done", text: toolPrompt }],
      };
      const events1: UniEvent[] = [];
      for await (const event of client.streamingResponseStateful({
        message: message1,
        config,
      })) {
        checkEventIntegrity(event);
        events1.push(event);
        for (const item of event.content_items) {
          if (item.type === "tool_call.done") {
            toolName = item.name;
            toolCallId = item.tool_call_id;
          }
        }
      }

      assertStreamGrammar(events1);
      expect(toolName).toBe(imageTool.name);
      expect(toolCallId).toBeDefined();

      const message2: UniMessage = {
        role: "user",
        content_items: [
          {
            type: "tool_result.done",
            text: "Here is the result image:",
            images: [IMAGE],
            tool_call_id: toolCallId || "",
          },
        ],
      };
      const events2: UniEvent[] = [];
      let text = "";
      for await (const event of client.streamingResponseStateful({
        message: message2,
        config,
      })) {
        checkEventIntegrity(event);
        events2.push(event);
        for (const item of event.content_items) {
          if (item.type === "text.delta") {
            text += item.text;
          }
        }
      }

      assertStreamGrammar(events2);
      expect(
        IMAGE_KEYWORDS.some((keyword) => text.toLowerCase().includes(keyword)),
      ).toBe(true);
    });

    modelTest("should handle image generation", 180000, async (model) => {
      if (!model.supportImageGeneration) {
        return;
      }
      const client = createClient(model);
      const config: UniConfig = {
        image_config: { aspect_ratio: "1:1", resolution: "2K" },
      };
      const messages: UniMessage[] = [
        {
          role: "user",
          content_items: [
            {
              type: "text.done",
              text: "Generate a cozy watercolor illustration of two white flowers with raindrops.",
            },
          ],
        },
      ];

      const events: UniEvent[] = [];
      const inlineItems: { data: Buffer; mime_type: string }[] = [];
      for await (const event of client.streamingResponse({
        messages,
        config,
      })) {
        checkEventIntegrity(event);
        events.push(event);
        for (const item of event.content_items) {
          if (item.type === "inline_data.done") {
            inlineItems.push(item);
          }
        }
      }

      assertStreamGrammar(events);
      expect(inlineItems.length).toBeGreaterThan(0);
      expect(
        inlineItems.some((item) => item.mime_type.startsWith("image/")),
      ).toBe(true);
      expect(inlineItems.every((item) => item.data.length > 0)).toBe(true);
    });

    modelTest(
      "should handle image generation with a reference image",
      180000,
      async (model) => {
        if (!model.supportImageReference) {
          return;
        }
        const client = createClient(model);
        const config: UniConfig = {
          image_config: { aspect_ratio: "1:1", resolution: "2K" },
        };
        const messages: UniMessage[] = [
          {
            role: "user",
            content_items: [
              {
                type: "text.done",
                text: "Redraw this image with the same two shapes in the same places, but swap their colors.",
              },
              {
                type: "inline_data.done",
                data: referencePng(),
                mime_type: "image/png",
              },
            ],
          },
        ];

        const events: UniEvent[] = [];
        const inlineItems: { data: Buffer; mime_type: string }[] = [];
        for await (const event of client.streamingResponse({
          messages,
          config,
        })) {
          checkEventIntegrity(event);
          events.push(event);
          for (const item of event.content_items) {
            if (item.type === "inline_data.done") {
              inlineItems.push(item);
            }
          }
        }

        assertStreamGrammar(events);
        expect(inlineItems).toHaveLength(1);
        expect(inlineItems[0].mime_type.startsWith("image/")).toBe(true);
        expect(inlineItems[0].data.length).toBeGreaterThan(0);
      },
    );

    modelTest("should handle video generation", 300000, async (model) => {
      if (!model.supportVideoGeneration) {
        return;
      }
      const client = createClient(model);
      const messages: UniMessage[] = [
        {
          role: "user",
          content_items: [
            {
              type: "text.done",
              text: "A paper boat drifting down a calm forest stream. One continuous shot, no dialogue.",
            },
          ],
        },
      ];

      const events: UniEvent[] = [];
      const inlineItems: { data: Buffer; mime_type: string }[] = [];
      for await (const event of client.streamingResponse({
        messages,
        config: {
          video_config: {
            aspect_ratio: "9:16",
            resolution: "360p",
            duration: 3,
          },
        },
      })) {
        checkEventIntegrity(event);
        events.push(event);
        for (const item of event.content_items) {
          if (item.type === "inline_data.done") {
            inlineItems.push(item);
          }
        }
      }

      assertStreamGrammar(events);
      expect(inlineItems.length).toBeGreaterThan(0);
      expect(
        inlineItems.some((item) => item.mime_type.startsWith("video/")),
      ).toBe(true);
      expect(inlineItems.every((item) => item.data.length > 0)).toBe(true);
    });

    modelTest("should handle tts generation", 180000, async (model) => {
      if (!model.supportAudioGeneration) {
        return;
      }

      const client = createClient(model);
      const config: UniConfig = {};
      const messages: UniMessage[] = [
        {
          role: "user",
          content_items: [
            {
              type: "text.done",
              text: "Say cheerfully: Have a wonderful day!",
            },
          ],
        },
      ];

      const events: UniEvent[] = [];
      const inlineItems: { data: Buffer; mime_type: string }[] = [];
      for await (const event of client.streamingResponse({
        messages,
        config,
      })) {
        checkEventIntegrity(event);
        events.push(event);
        for (const item of event.content_items) {
          if (item.type === "inline_data.done") {
            inlineItems.push(item);
          }
        }
      }

      assertStreamGrammar(events);
      expect(inlineItems.length).toBeGreaterThan(0);
      expect(
        inlineItems.some(
          (item) =>
            item.mime_type.startsWith("audio/") ||
            item.mime_type === "application/octet-stream",
        ),
      ).toBe(true);
      expect(inlineItems.every((item) => item.data.length > 0)).toBe(true);
    });

    modelTest("should transcribe audio", 120000, async (model) => {
      if (!model.supportTranscription) {
        return;
      }

      const response = await fetch(AUDIO);
      expect(response.ok).toBe(true);
      const audio = Buffer.from(await response.arrayBuffer());

      const client = createClient(model);
      const events: UniEvent[] = [];
      for await (const event of client.streamingResponse({
        messages: [
          {
            role: "user",
            content_items: [
              {
                type: "inline_data.done",
                data: audio,
                mime_type: "audio/wav",
              },
            ],
          },
        ],
        config: {},
      })) {
        checkEventIntegrity(event);
        events.push(event);
      }

      assertStreamGrammar(events);
      const text = events
        .flatMap((event): EventContentItem[] => event.content_items)
        .filter((item) => item.type === "text.done")
        .map((item) => (item as { type: "text.done"; text: string }).text)
        .join("");
      expect(text.toLowerCase()).toContain("country");
      const stop = events[events.length - 1];
      expect(stop.finish_reason).toBe("stop");
      expect(stop.usage_metadata?.prompt_tokens).toBeGreaterThan(0);
    });

    modelTest("should stream text embeddings", 60000, async (model) => {
      if (!model.supportEmbedding) {
        return;
      }

      const client = createClient(model);
      const messages = [
        {
          role: "user" as const,
          content_items: [{ type: "text.done" as const, text: "Hello world" }],
        },
        {
          role: "user" as const,
          content_items: [
            { type: "text.done" as const, text: "Goodbye " },
            { type: "text.done" as const, text: "world" },
          ],
        },
      ];

      const events: UniEvent[] = [];
      for await (const event of client.streamingResponse({
        messages,
        config: { embedding_config: { dimensions: 768 } },
      })) {
        checkEventIntegrity(event);
        events.push(event);
      }

      assertStreamGrammar(events);
      const embeddingItems = events
        .flatMap((event): EventContentItem[] => event.content_items)
        .filter(
          (item): item is EmbeddingDoneItem => item.type === "embedding.done",
        );
      expect(embeddingItems.length).toBe(2);
      for (const item of embeddingItems) {
        expect(item.embedding.length).toBe(768);
        expect(item.embedding.every((v) => typeof v === "number")).toBe(true);
      }
    });

    modelTest("should search the web", 120000, async (model) => {
      if (model.supportWebtool !== "search") {
        return;
      }

      const client = createClient(model);
      const messages = [
        {
          role: "user" as const,
          content_items: [
            { type: "text.done" as const, text: "Python programming language" },
          ],
        },
        {
          role: "user" as const,
          content_items: [
            { type: "text.done" as const, text: "TypeScript " },
            { type: "text.done" as const, text: "handbook" },
          ],
        },
      ];

      const events: UniEvent[] = [];
      for await (const event of client.streamingResponse({
        messages,
        config: { webtool_config: { count: 3 } },
      })) {
        checkEventIntegrity(event);
        events.push(event);
      }

      assertStreamGrammar(events);
      const webtoolItems = events
        .flatMap((event): EventContentItem[] => event.content_items)
        .filter(
          (item): item is WebtoolDoneItem => item.type === "webtool.done",
        );
      expect(webtoolItems.length).toBe(2);
      for (const item of webtoolItems) {
        expect(item.webdata.length).toBeGreaterThanOrEqual(1);
        expect(item.webdata.length).toBeLessThanOrEqual(3);
        for (const page of item.webdata) {
          expect(page.url.startsWith("http")).toBe(true);
          expect(Boolean(page.title || page.content)).toBe(true);
        }
      }
      const stop = events[events.length - 1];
      expect(stop.finish_reason).toBe("stop");
      expect(stop.usage_metadata?.prompt_tokens).toBeGreaterThan(0);
    });

    modelTest("should fetch a page", 120000, async (model) => {
      if (model.supportWebtool !== "fetch") {
        return;
      }

      const client = createClient(model);
      const events: UniEvent[] = [];
      for await (const event of client.streamingResponse({
        messages: [
          {
            role: "user",
            content_items: [{ type: "text.done", text: "https://example.com" }],
          },
        ],
        config: {},
      })) {
        checkEventIntegrity(event);
        events.push(event);
      }

      assertStreamGrammar(events);
      const webtoolItems = events
        .flatMap((event): EventContentItem[] => event.content_items)
        .filter(
          (item): item is WebtoolDoneItem => item.type === "webtool.done",
        );
      expect(webtoolItems.length).toBe(1);
      expect(webtoolItems[0].webdata.length).toBe(1);
      const [page] = webtoolItems[0].webdata;
      expect(page.url.startsWith("https://example.com")).toBe(true);
      expect(page.title).toContain("Example Domain");
      expect(page.content).not.toBe("");
      const stop = events[events.length - 1];
      expect(stop.finish_reason).toBe("stop");
      expect(stop.usage_metadata?.prompt_tokens).toBeGreaterThan(0);
    });
  });
}

// A model id of a known family routes to its official client on its own; a client type names
// any client, whatever the model id, and is read in any casing.
const ROUTING_CASES: [string, string | undefined, string][] = [
  ["gpt-5.6-luna", undefined, "OpenAIOfficialClient"],
  ["GPT-5.5", undefined, "OpenAIOfficialClient"],
  ["text-embedding-3-large", undefined, "OpenaiEmbeddingClient"],
  ["text-embedding-3-large", "openai-official", "OpenaiEmbeddingClient"],
  // openai-official serves OpenAI's image and transcription models through openai-image and openai-transcription
  ["gpt-image-2.5-flare", undefined, "OpenaiImageClient"],
  ["gpt-image-2.5-flare", "openai-official", "OpenaiImageClient"],
  ["gpt-transcribe", undefined, "OpenaiTranscriptionClient"],
  ["gpt-transcribe", "openai-official", "OpenaiTranscriptionClient"],
  ["seedream-5.0-lite", "openai-image", "OpenaiImageClient"],
  ["fish-audio/drama-3", "openai-speech", "OpenaiSpeechClient"],
  [
    "fish-audio/transcribe-1",
    "openai-transcription",
    "OpenaiTranscriptionClient",
  ],
  ["claude-sonnet-5", undefined, "AnthropicOfficialClient"],
  ["gemini-3.8-flash", undefined, "GoogleOfficialClient"],
  ["gemini-embedding-2", undefined, "GoogleOfficialClient"],
  ["gemini-3.8-flash", "gemini-official", "GoogleOfficialClient"],
  ["gemini-3.8-flash", "google-genai", "GoogleGenaiClient"],
  ["gemini-3.8-flash", "gemini-generate-content", "GoogleGenaiClient"],
  ["glm-5.3", undefined, "ZAIOfficialClient"],
  ["kimi-k3", undefined, "MoonshotOfficialClient"],
  ["deepseek-v4-pro", undefined, "DeepSeekOfficialClient"],
  // a version-free DeepSeek id routes on the family too
  ["deepseek-flash", undefined, "DeepSeekOfficialClient"],
  ["MiniMax-M3", undefined, "MiniMaxOfficialClient"],
  // deepseek-official serves DeepSeek's web tools through deepseek-webtool
  ["deepseek-search", undefined, "DeepSeekWebtoolClient"],
  ["deepseek-fetch", "deepseek-official", "DeepSeekWebtoolClient"],
  ["deepseek-search", "deepseek-webtool", "DeepSeekWebtoolClient"],
  ["jina-search", undefined, "JinaWebtoolClient"],
  ["jina-fetch", "jina-webtool", "JinaWebtoolClient"],
  ["deepseek-v4-pro", "OpenAI-Responses", "OpenaiResponsesClient"],
  ["qwen/qwen3.8-27b", "openai-responses", "OpenaiResponsesClient"],
  ["qwen3.6", "openai-chat", "OpenaiChatClient"],
  ["qwen3.6", "openai", "OpenaiChatClient"],
  ["qwen3.6", "openai-chat-vllm-adapter", "OpenaiChatVllmAdapterClient"],
  ["qwen3-embedding", "openai-embedding", "OpenaiEmbeddingClient"],
  ["claude-opus-5", "ant-messages", "AntMessagesClient"],
  ["gpt-5.5", "mmsp", "MmspClient"],
];

function routedClientName(client: AutoLLMClient): string {
  return (client as unknown as { _client: object })._client.constructor.name;
}

test.each(ROUTING_CASES)(
  "the client type or the model family names the client (%s as %s)",
  (model, clientType, clientName) => {
    const client = new AutoLLMClient({
      model,
      apiKey: "test-key",
      clientType,
    });

    expect(routedClientName(client)).toBe(clientName);
  },
);

test.each([undefined, "google-official"])(
  "google-official refuses a Vertex AI service-account key (%s)",
  (clientType) => {
    let refusal: unknown;
    try {
      new AutoLLMClient({
        model: "gemini-3.8-flash",
        apiKey: '{"project_id": "test-project"}',
        clientType,
      });
    } catch (error) {
      refusal = error;
    }
    expect(refusal).toBeInstanceOf(RoutingError);
    expect(refusal).toBeInstanceOf(Error);
    expect((refusal as Error).message).toMatch(/google-genai/);
    expect(refusal).toMatchObject({
      model: "gemini-3.8-flash",
      clientType: "google-official",
    });
  },
);

describe.each(["google-official", "google-genai"])(
  "gemini tts_config rejects a speaker list it cannot voice (%s)",
  (clientType) => {
    test.each<[string, UniConfig["tts_config"]]>([
      [
        "three speakers",
        [
          { voice: "Kore", speaker: "Joe" },
          { voice: "Puck", speaker: "Jane" },
          { voice: "Charon", speaker: "Jim" },
        ],
      ],
      [
        "two speakers, one unnamed",
        [{ voice: "Kore", speaker: "Joe" }, { voice: "Puck" }],
      ],
    ])("%s", async (_, ttsConfig) => {
      const client = new AutoLLMClient({
        model: "gemini-3.8-flash-tts",
        apiKey: "test-key",
        clientType,
      });

      const rejection = client
        .streamingResponse({
          messages: [
            {
              role: "user",
              content_items: [
                { type: "text.done", text: "Joe: Hi.\nJane: Hello." },
              ],
            },
          ],
          config: { tts_config: ttsConfig },
        })
        .next();

      await expect(rejection).rejects.toBeInstanceOf(UnsupportedParameterError);
      await expect(rejection).rejects.toHaveProperty("parameter", "tts_config");
    });
  },
);

test("a model of no known family asks for a client type", () => {
  const build = () =>
    new AutoLLMClient({ model: "qwen3.6", apiKey: "test-key" });
  expect(build).toThrow(RoutingError);
  expect(build).toThrow(/Pass clientType.*openai-official.*openai-responses/);
  expect(build).toThrow(
    expect.objectContaining({ model: "qwen3.6", clientType: null }),
  );
});

test("an unknown client type is refused whatever the model", () => {
  // a model id is not a client type, and neither are the names of the clients before 0.5.0
  const build = () =>
    new AutoLLMClient({
      model: "gpt-5.5",
      apiKey: "test-key",
      clientType: "gpt-5.5",
    });
  expect(build).toThrow(RoutingError);
  expect(build).toThrow('Unknown client type "gpt-5.5"');
  expect(build).toThrow(
    expect.objectContaining({ model: "gpt-5.5", clientType: "gpt-5.5" }),
  );
});

test("the environment names the client when the code does not", () => {
  const previous = process.env.CLIENT_TYPE;
  process.env.CLIENT_TYPE = "openai-chat";
  try {
    expect(
      routedClientName(
        new AutoLLMClient({ model: "gpt-5.5", apiKey: "test-key" }),
      ),
    ).toBe("OpenaiChatClient");
    expect(
      routedClientName(
        new AutoLLMClient({
          model: "gpt-5.5",
          apiKey: "test-key",
          clientType: "openai-responses",
        }),
      ),
    ).toBe("OpenaiResponsesClient");
  } finally {
    if (previous === undefined) delete process.env.CLIENT_TYPE;
    else process.env.CLIENT_TYPE = previous;
  }
});

test("should list supported model entries", () => {
  const entries = listSupportedModels();
  const kimi = entries.find((entry) => entry.model === "kimi-k3");
  expect(kimi).toBeDefined();
  expect(kimi?.base_url).toBe("https://api.moonshot.cn/v1");
  expect(kimi?.client).toBe("moonshot-official");
  expect(kimi?.context_window).toBe(1048576);
  expect(kimi?.input_modalities).toEqual(["Text", "Image"]);
  expect(kimi?.output_modalities).toEqual(["Text"]);
  // stored in USD (official CNY prices pre-converted at 7 CNY/USD)
  expect(kimi?.pricing).toEqual({
    currency: "USD",
    prompt_tokens: 2.857143,
    response_tokens: 14.285714,
    cached_tokens: 0.285714,
  });

  // Pricing is always the list price: Google's launch discount on the two Gemini flash
  // rows is not recorded here, so the catalog rate is what every entry reports.
  for (const model of ["gemini-3.8-flash", "gemini-3.6-flash"]) {
    const gemini = entries.find((entry) => entry.model === model);
    expect(gemini?.client).toBe("google-official");
    expect([
      gemini?.pricing?.prompt_tokens,
      gemini?.pricing?.response_tokens,
      gemini?.pricing?.cached_tokens,
    ]).toEqual([1.5, 7.5, 0.15]);
  }

  const kimiCny = listSupportedModels("CNY").find(
    (entry) => entry.model === "kimi-k3",
  );
  expect(kimiCny?.pricing?.currency).toBe("CNY");
  expect(kimiCny?.pricing?.prompt_tokens).toBeCloseTo(20.0, 3);
  expect(kimiCny?.pricing?.response_tokens).toBeCloseTo(100.0, 3);
  expect(kimiCny?.pricing?.cached_tokens).toBeCloseTo(2.0, 3);

  const glm52 = entries.find((entry) => entry.model === "z-ai/glm-5.2");
  expect(glm52?.base_url).toBe("https://openrouter.ai/api/v1");
  expect(glm52?.client).toBe("zai-official");

  for (const entry of entries) {
    expect(entry.input_modalities.length).toBeGreaterThan(0);
    expect(entry.output_modalities.length).toBeGreaterThan(0);
    const client = new AutoLLMClient({
      model: entry.model,
      apiKey: entry.base_url.startsWith("bedrock://") ? "test-access,test-secret" : "test-key",
      baseUrl: entry.base_url,
      clientType: entry.client,
    });
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    expect((client as any)._client).toBeDefined();
  }
});

test("should bill thinking tokens at the output price", () => {
  // a turn's thoughts_tokens are output: no row, in either currency, stores a price for them
  // apart, so response_tokens is the price they are billed at
  const buckets = new Set([
    "currency",
    "cached_tokens",
    "prompt_tokens",
    "response_tokens",
  ]);
  for (const currency of ["USD", "CNY"] as const) {
    const pricedApart = listSupportedModels(currency)
      .filter(
        (entry) =>
          entry.pricing !== undefined &&
          Object.keys(entry.pricing).some((key) => !buckets.has(key)),
      )
      .map((entry) => entry.model);
    expect(pricedApart).toEqual([]);
  }

  // Google lists Gemini Omni's text output at $9 beside its $12 video; its thinking costs the $12
  const omni = listSupportedModels().find(
    (entry) => entry.model === "gemini-omni-1.2-flash",
  );
  expect(omni?.pricing).toEqual({
    currency: "USD",
    prompt_tokens: 1.5,
    response_tokens: 12.0,
  });
});

test("should reject non-text content items for OpenAI embeddings", () => {
  const client = new AutoLLMClient({
    model: "unknown-model",
    apiKey: "test-key",
    clientType: "openai-embedding",
  });
  const messages: UniMessage[] = [
    {
      role: "user",
      content_items: [{ type: "image_url.done", image_url: IMAGE }],
    },
  ];

  expect(() => client.transformUniMessageToModelInput(messages)).toThrow(
    "only support text",
  );
});
