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

/**
 * Thinking level for model reasoning.
 */
export enum ThinkingLevel {
  NONE = "none",
  LOW = "low",
  MEDIUM = "medium",
  HIGH = "high",
  XHIGH = "xhigh",
  MAX = "max",
}

/**
 * Prompt cache configuration for Claude models.
 */
export enum PromptCaching {
  ENABLE = "enable",
  DISABLE = "disable",
  ENHANCE = "enhance",
}

export type ToolChoice = ("auto" | "required" | "none") | string[];
export type Role = "user" | "assistant";
// A stream is any number of "delta" events closed by exactly one "stop" event, which carries the
// usage and the finish reason; a caller can tell a running stream from a finished one by it.
export type EventType = "delta" | "stop";
export type FinishReason = "stop" | "length" | "tool_call" | "unknown";
export type AspectRatio =
  "1:1" | "2:3" | "3:2" | "3:4" | "4:3" | "9:16" | "16:9" | "21:9";
export type ImageResolution = "1K" | "2K";
export type VideoResolution = "360p" | "720p" | "1080p" | "4K";

/**
 * Arbitrary JSON-style payload of wire-fidelity data recorded by a client,
 * such as thinking signatures, phase labels, or the upstream reasoning field
 * name. Opaque to consumers: pass it back unchanged so a replay reproduces
 * the original wire message.
 */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type Fidelity = Record<string, any>;

// Complete items. A message holds only these, and a stream closes every item it streams with one.

export interface TextDoneItem {
  type: "text.done";
  text: string;
  fidelity?: Fidelity;
}

export interface ImageUrlDoneItem {
  type: "image_url.done";
  image_url: string;
}

export interface InlineDataDoneItem {
  type: "inline_data.done";
  data: Buffer;
  mime_type: string;
  fidelity?: Fidelity;
}

export interface ThinkingDoneItem {
  type: "thinking.done";
  thinking: string;
  fidelity?: Fidelity;
}

export interface InlineThinkingDoneItem {
  type: "inline_thinking.done";
  data: Buffer;
  mime_type: string;
  fidelity?: Fidelity;
}

export interface ToolCallDoneItem {
  type: "tool_call.done";
  name: string;
  // the JSON text of the arguments, an object, as the model wrote it: a parse turns each number into
  // one of the language's own, so nothing between the model and the caller parses it
  arguments: string;
  tool_call_id: string;
  fidelity?: Fidelity;
}

export interface ToolResultDoneItem {
  type: "tool_result.done";
  text: string;
  images?: string[];
  tool_call_id: string;
}

export interface EmbeddingDoneItem {
  type: "embedding.done";
  embedding: number[];
}

/**
 * One web page a web tool returned.
 */
export interface WebData {
  title: string;
  // the page's text: its Markdown body for a fetch, its summary for a search result
  content: string;
  url: string;
}

export interface WebtoolDoneItem {
  type: "webtool.done";
  // a search's results in rank order, or the one page a fetch read
  webdata: WebData[];
}

export type ContentItem =
  | TextDoneItem
  | ImageUrlDoneItem
  | InlineDataDoneItem
  | ThinkingDoneItem
  | InlineThinkingDoneItem
  | ToolCallDoneItem
  | ToolResultDoneItem
  | EmbeddingDoneItem
  | WebtoolDoneItem;

// Streamed fragments. One or more deltas of a kind are followed by the done item of that kind;
// at most one delta of an item carries fidelity, and it equals the done item's fidelity.

export interface TextDeltaItem {
  type: "text.delta";
  text: string;
  fidelity?: Fidelity;
}

export interface InlineDataDeltaItem {
  type: "inline_data.delta";
  data: Buffer;
  mime_type: string;
  fidelity?: Fidelity;
}

export interface ThinkingDeltaItem {
  type: "thinking.delta";
  thinking: string;
  fidelity?: Fidelity;
}

export interface InlineThinkingDeltaItem {
  type: "inline_thinking.delta";
  data: Buffer;
  mime_type: string;
  fidelity?: Fidelity;
}

export interface ToolCallDeltaItem {
  type: "tool_call.delta";
  // non-empty on the first delta of a call only
  name: string;
  // a fragment of the raw arguments JSON string
  arguments: string;
  // non-empty on the first delta of a call only
  tool_call_id: string;
  fidelity?: Fidelity;
}

export interface EmbeddingDeltaItem {
  type: "embedding.delta";
  embedding: number[];
}

export interface WebtoolDeltaItem {
  type: "webtool.delta";
  webdata: WebData[];
}

export type DeltaContentItem =
  | TextDeltaItem
  | InlineDataDeltaItem
  | ThinkingDeltaItem
  | InlineThinkingDeltaItem
  | ToolCallDeltaItem
  | EmbeddingDeltaItem
  | WebtoolDeltaItem;

export type EventContentItem = DeltaContentItem | ContentItem;

/**
 * A modality a usage count is split by. `tool` counts billed calls or requests, never tokens.
 */
export type UsageModality = "text" | "image" | "video" | "audio" | "tool";

