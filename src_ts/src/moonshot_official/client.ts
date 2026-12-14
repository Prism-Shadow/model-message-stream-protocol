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

import * as path from "path";
import OpenAI from "openai";
import type {
  ChatCompletionChunk,
  ChatCompletionMessageParam,
  ChatCompletionCreateParamsStreaming,
} from "openai/resources/chat/completions";
import { LLMClient } from "../baseClient";
import { CLIENT_CREDENTIALS } from "../credentials";
import {
  ApiKeyRequiredError,
  InvalidMessageError,
  UnsupportedParameterError,
} from "../errors";
import {
  EventContentItem,
  EventType,
  FinishReason,
  PromptCaching,
  textCounts,
  ThinkingLevel,
  ToolChoice,
  UniConfig,
  UniEvent,
  UniMessage,
  UsageMetadata,
} from "../types";
import {
  fixOpenrouterUsageMetadata,
  openaiClientOptions,
  promptCacheKey,
  resolveCredentials,
} from "../utils";

/**
 * Kimi K3-series LLM client (K3, K3.1 Pro) using the OpenAI-compatible API; also serves the K2 generation.
 */
export class MoonshotOfficialClient extends LLMClient {
  protected _model: string;
  private _client: OpenAI;

  /**
   * Initialize Kimi K3 client with model and API key.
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
      "moonshot-official",
      options,
    );
    // The wrapped OpenAI SDK falls back to OPENAI_API_KEY when handed undefined, which would send
    // an OpenAI credential to the Moonshot host, so fail loudly instead.
    if (!key) {
      throw new ApiKeyRequiredError({
        client: this.constructor.name,
        clientType: "moonshot-official",
        baseUrl: null,
      });
    }
    this._client = new OpenAI({
      apiKey: key,
      baseURL: url || CLIENT_CREDENTIALS["moonshot-official"].defaultBaseUrl,
      ...openaiClientOptions("moonshot-official", {
        baseUrl: options.baseUrl,
        apiKey: key,
        defaultHeaders: options.defaultHeaders,
      }),
    });
  }

  /**
   * Detect MIME type from URL extension for image.
   */
  private _detectImageMimeType(url: string): string {
    const ext = path.extname(url).toLowerCase();
    const mimeTypes: { [key: string]: string } = {
      ".bmp": "image/bmp",
      ".gif": "image/gif",
      ".jpg": "image/jpeg",
      ".jpeg": "image/jpeg",
      ".png": "image/png",
      ".svg": "image/svg+xml",
      ".tiff": "image/tiff",
      ".webp": "image/webp",
    };
    return mimeTypes[ext] || "image/jpeg";
  }

  /**
   * Convert image URL to base64-encoded data URL.
   */
  private async _convertImageUrlToBase64(
    url: string,
    signal?: AbortSignal,
  ): Promise<string> {
    if (url.startsWith("data:")) {
      return url;
    }

    const response = await fetch(url, { signal });
    if (!response.ok) {
      throw new InvalidMessageError({
        client: this.constructor.name,
        message: `Failed to fetch image: ${response.status} ${response.statusText}`,
        itemType: "image_url",
      });
    }
    const arrayBuffer = await response.arrayBuffer();
    const buffer = Buffer.from(arrayBuffer);
    const mimeType = this._detectImageMimeType(url);
    const base64String = buffer.toString("base64");
    return `data:${mimeType};base64,${base64String}`;
  }

  /**
   * Convert ThinkingLevel enum to the K2-generation thinking configuration.
   */
  private _convertThinkingLevelToThinkingConfig(thinkingLevel: ThinkingLevel): {
    [key: string]: string;
  } {
    const mapping: { [key: string]: { [key: string]: string } } = {
      [ThinkingLevel.NONE]: { type: "disabled" },
      [ThinkingLevel.LOW]: { type: "enabled", keep: "all" },
      [ThinkingLevel.MEDIUM]: { type: "enabled", keep: "all" },
      [ThinkingLevel.HIGH]: { type: "enabled", keep: "all" },
      [ThinkingLevel.XHIGH]: { type: "enabled", keep: "all" },
      [ThinkingLevel.MAX]: { type: "enabled", keep: "all" },
    };
    return mapping[thinkingLevel];
  }

