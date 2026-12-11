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

import OpenAI from "openai";
import type {
  ResponseCreateParamsStreaming,
  ResponseStreamEvent,
} from "openai/resources/responses/responses";
import { LLMClient } from "../baseClient";
import { CLIENT_CREDENTIALS } from "../credentials";
import {
  ApiKeyRequiredError,
  InvalidMessageError,
  UnknownEventError,
  UnsupportedParameterError,
} from "../errors";
import {
  EventContentItem,
  EventType,
  FinishReason,
  PromptCaching,
  ThinkingLevel,
  ToolChoice,
  UniConfig,
  UniEvent,
  UniMessage,
  UsageMetadata,
} from "../types";
import {
  isDebugEnabled,
  openaiClientOptions,
  promptCacheKey,
  resolveCredentials,
} from "../utils";

type MiniMaxReasoningEffort =
  | "none"
  | "low"
  | "medium"
  | "high"
  | "xhigh"
  | "max";

/** MiniMax M-series (M4, M3.1-Flash, M3) client using MiniMax's Responses API. */
export class MiniMaxOfficialClient extends LLMClient {
  protected _model: string;
  private _client: OpenAI;

  constructor(options: {
    model: string;
    apiKey?: string;
    baseUrl?: string | null;
    defaultHeaders?: Record<string, string>;
  }) {
    super();
    this._model = options.model;
    const { apiKey, baseUrl } = resolveCredentials(
      this.constructor.name,
      "minimax-official",
      options,
    );
    // The wrapped OpenAI SDK falls back to OPENAI_API_KEY when handed undefined, which would send
    // an OpenAI credential to the MiniMax host, so fail loudly instead.
    if (!apiKey) {
      throw new ApiKeyRequiredError({
        client: this.constructor.name,
        clientType: "minimax-official",
        baseUrl: null,
      });
    }
    this._client = new OpenAI({
      apiKey,
      baseURL: baseUrl || CLIENT_CREDENTIALS["minimax-official"].defaultBaseUrl,
      ...openaiClientOptions("minimax-official", {
        baseUrl: options.baseUrl,
        apiKey,
        defaultHeaders: options.defaultHeaders,
      }),
    });
  }

  private _convertThinkingLevelToEffort(
    thinkingLevel: ThinkingLevel,
  ): MiniMaxReasoningEffort {
    let mapping: Record<ThinkingLevel, MiniMaxReasoningEffort>;
    const model = this._model.toLowerCase();
    if (model.includes("minimax-m3") && !model.includes("minimax-m3.")) {
      // Older MiniMax-M3 (3.0) accepts "none" and stops at "high".
      mapping = {
        [ThinkingLevel.NONE]: "none",
        [ThinkingLevel.LOW]: "low",
        [ThinkingLevel.MEDIUM]: "medium",
        [ThinkingLevel.HIGH]: "high",
        [ThinkingLevel.XHIGH]: "high",
        [ThinkingLevel.MAX]: "high",
      };
    } else {
      // M3.1-Flash and M4 always reason and tune their depth from low to max; "none" is a 400
      // (verified live 2026-10-19 and 2026-12-09: "requires adaptive thinking; ...
      // reasoning.effort=none is not allowed (2013)"), so NONE degrades to the lowest effort. A
      // new generation inherits this, and M2.x take it too: they always reason and accept low,
      // xhigh and max (MiniMax-M2.7 verified live 2026-11-19).
      mapping = {
        [ThinkingLevel.NONE]: "low",
        [ThinkingLevel.LOW]: "low",
        [ThinkingLevel.MEDIUM]: "medium",
        [ThinkingLevel.HIGH]: "high",
        [ThinkingLevel.XHIGH]: "xhigh",
        [ThinkingLevel.MAX]: "max",
      };
    }
    return mapping[thinkingLevel];
  }

