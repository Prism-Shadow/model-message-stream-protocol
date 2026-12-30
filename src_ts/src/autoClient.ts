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

import { LLMClient } from "./baseClient";
import {
  COMPATIBLE_CLIENT_TYPES,
  OFFICIAL_CLIENT_TYPES,
  clientTypeForModel,
  routedClientType,
} from "./credentials";
import {
  RoutingError,
  UnknownEventError,
  UnsupportedOperationError,
} from "./errors";
import { UniConfig, UniEvent, UniMessage } from "./types";

type LLMClientConstructor = new (options: {
  model: string;
  apiKey?: string;
  baseUrl?: string | null;
  defaultHeaders?: Record<string, string>;
}) => LLMClient;

function clientTypes(): string {
  return (
    `official clients: ${OFFICIAL_CLIENT_TYPES.join(", ")}; ` +
    `compatible clients: ${COMPATIBLE_CLIENT_TYPES.join(", ")}`
  );
}

/* eslint-disable @typescript-eslint/no-require-imports */
/**
 * The client class of a client type routedClientType returns.
 *
 * Each client brings its provider's SDK, so a client's module is loaded when a model of its type
 * is first used: importing this package to read the registry loads none of them.
 *
 * @param clientType - A canonical client type
 * @param model - The model id the client is created for, carried by the error
 */
function clientClass(clientType: string, model: string): LLMClientConstructor {
  switch (clientType) {
    case "openai-official":
      return (
        require("./openai_official") as typeof import("./openai_official")
      ).OpenAIOfficialClient;
    case "anthropic-official":
      return (
        require("./anthropic_official") as typeof import("./anthropic_official")
      ).AnthropicOfficialClient;
    case "google-official":
      return (
        require("./google_official") as typeof import("./google_official")
      ).GoogleOfficialClient;
    case "zai-official":
      return (require("./zai_official") as typeof import("./zai_official"))
        .ZAIOfficialClient;
    case "moonshot-official":
      return (
        require("./moonshot_official") as typeof import("./moonshot_official")
      ).MoonshotOfficialClient;
    case "deepseek-official":
      return (
        require("./deepseek_official") as typeof import("./deepseek_official")
      ).DeepSeekOfficialClient;
    case "minimax-official":
      return (
        require("./minimax_official") as typeof import("./minimax_official")
      ).MiniMaxOfficialClient;
    case "jina-webtool":
      return (require("./jina_webtool") as typeof import("./jina_webtool"))
        .JinaWebtoolClient;
    case "openai-responses":
      return (
        require("./openai_responses") as typeof import("./openai_responses")
      ).OpenaiResponsesClient;
    case "openai-chat":
      return (require("./openai_chat") as typeof import("./openai_chat"))
        .OpenaiChatClient;
    case "openai-chat-vllm-adapter":
      return (
        require("./openai_chat_vllm_adapter") as typeof import("./openai_chat_vllm_adapter")
      ).OpenaiChatVllmAdapterClient;
    case "openai-embedding":
      return (
        require("./openai_embedding") as typeof import("./openai_embedding")
      ).OpenaiEmbeddingClient;
    case "openai-image":
      return (require("./openai_image") as typeof import("./openai_image"))
        .OpenaiImageClient;
    case "openai-speech":
      return (require("./openai_speech") as typeof import("./openai_speech"))
        .OpenaiSpeechClient;
    case "openai-transcription":
      return (
        require("./openai_transcription") as typeof import("./openai_transcription")
      ).OpenaiTranscriptionClient;
    case "ant-messages":
      return (require("./ant_messages") as typeof import("./ant_messages"))
        .AntMessagesClient;
    case "google-genai":
      return (require("./google_genai") as typeof import("./google_genai"))
        .GoogleGenaiClient;
    case "deepseek-webtool":
      return (
        require("./deepseek_webtool") as typeof import("./deepseek_webtool")
      ).DeepSeekWebtoolClient;
    case "deepseek-speech":
      return (
        require("./deepseek_speech") as typeof import("./deepseek_speech")
      ).DeepSeekSpeechClient;
    case "deepseek-transcription":
      return (
        require("./deepseek_transcription") as typeof import("./deepseek_transcription")
      ).DeepSeekTranscriptionClient;
    case "dashscope-video":
      return (
        require("./dashscope_video") as typeof import("./dashscope_video")
      ).DashscopeVideoClient;
    case "mmsp":
      return (require("./mmsp") as typeof import("./mmsp")).MmspClient;
    default:
      throw new RoutingError({
        model,
        clientType,
        message: `No client class for client type ${clientType}.`,
      });
  }
}
/* eslint-enable @typescript-eslint/no-require-imports */

/**
 * The one client to call: it creates the client a client type names and forwards to it.
 *
 * A client type is one of OFFICIAL_CLIENT_TYPES or COMPATIBLE_CLIENT_TYPES, given as
 * `clientType` or as the CLIENT_TYPE environment variable. Without one, the family the model
 * id begins with names its official client: `gpt-` routes to `openai-official`, `claude-` to
 * `anthropic-official`, and so on. A model id of no known family throws, and asks for a
 * client type.
 *
 * This client is stateful - it knows the model name at initialization and maintains
 * conversation history for that specific model.
 */
