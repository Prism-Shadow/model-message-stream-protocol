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
import {
  AutoLLMClient,
  listSupportedModels,
  textCounts,
  UniEvent,
  UniMessage,
} from "../src";
import { assertStreamGrammar } from "./streamGrammar";

type FakeOpenAICompatibleClient = {
  baseURL: string;
  chat: {
    completions: {
      create: (params?: unknown) => Promise<AsyncIterable<unknown>>;
    };
  };
};

interface ReasoningReplayCase {
  model: string;
  clientType: string;
}

const REASONING_REPLAY_CASES: ReasoningReplayCase[] = [
  { model: "gpt-5.5", clientType: "openai" },
  { model: "glm-5.1", clientType: "zai-official" },
  { model: "kimi-k2.6", clientType: "moonshot-official" },
];

interface ResponsesReasoningCase extends ReasoningReplayCase {
  expectedClient: string;
}

// The Responses-protocol clients that carry a reasoning item's encrypted_content back on
// the next turn; DeepSeek and MiniMax rebuild reasoning from text and are covered by the
// chat table's rules above. The done event is the only source of that ciphertext: the
// streaming-events reference says "For reasoning items, encrypted_content may be
// incomplete while the item is in progress. Use the reasoning item from the corresponding
// response.output_item.done event when passing it as input to a subsequent request.", and
// the live capture on 2026-09-09 (api_captures/openai_responses/gpt-6-astra/) showed the
// added and done ciphertexts differ and are not a prefix pair.
const RESPONSES_REASONING_CASES: ResponsesReasoningCase[] = [
  {
    expectedClient: "OpenAIOfficialClient",
    model: "gpt-6-astra",
    clientType: "openai-official",
  },
  {
    expectedClient: "OpenaiResponsesClient",
    model: "openai/gpt-6-astra",
    clientType: "openai-responses",
  },
];

const PARTIAL_ENCRYPTED_CONTENT = "gAAAAABpartial";
const FULL_ENCRYPTED_CONTENT = "gAAAAABcomplete-ciphertext";
const REASONING_ITEM_ID = "rs_072e343322bd1418016aa1391d844c87";
const SUMMARY_TEXT = "**Distinguishing Paris and London metro references**";

function streamFromChunks(chunks: unknown[]): AsyncIterable<unknown> {
  return {
    async *[Symbol.asyncIterator]() {
      for (const chunk of chunks) {
        yield chunk;
      }
    },
  };
}

function installFakeOpenAICompatibleStream(
  client: AutoLLMClient,
  chunks: unknown[],
): void {
  const fakeClient: FakeOpenAICompatibleClient = {
    baseURL: "https://api.test.invalid/v1",
    chat: {
      completions: {
        create: async () => streamFromChunks(chunks),
      },
    },
  };
  const routedClient = (
    client as unknown as { _client: { _client: FakeOpenAICompatibleClient } }
  )._client;
  routedClient._client = fakeClient;
}

function createAutoClient(testCase: ReasoningReplayCase): AutoLLMClient {
  return new AutoLLMClient({
    model: testCase.model,
    apiKey: "test-key",
    clientType: testCase.clientType,
  });
}

function deltaChunk(delta: {
  content?: unknown;
  reasoning_content?: string;
  reasoning?: string | null;
  reasoning_details?: Record<string, unknown>[];
}): unknown {
  return {
    choices: [{ delta, finish_reason: null }],
    usage: null,
  };
}

function stopChunk(finishReason: string = "stop"): unknown {
  return {
    choices: [{ delta: {}, finish_reason: finishReason }],
    usage: {
      prompt_tokens: 1,
      completion_tokens: 1,
      completion_tokens_details: { reasoning_tokens: 1 },
      prompt_cache_hit_tokens: 0,
      prompt_cache_miss_tokens: 1,
    },
  };
}

function userMessage(): UniMessage {
  return {
    role: "user",
    content_items: [{ type: "text.done", text: "Create a memo." }],
  };
}

async function transformHistory(
  client: AutoLLMClient,
  history: UniMessage[],
): Promise<Record<string, unknown>[]> {
  return (await client.transformUniMessageToModelInput(history)) as Record<
    string,
    unknown
  >[];
}

async function runTurnAndReplay(client: AutoLLMClient): Promise<{
  events: UniEvent[];
  historyMessage: UniMessage;
  replayedMessage: Record<string, unknown>;
  modelInput: Record<string, unknown>[];
}> {
  const events: UniEvent[] = [];
  for await (const event of client.streamingResponseStateful({
    message: userMessage(),
    config: {},
  })) {
    events.push(event);
  }
  assertStreamGrammar(events);

  const history = client.getHistory();
  const modelInput = await transformHistory(client, history);
  const historyMessage = history[history.length - 1];
  const replayedMessage = modelInput[modelInput.length - 1];
  if (!historyMessage || !replayedMessage) {
    throw new Error("history or model input is empty");
  }

  return { events, historyMessage, replayedMessage, modelInput };
}

function thinkingItems(message: UniMessage): unknown[] {
  return message.content_items.filter((item) => item.type === "thinking.done");
}

/** Every item the events carried, in stream order. */
function streamedItems(events: UniEvent[]) {
  return events.flatMap((event) => event.content_items);
}

