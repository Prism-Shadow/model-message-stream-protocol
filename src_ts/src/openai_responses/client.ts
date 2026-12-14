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
  ResponseInputItem,
  ResponseStreamEvent,
  ResponseCreateParamsStreaming,
} from "openai/resources/responses/responses";
import { LLMClient } from "../baseClient";
import {
  InvalidMessageError,
  UnsupportedContentError,
  UnsupportedParameterError,
} from "../errors";
import {
  EventContentItem,
  EventType,
  Fidelity,
  FinishReason,
  textCounts,
  ThinkingLevel,
  ToolChoice,
  UniConfig,
  UniEvent,
  UniMessage,
  PromptCaching,
  UsageMetadata,
} from "../types";
import { enabledPlugins } from "../plugin";
import {
  openaiAudioPart,
  openaiClientOptions,
  promptCacheKey,
  resolveCredentials,
  splitModalityCounts,
} from "../utils";
import { PLUGINS } from "./plugins";

/**
 * OpenAI Responses-compatible client implementation.
 */
export class OpenaiResponsesClient extends LLMClient {
  protected _model: string;
  private _client: OpenAI;

  /**
   * Initialize OpenAI Responses-compatible client with model, API key, and base URL.
   */
  constructor(options: {
    model: string;
    apiKey?: string;
    baseUrl?: string | null;
    defaultHeaders?: Record<string, string>;
  }) {
    super();
    this._model = options.model;
    const { apiKey: key, baseUrl: url } = resolveCredentials(
      this.constructor.name,
      "openai-responses",
      options,
    );
    this._client = new OpenAI({
      apiKey: key,
      baseURL: url,
      ...openaiClientOptions("openai-responses", {
        baseUrl: options.baseUrl,
        apiKey: key,
        defaultHeaders: options.defaultHeaders,
      }),
    });
    this._plugins = enabledPlugins(
      PLUGINS,
      options.model,
      this._client.baseURL,
      this._client,
    );
  }

  /**
   * Convert ThinkingLevel enum to the Responses API reasoning effort.
   */
  private _convertThinkingLevelToEffort(thinkingLevel: ThinkingLevel): string {
    const mapping: { [key: string]: string } = {
      [ThinkingLevel.NONE]: "none",
      [ThinkingLevel.LOW]: "low",
      [ThinkingLevel.MEDIUM]: "medium",
      [ThinkingLevel.HIGH]: "high",
      [ThinkingLevel.XHIGH]: "xhigh",
      [ThinkingLevel.MAX]: "max",
    };
    return mapping[thinkingLevel];
  }

  /**
   * Convert ToolChoice to the Responses API tool_choice format with allowed tools support.
   */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  private _convertToolChoice(toolChoice: ToolChoice): any {
    if (Array.isArray(toolChoice)) {
      // the documented allowed-tools object; without its type OpenAI and OpenRouter refuse it with a 400
      // (verified live 2026-11-02; DeepSeek refuses every forced tool_choice in thinking mode, and
      // MiniMax and Z.AI ignore it in either shape)
      return {
        type: "allowed_tools",
        mode: "required",
        tools: toolChoice.map((name) => ({ type: "function", name })),
      };
    }

    return toolChoice;
  }

  /**
   * Convert an image URL to an input_image item.
   */
  private _convertImageUrl(imageUrl: string): {
    type: "input_image";
    image_url: string;
  } {
    return { type: "input_image", image_url: imageUrl };
  }

