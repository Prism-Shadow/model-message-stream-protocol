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
 * MMSP over HTTP, as the MMSP server serves it and the mmsp client speaks it.
 *
 * A client's base URL ends with `/v1`, and the client appends `/stream` and `/models`.
 * `POST /v1/stream` takes `{"model", "messages", "config"}` and answers with server-sent events:
 * one `data: <UniEvent JSON>` per public event, then `data: [DONE]`. `GET /v1/models` lists the
 * models of the server's table in OpenAI's list shape (`{"object": "list", "data": [{"id": ...},
 * ...]}`), and a model id not in the table is a 404 NotFoundError. The server's request counts
 * and latencies are read by the playground's server page in-process or by `GET /v1/metrics`. A
 * server with keys wants `Authorization: Bearer <key>` on every `/v1/` request. JSON has no bytes,
 * so every Buffer goes out as base64 text, and only the `data` of `inline_data.*` and
 * `inline_thinking.*` items, the protocol's byte fields, is decoded back; a usage a peer of MMSP
 * 0.5 sends has numbers for buckets, and is read as text tokens. While the model is
 * silent, the server writes an SSE comment every KEEPALIVE_SECONDS, which a reader skips; it keeps
 * proxies and clients from timing out a long thought. An error is `{"error": {"type", "message",
 * ...fields}}`: the body of an HTTP error before a stream starts, an event followed by
 * `data: [DONE]` once it has. Every MMSP error travels with its fields; the mmsp client raises
 * every error the server reports as an UpstreamError carrying the object.
 */

import {
  ApiKeyRequiredError,
  ConcurrentCallError,
  EmptyResponseError,
  IncompleteStreamError,
  InvalidMessageError,
  ProviderStreamError,
  RoutingError,
  StreamProtocolError,
  ToolCallArgumentParseError,
  UnknownEventError,
  UnsupportedContentError,
  UnsupportedOperationError,
  UnsupportedParameterError,
  UpstreamError,
} from "./errors";
import { normalizeLegacyUsage } from "./integration/legacyUsage";

export const DEFAULT_HOST = "127.0.0.1";
export const DEFAULT_PORT = 25752;
// a base URL ends with it, as OpenAI's and vLLM's do
export const API_PREFIX = "/v1";
export const DEFAULT_BASE_URL = "http://127.0.0.1:25752/v1";
// what a client appends to its base URL
export const STREAM_ROUTE = "/stream";
export const MODELS_ROUTE = "/models";
// what the server serves: API_PREFIX and the route
export const STREAM_PATH = "/v1/stream";
export const MODELS_PATH = "/v1/models";
export const METRICS_PATH = "/v1/metrics";
export const KEEPALIVE_SECONDS = 15;

/**
 * The base URL a client of a server listening on host and port uses.
 *
 * @param host - The host the server listens on; an IPv6 address goes in brackets
 * @param port - The port it listens on
 * @returns `http://host:port/v1`
 */
export function serverBaseUrl(host: string, port: number): string {
  return `http://${host.includes(":") ? `[${host}]` : host}:${port}${API_PREFIX}`;
}

// an event, a message, an item or an error as JSON parsed it
// eslint-disable-next-line @typescript-eslint/no-explicit-any
type WireRecord = Record<string, any>;

/**
 * A copy of a value with every Buffer in it, wherever it sits, as base64 text.
 *
 * @param value - A UniEvent, a UniMessage, or any part of one
 * @returns The value, ready for JSON.stringify
 */
export function encodeWire(value: unknown): unknown {
  if (Buffer.isBuffer(value)) {
    return value.toString("base64");
  }
  if (Array.isArray(value)) {
    return value.map(encodeWire);
  }
  if (value !== null && typeof value === "object") {
    return Object.fromEntries(
      Object.entries(value).map(([key, field]) => [key, encodeWire(field)]),
    );
  }
  return value;
}

/**
 * A copy of a UniEvent or UniMessage parsed from JSON, with the base64 `data` of its
 * `inline_data.*` and `inline_thinking.*` items decoded back into a Buffer. A peer of MMSP 0.5, a
 * server or a client, sends a usage whose buckets are numbers; each number is read as text
 * tokens, as `normalizeLegacyUsage` reads an old trace file, until MMSP 1.0 (MMSP-RFC-0012 §8).
 * No other field is touched: a Buffer an old history kept inside a fidelity stays text.
 *
 * @param record - The parsed event or message
 * @returns The record with its byte fields restored and its usage in the current shape
 */