describe.each(REASONING_REPLAY_CASES)(
  "Reasoning field fidelity for $clientType",
  (testCase) => {
    test("replay preserves the reasoning_content field", async () => {
      const client = createAutoClient(testCase);
      installFakeOpenAICompatibleStream(client, [
        deltaChunk({ reasoning_content: "Let me think" }),
        deltaChunk({ reasoning_content: " about the memo." }),
        deltaChunk({ content: "Here is the memo." }),
        stopChunk(),
      ]);

      const { historyMessage, replayedMessage } =
        await runTurnAndReplay(client);
      expect(thinkingItems(historyMessage)).toEqual([
        {
          type: "thinking.done",
          thinking: "Let me think about the memo.",
          fidelity: { reasoning_field: "reasoning_content" },
        },
      ]);
      expect(replayedMessage.reasoning_content).toBe(
        "Let me think about the memo.",
      );
      expect(replayedMessage).not.toHaveProperty("reasoning");
    });

    test("replay preserves the reasoning field", async () => {
      const client = createAutoClient(testCase);
      installFakeOpenAICompatibleStream(client, [
        deltaChunk({ reasoning: "Let me think" }),
        deltaChunk({ reasoning: " about the memo." }),
        deltaChunk({ content: "Here is the memo." }),
        stopChunk(),
      ]);

      const { historyMessage, replayedMessage } =
        await runTurnAndReplay(client);
      expect(thinkingItems(historyMessage)).toEqual([
        {
          type: "thinking.done",
          thinking: "Let me think about the memo.",
          fidelity: { reasoning_field: "reasoning" },
        },
      ]);
      expect(replayedMessage.reasoning).toBe("Let me think about the memo.");
      expect(replayedMessage).not.toHaveProperty("reasoning_content");
    });

    test("replay keeps both fields when the origin is ambiguous", async () => {
      const client = createAutoClient(testCase);
      installFakeOpenAICompatibleStream(client, [
        deltaChunk({
          reasoning_content: "Let me think.",
          reasoning: "Let me think.",
        }),
        deltaChunk({ content: "Here is the memo." }),
        stopChunk(),
      ]);

      const { historyMessage, replayedMessage } =
        await runTurnAndReplay(client);
      expect(thinkingItems(historyMessage)).toEqual([
        { type: "thinking.done", thinking: "Let me think." },
      ]);
      expect(replayedMessage.reasoning_content).toBe("Let me think.");
      expect(replayedMessage.reasoning).toBe("Let me think.");
    });

    test("replay of thinking without fidelity sends both fields", async () => {
      const client = createAutoClient(testCase);
      const history: UniMessage[] = [
        userMessage(),
        {
          role: "assistant",
          content_items: [
            { type: "thinking.done", thinking: "Let me think." },
            { type: "text.done", text: "Here is the memo." },
          ],
        },
      ];

      const modelInput = await transformHistory(client, history);
      const replayedMessage = modelInput[modelInput.length - 1];
      if (!replayedMessage) {
        throw new Error("model input is empty");
      }

      expect(replayedMessage.reasoning_content).toBe("Let me think.");
      expect(replayedMessage.reasoning).toBe("Let me think.");
    });
  },
);

// The clients that share the Chat Completions transforms. A gateway streams
// their reasoning as reasoning_details blocks, shaped here as captured on
// 2026-10-22: GPT's summary blocks, mirrored in `reasoning`, then one
// reasoning.encrypted block holding its encrypted reasoning; Gemini's one
// reasoning.encrypted block, on the first chunk, holding the thought signature
// under the id of the call it signs. The encrypted block is recorded under the
// shared keys and rebuilt on replay without its index; a gateway drops
// Gemini's signature from a block without its id, so the id is kept.
const CHAT_TRANSFORM_CASES: ReasoningReplayCase[] = [
  { model: "openai/gpt-5.6-luna", clientType: "openai-chat" },
  { model: "Qwen/Qwen3.6-35B-A3B", clientType: "openai-chat-vllm-adapter" },
];

const OPENAI_ENCRYPTED_BLOCK = {
  type: "reasoning.encrypted",
  data: "gAAAAABq2oFY-encrypted-reasoning",
  format: "openai-responses-v1",
  id: "rs_0158635049d48323016ada8157556487d1bc52572a9851c225",
  index: 1,
};
const GEMINI_ENCRYPTED_BLOCK = {
  type: "reasoning.encrypted",
  data: "AY89a1+Ob5tq-thought-signature",
  format: "google-gemini-v1",
  id: "call_1191618",
  index: 0,
};

function replayedBlock(
  block: Record<string, unknown>,
): Record<string, unknown> {
  return Object.fromEntries(
    Object.entries(block).filter(([key]) => key !== "index"),
  );
}

function summaryChunk(text: string): unknown {
  const block = {
    type: "reasoning.summary",
    summary: text,
    format: "openai-responses-v1",
    index: 0,
  };
  return deltaChunk({ reasoning: text, reasoning_details: [block] });
}

function toolCallChunk(toolCallId: string): unknown {
  const toolCall = {
    index: 0,
    id: toolCallId,
    function: { name: "get_weather", arguments: '{"city": "Paris"}' },
  };
  return {
    choices: [{ delta: { tool_calls: [toolCall] }, finish_reason: null }],
    usage: null,
  };
}

function replayedToolCalls(toolCallId: string): unknown[] {
  return [
    {
      id: toolCallId,
      type: "function",
      function: { name: "get_weather", arguments: '{"city": "Paris"}' },
    },
  ];
}

