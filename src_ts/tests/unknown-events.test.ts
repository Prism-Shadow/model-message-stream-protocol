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

import { expect, describe, test, afterEach } from "@jest/globals";
import { readFileSync } from "fs";
import { resolve } from "path";
import {
  AutoLLMClient,
  EventContentItem,
  FinishReason,
  IncompleteStreamError,
  ProviderStreamError,
  TextDeltaItem,
  UniConfig,
  UniEvent,
  UniMessage,
  UnknownEventError,
  UsageMetadata,
} from "../src";
import { ModalityCounts, textCounts } from "../src/types";
import { assertStreamGrammar } from "./streamGrammar";

type StreamClient = {
  streamingResponse(options: {
    messages: UniMessage[];
    config: UniConfig;
  }): AsyncIterable<UniEvent>;
};

interface StreamCase {
  expectedClient: string;
  model: string;
  clientType: string;
}

// Every client that parses the OpenAI Responses SSE shape.
const RESPONSES_STREAM_CASES: StreamCase[] = [
  {
    expectedClient: "OpenAIOfficialClient",
    model: "gpt-5.6",
    clientType: "openai-official",
  },
  {
    expectedClient: "OpenaiResponsesClient",
    model: "gpt-5.6",
    clientType: "openai-responses",
  },
  {
    expectedClient: "DeepSeekOfficialClient",
    model: "deepseek-v4",
    clientType: "deepseek-official",
  },
  {
    expectedClient: "MiniMaxOfficialClient",
    model: "minimax-m3",
    clientType: "minimax-official",
  },
];

// Every client that parses the OpenAI Chat Completions chunk shape.
const CHAT_STREAM_CASES: StreamCase[] = [
  {
    expectedClient: "OpenaiChatClient",
    model: "gpt-5.6",
    clientType: "openai-chat",
  },
  {
    expectedClient: "ZAIOfficialClient",
    model: "glm-5.3",
    clientType: "zai-official",
  },
  {
    expectedClient: "MoonshotOfficialClient",
    model: "kimi-k3",
    clientType: "moonshot-official",
  },
];

// Every client that parses the Anthropic Messages event shape.
const MESSAGES_STREAM_CASES: StreamCase[] = [
  {
    expectedClient: "AnthropicOfficialClient",
    model: "claude-sonnet-5",
    clientType: "anthropic-official",
  },
  {
    expectedClient: "AntMessagesClient",
    model: "claude-sonnet-5",
    clientType: "ant-messages",
  },
];

// Every client that parses the Gemini Interactions event shape.
const GEMINI_STREAM_CASES: StreamCase[] = [
  {
    expectedClient: "GoogleOfficialClient",
    model: "gemini-3.8-flash",
    clientType: "google-official",
  },
];

// Every client that parses the Gemini generateContent chunk shape.
const GENERATE_CONTENT_STREAM_CASES: StreamCase[] = [
  {
    expectedClient: "GoogleGenaiClient",
    model: "gemini-3.8-flash",
    clientType: "google-genai",
  },
];

const messages: UniMessage[] = [
  {
    role: "user",
    content_items: [{ type: "text.done", text: "Create a memo." }],
  },
];

// what a client makes of a wire event that carries nothing universal
const EMPTY_EVENT: UniEvent = {
  role: "assistant",
  event_type: "delta",
  content_items: [],
  usage_metadata: null,
  finish_reason: null,
};

function streamFromEvents(events: unknown[]): AsyncIterable<unknown> {
  return {
    async *[Symbol.asyncIterator]() {
      for (const event of events) {
        yield event;
      }
    },
  };
}

function installFakeStream(client: StreamClient, fakeClient: unknown): void {
  const routedClient = (client as unknown as { _client: { _client: unknown } })
    ._client;
  routedClient._client = fakeClient;
}

function installFakeResponsesStream(
  client: StreamClient,
  events: unknown[],
): void {
  installFakeStream(client, {
    responses: { create: async () => streamFromEvents(events) },
  });
}

function installFakeChatStream(client: StreamClient, events: unknown[]): void {
  installFakeStream(client, {
    baseURL: "https://api.test.invalid/v1",
    chat: {
      completions: { create: async () => streamFromEvents(events) },
    },
  });
}

function installFakeMessagesStream(
  client: StreamClient,
  events: unknown[],
): void {
  installFakeStream(client, {
    baseURL: "https://api.test.invalid",
    beta: { messages: { create: async () => streamFromEvents(events) } },
  });
}

function installFakeGeminiStream(
  client: StreamClient,
  events: unknown[],
): void {
  installFakeStream(client, {
    interactions: { create: async () => streamFromEvents(events) },
  });
}

function installFakeGenerateContentStream(
  client: StreamClient,
  events: unknown[],
): void {
  installFakeStream(client, {
    models: { generateContentStream: async () => streamFromEvents(events) },
  });
}

function routedClientName(client: StreamClient): string {
  return (client as unknown as { _client: object })._client.constructor.name;
}

function createAutoClient(testCase: StreamCase): AutoLLMClient {
  return new AutoLLMClient({
    model: testCase.model,
    apiKey: "test-key",
    clientType: testCase.clientType,
  });
}

// Heartbeats come from gateways in front of the provider (one-api-style proxies), never
// from the official APIs, so the event shapes below are synthesized from the report in
// https://github.com/Prism-Shadow/penguin-harness/issues/286.
function responsesKeepaliveEvent(sequenceNumber: number): unknown {
  return { type: "keepalive", sequence_number: sequenceNumber };
}

function responsesTextDeltaEvent(text: string): unknown {
  return { type: "response.output_text.delta", delta: text };
}

function responsesCompletedEvent(): unknown {
  return {
    type: "response.completed",
    response: {
      status: "completed",
      usage: {
        input_tokens: 2,
        output_tokens: 3,
        input_tokens_details: { cached_tokens: 0 },
        output_tokens_details: { reasoning_tokens: 1 },
      },
    },
  };
}

// the usage every Responses client reads from responsesCompletedEvent
const COMPLETED_USAGE: UsageMetadata = {
  cached_tokens: textCounts(0),
  prompt_tokens: textCounts(2),
  thoughts_tokens: textCounts(1),
  response_tokens: textCounts(2),
};

function chatKeepaliveChunk(sequenceNumber: number): unknown {
  // A heartbeat is not a Chat Completions chunk, so the fields the client reads are
  // simply absent: choices arrives as undefined rather than an empty list.
  return { type: "keepalive", sequence_number: sequenceNumber };
}

function chatTextChunk(text: string): unknown {
  return {
    choices: [{ delta: { content: text }, finish_reason: null }],
  };
}

function chatStopChunk(): unknown {
  return {
    choices: [{ delta: {}, finish_reason: "stop" }],
    usage: {
      prompt_tokens: 2,
      completion_tokens: 3,
      completion_tokens_details: { reasoning_tokens: 1 },
      prompt_cache_hit_tokens: 0,
      prompt_cache_miss_tokens: 2,
    },
  };
}

function messagesPingEvent(): unknown {
  return { type: "ping" };
}

function messagesStartEvent(): unknown {
  return {
    type: "message_start",
    message: {
      usage: {
        input_tokens: 2,
        cache_creation_input_tokens: 0,
        cache_read_input_tokens: 0,
      },
    },
  };
}

function messagesTextDeltaEvent(text: string): unknown {
  return {
    type: "content_block_delta",
    index: 0,
    delta: { type: "text_delta", text: text },
  };
}

function messagesStopEvent(): unknown {
  return {
    type: "message_delta",
    delta: { stop_reason: "end_turn" },
    usage: {
      input_tokens: 2,
      cache_creation_input_tokens: 0,
      cache_read_input_tokens: 0,
      output_tokens: 3,
    },
  };
}

function geminiKeepaliveEvent(): unknown {
  // The SDK passes a frame through as parsed, so a heartbeat reaches the client without the
  // event_type every Interactions event carries.
  return { type: "keepalive", sequence_number: 1 };
}

