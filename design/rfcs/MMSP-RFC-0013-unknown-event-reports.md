# MMSP-RFC-0013 Unknown Event Reports

- Feature Name: `unknown_event_reports`
- Start Date: 2026-12-11
- RFC PR: [#379](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/379)
- Implementation PR: [#380](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/380)
- Kind: change

[中文版](MMSP-RFC-0013-unknown-event-reports.zh.md)

## Abstract

A caller MAY pass an **`on_unknown_event`** (Python) / **`onUnknownEvent`** (TypeScript) callback to `AutoLLMClient`. Without `MMSP_DEBUG`, the client hands every **unrecognized event** to it as an `UnknownEventError` that is **not raised**, then skips the event as before. Python also writes each one as a **`DEBUG` record on the `mmsp` logger**. With no callback and no logging configured, nothing changes. The **MMSP server and the playground** pass a callback that writes **one line per report** to their log, naming the client, the event type and the model, with repeats collapsed.

## 1. Introduction

- **Skipped means unseen**: An unrecognized event is skipped in production and raises `UnknownEventError` only under `MMSP_DEBUG` ([MMSP-RFC-0003](MMSP-RFC-0003-message-requests.md#41-what-a-client-yields) §4.1). Nobody runs a production host with `MMSP_DEBUG`, because one gateway heartbeat would end a long generation. A host therefore cannot tell when an upstream starts sending something its client drops.
- **The case**: A gateway streamed DeepSeek's thinking as `response.reasoning_summary_text.*`, and a client that read only `response.reasoning_text.*` skipped all of it. Thinking was never replayed, and the turn's cache hit fell from 80% to 57% ([write-up](https://github.com/Prism-Shadow/self-evolving-agent-daily/pull/6), fixed in [#377](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/377)). A report from production would have shown it on the first request.
- **Owner decision, 2026-12-11**: Report unknown events in production without raising, non-breaking and off by default. A follow-up decision the same day: the MMSP server and the playground forward the reports to their own logs.

## 2. Conventions and Terminology

The key words MUST, MUST NOT, SHOULD, SHOULD NOT and MAY in this document are to be interpreted as described in BCP 14 ([RFC 2119](https://www.rfc-editor.org/rfc/rfc2119), [RFC 8174](https://www.rfc-editor.org/rfc/rfc8174)) when, and only when, they appear in all capitals.

- **Unrecognized event**: A wire event, or an item, content block, delta type or delta field inside a known event, that a client neither maps nor lists as ignored ([MMSP-RFC-0003](MMSP-RFC-0003-message-requests.md#41-what-a-client-yields) §4.1).
- **Report**: An `UnknownEventError` ([MMSP-RFC-0007](MMSP-RFC-0007-error-types.md)) built for an unrecognized event and handed over without being raised. It carries `client`, `event` and `event_type` as when it is raised.
- **Event type**: `UnknownEventError.event_type` (TypeScript: `eventType`), the wire event's own type (its `type`, `event_type`, or a chunk's `object`), followed by `/` and the unknown item, block or delta type, or delta field, when the unknown part sits inside a known event: `response.output_item.added/web_search_call`, `chat.completion.chunk/images`. It is `None` (`null`) when the event names no type. It is an identifier, never content.

## 3. Reporting

### 3.1 The callback

| Language | Parameter | Type |
| --- | --- | --- |
| Python | `AutoLLMClient(..., on_unknown_event=...)` | `Callable[[UnknownEventError], None] \| None`, default `None` |
| TypeScript | `new AutoLLMClient({ ..., onUnknownEvent })` | `((report: UnknownEventError) => void) \| undefined` |

- **When it is called**: Without `MMSP_DEBUG`, a client MUST call the callback once for each unrecognized event, synchronously, before skipping that event. With `MMSP_DEBUG` set, the client MUST raise the `UnknownEventError` as §4.1 of MMSP-RFC-0003 requires, and MUST NOT call the callback.
- **The stream is unchanged**: The event MUST still be skipped and yield the empty delta. The callback's return value is ignored.
- **A callback that raises**: An exception from the callback MUST propagate to the consumer of the stream, like any error raised while the stream is read. A caller MAY use this to turn reports into failures for some clients only.
- **Scope**: The callback belongs to the `AutoLLMClient` it was passed to and MUST NOT be shared with any other client.

### 3.2 Python logging

- **Record**: Without `MMSP_DEBUG`, the Python client MUST also log each report at `DEBUG` on the logger named `mmsp`, with the report's message, whether or not a callback was given.
- **Off by default**: MMSP MUST NOT add a handler or set a level on that logger. With Python's defaults, a `DEBUG` record is dropped, so nothing is printed until the host configures logging.
- **TypeScript**: The TypeScript client MUST NOT log. Node has no leveled logger that is off by default, and `console.debug` always prints. A host passes `onUnknownEvent: (report) => console.debug(report.message)`, or uses its own logger.

### 3.3 The MMSP server and the playground

- **Forwarded**: The MMSP server MUST pass a callback to every upstream client it builds, and the playground to every client it streams with (a chat session and a server-page row test). The callback writes the report to the process's log: standard error, through `print` in Python and `console.warn` in TypeScript.
- **One concise line**: A line MUST name the client, the event type and the model the client serves, and nothing else: `MMSP skipped an unknown event: client OpenaiChatClient, event chat.completion.chunk/images, model glm-5.2`. It MUST NOT carry the event's preview or any other payload, which can hold user text or keys. The client and event type are written with characters outside `A–Z a–z 0–9 _ . : / @ + -` replaced by `?`, cut to 80 characters; a report without an event type names `unknown`.
- **Repeats collapsed**: A gateway may send the same unknown event on every chunk. A report whose client, event type and model match a line written in the last 60 seconds MUST be counted instead of written; the next line for them after the window ends with `(N more since the last line)`. The count is kept per process, so it collapses repeats within a stream and across streams alike.
- **`MMSP_DEBUG` unchanged**: The playground sets `MMSP_DEBUG` unless the environment does, so its clients raise and the chat shows the error as before; the callback runs only once `MMSP_DEBUG` is off. The same holds for a server started with `MMSP_DEBUG`, which relays the raised error to its client.

## 4. Drawbacks

- **One more constructor option**: `AutoLLMClient` gains a parameter in each language.
- **The callback runs on the hot path**: It is called inside the stream loop, so a slow callback slows the stream. It runs only for unrecognized events, which a healthy stream does not have.
- **Languages differ in one place**: Python writes a log record that TypeScript does not. The stream and the callback behave identically.
- **Repeats are summarized late**: Only the first report of a client, event type and model in a window is written. The repeats after it appear as a count on the next line, which is never written if that event does not arrive again.

## 5. Rationale and Alternatives

- **A callback over a global handler**: A module-level `set_unknown_event_handler` needs no constructor change. But one process often serves many sessions, and a per-client callback lets the host attribute a report to its session, model and endpoint.
- **A log record alone**: This is idiomatic in Python but has no TypeScript counterpart that is off by default, so it cannot be the shared mechanism.
- **A counter on the client**: A host would have to poll it, and a count does not say which event arrived.
- **Raising in production**: That is the behavior `MMSP_DEBUG` gives on request. Making it the default would let a gateway heartbeat end a long generation.