describe.each(CHAT_TRANSFORM_CASES)(
  "gateway reasoning_details for $clientType",
  (testCase) => {
    test("records an encrypted block as encrypted_content and rebuilds it", async () => {
      const client = createAutoClient(testCase);
      installFakeOpenAICompatibleStream(client, [
        summaryChunk("**Checking the parity"),
        summaryChunk(" of 17*3**"),
        deltaChunk({
          reasoning: null,
          reasoning_details: [OPENAI_ENCRYPTED_BLOCK],
        }),
        toolCallChunk("call_OTl4knsttXTxmrXjFY5DPCSM"),
        stopChunk("tool_calls"),
      ]);

      const { events, historyMessage, replayedMessage } =
        await runTurnAndReplay(client);
      const fidelity = {
        encrypted_content: OPENAI_ENCRYPTED_BLOCK.data,
        format: "openai-responses-v1",
        reasoning_id: "rs_0158635049d48323016ada8157556487d1bc52572a9851c225",
      };
      // the encrypted block's delta carries the item's one fidelity, the
      // block's fields under the shared keys
      expect(
        streamedItems(events).filter(
          (item) => item.type === "thinking.delta" && item.fidelity,
        ),
      ).toEqual([{ type: "thinking.delta", thinking: "", fidelity }]);
      // one thinking item: the summary text, with that fidelity
      expect(thinkingItems(historyMessage)).toEqual([
        {
          type: "thinking.done",
          thinking: "**Checking the parity of 17*3**",
          fidelity,
        },
      ]);
      // the block is rebuilt without its index; the summary blocks never
      // reach the model
      expect(replayedMessage).toEqual({
        role: "assistant",
        tool_calls: replayedToolCalls("call_OTl4knsttXTxmrXjFY5DPCSM"),
        reasoning_content: "**Checking the parity of 17*3**",
        reasoning: "**Checking the parity of 17*3**",
        reasoning_details: [replayedBlock(OPENAI_ENCRYPTED_BLOCK)],
      });
    });

    test("records an encrypted block without text and rebuilds it with its id", async () => {
      const client = createAutoClient(testCase);
      installFakeOpenAICompatibleStream(client, [
        deltaChunk({
          reasoning: null,
          reasoning_details: [GEMINI_ENCRYPTED_BLOCK],
        }),
        toolCallChunk("call_1191618"),
        stopChunk("tool_calls"),
      ]);

      const { historyMessage, replayedMessage } =
        await runTurnAndReplay(client);
      expect(thinkingItems(historyMessage)).toEqual([
        {
          type: "thinking.done",
          thinking: "",
          fidelity: {
            encrypted_content: GEMINI_ENCRYPTED_BLOCK.data,
            format: "google-gemini-v1",
            reasoning_id: "call_1191618",
          },
        },
      ]);
      expect(replayedMessage).toEqual({
        role: "assistant",
        tool_calls: replayedToolCalls("call_1191618"),
        reasoning_details: [replayedBlock(GEMINI_ENCRYPTED_BLOCK)],
      });
    });

    // A model that reasons in plain text gets reasoning.text blocks that
    // repeat `reasoning`; they carry nothing the text does not, so the item
    // records no fidelity and the text goes back through both fields, which
    // the gateway reads as one.
    test("replays reasoning.text blocks as the text", async () => {
      const client = createAutoClient(testCase);
      const block = { type: "reasoning.text", format: "unknown", index: 0 };
      installFakeOpenAICompatibleStream(client, [
        deltaChunk({
          reasoning: "Let me think",
          reasoning_details: [{ ...block, text: "Let me think" }],
        }),
        deltaChunk({
          reasoning: " about the memo.",
          reasoning_details: [{ ...block, text: " about the memo." }],
        }),
        deltaChunk({ content: "Here is the memo." }),
        stopChunk(),
      ]);

      const { historyMessage, replayedMessage } =
        await runTurnAndReplay(client);
      expect(thinkingItems(historyMessage)).toEqual([
        { type: "thinking.done", thinking: "Let me think about the memo." },
      ]);
      expect(replayedMessage.reasoning_content).toBe(
        "Let me think about the memo.",
      );
      expect(replayedMessage.reasoning).toBe("Let me think about the memo.");
      expect(replayedMessage).not.toHaveProperty("reasoning_details");
    });

    // 0.5.5 kept the encrypted block whole as fidelity.reasoning_details; it
    // is read until 0.6.0.
    test("replays a block recorded by 0.5.5 as received", async () => {
      const client = createAutoClient(testCase);
      const history: UniMessage[] = [
        userMessage(),
        {
          role: "assistant",
          content_items: [
            {
              type: "thinking.done",
              thinking: "",
              fidelity: { reasoning_details: [GEMINI_ENCRYPTED_BLOCK] },
            },
            {
              type: "tool_call.done",
              name: "get_weather",
              arguments: '{"city": "Paris"}',
              tool_call_id: "call_1191618",
            },
          ],
        },
      ];

      const modelInput = await transformHistory(client, history);
      expect(modelInput[modelInput.length - 1]?.reasoning_details).toEqual([
        GEMINI_ENCRYPTED_BLOCK,
      ]);
    });

    // A Responses client records encrypted reasoning off its own server with
    // no format; that data is not a block of this protocol, so only its text
    // goes back.
    test("sends no block for encrypted_content without a format", async () => {
      const client = createAutoClient(testCase);
      const history: UniMessage[] = [
        userMessage(),
        {
          role: "assistant",
          content_items: [
            {
              type: "thinking.done",
              thinking: "Let me think.",
              fidelity: {
                channel: "summary",
                encrypted_content: FULL_ENCRYPTED_CONTENT,
              },
            },
            { type: "text.done", text: "Here is the memo." },
          ],
        },
      ];

      const modelInput = await transformHistory(client, history);
      const replayedMessage = modelInput[modelInput.length - 1];
      expect(replayedMessage).not.toHaveProperty("reasoning_details");
      expect(replayedMessage?.reasoning_content).toBe("Let me think.");
      expect(replayedMessage?.reasoning).toBe("Let me think.");
    });
  },
);

function installFakeResponsesStream(
  client: AutoLLMClient,
  events: unknown[],
): void {
  const routedClient = (client as unknown as { _client: { _client: unknown } })
    ._client;
  routedClient._client = {
    responses: { create: async () => streamFromChunks(events) },
  };
}

function reasoningItemAddedEvent(): unknown {
  return {
    type: "response.output_item.added",
    output_index: 0,
    item: {
      id: REASONING_ITEM_ID,
      type: "reasoning",
      content: [],
      encrypted_content: PARTIAL_ENCRYPTED_CONTENT,
      summary: [],
    },
  };
}

function reasoningSummaryDeltaEvent(text: string): unknown {
  return {
    type: "response.reasoning_summary_text.delta",
    item_id: REASONING_ITEM_ID,
    summary_index: 0,
    delta: text,
  };
}

function reasoningItemDoneEvent(): unknown {
  return {
    type: "response.output_item.done",
    output_index: 0,
    item: {
      id: REASONING_ITEM_ID,
      type: "reasoning",
      content: [],
      encrypted_content: FULL_ENCRYPTED_CONTENT,
      summary: [{ type: "summary_text", text: SUMMARY_TEXT }],
    },
  };
}

function responsesTextDeltaEvent(text: string): unknown {
  return { type: "response.output_text.delta", delta: text };
}

function completedEvent(): unknown {
  return {
    type: "response.completed",
    response: {
      status: "completed",
      usage: {
        input_tokens: 139,
        output_tokens: 109,
        input_tokens_details: { cached_tokens: 0, cache_write_tokens: 0 },
        output_tokens_details: { reasoning_tokens: 21 },
      },
    },
  };
}