  private _convertToolChoice(toolChoice: ToolChoice): "auto" | "none" {
    const model = this._model.toLowerCase();
    if (toolChoice === "none" && ["m3.1", "minimax-m4"].some((version) => model.includes(version))) {
      // M3.1-Flash and M4 echo "none" back and call the tools anyway (verified live 2026-10-19
      // and 2026-12-09).
      throw new UnsupportedParameterError({
        client: this.constructor.name,
        parameter: "tool_choice",
        message: `${this._model} does not support tool_choice 'none'.`,
      });
    }
    if (toolChoice === "auto" || toolChoice === "none") {
      return toolChoice;
    }
    throw new UnsupportedParameterError({
      client: this.constructor.name,
      parameter: "tool_choice",
      message:
        "MiniMax Responses API does not support required or named tool selection.",
    });
  }

  /**
   * Transform universal configuration to MiniMax's Responses API payload.
   */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  transformUniConfigToModelConfig(config: UniConfig): any {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const minimaxConfig: any = { model: this._model, store: false };

    if (config.system_prompt !== undefined) {
      minimaxConfig.instructions = config.system_prompt;
    }
    if (config.max_tokens !== undefined) {
      minimaxConfig.max_output_tokens = config.max_tokens;
    }
    if (config.temperature !== undefined) {
      // Written as a positive range test so NaN is rejected too: every `<`/`>` comparison against
      // NaN is false, which would let it through to the provider as a null temperature.
      if (!(config.temperature >= 0 && config.temperature <= 1)) {
        throw new UnsupportedParameterError({
          client: this.constructor.name,
          parameter: "temperature",
          message:
            "MiniMax Responses API does not support temperatures outside the range 0 to 1.",
        });
      }
      minimaxConfig.temperature = config.temperature;
    }
    if (config.thinking_level !== undefined) {
      minimaxConfig.reasoning = {
        effort: this._convertThinkingLevelToEffort(config.thinking_level),
      };
    }
    if (config.tools !== undefined) {
      minimaxConfig.tools = config.tools.map((tool) => ({
        type: "function",
        ...tool,
      }));
    }
    if (config.tool_choice !== undefined) {
      minimaxConfig.tool_choice = this._convertToolChoice(config.tool_choice);
    }
    if (config.fast_mode) {
      const model = this._model.toLowerCase();
      if (["m3.1", "minimax-m4"].some((version) => model.includes(version))) {
        // M3.1-Flash and M4 ignore service_tier: a priority request runs at the standard tier
        // and answers service_tier null (verified live 2026-10-19 and 2026-12-09).
        throw new UnsupportedParameterError({
          client: this.constructor.name,
          parameter: "fast_mode",
          message: `${this._model} does not support the priority service tier.`,
        });
      }
      minimaxConfig.service_tier = "priority";
    }

    if (config.prompt_caching === PromptCaching.DISABLE) {
      throw new UnsupportedParameterError({
        client: this.constructor.name,
        parameter: "prompt_caching",
        message:
          "MiniMax Responses API does not support disabling its automatic prompt cache.",
      });
    }
    if (config.prompt_caching === PromptCaching.ENHANCE) {
      throw new UnsupportedParameterError({
        client: this.constructor.name,
        parameter: "prompt_caching",
        message:
          "MiniMax Responses API does not support enhancing its automatic prompt cache.",
      });
    }

    if (config.session_id) {
      minimaxConfig.prompt_cache_key = promptCacheKey(config.session_id);
    }

    return minimaxConfig;
  }