function geminiStatusUpdateEvent(): unknown {
  return {
    event_type: "interaction.status_update",
    interaction_id: "",
    status: "in_progress",
  };
}

function geminiUnknownDeltaEvent(): unknown {
  // a delta of a type the client does not know, e.g. a modality added after this client
  return { event_type: "step.delta", index: 0, delta: { type: "hologram" } };
}

function geminiTextDeltaEvent(text: string): unknown {
  return {
    event_type: "step.delta",
    index: 0,
    delta: { type: "text", text: text },
  };
}

function geminiDeltaEvent(index: number, delta: object): unknown {
  return { event_type: "step.delta", index, delta };
}

function geminiErrorEvent(): unknown {
  // the error event the streaming reference documents, which the SDK hands over as parsed
  return {
    event_type: "error",
    error: {
      message: "Deadline expired before operation could complete.",
      code: "gateway_timeout",
    },
  };
}

function geminiCompletedEvent(status = "completed"): unknown {
  return {
    event_type: "interaction.completed",
    interaction: {
      status,
      usage: {
        total_input_tokens: 2,
        total_cached_tokens: 0,
        total_thought_tokens: 1,
        total_output_tokens: 3,
      },
    },
  };
}

function generateContentKeepaliveChunk(): unknown {
  // The SDK maps only the fields it knows onto the response, so a heartbeat reaches the
  // client as a chunk carrying neither candidates nor usage.
  return {};
}

function generateContentUnknownPartChunk(): unknown {
  // a part the client recognizes by none of its fields, e.g. a modality added after this
  // client: the SDK leaves what it does not know undefined rather than null
  return {
    candidates: [{ content: { parts: [{}] }, finishReason: null }],
  };
}

function generateContentTextChunk(text: string): unknown {
  return {
    candidates: [{ content: { parts: [{ text: text }] }, finishReason: null }],
  };
}

function generateContentStopChunk(): unknown {
  return {
    // FinishReason is a string enum, so the raw value keys the client's mapping
    candidates: [{ content: { parts: [] }, finishReason: "STOP" }],
    usageMetadata: {
      promptTokenCount: 2,
      cachedContentTokenCount: 0,
      thoughtsTokenCount: 1,
      candidatesTokenCount: 3,
    },
  };
}

// Events belonging to no protocol the clients parse. A gateway injects the first two on
// long generations — the ping shape a relay sent into a Responses stream, carrying its own
// cost field, and a bare heartbeat — while the last two carry something a client would
// otherwise drop.
function foreignPingEvent(): unknown {
  return { type: "ping", cost: "@" };
}

function foreignHeartbeatEvent(): unknown {
  return { type: "heartbeat" };
}

function foreignErrorEvent(): unknown {
  return { type: "gateway_error", message: "upstream 502" };
}

function foreignPayloadEvent(): unknown {
  return { type: "relay_frame", data: { text: "dropped" } };
}

// One shape per reason an event can be unrecognized: inside the protocol's own namespace,
// an error the gateway reports, and a frame carrying a payload.
const unknownResponsesEvents: [string, () => unknown][] = [
  ["in-protocol", () => ({ type: "response.mystery_event" })],
  ["error", foreignErrorEvent],
  ["payload", foreignPayloadEvent],
];

const unknownMessagesEvents: [string, () => unknown][] = [
  ["in-protocol", () => ({ type: "message_mystery" })],
  ["error", foreignErrorEvent],
  ["payload", foreignPayloadEvent],
];

async function collectEvents(
  stream: AsyncIterable<UniEvent>,
): Promise<UniEvent[]> {
  const events: UniEvent[] = [];
  for await (const event of stream) {
    events.push(event);
  }
  return events;
}

function collectedTexts(events: UniEvent[]): string[] {
  return events
    .flatMap((event): EventContentItem[] => event.content_items)
    .filter((item): item is TextDeltaItem => item.type === "text.delta")
    .map((item) => item.text);
}

afterEach(() => {
  delete process.env.MMSP_DEBUG;
});

describe.each(RESPONSES_STREAM_CASES)(
  "Stream event handling for $clientType",
  (testCase) => {
    test("skips gateway keepalive heartbeats between stream events", async () => {
      const client = createAutoClient(testCase);
      expect(routedClientName(client)).toBe(testCase.expectedClient);
      installFakeResponsesStream(client, [
        responsesKeepaliveEvent(1),
        responsesTextDeltaEvent("Here is"),
        responsesKeepaliveEvent(2),
        responsesTextDeltaEvent(" the memo."),
        responsesCompletedEvent(),
        responsesKeepaliveEvent(3),
      ]);

      const events = await collectEvents(
        client.streamingResponse({ messages, config: {} }),
      );
      assertStreamGrammar(events);
      expect(collectedTexts(events)).toEqual(["Here is", " the memo."]);
      expect(events[events.length - 1].finish_reason).toBe("stop");
    });

    test.each(unknownResponsesEvents)(
      "skips an unknown event that is %s",
      async (_label, unknownEvent) => {
        const client = createAutoClient(testCase);
        expect(client.transformModelOutputToUniEvent(unknownEvent())).toEqual(
          EMPTY_EVENT,
        );
        installFakeResponsesStream(client, [
          unknownEvent(),
          responsesTextDeltaEvent("Here is"),
          responsesCompletedEvent(),
        ]);

        const events = await collectEvents(
          client.streamingResponse({ messages, config: {} }),
        );
        assertStreamGrammar(events);
        expect(collectedTexts(events)).toEqual(["Here is"]);
        expect(events[events.length - 1].finish_reason).toBe("stop");
      },
    );

    test("skips foreign gateway events", async () => {
      const client = createAutoClient(testCase);
      installFakeResponsesStream(client, [
        foreignPingEvent(),
        responsesTextDeltaEvent("Here is"),
        foreignHeartbeatEvent(),
        responsesTextDeltaEvent(" the memo."),
        responsesCompletedEvent(),
      ]);

      const events = await collectEvents(
        client.streamingResponse({ messages, config: {} }),
      );
      assertStreamGrammar(events);
      expect(collectedTexts(events)).toEqual(["Here is", " the memo."]);
      expect(events[events.length - 1].finish_reason).toBe("stop");
    });

    test.each(unknownResponsesEvents)(
      "rejects an unknown event that is %s with MMSP_DEBUG set",
      async (_label, unknownEvent) => {
        process.env.MMSP_DEBUG = "1";
        const client = createAutoClient(testCase);
        installFakeResponsesStream(client, [
          unknownEvent(),
          responsesCompletedEvent(),
        ]);

        const rejection = collectEvents(
          client.streamingResponse({ messages, config: {} }),
        );
        await expect(rejection).rejects.toBeInstanceOf(UnknownEventError);
        await expect(rejection).rejects.toBeInstanceOf(Error);
        await expect(rejection).rejects.toThrow("does not recognize the event");
        await expect(rejection).rejects.toHaveProperty(
          "client",
          testCase.expectedClient,
        );
      },
    );

    test.each<
      [string, string[], FinishReason | null, UsageMetadata | null]
    >([
      ["usage", ["usage_metadata"], "stop", null],
      ["status", ["finish_reason"], null, COMPLETED_USAGE],
    ])(
      "raises IncompleteStreamError for a completed event without %s",
      async (dropped, missing, finishReason, usageMetadata) => {
        const client = createAutoClient(testCase);
        const completed = responsesCompletedEvent() as {
          response: Record<string, unknown>;
        };
        completed.response[dropped] = null;
        installFakeResponsesStream(client, [
          responsesTextDeltaEvent("Here is"),
          completed,
        ]);

        const error = await collectEvents(
          client.streamingResponse({ messages, config: {} }),
        ).catch((caught) => caught);

        expect(error).toBeInstanceOf(IncompleteStreamError);
        expect(error).toMatchObject({ missing, finishReason, usageMetadata });
      },
    );

    test("finishes a completed event of an unmapped status as unknown", async () => {
      const client = createAutoClient(testCase);
      const completed = responsesCompletedEvent() as {
        response: { status: string };
      };
      completed.response.status = "cancelled";
      installFakeResponsesStream(client, [
        responsesTextDeltaEvent("Here is"),
        completed,
      ]);

      const events = await collectEvents(
        client.streamingResponse({ messages, config: {} }),
      );
      expect(events[events.length - 1].finish_reason).toBe("unknown");
    });
  },
);