describe.each(RESPONSES_REASONING_CASES)(
  "Responses reasoning replay for $clientType",
  (testCase) => {
    test("replay carries the done encrypted_content only", async () => {
      const client = createAutoClient(testCase);
      expect(
        (client as unknown as { _client: object })._client.constructor.name,
      ).toBe(testCase.expectedClient);
      installFakeResponsesStream(client, [
        reasoningItemAddedEvent(),
        reasoningSummaryDeltaEvent("**Distinguishing Paris"),
        reasoningSummaryDeltaEvent(" and London metro references**"),
        reasoningItemDoneEvent(),
        responsesTextDeltaEvent("Paris."),
        completedEvent(),
      ]);

      const { events, historyMessage, modelInput } =
        await runTurnAndReplay(client);

      // the fidelity goes out once, on the empty delta the completed item yields, and the
      // done item carries it
      expect(
        streamedItems(events).filter(
          (item) => item.type === "thinking.delta" && item.fidelity,
        ),
      ).toEqual([
        {
          type: "thinking.delta",
          thinking: "",
          fidelity: {
            channel: "summary",
            encrypted_content: FULL_ENCRYPTED_CONTENT,
          },
        },
      ]);
      // one thinking item, carrying the streamed summary and the completed item's fields
      expect(thinkingItems(historyMessage)).toEqual([
        {
          type: "thinking.done",
          thinking: SUMMARY_TEXT,
          fidelity: {
            channel: "summary",
            encrypted_content: FULL_ENCRYPTED_CONTENT,
          },
        },
      ]);

      const reasoningInput = modelInput.find(
        (item) => item.type === "reasoning",
      );
      expect(reasoningInput).toEqual({
        type: "reasoning",
        summary: [{ type: "summary_text", text: SUMMARY_TEXT }],
        encrypted_content: FULL_ENCRYPTED_CONTENT,
      });
      // the in-progress ciphertext never reaches the replay, and the provider's item id
      // is not replayed either
      expect(JSON.stringify(modelInput)).not.toContain(
        PARTIAL_ENCRYPTED_CONTENT,
      );
      expect(reasoningInput).not.toHaveProperty("id");
    });
  },
);

// A gateway serving DeepSeek on its own Responses path streams the raw chain of thought on the
// summary channel, never as reasoning_text: the TokenDance capture of 2026-12-10
// (api_captures/deepseek_responses/tokendance/, deepseek-v4.1-flash), trimmed to two deltas,
// with the item ids and the encrypted_content shortened.
const DEEPSEEK_REASONING_ID = "rs_0217969192185340000ffffac18038f670e12";
const DEEPSEEK_THOUGHT = "Need compute: 37*43 = 1480 +111 = 1591.";

function deepseekSummaryChannelEvents(): unknown[] {
  const reasoningItem = {
    id: DEEPSEEK_REASONING_ID,
    type: "reasoning",
    summary: [] as unknown[],
    status: "in_progress",
    encrypted_content: "5954b20b-f782-434c-a786-bd58626c9625-0",
  };
  const part = { type: "summary_text", text: DEEPSEEK_THOUGHT };
  const summaryEvent = { item_id: DEEPSEEK_REASONING_ID, output_index: 0 };
  return [
    {
      type: "response.output_item.added",
      output_index: 0,
      item: reasoningItem,
    },
    {
      type: "response.reasoning_summary_part.added",
      ...summaryEvent,
      summary_index: 0,
      part: { type: "summary_text", text: "" },
    },
    {
      type: "response.reasoning_summary_text.delta",
      ...summaryEvent,
      summary_index: 0,
      delta: "Need compute: 37*43",
    },
    {
      type: "response.reasoning_summary_text.delta",
      ...summaryEvent,
      summary_index: 0,
      delta: " = 1480 +111 = 1591.",
    },
    {
      type: "response.reasoning_summary_text.done",
      ...summaryEvent,
      summary_index: 0,
      text: DEEPSEEK_THOUGHT,
    },
    {
      type: "response.reasoning_summary_part.done",
      ...summaryEvent,
      summary_index: 0,
      part,
    },
    {
      type: "response.output_item.done",
      output_index: 0,
      item: { ...reasoningItem, summary: [part], status: "completed" },
    },
    messageItemAddedEvent(
      "msg_02179691922006200000ffffac18038f468072",
      "final_answer",
    ),
    messageTextDeltaEvent("msg_02179691922006200000ffffac18038f468072", "1591"),
    completedEvent(),
  ];
}

/** Runs `body` with MMSP_DEBUG set, so a client raises on any event it does not know. */
async function withDebug(body: () => Promise<void>): Promise<void> {
  const debug = process.env.MMSP_DEBUG;
  process.env.MMSP_DEBUG = "1";
  try {
    await body();
  } finally {
    if (debug === undefined) {
      delete process.env.MMSP_DEBUG;
    } else {
      process.env.MMSP_DEBUG = debug;
    }
  }
}

describe("DeepSeek reasoning on the summary channel", () => {
  test("TokenDance's registry rows read it with openai-responses and replay it with its encrypted_content", async () => {
    await withDebug(async () => {
      for (const model of ["deepseek-v4.1-flash", "deepseek-v4-flash-0731"]) {
        const row = listSupportedModels().find(
          (entry) =>
            entry.model === model &&
            entry.base_url === "https://tokendance.space/gateway/v1",
        )!;
        const client = new AutoLLMClient({
          model: row.model,
          apiKey: "test-key",
          clientType: row.client,
          baseUrl: row.base_url,
        });
        expect(
          (client as unknown as { _client: object })._client.constructor.name,
        ).toBe("OpenaiResponsesClient");
        installFakeResponsesStream(client, deepseekSummaryChannelEvents());

        const { historyMessage, modelInput } = await runTurnAndReplay(client);

        const fidelity = {
          channel: "summary",
          encrypted_content: "5954b20b-f782-434c-a786-bd58626c9625-0",
        };
        expect(thinkingItems(historyMessage)).toEqual([
          { type: "thinking.done", thinking: DEEPSEEK_THOUGHT, fidelity },
        ]);
        expect(historyMessage.usage_metadata).toEqual({
          cached_tokens: textCounts(0),
          prompt_tokens: textCounts(139),
          thoughts_tokens: textCounts(21),
          response_tokens: textCounts(88),
        });
        expect(modelInput.find((item) => item.type === "reasoning")).toEqual({
          type: "reasoning",
          summary: [{ type: "summary_text", text: DEEPSEEK_THOUGHT }],
          encrypted_content: fidelity.encrypted_content,
        });
      }
    });
  });

  test("deepseek-official reads it as thinking and sends it back as reasoning_text", async () => {
    await withDebug(async () => {
      const client = new AutoLLMClient({
        model: "deepseek-v4.1-flash",
        apiKey: "test-key",
        clientType: "deepseek-official",
        baseUrl: "https://gateway.example/v1",
      });
      installFakeResponsesStream(client, deepseekSummaryChannelEvents());

      const { historyMessage, modelInput } = await runTurnAndReplay(client);

      expect(thinkingItems(historyMessage)).toEqual([
        { type: "thinking.done", thinking: DEEPSEEK_THOUGHT },
      ]);
      expect(modelInput.find((item) => item.type === "reasoning")).toEqual({
        type: "reasoning",
        summary: [],
        content: [{ type: "reasoning_text", text: DEEPSEEK_THOUGHT }],
      });
    });
  });
});

