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

import {
  Content,
  EmbedContentConfig,
  GoogleGenAI,
  Interactions,
  Part,
} from "@google/genai";
import * as path from "path";
import { LLMClient } from "../baseClient";
import {
  InvalidMessageError,
  ProviderStreamError,
  RoutingError,
  UnknownEventError,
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
  isDebugEnabled,
  resolveCredentials,
  speakerTurns,
  splitModalityCounts,
} from "../utils";

type GeminiThinkingLevel = "minimal" | "low" | "medium" | "high" | "xhigh";

type InteractionRequest = Omit<
  Interactions.CreateModelInteractionParamsStreaming,
  "input"
>;

// the text and image blocks a thought summary or a function result is made of
type TextImageBlocks = NonNullable<Interactions.ThoughtStep["summary"]>;

/**
 * Official client for the Gemini family. It speaks the Gemini API's Interactions
 * endpoint statelessly (store=false, the whole history in every request) for
 * Gemini 4 Argon, the 3.x text, image, and TTS models, and Gemini Omni's video.
 * Vertex AI service-account keys belong to google_genai. It
 * embeds through embedContent, because the Interactions API does not serve
 * the embedding models, and applies the 3.6-generation parameter contract to
 * the whole family: temperature is rejected everywhere.
 *
 * Starting with the 3.6 generation the API deprecates the temperature/top_p/top_k
 * sampling parameters (silently ignored today, HTTP 400 in future
 * generations), so this client rejects them instead of sending a no-op.
 */
export class GoogleOfficialClient extends LLMClient {
  protected _model: string;
  private _client: GoogleGenAI;

  /**
   * Initialize the official Gemini client with a model and API key.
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
      "google-official",
      options,
    );
    // the Gemini SDK carries connection headers inside httpOptions rather than its own argument
    const httpOptions: { baseUrl?: string; headers?: Record<string, string> } =
      {};
    if (url) {
      httpOptions.baseUrl = url;
    }
    if (options.defaultHeaders) {
      httpOptions.headers = options.defaultHeaders;
    }
    // a service-account key carries a private key, which must not travel as an API key header
    if (key && key.startsWith("{")) {
      throw new RoutingError({
        model: options.model,
        clientType: "google-official",
        message:
          "GoogleOfficialClient does not serve a Vertex AI service-account key; " +
          'pass clientType: "google-genai" for Vertex AI.',
      });
    }
    this._client = new GoogleGenAI({
      apiKey: key,
      httpOptions,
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
   * Get image bytes and MIME type from URL.
   */
  private async _getImageBytesAndMimeType(
    url: string,
    signal?: AbortSignal,
  ): Promise<{ data: Buffer; mimeType: string }> {
    if (url.startsWith("data:")) {
      const match = url.match(/^data:([^;]+);base64,(.+)$/);
      if (match) {
        const mimeType = match[1];
        const base64Data = match[2];
        const data = Buffer.from(base64Data, "base64");
        return { data, mimeType };
      } else {
        throw new InvalidMessageError({
          client: this.constructor.name,
          message: `Invalid base64 image: ${url}`,
          itemType: "image_url",
        });
      }
    } else {
      const response = await fetch(url, { signal });
      if (!response.ok) {
        throw new InvalidMessageError({
          client: this.constructor.name,
          message: `Failed to fetch image: ${url}`,
          itemType: "image_url",
        });
      }
      const arrayBuffer = await response.arrayBuffer();
      const data = Buffer.from(arrayBuffer);
      const mimeType = this._detectImageMimeType(url);
      return { data, mimeType };
    }
  }

  // Gemini thinking levels from weakest to strongest, used to pick the
  // closest supported level when a model rejects the requested one.
  private static readonly GEMINI_LEVEL_ORDER: GeminiThinkingLevel[] = [
    "minimal",
    "low",
    "medium",
    "high",
    "xhigh",
  ];

  // The models that still take "minimal". Gemini 2.5, every Pro model, 3.7 onward and Gemini 4
  // refuse it with a 400, so a model matched by no row gets the low/medium/high that all of them
  // take, and a new generation inherits the newest one's levels rather than the oldest's.
  private static readonly MINIMAL_THINKING_MODELS: readonly string[] = [
    "gemini-3-flash",
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.6-flash",
    "gemini-robotics",
  ];