  /**
   * Convert ThinkingLevel enum to Kimi K3's reasoning_effort.
   */
  private _convertThinkingLevelToReasoningEffort(
    thinkingLevel: ThinkingLevel,
  ): string {
    const mapping: { [key: string]: string } = {
      // "none" turns reasoning off on the K3 series (verified live 2026-10-23; the docs list
      // only low/high/max)
      [ThinkingLevel.NONE]: "none",
      [ThinkingLevel.LOW]: "low",
      [ThinkingLevel.MEDIUM]: "high",
      [ThinkingLevel.HIGH]: "high",
      [ThinkingLevel.XHIGH]: "max",
      [ThinkingLevel.MAX]: "max",
    };
    return mapping[thinkingLevel];
  }

  /**
   * Convert ToolChoice to OpenAI's tool_choice format.
   */
  private _convertToolChoice(toolChoice: ToolChoice): string {
    if (toolChoice === "auto") {
      return "auto";
    } else if (toolChoice === "none") {
      return "none";
    } else if (
      toolChoice === "required" &&
      !this._model.toLowerCase().includes("k2.")
    ) {
      return "required";
    } else {
      // the K2 generation rejects "required"; the K3 series takes a forced tool only with
      // reasoning off, so forcing a specific tool stays unsupported family-wide
      throw new UnsupportedParameterError({
        client: this.constructor.name,
        parameter: "tool_choice",
        message:
          "Kimi does not support this tool_choice ('required' needs Kimi K3).",
      });
    }
  }

  /**
   * Transform universal configuration to Kimi K3-specific configuration.
   */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  transformUniConfigToModelConfig(config: UniConfig): any {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const kimiConfig: any = {
      model: this._model,
      stream: true,
      stream_options: { include_usage: true },
    };

    if (config.max_tokens !== undefined) {
      kimiConfig.max_completion_tokens = config.max_tokens;
    }

    if (config.temperature !== undefined && config.temperature !== 1.0) {
      throw new UnsupportedParameterError({
        client: this.constructor.name,
        parameter: "temperature",
        message: "Kimi does not support setting temperature.",
      });
    }

    if (config.thinking_level !== undefined) {
      // the K2 generation configures thinking through a top-level thinking key; the K3
      // series uses reasoning_effort
      if (this._model.toLowerCase().includes("k2.")) {
        kimiConfig.thinking = this._convertThinkingLevelToThinkingConfig(
          config.thinking_level,
        );
      } else {
        kimiConfig.reasoning_effort =
          this._convertThinkingLevelToReasoningEffort(config.thinking_level);
      }
    }

    if (config.tools !== undefined) {
      kimiConfig.tools = config.tools.map((tool) => ({
        type: "function",
        function: tool,
      }));
    }

    if (config.tool_choice !== undefined) {
      kimiConfig.tool_choice = this._convertToolChoice(config.tool_choice);
    }

    if (config.fast_mode) {
      throw new UnsupportedParameterError({
        client: this.constructor.name,
        parameter: "fast_mode",
        message: "Kimi does not support fast mode.",
      });
    }

    if (
      config.prompt_caching === PromptCaching.ENHANCE &&
      !this._model.toLowerCase().includes("k2.")
    ) {
      // the K3 series writes its automatic prefix cache with a 5m TTL; enhance asks for the
      // 1h cache, at twice the cache-write price
      kimiConfig.prompt_cache_options = { mode: "implicit", ttl: "1h" };
    } else if (
      config.prompt_caching !== undefined &&
      config.prompt_caching !== PromptCaching.ENABLE
    ) {
      throw new UnsupportedParameterError({
        client: this.constructor.name,
        parameter: "prompt_caching",
        message:
          "Kimi does not support this prompt_caching (disable has no equivalent; enhance needs Kimi K3).",
      });
    }

    if (config.session_id) {
      kimiConfig.prompt_cache_key = promptCacheKey(config.session_id);
    }

    return kimiConfig;
  }