// DeepSeek-V4.1-Flash-1214 streams its chain of thought as reasoning_text on DeepSeek's own
// Responses API and on the two gateways that relay it: live captures of 2026-12-14 (one round with
// thinking and a tool call), trimmed to two deltas per item, the response lifecycle events kept.
// OpenRouter's items carry no encrypted_content, and it names the call again on
// function_call_arguments.done; DeepSeek and TokenDance add a message item before the call whose
// phase goes from "final_answer" when added to "commentary" when done. TokenDance is captured twice:
// its dated id and its deepseek-flash-latest alias, which reports the same upstream model.
interface DeepseekReasoningTextCapture {
  endpoint: string;
  model: string;
  baseUrl: string;
  responseId: string;
  responseModel: string;
  reasoningId: string;
  encryptedContent?: string;
  thoughtDeltas: [string, string];
  message?: { id: string; deltas: [string, string] };
  callItemId: string;
  callId: string;
  argumentDeltas: [string, string];
  repeatsCallName: boolean;
  usage: {
    input_tokens: number;
    cached_tokens: number;
    output_tokens: number;
    reasoning_tokens: number;
  };
}

const DEEPSEEK_REASONING_TEXT_CAPTURES: DeepseekReasoningTextCapture[] = [
  {
    endpoint: "DeepSeek",
    model: "deepseek-flash",
    baseUrl: "https://api.deepseek.com",
    responseId: "5515c9cc-78ed-4b68-a9ba-4ac1bb5016cb",
    responseModel: "deepseek-flash",
    reasoningId: "01cf0891-7dfd-4bea-ad5c-e3c4e31c3d19",
    encryptedContent: "5515c9cc-78ed-4b68-a9ba-4ac1bb5016cb-0",
    thoughtDeltas: ["09:47 + 3h = 12:47;", " +38 min = 13:25."],
    message: {
      id: "4ccb242c-708b-43d4-8322-a1a719c2471e",
      deltas: ["Arrival time: ", "**13:25**."],
    },
    callItemId: "f32ea24d-30d1-4b88-87d9-690ee431548d",
    callId: "call_00_9nNreBkeR7lk8foHXgZV0090",
    argumentDeltas: ['{"location": ', '"Hangzhou"}'],
    repeatsCallName: false,
    usage: {
      input_tokens: 356,
      cached_tokens: 0,
      output_tokens: 213,
      reasoning_tokens: 132,
    },
  },
  {
    endpoint: "TokenDance",
    model: "deepseek-v4.1-flash-1214",
    baseUrl: "https://tokendance.space/gateway/v1",
    responseId: "242ea72f-3d64-4d6b-a713-5ff0bf821785",
    responseModel: "deepseek-flash",
    reasoningId: "4a8a9347-d56f-4114-bfa7-c64118e1c034",
    encryptedContent: "242ea72f-3d64-4d6b-a713-5ff0bf821785-0",
    thoughtDeltas: ["Add hours: 09:47 +3h =12:47.", " Add 38 min = 13:25."],
    message: {
      id: "0a4b5dea-139f-4be4-9996-bf8fd5f32a8e",
      deltas: ["Arrival time is ", "**13:25**."],
    },
    callItemId: "2b7fcf3a-8860-4f2f-b877-234666ee8730",
    callId: "call_00_VwJsVpDWCsSozO1OQVHl8305",
    argumentDeltas: ['{"location": ', '"Hangzhou"}'],
    repeatsCallName: false,
    usage: {
      input_tokens: 356,
      cached_tokens: 0,
      output_tokens: 249,
      reasoning_tokens: 167,
    },
  },
  {
    endpoint: "TokenDance deepseek-flash-latest",
    model: "deepseek-flash-latest",
    baseUrl: "https://tokendance.space/gateway/v1",
    responseId: "5ffaa97e-2f77-4e17-9fdb-cd70b42943db",
    responseModel: "deepseek-flash",
    reasoningId: "533d8a6c-cf37-4b80-ad71-9283ede40608",
    encryptedContent: "5ffaa97e-2f77-4e17-9fdb-cd70b42943db-0",
    thoughtDeltas: [
      "Need compute arrival time step by step: 09:47 + 3h38 = 13:25.",
      " Then call get_weather Hangzhou.",
    ],
    message: {
      id: "6f2d027d-66e5-46bd-9ca7-799768149b3a",
      deltas: ["Arrival time: ", "**13:25**."],
    },
    callItemId: "7272c095-e071-43dd-918b-42c1ab109cfe",
    callId: "call_00_CkJLt0RDOCv0bYd7p4xf1049",
    argumentDeltas: ['{"location": ', '"Hangzhou"}'],
    repeatsCallName: false,
    usage: {
      input_tokens: 356,
      cached_tokens: 128,
      output_tokens: 171,
      reasoning_tokens: 90,
    },
  },
  {
    endpoint: "OpenRouter",
    model: "deepseek/deepseek-v4.1-flash-1214",
    baseUrl: "https://openrouter.ai/api/v1",
    responseId: "gen-1797256259-3Dbw6JKqb6QrEmdr20qU",
    responseModel: "deepseek/deepseek-v4.1-flash-1214",
    reasoningId: "rs_tmp_l0c786lg0qo",
    thoughtDeltas: [
      "Need compute arrival 09:47 + 3h38 = 13:25.",
      " Then call get_weather Hangzhou.",
    ],
    callItemId: "fc_tmp_b3e6l5bb1",
    callId: "chatcmpl-tool-9472e0f1e8cc78b4",
    argumentDeltas: ['{"location": "', 'Hangzhou"}'],
    repeatsCallName: true,
    usage: {
      input_tokens: 356,
      cached_tokens: 192,
      output_tokens: 86,
      reasoning_tokens: 38,
    },
  },
];