  /**
   * Thinking levels the target model accepts (llmsdk_docs/gemini4/docs/thinking.md).
   *
   * An empty array means the model rejects the thinking_level parameter
   * entirely, so it must be omitted from the request.
   */
  private _supportedThinkingLevels(): GeminiThinkingLevel[] {
    // family routing ignores case, so the generation markers do too
    const model = this._model.toLowerCase();
    if (model.includes("gemini-omni")) {
      // "minimal" and "medium" are refused: "Allowed values are: high, low." (verified live 2026-11-06)
      return ["low", "high"];
    }
    if (model.includes("gemini-nano-banana")) {
      // "low" and "xhigh" are refused: "Allowed values are: high, medium, minimal." (verified live 2026-11-19)
      // on Nano Banana 2.1, and Nano Banana 3 refuses them too (verified live 2026-12-09)
      return ["minimal", "medium", "high"];
    }
    if (model.includes("-image")) {
      return ["minimal", "high"];
    }
    if (
      ["gemini-3-pro", "gemini-2.5"].some((version) => model.includes(version))
    ) {
      // "medium" is refused too: "Allowed values are: high, low." (2.5 Flash and Pro verified live 2026-11-19)
      return ["low", "high"];
    }
    if (
      ["gemini-4-hydrogen", "gemini-4-neon"].some((version) =>
        model.includes(version),
      )
    ) {
      // the generations with "xhigh"; "minimal" and "max" are refused (verified live 2026-11-16 and 2026-11-19)
      return ["low", "medium", "high", "xhigh"];
    }
    if (
      GoogleOfficialClient.MINIMAL_THINKING_MODELS.some((version) =>
        model.includes(version),
      )
    ) {
      return ["minimal", "low", "medium", "high"];
    }
    return ["low", "medium", "high"];
  }

  /**
   * Convert ThinkingLevel enum to the closest Gemini thinking level the model supports.
   */
  private _convertThinkingLevel(
    thinkingLevel: ThinkingLevel | undefined,
  ): GeminiThinkingLevel | undefined {
    if (!thinkingLevel) return undefined;

    const mapping: { [key: string]: GeminiThinkingLevel } = {
      [ThinkingLevel.NONE]: "minimal",
      [ThinkingLevel.LOW]: "low",
      [ThinkingLevel.MEDIUM]: "medium",
      [ThinkingLevel.HIGH]: "high",
      [ThinkingLevel.XHIGH]: "xhigh",
      // Gemini stops at "xhigh", which only Hydrogen and Neon take; the clamping below runs both
      // top levels at "high" on every other model
      [ThinkingLevel.MAX]: "xhigh",
    };
    const level = mapping[thinkingLevel];
    if (level === undefined) {
      return undefined;
    }
    const supported = this._supportedThinkingLevels();
    if (supported.length === 0) {
      // A model that takes no thinking_level at all has nothing to clamp onto, so the
      // parameter is omitted rather than turned into a failed request. thinking_summary
      // is unaffected -- thinking_summaries still rides along.
      return undefined;
    }
    if (supported.includes(level)) {
      return level;
    }
    // Degrade silently to the nearest supported level; ties round up,
    // e.g. MEDIUM becomes HIGH on gemini-3-pro and NONE maps to LOW on
    // gemini-3.7-flash. `supported` is non-empty here, so the
    // initial-value-less reduce cannot throw.
    const order = GoogleOfficialClient.GEMINI_LEVEL_ORDER;
    const index = order.indexOf(level);
    return supported.reduce((best, candidate) => {
      const bestDistance = Math.abs(order.indexOf(best) - index);
      const candidateDistance = Math.abs(order.indexOf(candidate) - index);
      if (candidateDistance !== bestDistance) {
        return candidateDistance < bestDistance ? candidate : best;
      }
      return order.indexOf(candidate) > order.indexOf(best) ? candidate : best;
    });
  }

  /**
   * Convert ToolChoice to the Interactions API tool_choice.
   */
  private _convertToolChoice(
    toolChoice: ToolChoice,
  ): Interactions.GenerationConfig["tool_choice"] {
    if (Array.isArray(toolChoice)) {
      // allowed_tools takes only the "any" and "validated" modes (verified live 2026-09-16)
      return { allowed_tools: { mode: "any", tools: toolChoice } };
    } else if (toolChoice === "none") {
      return "none";
    } else if (toolChoice === "auto") {
      return "auto";
    } else if (toolChoice === "required") {
      return "any";
    }
    return undefined;
  }