/**
 * One usage bucket split by modality. All five keys are always present; 0 where nothing of that
 * modality was counted. text/image/video/audio are tokens; tool is a number of billed calls or
 * requests and is non-zero only in `response_tokens`.
 */
export interface ModalityCounts {
  text: number;
  image: number;
  video: number;
  audio: number;
  tool: number;
}

/**
 * Usage metadata for model response. A bucket is null only when the endpoint reports nothing for
 * it and it holds no billed quantity.
 */
export interface UsageMetadata {
  /** Input served from cache. */
  cached_tokens: ModalityCounts | null;
  /** Input not served from cache. */
  prompt_tokens: ModalityCounts | null;
  /** Thinking (normally text only). */
  thoughts_tokens: ModalityCounts | null;
  /** The answer, every modality, plus billed tool calls in `tool`. */
  response_tokens: ModalityCounts | null;
}

/** A bucket with every modality at 0. */
export function emptyModalityCounts(): ModalityCounts {
  return { text: 0, image: 0, video: 0, audio: 0, tool: 0 };
}

/** A bucket holding `n` text tokens and nothing else: a vendor total with no modality breakdown. */
export function textCounts(n: number): ModalityCounts {
  return { text: n, image: 0, video: 0, audio: 0, tool: 0 };
}

/** The tokens of a bucket: text + image + video + audio. `tool` (calls, not tokens) is excluded; null is 0. */
export function sumModalityCounts(c: ModalityCounts | null | undefined): number {
  if (!c) return 0;
  return c.text + c.image + c.video + c.audio;
}

/** Adds two buckets key by key; a null bucket counts as all zeros. */
export function addModalityCounts(
  a: ModalityCounts | null | undefined,
  b: ModalityCounts | null | undefined,
): ModalityCounts {
  const x = a ?? emptyModalityCounts();
  const y = b ?? emptyModalityCounts();
  return {
    text: x.text + y.text,
    image: x.image + y.image,
    video: x.video + y.video,
    audio: x.audio + y.audio,
    tool: x.tool + y.tool,
  };
}

/**
 * Universal message format for LLM communication.
 */
export interface UniMessage {
  role: Role;
  content_items: ContentItem[];
  usage_metadata?: UsageMetadata | null;
  finish_reason?: FinishReason | null;
  created_at?: number;
}

/**
 * Universal event format for streaming responses: a "delta" event carries exactly one delta or
 * done item and no usage or finish reason; the one "stop" event that ends every successful
 * stream carries no items and both.
 */
export interface UniEvent {
  role: Role;
  event_type: EventType;
  content_items: EventContentItem[];
  usage_metadata: UsageMetadata | null;
  finish_reason: FinishReason | null;
  created_at?: number;
}

/**
 * Available tool schema.
 */
export interface ToolSchema {
  name: string;
  description: string;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  parameters?: Record<string, any>;
}

/**
 * Image generation configuration for models that support image output.
 */
export interface ImageConfig {
  aspect_ratio?: AspectRatio;
  resolution?: ImageResolution;
}

/**
 * Video generation configuration for models that support video output.
 */
export interface VideoConfig {
  aspect_ratio?: AspectRatio;
  resolution?: VideoResolution;
  // whole seconds
  duration?: number;
}

/**
 * Speaker and voice assignment for TTS.
 */
export interface SpeakerConfig {
  voice: string;
  speaker?: string;
}

/**
 * Embedding generation configuration.
 */
export interface EmbeddingConfig {
  dimensions?: number;
}

/**
 * Web search configuration.
 */
export interface WebtoolConfig {
  // how many results a search returns; a fetch reads one page whatever it is
  count?: number;
}

/**
 * Universal configuration format for LLM requests.
 */
export interface UniConfig {
  max_tokens?: number;
  temperature?: number;
  tools?: ToolSchema[];
  thinking_summary?: boolean;
  thinking_level?: ThinkingLevel;
  tool_choice?: ToolChoice;
  system_prompt?: string;
  prompt_caching?: PromptCaching;
  // the conversation a request belongs to, recommended on every request since one stable id per
  // conversation raises the prompt cache hit rate: openai-official, openai-responses, openai-chat
  // (with its vLLM adapter), moonshot-official and minimax-official send it as prompt_cache_key,
  // beyond 64 characters as its SHA-256 hex digest; every other client ignores it, and so does
  // every client for an empty string
  session_id?: string;
  // fast processing at premium pricing: openai-official, openai-responses, openai-chat (with its
  // vLLM adapter), google-official and minimax-official send service_tier="priority";
  // anthropic-official and ant-messages send speed="fast"; google-genai, deepseek-official,
  // moonshot-official, zai-official, openai-embedding, openai-image, openai-speech,
  // openai-transcription, deepseek-webtool, deepseek-speech, deepseek-transcription,
  // dashscope-video and jina-webtool raise UnsupportedParameterError, and so does a sending
  // client for a model without a fast tier
  fast_mode?: boolean;
  image_config?: ImageConfig;
  video_config?: VideoConfig;
  tts_config?: SpeakerConfig[];
  embedding_config?: EmbeddingConfig;
  webtool_config?: WebtoolConfig;
  trace_id?: string;
}