describe.each(CHAT_STREAM_CASES)(
  "Stream event handling for $clientType",
  (testCase) => {
    test("skips gateway keepalive heartbeats between stream chunks", async () => {
      const client = createAutoClient(testCase);
      expect(routedClientName(client)).toBe(testCase.expectedClient);
      installFakeChatStream(client, [
        chatKeepaliveChunk(1),
        chatTextChunk("Here is"),
        chatKeepaliveChunk(2),
        chatTextChunk(" the memo."),
        chatStopChunk(),
        chatKeepaliveChunk(3),
      ]);

      const events = await collectEvents(
        client.streamingResponse({ messages, config: {} }),
      );
      assertStreamGrammar(events);
      expect(collectedTexts(events)).toEqual(["Here is", " the memo."]);
      expect(events[events.length - 1].finish_reason).toBe("stop");
    });
  },
);

describe.each(MESSAGES_STREAM_CASES)(
  "Stream event handling for $clientType",
  (testCase) => {
    test("skips gateway ping heartbeats between stream events", async () => {
      const client = createAutoClient(testCase);
      expect(routedClientName(client)).toBe(testCase.expectedClient);
      installFakeMessagesStream(client, [
        messagesPingEvent(),
        messagesStartEvent(),
        messagesTextDeltaEvent("Here is"),
        messagesPingEvent(),
        messagesTextDeltaEvent(" the memo."),
        messagesStopEvent(),
        messagesPingEvent(),
      ]);

      const events = await collectEvents(
        client.streamingResponse({ messages, config: {} }),
      );
      assertStreamGrammar(events);
      expect(collectedTexts(events)).toEqual(["Here is", " the memo."]);
      expect(events[events.length - 1].finish_reason).toBe("stop");
    });

    test.each(unknownMessagesEvents)(
      "skips an unknown event that is %s",
      async (_label, unknownEvent) => {
        const client = createAutoClient(testCase);
        expect(client.transformModelOutputToUniEvent(unknownEvent())).toEqual(
          EMPTY_EVENT,
        );
        installFakeMessagesStream(client, [
          unknownEvent(),
          messagesStartEvent(),
          messagesTextDeltaEvent("Here is"),
          messagesStopEvent(),
        ]);

        const events = await collectEvents(
          client.streamingResponse({ messages, config: {} }),
        );
        assertStreamGrammar(events);
        expect(collectedTexts(events)).toEqual(["Here is"]);
        expect(events[events.length - 1].finish_reason).toBe("stop");
      },
    );

    test("skips foreign gateway events", async () => {
      const client = createAutoClient(testCase);
      installFakeMessagesStream(client, [
        messagesStartEvent(),
        // the Responses-protocol spelling, injected into a Messages stream
        responsesKeepaliveEvent(1),
        messagesTextDeltaEvent("Here is"),
        foreignHeartbeatEvent(),
        messagesTextDeltaEvent(" the memo."),
        messagesStopEvent(),
      ]);

      const events = await collectEvents(
        client.streamingResponse({ messages, config: {} }),
      );
      assertStreamGrammar(events);
      expect(collectedTexts(events)).toEqual(["Here is", " the memo."]);
      expect(events[events.length - 1].finish_reason).toBe("stop");
    });

    test.each(unknownMessagesEvents)(
      "rejects an unknown event that is %s with MMSP_DEBUG set",
      async (_label, unknownEvent) => {
        process.env.MMSP_DEBUG = "1";
        const client = createAutoClient(testCase);
        installFakeMessagesStream(client, [
          unknownEvent(),
          messagesStartEvent(),
          messagesStopEvent(),
        ]);

        const rejection = collectEvents(
          client.streamingResponse({ messages, config: {} }),
        );
        await expect(rejection).rejects.toBeInstanceOf(UnknownEventError);
        await expect(rejection).rejects.toBeInstanceOf(Error);
        await expect(rejection).rejects.toThrow("does not recognize the event");
        await expect(rejection).rejects.toHaveProperty(
          "client",
          testCase.expectedClient,
        );
      },
    );
  },
);