  /**
   * Transform universal configuration to an Interactions API request without its input.
   */
  transformUniConfigToModelConfig(config: UniConfig): InteractionRequest {
    if (config.temperature !== undefined) {
      throw new UnsupportedParameterError({
        client: this.constructor.name,
        parameter: "temperature",
        message:
          "Gemini models do not support setting temperature; the API deprecated " +
          "sampling parameters starting with the 3.6 generation.",
      });
    }

    if (
      config.prompt_caching !== undefined &&
      config.prompt_caching !== PromptCaching.ENABLE
    ) {
      throw new UnsupportedParameterError({
        client: this.constructor.name,
        parameter: "prompt_caching",
        message: "prompt_caching must be ENABLE for Gemini.",
      });
    }

    // Gemini Omni makes a video, at Google's defaults (16:9, 720p, 10 s, inline) unless video_config
    // says otherwise; it declares no functions ("Function calling is not enabled for this model",
    // verified live 2026-11-06), takes no image settings and has no priority tier
    if (
      !this._model.includes("gemini-omni") &&
      config.video_config !== undefined
    ) {
      throw new UnsupportedParameterError({
        client: this.constructor.name,
        parameter: "video_config",
        message: `${this._model} does not support video_config.`,
      });
    }

    if (this._model.includes("gemini-omni")) {
      for (const parameter of [
        "tools",
        "tool_choice",
        "image_config",
      ] as const) {
        if (config[parameter] !== undefined) {
          throw new UnsupportedParameterError({
            client: this.constructor.name,
            parameter,
            message: `Gemini Omni does not support ${parameter}.`,
          });
        }
      }

      if (config.fast_mode) {
        throw new UnsupportedParameterError({
          client: this.constructor.name,
          parameter: "fast_mode",
          message: "Gemini Omni does not support fast mode.",
        });
      }
    }

    // the history travels in every request, so nothing needs to be stored server-side
    const geminiConfig: InteractionRequest = {
      model: this._model,
      stream: true,
      store: false,
    };
    const generationConfig: Interactions.GenerationConfig = {};

    // Gemini Omni counts the video's own tokens against max_output_tokens (57,920 for the default
    // video), so a limit sized for text fails after the video is made: 400 "Request contains an
    // invalid argument." (verified live 2026-11-06)
    if (
      config.max_tokens !== undefined &&
      !this._model.includes("gemini-omni")
    ) {
      generationConfig.max_output_tokens = config.max_tokens;
    }

    if (config.fast_mode) {
      geminiConfig.service_tier = "priority";
    }

    // A TTS model takes the speech settings and nothing else: a system instruction, a
    // thinking config, or a tool declaration each comes back as a 400 (verified live
    // 2026-08-20, again through the Interactions API 2026-09-16), so the rest of the
    // universal config never reaches the request.
    if (this._model.toLowerCase().includes("tts")) {
      // an empty tts_config is unset, as on openai-speech and deepseek-speech
      const ttsConfig = config.tts_config?.length
        ? config.tts_config
        : [{ voice: "Kore" }];
      if (![1, 2].includes(ttsConfig.length)) {
        throw new UnsupportedParameterError({
          client: this.constructor.name,
          parameter: "tts_config",
          message: `Gemini TTS does not support ${ttsConfig.length} speakers; tts_config takes 1 or 2 entries.`,
        });
      }

      geminiConfig.response_format = { type: "audio" };
      generationConfig.speech_config =
        ttsConfig.length === 1
          ? [{ voice: ttsConfig[0].voice }]
          : ttsConfig.map((speakerConfig) => {
              if (!speakerConfig.speaker) {
                throw new UnsupportedParameterError({
                  client: this.constructor.name,
                  parameter: "tts_config",
                  message:
                    "Gemini TTS does not support a two-speaker tts_config without a speaker on each entry.",
                });
              }
              return {
                speaker: speakerConfig.speaker,
                voice: speakerConfig.voice,
              };
            });
      geminiConfig.generation_config = generationConfig;
      return geminiConfig;
    }

    if (config.system_prompt !== undefined) {
      geminiConfig.system_instruction = config.system_prompt;
    }

    const thinkingLevel = this._convertThinkingLevel(config.thinking_level);
    if (thinkingLevel !== undefined) {
      generationConfig.thinking_level = thinkingLevel;
    }

    if (config.thinking_summary !== undefined) {
      generationConfig.thinking_summaries = config.thinking_summary
        ? "auto"
        : "none";
    }

    if (config.tools !== undefined) {
      geminiConfig.tools = config.tools.map((tool) => ({
        type: "function",
        ...tool,
      }));
      if (config.tool_choice !== undefined) {
        generationConfig.tool_choice = this._convertToolChoice(
          config.tool_choice,
        );
      }
    }

    if (config.image_config !== undefined) {
      const imageFormat: Interactions.ImageResponseFormat = { type: "image" };
      if (config.image_config.aspect_ratio !== undefined) {
        imageFormat.aspect_ratio = config.image_config.aspect_ratio;
      }
      // MMSP's resolution is the Interactions API's image_size
      if (config.image_config.resolution !== undefined) {
        imageFormat.image_size = config.image_config.resolution;
      }
      // an image entry alone suppresses the text the model writes beside its images
      geminiConfig.response_format = [{ type: "text" }, imageFormat];
    }

    if (config.video_config !== undefined) {
      const videoFormat: Interactions.VideoResponseFormat = { type: "video" };
      if (config.video_config.aspect_ratio !== undefined) {
        videoFormat.aspect_ratio = config.video_config.aspect_ratio;
      }
      // Google spells 4K "4k" and refuses "4K" (verified live 2026-11-16)
      if (config.video_config.resolution !== undefined) {
        videoFormat.resolution =
          config.video_config.resolution === "4K"
            ? "4k"
            : config.video_config.resolution;
      }
      // whole seconds with their unit, "3s" to "15s"; a bare number is refused
      if (config.video_config.duration !== undefined) {
        videoFormat.duration = `${config.video_config.duration}s`;
      }
      geminiConfig.response_format = [videoFormat];
    }

    if (Object.keys(generationConfig).length > 0) {
      geminiConfig.generation_config = generationConfig;
    }

    return geminiConfig;
  }