  /**
   * Transform universal message format to OpenAI's message format.
   */
  async transformUniMessageToModelInput(
    messages: UniMessage[],
    signal?: AbortSignal,
  ): Promise<ChatCompletionMessageParam[]> {
    const openaiMessages: ChatCompletionMessageParam[] = [];

    for (const [messageIndex, msg] of messages.entries()) {
      const messageStart = openaiMessages.length;
      const contentParts: Array<{
        type: string;
        text?: string;
        image_url?: { url: string };
      }> = [];
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const toolCalls: any[] = [];
      let thinking = "";
      const thinkingFields = new Set<string | undefined>();

      for (const item of msg.content_items) {
        if (item.type === "text.done") {
          contentParts.push({ type: "text", text: item.text });
        } else if (item.type === "image_url.done") {
          const base64Image = await this._convertImageUrlToBase64(
            item.image_url,
            signal,
          );
          contentParts.push({
            type: "image_url",
            image_url: { url: base64Image },
          });
        } else if (item.type === "thinking.done") {
          thinking += item.thinking;
          thinkingFields.add(item.fidelity?.reasoning_field);
        } else if (item.type === "tool_call.done") {
          toolCalls.push({
            id: item.tool_call_id,
            type: "function",
            function: {
              name: item.name,
              arguments: item.arguments,
            },
          });
        } else if (item.type === "tool_result.done") {
          if (!item.tool_call_id) {
            throw new InvalidMessageError({
              client: this.constructor.name,
              message: "tool_call_id is required for tool result.",
              itemType: "tool_result",
            });
          }

          // Chat Completions lets a tool message carry text only, and a server that
          // validates the schema rejects the whole request over an image part in one.
          // The images ride in the user message that follows the turn's tool messages,
          // the one place every OpenAI-compatible server reads them.
          if (item.images && item.images.length > 0) {
            for (const imageUrl of item.images) {
              const base64Image = await this._convertImageUrlToBase64(
                imageUrl,
                signal,
              );
              contentParts.push({
                type: "image_url",
                image_url: { url: base64Image },
              });
            }
          }

          // the plain string is the form Moonshot's own tool-call examples send and every
          // OpenAI-compatible server accepts
          openaiMessages.push({
            role: "tool",
            tool_call_id: item.tool_call_id,
            content: item.text,
          });
        } else {
          throw new InvalidMessageError({
            client: this.constructor.name,
            message: `Unknown item type: ${(item as { type: string }).type}`,
            itemType: (item as { type: string }).type,
          });
        }
      }

      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const message: any = { role: msg.role };
      if (contentParts.length > 0) {
        message.content = contentParts;
      }

      if (toolCalls.length > 0) {
        message.tool_calls = toolCalls;
      }

      if (thinking) {
        // send thinking back through the exact field the upstream produced (recorded
        // in the item fidelity); servers may reject the spelling they did not emit
        if (
          thinkingFields.size === 1 &&
          thinkingFields.has("reasoning_content")
        ) {
          message.reasoning_content = thinking;
        } else if (
          thinkingFields.size === 1 &&
          thinkingFields.has("reasoning")
        ) {
          message.reasoning = thinking;
        } else {
          message.reasoning_content = thinking; // vLLM & siliconflow compatibility
          message.reasoning = thinking; // openrouter compatibility
        }
      }

      // a message of tool results went out as its tool messages; one of thinking alone is an
      // assistant turn with neither content nor tool calls
      if (
        contentParts.length === 0 &&
        toolCalls.length === 0 &&
        openaiMessages.length === messageStart
      ) {
        throw new InvalidMessageError({
          client: this.constructor.name,
          message: `message ${messageIndex} has nothing ${this.constructor.name} can send`,
          messageIndex,
        });
      }

      if (Object.keys(message).length > 1) {
        openaiMessages.push(message);
      }
    }

    return openaiMessages;
  }