describe.each(GEMINI_STREAM_CASES)(
  "Stream event handling for $clientType",
  (testCase) => {
    test("skips an unknown delta", async () => {
      const client = createAutoClient(testCase);
      expect(
        client.transformModelOutputToUniEvent(geminiUnknownDeltaEvent()),
      ).toEqual(EMPTY_EVENT);
      installFakeGeminiStream(client, [
        geminiUnknownDeltaEvent(),
        geminiTextDeltaEvent("Here is"),
        geminiCompletedEvent(),
      ]);

      const events = await collectEvents(
        client.streamingResponse({ messages, config: {} }),
      );
      assertStreamGrammar(events);
      expect(collectedTexts(events)).toEqual(["Here is"]);
      expect(events[events.length - 1].finish_reason).toBe("stop");
    });

    test("rejects an unknown delta with MMSP_DEBUG set", async () => {
      process.env.MMSP_DEBUG = "1";
      const client = createAutoClient(testCase);
      installFakeGeminiStream(client, [
        geminiUnknownDeltaEvent(),
        geminiCompletedEvent(),
      ]);

      const rejection = collectEvents(
        client.streamingResponse({ messages, config: {} }),
      );
      await expect(rejection).rejects.toBeInstanceOf(UnknownEventError);
      await expect(rejection).rejects.toBeInstanceOf(Error);
      await expect(rejection).rejects.toThrow("does not recognize the event");
      await expect(rejection).rejects.toHaveProperty(
        "client",
        testCase.expectedClient,
      );
    });

    test("skips gateway keepalive heartbeats between stream events", async () => {
      const client = createAutoClient(testCase);
      expect(routedClientName(client)).toBe(testCase.expectedClient);
      installFakeGeminiStream(client, [
        geminiKeepaliveEvent(),
        geminiTextDeltaEvent("Here is"),
        geminiKeepaliveEvent(),
        geminiTextDeltaEvent(" the memo."),
        geminiCompletedEvent(),
        geminiKeepaliveEvent(),
      ]);

      const events = await collectEvents(
        client.streamingResponse({ messages, config: {} }),
      );
      assertStreamGrammar(events);
      expect(collectedTexts(events)).toEqual(["Here is", " the memo."]);
      // a heartbeat must not surface as an event of its own: two text deltas, their done
      // item, the stop
      expect(events).toHaveLength(4);
      expect(events[events.length - 1].finish_reason).toBe("stop");
    });

    test("raises a provider error event with its code and message", async () => {
      const client = createAutoClient(testCase);
      installFakeGeminiStream(client, [
        geminiTextDeltaEvent("Here is"),
        geminiErrorEvent(),
        geminiCompletedEvent("failed"),
      ]);

      const rejection = collectEvents(
        client.streamingResponse({ messages, config: {} }),
      );
      await expect(rejection).rejects.toBeInstanceOf(ProviderStreamError);
      await expect(rejection).rejects.toBeInstanceOf(Error);
      await expect(rejection).rejects.toThrow(
        "Gemini stream error gateway_timeout: Deadline expired before operation could complete.",
      );
      await expect(rejection).rejects.toHaveProperty("code", "gateway_timeout");
    });

    test("streams every image of a step as an item of its own and audio chunks as one item", async () => {
      const data = (text: string) => Buffer.from(text).toString("base64");
      const client = createAutoClient(testCase);
      installFakeGeminiStream(client, [
        // an image model's thought summary showing two drafts in a row, closed by its signature
        geminiDeltaEvent(0, {
          type: "thought_summary",
          content: {
            type: "image",
            data: data("draft 1"),
            mime_type: "image/png",
          },
        }),
        geminiDeltaEvent(0, {
          type: "thought_summary",
          content: {
            type: "image",
            data: data("draft 2"),
            mime_type: "image/png",
          },
        }),
        geminiDeltaEvent(0, { type: "thought_signature", signature: "sig-1" }),
        { event_type: "step.stop", index: 0 },
        // two images in a row in the model's output
        geminiDeltaEvent(1, {
          type: "image",
          data: data("image 1"),
          mime_type: "image/png",
        }),
        geminiDeltaEvent(1, {
          type: "image",
          data: data("image 2"),
          mime_type: "image/png",
        }),
        { event_type: "step.stop", index: 1 },
        // speech a TTS model streams in chunks
        geminiDeltaEvent(2, {
          type: "audio",
          data: data("pcm 1"),
          mime_type: "audio/l16",
          sample_rate: 24000,
          channels: 1,
        }),
        geminiDeltaEvent(2, {
          type: "audio",
          data: data("pcm 2"),
          mime_type: "audio/l16",
          sample_rate: 24000,
          channels: 1,
        }),
        { event_type: "step.stop", index: 2 },
        geminiCompletedEvent(),
      ]);

      const events = await collectEvents(
        client.streamingResponse({ messages, config: {} }),
      );
      assertStreamGrammar(events);
      const doneItems = events
        .flatMap((event): EventContentItem[] => event.content_items)
        .filter((item) => item.type.endsWith(".done"));
      expect(doneItems).toEqual([
        {
          type: "inline_thinking.done",
          data: Buffer.from("draft 1"),
          mime_type: "image/png",
        },
        {
          type: "inline_thinking.done",
          data: Buffer.from("draft 2"),
          mime_type: "image/png",
          fidelity: { signature: "sig-1" },
        },
        {
          type: "inline_data.done",
          data: Buffer.from("image 1"),
          mime_type: "image/png",
        },
        {
          type: "inline_data.done",
          data: Buffer.from("image 2"),
          mime_type: "image/png",
        },
        {
          type: "inline_data.done",
          data: Buffer.from("pcm 1pcm 2"),
          mime_type: "audio/l16; rate=24000; channels=1",
        },
      ]);
    });

    test("streams every video as an item of its own and a video URI as text", async () => {
      const uri =
        "https://generativelanguage.googleapis.com/v1beta/files/abc123:download?alt=media";
      // Gemini Omni's whole MP4 in one delta
      const video = (text: string, mimeType?: string) => ({
        type: "video",
        data: Buffer.from(text).toString("base64"),
        ...(mimeType ? { mime_type: mimeType } : {}),
      });
      const client = createAutoClient(testCase);
      installFakeGeminiStream(client, [
        { event_type: "step.start", index: 1, step: { type: "model_output" } },
        geminiDeltaEvent(1, video("mp4 1", "video/mp4")),
        // a second video under the same step is an item of its own; one without a MIME type is an MP4
        geminiDeltaEvent(1, video("mp4 2")),
        { event_type: "step.stop", index: 1 },
        // a video delivered by URI goes out as its URI
        geminiDeltaEvent(2, { type: "video", mime_type: "video/mp4", uri }),
        { event_type: "step.stop", index: 2 },
        geminiCompletedEvent(),
      ]);

      const events = await collectEvents(
        client.streamingResponse({ messages, config: {} }),
      );
      assertStreamGrammar(events);
      const doneItems = events
        .flatMap((event): EventContentItem[] => event.content_items)
        .filter((item) => item.type.endsWith(".done"));
      expect(doneItems).toEqual([
        {
          type: "inline_data.done",
          data: Buffer.from("mp4 1"),
          mime_type: "video/mp4",
        },
        {
          type: "inline_data.done",
          data: Buffer.from("mp4 2"),
          mime_type: "video/mp4",
        },
        { type: "text.done", text: uri },
      ]);
    });

    test("labels audio deltas without a MIME type as audio/l16", async () => {
      // the audio delta as the API streams it since 2026-11-02: no mime_type
      const audio = (text: string) => ({
        type: "audio",
        data: Buffer.from(text).toString("base64"),
        sample_rate: 24000,
        channels: 1,
      });
      const client = createAutoClient(testCase);
      installFakeGeminiStream(client, [
        { event_type: "step.start", index: 0, step: { type: "model_output" } },
        geminiDeltaEvent(0, audio("pcm 1")),
        geminiDeltaEvent(0, audio("pcm 2")),
        { event_type: "step.stop", index: 0 },
        geminiCompletedEvent(),
      ]);

      const events = await collectEvents(
        client.streamingResponse({ messages, config: {} }),
      );
      assertStreamGrammar(events);
      const mimeType = "audio/l16; rate=24000; channels=1";
      expect(events.flatMap((event) => event.content_items)).toEqual([
        {
          type: "inline_data.delta",
          data: Buffer.from("pcm 1"),
          mime_type: mimeType,
        },
        {
          type: "inline_data.delta",
          data: Buffer.from("pcm 2"),
          mime_type: mimeType,
        },
        {
          type: "inline_data.done",
          data: Buffer.from("pcm 1pcm 2"),
          mime_type: mimeType,
        },
      ]);
    });
  },
);

describe.each(GENERATE_CONTENT_STREAM_CASES)(
  "Stream event handling for $clientType",
  (testCase) => {
    test("skips an unknown part", async () => {
      const client = createAutoClient(testCase);
      expect(
        client.transformModelOutputToUniEvent(
          generateContentUnknownPartChunk(),
        ),
      ).toEqual(EMPTY_EVENT);
      installFakeGenerateContentStream(client, [
        generateContentUnknownPartChunk(),
        generateContentTextChunk("Here is"),
        generateContentStopChunk(),
      ]);

      const events = await collectEvents(
        client.streamingResponse({ messages, config: {} }),
      );
      assertStreamGrammar(events);
      expect(collectedTexts(events)).toEqual(["Here is"]);
      expect(events[events.length - 1].finish_reason).toBe("stop");
    });

    test("rejects an unknown part with MMSP_DEBUG set", async () => {
      process.env.MMSP_DEBUG = "1";
      const client = createAutoClient(testCase);
      installFakeGenerateContentStream(client, [
        generateContentUnknownPartChunk(),
        generateContentStopChunk(),
      ]);

      const rejection = collectEvents(
        client.streamingResponse({ messages, config: {} }),
      );
      await expect(rejection).rejects.toBeInstanceOf(UnknownEventError);
      await expect(rejection).rejects.toBeInstanceOf(Error);
      await expect(rejection).rejects.toThrow("does not recognize the event");
      await expect(rejection).rejects.toHaveProperty(
        "client",
        testCase.expectedClient,
      );
    });

    test("skips gateway keepalive heartbeats between stream chunks", async () => {
      const client = createAutoClient(testCase);
      expect(routedClientName(client)).toBe(testCase.expectedClient);
      installFakeGenerateContentStream(client, [
        generateContentKeepaliveChunk(),
        generateContentTextChunk("Here is"),
        generateContentKeepaliveChunk(),
        generateContentTextChunk(" the memo."),
        generateContentStopChunk(),
        generateContentKeepaliveChunk(),
      ]);

      const events = await collectEvents(
        client.streamingResponse({ messages, config: {} }),
      );
      assertStreamGrammar(events);
      expect(collectedTexts(events)).toEqual(["Here is", " the memo."]);
      // a heartbeat must not surface as an event of its own: two text deltas, their done
      // item, the stop
      expect(events).toHaveLength(4);
      expect(events[events.length - 1].finish_reason).toBe("stop");
    });
  },
);

