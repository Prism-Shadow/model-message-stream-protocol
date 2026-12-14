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
  ChatCompletionChunk,
  ChatCompletionMessageParam,
  ChatCompletionCreateParamsStreaming,
} from "openai/resources/chat/completions";
import { LLMClient } from "../baseClient";
import { CLIENT_CREDENTIALS } from "../credentials";
import {
  ApiKeyRequiredError,
  InvalidMessageError,
  UnsupportedContentError,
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
  resolveCredentials,
} from "../utils";

// The GLM generations before 5.3, which take {"type": "disabled"} and the whole reasoning_effort
// vocabulary. GLM-5.3 forces thinking and takes only low/high/max, and a generation matched by no
// row is sent what 5.3 takes, so a new one inherits the newest generation's contract. "glm-4"
// covers GLM-4.x and the undotted GLM-4 ids (glm-4-32b-0414-128k); GLM-5 itself is a "glm-5" no
// ".<minor>" follows, so its variants and a gateway's suffixes (glm-5-turbo, glm-5v-turbo,
// z-ai/glm-5:exacto) count too.
const LEGACY_THINKING_GLM = ["glm-4", "glm-5.1", "glm-5.2"];

/**
 * Unified client for the GLM series, named for the newest generation it serves (5.4).
 *
 * The wire format is shared across GLM-5.1 through 5.4; only the thinking
 * parameter contract differs per generation, handled model-by-model.
 */
export class ZAIOfficialClient extends LLMClient {
  protected _model: string;
  private _client: OpenAI;

  /**
   * Initialize GLM client with model and API key.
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
      "zai-official",
      options,
    );
    // The wrapped OpenAI SDK falls back to OPENAI_API_KEY when handed undefined, which would send
    // an OpenAI credential to the Z.AI host, so fail loudly instead.
    if (!key) {
      throw new ApiKeyRequiredError({
        client: this.constructor.name,
        clientType: "zai-official",
        baseUrl: null,
      });
    }
    this._client = new OpenAI({
      apiKey: key,
      baseURL: url || CLIENT_CREDENTIALS["zai-official"].defaultBaseUrl,
      ...openaiClientOptions("zai-official", {
        baseUrl: options.baseUrl,
        apiKey: key,
        defaultHeaders: options.defaultHeaders,
      }),
    });
  }

  private _isLegacyThinkingModel(): boolean {
    // Provider-hosted ids keep their own casing (e.g. SiliconFlow's zai-org/GLM-5.2),
    // so generation detection is case-insensitive.
    const model = this._model.toLowerCase();
    return (
      LEGACY_THINKING_GLM.some((legacy) => model.includes(legacy)) ||
      (model.includes("glm-5") && !model.includes("glm-5."))
    );
  }

  /**
   * Convert ThinkingLevel enum to GLM's thinking configuration.
   *
   * GLM-5.3 uses forced thinking and errors on {"type": "disabled"}, so NONE
   * stays enabled there and degrades through the lightest reasoning effort
   * instead (llmsdk_docs/glm5_3/docs/thinking.md); the generations before it
   * turn thinking off.
   */
  private _convertThinkingLevelToConfig(thinkingLevel: ThinkingLevel): {
    type: string;
    clear_thinking?: boolean;
  } {
    if (thinkingLevel === ThinkingLevel.NONE && this._isLegacyThinkingModel()) {
      return { type: "disabled" };
    }
    return { type: "enabled", clear_thinking: false };
  }

  /**
   * Convert ThinkingLevel enum to the reasoning_effort the model accepts.
   *
   * GLM-5.3 accepts only low/high/max and errors on anything else, so the
   * client clamps to the closest value; NONE rides on low because 5.3 cannot
   * disable thinking. The generations before it take the vocabulary unchanged:
   * 5.2 maps it server-side (low/medium to high, xhigh to max), and 5.1 and
   * below accept the parameter and ignore it (verified live 2026-09-03 on Z.AI,
   * OpenRouter and SiliconFlow), so the level is forwarded there rather than
   * dropped. There NONE disables thinking outright, which leaves no effort to
   * send.
   */
  private _convertThinkingLevelToReasoningEffort(
    thinkingLevel: ThinkingLevel,
  ): string | undefined {
    if (this._isLegacyThinkingModel()) {
      const mapping: { [key: string]: string } = {
        [ThinkingLevel.LOW]: "low",
        [ThinkingLevel.MEDIUM]: "medium",
        [ThinkingLevel.HIGH]: "high",
        [ThinkingLevel.XHIGH]: "xhigh",
        [ThinkingLevel.MAX]: "max",
      };
      return mapping[thinkingLevel];
    }
    const mapping: { [key: string]: string } = {
      [ThinkingLevel.NONE]: "low",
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
    } else {
      throw new UnsupportedParameterError({
        client: this.constructor.name,
        parameter: "tool_choice",
        message: 'GLM only supports "auto" for tool_choice.',
      });
    }
  }

