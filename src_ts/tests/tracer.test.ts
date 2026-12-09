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

import * as fs from "fs";
import * as os from "os";
import * as path from "path";
import { LLMClient } from "../src/baseClient";
import { UnsupportedParameterError } from "../src/errors";
import { normalizeLegacyHistoryUsage } from "../src/integration/legacyUsage";
import { Tracer } from "../src/integration/tracer";
import {
  emptyModalityCounts,
  EventContentItem,
  textCounts,
  UniEvent,
  UniMessage,
  UsageMetadata,
} from "../src/types";
import {
  expect,
  describe,
  test,
  beforeEach,
  afterEach,
  jest,
} from "@jest/globals";

/**
 * A client whose provider stream is a fixed list of events. The tracer hook lives in the base
 * class's streamingResponse, above this seam, so a traced response runs for real without a
 * network or an API key.
 */
class ScriptedClient extends LLMClient {
  constructor(private readonly events: UniEvent[]) {
    super();
    this._model = "fake-model";
  }

  transformUniConfigToModelConfig(): undefined {
    return undefined;
  }

  transformUniMessageToModelInput(messages: UniMessage[]): UniMessage[] {
    return messages;
  }

  transformModelOutputToUniEvent(modelOutput: UniEvent): UniEvent {
    return modelOutput;
  }

  async *_streamingResponseInternal(): AsyncGenerator<UniEvent> {
    for (const event of this.events) {
      yield this.transformModelOutputToUniEvent(event);
    }
  }

  async listModels(): Promise<string[]> {
    return [];
  }
}

function delta(item: EventContentItem): UniEvent {
  return {
    role: "assistant",
    event_type: "delta",
    content_items: [item],
    usage_metadata: null,
    finish_reason: null,
  };
}

const STOP: UniEvent = {
  role: "assistant",
  event_type: "stop",
  content_items: [],
  usage_metadata: {
    cached_tokens: textCounts(0),
    prompt_tokens: textCounts(1),
    thoughts_tokens: null,
    response_tokens: textCounts(2),
  },
  finish_reason: "stop",
};