// Every client, driven over a stream opening with an ignorable event of its own protocol.
const IGNORABLE_EVENT_CASES: Array<{
  testCase: StreamCase;
  install: (client: StreamClient, events: unknown[]) => void;
  stream: () => unknown[];
}> = [
  ...RESPONSES_STREAM_CASES.map((testCase) => ({
    testCase,
    install: installFakeResponsesStream,
    stream: () => [
      responsesKeepaliveEvent(1),
      responsesTextDeltaEvent("Here is"),
      responsesCompletedEvent(),
    ],
  })),
  ...CHAT_STREAM_CASES.map((testCase) => ({
    testCase,
    install: installFakeChatStream,
    stream: () => [
      chatKeepaliveChunk(1),
      chatTextChunk("Here is"),
      chatStopChunk(),
    ],
  })),
  ...MESSAGES_STREAM_CASES.map((testCase) => ({
    testCase,
    install: installFakeMessagesStream,
    stream: () => [
      messagesPingEvent(),
      messagesStartEvent(),
      messagesTextDeltaEvent("Here is"),
      messagesStopEvent(),
    ],
  })),
  ...GEMINI_STREAM_CASES.map((testCase) => ({
    testCase,
    install: installFakeGeminiStream,
    stream: () => [
      geminiStatusUpdateEvent(),
      geminiTextDeltaEvent("Here is"),
      geminiCompletedEvent(),
    ],
  })),
  ...GENERATE_CONTENT_STREAM_CASES.map((testCase) => ({
    testCase,
    install: installFakeGenerateContentStream,
    stream: () => [
      generateContentKeepaliveChunk(),
      generateContentTextChunk("Here is"),
      generateContentStopChunk(),
    ],
  })),
];

describe.each(IGNORABLE_EVENT_CASES)(
  "Ignorable event handling for $testCase.clientType",
  ({ testCase, install, stream }) => {
    test("turns an ignorable event into an empty event and streams only deltas and a stop", async () => {
      // with the debug guard on, an event the client did not know would throw instead of passing
      process.env.MMSP_DEBUG = "1";
      const client = createAutoClient(testCase);
      const [ignorableEvent] = stream();
      expect(client.transformModelOutputToUniEvent(ignorableEvent)).toEqual(
        EMPTY_EVENT,
      );
      install(client, stream());

      const events = await collectEvents(
        client.streamingResponse({ messages, config: {} }),
      );
      assertStreamGrammar(events);
      expect(collectedTexts(events)).toEqual(["Here is"]);
    });
  },
);

function responsesStreamReporting(usage: unknown): unknown[] {
  const completed = responsesCompletedEvent() as {
    response: { usage: unknown };
  };
  completed.response.usage = usage;
  return [responsesTextDeltaEvent("Here is"), completed];
}

function chatStreamReporting(usage: unknown): unknown[] {
  const stop = chatStopChunk() as { usage: unknown };
  stop.usage = usage;
  return [chatTextChunk("Here is"), stop];
}

function messagesStreamReporting(
  startUsage: unknown,
  stopUsage: unknown,
): unknown[] {
  const start = messagesStartEvent() as { message: { usage: unknown } };
  start.message.usage = startUsage;
  const stop = messagesStopEvent() as { usage: unknown };
  stop.usage = stopUsage;
  return [start, messagesTextDeltaEvent("Here is"), stop];
}

function geminiStreamReporting(usage: unknown): unknown[] {
  const completed = geminiCompletedEvent() as {
    interaction: { usage: unknown };
  };
  completed.interaction.usage = usage;
  return [geminiTextDeltaEvent("Here is"), completed];
}

function generateContentStreamReporting(usage: unknown): unknown[] {
  const stop = generateContentStopChunk() as { usageMetadata: unknown };
  stop.usageMetadata = usage;
  return [generateContentTextChunk("Here is"), stop];
}

const ZERO_USAGE: UsageMetadata = {
  cached_tokens: textCounts(0),
  prompt_tokens: textCounts(0),
  thoughts_tokens: textCounts(0),
  response_tokens: textCounts(0),
};

// Every client over a stream whose usage sends each count as 0, then over one leaving out
// each count the provider may leave out: a count is reported as sent, 0 included, and a
// count not sent is null.
const USAGE_CASES: Array<{
  testCase: StreamCase;
  sent: string;
  install: (client: StreamClient, events: unknown[]) => void;
  stream: () => unknown[];
  usageMetadata: UsageMetadata;
}> = [
  ...RESPONSES_STREAM_CASES.map((testCase) => ({
    testCase,
    sent: "zero",
    install: installFakeResponsesStream,
    stream: () =>
      responsesStreamReporting({
        input_tokens: 0,
        output_tokens: 0,
        input_tokens_details: { cached_tokens: 0 },
        output_tokens_details: { reasoning_tokens: 0 },
      }),
    usageMetadata: ZERO_USAGE,
  })),
  ...RESPONSES_STREAM_CASES
    // OpenAI always sends the detail blocks, and OpenAIOfficialClient reads them as sent
    .filter((testCase) => testCase.clientType !== "openai-official")
    .map((testCase) => ({
      testCase,
      sent: "absent",
      install: installFakeResponsesStream,
      stream: () =>
        responsesStreamReporting({ input_tokens: 2, output_tokens: 3 }),
      usageMetadata: {
        cached_tokens: null,
        prompt_tokens: textCounts(2),
        thoughts_tokens: null,
        response_tokens: textCounts(3),
      },
    })),
  ...CHAT_STREAM_CASES.map((testCase) => ({
    testCase,
    sent: "zero",
    install: installFakeChatStream,
    stream: () =>
      chatStreamReporting({
        prompt_tokens: 0,
        completion_tokens: 0,
        prompt_tokens_details: { cached_tokens: 0 },
        completion_tokens_details: { reasoning_tokens: 0 },
      }),
    usageMetadata: ZERO_USAGE,
  })),
  ...CHAT_STREAM_CASES.map((testCase) => ({
    testCase,
    sent: "absent",
    install: installFakeChatStream,
    stream: () =>
      chatStreamReporting({ prompt_tokens: 2, completion_tokens: 3 }),
    usageMetadata: {
      cached_tokens: null,
      prompt_tokens: textCounts(2),
      thoughts_tokens: null,
      response_tokens: textCounts(3),
    },
  })),
  ...MESSAGES_STREAM_CASES.map((testCase) => ({
    testCase,
    sent: "zero",
    install: installFakeMessagesStream,
    stream: () =>
      messagesStreamReporting(
        {
          input_tokens: 0,
          cache_creation_input_tokens: 0,
          cache_read_input_tokens: 0,
        },
        {
          input_tokens: 0,
          cache_creation_input_tokens: 0,
          cache_read_input_tokens: 0,
          output_tokens: 0,
        },
      ),
    // the Messages usage carries no thinking count
    usageMetadata: {
      cached_tokens: textCounts(0),
      prompt_tokens: textCounts(0),
      thoughts_tokens: null,
      response_tokens: textCounts(0),
    },
  })),
  ...MESSAGES_STREAM_CASES.map((testCase) => ({
    testCase,
    sent: "absent",
    install: installFakeMessagesStream,
    stream: () =>
      messagesStreamReporting(
        { input_tokens: 2 },
        { input_tokens: 2, output_tokens: 3 },
      ),
    usageMetadata: {
      cached_tokens: null,
      prompt_tokens: textCounts(2),
      thoughts_tokens: null,
      response_tokens: textCounts(3),
    },
  })),
  ...GEMINI_STREAM_CASES.map((testCase) => ({
    testCase,
    sent: "zero",
    install: installFakeGeminiStream,
    stream: () =>
      geminiStreamReporting({
        total_input_tokens: 0,
        total_cached_tokens: 0,
        total_thought_tokens: 0,
        total_output_tokens: 0,
      }),
    usageMetadata: ZERO_USAGE,
  })),
  ...GEMINI_STREAM_CASES.map((testCase) => ({
    testCase,
    sent: "absent",
    install: installFakeGeminiStream,
    stream: () => geminiStreamReporting({}),
    usageMetadata: {
      cached_tokens: null,
      prompt_tokens: null,
      thoughts_tokens: null,
      response_tokens: null,
    },
  })),
  ...GENERATE_CONTENT_STREAM_CASES.map((testCase) => ({
    testCase,
    sent: "zero",
    install: installFakeGenerateContentStream,
    stream: () =>
      generateContentStreamReporting({
        promptTokenCount: 0,
        cachedContentTokenCount: 0,
        thoughtsTokenCount: 0,
        candidatesTokenCount: 0,
      }),
    usageMetadata: ZERO_USAGE,
  })),
  ...GENERATE_CONTENT_STREAM_CASES.map((testCase) => ({
    testCase,
    sent: "absent",
    install: installFakeGenerateContentStream,
    stream: () => generateContentStreamReporting({ promptTokenCount: 2 }),
    usageMetadata: {
      cached_tokens: null,
      prompt_tokens: textCounts(2),
      thoughts_tokens: null,
      response_tokens: null,
    },
  })),
];

