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
import { AutoLLMClient, InvalidMessageError, UniMessage } from "../src";

interface MessageOrderCase {
  expectedClient: string;
  model: string;
  clientType?: string;
  protocol: "responses" | "messages" | "gemini" | "generate_content" | "chat";
  expected: string[];
}

// A turn where the model thought, spoke, and then called a tool. Every protocol that can
// express the order has to keep it: an assistant message placed after the function call it
// preceded is what DeepSeek answers with "No tool output found for tool call".
const RESPONSES_ORDER = [
  "message:user",
  "reasoning",
  "message:assistant",
  "function_call",
  "function_call_output",
];
const MESSAGES_ORDER = [
  "user:text",
  "assistant:thinking,text,tool_use",
  "user:tool_result",
];
// the Interactions API sends every item as a step of its own kind, a thought first in its turn
const GEMINI_ORDER = [
  "user_input",
  "thought",
  "model_output",
  "function_call",
  "function_result",
];
const GENERATE_CONTENT_ORDER = [
  "user:text",
  "model:thinking,text,function_call",
  "user:function_response",
];
// Chat Completions has no interleaving to keep: the text lands in content, the call in
// tool_calls of the same message, and the thinking in its own reasoning field.
const CHAT_ORDER = [
  "user:text",
  "assistant:text,tool_calls,thinking",
  "tool:call_1",
];

const MESSAGE_ORDER_CASES: MessageOrderCase[] = [
  {
    expectedClient: "OpenAIOfficialClient",
    model: "gpt-5.6",
    protocol: "responses",
    expected: RESPONSES_ORDER,
  },
  {
    expectedClient: "OpenaiResponsesClient",
    model: "gpt-5.6",
    clientType: "openai-responses",
    protocol: "responses",
    expected: RESPONSES_ORDER,
  },
  {
    expectedClient: "DeepSeekOfficialClient",
    model: "deepseek-v4",
    clientType: "deepseek-official",
    protocol: "responses",
    expected: RESPONSES_ORDER,
  },
  {
    expectedClient: "MiniMaxOfficialClient",
    model: "MiniMax-M3",
    clientType: "minimax-official",
    protocol: "responses",
    expected: RESPONSES_ORDER,
  },
  {
    expectedClient: "AnthropicOfficialClient",
    model: "claude-sonnet-5",
    protocol: "messages",
    expected: MESSAGES_ORDER,
  },
  {
    expectedClient: "AntMessagesClient",
    model: "claude-sonnet-5",
    clientType: "ant-messages",
    protocol: "messages",
    expected: MESSAGES_ORDER,
  },
  {
    expectedClient: "GoogleOfficialClient",
    model: "gemini-3.8-flash",
    protocol: "gemini",
    expected: GEMINI_ORDER,
  },
  {
    expectedClient: "GoogleGenaiClient",
    model: "gemini-3.8-flash",
    clientType: "google-genai",
    protocol: "generate_content",
    expected: GENERATE_CONTENT_ORDER,
  },
  {
    expectedClient: "OpenaiChatClient",
    model: "gpt-5.6",
    clientType: "openai-chat",
    protocol: "chat",
    expected: CHAT_ORDER,
  },
  {
    expectedClient: "ZAIOfficialClient",
    model: "glm-5.3",
    protocol: "chat",
    expected: CHAT_ORDER,
  },
  {
    expectedClient: "MoonshotOfficialClient",
    model: "kimi-k3",
    protocol: "chat",
    expected: CHAT_ORDER,
  },
];

function messagesFor(): UniMessage[] {
  return [
    {
      role: "user",
      content_items: [
        { type: "text.done", text: "What is the weather in Paris?" },
      ],
    },
    {
      role: "assistant",
      content_items: [
        {
          type: "thinking.done",
          thinking: "I should call the tool.",
          fidelity: { signature: "sig-1" },
        },
        { type: "text.done", text: "Let me check that for you." },
        {
          type: "tool_call.done",
          name: "get_weather",
          arguments: '{"city": "Paris"}',
          tool_call_id: "call_1",
        },
      ],
    },
    {
      role: "user",
      content_items: [
        {
          type: "tool_result.done",
          text: "20 degrees.",
          tool_call_id: "call_1",
        },
      ],
    },
  ];
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
function signature(testCase: MessageOrderCase, modelInput: any[]): string[] {
  if (testCase.protocol === "responses") {
    return modelInput.map((item) => {
      // every Responses client sends a turn as a typed message item, and an item carrying
      // no type at all is a message too; both are labelled by role, so one order fits
      // every client
      if (!item.type || item.type === "message") {
        return `message:${item.role}`;
      }

      return item.type;
    });
  }

  if (testCase.protocol === "messages") {
    return modelInput.map(
      (message) =>
        `${message.role}:` +
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        message.content.map((block: any) => block.type).join(","),
    );
  }

  if (testCase.protocol === "gemini") {
    return modelInput.map((step) => step.type);
  }

  if (testCase.protocol === "generate_content") {
    return modelInput.map((content) => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const kinds = content.parts.map((part: any) => {
        if (part.functionCall) return "function_call";
        if (part.functionResponse) return "function_response";
        if (part.thought) return "thinking";
        return "text";
      });
      return `${content.role}:${kinds.join(",")}`;
    });
  }

  return modelInput.map((message) => {
    if (message.role === "tool") {
      return `tool:${message.tool_call_id}`;
    }

    const kinds: string[] = [];
    if (message.content) kinds.push("text");
    if (message.tool_calls) kinds.push("tool_calls");
    if (message.reasoning_content || message.reasoning) kinds.push("thinking");
    return `${message.role}:${kinds.join(",")}`;
  });
}