  /**
   * Transform universal message format to Interactions API input steps.
   */
  async transformUniMessageToModelInput(
    messages: UniMessage[],
    signal?: AbortSignal,
  ): Promise<Interactions.Step[]> {
    const steps: Interactions.Step[] = [];
    // A function_result must name its function (HTTP 400 without it), but a universal
    // tool_result carries only the call id, so remember each call's name.
    const callNames = new Map<string, string>();
    for (const [messageIndex, msg] of messages.entries()) {
      const messageStart = steps.length;
      // consecutive text and media of a message share one user_input or model_output step
      let content: Interactions.Content[] | null = null;
      // consecutive thinking items share one thought step, which ends at the item carrying
      // the signature: a stream closes every thought step with its signature
      let thought: {
        type: "thought";
        summary: TextImageBlocks;
        signature?: string;
      } | null = null;

      for (const item of msg.content_items) {
        if (
          item.type === "thinking.done" ||
          item.type === "inline_thinking.done"
        ) {
          content = null;
          const signature = item.fidelity?.signature;
          const summary: TextImageBlocks = [];
          if (item.type === "inline_thinking.done") {
            summary.push({
              type: "image",
              data: item.data.toString("base64"),
              mime_type: item.mime_type,
            });
          } else if (item.thinking) {
            summary.push({ type: "text", text: item.thinking });
          }
          if (summary.length === 0 && !signature) {
            continue;
          }

          if (thought === null) {
            thought = { type: "thought", summary: [] };
            steps.push(thought);
          }
          thought.summary.push(...summary);
          if (signature) {
            thought.signature = signature;
            thought = null;
          }
          continue;
        }

        thought = null;
        if ("fidelity" in item && item.fidelity?.signature) {
          // Histories recorded through generateContent carry the signature on the text,
          // image or call it came with and hold no thinking item; the Interactions API takes
          // it back as a thought step in front of that item (verified live 2026-09-16).
          steps.push({ type: "thought", signature: item.fidelity.signature });
          content = null;
          // A thought summary such a history holds is unsigned, and a turn opening with an unsigned
          // thought is rejected ("Request contains an invalid argument") while the same signature
          // on two thoughts is accepted (verified live 2026-09-17), so the opening thought takes it too.
          const first = steps[messageStart];
          if (first.type === "thought" && !first.signature) {
            first.signature = item.fidelity.signature;
          }
        }

        if (
          item.type === "text.done" ||
          item.type === "image_url.done" ||
          item.type === "inline_data.done"
        ) {
          let block: Interactions.Content;
          if (item.type === "text.done") {
            // an empty text block is rejected: "Missing text in content of type text"
            if (!item.text) {
              continue;
            }
            block = { type: "text", text: item.text };
          } else {
            const { data, mimeType } =
              item.type === "image_url.done"
                ? await this._getImageBytesAndMimeType(item.image_url, signal)
                : { data: item.data, mimeType: item.mime_type };
            // the block type follows the MIME type: image/jpeg is an image, application/pdf a document
            const kind = mimeType.split("/")[0];
            block = {
              type: ["image", "audio", "video"].includes(kind)
                ? kind
                : "document",
              data: data.toString("base64"),
              mime_type: mimeType,
            } as Interactions.Content;
          }

          if (content === null) {
            content = [];
            steps.push({
              type: msg.role === "user" ? "user_input" : "model_output",
              content,
            } as Interactions.Step);
          }
          content.push(block);
        } else if (item.type === "tool_call.done") {
          content = null;
          callNames.set(item.tool_call_id, item.name);
          // Histories from before ids were stored carry the name as the tool_call_id; replay
          // those without an id, because parallel calls sharing one id are rejected with a
          // 400 (verified live 2026-09-16).
          steps.push({
            type: "function_call",
            ...(item.tool_call_id !== item.name
              ? { id: item.tool_call_id }
              : {}),
            name: item.name,
            // Interactions takes the arguments as an object, so the text is parsed here only
            arguments: JSON.parse(item.arguments),
          } as Interactions.FunctionCallStep);
        } else if (item.type === "tool_result.done") {
          content = null;
          if (!item.tool_call_id) {
            throw new InvalidMessageError({
              client: this.constructor.name,
              message: "tool_call_id is required for tool result.",
              itemType: "tool_result",
            });
          }

          let result: Interactions.FunctionResultStep["result"] = item.text;
          if (item.images) {
            // an empty text block is rejected, while a result of images alone is accepted
            const resultContent: TextImageBlocks = item.text
              ? [{ type: "text", text: item.text }]
              : [];
            for (const imageUrl of item.images) {
              const imageData = await this._getImageBytesAndMimeType(
                imageUrl,
                signal,
              );
              resultContent.push({
                type: "image",
                data: imageData.data.toString("base64"),
                mime_type: imageData.mimeType,
              });
            }
            result = resultContent;
          }

          const functionName =
            callNames.get(item.tool_call_id) ?? item.tool_call_id;
          steps.push({
            type: "function_result",
            ...(item.tool_call_id !== functionName
              ? { call_id: item.tool_call_id }
              : {}),
            name: functionName,
            result,
          } as Interactions.FunctionResultStep);
        } else {
          throw new InvalidMessageError({
            client: this.constructor.name,
            message: `Unknown item: ${JSON.stringify(item)}`,
            itemType: (item as { type: string }).type,
          });
        }
      }

      if (steps.slice(messageStart).every((step) => step.type === "thought")) {
        throw new InvalidMessageError({
          client: this.constructor.name,
          message: `message ${messageIndex} has nothing ${this.constructor.name} can send`,
          messageIndex,
        });
      }

      // An image generation model (gemini-*-image) sometimes streams its text before its first
      // thought step, but the API takes a turn holding a thought back only when the turn opens
      // with one: "Model turns with images must start with a thought block" (verified live
      // 2026-09-16). A turn another provider produced holds no signed thought at all, which the
      // API rejects once the turn continues with its tool results (verified live 2026-09-16).
      // Both open with the placeholder signature Google documents for thoughts it did not
      // produce.
      const turn = steps.slice(messageStart);
      if (
        (turn.some((step) => step.type === "thought") &&
          turn[0].type !== "thought") ||
        (turn.some(
          (step) =>
            step.type === "model_output" || step.type === "function_call",
        ) &&
          !turn.some((step) => step.type === "thought" && step.signature))
      ) {
        steps.splice(messageStart, 0, {
          type: "thought",
          signature: "skip_thought_signature_validator",
        });
      }
    }

    return steps;
  }

