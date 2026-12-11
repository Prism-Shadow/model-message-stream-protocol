# Unknown events reported in production

- **Date:** 2026-12-11
- **Type:** feature
- **Scope:** `auto_client`, `base_client`, `integration`, `site`, `skills`
- **PR:** [#380](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/380)

[中文版](2026-12-11-unknown-event-reports.zh.md)

## What changed

- `AutoLLMClient` took `on_unknown_event` (Python) / `onUnknownEvent` (TypeScript), per [MMSP-RFC-0013](../../design/rfcs/MMSP-RFC-0013-unknown-event-reports.md). Without `MMSP_DEBUG`, every streaming client called it with an unraised `UnknownEventError` for each event, item, block, delta type or delta field it skipped, and went on with the stream unchanged; an error the callback raised reached the stream's consumer. With `MMSP_DEBUG` set, the client raised as before and did not call it.
- The Python clients also logged each skipped event at `DEBUG` on the `mmsp` logger, which MMSP gave no handler or level.
- `UnknownEventError` carried `event_type` (TypeScript: `eventType`): the wire event's type, then the unknown item, block or delta type, or delta field, inside it, such as `chat.completion.chunk/images`.
- The MMSP server passed the callback to every upstream client, and the playground to its chat and row-test clients. Each report became one line on standard error naming the client, the event type and the model, never the payload; repeats of one line within 60 seconds were counted on the next. The playground kept setting `MMSP_DEBUG` by default, so its chat still showed the error.
- Every skip site went through one base-class helper, `_skip_unrecognized` / `_skipUnrecognized`, which builds the error only when it is raised, reported or logged. The Chat Completions clients checked delta fields on every chunk, not only under `MMSP_DEBUG`.
- The client and error docs, the README and the user skills described the option.