interface RoutedClient {
  constructor: { name: string };
  transformUniMessageToModelInput(
    messages: UniMessage[],
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
  ): Promise<any[]> | any[];
}

function routedClient(model: string, clientType?: string): RoutedClient {
  const client = new AutoLLMClient({ model, apiKey: "test-key", clientType });
  return (client as unknown as { _client: RoutedClient })._client;
}

describe.each(MESSAGE_ORDER_CASES)(
  "Message transform order for $expectedClient",
  (testCase) => {
    test("keeps the order of the content items", async () => {
      const client = routedClient(testCase.model, testCase.clientType);
      expect(client.constructor.name).toBe(testCase.expectedClient);

      const modelInput =
        await client.transformUniMessageToModelInput(messagesFor());

      expect(signature(testCase, modelInput)).toEqual(testCase.expected);

      // every Responses, Chat Completions, Interactions and generateContent client sends a
      // text-only tool result as a plain string rather than a one-part content list; the
      // messages protocol has no such position
      if (testCase.protocol === "responses") {
        expect(modelInput[4].output).toBe("20 degrees.");
      } else if (testCase.protocol === "chat") {
        expect(modelInput[2].content).toBe("20 degrees.");
      } else if (testCase.protocol === "gemini") {
        expect(modelInput[4].result).toBe("20 degrees.");
      } else if (testCase.protocol === "generate_content") {
        expect(modelInput[2].parts[0].functionResponse.response.result).toBe(
          "20 degrees.",
        );
      }
    });

    test.each(["nothing", "signed thinking alone", "unsigned thinking alone"])(
      "raises InvalidMessageError for a message of %s",
      async (contents) => {
        const client = routedClient(testCase.model, testCase.clientType);
        const thinking = {
          type: "thinking.done" as const,
          thinking: "I should answer.",
        };
        const contentItems: Record<string, UniMessage["content_items"]> = {
          nothing: [],
          "signed thinking alone": [
            { ...thinking, fidelity: { signature: "sig-1" } },
          ],
          "unsigned thinking alone": [thinking],
        };
        const messages: UniMessage[] = [
          {
            role: "user",
            content_items: [{ type: "text.done", text: "Hello." }],
          },
          { role: "assistant", content_items: contentItems[contents] },
          {
            role: "user",
            content_items: [{ type: "text.done", text: "And now?" }],
          },
        ];

        // never dropped and never sent empty: a turn of thinking alone is no turn a provider
        // takes back
        const error = await (async () =>
          client.transformUniMessageToModelInput(messages))().catch(
          (caught) => caught,
        );

        expect(error).toBeInstanceOf(InvalidMessageError);
        expect(error).toMatchObject({
          client: testCase.expectedClient,
          messageIndex: 1,
        });
        expect(error.message).toMatch(
          new RegExp(
            `^message 1 has nothing ${testCase.expectedClient} can send`,
          ),
        );
      },
    );

    test.each([
      ["no_tool_call_id", "tool_result"],
      ["unknown_item", "audio_url.done"],
    ])(
      "a message that cannot be sent as it is raises InvalidMessageError (%s)",
      async (_label, itemType) => {
        const client = routedClient(testCase.model, testCase.clientType);
        const messages = messagesFor();
        if (itemType === "tool_result") {
          delete (messages[2].content_items[0] as { tool_call_id?: string })
            .tool_call_id;
        } else {
          messages[0].content_items.push({
            type: itemType,
            audio_url: "https://example.com/a.wav",
          } as unknown as UniMessage["content_items"][number]);
        }

        let refusal: unknown;
        try {
          await client.transformUniMessageToModelInput(messages);
        } catch (error) {
          refusal = error;
        }
        expect(refusal).toBeInstanceOf(InvalidMessageError);
        expect(refusal).toBeInstanceOf(Error);
        expect(refusal).toMatchObject({
          client: testCase.expectedClient,
          itemType,
        });
      },
    );
  },
);