  /**
   * Transform universal messages to MiniMax Responses input items.
   */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  transformUniMessageToModelInput(messages: UniMessage[]): any[] {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const inputList: any[] = [];

    for (const [messageIndex, message] of messages.entries()) {
      const messageStart = inputList.length;
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      let contentItems: any[] = [];

      for (const item of message.content_items) {
        // anything that is not message content becomes an input item of its own, so the
        // text collected so far is flushed first to keep the order the model produced
        if (
          item.type !== "text.done" &&
          item.type !== "image_url.done" &&
          contentItems.length > 0
        ) {
          // Every turn goes back as a typed message item — the Responses API's EasyInputMessage
          // shape, where type "message" is valid for any role. A vLLM-style Responses server
          // answers a bare { role: "assistant", content: [...] } item with a 400 on the turn that
          // replays it and takes the typed form for every role; OpenAI, DeepSeek and MiniMax accept
          // either shape. Nothing beyond that minimal shape goes out: an id or a status the server
          // never sent would be an invention.
          inputList.push({
            type: "message",
            role: message.role,
            content: contentItems,
          });
          contentItems = [];
        }

        if (item.type === "text.done") {
          contentItems.push({
            type: message.role === "user" ? "input_text" : "output_text",
            text: item.text,
          });
        } else if (item.type === "image_url.done") {
          contentItems.push({ type: "input_image", image_url: item.image_url });
        } else if (item.type === "thinking.done") {
          // MiniMax accepts a reasoning item rebuilt from the thinking text alone, so no fidelity
          // is recorded for it.
          inputList.push({
            type: "reasoning",
            content: item.thinking
              ? [{ type: "reasoning_text", text: item.thinking }]
              : [],
          });
        } else if (item.type === "tool_call.done") {
          inputList.push({
            type: "function_call",
            call_id: item.tool_call_id,
            name: item.name,
            arguments: item.arguments,
          });
        } else if (item.type === "tool_result.done") {
          if (item.tool_call_id === undefined) {
            throw new InvalidMessageError({
              client: this.constructor.name,
              message: "tool_call_id is required for tool result.",
              itemType: "tool_result",
            });
          }
          // eslint-disable-next-line @typescript-eslint/no-explicit-any
          let output: any = item.text;
          if (item.images?.length) {
            output = [{ type: "input_text", text: item.text }];
            for (const imageUrl of item.images) {
              output.push({ type: "input_image", image_url: imageUrl });
            }
          }
          inputList.push({
            type: "function_call_output",
            call_id: item.tool_call_id,
            output,
          });
        } else {
          throw new InvalidMessageError({
            client: this.constructor.name,
            message: `Unknown item: ${JSON.stringify(item)}`,
            itemType: (item as { type: string }).type,
          });
        }
      }

      if (contentItems.length > 0) {
        inputList.push({
          type: "message",
          role: message.role,
          content: contentItems,
        });
      }

      if (
        inputList
          .slice(messageStart)
          .every((entry) => entry.type === "reasoning")
      ) {
        throw new InvalidMessageError({
          client: this.constructor.name,
          message: `message ${messageIndex} has nothing ${this.constructor.name} can send`,
          messageIndex,
        });
      }
    }

    return inputList;
  }

