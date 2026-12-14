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
  ConcurrentCallError,
  EmptyResponseError,
  IncompleteStreamError,
  InvalidMessageError,
  StreamProtocolError,
  toolCallArgumentsError,
  UnknownEventError,
} from "./errors";
import type { Tracer } from "./integration/tracer";
import { normalizeLegacyMessages } from "./legacy";
import type { ClientPlugin } from "./plugin";
import { StreamItems } from "./streamItems";
import { ClientThinking, appliedThinkingLevelOf } from "./thinkingLevels";
import {
  ContentItem,
  DeltaContentItem,
  FinishReason,
  UniConfig,
  UniEvent,
  UniMessage,
  UsageMetadata,
} from "./types";
import { isDebugEnabled } from "./utils";

/**
 * Stamp each message that has no created_at with the time it is sent, on the caller's own object.
 */
export function stampCreatedAt(messages: UniMessage[]): void {
  for (const message of messages) {
    if (message.created_at == null) {
      message.created_at = Date.now();
    }
  }
}

/**
 * A deep copy of a message or a list of them. A Buffer stays a Buffer: structuredClone would
 * return a bare Uint8Array, whose toString("base64") the clients call is a list of numbers.
 */
function deepCopy(value: unknown): unknown {
  if (value instanceof Uint8Array) {
    return Buffer.isBuffer(value) ? Buffer.from(value) : value.slice();
  }
  if (Array.isArray(value)) {
    return value.map(deepCopy);
  }
  if (value !== null && typeof value === "object") {
    return Object.fromEntries(
      Object.entries(value).map(([key, field]) => [key, deepCopy(field)]),
    );
  }
  return value;
}

/**
 * The wire event's own type (`type`, `event_type` or a chunk's `object`), then `detail`.
 */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
function wireType(event: any, detail?: string): string | null {
  let name: string | null = null;
  for (const key of ["type", "event_type", "object"]) {
    const value =
      event != null && typeof event === "object" ? event[key] : undefined;
    if (typeof value === "string" && value) {
      name = value;
      break;
    }
  }
  return [name, detail].filter((part) => part).join("/") || null;
}

/**
 * Abstract base class for LLM clients.
 *
 * All model-specific clients must inherit from this class and implement
 * the required abstract methods for complete SDK abstraction.
 */
export abstract class LLMClient {
  protected _model: string;
  private _history: UniMessage[];
  // the stateful call that holds the history until its stop event, its end or its abort, if any
  private _inFlight: { signal?: AbortSignal } | null;
  // the plugins the client runs, built in its constructor from its plugins/ folder (MMSP-RFC-0009 §9)
  protected _plugins: readonly ClientPlugin[] = [];
  // the onUnknownEvent callback AutoLLMClient was given, if any (MMSP-RFC-0013 §3.1)
  _onUnknownEvent?: (report: UnknownEventError) => void;

  // the client's level mapping, from its folder's thinking module; null where it sends no
  // thinking parameter (MMSP-RFC-0014)
  protected static _thinking: ClientThinking | null = null;

  constructor() {
    this._model = "";
    this._history = [];
    this._inFlight = null;
  }

  /**
   * Transform universal configuration to model-specific configuration.
   */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  abstract transformUniConfigToModelConfig(config: UniConfig): any;

  /**
   * Transform universal messages to the model's input format (Gemini's Content list, OpenAI's
   * messages array).
   */
  abstract transformUniMessageToModelInput(
    messages: UniMessage[],
    signal?: AbortSignal,
  ): any; // eslint-disable-line @typescript-eslint/no-explicit-any

  /**
   * Transform one event of the provider's stream into a universal event, which the base class
   * turns into the public stream.
   *
   * content_items holds the deltas the wire event carries, in wire order, and never a done item:
   * the base class closes an item when the next one begins or the stream ends. The deltas of one
   * item are contiguous and carry the same `fidelity.item_id`, the provider's id for the item
   * where it has one, which never reaches the public stream. Its event_type is "stop" on the wire
   * events that report usage_metadata and/or finish_reason, in pieces the base class merges field
   * by field, and "delta" otherwise; a "delta" event carries neither. It is an empty delta event
   * when the wire event carries nothing universal.
   */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  abstract transformModelOutputToUniEvent(modelOutput: any): UniEvent;

  /**
   * Skip a wire event, or content inside one, that the client neither maps nor lists as ignored:
   * raise UnknownEventError with MMSP_DEBUG set (MMSP-RFC-0003 §4.1), otherwise hand the error,
   * unraised, to the onUnknownEvent callback, if any (MMSP-RFC-0013 §3.1). `detail` names the
   * unknown item, block or delta type, or delta field, inside a known event.
   */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  protected _skipUnrecognized(event: any, detail?: string): void {
    const debug = isDebugEnabled();
    if (!debug && !this._onUnknownEvent) {
      return;
    }
    const report = new UnknownEventError({
      client: this.constructor.name,
      event: typeof event === "string" ? event : JSON.stringify(event),
      eventType: wireType(event, detail),
    });
    if (debug) {
      throw report;
    }
    this._onUnknownEvent?.(report);
  }

