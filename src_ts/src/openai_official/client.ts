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
  Role,
  UsageMetadata,
} from "../types";
import {
  openaiAudioPart,
  openaiClientOptions,
  openaiImageDetail,
  promptCacheKey,
  resolveCredentials,
  splitModalityCounts,
} from "../utils";

/**
 * The models that take the "none" reasoning effort: GPT-5.1 to GPT-5.6, GPT-6
 * Luna and GPT-6.1 Terra (verified live 2026-10-14 and 2026-11-02). GPT-6
 * Astra, GPT-6.1 Sol, GPT-6.2 Astra and GPT-6.2 Sol reject both "none" and
 * "minimal" with a 400 (verified live 2026-09-09 and 2026-11-18: "Unsupported
 * value: 'none' is not supported with the 'gpt-6-astra' model. Supported values
 * are: 'low', 'medium', 'high', 'xhigh', and 'max'."), so every other model
 * runs NONE at "low", which a new generation inherits. GPT-6.3 Astra documents
 * the same five efforts, "low" to "max" (its model page and OpenRouter's
 * supported_efforts, read 2026-12-11; not probed live). GPT-5 itself refuses
 * "none" too ("Supported values are: 'minimal', 'low', 'medium', and 'high'.",
 * gpt-5-mini verified live 2026-11-19), hence the dot in "gpt-5.".
 */
const NONE_EFFORT_MODELS = ["gpt-5.", "gpt-6-luna", "gpt-6.1-terra"];
/**
 * The generations that take prompt_cache_options; GPT-5.5 answers 400
 * "prompt_cache_options is not supported on this model" (verified live
 * 2026-11-02).
 */
const PROMPT_CACHE_OPTIONS = ["gpt-5.6", "gpt-6"];
/**
 * The models that read audio: "Only GPT-6.3 Astra currently supports audio
 * understanding in the Responses API" (developers.openai.com/api/docs/guides/
 * audio-understanding, read 2026-12-11). Audio for any other model is refused
 * before the request goes out.
 */
const AUDIO_INPUT_MODELS = ["gpt-6.3-astra"];

/**
 * GPT-6-specific LLM client implementation (also serves GPT-5.6, GPT-5.5 and GPT-5.4).
 */
export class OpenAIOfficialClient extends LLMClient {
  protected _model: string;
  private _client: OpenAI;

  /**
   * Initialize GPT-6 client with model and API key.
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
      "openai-official",
      options,
    );
    this._client = new OpenAI({
      apiKey: key,
      baseURL: url,
      ...openaiClientOptions("openai-official", {
        baseUrl: options.baseUrl,
        apiKey: key,
        defaultHeaders: options.defaultHeaders,
      }),
    });
  }

  /**
   * Convert ThinkingLevel enum to OpenAI's reasoning effort.
   */
  private _convertThinkingLevelToEffort(thinkingLevel: ThinkingLevel): string {
    // family routing ignores case, so the generation markers do too
    const model = this._model.toLowerCase();
    if (
      thinkingLevel === ThinkingLevel.NONE &&
      NONE_EFFORT_MODELS.some((version) => model.includes(version))
    ) {
      return "none";
    }

    const mapping: { [key: string]: string } = {
      [ThinkingLevel.NONE]: "low",
      [ThinkingLevel.LOW]: "low",
      [ThinkingLevel.MEDIUM]: "medium",
      [ThinkingLevel.HIGH]: "high",
      [ThinkingLevel.XHIGH]: "xhigh",
      [ThinkingLevel.MAX]: "max",
    };
    return mapping[thinkingLevel];
  }

  /**
   * Convert ToolChoice to OpenAI's tool_choice format with allowed tools support.
   */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  private _convertToolChoice(toolChoice: ToolChoice): any {
    if (Array.isArray(toolChoice)) {
      // without its type the object is refused: 400 "Missing required parameter: 'tool_choice.type'"
      // (verified live 2026-11-02 on GPT-6 Astra, GPT-6.1 Sol, GPT-6.1 Terra and GPT-6 Luna, and
      // 2026-11-18 on GPT-6.2 Astra and GPT-6.2 Sol)
      return {
        type: "allowed_tools",
        mode: "required",
        tools: toolChoice.map((name) => ({ type: "function", name })),
      };
    }

    return toolChoice;
  }

