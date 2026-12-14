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

import Anthropic from "@anthropic-ai/sdk";
import AnthropicBedrock from "@anthropic-ai/bedrock-sdk";
import {
  BetaMessageParam,
  BetaRawMessageStreamEvent,
} from "@anthropic-ai/sdk/resources/beta/messages";
import { Stream } from "@anthropic-ai/sdk/core/streaming";
import { LLMClient } from "../baseClient";
import {
  InvalidMessageError,
  UnknownEventError,
  UnsupportedOperationError,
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
import { isDebugEnabled, resolveCredentials } from "../utils";

const REDACTED_THINKING = "_REDACTED_THINKING";

// Generations told apart by explicit version, matched anywhere in the id so Bedrock's
// anthropic.claude-opus-5-5 counts too. NONE takes "disabled" only on the generations listed for
// it: Opus 5.5 and Fable 5.1 always think, "disabled" and "between_tools" returning 400, and
// Fable 5 returns 400 for "disabled" too (verified live 2026-10-23), so the default is adaptive
// thinking at the lowest effort, which every generation from 4.6 on takes; Haiku 5.5 takes
// "disabled" but runs NONE that way too. Claude 4.5 has no adaptive thinking ("adaptive thinking is
// not supported on this model", Opus 4.5 and Haiku 4.5 verified live 2026-11-19), so it is listed.
// Sonnet 5.5 drops only up-front thinking, with "between_tools".
const BETWEEN_TOOLS = ["sonnet-5-5"];
const DISABLED_THINKING = ["4-5", "4-6", "4-7", "4-8"];
// Opus 5 and Sonnet 5, told from their 5.5 successors by the "-5-5" those carry
const DISABLED_THINKING_5_0 = ["opus-5", "sonnet-5"];
const CLAUDE_5_5 = ["opus-5-5", "sonnet-5-5"];
// The 2026-09 generation returns 400 for tool_choice "any" and "tool". Haiku 5.5 takes them but
// answers without thinking, so it is rejected with the rest of the 5.5 family.
const NO_FORCED_TOOL_CHOICE = [
  "opus-5-5",
  "sonnet-5-5",
  "haiku-5-5",
  "fable-5-1",
];
// These reject the speed parameter ("does not support the `speed` parameter").
const NO_FAST_MODE = ["4-6", "sonnet-5-5", "haiku-5-5", "fable-5-1"];

/**
 * Claude 5-specific LLM client implementation (also serves Claude 4.6 through 4.8).
 */
export class AnthropicOfficialClient extends LLMClient {
  protected _model: string;
  private _client: Anthropic | AnthropicBedrock;
  private _use_bedrock: boolean;

  /**
   * Initialize Claude 5 client with model and API key.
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
      "anthropic-official",
      options,
    );

    if (url && url.startsWith("bedrock://")) {
      // example: bedrock://us-east-1
      const region = url.replace("bedrock://", "");
      const [accessKey, secretKey] = (key || "").split(",");
      const bedrock = new AnthropicBedrock({
        awsSecretKey: secretKey,
        awsAccessKey: accessKey,
        awsRegion: region,
        defaultHeaders: options.defaultHeaders,
      });
      // AnthropicBedrock's options type leaves out apiKey and authToken, yet the Anthropic client
      // it extends still fills both from ANTHROPIC_API_KEY and ANTHROPIC_AUTH_TOKEN and sends them
      // to AWS beside the SigV4 signature, so clear them: the AWS credentials sign alone.
      bedrock.apiKey = null;
      bedrock.authToken = null;
      this._client = bedrock;
      this._use_bedrock = true;
    } else {
      this._client = new Anthropic({
        apiKey: key,
        // null, not undefined: the SDK fills an undefined authToken from ANTHROPIC_AUTH_TOKEN and
        // sends it as Authorization: Bearer beside the key, to whatever base URL this client uses
        authToken: null,
        baseURL: url,
        defaultHeaders: options.defaultHeaders,
      });
      this._use_bedrock = false;
    }
  }

  /**
   * Convert image URL to image source.
   *
   * Bedrock does not support image url sources, so we need to fetch the image bytes and encode them.
   */
  private async _convertImageUrlToSource(
    url: string,
    signal?: AbortSignal,
  ): Promise<{
    type: string;
    source: { type: string; media_type?: string; data?: string; url?: string };
  }> {
    if (url.startsWith("data:")) {
      const match = url.match(/data:([^;]+);base64,(.+)/);
      if (match) {
        const mediaType = match[1];
        const base64Data = match[2];
        return {
          type: "image",
          source: {
            type: "base64",
            media_type: mediaType,
            data: base64Data,
          },
        };
      } else {
        throw new InvalidMessageError({
          client: this.constructor.name,
          message: `Invalid base64 image: ${url}`,
          itemType: "image_url",
        });
      }
    } else if (this._use_bedrock) {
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
      const mime_type = response.headers.get("content-type") || "image/jpeg";
      return {
        type: "image",
        source: {
          type: "base64",
          media_type: mime_type,
          data: buffer.toString("base64"),
        },
      };
    } else {
      return { type: "image", source: { type: "url", url } };
    }
  }

  private _generation(versions: string[]): boolean {
    // family routing ignores case, so the generation markers do too
    const model = this._model.toLowerCase();
    return versions.some((version) => model.includes(version));
  }

  /**
   * Convert ThinkingLevel enum to Claude's adaptive thinking config.
   */
  private _convertThinkingLevelToThinkingConfig(thinkingLevel: ThinkingLevel): {
    thinking?: { type: string; display?: string };
    output_config?: { effort: string };
  } {
    // without a thinking block Opus 5 still runs adaptive thinking (verified live 2026-10-23)
    const takesDisabled =
      this._generation(DISABLED_THINKING) ||
      (this._generation(DISABLED_THINKING_5_0) &&
        !this._generation(CLAUDE_5_5));
    const none = this._generation(BETWEEN_TOOLS)
      ? { thinking: { type: "between_tools" } }
      : takesDisabled
        ? { thinking: { type: "disabled" } }
        : { thinking: { type: "adaptive" }, output_config: { effort: "low" } };
    const mapping: {
      [key: string]: {
        thinking?: { type: string; display?: string };
        output_config?: { effort: string };
      };
    } = {
      [ThinkingLevel.NONE]: none,
      [ThinkingLevel.LOW]: {
        thinking: { type: "adaptive" },
        output_config: { effort: "low" },
      },
      [ThinkingLevel.MEDIUM]: {
        thinking: { type: "adaptive" },
        output_config: { effort: "medium" },
      },
      [ThinkingLevel.HIGH]: {
        thinking: { type: "adaptive" },
        output_config: { effort: "high" },
      },
      // Claude 4.6 has no xhigh effort, so XHIGH degrades to the closest supported level
      [ThinkingLevel.XHIGH]: {
        thinking: { type: "adaptive" },
        output_config: {
          effort: this._generation(["4-6"]) ? "high" : "xhigh",
        },
      },
      // every model this client serves is 4.6 or later, and max spans that whole range
      [ThinkingLevel.MAX]: {
        thinking: { type: "adaptive" },
        output_config: { effort: "max" },
      },
    };
    return mapping[thinkingLevel];
  }

  /**
   * Convert ToolChoice to Claude's tool_choice format.
   */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  private _convertToolChoice(toolChoice: ToolChoice): any {
    if (
      (toolChoice === "required" || Array.isArray(toolChoice)) &&
      this._generation(NO_FORCED_TOOL_CHOICE)
    ) {
      throw new UnsupportedParameterError({
        client: this.constructor.name,
        parameter: "tool_choice",
        message: `${this._model} does not support forcing a tool call; use auto and name the tool in the prompt.`,
      });
    }
    if (Array.isArray(toolChoice)) {
      if (toolChoice.length > 1) {
        throw new UnsupportedParameterError({
          client: this.constructor.name,
          parameter: "tool_choice",
          message: "Claude supports only one tool choice.",
        });
      }
      return { type: "any", name: toolChoice[0] };
    } else if (toolChoice === "none") {
      return { type: "none" };
    } else if (toolChoice === "auto") {
      return { type: "auto" };
    } else if (toolChoice === "required") {
      return { type: "any" };
    }
  }

  /**
   * Transform universal configuration to Claude-specific configuration.
   */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  transformUniConfigToModelConfig(config: UniConfig): any {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const claudeConfig: any = {
      model: this._model,
      stream: true,
    };

    if (config.system_prompt !== undefined) {
      claudeConfig.system = config.system_prompt;
    }

    if (config.max_tokens !== undefined) {
      claudeConfig.max_tokens = config.max_tokens;
    } else {
      claudeConfig.max_tokens = 64000;
    }

    if (config.temperature !== undefined && config.temperature !== 1.0) {
      throw new UnsupportedParameterError({
        client: this.constructor.name,
        parameter: "temperature",
        message:
          "Claude models do not support setting temperature; the API dropped it " +
          "starting with the 4.7 generation and the unified client rejects it for the whole family.",
      });
    }

    if (config.thinking_level !== undefined) {
      Object.assign(
        claudeConfig,
        this._convertThinkingLevelToThinkingConfig(config.thinking_level),
      );
    }

    if (config.thinking_summary !== undefined) {
      // display lives on the thinking block, so a summary asked for on its own selects
      // adaptive thinking; a block carrying display but no output_config is accepted on
      // 4.6 through 5 (verified live 2026-09-03). A disabled block rejects display
      // ("thinking.disabled.display: Extra inputs are not permitted", 400, verified live
      // 2026-10-23) and has no thinking to show, and between_tools takes none: its
      // updates between tool calls always carry their text.
      claudeConfig.thinking = claudeConfig.thinking ?? { type: "adaptive" };
      if (
        claudeConfig.thinking.type !== "disabled" &&
        claudeConfig.thinking.type !== "between_tools"
      ) {
        claudeConfig.thinking.display = config.thinking_summary
          ? "summarized"
          : "omitted";
      }
    }

    if (config.tools !== undefined) {
      const claudeTools = [];
      for (const tool of config.tools) {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        const claudeTool: any = {};
        for (const [key, value] of Object.entries(tool)) {
          claudeTool[key.replace("parameters", "input_schema")] = value;
        }
        claudeTools.push(claudeTool);
      }
      claudeConfig.tools = claudeTools;
    }

    if (config.tool_choice !== undefined) {
      claudeConfig.tool_choice = this._convertToolChoice(config.tool_choice);
    }

    if (config.fast_mode) {
      if (this._use_bedrock) {
        throw new UnsupportedParameterError({
          client: this.constructor.name,
          parameter: "fast_mode",
          message: "Bedrock does not support fast mode.",
        });
      }

      if (this._generation(NO_FAST_MODE)) {
        throw new UnsupportedParameterError({
          client: this.constructor.name,
          parameter: "fast_mode",
          message: `${this._model} does not support fast mode.`,
        });
      }

      claudeConfig.speed = "fast";
      claudeConfig.betas = ["fast-mode-2026-02-01"];
    }

    // Add cache_control if prompt caching is enabled
    // TODO: wait for bedrock to support cache_control in config
    if (!this._use_bedrock) {
      const promptCaching = config.prompt_caching || PromptCaching.ENABLE;
      if (promptCaching === PromptCaching.ENABLE) {
        claudeConfig.cache_control = { type: "ephemeral" };
      } else if (promptCaching === PromptCaching.ENHANCE) {
        claudeConfig.cache_control = { type: "ephemeral", ttl: "1h" };
      }
    }

    return claudeConfig;
  }

  /**
   * Transform universal message format to Claude's MessageParam format.
   */
  async transformUniMessageToModelInput(
    messages: UniMessage[],
    signal?: AbortSignal,
  ): Promise<BetaMessageParam[]> {
    const claudeMessages: BetaMessageParam[] = [];

    for (const [messageIndex, msg] of messages.entries()) {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const contentBlocks: any[] = [];
      for (const item of msg.content_items) {
        if (item.type === "text.done") {
          contentBlocks.push({ type: "text", text: item.text });
        } else if (item.type === "image_url.done") {
          const imageUrl = item.image_url;
          contentBlocks.push(
            await this._convertImageUrlToSource(imageUrl, signal),
          );
        } else if (item.type === "thinking.done") {
          const signature = item.fidelity?.signature;
          if (signature == null) {
            // Claude takes a thinking block back only with the signature it issued and drops
            // the blocks it cannot read itself, so an item signed by nobody goes the same way
            continue;
          }

          if (item.thinking === REDACTED_THINKING) {
            contentBlocks.push({ type: "redacted_thinking", data: signature });
          } else {
            contentBlocks.push({
              type: "thinking",
              thinking: item.thinking,
              signature,
            });
          }
        } else if (item.type === "tool_call.done") {
          contentBlocks.push({
            type: "tool_use",
            id: item.tool_call_id,
            name: item.name,
            // Messages takes the arguments as an object, so the text is parsed here only
            input: JSON.parse(item.arguments),
          });
        } else if (item.type === "tool_result.done") {
          if (!item.tool_call_id) {
            throw new InvalidMessageError({
              client: this.constructor.name,
              message: "tool_call_id is required for tool result.",
              itemType: "tool_result",
            });
          }

          // eslint-disable-next-line @typescript-eslint/no-explicit-any
          const toolResult: any[] = [{ type: "text", text: item.text }];

          if (item.images) {
            for (const imageUrl of item.images) {
              toolResult.push(
                await this._convertImageUrlToSource(imageUrl, signal),
              );
            }
          }

          contentBlocks.push({
            type: "tool_result",
            content: toolResult,
            tool_use_id: item.tool_call_id,
          });
        } else {
          throw new InvalidMessageError({
            client: this.constructor.name,
            message: `Unknown item: ${JSON.stringify(item)}`,
            itemType: (item as { type: string }).type,
          });
        }
      }

      if (
        contentBlocks.every(
          (block) =>
            block.type === "thinking" || block.type === "redacted_thinking",
        )
      ) {
        throw new InvalidMessageError({
          client: this.constructor.name,
          message:
            `message ${messageIndex} has nothing ${this.constructor.name} can send ` +
            "once its unsigned thinking is left out",
          messageIndex,
        });
      }

      claudeMessages.push({
        role: msg.role,
        content: contentBlocks,
      });
    }

    return claudeMessages;
  }

  /**
   * Transform one Claude stream event into a universal event, identifying items by content
   * block index.
   */
  transformModelOutputToUniEvent(
    modelOutput: BetaRawMessageStreamEvent,
  ): UniEvent {
    let eventType: EventType = "delta";
    const contentItems: EventContentItem[] = [];
    let usageMetadata: UsageMetadata | null = null;
    let finishReason: FinishReason | null = null;

    const claudeEventType = modelOutput.type;
    if (claudeEventType === "content_block_start") {
      const itemId = String(modelOutput.index);
      const block = modelOutput.content_block;
      if (block.type === "tool_use") {
        contentItems.push({
          type: "tool_call.delta",
          name: block.name,
          arguments: "",
          tool_call_id: block.id,
          fidelity: { item_id: itemId },
        });
      } else if (block.type === "redacted_thinking") {
        contentItems.push({
          type: "thinking.delta",
          thinking: REDACTED_THINKING,
          fidelity: { item_id: itemId, signature: block.data },
        });
      } else if (
        block.type !== "text" &&
        block.type !== "thinking" &&
        isDebugEnabled()
      ) {
        // a text or thinking block opens empty and streams its content as deltas; a block of
        // another type (a server tool's call or result, say) carries content no item maps
        throw new UnknownEventError({
          client: this.constructor.name,
          event: JSON.stringify(modelOutput),
        });
      }
    } else if (claudeEventType === "content_block_delta") {
      const itemId = String(modelOutput.index);
      const delta = modelOutput.delta;
      if (delta.type === "thinking_delta") {
        contentItems.push({
          type: "thinking.delta",
          thinking: delta.thinking,
          fidelity: { item_id: itemId },
        });
      } else if (delta.type === "text_delta") {
        contentItems.push({
          type: "text.delta",
          text: delta.text,
          fidelity: { item_id: itemId },
        });
      } else if (delta.type === "input_json_delta") {
        contentItems.push({
          type: "tool_call.delta",
          name: "",
          arguments: delta.partial_json,
          tool_call_id: "",
          fidelity: { item_id: itemId },
        });
      } else if (delta.type === "signature_delta") {
        // the last delta of a thinking block: its signature
        contentItems.push({
          type: "thinking.delta",
          thinking: "",
          fidelity: { item_id: itemId, signature: delta.signature },
        });
      } else if (isDebugEnabled()) {
        // a delta of another type (citations_delta, say) carries content no item maps
        throw new UnknownEventError({
          client: this.constructor.name,
          event: JSON.stringify(modelOutput),
        });
      }
    } else if (claudeEventType === "message_start") {
      eventType = "stop";
      const usage = modelOutput.message.usage;
      if (usage) {
        const cacheCreationTokens = usage.cache_creation_input_tokens || 0;
        usageMetadata = {
          cached_tokens: usage.cache_read_input_tokens ?? null,
          prompt_tokens: usage.input_tokens + cacheCreationTokens,
          thoughts_tokens: null,
          response_tokens: null,
        };
      }
    } else if (claudeEventType === "message_delta") {
      eventType = "stop";
      const stopReasonMapping: { [key: string]: FinishReason } = {
        end_turn: "stop",
        max_tokens: "length",
        stop_sequence: "stop",
        tool_use: "tool_call",
      };
      const stopReason = modelOutput.delta.stop_reason;
      if (stopReason) {
        finishReason = stopReasonMapping[stopReason] || "unknown";
      }

      if (modelOutput.usage) {
        // message_delta reports the output tokens; the input side came with message_start
        usageMetadata = {
          cached_tokens: null,
          prompt_tokens: null,
          thoughts_tokens: null,
          response_tokens: modelOutput.usage.output_tokens,
        };
      }
    } else if (
      [
        "content_block_stop",
        "message_stop",
        "text",
        "thinking",
        "signature",
        "input_json",
        "ping",
      ].includes(claudeEventType)
    ) {
      // a block needs no stop: it is done when the next one begins or the stream ends. The SDK
      // drops the "ping" heartbeat at the SSE layer; it reaches here only from gateways that
      // relabel it onto another event
    } else if (isDebugEnabled()) {
      throw new UnknownEventError({
        client: this.constructor.name,
        event: JSON.stringify(modelOutput),
      });
    } else {
      // a gateway injects its own events (heartbeats, cost tickers) into the stream, and
      // killing a long generation over one costs more than dropping it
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
   * Stream generate using Claude SDK with unified conversion methods.
   */
  async *_streamingResponseInternal(options: {
    messages: UniMessage[];
    config: UniConfig;
    signal?: AbortSignal;
  }): AsyncGenerator<UniEvent> {
    const claudeConfig = this.transformUniConfigToModelConfig(options.config);
    const claudeMessages = await this.transformUniMessageToModelInput(
      options.messages,
      options.signal,
    );

    // Add cache_control to last user message's last item if enabled
    // TODO: remove after bedrock supports cache_control in config
    if (this._use_bedrock) {
      const promptCaching =
        options.config.prompt_caching || PromptCaching.ENABLE;
      if (
        promptCaching !== PromptCaching.DISABLE &&
        claudeMessages.length > 0
      ) {
        try {
          const reversedMessages = [...claudeMessages].reverse();
          const lastUserMessage = reversedMessages.find(
            (x) => x.role === "user",
          );
          if (lastUserMessage && Array.isArray(lastUserMessage.content)) {
            const lastContentItem =
              lastUserMessage.content[lastUserMessage.content.length - 1];
            // eslint-disable-next-line @typescript-eslint/no-explicit-any
            (lastContentItem as any).cache_control = {
              type: "ephemeral",
              ttl: promptCaching === PromptCaching.ENHANCE ? "1h" : "5m",
            };
          }
        } catch {
          // Ignore errors in cache_control setup
        }
      }
    }

    const stream = (await this._client.beta.messages.create(
      {
        ...claudeConfig,
        messages: claudeMessages,
      },
      {
        signal: options.signal,
      },
    )) as unknown as Stream<BetaRawMessageStreamEvent>;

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
    if (this._use_bedrock) {
      throw new UnsupportedOperationError({
        client: this.constructor.name,
        operation: "list_models",
        message: "Bedrock does not support listing models.",
      });
    }

    const models: string[] = [];
    for await (const model of (this._client as Anthropic).models.list()) {
      models.push(model.id);
    }

    return models;
  }
}