describe("Tracer", () => {
  let tempCacheDir: string;

  beforeEach(() => {
    tempCacheDir = fs.mkdtempSync(path.join(process.cwd(), "test-cache-"));
  });

  afterEach(() => {
    if (fs.existsSync(tempCacheDir)) {
      fs.rmSync(tempCacheDir, { recursive: true, force: true });
    }
  });

  test("should initialize with cache directory", () => {
    const tracer = new Tracer(tempCacheDir);
    expect(fs.existsSync(tempCacheDir)).toBe(true);
  });

  test("should save conversation history to files", () => {
    const tracer = new Tracer(tempCacheDir);

    const model = "fake-model";
    const history: UniMessage[] = [
      {
        role: "user",
        content_items: [{ type: "text.done", text: "Hello" }],
      },
      {
        role: "assistant",
        content_items: [{ type: "text.done", text: "Hi there!" }],
      },
    ];

    const config = { temperature: 0.7 };
    const configWithModel = { ...config, model };
    const fileId = "test/conversation";

    tracer.saveHistory(model, history, fileId, config);

    const jsonPath = path.join(tempCacheDir, fileId + ".json");
    const txtPath = path.join(tempCacheDir, fileId + ".txt");

    expect(fs.existsSync(jsonPath)).toBe(true);
    expect(fs.existsSync(txtPath)).toBe(true);

    const txtContent = fs.readFileSync(txtPath, "utf-8");
    expect(txtContent).toContain("USER:");
    expect(txtContent).toContain("ASSISTANT:");
    expect(txtContent).toContain("Hello");
    expect(txtContent).toContain("Hi there!");
    expect(txtContent).toContain("temperature");

    const jsonContent = JSON.parse(fs.readFileSync(jsonPath, "utf-8"));
    expect(jsonContent.history).toHaveLength(2);
    expect(jsonContent.config).toEqual(configWithModel);
    expect(jsonContent.timestamp).toBeDefined();
  });

  test("should create necessary directories when saving history", () => {
    const tracer = new Tracer(tempCacheDir);

    const model = "fake-model";
    const history: UniMessage[] = [
      {
        role: "user",
        content_items: [{ type: "text.done", text: "Test" }],
      },
    ];

    const fileId = "agent1/subfolder/conversation";
    const config = {};

    tracer.saveHistory(model, history, fileId, config);

    const jsonPath = path.join(tempCacheDir, fileId + ".json");
    expect(fs.existsSync(jsonPath)).toBe(true);
    expect(fs.existsSync(path.dirname(jsonPath))).toBe(true);
  });

  test("should overwrite existing files", () => {
    const tracer = new Tracer(tempCacheDir);

    const model = "fake-model";
    const history1: UniMessage[] = [
      {
        role: "user",
        content_items: [{ type: "text.done", text: "First message" }],
      },
    ];

    const history2: UniMessage[] = [
      {
        role: "user",
        content_items: [{ type: "text.done", text: "Second message" }],
      },
    ];

    const fileId = "test/conversation";
    const config = {};

    tracer.saveHistory(model, history1, fileId, config);
    tracer.saveHistory(model, history2, fileId, config);

    const jsonPath = path.join(tempCacheDir, fileId + ".json");
    const jsonContent = JSON.parse(fs.readFileSync(jsonPath, "utf-8"));

    expect(jsonContent.history).toHaveLength(1);
    expect(jsonContent.history[0].content_items[0].text).toBe("Second message");
  });

  test("should handle relative paths", () => {
    const tracer = new Tracer(tempCacheDir);

    const model = "fake-model";
    const history: UniMessage[] = [
      {
        role: "user",
        content_items: [{ type: "text.done", text: "Test" }],
      },
    ];

    const relativePath = "conversations/conv1";
    const config = {};

    tracer.saveHistory(model, history, relativePath, config);

    const jsonPath = path.join(tempCacheDir, relativePath + ".json");
    expect(fs.existsSync(jsonPath)).toBe(true);
  });

  test("should append the suffixes to a trace id with a dot", async () => {
    const tracer = new Tracer(tempCacheDir);
    const history: UniMessage[] = [
      { role: "user", content_items: [{ type: "text.done", text: "Test" }] },
    ];
    tracer.saveHistory("fake-model", history, "agent/v1.2", {});

    expect(fs.readdirSync(path.join(tempCacheDir, "agent")).sort()).toEqual([
      "v1.2.json",
      "v1.2.txt",
    ]);
    const supertest = await import("supertest");
    const app = tracer.createWebApp();
    expect((await supertest.default(app).get("/agent/v1.2.json")).status).toBe(
      200,
    );
    expect((await supertest.default(app).get("/agent/v1.2.txt")).status).toBe(
      200,
    );
  });

  test("should write the timestamp in UTC as toISOString does", () => {
    const tracer = new Tracer(tempCacheDir);
    tracer.saveHistory("fake-model", [], "test/timestamp", {});

    const { timestamp } = JSON.parse(
      fs.readFileSync(
        path.join(tempCacheDir, "test", "timestamp.json"),
        "utf-8",
      ),
    );
    expect(timestamp).toMatch(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/);
    expect(Math.abs(Date.now() - Date.parse(timestamp))).toBeLessThan(60000);
  });

  test.each([
    "",
    ".",
    "..",
    "agent/..",
    "../outside",
    "agent/../../outside",
    "{root}/outside",
    "{root}/cache/inside",
  ])(
    "should refuse the trace id %j outside the cache directory and write nothing",
    (template) => {
      const root = fs.mkdtempSync(path.join(os.tmpdir(), "mmsp-trace-"));
      try {
        const tracer = new Tracer(path.join(root, "cache"));
        const traceId = template.replace("{root}", root);

        let error: unknown;
        try {
          tracer.saveHistory("fake-model", [], traceId, {});
        } catch (caught) {
          error = caught;
        }

        expect(error).toBeInstanceOf(UnsupportedParameterError);
        expect(error).toMatchObject({
          client: "Tracer",
          parameter: "trace_id",
          message:
            `Tracer does not support trace_id '${traceId}': ` +
            "it must be a relative path that stays inside the cache directory.",
        });
        expect(fs.readdirSync(root)).toEqual(["cache"]);
        expect(fs.readdirSync(path.join(root, "cache"))).toEqual([]);
      } finally {
        fs.rmSync(root, { recursive: true, force: true });
      }
    },
  );

  test.each([
    ["agent/../kept", ["kept.json", "kept.txt"]],
    ["agent/run/..", ["agent.json", "agent.txt"]],
    ["trailing/", ["trailing.json", "trailing.txt"]],
  ])(
    "should save the trace id %j that stays inside the cache directory under its normalized path",
    (traceId, files) => {
      const tracer = new Tracer(tempCacheDir);
      tracer.saveHistory("fake-model", [], traceId, {});

      expect(fs.readdirSync(tempCacheDir).sort()).toEqual(files);
    },
  );

  test("should refuse a symlink leading outside the cache directory and follow one inside", async () => {
    const root = fs.mkdtempSync(path.join(os.tmpdir(), "mmsp-trace-"));
    try {
      const cacheDir = path.join(root, "cache");
      fs.mkdirSync(path.join(root, "outside"));
      fs.writeFileSync(path.join(root, "outside", "secret.txt"), "secret");
      fs.mkdirSync(path.join(cacheDir, "real"), { recursive: true });
      fs.symlinkSync(path.join(root, "outside"), path.join(cacheDir, "out"));
      fs.symlinkSync(path.join(cacheDir, "real"), path.join(cacheDir, "alias"));
      const tracer = new Tracer(cacheDir);
      const history: UniMessage[] = [
        { role: "user", content_items: [{ type: "text.done", text: "Test" }] },
      ];

      expect(() =>
        tracer.saveHistory("fake-model", history, "out/conv", {}),
      ).toThrow(UnsupportedParameterError);
      tracer.saveHistory("fake-model", history, "alias/conv", {});

      expect(fs.readdirSync(path.join(root, "outside"))).toEqual([
        "secret.txt",
      ]);
      expect(fs.readdirSync(path.join(cacheDir, "real")).sort()).toEqual([
        "conv.json",
        "conv.txt",
      ]);
      const app = tracer.createWebApp();
      const supertest = await import("supertest");
      expect((await supertest.default(app).get("/out/secret.txt")).status).toBe(
        403,
      );
      expect(
        (await supertest.default(app).get("/alias/conv.json")).status,
      ).toBe(200);
      const listing = (await supertest.default(app).get("/")).text;
      expect(listing).toContain('href="/alias"');
      expect(listing).not.toContain('href="/out"');
    } finally {
      fs.rmSync(root, { recursive: true, force: true });
    }
  });

  test("should take an empty MMSP_CACHE_DIR as unset: the cache directory under the working directory", () => {
    const root = fs.mkdtempSync(path.join(os.tmpdir(), "mmsp-trace-"));
    const previousCwd = process.cwd();
    const previousCacheDir = process.env.MMSP_CACHE_DIR;
    try {
      process.chdir(root);
      process.env.MMSP_CACHE_DIR = "";
      new Tracer().saveHistory("fake-model", [], "conv", {});

      expect(fs.readdirSync(root)).toEqual(["cache"]);
      expect(fs.readdirSync(path.join(root, "cache")).sort()).toEqual([
        "conv.json",
        "conv.txt",
      ]);
    } finally {
      process.chdir(previousCwd);
      if (previousCacheDir === undefined) {
        delete process.env.MMSP_CACHE_DIR;
      } else {
        process.env.MMSP_CACHE_DIR = previousCacheDir;
      }
      fs.rmSync(root, { recursive: true, force: true });
    }
  });

  test("should refuse a sibling whose name begins with the cache directory name", async () => {
    const root = fs.mkdtempSync(path.join(os.tmpdir(), "mmsp-trace-"));
    try {
      fs.mkdirSync(path.join(root, "cache2"));
      fs.writeFileSync(path.join(root, "cache2", "secret.txt"), "secret");
      const app = new Tracer(path.join(root, "cache")).createWebApp();
      const supertest = await import("supertest");

      const response = await supertest
        .default(app)
        .get("/..%2Fcache2/secret.txt");
      expect(response.status).toBe(403);
    } finally {
      fs.rmSync(root, { recursive: true, force: true });
    }
  });

  test("should link a trace named with a space, a #, a % or CJK so that the link opens it", async () => {
    const tracer = new Tracer(tempCacheDir);
    const history: UniMessage[] = [
      { role: "user", content_items: [{ type: "text.done", text: "Test" }] },
    ];
    for (const traceId of ["run #1", "100%", "会话/001"]) {
      tracer.saveHistory("fake-model", history, traceId, {});
    }

    const app = tracer.createWebApp();
    const supertest = await import("supertest");
    const listing = (await supertest.default(app).get("/")).text;
    for (const href of [
      "/run%20%231.json",
      "/100%25.txt",
      "/%E4%BC%9A%E8%AF%9D",
    ]) {
      expect(listing).toContain(`href="${href}"`);
    }
    expect(
      (await supertest.default(app).get("/%E4%BC%9A%E8%AF%9D")).text,
    ).toContain('href="/%E4%BC%9A%E8%AF%9D/001.json"');
    for (const url of [
      "/run%20%231.json",
      "/100%25.txt",
      "/%E4%BC%9A%E8%AF%9D/001.json",
    ]) {
      const response = await supertest.default(app).get(url);
      expect(response.status).toBe(200);
      expect(response.text).toContain("Test");
    }
  });

  test("should create web app", () => {
    const tracer = new Tracer(tempCacheDir);
    const app = tracer.createWebApp();
    expect(app).toBeDefined();
  });

  test("should format history with usage metadata", () => {
    const tracer = new Tracer(tempCacheDir);

    const model = "fake-model";
    const history: UniMessage[] = [
      {
        role: "user",
        content_items: [{ type: "text.done", text: "Hello" }],
      },
      {
        role: "assistant",
        content_items: [{ type: "text.done", text: "Hi!" }],
        usage_metadata: {
          prompt_tokens: textCounts(10),
          thoughts_tokens: textCounts(5),
          response_tokens: textCounts(15),
          cached_tokens: textCounts(2),
        },
        finish_reason: "stop",
      },
    ];

    const config = {};
    const fileId = "test/metadata_test";

    tracer.saveHistory(model, history, fileId, config);

    const txtPath = path.join(tempCacheDir, fileId + ".txt");
    const txtContent = fs.readFileSync(txtPath, "utf-8");

    expect(txtContent).toContain("Prompt Tokens: 10");
    expect(txtContent).toContain("Thoughts Tokens: 5");
    expect(txtContent).toContain("Response Tokens: 15");
    expect(txtContent).toContain("Cached Tokens: 2");
    expect(txtContent).toContain("Finish Reason: stop");
  });

  test("lists the modalities of a count that holds media and the tool calls apart", async () => {
    const tracer = new Tracer(tempCacheDir);
    const history: UniMessage[] = [
      {
        role: "assistant",
        content_items: [{ type: "text.done", text: "Here it is." }],
        usage_metadata: {
          cached_tokens: null,
          prompt_tokens: { ...textCounts(20), image: 1120 },
          thoughts_tokens: textCounts(40),
          response_tokens: {
            ...emptyModalityCounts(),
            text: 130,
            image: 1120,
            tool: 2,
          },
        },
        finish_reason: "stop",
      },
    ];

    tracer.saveHistory("fake-model", history, "test/modality_test", {});

    const txtContent = fs.readFileSync(
      path.join(tempCacheDir, "test/modality_test.txt"),
      "utf-8",
    );
    expect(txtContent).toContain("Prompt Tokens: 1140 (text 20, image 1120)");
    expect(txtContent).toContain("Thoughts Tokens: 40\n");
    expect(txtContent).toContain(
      "Response Tokens: 1250 (text 130, image 1120)",
    );
    expect(txtContent).toContain("Tool Calls: 2");
    // tool calls are not tokens
    expect(txtContent).toContain("Total Tokens: 2430");

    const supertest = await import("supertest");
    const page = (
      await supertest
        .default(tracer.createWebApp())
        .get("/test/modality_test.json")
    ).text;
    expect(page).toContain(
      '<span title="text 130, image 1,120">Response <b>1,250</b></span>',
    );
    expect(page).toContain("<span>Thoughts <b>40</b></span>");
    expect(page).toContain("<span>Tool calls <b>2</b></span>");
    expect(page).toContain("<span>Total <b>2,430</b></span>");
  });

  test("should pre-render system and tools in config", () => {
    const tracer = new Tracer(tempCacheDir);

    const model = "fake-model";
    const history: UniMessage[] = [
      {
        role: "user",
        content_items: [{ type: "text.done", text: "Hello" }],
      },
    ];

    const config = {
      system_prompt: "You are a helpful assistant.",
      tools: [
        {
          name: "get_weather",
          description: "Get the weather for a location",
          parameters: {
            type: "object",
            properties: {
              location: { type: "string", description: "City name" },
            },
          },
        },
      ],
      temperature: 0.7,
    };
    const fileId = "test/config_render_test";

    tracer.saveHistory(model, history, fileId, config);

    const txtPath = path.join(tempCacheDir, fileId + ".txt");
    const txtContent = fs.readFileSync(txtPath, "utf-8");

    // Check that system_prompt is rendered with proper formatting
    expect(txtContent).toContain("system_prompt:");
    expect(txtContent).toContain("You are a helpful assistant");

    // Check that tools are rendered as JSON
    expect(txtContent).toContain("tools:");
    expect(txtContent).toContain("get_weather");
    expect(txtContent).toContain("parameters");
  });

  test("should format audio inline data in history export", () => {
    const tracer = new Tracer(tempCacheDir);

    const model = "fake-model";
    const history: UniMessage[] = [
      {
        role: "user",
        content_items: [{ type: "text.done", text: "Hello" }],
      },
      {
        role: "assistant",
        content_items: [
          {
            type: "inline_data.done",
            data: Buffer.from([0x00, 0x01, 0x02, 0x03]),
            mime_type: "audio/pcm",
          },
        ],
      },
    ];

    const fileId = "test/audio_inline_data";
    const config = {};

    tracer.saveHistory(model, history, fileId, config);

    const txtPath = path.join(tempCacheDir, fileId + ".txt");
    const txtContent = fs.readFileSync(txtPath, "utf-8");

    expect(txtContent).toContain("Inline Audio: audio/pcm");
  });

  test("should play a PCM clip at the rate and channels its MIME type names", async () => {
    const tracer = new Tracer(tempCacheDir);
    const pcm = Buffer.from(
      Array.from({ length: 16 }, (_, index) => index % 2),
    );
    tracer.saveHistory(
      "fake-model",
      [
        {
          role: "assistant",
          content_items: [
            {
              type: "inline_data.done",
              data: pcm,
              mime_type: "audio/l16; rate=44100; channels=2",
            },
          ],
        },
      ],
      "test/pcm_rate",
      {},
    );

    const app = tracer.createWebApp();
    const supertest = await import("supertest");
    const response = await supertest.default(app).get("/test/pcm_rate.json");
    const wav = Buffer.from(
      /data:audio\/wav;base64,([A-Za-z0-9+/=]+)/.exec(response.text)![1],
      "base64",
    );
    expect([wav.readUInt32LE(24), wav.readUInt16LE(22)]).toEqual([44100, 2]);
    expect(wav.subarray(44)).toEqual(pcm);
  });

  test("should render embedding previews with the first five values", async () => {
    const tracer = new Tracer(tempCacheDir);

    const model = "fake-model";
    const history: UniMessage[] = [
      {
        role: "assistant",
        content_items: [
          {
            type: "embedding.done",
            embedding: [0.1, 0.2, 0.3, 0.4, 0.5, 0.6],
          },
        ],
      },
    ];
    const fileId = "test/embedding_preview";

    tracer.saveHistory(model, history, fileId, {});

    const txtPath = path.join(tempCacheDir, fileId + ".txt");
    const txtContent = fs.readFileSync(txtPath, "utf-8");
    expect(txtContent).toContain("Embedding: [0.1, 0.2, 0.3, 0.4, 0.5]");
    expect(txtContent).not.toContain("0.6");

    const app = tracer.createWebApp();
    const supertest = await import("supertest");
    const response = await supertest
      .default(app)
      .get("/test/embedding_preview.json");
    expect(response.status).toBe(200);
    expect(response.text).toContain("Embedding: [0.1, 0.2, 0.3, 0.4, 0.5]");
    expect(response.text).not.toContain("0.6");
  });

  test("shows the usage of a trace saved by 0.5 with each count read as text tokens", async () => {
    const tracer = new Tracer(tempCacheDir);
    fs.mkdirSync(path.join(tempCacheDir, "v05"));
    fs.writeFileSync(
      path.join(tempCacheDir, "v05", "conversation.json"),
      JSON.stringify({
        history: [
          {
            role: "user",
            content_items: [{ type: "text.done", text: "Hello" }],
          },
          {
            role: "assistant",
            content_items: [{ type: "text.done", text: "Hi there." }],
            usage_metadata: {
              cached_tokens: 100,
              prompt_tokens: 12,
              thoughts_tokens: null,
              response_tokens: 8,
            },
            finish_reason: "stop",
          },
        ],
        config: { model: "fake-model" },
        timestamp: "2026-11-01T00:00:00Z",
      }),
    );

    const supertest = await import("supertest");
    const response = await supertest
      .default(tracer.createWebApp())
      .get("/v05/conversation.json");

    expect(response.status).toBe(200);
    expect(response.text).toContain("<span>Cached <b>100</b></span>");
    expect(response.text).toContain("<span>Prompt <b>12</b></span>");
    expect(response.text).toContain("<span>Response <b>8</b></span>");
    expect(response.text).not.toContain("Thoughts <b>");
    expect(response.text).toContain("<span>Total <b>120</b></span>");
  });

  test("reads each numeric usage count of a saved message as text tokens and leaves the rest", () => {
    const counts = { ...textCounts(30), image: 1120 };
    expect(
      normalizeLegacyHistoryUsage([
        { role: "user", content_items: [] },
        {
          role: "assistant",
          content_items: [],
          usage_metadata: {
            cached_tokens: null,
            prompt_tokens: 12,
            thoughts_tokens: counts,
            response_tokens: 8,
          } as unknown as UsageMetadata,
        },
      ]),
    ).toEqual([
      { role: "user", content_items: [] },
      {
        role: "assistant",
        content_items: [],
        usage_metadata: {
          cached_tokens: null,
          prompt_tokens: textCounts(12),
          thoughts_tokens: counts,
          response_tokens: textCounts(8),
        },
      },
    ]);
  });

  test("should show trace files saved before 0.5.0 with the current item types", async () => {
    const warn = jest
      .spyOn(process, "emitWarning")
      .mockImplementation(() => undefined);
    const tracer = new Tracer(tempCacheDir);
    fs.mkdirSync(path.join(tempCacheDir, "legacy"));
    fs.writeFileSync(
      path.join(tempCacheDir, "legacy", "conversation.json"),
      JSON.stringify({
        history: [
          {
            role: "user",
            content_items: [{ type: "text", text: "Weather in Paris?" }],
          },
          {
            role: "assistant",
            content_items: [
              { type: "thinking", thinking: "Look it up." },
              {
                type: "partial_tool_call",
                name: "get_weather",
                arguments: '{"city": "Paris"}',
                tool_call_id: "call_1",
              },
              {
                type: "tool_call",
                name: "get_weather",
                arguments: { city: "Paris" },
                tool_call_id: "call_1",
              },
            ],
          },
          {
            role: "user",
            content_items: [
              { type: "tool_result", text: "22 C", tool_call_id: "call_1" },
            ],
          },
        ],
        config: { model: "fake-model" },
        timestamp: "2026-01-01T00:00:00",
      }),
    );

    const app = tracer.createWebApp();
    const supertest = await import("supertest");
    const response = await supertest
      .default(app)
      .get("/legacy/conversation.json");

    expect(response.status).toBe(200);
    for (const type of [
      "text.done",
      "thinking.done",
      "tool_call.done",
      "tool_result.done",
    ]) {
      expect(response.text).toContain(`class="item-type">${type}</div>`);
    }
    expect(response.text).toContain("Weather in Paris?");
    expect(response.text).toContain("Look it up.");
    // the 0.4 trace recorded the arguments as an object, which reads back as its JSON text
    expect(response.text).toContain(
      "get_weather({&quot;city&quot;:&quot;Paris&quot;})",
    );
    expect(response.text).toContain("22 C");
    expect(response.text).toContain("<span>2 items</span>");
    expect(response.text).not.toContain("partial_tool_call");
    warn.mockRestore();
  });

  test("should save a traced response before its stop event is yielded", async () => {
    const previousCacheDir = process.env.MMSP_CACHE_DIR;
    process.env.MMSP_CACHE_DIR = tempCacheDir;
    const client = new ScriptedClient([
      delta({ type: "text.delta", text: "Hello ", fidelity: { item_id: "0" } }),
      delta({ type: "text.delta", text: "there!", fidelity: { item_id: "0" } }),
      STOP,
    ]);

    let saved: { history: UniMessage[] } | null = null;
    let transcript = "";
    try {
      for await (const event of client.streamingResponseStateful({
        message: {
          role: "user",
          content_items: [{ type: "text.done", text: "Say hello" }],
        },
        config: { trace_id: "integration/conversation" },
      })) {
        if (event.event_type === "stop") {
          const fileBase = path.join(
            tempCacheDir,
            "integration",
            "conversation",
          );
          saved = JSON.parse(fs.readFileSync(fileBase + ".json", "utf-8"));
          transcript = fs.readFileSync(fileBase + ".txt", "utf-8");
          break;
        }
      }
    } finally {
      if (previousCacheDir === undefined) {
        delete process.env.MMSP_CACHE_DIR;
      } else {
        process.env.MMSP_CACHE_DIR = previousCacheDir;
      }
    }

    expect(saved?.history.map((message) => message.content_items)).toEqual([
      [{ type: "text.done", text: "Say hello" }],
      [{ type: "text.done", text: "Hello there!" }],
    ]);
    expect(transcript).toContain("Text: Hello there!");
    expect(transcript).toContain("Finish Reason: stop");
  });

  test("should save a traced response's fidelity without its item_id", async () => {
    const previousCacheDir = process.env.MMSP_CACHE_DIR;
    process.env.MMSP_CACHE_DIR = tempCacheDir;
    const client = new ScriptedClient([
      delta({
        type: "text.delta",
        text: "Hello",
        fidelity: { item_id: "0", signature: "s" },
      }),
      STOP,
    ]);

    try {
      for await (const event of client.streamingResponse({
        messages: [
          {
            role: "user",
            content_items: [{ type: "text.done", text: "Say hello" }],
          },
        ],
        config: { trace_id: "integration/fidelity" },
      })) {
        void event;
      }
    } finally {
      if (previousCacheDir === undefined) {
        delete process.env.MMSP_CACHE_DIR;
      } else {
        process.env.MMSP_CACHE_DIR = previousCacheDir;
      }
    }

    const saved = JSON.parse(
      fs.readFileSync(
        path.join(tempCacheDir, "integration", "fidelity.json"),
        "utf-8",
      ),
    );
    expect(saved.history[1].content_items).toEqual([
      { type: "text.done", text: "Hello", fidelity: { signature: "s" } },
    ]);
  });

  test("should sort directory listing by name", async () => {
    const tracer = new Tracer(tempCacheDir);
    const model = "fake-model";
    const history: UniMessage[] = [
      { role: "user", content_items: [{ type: "text.done", text: "Test" }] },
    ];
    const config = {};

    tracer.saveHistory(model, history, "zebra/conv", config);
    tracer.saveHistory(model, history, "apple/conv", config);
    tracer.saveHistory(model, history, "mango/conv", config);

    const app = tracer.createWebApp();
    const supertest = await import("supertest");
    const response = await supertest.default(app).get("/?sort=name");

    expect(response.status).toBe(200);
    const html = response.text;

    const posApple = html.indexOf("apple");
    const posMango = html.indexOf("mango");
    const posZebra = html.indexOf("zebra");
    expect(posApple).toBeGreaterThan(-1);
    expect(posMango).toBeGreaterThan(-1);
    expect(posZebra).toBeGreaterThan(-1);
    expect(posApple).toBeLessThan(posMango);
    expect(posMango).toBeLessThan(posZebra);

    expect(html).toContain("sort=name");
    expect(html).toContain("sort=mtime");
  });

  test("should filter .DS_Store from directory listings", async () => {
    const tracer = new Tracer(tempCacheDir);
    const model = "fake-model";
    const history: UniMessage[] = [
      { role: "user", content_items: [{ type: "text.done", text: "Test" }] },
    ];
    const config = {};

    tracer.saveHistory(model, history, "agent/conv", config);
    fs.writeFileSync(path.join(tempCacheDir, ".DS_Store"), "metadata");
    fs.writeFileSync(path.join(tempCacheDir, "agent", ".DS_Store"), "metadata");

    const app = tracer.createWebApp();
    const supertest = await import("supertest");

    const rootResponse = await supertest.default(app).get("/");
    expect(rootResponse.status).toBe(200);
    expect(rootResponse.text).not.toContain(".DS_Store");

    const nestedResponse = await supertest.default(app).get("/agent");
    expect(nestedResponse.status).toBe(200);
    expect(nestedResponse.text).not.toContain(".DS_Store");
  });

  test("should sort directory listing by mtime", async () => {
    const tracer = new Tracer(tempCacheDir);
    const model = "fake-model";
    const history: UniMessage[] = [
      { role: "user", content_items: [{ type: "text.done", text: "Test" }] },
    ];
    const config = {};

    tracer.saveHistory(model, history, "alpha/conv", config);
    tracer.saveHistory(model, history, "beta/conv", config);
    tracer.saveHistory(model, history, "gamma/conv", config);

    // Explicitly set directory mtimes for deterministic ordering
    const alphaDir = path.join(tempCacheDir, "alpha");
    const betaDir = path.join(tempCacheDir, "beta");
    const gammaDir = path.join(tempCacheDir, "gamma");
    fs.utimesSync(alphaDir, new Date(1000000), new Date(1000000));
    fs.utimesSync(betaDir, new Date(2000000), new Date(2000000));
    fs.utimesSync(gammaDir, new Date(3000000), new Date(3000000));

    const app = tracer.createWebApp();
    const supertest = await import("supertest");
    const response = await supertest.default(app).get("/?sort=mtime");

    expect(response.status).toBe(200);
    const html = response.text;

    const posGamma = html.indexOf("gamma");
    const posAlpha = html.indexOf("alpha");
    expect(posGamma).toBeGreaterThan(-1);
    expect(posAlpha).toBeGreaterThan(-1);
    // Most recently modified (gamma, mtime=3000000ms) should appear before oldest (alpha, mtime=1000000ms)
    expect(posGamma).toBeLessThan(posAlpha);

    expect(html).toContain("sort=name");
    expect(html).toContain("sort=mtime");
  });

  test("should default to name sort when no sort param provided", async () => {
    const tracer = new Tracer(tempCacheDir);
    const model = "fake-model";
    const history: UniMessage[] = [
      { role: "user", content_items: [{ type: "text.done", text: "Test" }] },
    ];
    const config = {};

    tracer.saveHistory(model, history, "zebra/conv", config);
    tracer.saveHistory(model, history, "apple/conv", config);

    const app = tracer.createWebApp();
    const supertest = await import("supertest");
    const response = await supertest.default(app).get("/");

    expect(response.status).toBe(200);
    const html = response.text;

    const posApple = html.indexOf("apple");
    const posZebra = html.indexOf("zebra");
    expect(posApple).toBeLessThan(posZebra);
  });
});