  /**
   * Convert an image URL to an input_image item, at the detail the API needs
   * to read it.
   */
  private _convertImageUrl(imageUrl: string): {
    type: "input_image";
    image_url: string;
    detail?: "high";
  } {
    const detail = openaiImageDetail(this._model, imageUrl);
    return detail
      ? { type: "input_image", image_url: imageUrl, detail }
      : { type: "input_image", image_url: imageUrl };
  }

  /**
   * Convert an audio inline_data item to an input_audio part, which the API
   * takes in a user message only and in the container types it reads.
   */
  private _convertAudio(
    role: Role,
    data: Buffer,
    mimeType: string,
  ): { type: "input_audio"; audio_url: string } {
    const model = this._model.toLowerCase();
    if (!AUDIO_INPUT_MODELS.some((version) => model.includes(version))) {
      throw new UnsupportedContentError({
        client: this.constructor.name,
        itemType: "inline_data",
        message: `${this._model} does not support audio inputs.`,
      });
    }
    if (role !== "user") {
      throw new UnsupportedContentError({
        client: this.constructor.name,
        itemType: "inline_data",
        message: "OpenAI does not support audio in assistant messages.",
      });
    }

    const part = openaiAudioPart(data, mimeType);
    if (!part) {
      throw new UnsupportedContentError({
        client: this.constructor.name,
        itemType: "inline_data",
        message: `OpenAI does not support ${mimeType} audio; send WAV, MP3, M4A, WebM or Ogg.`,
      });
    }
    return part;
  }

  /**
   * Transform universal configuration to OpenAI Responses API configuration.
   */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  transformUniConfigToModelConfig(config: UniConfig): any {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const openaiConfig: any = {
      model: this._model,
      store: false,
      include: ["reasoning.encrypted_content"],
    };

    if (config.system_prompt !== undefined) {
      openaiConfig.instructions = config.system_prompt;
    }

    if (config.max_tokens !== undefined) {
      openaiConfig.max_output_tokens = config.max_tokens;
    }

    if (config.temperature !== undefined && config.temperature !== 1.0) {
      throw new UnsupportedParameterError({
        client: this.constructor.name,
        parameter: "temperature",
        message: "GPT-6 does not support setting temperature.",
      });
    }

    if (config.thinking_level !== undefined) {
      openaiConfig.reasoning = {
        effort: this._convertThinkingLevelToEffort(config.thinking_level),
      };
    }

    if (config.thinking_summary) {
      // reasoning.summary stands on its own, with or without an effort (verified live
      // 2026-09-03 on the OpenAI and OpenRouter endpoints). False needs no key: the
      // Responses API returns no summary unless one is asked for.
      openaiConfig.reasoning = openaiConfig.reasoning ?? {};
      openaiConfig.reasoning.summary = "concise";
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
      config.prompt_caching === PromptCaching.ENHANCE &&
      PROMPT_CACHE_OPTIONS.some((generation) =>
        this._model.includes(generation),
      )
    ) {
      // the cache is written with a 30-minute minimum lifetime; enhance asks for 12 hours, at twice
      // the 30-minute write rate. The SDK types the ttl only as "30m", while the Responses API takes
      // "12h" (verified live 2026-11-02; the usage reports the writes under
      // cache_write_tokens_details.ttl_12h_tokens)
      openaiConfig.prompt_cache_options = { ttl: "12h" };
    } else if (
      config.prompt_caching !== undefined &&
      config.prompt_caching !== PromptCaching.ENABLE
    ) {
      throw new UnsupportedParameterError({
        client: this.constructor.name,
        parameter: "prompt_caching",
        message:
          "OpenAI does not support this prompt_caching (disable has no equivalent; enhance needs GPT-5.6 or later).",
      });
    }

    if (config.session_id) {
      openaiConfig.prompt_cache_key = promptCacheKey(config.session_id);
    }

    return openaiConfig;
  }