  /**
   * Transform universal configuration to OpenAI Responses-compatible configuration.
   */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  transformUniConfigToModelConfig(config: UniConfig): any {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const openaiConfig: any = {
      model: this._model,
      store: false,
    };

    if (config.system_prompt !== undefined) {
      openaiConfig.instructions = config.system_prompt;
    }

    if (config.max_tokens !== undefined) {
      openaiConfig.max_output_tokens = config.max_tokens;
    }

    if (config.temperature !== undefined) {
      openaiConfig.temperature = config.temperature;
    }

    // Unlike the model-specific Responses clients, the summary stays inside this branch:
    // OpenRouter reads a reasoning object carrying no effort as "reasoning disabled" and
    // refuses it on a forced-thinking model -- "Reasoning is mandatory for this endpoint
    // and cannot be disabled" (400, verified live 2026-09-03 with z-ai/glm-5.3) -- so a
    // summary sent on its own would turn a dropped value into a failed request.
    if (config.thinking_level !== undefined) {
      openaiConfig.reasoning = {
        effort: this._convertThinkingLevelToEffort(config.thinking_level),
      };
      if (config.thinking_summary) {
        openaiConfig.reasoning.summary = "concise";
      }
    }

    if (config.tools !== undefined) {
      openaiConfig.tools = config.tools.map((tool) => ({
        type: "function",
        ...tool,
      }));
    }

    if (config.tool_choice !== undefined) {
      openaiConfig.tool_choice = this._convertToolChoice(config.tool_choice);
    }

    if (config.fast_mode) {
      openaiConfig.service_tier = "priority";
    }

    if (
      config.prompt_caching !== undefined &&
      config.prompt_caching !== PromptCaching.ENABLE
    ) {
      throw new UnsupportedParameterError({
        client: this.constructor.name,
        parameter: "prompt_caching",
        message: "prompt_caching must be ENABLE for the Responses API.",
      });
    }

    if (config.session_id) {
      openaiConfig.prompt_cache_key = promptCacheKey(config.session_id);
    }

    return openaiConfig;
  }