  /**
   * Transform one MiniMax stream event into a universal event, identifying items by output item id.
   */
  transformModelOutputToUniEvent(modelOutput: ResponseStreamEvent): UniEvent {
    let eventType: EventType = "delta";
    const contentItems: EventContentItem[] = [];
    let usageMetadata: UsageMetadata | null = null;
    let finishReason: FinishReason | null = null;

    const minimaxEventType = modelOutput.type;
    if (
      minimaxEventType === "response.output_text.delta" ||
      minimaxEventType === "response.refusal.delta"
    ) {
      // a refusal is the answer, streamed on its own content part of the message item
      contentItems.push({
        type: "text.delta",
        text: modelOutput.delta,
        fidelity: { item_id: modelOutput.item_id },
      });
    } else if (
      minimaxEventType === "response.reasoning_text.delta" ||
      minimaxEventType === "response.reasoning_summary_text.delta"
    ) {
      // api.minimax.io and TokenDance (live captures 2026-12-11) stream the chain of thought as
      // reasoning_text; a gateway that streams it on the summary channel, as TokenDance does for
      // DeepSeek, sends the same thinking, so both spellings are read
      contentItems.push({
        type: "thinking.delta",
        thinking: modelOutput.delta,
        fidelity: { item_id: modelOutput.item_id },
      });
    } else if (minimaxEventType === "response.output_item.added") {
      // a message or reasoning item begins: an empty delta under its id ends the item before it
      if (modelOutput.item.type === "message") {
        contentItems.push({
          type: "text.delta",
          text: "",
          fidelity: { item_id: modelOutput.item.id },
        });
      } else if (modelOutput.item.type === "reasoning") {
        contentItems.push({
          type: "thinking.delta",
          thinking: "",
          fidelity: { item_id: modelOutput.item.id },
        });
      } else if (
        modelOutput.item.type !== "function_call" &&
        isDebugEnabled()
      ) {
        // a call is read whole from response.output_item.done
        throw new UnknownEventError({
          client: this.constructor.name,
          event: JSON.stringify(modelOutput),
        });
      }
    } else if (minimaxEventType === "response.output_item.done") {
      // MiniMax's tool calls are read from the completed item alone: the argument deltas are
      // left unread rather than reconciled against this item, and the call streams as one
      // delta carrying the whole arguments, so what a consumer streams and the call it is
      // handed are one and the same.
      const item = modelOutput.item;
      if (item.type === "function_call") {
        contentItems.push({
          type: "tool_call.delta",
          name: item.name,
          // a server may complete a call without its arguments field
          arguments: item.arguments || "",
          tool_call_id: item.call_id,
          // a server that sends no item id still sends the call id
          fidelity: { item_id: item.id || item.call_id },
        });
      } else if (
        item.type !== "message" &&
        item.type !== "reasoning" &&
        isDebugEnabled()
      ) {
        // only a call is read here: a completed message or reasoning item repeats what its
        // deltas carried. TokenDance also puts encrypted_content on the reasoning item, left
        // unread because a replay of the thinking text alone is billed the same input and cached
        // tokens as one carrying it (replay probe 2026-12-11)
        throw new UnknownEventError({
          client: this.constructor.name,
          event: JSON.stringify(modelOutput),
        });
      }
    } else if (
      minimaxEventType === "response.completed" ||
      minimaxEventType === "response.incomplete"
    ) {
      eventType = "stop";
      const response = modelOutput.response;
      const finishReasonMapping: { [key: string]: FinishReason } = {
        completed: "stop",
        incomplete: "length",
      };
      if (response.status) {
        finishReason = finishReasonMapping[response.status] ?? "unknown";
      }

      if (response.usage) {
        // MiniMax drops the detail blocks on truncated responses, so their counts stay null.
        const cachedTokens =
          response.usage.input_tokens_details?.cached_tokens ?? null;
        const reasoningTokens =
          response.usage.output_tokens_details?.reasoning_tokens ?? null;
        usageMetadata = {
          cached_tokens: cachedTokens,
          prompt_tokens: response.usage.input_tokens - (cachedTokens ?? 0),
          thoughts_tokens: reasoningTokens,
          response_tokens:
            response.usage.output_tokens - (reasoningTokens ?? 0),
        };
      }
    } else if (
      ![
        "response.created",
        "response.in_progress",
        "response.output_text.done",
        "response.refusal.done",
        "response.reasoning_text.done",
        "response.reasoning_summary_part.added",
        "response.reasoning_summary_part.done",
        "response.reasoning_summary_text.done",
        "response.function_call_arguments.delta",
        "response.function_call_arguments.done",
        "response.content_part.added",
        "response.content_part.done",
        // gateway heartbeat on long generations; carries no content
        "keepalive",
      ].includes(minimaxEventType) &&
      isDebugEnabled()
    ) {
      throw new UnknownEventError({
        client: this.constructor.name,
        event: JSON.stringify(modelOutput),
      });
    }

    return {
      role: "assistant",
      event_type: eventType,
      content_items: contentItems,
      usage_metadata: usageMetadata,
      finish_reason: finishReason,
    };
  }

  /**
   * Stream MiniMax Responses events with unified conversion methods.
   */
  async *_streamingResponseInternal(options: {
    messages: UniMessage[];
    config: UniConfig;
    signal?: AbortSignal;
  }): AsyncGenerator<UniEvent> {
    const minimaxConfig = this.transformUniConfigToModelConfig(options.config);
    const inputList = this.transformUniMessageToModelInput(options.messages);

    // MiniMax accepts output_text assistant inputs and function tools without OpenAI's required
    // strict field, so narrow the compatibility cast to this boundary.
    const params = {
      ...minimaxConfig,
      input: inputList,
      stream: true,
    } as ResponseCreateParamsStreaming;

    const stream = await this._client.responses.create(params, {
      signal: options.signal,
    });
    for await (const event of stream) {
      yield this.transformModelOutputToUniEvent(event);
    }
  }

  /**
   * List the model ids the configured endpoint serves.
   *
   * @returns The model ids, in the order the endpoint returned them.
   */
  async listModels(): Promise<string[]> {
    const models: string[] = [];
    for await (const model of this._client.models.list()) {
      models.push(model.id);
    }

    return models;
  }
}