function deepseekReasoningTextEvents(
  capture: DeepseekReasoningTextCapture,
): unknown[] {
  const thought = capture.thoughtDeltas.join("");
  const encrypted =
    capture.encryptedContent === undefined
      ? {}
      : { encrypted_content: capture.encryptedContent };
  const reasoningItem = {
    type: "reasoning",
    id: capture.reasoningId,
    status: "in_progress",
    content: [] as unknown[],
    summary: [],
    ...encrypted,
  };
  const reasoningPart = { type: "reasoning_text", text: thought };
  const response = {
    id: capture.responseId,
    object: "response",
    model: capture.responseModel,
    status: "in_progress",
  };
  const events: unknown[] = [
    { type: "response.created", response },
    { type: "response.in_progress", response },
    {
      type: "response.output_item.added",
      item: reasoningItem,
      output_index: 0,
    },
    {
      type: "response.content_part.added",
      content_index: 0,
      item_id: capture.reasoningId,
      output_index: 0,
      part: { type: "reasoning_text", text: "" },
    },
    ...capture.thoughtDeltas.map((delta) => ({
      type: "response.reasoning_text.delta",
      content_index: 0,
      delta,
      item_id: capture.reasoningId,
      output_index: 0,
    })),
    {
      type: "response.reasoning_text.done",
      content_index: 0,
      item_id: capture.reasoningId,
      output_index: 0,
      text: thought,
    },
    {
      type: "response.content_part.done",
      content_index: 0,
      item_id: capture.reasoningId,
      output_index: 0,
      part: reasoningPart,
    },
    {
      type: "response.output_item.done",
      item: { ...reasoningItem, status: "completed", content: [reasoningPart] },
      output_index: 0,
    },
  ];

  let callIndex = 1;
  if (capture.message) {
    const { id, deltas } = capture.message;
    const text = deltas.join("");
    const messageItem = {
      type: "message",
      id,
      status: "in_progress",
      content: [] as unknown[],
      phase: "final_answer",
      role: "assistant",
    };
    const textPart = { type: "output_text", annotations: [], logprobs: [] };
    events.push(
      {
        type: "response.output_item.added",
        item: messageItem,
        output_index: 1,
      },
      {
        type: "response.content_part.added",
        content_index: 0,
        item_id: id,
        output_index: 1,
        part: { ...textPart, text: "" },
      },
      ...deltas.map((delta) => ({
        type: "response.output_text.delta",
        content_index: 0,
        delta,
        item_id: id,
        logprobs: [],
        output_index: 1,
      })),
      {
        type: "response.output_text.done",
        content_index: 0,
        item_id: id,
        logprobs: [],
        output_index: 1,
        text,
      },
      {
        type: "response.content_part.done",
        content_index: 0,
        item_id: id,
        output_index: 1,
        part: { ...textPart, text },
      },
      {
        type: "response.output_item.done",
        item: {
          ...messageItem,
          status: "completed",
          content: [{ ...textPart, text }],
          phase: "commentary",
        },
        output_index: 1,
      },
    );
    callIndex = 2;
  }

  const callArguments = capture.argumentDeltas.join("");
  const callItem = {
    type: "function_call",
    id: capture.callItemId,
    status: "in_progress",
    arguments: "",
    call_id: capture.callId,
    name: "get_weather",
  };
  events.push(
    {
      type: "response.output_item.added",
      item: callItem,
      output_index: callIndex,
    },
    ...capture.argumentDeltas.map((delta) => ({
      type: "response.function_call_arguments.delta",
      delta,
      item_id: capture.callItemId,
      output_index: callIndex,
    })),
    {
      type: "response.function_call_arguments.done",
      arguments: callArguments,
      item_id: capture.callItemId,
      output_index: callIndex,
      ...(capture.repeatsCallName ? { name: "get_weather" } : {}),
    },
    {
      type: "response.output_item.done",
      item: { ...callItem, status: "completed", arguments: callArguments },
      output_index: callIndex,
    },
    {
      type: "response.completed",
      response: {
        ...response,
        status: "completed",
        usage: {
          input_tokens: capture.usage.input_tokens,
          input_tokens_details: { cached_tokens: capture.usage.cached_tokens },
          output_tokens: capture.usage.output_tokens,
          output_tokens_details: {
            reasoning_tokens: capture.usage.reasoning_tokens,
          },
          total_tokens:
            capture.usage.input_tokens + capture.usage.output_tokens,
        },
      },
    },
  );
  return events;
}