  /**
   * Transform universal message format to OpenAI Responses-compatible input format.
   */
  transformUniMessageToModelInput(
    messages: UniMessage[],
    _signal?: AbortSignal,
  ): ResponseInputItem[] {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const inputList: any[] = [];

    for (const [messageIndex, msg] of messages.entries()) {
      const messageStart = inputList.length;
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      let contentItems: any[] = [];
      let lastPhase: string | null = null;

      for (const item of msg.content_items) {
        // anything that is not message content becomes an input item of its own, so the
        // text collected so far is flushed first to keep the original order: a server that
        // merges a function call into the adjacent assistant message rejects a call whose
        // output does not follow it (DeepSeek answers "No tool output found for tool call")
        if (
          item.type !== "text.done" &&
          item.type !== "image_url.done" &&
          item.type !== "inline_data.done" &&
          contentItems.length > 0
        ) {
          // Every turn goes back as a typed message item — the Responses API's EasyInputMessage
          // shape, where type "message" is valid for any role. A vLLM-style Responses server
          // answers a bare { role: "assistant", content: [...] } item with a 400 on the turn that
          // replays it and takes the typed form for every role; OpenAI, DeepSeek and MiniMax accept
          // either shape. Nothing beyond that minimal shape goes out: an id or a status the server
          // never sent would be an invention.
          const entry: Record<string, unknown> = {
            type: "message",
            role: msg.role,
            content: contentItems,
          };
          if (lastPhase !== null) {
            entry.phase = lastPhase;
          }
          inputList.push(entry);
          contentItems = [];
        }

        if (item.type === "text.done") {
          const phase = item.fidelity?.phase;
          if (msg.role === "assistant" && phase) {
            // split different phases
            if (
              lastPhase !== null &&
              lastPhase !== phase &&
              contentItems.length > 0
            ) {
              inputList.push({
                type: "message",
                role: msg.role,
                content: contentItems,
                phase: lastPhase,
              });
              contentItems = [];
            }
            lastPhase = phase;
          }
          if (msg.role === "user") {
            contentItems.push({ type: "input_text", text: item.text });
          } else {
            contentItems.push({ type: "output_text", text: item.text });
          }
        } else if (item.type === "image_url.done") {
          contentItems.push(this._convertImageUrl(item.image_url));
        } else if (
          item.type === "inline_data.done" &&
          item.mime_type.toLowerCase().startsWith("audio/")
        ) {
          // the Responses API's input_audio part, which it takes in a user message only
          const part = openaiAudioPart(item.data, item.mime_type);
          if (msg.role !== "user" || !part) {
            throw new UnsupportedContentError({
              client: this.constructor.name,
              itemType: "inline_data",
              message:
                msg.role !== "user"
                  ? "The Responses API does not support audio in assistant messages."
                  : `The Responses API does not support ${item.mime_type} audio; send WAV, MP3, M4A, WebM or Ogg.`,
            });
          }
          contentItems.push(part);
        } else if (item.type === "thinking.done") {
          // the wire shape differs by server: OpenAI-style servers stream summaries and
          // demand the summary key back (with encrypted_content preserved), while
          // DeepSeek/Z.AI/MiniMax-style servers accept a reasoning item rebuilt from the
          // thinking text alone as reasoning_text content
          const fidelity = item.fidelity ?? {};
          // eslint-disable-next-line @typescript-eslint/no-explicit-any
          const reasoning: any = { type: "reasoning", summary: [] };
          if (fidelity.channel === "summary") {
            if (item.thinking) {
              reasoning.summary = [
                { type: "summary_text", text: item.thinking },
              ];
            }
          } else if (item.thinking) {
            reasoning.content = [
              { type: "reasoning_text", text: item.thinking },
            ];
          }

          for (const key of ["encrypted_content", "signature", "format"]) {
            if (fidelity[key] != null) {
              reasoning[key] = fidelity[key];
            }
          }

          inputList.push(reasoning);
        } else if (item.type === "tool_call.done") {
          inputList.push({
            type: "function_call",
            call_id: item.tool_call_id,
            name: item.name,
            arguments: item.arguments,
          });
        } else if (item.type === "tool_result.done") {
          if (!item.tool_call_id) {
            throw new InvalidMessageError({
              client: this.constructor.name,
              message: "tool_call_id is required for tool result.",
              itemType: "tool_result",
            });
          }

          // NOTE: tool results are input items
          // eslint-disable-next-line @typescript-eslint/no-explicit-any
          const imageParts: any[] = [];

          if (item.images) {
            for (const imageUrl of item.images) {
              imageParts.push(this._convertImageUrl(imageUrl));
            }
          }

          // a plain string is the form every OpenAI-compatible server accepts for a text
          // result; the content-part list is reserved for results carrying images, which
          // only servers with multimodal tool messages take
          const output =
            imageParts.length > 0
              ? [{ type: "input_text", text: item.text }, ...imageParts]
              : item.text;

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
        const entry: Record<string, unknown> = {
          type: "message",
          role: msg.role,
          content: contentItems,
        };
        if (lastPhase !== null) {
          entry.phase = lastPhase;
        }
        inputList.push(entry);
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
   * Transform one OpenAI Responses-compatible stream event into a universal event, identifying
   * items by output item id. An item needs no done: it is done when the next one begins or the
   * stream ends.
   */
  transformModelOutputToUniEvent(modelOutput: ResponseStreamEvent): UniEvent {
    let eventType: EventType = "delta";
    const contentItems: EventContentItem[] = [];
    let usageMetadata: UsageMetadata | null = null;
    let finishReason: FinishReason | null = null;

    const openaiEventType = modelOutput.type;
    if (
      openaiEventType === "response.output_text.delta" ||
      openaiEventType === "response.refusal.delta"
    ) {
      // a refusal is the answer, streamed on its own content part of the message item
      contentItems.push({
        type: "text.delta",
        text: modelOutput.delta,
        fidelity: { item_id: modelOutput.item_id },
      });
    } else if (
      openaiEventType === "response.reasoning_text.delta" ||
      openaiEventType === "response.reasoning_summary_text.delta"
    ) {
      contentItems.push({
        type: "thinking.delta",
        thinking: modelOutput.delta,
        fidelity: { item_id: modelOutput.item_id },
      });
    } else if (openaiEventType === "response.output_item.added") {
      // an item begins: a delta under its id, empty unless it carries the call's name or the
      // message's phase, ends the item before it
      const item = modelOutput.item;
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const phase = (item as any).phase as string | undefined;
      if (item.type === "function_call") {
        contentItems.push({
          type: "tool_call.delta",
          name: item.name,
          arguments: "",
          tool_call_id: item.call_id,
          // a server that sends no item id still sends the call id
          fidelity: { item_id: item.id || item.call_id },
        });
      } else if (item.type === "message") {
        contentItems.push({
          type: "text.delta",
          text: "",
          fidelity: { item_id: item.id, ...(phase ? { phase } : {}) },
        });
      } else if (item.type === "reasoning") {
        contentItems.push({
          type: "thinking.delta",
          thinking: "",
          fidelity: { item_id: item.id },
        });
      } else {
        // an item of another type (a built-in tool's call, say) would carry output no item maps
        this._skipUnrecognized(modelOutput, modelOutput.item?.type);
      }
    } else if (openaiEventType === "response.output_item.done") {
      const item = modelOutput.item;
      if (item.type === "reasoning") {
        // the last delta of a reasoning item: the wire shape of the completed item, so a
        // replay reproduces the channel that carried the thinking plus the fields the server
        // demands back
        const fidelity: Fidelity = { item_id: item.id };
        if (item.summary && item.summary.length > 0) {
          fidelity.channel = "summary";
        }
        for (const key of ["encrypted_content", "signature", "format"]) {
          // eslint-disable-next-line @typescript-eslint/no-explicit-any
          if ((item as any)[key] != null) {
            // eslint-disable-next-line @typescript-eslint/no-explicit-any
            fidelity[key] = (item as any)[key];
          }
        }

        contentItems.push({ type: "thinking.delta", thinking: "", fidelity });
      }
    } else if (openaiEventType === "response.function_call_arguments.delta") {
      contentItems.push({
        type: "tool_call.delta",
        name: "",
        arguments: modelOutput.delta,
        tool_call_id: "",
        fidelity: { item_id: modelOutput.item_id },
      });
    } else if (
      openaiEventType === "response.completed" ||
      openaiEventType === "response.incomplete"
    ) {
      eventType = "stop";
      const response = modelOutput.response;
      const finishReasonMapping: { [key: string]: FinishReason } = {
        completed: "stop",
        incomplete: "length",
      };
      if (response.status) {
        finishReason = finishReasonMapping[response.status] || "unknown";
      }
      if (response.usage) {
        // some servers drop the detail blocks (e.g. MiniMax on truncation), so their counts stay null
        const inputDetails = response.usage.input_tokens_details as
          { cached_tokens?: number; audio_tokens?: number } | undefined;
        const cachedTokens = inputDetails?.cached_tokens ?? null;
        const reasoningTokens =
          response.usage.output_tokens_details?.reasoning_tokens ?? null;

        // the details split the input by cache and the output by reasoning; an audio_tokens a
        // server reports is the one modality read, the rest of the input being text
        usageMetadata = {
          cached_tokens:
            cachedTokens !== null ? textCounts(cachedTokens) : null,
          prompt_tokens: splitModalityCounts(
            response.usage.input_tokens - (cachedTokens ?? 0),
            { audio: inputDetails?.audio_tokens },
          ),
          thoughts_tokens:
            reasoningTokens !== null ? textCounts(reasoningTokens) : null,
          response_tokens: textCounts(
            response.usage.output_tokens - (reasoningTokens ?? 0),
          ),
        };
      }
    } else if (
      [
        "response.created",
        "response.in_progress",
        "response.output_text.done",
        "response.refusal.done",
        "response.function_call_arguments.done",
        "response.reasoning_text.done",
        "response.reasoning_summary_part.added",
        "response.reasoning_summary_part.done",
        "response.reasoning_summary_text.done",
        "response.content_part.added",
        "response.content_part.done",
        // gateway heartbeat on long generations; carries no content
        "keepalive",
      ].includes(openaiEventType)
    ) {
      // lifecycle events, and repeats of what the deltas carry
    } else {
      // a gateway injects its own events (heartbeats, cost tickers) into the stream, and
      // killing a long generation over one costs more than dropping it
      this._skipUnrecognized(modelOutput);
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
   * Stream generate using an OpenAI Responses-compatible API with unified conversion methods.
   */
  async *_streamingResponseInternal(options: {
    messages: UniMessage[];
    config: UniConfig;
    signal?: AbortSignal;
  }): AsyncGenerator<UniEvent> {
    const openaiConfig = this.transformUniConfigToModelConfig(options.config);
    const inputList = this.transformUniMessageToModelInput(
      options.messages,
      options.signal,
    );

    const params: ResponseCreateParamsStreaming = {
      ...openaiConfig,
      input: inputList,
      stream: true,
    };
    for (const plugin of this._plugins) {
      await plugin.onRequest(options.config, params, options.signal);
    }

    const stream = await this._client.responses.create(params, {
      signal: options.signal,
    });
    for await (const wireEvent of stream) {
      for (const plugin of this._plugins) plugin.onWireEvent(wireEvent);

      const event = this.transformModelOutputToUniEvent(wireEvent);
      for (const plugin of this._plugins) plugin.onEvent(event);

      yield event;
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