describe.each(USAGE_CASES)(
  "Usage counts for $testCase.clientType ($sent)",
  ({ testCase, install, stream, usageMetadata }) => {
    test("reports each count as sent and a count not sent as null", async () => {
      const client = createAutoClient(testCase);
      install(client, stream());

      const events = await collectEvents(
        client.streamingResponse({ messages, config: {} }),
      );
      assertStreamGrammar(events);
      expect(events[events.length - 1].usage_metadata).toEqual(usageMetadata);
    });
  },
);

// A content-bearing shape inside each protocol that no client maps: an item of a built-in tool, a
// block of a server tool, a citations delta, an image field
const UNMAPPED_CONTENT: [string, StreamCase[], unknown][] = [
  [
    "a Responses item of another type",
    RESPONSES_STREAM_CASES,
    {
      type: "response.output_item.added",
      output_index: 0,
      item: { id: "ws_1", type: "web_search_call", status: "in_progress" },
    },
  ],
  [
    "a Chat Completions delta field of another name",
    CHAT_STREAM_CASES,
    {
      id: "chatcmpl-1",
      object: "chat.completion.chunk",
      choices: [
        {
          index: 0,
          // OpenRouter's image output, as llmsdk_docs/openrouter_media records it
          delta: {
            role: "assistant",
            content: "",
            images: [
              {
                type: "image_url",
                image_url: { url: "data:image/png;base64,iVBORw0KGgo=" },
              },
            ],
          },
          finish_reason: null,
        },
      ],
    },
  ],
  [
    "a Messages block of another type",
    MESSAGES_STREAM_CASES,
    {
      type: "content_block_start",
      index: 0,
      content_block: {
        type: "server_tool_use",
        id: "srvtoolu_1",
        name: "web_search",
        input: {},
      },
    },
  ],
  [
    "a Messages delta of another type",
    MESSAGES_STREAM_CASES,
    {
      type: "content_block_delta",
      index: 0,
      delta: {
        type: "citations_delta",
        citation: { type: "char_location", cited_text: "Paris" },
      },
    },
  ],
];

const UNMAPPED_CONTENT_CASES = UNMAPPED_CONTENT.flatMap(
  ([label, cases, wireEvent]) =>
    cases.map((testCase) => ({ label, testCase, wireEvent })),
);

describe("Unmapped content inside a known event", () => {
  test.each(UNMAPPED_CONTENT_CASES)(
    "$testCase.clientType skips $label",
    ({ testCase, wireEvent }) => {
      const client = createAutoClient(testCase);
      expect(
        client.transformModelOutputToUniEvent(structuredClone(wireEvent)),
      ).toEqual(EMPTY_EVENT);
    },
  );

  test.each(UNMAPPED_CONTENT_CASES)(
    "$testCase.clientType rejects $label with MMSP_DEBUG set",
    ({ testCase, wireEvent }) => {
      process.env.MMSP_DEBUG = "1";
      const client = createAutoClient(testCase);
      expect(() =>
        client.transformModelOutputToUniEvent(structuredClone(wireEvent)),
      ).toThrow(UnknownEventError);
    },
  );
});

interface StreamFixture {
  name: string;
  protocol: "responses" | "chat" | "messages";
  source: string;
  base_url: string;
  model: string;
  client_types: string[];
  events: unknown[];
  expected: {
    items: string[][];
    finish_reason: FinishReason;
    usage_metadata: UsageMetadata;
  };
}

// The streams each endpoint a registry row routes to was seen sending, every one replayed through
// each client that reads that endpoint's protocol; a fixture's source says whether it was captured,
// documented or synthesized
const STREAM_FIXTURES: StreamFixture[] = JSON.parse(
  readFileSync(
    resolve(__dirname, "../../.github/ci/stream-fixtures.json"),
    "utf8",
  ),
).fixtures;

const STREAM_FIXTURE_CASES = STREAM_FIXTURES.flatMap((fixture) =>
  fixture.client_types.map((clientType) => ({
    name: fixture.name,
    clientType,
    fixture,
  })),
);

function doneItemSummary(events: UniEvent[]): string[][] {
  return events
    .flatMap((event): EventContentItem[] => event.content_items)
    .flatMap((item): string[][] => {
      if (item.type === "thinking.done") return [["thinking", item.thinking]];
      if (item.type === "text.done") return [["text", item.text]];
      if (item.type === "tool_call.done") {
        return [["tool_call", item.name, item.arguments]];
      }
      return [];
    });
}

function installFixtureStream(
  client: StreamClient,
  fixture: StreamFixture,
): void {
  // a plugin may rewrite a wire event in place
  const events = structuredClone(fixture.events);
  if (fixture.protocol === "responses") {
    installFakeResponsesStream(client, events);
  } else if (fixture.protocol === "chat") {
    installFakeStream(client, {
      baseURL: fixture.base_url,
      chat: {
        completions: { create: async () => streamFromEvents(events) },
      },
    });
  } else {
    installFakeStream(client, {
      baseURL: fixture.base_url,
      beta: { messages: { create: async () => streamFromEvents(events) } },
    });
  }
}

describe("Recorded upstream streams", () => {
  test.each(STREAM_FIXTURE_CASES)(
    "$clientType maps or deliberately ignores every event of $name",
    async ({ clientType, fixture }) => {
      // a debug run raises on any event, item or field the client neither maps nor lists as ignored
      process.env.MMSP_DEBUG = "1";
      const client = new AutoLLMClient({
        model: fixture.model,
        apiKey: "test-key",
        clientType,
        baseUrl: fixture.base_url,
      });
      installFixtureStream(client, fixture);

      const streamed = await collectEvents(
        client.streamingResponse({ messages, config: {} }),
      );

      assertStreamGrammar(streamed);
      expect(doneItemSummary(streamed)).toEqual(fixture.expected.items);
      const stop = streamed[streamed.length - 1];
      expect(stop.finish_reason).toBe(fixture.expected.finish_reason);
      expect(stop.usage_metadata).toEqual(fixture.expected.usage_metadata);
    },
  );
});

// MMSP-RFC-0013: without MMSP_DEBUG a skipped unknown event is reported, not thrown

// the wire type, then the unknown item, block or delta type, or field, each case names
const UNMAPPED_CONTENT_EVENT_TYPES: Record<string, string> = {
  "a Responses item of another type":
    "response.output_item.added/web_search_call",
  "a Chat Completions delta field of another name":
    "chat.completion.chunk/images",
  "a Messages block of another type": "content_block_start/server_tool_use",
  "a Messages delta of another type": "content_block_delta/citations_delta",
};
function reportingClient(
  testCase: StreamCase,
  reports: UnknownEventError[],
): AutoLLMClient {
  return new AutoLLMClient({
    model: testCase.model,
    apiKey: "test-key",
    clientType: testCase.clientType,
    onUnknownEvent: (report) => reports.push(report),
  });
}