describe.each(DEEPSEEK_REASONING_TEXT_CAPTURES)(
  "DeepSeek-V4.1-Flash-1214 reasoning_text on $endpoint",
  (capture) => {
    test("the registry row reads it with deepseek-official and replays it as reasoning_text", async () => {
      await withDebug(async () => {
        const row = listSupportedModels().find(
          (entry) =>
            entry.model === capture.model && entry.base_url === capture.baseUrl,
        )!;
        const client = new AutoLLMClient({
          model: row.model,
          apiKey: "test-key",
          clientType: row.client,
          baseUrl: row.base_url,
        });
        expect(
          (client as unknown as { _client: object })._client.constructor.name,
        ).toBe("DeepSeekOfficialClient");
        installFakeResponsesStream(
          client,
          deepseekReasoningTextEvents(capture),
        );

        const { historyMessage, modelInput } = await runTurnAndReplay(client);

        const thought = capture.thoughtDeltas.join("");
        const text = capture.message?.deltas.join("");
        const callArguments = capture.argumentDeltas.join("");
        expect(historyMessage.content_items).toEqual([
          { type: "thinking.done", thinking: thought },
          ...(text === undefined ? [] : [{ type: "text.done", text }]),
          {
            type: "tool_call.done",
            name: "get_weather",
            arguments: callArguments,
            tool_call_id: capture.callId,
          },
        ]);
        const { input_tokens, cached_tokens, output_tokens, reasoning_tokens } =
          capture.usage;
        expect(historyMessage.usage_metadata).toEqual({
          cached_tokens: textCounts(cached_tokens),
          prompt_tokens: textCounts(input_tokens - cached_tokens),
          thoughts_tokens: textCounts(reasoning_tokens),
          response_tokens: textCounts(output_tokens - reasoning_tokens),
        });
        expect(modelInput.slice(1)).toEqual([
          {
            type: "reasoning",
            summary: [],
            content: [{ type: "reasoning_text", text: thought }],
          },
          ...(text === undefined
            ? []
            : [
                {
                  type: "message",
                  role: "assistant",
                  content: [{ type: "output_text", text }],
                },
              ]),
          {
            type: "function_call",
            call_id: capture.callId,
            name: "get_weather",
            arguments: callArguments,
          },
        ]);
      });
    });
  },
);

function messageItemAddedEvent(itemId: string, phase: string): unknown {
  return {
    type: "response.output_item.added",
    item: {
      id: itemId,
      type: "message",
      role: "assistant",
      status: "in_progress",
      content: [],
      phase,
    },
  };
}

function messageTextDeltaEvent(itemId: string, text: string): unknown {
  return {
    type: "response.output_text.delta",
    item_id: itemId,
    content_index: 0,
    delta: text,
  };
}

function messageItemDoneEvent(
  itemId: string,
  phase: string,
  text: string,
): unknown {
  return {
    type: "response.output_item.done",
    item: {
      id: itemId,
      type: "message",
      role: "assistant",
      status: "completed",
      content: [{ type: "output_text", text, annotations: [] }],
      phase,
    },
  };
}

// A message item's phase is known when the item is added, so it goes out once, on an empty
// delta, and the item's done carries it. Nothing merges items after the fact: the message keeps
// one text item per message item, and the replay starts a new message only where the phase
// changes.
describe.each(RESPONSES_REASONING_CASES)(
  "Responses phase replay for $clientType",
  (testCase) => {
    test("every message item keeps its phase, and the replay splits only on a phase change", async () => {
      const client = createAutoClient(testCase);
      expect(
        (client as unknown as { _client: object })._client.constructor.name,
      ).toBe(testCase.expectedClient);
      installFakeResponsesStream(client, [
        messageItemAddedEvent("msg_1", "commentary"),
        messageTextDeltaEvent("msg_1", "I'll inspect the logs."),
        messageItemDoneEvent("msg_1", "commentary", "I'll inspect the logs."),
        messageItemAddedEvent("msg_2", "final_answer"),
        messageTextDeltaEvent("msg_2", "Root cause:"),
        messageTextDeltaEvent("msg_2", " cache invalidation race."),
        messageItemDoneEvent(
          "msg_2",
          "final_answer",
          "Root cause: cache invalidation race.",
        ),
        messageItemAddedEvent("msg_3", "final_answer"),
        messageTextDeltaEvent("msg_3", " Remediation follows."),
        messageItemDoneEvent("msg_3", "final_answer", " Remediation follows."),
        completedEvent(),
      ]);

      const { events, historyMessage, modelInput } =
        await runTurnAndReplay(client);

      const commentary = { phase: "commentary" };
      const finalAnswer = { phase: "final_answer" };
      expect(streamedItems(events)).toEqual([
        { type: "text.delta", text: "", fidelity: commentary },
        { type: "text.delta", text: "I'll inspect the logs." },
        {
          type: "text.done",
          text: "I'll inspect the logs.",
          fidelity: commentary,
        },
        { type: "text.delta", text: "", fidelity: finalAnswer },
        { type: "text.delta", text: "Root cause:" },
        { type: "text.delta", text: " cache invalidation race." },
        {
          type: "text.done",
          text: "Root cause: cache invalidation race.",
          fidelity: finalAnswer,
        },
        { type: "text.delta", text: "", fidelity: finalAnswer },
        { type: "text.delta", text: " Remediation follows." },
        {
          type: "text.done",
          text: " Remediation follows.",
          fidelity: finalAnswer,
        },
      ]);

      const doneItems = streamedItems(events).filter(
        (item) => item.type === "text.done",
      );
      expect(historyMessage.content_items).toEqual(doneItems);
      expect(client.concatUniEventsToUniMessage(events).content_items).toEqual(
        doneItems,
      );

      expect(modelInput.slice(1)).toEqual([
        {
          type: "message",
          role: "assistant",
          content: [{ type: "output_text", text: "I'll inspect the logs." }],
          phase: "commentary",
        },
        {
          type: "message",
          role: "assistant",
          content: [
            {
              type: "output_text",
              text: "Root cause: cache invalidation race.",
            },
            { type: "output_text", text: " Remediation follows." },
          ],
          phase: "final_answer",
        },
      ]);
    });
  },
);

function installFakeGenerateContentStream(
  client: AutoLLMClient,
  chunks: unknown[],
): void {
  const routedClient = (client as unknown as { _client: { _client: unknown } })
    ._client;
  routedClient._client = {
    models: { generateContentStream: async () => streamFromChunks(chunks) },
  };
}

// Vertex AI attaches a usageMetadata carrying no counts to every chunk before the last one
function generateContentChunk(parts: object[]): unknown {
  return {
    candidates: [{ content: { role: "model", parts } }],
    usageMetadata: { trafficType: "ON_DEMAND" },
  };
}

function generateContentStopChunk(parts: object[]): unknown {
  return {
    candidates: [{ content: { role: "model", parts }, finishReason: "STOP" }],
    usageMetadata: {
      promptTokenCount: 77,
      candidatesTokenCount: 87,
      thoughtsTokenCount: 377,
      trafficType: "ON_DEMAND",
    },
  };
}

