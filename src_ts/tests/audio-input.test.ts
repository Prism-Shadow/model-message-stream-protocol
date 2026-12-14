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
import { AutoLLMClient, UniMessage, UnsupportedContentError } from "../src";
import type { ClientPlugin } from "../src/plugin";

const OPENAI = "https://api.openai.com/v1";
const OPENROUTER = "https://openrouter.ai/api/v1";
// Only the bytes the clients pass through matter; none of these is a playable file.
const WAV = Buffer.from("RIFF\x24\x00\x00\x00WAVEfmt ", "latin1");

type RoutedClient = {
  constructor: { name: string };
  _plugins: ClientPlugin[];
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  transformUniMessageToModelInput(messages: UniMessage[]): any;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  transformModelOutputToUniEvent(event: any): any;
};

function routed(
  model: string,
  clientType: string,
  baseUrl: string,
): RoutedClient {
  const client = new AutoLLMClient({
    model,
    apiKey: "test-key",
    clientType,
    baseUrl,
  });
  return (client as unknown as { _client: RoutedClient })._client;
}

function audioMessage(
  mimeType: string,
  role: "user" | "assistant" = "user",
): UniMessage[] {
  return [
    {
      role,
      content_items: [
        { type: "text.done", text: "What is said in this clip?" },
        { type: "inline_data.done", data: WAV, mime_type: mimeType },
      ],
    },
  ];
}

// The request the client sends: its transform's input, completed by its plugins (MMSP-RFC-0009 §9).
async function wireInput(client: RoutedClient, messages: UniMessage[]) {
  const request = {
    input: await client.transformUniMessageToModelInput(messages),
    reasoning: {},
  };
  for (const plugin of client._plugins) {
    await plugin.onRequest({}, request);
  }
  return request.input;
}

async function refusal(
  client: RoutedClient,
  messages: UniMessage[],
): Promise<unknown> {
  try {
    await wireInput(client, messages);
  } catch (error) {
    return error;
  }
  return undefined;
}

describe("Audio input on GPT-6.3 Astra", () => {
  test("openai-official sends audio in the user message as an input_audio data URL", async () => {
    const client = routed("gpt-6.3-astra", "openai-official", OPENAI);
    expect(client.constructor.name).toBe("OpenAIOfficialClient");

    const input = await wireInput(client, audioMessage("audio/x-wav"));

    expect(input).toEqual([
      {
        type: "message",
        role: "user",
        content: [
          { type: "input_text", text: "What is said in this clip?" },
          {
            type: "input_audio",
            audio_url: `data:audio/wav;base64,${WAV.toString("base64")}`,
          },
        ],
      },
    ]);
  });

  test("OpenRouter receives the audio in its own input_audio shape", async () => {
    const client = routed(
      "openai/gpt-6.3-astra",
      "openai-responses",
      OPENROUTER,
    );
    expect(client.constructor.name).toBe("OpenaiResponsesClient");

    const wav = await wireInput(client, audioMessage("audio/wav"));
    const mp3 = await wireInput(client, audioMessage("audio/mpeg"));

    expect(wav[0].content[1]).toEqual({
      type: "input_audio",
      input_audio: { data: WAV.toString("base64"), format: "wav" },
    });
    expect(mp3[0].content[1]).toEqual({
      type: "input_audio",
      input_audio: { data: WAV.toString("base64"), format: "mp3" },
    });
  });

  test("a Responses endpoint other than OpenRouter receives OpenAI's part", async () => {
    const client = routed("gpt-6.3-astra", "openai-responses", OPENAI);

    const input = await wireInput(client, audioMessage("audio/ogg"));

    expect(input[0].content[1]).toEqual({
      type: "input_audio",
      audio_url: `data:audio/ogg;base64,${WAV.toString("base64")}`,
    });
  });

  test.each([
    ["gpt-6.2-astra", "openai-official", OPENAI, "audio/wav", "user"],
    [
      "openai/gpt-6.2-astra",
      "openai-responses",
      OPENROUTER,
      "audio/wav",
      "user",
    ],
    ["gpt-6.3-astra", "openai-official", OPENAI, "audio/pcm", "user"],
    ["gpt-6.3-astra", "openai-official", OPENAI, "audio/wav", "assistant"],
    [
      "openai/gpt-6.3-astra",
      "openai-responses",
      OPENROUTER,
      "audio/ogg",
      "user",
    ],
    [
      "openai/gpt-6.3-astra",
      "openai-responses",
      OPENROUTER,
      "audio/wav",
      "assistant",
    ],
  ] as const)(
    "%s on %s refuses %s in a %s message before anything is sent",
    async (model, clientType, baseUrl, mimeType, role) => {
      const client = routed(model, clientType, baseUrl);

      const error = await refusal(client, audioMessage(mimeType, role));

      expect(error).toBeInstanceOf(UnsupportedContentError);
      expect(error).toEqual(
        expect.objectContaining({ itemType: "inline_data" }),
      );
    },
  );

  test.each([
    ["gpt-6.3-astra", "openai-official"],
    ["openai/gpt-6.3-astra", "openai-responses"],
  ] as const)(
    "%s on %s counts the audio tokens a server reports apart from the text",
    (model, clientType) => {
      const client = routed(model, clientType, OPENAI);

      const event = client.transformModelOutputToUniEvent({
        type: "response.completed",
        response: {
          status: "completed",
          usage: {
            input_tokens: 1500,
            output_tokens: 40,
            input_tokens_details: { cached_tokens: 100, audio_tokens: 1200 },
            output_tokens_details: { reasoning_tokens: 10 },
          },
        },
      });

      expect(event.usage_metadata.prompt_tokens).toEqual({
        text: 200,
        image: 0,
        video: 0,
        audio: 1200,
        tool: 0,
      });
      expect(event.usage_metadata.cached_tokens.text).toBe(100);
    },
  );
});