export class AutoLLMClient extends LLMClient {
  private _client: LLMClient;
  // the official client the model id's family names, whose ids a deduced client lists
  private _family: string | null;
  // a client named explicitly speaks for whatever its endpoint serves (see listModels)
  private _named: boolean;

  /**
   * Initialize AutoLLMClient with a model and, unless the model id names it, a client type.
   *
   * @param options - Configuration object with model, apiKey, baseUrl, clientType and defaultHeaders,
   *   and onUnknownEvent, called without MMSP_DEBUG with an unraised UnknownEventError for every
   *   event the client skips because it does not recognize it (MMSP-RFC-0013)
   */
  constructor(options: {
    model: string;
    apiKey?: string;
    baseUrl?: string | null;
    clientType?: string | null;
    defaultHeaders?: Record<string, string>;
    onUnknownEvent?: (report: UnknownEventError) => void;
  }) {
    super();
    const named = options.clientType || process.env.CLIENT_TYPE;
    const clientType = routedClientType(options.model, named);
    if (clientType === null) {
      throw new RoutingError({
        model: options.model,
        clientType: named || null,
        message: named
          ? `Unknown client type ${JSON.stringify(named)}. Pass one of the ${clientTypes()}.`
          : `No client for model ${JSON.stringify(options.model)}: its family is not known. ` +
            `Pass clientType, one of the ${clientTypes()}.`,
      });
    }
    this._family = clientTypeForModel(options.model);
    this._named = Boolean(named);
    const ClientClass = clientClass(clientType, options.model);
    this._client = new ClientClass({
      model: options.model,
      apiKey: options.apiKey,
      baseUrl: options.baseUrl,
      defaultHeaders: options.defaultHeaders,
    });
    this._client._onUnknownEvent = options.onUnknownEvent;
  }

  /**
   * Delegate to underlying client's transformUniConfigToModelConfig.
   */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  transformUniConfigToModelConfig(config: UniConfig): any {
    return this._client.transformUniConfigToModelConfig(config);
  }

  /**
   * Delegate to underlying client's transformUniMessageToModelInput.
   */
  /* eslint-disable @typescript-eslint/no-explicit-any */
  transformUniMessageToModelInput(
    messages: UniMessage[],
    signal?: AbortSignal,
  ): any {
    return this._client.transformUniMessageToModelInput(messages, signal);
  }
  /* eslint-enable @typescript-eslint/no-explicit-any */

  /**
   * Delegate to underlying client's transformModelOutputToUniEvent.
   */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  transformModelOutputToUniEvent(modelOutput: any): UniEvent {
    return this._client.transformModelOutputToUniEvent(modelOutput);
  }

  /**
   * Not implemented - use streamingResponse instead.
   */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any, require-yield
  async *_streamingResponseInternal(_options: any): AsyncGenerator<UniEvent> {
    throw new UnsupportedOperationError({
      client: "AutoLLMClient",
      operation: "_streamingResponseInternal",
      message: "Please use streamingResponse instead.",
    });
  }

  /**
   * Route to underlying client's streamingResponse.
   */
  async *streamingResponse(options: {
    messages: UniMessage[];
    config: UniConfig;
    signal?: AbortSignal;
  }): AsyncGenerator<UniEvent> {
    for await (const event of this._client.streamingResponse({
      messages: options.messages,
      config: options.config,
      signal: options.signal,
    })) {
      yield event;
    }
  }

  /**
   * Route to underlying client's streamingResponseStateful.
   */
  async *streamingResponseStateful(options: {
    message: UniMessage;
    config: UniConfig;
    signal?: AbortSignal;
  }): AsyncGenerator<UniEvent> {
    for await (const event of this._client.streamingResponseStateful({
      message: options.message,
      config: options.config,
      signal: options.signal,
    })) {
      yield event;
    }
  }

  /**
   * Clear history in the underlying client.
   */
  clearHistory(): void {
    this._client.clearHistory();
  }

  /**
   * Get history from the underlying client.
   */
  getHistory(): UniMessage[] {
    return this._client.getHistory();
  }

  /**
   * Set history in the underlying client.
   */
  setHistory(history: UniMessage[]): void {
    this._client.setHistory(history);
  }

  /**
   * List the model ids the endpoint serves that this client can be used for.
   *
   * A client named by its type speaks for whatever the endpoint serves, so its listing is
   * returned whole. A client deduced from a model id serves the ids that deduce to it as well,
   * so a gateway fronting many vendors is filtered down to that client's own models.
   *
   * @returns The model ids, in the order the endpoint returned them.
   */
  async listModels(): Promise<string[]> {
    const modelIds = await this._client.listModels();
    if (this._named) {
      return modelIds;
    }
    return modelIds.filter(
      (modelId) => clientTypeForModel(modelId) === this._family,
    );
  }
}