function createGenerateContentClient(): AutoLLMClient {
  const client = new AutoLLMClient({
    model: "gemini-3.8-flash",
    apiKey: "test-key",
    clientType: "google-genai",
  });
  expect(
    (client as unknown as { _client: object })._client.constructor.name,
  ).toBe("GoogleGenaiClient");
  return client;
}

// generateContent carries no item identity and no end-of-item signal; the chunk shapes follow
// the Vertex AI captures of 2026-09-17 (api_captures/gemini_interactions/vertex/generate_content/).
describe("generateContent signature replay", () => {
  test("generateContent closes an item with its signature and replays it on the same part", async () => {
    const client = createGenerateContentClient();
    installFakeGenerateContentStream(client, [
      generateContentChunk([
        { text: "**Checking the weather**", thought: true },
      ]),
      generateContentChunk([{ text: "The capital" }]),
      generateContentChunk([{ text: " of China" }]),
      generateContentChunk([{ text: " is Beijing." }]),
      generateContentChunk([
        {
          functionCall: {
            name: "get_weather",
            args: { city: "Beijing" },
            id: "call_1",
          },
          thoughtSignature: "sig-1",
        },
      ]),
      generateContentStopChunk([{ text: "" }]),
    ]);

    const { events, modelInput } = await runTurnAndReplay(client);

    const fidelity = { signature: "sig-1" };
    expect(streamedItems(events)).toEqual([
      { type: "thinking.delta", thinking: "**Checking the weather**" },
      { type: "thinking.done", thinking: "**Checking the weather**" },
      { type: "text.delta", text: "The capital" },
      { type: "text.delta", text: " of China" },
      { type: "text.delta", text: " is Beijing." },
      { type: "text.done", text: "The capital of China is Beijing." },
      {
        type: "tool_call.delta",
        name: "get_weather",
        arguments: '{"city":"Beijing"}',
        tool_call_id: "call_1",
        fidelity,
      },
      {
        type: "tool_call.done",
        name: "get_weather",
        arguments: '{"city":"Beijing"}',
        tool_call_id: "call_1",
        fidelity,
      },
    ]);
    // the API reports STOP for a turn that stopped to call a tool
    expect(events[events.length - 1].finish_reason).toBe("tool_call");

    // the empty text part that ended the stream is not replayed
    expect(modelInput[1]).toEqual({
      role: "model",
      parts: [
        { text: "**Checking the weather**", thought: true },
        { text: "The capital of China is Beijing." },
        {
          functionCall: {
            id: "call_1",
            name: "get_weather",
            args: { city: "Beijing" },
          },
          thoughtSignature: "sig-1",
        },
      ],
    });
  });

  test("generateContent closes a text answer with the signature of its last empty part", async () => {
    const client = createGenerateContentClient();
    installFakeGenerateContentStream(client, [
      generateContentChunk([{ text: "The weather in Beijing" }]),
      generateContentChunk([{ text: " is sunny." }]),
      generateContentStopChunk([{ text: "", thoughtSignature: "sig-2" }]),
    ]);

    const { events, historyMessage, modelInput } =
      await runTurnAndReplay(client);

    expect(historyMessage.content_items).toEqual([
      {
        type: "text.done",
        text: "The weather in Beijing is sunny.",
        fidelity: { signature: "sig-2" },
      },
    ]);
    expect(events[events.length - 1].finish_reason).toBe("stop");
    expect(modelInput[1]).toEqual({
      role: "model",
      parts: [
        { text: "The weather in Beijing is sunny.", thoughtSignature: "sig-2" },
      ],
    });
  });
});

describe("Thinking chunks on Mistral's endpoint", () => {
  test("are read as thinking and go back as a chunk", async () => {
    // Mistral streams the thinking inside `delta.content` as content chunks and refuses a replayed
    // reasoning field; the `mistral` plugin of openai-chat reads the chunks as `reasoning_content`
    // and writes that field back as a chunk (ported from #322)
    const client = new AutoLLMClient({
      model: "magistral-medium-latest",
      apiKey: "test-key",
      baseUrl: "https://api.mistral.ai/v1",
      clientType: "openai-chat",
    });
    installFakeOpenAICompatibleStream(client, [
      deltaChunk({
        content: [
          {
            type: "thinking",
            thinking: [{ type: "text", text: "Let me think " }],
            closed: true,
          },
        ],
      }),
      deltaChunk({
        content: [
          {
            type: "thinking",
            thinking: [{ type: "text", text: "about the memo." }],
            closed: true,
          },
          { type: "text", text: "Here is" },
        ],
      }),
      deltaChunk({ content: " the memo." }),
      stopChunk(),
    ]);

    const events: UniEvent[] = [];
    for await (const event of client.streamingResponseStateful({
      message: userMessage(),
      config: {},
    })) {
      events.push(event);
    }
    assertStreamGrammar(events);
    expect(
      streamedItems(events)
        .filter((item) => item.type === "text.delta")
        .map((item) => (item as { text: string }).text)
        .join(""),
    ).toBe("Here is the memo.");
    expect(thinkingItems(client.getHistory()[1])).toEqual([
      {
        type: "thinking.done",
        thinking: "Let me think about the memo.",
        fidelity: { reasoning_field: "reasoning_content" },
      },
    ]);

    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const requests: Record<string, any>[] = [];
    const routedClient = (
      client as unknown as { _client: { _client: FakeOpenAICompatibleClient } }
    )._client;
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    routedClient._client.chat.completions.create = async (params: any) => {
      requests.push(params);
      return streamFromChunks([deltaChunk({ content: "Done." }), stopChunk()]);
    };
    const replayEvents: UniEvent[] = [];
    for await (const event of client.streamingResponseStateful({
      message: userMessage(),
      config: {},
    })) {
      replayEvents.push(event);
    }

    const replayedMessage = requests[0].messages[1];
    expect(replayedMessage).not.toHaveProperty("reasoning_content");
    expect(replayedMessage).not.toHaveProperty("reasoning");
    expect(replayedMessage.content).toEqual([
      {
        type: "thinking",
        thinking: [{ type: "text", text: "Let me think about the memo." }],
        closed: true,
      },
      { type: "text", text: "Here is the memo." },
    ]);
  });
});