  /**
   * Transform universal message format to OpenAI Responses API input format.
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
        // text collected so far is flushed first to keep the order the model produced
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
          contentItems.push(
            this._convertAudio(msg.role, item.data, item.mime_type),
          );
        } else if (item.type === "thinking.done") {
          // rebuild the reasoning item from the recorded wire fields: the thinking
          // text goes back through the channel that carried it (histories recorded
          // by the pre-channel client carry encrypted_content and stream summaries)
          const fidelity = item.fidelity ?? {};
          // eslint-disable-next-line @typescript-eslint/no-explicit-any
          const reasoning: any = { type: "reasoning", summary: [] };
          const summaryChannel =
            fidelity.channel === "summary" ||
            (!("channel" in fidelity) && fidelity.encrypted_content != null);
          if (summaryChannel) {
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

          // Tool results are input items
          // eslint-disable-next-line @typescript-eslint/no-explicit-any
          const imageParts: any[] = [];

          if (item.images) {
            for (const imageUrl of item.images) {
              imageParts.push(this._convertImageUrl(imageUrl));
            }
          }

          // a plain string is the form the Responses API documents for a text
          // result and the one every endpoint fronting this model accepts; the
          // content-part list is reserved for results carrying images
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
   * Transform one OpenAI Responses API stream event into a universal event, identifying items by
   * output item id. An item needs no done: it is done when the next one begins or the stream
   * ends.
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
      openaiEventType === "response.reasoning_summary_text.delta" ||
      openaiEventType === "response.reasoning_text.delta"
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
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        const phase = (item as any).phase as string | undefined;
        contentItems.push({
          type: "text.delta",
          text: "",
          fidelity: { item_id: item.id, ...(phase != null ? { phase } : {}) },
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
        // the completed item carries the canonical wire fields to send back on the
        // next turn (identical to the response.completed copy, but adjacent to the
        // thinking deltas so the fidelity lands on the item that carried the text);
        // record the channel plus the fields the server demands back. This event is the
        // only source of encrypted_content, because the streaming-events reference says
        // of response.output_item.added: "For reasoning items, encrypted_content may be
        // incomplete while the item is in progress. Use the reasoning item from the
        // corresponding response.output_item.done event when passing it as input to a
        // subsequent request."
        const fidelity: Fidelity = { item_id: item.id };
        if (item.summary && item.summary.length > 0) {
          fidelity.channel = "summary";
          // eslint-disable-next-line @typescript-eslint/no-explicit-any
        } else if ((item as any).content?.length > 0) {
          fidelity.channel = "content";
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
        const inputTokens = response.usage.input_tokens;
        const outputTokens = response.usage.output_tokens;

        const inputDetails = response.usage.input_tokens_details as {
          cached_tokens: number;
          audio_tokens?: number;
        };
        const cachedTokens = inputDetails.cached_tokens;
        const reasoningTokens =
          response.usage.output_tokens_details.reasoning_tokens;

        // the details split the input by cache and the output by reasoning; the Responses
        // reference lists no audio count (read 2026-12-11), so an audio_tokens a server reports
        // is the one modality read, the rest of the input being text
        usageMetadata = {
          cached_tokens: textCounts(cachedTokens),
          prompt_tokens: splitModalityCounts(inputTokens - cachedTokens, {
            audio: inputDetails.audio_tokens,
          }),
          thoughts_tokens: textCounts(reasoningTokens),
          response_tokens: textCounts(outputTokens - reasoningTokens),
        };
      }
    } else if (
      [
        "response.created",
        "response.in_progress",
        "response.output_text.done",
        "response.refusal.done",
        "response.function_call_arguments.done",
        "response.reasoning_summary_part.added",
        "response.reasoning_summary_part.done",
        "response.reasoning_summary_text.done",
        "response.reasoning_text.done",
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
   * Stream generate using OpenAI Responses API with unified conversion methods.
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