  /**
   * Transform universal configuration to GLM-specific configuration.
   */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  transformUniConfigToModelConfig(config: UniConfig): any {
    // openai-node posts the body as given and has no extra_body, so GLM's own keys
    // (tool_stream, thinking) go at the top level, where the Python SDK merges its extra_body.
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const glmConfig: any = {
      model: this._model,
      stream: true,
      tool_stream: true,
    };

    if (config.max_tokens !== undefined) {
      glmConfig.max_tokens = config.max_tokens;
    }

    if (config.temperature !== undefined) {
      glmConfig.temperature = config.temperature;
    }

    if (config.thinking_level !== undefined) {
      glmConfig.thinking = this._convertThinkingLevelToConfig(
        config.thinking_level,
      );
      const reasoningEffort = this._convertThinkingLevelToReasoningEffort(
        config.thinking_level,
      );
      if (reasoningEffort !== undefined) {
        glmConfig.reasoning_effort = reasoningEffort;
      }
    }

    if (config.tools !== undefined) {
      glmConfig.tools = config.tools.map((tool) => ({
        type: "function",
        function: tool,
      }));
    }

    if (config.tool_choice !== undefined) {
      glmConfig.tool_choice = this._convertToolChoice(config.tool_choice);
    }

    if (config.fast_mode) {
      throw new UnsupportedParameterError({
        client: this.constructor.name,
        parameter: "fast_mode",
        message: "GLM does not support fast mode.",
      });
    }

    if (
      config.prompt_caching !== undefined &&
      config.prompt_caching !== PromptCaching.ENABLE
    ) {
      throw new UnsupportedParameterError({
        client: this.constructor.name,
        parameter: "prompt_caching",
        message: "prompt_caching must be ENABLE for GLM.",
      });
    }

    return glmConfig;
  }

  /**
   * Transform universal message format to OpenAI's message format.
   */
  transformUniMessageToModelInput(
    messages: UniMessage[],
    _signal?: AbortSignal,
  ): ChatCompletionMessageParam[] {
    // glm-5.4 and glm-5.3-flash are the natively multimodal GLMs and the only ones that
    // read image parts (https://docs.z.ai/guides/llm/glm-5.4,
    // https://docs.z.ai/guides/vlm/glm-5.3-flash); every other GLM answers a request
    // carrying one with an error, so the item is refused here rather than dropped.
    // Provider-hosted ids keep their own casing (e.g. z-ai/glm-5.3-flash), so the version
    // match is case-insensitive.
    const model = this._model.toLowerCase();
    const supportsImage = ["glm-5.4", "glm-5.3-flash"].some((version) => model.includes(version));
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
          if (!supportsImage) {
            throw new UnsupportedContentError({
              client: this.constructor.name,
              itemType: "image_url",
              message: `GLM ${this._model} does not support image inputs.`,
            });
          }

          contentParts.push({
            type: "image_url",
            image_url: { url: item.image_url },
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
            if (!supportsImage) {
              throw new UnsupportedContentError({
                client: this.constructor.name,
                itemType: "tool_result",
                message: `GLM ${this._model} does not support images in tool results.`,
              });
            }

            for (const imageUrl of item.images) {
              contentParts.push({
                type: "image_url",
                image_url: { url: imageUrl },
              });
            }
          }

          // the plain string is the only content shape the Chat Completion schema
          // documents for a tool message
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
   * Transform one GLM streaming chunk into a universal event.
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
        modelOutput.usage.prompt_tokens_details?.cached_tokens ?? null;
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
   * Stream generate using GLM SDK with unified conversion methods.
   */
  async *_streamingResponseInternal(options: {
    messages: UniMessage[];
    config: UniConfig;
    signal?: AbortSignal;
  }): AsyncGenerator<UniEvent> {
    const glmConfig = this.transformUniConfigToModelConfig(options.config);
    const glmMessages = this.transformUniMessageToModelInput(
      options.messages,
      options.signal,
    );

    if (options.config.system_prompt) {
      glmMessages.unshift({
        role: "system",
        content: options.config.system_prompt,
      });
    }

    const params: ChatCompletionCreateParamsStreaming = {
      ...glmConfig,
      messages: glmMessages,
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