  /**
   * Transform one Interactions API stream event into a universal event, its items identified by
   * step index. A step streams one item per run of a content kind: an image generation model's
   * thought summary can go text, image, text, which is three items. Every image or video delta is a
   * whole image or video and an item of its own, while audio streams in chunks of one item.
   */
  transformModelOutputToUniEvent(
    modelOutput: Interactions.InteractionSSEEvent,
  ): UniEvent {
    let eventType: EventType = "delta";
    const contentItems: EventContentItem[] = [];
    let usageMetadata: UsageMetadata | null = null;
    let finishReason: FinishReason | null = null;

    if (modelOutput.event_type === "step.start") {
      const step = modelOutput.step;
      if (step.type === "function_call") {
        // the start names the call; its arguments stream as deltas behind an empty object
        const startArguments =
          Object.keys(step.arguments ?? {}).length > 0
            ? JSON.stringify(step.arguments)
            : "";
        contentItems.push({
          type: "tool_call.delta",
          name: step.name,
          arguments: startArguments,
          tool_call_id: step.id,
          fidelity: { item_id: String(modelOutput.index) },
        });
      } else if (step.type === "thought" || step.type === "model_output") {
        // their content arrives in the step's deltas
      } else if (isDebugEnabled()) {
        throw new UnknownEventError({
          client: this.constructor.name,
          event: JSON.stringify(modelOutput),
        });
      }
    } else if (modelOutput.event_type === "step.delta") {
      const itemId = String(modelOutput.index);
      const delta = modelOutput.delta;
      if (delta.type === "thought_summary" && delta.content?.type === "text") {
        contentItems.push({
          type: "thinking.delta",
          thinking: delta.content.text,
          fidelity: { item_id: itemId },
        });
      } else if (
        delta.type === "thought_summary" &&
        delta.content?.type === "image"
      ) {
        // image generation models summarize their thinking with interim images too
        contentItems.push({
          type: "inline_thinking.delta",
          data: Buffer.from(delta.content.data || "", "base64"),
          mime_type: delta.content.mime_type || "image/jpeg",
          fidelity: { item_id: itemId },
        });
      } else if (delta.type === "thought_signature") {
        // the signature is the last delta of its thought step, and belongs to the item the
        // step ends with, an image one included
        contentItems.push({
          type: "thinking.delta",
          thinking: "",
          fidelity: { item_id: itemId, signature: delta.signature },
        });
      } else if (delta.type === "arguments_delta") {
        contentItems.push({
          type: "tool_call.delta",
          name: "",
          arguments: delta.arguments || "",
          tool_call_id: "",
          fidelity: { item_id: itemId },
        });
      } else if (delta.type === "text") {
        contentItems.push({
          type: "text.delta",
          text: delta.text,
          fidelity: { item_id: itemId },
        });
      } else if (delta.type === "image") {
        contentItems.push({
          type: "inline_data.delta",
          data: Buffer.from(delta.data || "", "base64"),
          mime_type: delta.mime_type || "image/jpeg",
          fidelity: { item_id: itemId },
        });
      } else if (delta.type === "video" && delta.uri) {
        // a video delivered by URI (delivery "uri", which needs store=true) goes out as its URI;
        // the Files API serves it only with the API key, so it is not downloaded here
        contentItems.push({
          type: "text.delta",
          text: delta.uri,
          fidelity: { item_id: itemId },
        });
      } else if (delta.type === "video") {
        // Gemini Omni sends its whole video, an MP4 with its audio, in one delta (verified live 2026-11-06)
        contentItems.push({
          type: "inline_data.delta",
          data: Buffer.from(delta.data || "", "base64"),
          mime_type: delta.mime_type || "video/mp4",
          fidelity: { item_id: itemId },
        });
      } else if (delta.type === "audio") {
        // TTS streams raw PCM in chunks; the MIME type carries the format a player needs. The
        // deltas stopped naming it on 2026-11-02, and headerless 16-bit PCM (audio/l16) is the
        // documented streaming default.
        contentItems.push({
          type: "inline_data.delta",
          data: Buffer.from(delta.data || "", "base64"),
          mime_type: `${delta.mime_type || "audio/l16"}; rate=${delta.sample_rate}; channels=${delta.channels}`,
          fidelity: { item_id: itemId },
        });
      } else if (isDebugEnabled()) {
        throw new UnknownEventError({
          client: this.constructor.name,
          event: JSON.stringify(modelOutput),
        });
      }
    } else if (modelOutput.event_type === "interaction.completed") {
      eventType = "stop";
      const statusMapping: { [key: string]: FinishReason } = {
        completed: "stop",
        requires_action: "tool_call",
        incomplete: "length",
      };
      finishReason = statusMapping[modelOutput.interaction.status] || "unknown";
      const usage = modelOutput.interaction.usage;
      // Each total is split by its *_by_modality list (MMSP-RFC-0012 §3): the image, video and
      // audio tokens in their own keys and the rest, text and documents, in text. total_input_tokens
      // and input_tokens_by_modality include the cached tokens; total_output_tokens excludes the
      // thoughts and holds the media tokens, except that an image streamed with thought summaries is
      // left out of it (193 output tokens beside 1,120 image tokens, verified live 2026-11-28), so a
      // total below its media tokens is the text alone. Each grounding query is a billed tool call.
      const media = (
        modalities: { modality?: string; tokens?: number }[] | undefined,
      ) => {
        const tokens = (modality: string) =>
          (modalities ?? [])
            .filter((entry) => entry.modality === modality)
            .reduce((sum, entry) => sum + (entry.tokens ?? 0), 0);
        return {
          image: tokens("image"),
          video: tokens("video"),
          audio: tokens("audio"),
        };
      };
      const cachedMedia = media(usage?.cached_tokens_by_modality);
      const inputMedia = media(usage?.input_tokens_by_modality);
      const outputMedia = media(usage?.output_tokens_by_modality);
      const groundingCalls = (usage?.grounding_tool_count ?? []).reduce(
        (sum, entry) => sum + (entry.count ?? 0),
        0,
      );
      usageMetadata = {
        cached_tokens:
          usage?.total_cached_tokens != null
            ? splitModalityCounts(usage.total_cached_tokens, cachedMedia)
            : null,
        prompt_tokens:
          usage?.total_input_tokens != null
            ? splitModalityCounts(
                usage.total_input_tokens - (usage.total_cached_tokens || 0),
                {
                  image: Math.max(inputMedia.image - cachedMedia.image, 0),
                  video: Math.max(inputMedia.video - cachedMedia.video, 0),
                  audio: Math.max(inputMedia.audio - cachedMedia.audio, 0),
                },
              )
            : null,
        thoughts_tokens:
          usage?.total_thought_tokens != null
            ? textCounts(usage.total_thought_tokens)
            : null,
        response_tokens:
          usage?.total_output_tokens != null ||
          outputMedia.image + outputMedia.video + outputMedia.audio > 0 ||
          groundingCalls > 0
            ? {
                ...splitModalityCounts(
                  usage?.total_output_tokens ?? 0,
                  outputMedia,
                ),
                tool: groundingCalls,
              }
            : null,
      };
    } else if (modelOutput.event_type === "error" && modelOutput.error) {
      // Neither Interactions SDK raises on an error event inside an open stream, so the provider's
      // failure is raised here rather than lost; an error event without an error, which the Python
      // SDK makes of a gateway heartbeat, stays with the unknown-event guard.
      throw new ProviderStreamError({
        client: this.constructor.name,
        code: modelOutput.error.code ?? null,
        message: `Gemini stream error ${modelOutput.error.code}: ${modelOutput.error.message}`,
      });
    } else if (
      [
        "interaction.created",
        "interaction.status_update",
        "step.stop",
      ].includes(modelOutput.event_type)
    ) {
      // the interaction's lifecycle carries nothing universal, and a step needs no stop: its
      // last item is done when the next step begins or the stream ends
    } else if (isDebugEnabled()) {
      throw new UnknownEventError({
        client: this.constructor.name,
        event: JSON.stringify(modelOutput),
      });
    }
    // the API adds event, step and delta types over time, and killing a long generation
    // over one costs more than dropping it

    return {
      role: "assistant",
      event_type: eventType,
      content_items: contentItems,
      usage_metadata: usageMetadata,
      finish_reason: finishReason,
    };
  }