export function decodeWire<T>(record: T): T {
  const wireRecord = record as WireRecord;
  const items: WireRecord[] = wireRecord.content_items || [];
  const decoded: WireRecord = {
    ...wireRecord,
    content_items: items.map((item) =>
      (item.type.startsWith("inline_data.") ||
        item.type.startsWith("inline_thinking.")) &&
      typeof item.data === "string"
        ? { ...item, data: Buffer.from(item.data, "base64") }
        : item,
    ),
  };
  if (wireRecord.usage_metadata) {
    decoded.usage_metadata = normalizeLegacyUsage(wireRecord.usage_metadata);
  }
  return decoded as T;
}

/**
 * The wire form of an error a stream or a listing raised.
 *
 * The MMSP errors carry their fields, which the mmsp client's UpstreamError holds in `error`.
 * Anything else is named by its class, with the upstream's HTTP status when it carries one.
 *
 * @param error - What was thrown
 * @returns The object that goes under `"error"`
 */
export function toWireError(error: unknown): Record<string, unknown> {
  if (error instanceof UnsupportedParameterError) {
    return {
      type: "UnsupportedParameterError",
      message: error.message,
      client: error.client,
      parameter: error.parameter,
    };
  }
  if (error instanceof UnsupportedOperationError) {
    return {
      type: "UnsupportedOperationError",
      message: error.message,
      client: error.client,
      operation: error.operation,
    };
  }
  if (error instanceof EmptyResponseError) {
    return {
      type: "EmptyResponseError",
      message: error.message,
      client: error.client,
      finish_reason: error.finishReason,
      usage_metadata: error.usageMetadata,
    };
  }
  if (error instanceof IncompleteStreamError) {
    return {
      type: "IncompleteStreamError",
      message: error.message,
      client: error.client,
      missing: error.missing,
      finish_reason: error.finishReason,
      usage_metadata: error.usageMetadata,
    };
  }
  if (error instanceof StreamProtocolError) {
    return {
      type: "StreamProtocolError",
      message: error.message,
      client: error.client,
    };
  }
  if (error instanceof ToolCallArgumentParseError) {
    return {
      type: "ToolCallArgumentParseError",
      message: error.message,
      client: error.client,
      tool_name: error.toolName,
      tool_call_id: error.toolCallId,
      raw_arguments_length: error.rawArgumentsLength,
      raw_arguments_preview: error.rawArgumentsPreview,
    };
  }
  if (error instanceof ApiKeyRequiredError) {
    return {
      type: "ApiKeyRequiredError",
      message: error.message,
      client: error.client,
      client_type: error.clientType,
      api_key_env: error.apiKeyEnv,
      base_url_env: error.baseUrlEnv,
      base_url: error.baseUrl,
    };
  }
  if (error instanceof RoutingError) {
    return {
      type: "RoutingError",
      message: error.message,
      model: error.model,
      client_type: error.clientType,
    };
  }
  if (error instanceof InvalidMessageError) {
    return {
      type: "InvalidMessageError",
      message: error.message,
      client: error.client,
      item_type: error.itemType,
      message_index: error.messageIndex,
    };
  }
  if (error instanceof UnsupportedContentError) {
    return {
      type: "UnsupportedContentError",
      message: error.message,
      client: error.client,
      item_type: error.itemType,
    };
  }
  if (error instanceof UnknownEventError) {
    return {
      type: "UnknownEventError",
      message: error.message,
      client: error.client,
      event: error.event,
    };
  }
  if (error instanceof ProviderStreamError) {
    return {
      type: "ProviderStreamError",
      message: error.message,
      client: error.client,
      code: error.code,
    };
  }
  if (error instanceof ConcurrentCallError) {
    return {
      type: "ConcurrentCallError",
      message: error.message,
      client: error.client,
    };
  }
  if (error instanceof UpstreamError) {
    // a server whose upstream is another MMSP server passes on what that server reported
    return {
      type: "UpstreamError",
      message: error.message,
      client: error.client,
      status: error.status,
      error_type: error.errorType,
      error: error.error,
    };
  }
  if (!(error instanceof Error)) {
    return { type: "Error", message: String(error) };
  }

  const wire: Record<string, unknown> = {
    type: error.constructor.name,
    message: error.message || error.constructor.name,
  };
  // the SDKs' API errors carry the upstream's HTTP status, which tells a rejected key or a
  // rate limit apart without parsing the message
  const status = (error as { status?: unknown }).status;
  if (Number.isInteger(status)) {
    wire.status = status;
  }
  return wire;
}