  /**
   * Concatenate a stream of universal events into a single universal message.
   *
   * @param events - List of universal events from streaming response
   * @returns Complete universal message object: every done item in stream order, with the
   *   usage, finish reason and timestamp of the stop event
   */
  concatUniEventsToUniMessage(events: UniEvent[]): UniMessage {
    const contentItems: ContentItem[] = [];
    let stopEvent: UniEvent | null = null;
    for (const event of events) {
      if (event.event_type === "stop") {
        stopEvent = event;
        continue;
      }
      for (const item of event.content_items) {
        if (item.type.endsWith(".done")) {
          contentItems.push(item as ContentItem);
        }
      }
    }

    return {
      role: "assistant",
      content_items: contentItems,
      usage_metadata: stopEvent?.usage_metadata ?? null,
      finish_reason: stopEvent?.finish_reason ?? null,
      created_at: stopEvent?.created_at,
    };
  }

  /**
   * Internal method to handle streaming response.
   *
   * Each model client implements it to send the request and yield one universal event per event
   * of the provider's stream; streamingResponse turns them into the public stream.
   */
  abstract _streamingResponseInternal(options: {
    messages: UniMessage[];
    config: UniConfig;
    signal?: AbortSignal;
  }): AsyncGenerator<UniEvent>;

  /**
   * List the model ids the configured endpoint serves, in the order the endpoint returned them.
   */
  abstract listModels(): Promise<string[]>;

  /**
   * Generate content in streaming mode (stateless).
   *
   * @param options - Object containing messages and config
   * @yields Delta events, each carrying one delta or done item, then exactly one stop event
   *   carrying the usage and the finish reason
   * @throws InvalidMessageError A message has no content items, before anything is sent.
   * @throws UnsupportedParameterError The trace_id leads outside the tracer's cache directory,
   *   before anything is sent.
   */
  async *streamingResponse(options: {
    messages: UniMessage[];
    config: UniConfig;
    signal?: AbortSignal;
  }): AsyncGenerator<UniEvent> {
    const { messages, config } = options;
    const clientName = this.constructor.name;

    stampCreatedAt(messages);
    const requestMessages = normalizeLegacyMessages(messages);
    for (const [index, message] of requestMessages.entries()) {
      if (message.content_items.length === 0) {
        throw new InvalidMessageError({
          client: clientName,
          message: `message ${index} has nothing ${clientName} can send`,
          messageIndex: index,
        });
      }
      for (const item of message.content_items) {
        // a replay sends the text as it is, or parses it where the wire takes an object
        const reason =
          item.type === "tool_call.done"
            ? toolCallArgumentsError(item.arguments)
            : null;
        if (reason !== null) {
          throw new InvalidMessageError({
            client: clientName,
            message: `message ${index} has a tool call whose arguments are not the JSON text of an object: ${reason}`,
            itemType: "tool_call.done",
            messageIndex: index,
          });
        }
      }
    }

    // an unlisted level runs as its listed one without an error; MMSP_DEBUG names the swap
    // (MMSP-RFC-0014 §3.6)
    if (config.thinking_level !== undefined && isDebugEnabled()) {
      const applied = appliedThinkingLevelOf(
        (this.constructor as typeof LLMClient)._thinking,
        this._model,
        config.thinking_level,
      );
      if (applied !== undefined && applied !== config.thinking_level) {
        console.warn(
          `MMSP thinking level ${config.thinking_level} runs as ${applied} on ${this._model} (${clientName})`,
        );
      }
    }

    let tracer: Tracer | null = null;
    if (config.trace_id) {
      // refused before the request, so that a trace the tracer would not save spends no tokens
      tracer = new (await import("./integration/tracer")).Tracer();
      tracer.resolveTracePath(config.trace_id, clientName);
    }

    // a client yields deltas only: every one goes out as it arrives, in an event of its own, and
    // StreamItems closes each item with its done item when the next item begins or the stream
    // ends; the usage and finish reason of the client's stop events merge into the one public stop
    const items = new StreamItems(clientName);
    const doneItems: ContentItem[] = [];
    let usageMetadata: UsageMetadata | null = null;
    let finishReason: FinishReason | null = null;
    for await (const event of this._streamingResponseInternal({
      messages: requestMessages,
      config,
      signal: options.signal,
    })) {
      if (
        event.event_type === "delta" &&
        (event.usage_metadata != null || event.finish_reason != null)
      ) {
        throw new StreamProtocolError({
          client: clientName,
          message: "a delta event carries usage_metadata or finish_reason",
        });
      }

      // yielded one by one, so the deltas of an event reach the caller even when a later one fails
      for (const delta of event.content_items) {
        for (const item of items.delta(delta as DeltaContentItem)) {
          if (item.type.endsWith(".done")) {
            doneItems.push(item as ContentItem);
          }
          yield {
            role: "assistant",
            event_type: "delta",
            content_items: [item],
            usage_metadata: null,
            finish_reason: null,
            created_at: Date.now(),
          };
        }
      }

      if (event.usage_metadata) {
        const usage: UsageMetadata = usageMetadata ?? {
          cached_tokens: null,
          prompt_tokens: null,
          thoughts_tokens: null,
          response_tokens: null,
        };
        for (const field of [
          "cached_tokens",
          "prompt_tokens",
          "thoughts_tokens",
          "response_tokens",
        ] as const) {
          if (event.usage_metadata[field] != null) {
            usage[field] = event.usage_metadata[field];
          }
        }
        usageMetadata = usage;
      }
      if (event.finish_reason) {
        finishReason = event.finish_reason;
      }
    }
    // the openai and anthropic SDKs end their stream quietly when the signal aborts their request,
    // so an abort is thrown here: no done items, no stop, nothing recorded
    options.signal?.throwIfAborted();

    // the item still streaming is done
    for (const item of items.end()) {
      doneItems.push(item);
      yield {
        role: "assistant",
        event_type: "delta",
        content_items: [item],
        usage_metadata: null,
        finish_reason: null,
        created_at: Date.now(),
      };
    }

    const missing: string[] = [];
    if (usageMetadata === null) {
      missing.push("usage_metadata");
    }
    if (finishReason === null) {
      missing.push("finish_reason");
    }
    if (missing.length > 0) {
      throw new IncompleteStreamError({
        client: clientName,
        missing,
        finishReason,
        usageMetadata,
      });
    }
    // replaying a thinking-only assistant message on the next turn fails with a 400 error
    const thinkingOnly = doneItems.every(
      (item) =>
        item.type === "thinking.done" || item.type === "inline_thinking.done",
    );
    if (thinkingOnly) {
      throw new EmptyResponseError({
        client: clientName,
        finishReason,
        usageMetadata,
      });
    }

    const stopEvent: UniEvent = {
      role: "assistant",
      event_type: "stop",
      content_items: [],
      usage_metadata: usageMetadata,
      finish_reason: finishReason,
      created_at: Date.now(),
    };

    // saved before the stop is yielded: a caller may stop iterating as soon as it sees it
    if (tracer && config.trace_id) {
      const assistantMessage: UniMessage = {
        role: "assistant",
        content_items: doneItems,
        usage_metadata: stopEvent.usage_metadata,
        finish_reason: stopEvent.finish_reason,
        created_at: stopEvent.created_at,
      };
      tracer.saveHistory(
        this._model,
        [...requestMessages, assistantMessage],
        config.trace_id,
        config,
      );
    }

    yield stopEvent;
  }