  private async *_embedMessagesInternal(options: {
    messages: UniMessage[];
    config: UniConfig;
    signal?: AbortSignal;
  }): AsyncGenerator<UniEvent> {
    // the Interactions API does not serve embedding models (HTTP 404, verified live
    // 2026-09-16), so they stay on embedContent
    const contents: Content[] = [];
    for (const msg of options.messages) {
      const parts: Part[] = [];
      for (const item of msg.content_items) {
        if (item.type === "text.done") {
          parts.push({ text: item.text });
        } else if (item.type === "image_url.done") {
          const imageData = await this._getImageBytesAndMimeType(
            item.image_url,
            options.signal,
          );
          parts.push({
            inlineData: {
              mimeType: imageData.mimeType,
              data: imageData.data.toString("base64"),
            },
          });
        } else if (item.type === "inline_data.done") {
          parts.push({
            inlineData: {
              mimeType: item.mime_type,
              data: item.data.toString("base64"),
            },
          });
        } else {
          throw new InvalidMessageError({
            client: this.constructor.name,
            message: `Unknown item: ${JSON.stringify(item)}`,
            itemType: (item as { type: string }).type,
          });
        }
      }
      contents.push({
        role: msg.role === "user" ? "user" : "model",
        parts,
      });
    }

    const geminiConfig: EmbedContentConfig = { abortSignal: options.signal };
    if (options.config.embedding_config?.dimensions != null) {
      geminiConfig.outputDimensionality =
        options.config.embedding_config.dimensions;
    }

    const result = await this._client.models.embedContent({
      model: this._model,
      contents,
      config: geminiConfig,
    });

    yield {
      role: "assistant",
      event_type: "stop",
      content_items:
        result.embeddings?.map((embedding) => ({
          type: "embedding.delta" as const,
          embedding: embedding.values ?? [],
        })) ?? [],
      usage_metadata: {
        cached_tokens: null,
        prompt_tokens:
          result.metadata?.billableCharacterCount != null
            ? textCounts(result.metadata.billableCharacterCount)
            : null,
        thoughts_tokens: null,
        response_tokens: null,
      },
      finish_reason: "stop",
    };
  }

