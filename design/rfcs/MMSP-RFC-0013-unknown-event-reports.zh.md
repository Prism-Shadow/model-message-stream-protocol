# MMSP-RFC-0013 未知事件上报

- Feature Name: `unknown_event_reports`
- Start Date: 2026-12-11
- RFC PR: [#379](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/379)
- Implementation PR: [#380](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/380)
- Kind: change

[English](MMSP-RFC-0013-unknown-event-reports.md)

## Abstract

调用方可以向 `AutoLLMClient` 传入 **`on_unknown_event`**（Python）/ **`onUnknownEvent`**（TypeScript）回调。未设置 `MMSP_DEBUG` 时，客户端把每个**不认识的事件**作为一个**不抛出的** `UnknownEventError` 交给该回调，然后照旧跳过该事件。Python 还会把每个事件写成 **`mmsp` logger 上的一条 `DEBUG` 记录**。不传回调、也不配置日志时，一切照旧。**MMSP 服务端与 playground** 传入的回调会为**每次上报在各自日志中写一行**，写明客户端、事件类型与模型，并合并重复。

## 1. Introduction

- **跳过即看不见**：不认识的事件在生产环境中被跳过，只有设置 `MMSP_DEBUG` 时才抛出 `UnknownEventError`（[MMSP-RFC-0003](MMSP-RFC-0003-message-requests.zh.md#41-客户端产出什么) §4.1）。没有人会在生产主机上开启 `MMSP_DEBUG`，因为一个网关心跳就会终止一次长生成。因此，上游开始发送客户端会丢弃的内容时，主机无从得知。
- **案例**：某网关以 `response.reasoning_summary_text.*` 流式输出 DeepSeek 的思考，只读取 `response.reasoning_text.*` 的客户端把它全部跳过。思考从未被回放，单轮缓存命中率从 80% 跌到 57%（[说明](https://github.com/Prism-Shadow/self-evolving-agent-daily/pull/6)，由 [#377](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/377) 修复）。如果生产环境有上报，第一次请求就能发现。
- **Owner 决定，2026-12-11**：在生产环境中上报未知事件而不抛出，保持非破坏性，默认关闭。同日的后续决定：MMSP 服务端与 playground 把上报转写到各自的日志。

## 2. Conventions and Terminology

本文中的关键词“必须”“不得”“应当”“不应”“可以”依次对应 BCP 14（[RFC 2119](https://www.rfc-editor.org/rfc/rfc2119)、[RFC 8174](https://www.rfc-editor.org/rfc/rfc8174)）中的 MUST、MUST NOT、SHOULD、SHOULD NOT 与 MAY，按其定义解释；本文只在这一含义上使用这五个词。

- **不认识的事件**：客户端既不映射、也未列为忽略的线上事件，或已知事件中的条目、内容块、delta 类型或 delta 字段（[MMSP-RFC-0003](MMSP-RFC-0003-message-requests.zh.md#41-客户端产出什么) §4.1）。
- **上报**：为不认识的事件构造、不抛出而直接交出的 `UnknownEventError`（[MMSP-RFC-0007](MMSP-RFC-0007-error-types.zh.md)），与抛出时一样携带 `client`、`event` 和 `event_type`。
- **事件类型**：`UnknownEventError.event_type`（TypeScript 为 `eventType`），即线上事件自身的类型（其 `type`、`event_type`，或 chunk 的 `object`）；未知部分位于已知事件之中时，其后接 `/` 与未知的条目、块或 delta 类型，或 delta 字段名：`response.output_item.added/web_search_call`、`chat.completion.chunk/images`。事件未给出类型时为 `None`（`null`）。它是标识符，从不包含内容。

## 3. 上报

### 3.1 回调

| 语言 | 参数 | 类型 |
| --- | --- | --- |
| Python | `AutoLLMClient(..., on_unknown_event=...)` | `Callable[[UnknownEventError], None] \| None`，默认 `None` |
| TypeScript | `new AutoLLMClient({ ..., onUnknownEvent })` | `((report: UnknownEventError) => void) \| undefined` |

- **何时调用**：未设置 `MMSP_DEBUG` 时，客户端必须对每个不认识的事件同步调用一次回调，然后再跳过该事件。设置 `MMSP_DEBUG` 时，客户端必须按 MMSP-RFC-0003 §4.1 抛出 `UnknownEventError`，且不得调用回调。
- **流不变**：该事件必须照旧被跳过并产出空 delta。回调的返回值被忽略。
- **回调抛出异常**：回调抛出的异常必须传给流的消费方，与读取流时抛出的任何错误一样。调用方可以借此只对部分客户端把上报变成失败。
- **作用范围**：回调属于接收它的那个 `AutoLLMClient`，不得与其他客户端共享。

### 3.2 Python 日志

- **记录**：未设置 `MMSP_DEBUG` 时，无论是否传入回调，Python 客户端都必须以上报的消息在名为 `mmsp` 的 logger 上记一条 `DEBUG` 日志。
- **默认关闭**：MMSP 不得为该 logger 添加 handler 或设置级别。按 Python 的默认设置，`DEBUG` 记录会被丢弃，主机配置日志之前不会打印任何内容。
- **TypeScript**：TypeScript 客户端不得记录日志。Node 没有默认关闭的分级日志器，而 `console.debug` 总会打印。主机可以传入 `onUnknownEvent: (report) => console.debug(report.message)`，或使用自己的日志器。

### 3.3 MMSP 服务端与 playground

- **转写**：MMSP 服务端必须为它构建的每个上游客户端传入回调，playground 必须为它用来流式请求的每个客户端（聊天会话与服务端页面的行测试）传入回调。回调把上报写入进程日志：标准错误输出，Python 经 `print`，TypeScript 经 `console.warn`。
- **一行简明日志**：每行必须写明客户端、事件类型与该客户端服务的模型，且只写这些：`MMSP skipped an unknown event: client OpenaiChatClient, event chat.completion.chunk/images, model glm-5.2`。不得写入事件预览或任何其他载荷，因为载荷可能含有用户文本或 key。客户端与事件类型中 `A–Z a–z 0–9 _ . : / @ + -` 以外的字符替换为 `?`，截断到 80 个字符；没有事件类型的上报写作 `unknown`。
- **合并重复**：网关可能在每个 chunk 中都发送同一个未知事件。客户端、事件类型与模型都与过去 60 秒内已写的一行相同的上报，必须只计数而不写出；窗口结束后，它们的下一行以 `(N more since the last line)` 结尾。计数按进程保存，因此同一个流内与跨流的重复都会被合并。
- **`MMSP_DEBUG` 不变**：环境未设置时，playground 会设置 `MMSP_DEBUG`，因此其客户端照旧抛出，聊天照旧显示错误；只有关闭 `MMSP_DEBUG` 后回调才会运行。以 `MMSP_DEBUG` 启动的服务端同样如此，它会把抛出的错误转发给自己的客户端。

## 4. Drawbacks

- **多一个构造参数**：`AutoLLMClient` 在两种语言中各多一个参数。
- **回调在热路径上运行**：回调在流循环内被调用，慢回调会拖慢流。它只对不认识的事件运行，而健康的流里没有这类事件。
- **两种语言有一处不同**：Python 会写一条 TypeScript 不写的日志记录。流与回调的行为完全一致。
- **重复次数事后才写出**：同一客户端、事件类型与模型在一个窗口内只写第一次上报。其后的重复以计数形式出现在下一行；若该事件不再出现，这一行永远不会写出。

## 5. Rationale and Alternatives

- **回调而非全局处理器**：模块级的 `set_unknown_event_handler` 无需改动构造函数。但一个进程常常服务多个会话，按客户端的回调能让主机把上报归到对应的会话、模型与端点。
- **仅记日志**：这在 Python 中很常见，但 TypeScript 没有默认关闭的对应机制，因此不能作为两种语言共用的手段。
- **客户端上的计数器**：主机得轮询它，而且计数说不出到达的是哪个事件。
- **在生产环境中抛出**：这正是 `MMSP_DEBUG` 按需提供的行为。把它设为默认，会让一个网关心跳终止一次长生成。