  /**
   * Generate content in streaming mode (stateful).
   *
   * @param message - Latest universal message object to add to conversation
   * @param config - Universal configuration object
   * @yields Universal events from the streaming response
   * @throws ConcurrentCallError Another stateful call on this client has not ended.
   */
  async *streamingResponseStateful(options: {
    message: UniMessage;
    config: UniConfig;
    signal?: AbortSignal;
  }): AsyncGenerator<UniEvent> {
    // two calls each sending the history as it was when they began would record their turns in
    // the order they finished, the later one generated without the earlier; an aborted call
    // records nothing, so it holds the client no longer
    if (this._inFlight !== null && !this._inFlight.signal?.aborted) {
      throw new ConcurrentCallError({ client: this.constructor.name });
    }

    // a fresh object per call, so that the late close of an earlier call cannot release this one
    const call = { signal: options.signal };
    this._inFlight = call;
    try {
      const { config } = options;
      const [message] = normalizeLegacyMessages([options.message]);

      const events: UniEvent[] = [];
      for await (const event of this.streamingResponse({
        messages: [...this._history, message],
        config,
        signal: options.signal,
      })) {
        events.push(event);
        if (event.event_type === "stop") {
          // an abort that lands as the stop arrives still records nothing: a newer call may hold
          // the client by now
          options.signal?.throwIfAborted();

          // recorded before the stop is yielded: a caller may stop iterating as soon as it sees
          // it, and the turn has ended then, so the next one may begin before this generator is
          // closed
          this._history.push(deepCopy(message) as UniMessage);
          this._history.push(
            deepCopy(this.concatUniEventsToUniMessage(events)) as UniMessage,
          );
          this._inFlight = null;
        }
        yield event;
      }
    } finally {
      if (this._inFlight === call) {
        this._inFlight = null;
      }
    }
  }

  /**
   * Clear the message history.
   */
  clearHistory(): void {
    this._history = [];
  }

  /**
   * Get the current message history.
   *
   * @returns Deep copy of the current message history
   */
  getHistory(): UniMessage[] {
    return deepCopy(this._history) as UniMessage[];
  }

  /**
   * Replace the message history with a deep copy of the provided history.
   *
   * @param history - List of universal message objects to set as the new history
   */
  setHistory(history: UniMessage[]): void {
    this._history = deepCopy(normalizeLegacyMessages(history)) as UniMessage[];
  }
}