  /**
   * Stream generate through the Interactions API with unified conversion methods.
   */
  async *_streamingResponseInternal(options: {
    messages: UniMessage[];
    config: UniConfig;
    signal?: AbortSignal;
  }): AsyncGenerator<UniEvent> {
    if (this._model.toLowerCase().includes("embedding")) {
      yield* this._embedMessagesInternal(options);
      return;
    }

    // A TTS model synthesizes a single text turn: a conversation comes back as "Multiturn chat
    // is not enabled for this model" and an audio part as "Audio input modality is not enabled
    // for this model" (verified live 2026-08-20), so only the newest message is sent and the
    // audio a stateful session records stays out of the request.
    let messages = options.messages;
    if (this._model.toLowerCase().includes("tts")) {
      messages = messages.slice(-1);
      const invalidItem = messages
        .flatMap((message) => message.content_items)
        .find((item) => item.type !== "text.done");
      if (invalidItem) {
        throw new UnsupportedContentError({
          client: this.constructor.name,
          itemType: invalidItem.type,
          message: `Gemini TTS only supports text input, got content item type=${JSON.stringify(invalidItem.type)}.`,
        });
      }
    }

    // Gemini Omni makes one video from one request (its text and images); editing an earlier video
    // through the conversation is not supported, so only the newest message is sent, as for TTS
    if (this._model.includes("gemini-omni")) {
      messages = messages.slice(-1);
    }

    const geminiConfig = this.transformUniConfigToModelConfig(options.config);
    let input = await this.transformUniMessageToModelInput(
      messages,
      options.signal,
    );

    // Gemini 3.8 TTS takes each speaker's turn as its own text block carrying the speaker as
    // metadata, and rejects "Name: line" labels in a two-speaker request, while 3.1 TTS rejects
    // the metadata (both verified live 2026-09-30), so only 3.8 gets the script split into turns.
    const speakers = (options.config.tts_config ?? []).map(
      (entry) => entry.speaker ?? "",
    );
    if (
      this._model.toLowerCase().includes("tts") &&
      this._model.includes("gemini-3.8") &&
      speakers.length === 2
    ) {
      const script = messages[messages.length - 1].content_items
        .map((item) => (item.type === "text.done" ? item.text : ""))
        .join("\n");
      input = [
        {
          type: "user_input",
          content: speakerTurns(script, speakers, this.constructor.name).map(
            ([speaker, turn]) => ({
              type: "text",
              text: turn,
              annotations: [{ type: "speech_metadata", speaker }],
            }),
          ),
        },
      ] as unknown as typeof input;
    }

    const stream = await this._client.interactions.create(
      { ...geminiConfig, input, stream: true },
      { signal: options.signal },
    );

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
    for await (const model of await this._client.models.list()) {
      // the API returns path-qualified names: models/gemini-3.7-flash,
      // publishers/google/models/gemini-3.7-flash
      const id = model.name?.split("/").pop();
      if (id) {
        models.push(id);
      }
    }

    return models;
  }
}