describe("Unknown event reports", () => {
  test.each(UNMAPPED_CONTENT_CASES)(
    "$testCase.clientType reports $label it skips to onUnknownEvent",
    ({ label, testCase, wireEvent }) => {
      const reports: UnknownEventError[] = [];
      const client = reportingClient(testCase, reports);

      expect(
        client.transformModelOutputToUniEvent(structuredClone(wireEvent)),
      ).toEqual(EMPTY_EVENT);
      expect(reports).toHaveLength(1);
      expect(reports[0]).toBeInstanceOf(UnknownEventError);
      expect(reports[0].client).toBe(testCase.expectedClient);
      expect(reports[0].eventType).toBe(UNMAPPED_CONTENT_EVENT_TYPES[label]);
      expect(reports[0].message).toContain("does not recognize the event");
    },
  );

  test.each(UNMAPPED_CONTENT_CASES)(
    "$testCase.clientType throws instead of reporting $label with MMSP_DEBUG set",
    ({ testCase, wireEvent }) => {
      process.env.MMSP_DEBUG = "1";
      const reports: UnknownEventError[] = [];
      const client = reportingClient(testCase, reports);

      expect(() =>
        client.transformModelOutputToUniEvent(structuredClone(wireEvent)),
      ).toThrow(UnknownEventError);
      expect(reports).toEqual([]);
    },
  );

  test.each(STREAM_FIXTURE_CASES)(
    "$clientType reports nothing for $name",
    async ({ clientType, fixture }) => {
      const reports: UnknownEventError[] = [];
      const client = new AutoLLMClient({
        model: fixture.model,
        apiKey: "test-key",
        clientType,
        baseUrl: fixture.base_url,
        onUnknownEvent: (report) => reports.push(report),
      });
      installFixtureStream(client, fixture);

      const streamed = await collectEvents(
        client.streamingResponse({ messages, config: {} }),
      );

      expect(reports).toEqual([]);
      expect(doneItemSummary(streamed)).toEqual(fixture.expected.items);
    },
  );

  test("a stream keeps its output when an unknown event is reported", async () => {
    const testCase = RESPONSES_STREAM_CASES[0];
    const reports: UnknownEventError[] = [];
    const client = reportingClient(testCase, reports);
    installFakeResponsesStream(client, [
      { type: "response.mystery_event" },
      responsesTextDeltaEvent("Here is"),
      responsesCompletedEvent(),
    ]);

    const events = await collectEvents(
      client.streamingResponse({ messages, config: {} }),
    );

    assertStreamGrammar(events);
    expect(collectedTexts(events)).toEqual(["Here is"]);
    expect(events[events.length - 1].finish_reason).toBe("stop");
    expect(reports.map((report) => report.client)).toEqual([
      testCase.expectedClient,
    ]);
  });

  test("an error thrown by onUnknownEvent reaches the stream consumer", async () => {
    const testCase = RESPONSES_STREAM_CASES[0];
    const client = new AutoLLMClient({
      model: testCase.model,
      apiKey: "test-key",
      clientType: testCase.clientType,
      onUnknownEvent: (report) => {
        throw new Error(`stopped on ${report.client}`);
      },
    });
    installFakeResponsesStream(client, [
      { type: "response.mystery_event" },
      responsesTextDeltaEvent("Here is"),
      responsesCompletedEvent(),
    ]);

    await expect(
      collectEvents(client.streamingResponse({ messages, config: {} })),
    ).rejects.toThrow(`stopped on ${testCase.expectedClient}`);
  });
});

/** One usage bucket: text plus the named modalities, every other key 0. */
function counts(text: number, others: Partial<ModalityCounts> = {}) {
  return { ...textCounts(text), ...others };
}

function modalityTokens(entries: Array<[string, number]>) {
  return entries.map(([modality, tokens]) => ({ modality, tokens }));
}

function modalityTokenCounts(entries: Array<[string, number]>) {
  return entries.map(([modality, tokenCount]) => ({ modality, tokenCount }));
}