describe("Message transform shape for GoogleOfficialClient", () => {
  test.each([
    ["gemini-helium", "video/mp4", { processing: "static" }],
    ["gemini-helium", "image/png", {}],
    ["gemini-4-hydrogen", "video/mp4", {}],
  ] as const)(
    "%s prepares %s for stateless replay",
    async (model, mime, options) => {
      const client = routedClient(model);
      const steps = await client.transformUniMessageToModelInput([
        {
          role: "user",
          content_items: [
            {
              type: "inline_data.done",
              data: Buffer.from("abc"),
              mime_type: mime,
            },
          ],
        },
      ]);
      expect(steps[0].content).toStrictEqual([
        { type: mime.split("/")[0], data: "YWJj", mime_type: mime, ...options },
      ]);
    },
  );

  test("sends an image-only tool result without an empty text block", async () => {
    const client = routedClient("gemini-3.8-flash");
    expect(client.constructor.name).toBe("GoogleOfficialClient");
    const messages = messagesFor();
    messages[2].content_items = [
      {
        type: "tool_result.done",
        text: "",
        images: ["data:image/png;base64,iVBORw0KGgo="],
        tool_call_id: "call_1",
      },
    ];

    const modelInput = await client.transformUniMessageToModelInput(messages);
    // an empty text block is rejected with a 400, while a result of images alone is accepted
    expect(modelInput[4].result).toEqual([
      { type: "image", data: "iVBORw0KGgo=", mime_type: "image/png" },
    ]);
  });
});

describe("Message transform shape for GoogleGenaiClient", () => {
  test("moves a thought signature onto the first function call", async () => {
    const client = routedClient("gemini-3.8-flash", "google-genai");
    expect(client.constructor.name).toBe("GoogleGenaiClient");

    const modelInput =
      await client.transformUniMessageToModelInput(messagesFor());
    // generateContent validates the signature on the first function call of a turn, where the
    // Interactions API records it on the turn's thought
    expect(modelInput[1].parts).toEqual([
      { text: "I should call the tool.", thought: true },
      { text: "Let me check that for you." },
      {
        functionCall: {
          id: "call_1",
          name: "get_weather",
          args: { city: "Paris" },
        },
        thoughtSignature: "sig-1",
      },
    ]);
  });

  test("splits function responses into contents of their own", async () => {
    const client = routedClient("gemini-3.8-flash", "google-genai");
    const messages = messagesFor();
    messages[2].content_items = [
      { type: "text.done", text: "Here is the weather." },
      {
        type: "tool_result.done",
        text: "20 degrees.",
        tool_call_id: "call_1",
      },
    ];

    const modelInput = await client.transformUniMessageToModelInput(messages);
    // Vertex AI rejects a content mixing function responses with other parts
    expect(modelInput.slice(2)).toEqual([
      { role: "user", parts: [{ text: "Here is the weather." }] },
      {
        role: "user",
        parts: [
          {
            functionResponse: {
              id: "call_1",
              name: "get_weather",
              response: { result: "20 degrees." },
            },
          },
        ],
      },
    ]);
  });

  test("keeps the signature of a thought image on its own part", async () => {
    const client = routedClient("gemini-3.1-flash-image", "google-genai");

    const modelInput = await client.transformUniMessageToModelInput([
      {
        role: "user",
        content_items: [{ type: "text.done", text: "Draw a cat." }],
      },
      {
        role: "assistant",
        content_items: [
          {
            type: "inline_thinking.done",
            data: Buffer.from("draft"),
            mime_type: "image/png",
            fidelity: { signature: "sig-1" },
          },
          {
            type: "inline_data.done",
            data: Buffer.from("image"),
            mime_type: "image/png",
          },
        ],
      },
    ]);
    expect(modelInput[1].parts).toEqual([
      {
        inlineData: {
          mimeType: "image/png",
          data: Buffer.from("draft").toString("base64"),
        },
        thought: true,
        thoughtSignature: "sig-1",
      },
      {
        inlineData: {
          mimeType: "image/png",
          data: Buffer.from("image").toString("base64"),
        },
      },
    ]);
  });
});

// The generic client and the three routed ones share the replayed shape, so the cases are
// the Responses rows of the order suite.
const RESPONSES_SHAPE_CASES = MESSAGE_ORDER_CASES.filter(
  (testCase) => testCase.protocol === "responses",
);

describe.each(RESPONSES_SHAPE_CASES)(
  "Message transform shape for $expectedClient",
  (testCase) => {
    test("replays every turn as a message item", async () => {
      const client = routedClient(testCase.model, testCase.clientType);
      expect(client.constructor.name).toBe(testCase.expectedClient);

      const modelInput = await client.transformUniMessageToModelInput([
        {
          role: "user",
          content_items: [{ type: "text.done", text: "Hello." }],
        },
        {
          role: "assistant",
          content_items: [{ type: "text.done", text: "Hi there." }],
        },
        {
          role: "user",
          content_items: [{ type: "text.done", text: "And now?" }],
        },
      ]);

      // every turn is a typed message item — the EasyInputMessage shape, which a vLLM-style
      // Responses server requires for the replayed assistant turn and takes for a user turn
      // too. Every client on this protocol emits input_text for a user part and output_text
      // for an assistant one.
      expect(modelInput).toEqual([
        {
          type: "message",
          role: "user",
          content: [{ type: "input_text", text: "Hello." }],
        },
        {
          type: "message",
          role: "assistant",
          content: [{ type: "output_text", text: "Hi there." }],
        },
        {
          type: "message",
          role: "user",
          content: [{ type: "input_text", text: "And now?" }],
        },
      ]);
      for (const item of modelInput) {
        expect(Object.keys(item).sort()).toEqual(["content", "role", "type"]);
      }
    });
  },
);