  /**
   * Transform one Kimi K3 streaming chunk into a universal event.
   *
   * Chat Completions gives an item no identity, so each delta's item_id is the wire field
   * that carried it: an item runs until a delta arrives from another field, or names the next
   * tool call.
   */
  transformModelOutputToUniEvent(modelOutput: ChatCompletionChunk): UniEvent {
    let eventType: EventType = "delta";
    const contentItems: EventContentItem[] = [];
    let usageMetadata: UsageMetadata | null = null;
    let finishReason: FinishReason | null = null;

    // gateways inject content-free heartbeat chunks on long generations, whose
    // choices arrive as undefined rather than an empty list
    if (modelOutput.choices?.length) {
      const choice = modelOutput.choices[0];
      const delta = choice?.delta;

      // the thinking field name differs by server: vLLM & siliconflow use
      // reasoning_content while openrouter uses reasoning; record the wire
      // field that carried each delta so a replay can reproduce exactly the
      // field the upstream produced. The reasoning goes before the content
      // because a chunk may end the reasoning and begin the answer.
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const reasoningContent = (delta as any)?.reasoning_content;
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const reasoning = (delta as any)?.reasoning;
      if (reasoningContent && reasoning) {
        // ambiguous origin: record no reasoning_field so a replay sends both fields back
        contentItems.push({
          type: "thinking.delta",
          thinking: reasoningContent,
          fidelity: { item_id: "reasoning_content" },
        });
      } else if (reasoningContent) {
        contentItems.push({
          type: "thinking.delta",
          thinking: reasoningContent,
          fidelity: {
            item_id: "reasoning_content",
            reasoning_field: "reasoning_content",
          },
        });
      } else if (reasoning) {
        contentItems.push({
          type: "thinking.delta",
          thinking: reasoning,
          fidelity: { item_id: "reasoning", reasoning_field: "reasoning" },
        });
      }

      if (delta?.content) {
        contentItems.push({
          type: "text.delta",
          text: delta.content,
          fidelity: { item_id: "content" },
        });
      }

      // a refusal is the answer, sent in a field of its own
      if (delta?.refusal) {
        contentItems.push({
          type: "text.delta",
          text: delta.refusal,
          fidelity: { item_id: "refusal" },
        });
      }

      if (delta?.tool_calls) {
        for (const toolCall of delta.tool_calls) {
          contentItems.push({
            type: "tool_call.delta",
            name: toolCall.function?.name || "",
            arguments: toolCall.function?.arguments || "",
            tool_call_id: toolCall.id || "",
            fidelity: { item_id: "tool_calls" },
          });
        }
      }

      // every field a delta carries is read above, except the speaker's role, which is always
      // the assistant, and OpenRouter's reasoning_details, whose reasoning.text blocks repeat
      // the text it also streams as reasoning (capture of GLM-5.2 on OpenRouter); a field of
      // another name would carry content no item maps
      const knownFields = [
        "role",
        "content",
        "tool_calls",
        "reasoning_content",
        "reasoning",
        "reasoning_details",
        "refusal",
      ];
      for (const [field, value] of Object.entries(delta ?? {})) {
        const empty =
          value == null ||
          value === "" ||
          (Array.isArray(value) && value.length === 0);
        if (!empty && !knownFields.includes(field)) {
          this._skipUnrecognized(modelOutput, field);
          break;
        }
      }

      if (choice?.finish_reason) {
        eventType = "stop";
        const finishReasonMapping: { [key: string]: FinishReason } = {
          stop: "stop",
          length: "length",
          tool_calls: "tool_call",
          content_filter: "stop",
        };
        finishReason = finishReasonMapping[choice.finish_reason] || "unknown";
      }
    }

    if (modelOutput.usage) {
      eventType = "stop";

      const cachedTokens =
        modelOutput.usage.prompt_tokens_details?.cached_tokens ??
        // the Kimi API schema also lists the cache hits as a top-level cached_tokens, and its
        // examples show prompt_tokens_details with cache_write_tokens alone
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        (modelOutput.usage as any).cached_tokens ??
        null;
      const reasoningTokens =
        modelOutput.usage.completion_tokens_details?.reasoning_tokens ?? null;

      const promptTokens =
        cachedTokens !== null
          ? modelOutput.usage.prompt_tokens - cachedTokens
          : modelOutput.usage.prompt_tokens;
      const responseTokens =
        reasoningTokens !== null
          ? modelOutput.usage.completion_tokens - reasoningTokens
          : modelOutput.usage.completion_tokens;

      // the endpoint reports totals only, so every bucket is text
      usageMetadata = {
        cached_tokens: cachedTokens !== null ? textCounts(cachedTokens) : null,
        prompt_tokens: textCounts(promptTokens),
        thoughts_tokens:
          reasoningTokens !== null ? textCounts(reasoningTokens) : null,
        response_tokens: textCounts(responseTokens),
      };
      usageMetadata = fixOpenrouterUsageMetadata(
        usageMetadata,
        this._client.baseURL,
      );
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
   * Stream generate using Kimi SDK with unified conversion methods.
   */
  async *_streamingResponseInternal(options: {
    messages: UniMessage[];
    config: UniConfig;
    signal?: AbortSignal;
  }): AsyncGenerator<UniEvent> {
    const kimiConfig = this.transformUniConfigToModelConfig(options.config);
    const kimiMessages = await this.transformUniMessageToModelInput(
      options.messages,
      options.signal,
    );

    if (options.config.system_prompt) {
      kimiMessages.unshift({
        role: "system",
        content: options.config.system_prompt,
      });
    }

    const params: ChatCompletionCreateParamsStreaming = {
      ...kimiConfig,
      messages: kimiMessages,
      stream: true,
    };

    const stream = await this._client.chat.completions.create(params, {
      signal: options.signal,
    });

    for await (const chunk of stream) {
      yield this.transformModelOutputToUniEvent(chunk);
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