// The usage of media answers as the live APIs reported it (api_captures/, 2026-11-06 and
// 2026-11-28), and of input served partly from cache, with each count split by the modality
// details beside it (MMSP-RFC-0012 §3): the image, video or audio tokens in their own keys,
// the rest in text, the thoughts as text, and each grounding query a tool call.
const MODALITY_USAGE_CASES: Array<{
  testCase: StreamCase;
  name: string;
  install: (client: StreamClient, events: unknown[]) => void;
  stream: () => unknown[];
  expected: UsageMetadata;
}> = [
  ...GEMINI_STREAM_CASES.flatMap((testCase) =>
    (
      [
        // Nano Banana streamed with thought summaries: total_output_tokens leaves the image out
        [
          "image-left-out",
          {
            total_input_tokens: 25,
            total_cached_tokens: 0,
            total_thought_tokens: 898,
            total_output_tokens: 193,
            output_tokens_by_modality: modalityTokens([["image", 1120]]),
          },
          {
            cached_tokens: counts(0),
            prompt_tokens: counts(25),
            thoughts_tokens: counts(898),
            response_tokens: counts(193, { image: 1120 }),
          },
        ],
        [
          "image",
          {
            total_input_tokens: 25,
            total_cached_tokens: 0,
            total_thought_tokens: 0,
            total_output_tokens: 1253,
            output_tokens_by_modality: modalityTokens([["image", 1120]]),
          },
          {
            cached_tokens: counts(0),
            prompt_tokens: counts(25),
            thoughts_tokens: counts(0),
            response_tokens: counts(133, { image: 1120 }),
          },
        ],
        [
          "video",
          {
            total_input_tokens: 25,
            total_cached_tokens: 0,
            total_thought_tokens: 586,
            total_output_tokens: 57920,
            output_tokens_by_modality: modalityTokens([["video", 57920]]),
          },
          {
            cached_tokens: counts(0),
            prompt_tokens: counts(25),
            thoughts_tokens: counts(586),
            response_tokens: counts(0, { video: 57920 }),
          },
        ],
        [
          "audio",
          {
            total_input_tokens: 25,
            total_cached_tokens: 0,
            total_thought_tokens: 0,
            total_output_tokens: 68,
            output_tokens_by_modality: modalityTokens([["audio", 68]]),
          },
          {
            cached_tokens: counts(0),
            prompt_tokens: counts(25),
            thoughts_tokens: counts(0),
            response_tokens: counts(0, { audio: 68 }),
          },
        ],
        [
          "text",
          {
            total_input_tokens: 25,
            total_cached_tokens: 0,
            total_thought_tokens: 230,
            total_output_tokens: 27,
            output_tokens_by_modality: modalityTokens([["text", 27]]),
          },
          {
            cached_tokens: counts(0),
            prompt_tokens: counts(25),
            thoughts_tokens: counts(230),
            response_tokens: counts(27),
          },
        ],
        // an image read partly from cache: the input and cached lists both count the cached image
        [
          "cached-image-input",
          {
            total_input_tokens: 1300,
            total_cached_tokens: 1150,
            total_thought_tokens: 40,
            total_output_tokens: 12,
            input_tokens_by_modality: modalityTokens([
              ["text", 180],
              ["image", 1120],
            ]),
            cached_tokens_by_modality: modalityTokens([
              ["text", 30],
              ["image", 1120],
            ]),
          },
          {
            cached_tokens: counts(30, { image: 1120 }),
            prompt_tokens: counts(150),
            thoughts_tokens: counts(40),
            response_tokens: counts(12),
          },
        ],
        [
          "audio-and-video-input",
          {
            total_input_tokens: 900,
            total_cached_tokens: 0,
            total_thought_tokens: 0,
            total_output_tokens: 20,
            input_tokens_by_modality: modalityTokens([
              ["text", 10],
              ["audio", 290],
              ["video", 600],
            ]),
          },
          {
            cached_tokens: counts(0),
            prompt_tokens: counts(10, { audio: 290, video: 600 }),
            thoughts_tokens: counts(0),
            response_tokens: counts(20),
          },
        ],
        [
          "grounding",
          {
            total_input_tokens: 25,
            total_cached_tokens: 0,
            total_thought_tokens: 0,
            total_output_tokens: 27,
            grounding_tool_count: [
              { type: "google_search", count: 2 },
              { type: "google_maps", count: 1 },
            ],
          },
          {
            cached_tokens: counts(0),
            prompt_tokens: counts(25),
            thoughts_tokens: counts(0),
            response_tokens: counts(27, { tool: 3 }),
          },
        ],
      ] as Array<[string, unknown, UsageMetadata]>
    ).map(([name, usage, expected]) => ({
      testCase,
      name,
      install: installFakeGeminiStream,
      stream: () => geminiStreamReporting(usage),
      expected,
    })),
  ),
  ...GENERATE_CONTENT_STREAM_CASES.flatMap((testCase) =>
    (
      [
        [
          "image",
          {
            promptTokenCount: 25,
            cachedContentTokenCount: 0,
            thoughtsTokenCount: 633,
            candidatesTokenCount: 1154,
            candidatesTokensDetails: modalityTokenCounts([
              ["TEXT", 34],
              ["IMAGE", 1120],
            ]),
          },
          {
            cached_tokens: counts(0),
            prompt_tokens: counts(25),
            thoughts_tokens: counts(633),
            response_tokens: counts(34, { image: 1120 }),
          },
        ],
        [
          "audio",
          {
            promptTokenCount: 25,
            cachedContentTokenCount: 0,
            candidatesTokenCount: 76,
            candidatesTokensDetails: modalityTokenCounts([["AUDIO", 76]]),
          },
          {
            cached_tokens: counts(0),
            prompt_tokens: counts(25),
            thoughts_tokens: null,
            response_tokens: counts(0, { audio: 76 }),
          },
        ],
        [
          "text",
          {
            promptTokenCount: 25,
            cachedContentTokenCount: 0,
            thoughtsTokenCount: 230,
            candidatesTokenCount: 27,
            candidatesTokensDetails: modalityTokenCounts([["TEXT", 27]]),
          },
          {
            cached_tokens: counts(0),
            prompt_tokens: counts(25),
            thoughts_tokens: counts(230),
            response_tokens: counts(27),
          },
        ],
        [
          "cached-image-input",
          {
            promptTokenCount: 1300,
            cachedContentTokenCount: 1150,
            thoughtsTokenCount: 40,
            candidatesTokenCount: 12,
            promptTokensDetails: modalityTokenCounts([
              ["TEXT", 180],
              ["IMAGE", 1120],
            ]),
            cacheTokensDetails: modalityTokenCounts([
              ["TEXT", 30],
              ["IMAGE", 1120],
            ]),
          },
          {
            cached_tokens: counts(30, { image: 1120 }),
            prompt_tokens: counts(150),
            thoughts_tokens: counts(40),
            response_tokens: counts(12),
          },
        ],
        [
          "audio-and-video-input",
          {
            promptTokenCount: 900,
            cachedContentTokenCount: 0,
            candidatesTokenCount: 20,
            promptTokensDetails: modalityTokenCounts([
              ["TEXT", 10],
              ["AUDIO", 290],
              ["VIDEO", 600],
            ]),
          },
          {
            cached_tokens: counts(0),
            prompt_tokens: counts(10, { audio: 290, video: 600 }),
            thoughts_tokens: null,
            response_tokens: counts(20),
          },
        ],
      ] as Array<[string, unknown, UsageMetadata]>
    ).map(([name, usage, expected]) => ({
      testCase,
      name,
      install: installFakeGenerateContentStream,
      stream: () => generateContentStreamReporting(usage),
      expected,
    })),
  ),
  // OpenAI details the audio of either side; OpenRouter the video of the prompt and the images
  // of the completion. The cached tokens come with no modality, so they are text.
  ...CHAT_STREAM_CASES.filter(
    (testCase) => testCase.clientType === "openai-chat",
  ).flatMap((testCase) =>
    (
      [
        [
          "cached-and-audio",
          {
            prompt_tokens: 400,
            completion_tokens: 120,
            prompt_tokens_details: { cached_tokens: 100, audio_tokens: 50 },
            completion_tokens_details: {
              reasoning_tokens: 10,
              audio_tokens: 80,
            },
          },
          {
            cached_tokens: counts(100),
            prompt_tokens: counts(250, { audio: 50 }),
            thoughts_tokens: counts(10),
            response_tokens: counts(30, { audio: 80 }),
          },
        ],
        [
          "image-output-and-video-input",
          {
            prompt_tokens: 3010,
            completion_tokens: 1400,
            prompt_tokens_details: { cached_tokens: 0, video_tokens: 3000 },
            completion_tokens_details: {
              reasoning_tokens: 100,
              image_tokens: 1290,
            },
          },
          {
            cached_tokens: counts(0),
            prompt_tokens: counts(10, { video: 3000 }),
            thoughts_tokens: counts(100),
            response_tokens: counts(10, { image: 1290 }),
          },
        ],
      ] as Array<[string, unknown, UsageMetadata]>
    ).map(([name, usage, expected]) => ({
      testCase,
      name,
      install: installFakeChatStream,
      stream: () => chatStreamReporting(usage),
      expected,
    })),
  ),
  // Z.AI and Moonshot report totals only: every count is text
  ...CHAT_STREAM_CASES.filter(
    (testCase) => testCase.clientType !== "openai-chat",
  ).map((testCase) => ({
    testCase,
    name: "totals-only",
    install: installFakeChatStream,
    stream: () =>
      chatStreamReporting({
        prompt_tokens: 400,
        completion_tokens: 120,
        prompt_tokens_details: { cached_tokens: 100 },
        completion_tokens_details: { reasoning_tokens: 70 },
      }),
    expected: {
      cached_tokens: counts(100),
      prompt_tokens: counts(300),
      thoughts_tokens: counts(70),
      response_tokens: counts(50),
    },
  })),
  // the Responses details split the input by cache and the output by reasoning only
  ...RESPONSES_STREAM_CASES.map((testCase) => ({
    testCase,
    name: "totals-only",
    install: installFakeResponsesStream,
    stream: () =>
      responsesStreamReporting({
        input_tokens: 400,
        output_tokens: 120,
        input_tokens_details: { cached_tokens: 100 },
        output_tokens_details: { reasoning_tokens: 70 },
      }),
    expected: {
      cached_tokens: counts(100),
      prompt_tokens: counts(300),
      thoughts_tokens: counts(70),
      response_tokens: counts(50),
    },
  })),
  // a web search is billed per call, a web fetch only by its tokens
  ...MESSAGES_STREAM_CASES.map((testCase) => ({
    testCase,
    name: "server-tools",
    install: installFakeMessagesStream,
    stream: () =>
      messagesStreamReporting(
        {
          input_tokens: 40,
          cache_creation_input_tokens: 0,
          cache_read_input_tokens: 0,
        },
        {
          input_tokens: 40,
          cache_creation_input_tokens: 0,
          cache_read_input_tokens: 0,
          output_tokens: 90,
          server_tool_use: { web_search_requests: 2, web_fetch_requests: 1 },
        },
      ),
    expected: {
      cached_tokens: counts(0),
      prompt_tokens: counts(40),
      thoughts_tokens: null,
      response_tokens: counts(90, { tool: 2 }),
    },
  })),
];

describe.each(MODALITY_USAGE_CASES)(
  "Usage by modality for $testCase.clientType ($name)",
  ({ testCase, install, stream, expected }) => {
    test("splits each count by the modality details beside it", async () => {
      const client = createAutoClient(testCase);
      install(client, stream());

      const events = await collectEvents(
        client.streamingResponse({ messages, config: {} }),
      );
      assertStreamGrammar(events);
      expect(events[events.length - 1].usage_metadata).toEqual(expected);
    });
  },
);
