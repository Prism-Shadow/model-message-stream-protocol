# MMSP-RFC-0003 消息请求

- Feature Name: `message_requests`
- Start Date: 2026-10-24
- RFC PR: [#301](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/301)
- Updated by: [#308](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/308), [#313](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/313), [#316](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/316), [#318](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/318), [#326](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/326), [#330](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/330), [#336](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/336), [#339](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/339), [#349](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/349), [#353](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/353), [#356](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/356), [#365](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/365), [#378](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/378), [#381](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/381), [#405](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/405), [#407](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/407), [#408](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/408)
- Kind: spec

[English](MMSP-RFC-0003-message-requests.md)

## Abstract

消息请求是调用模型的唯一方式：由 **`streaming_response`** 或 **`streaming_response_stateful`** 产出一条 `UniEvent` 异步流，遵循由基类统一收尾的单一语法——先是若干携带单个内容项的 **`delta`** 事件，最后是恰好一个携带用量与结束原因的 **`stop`** 事件。每个 **`ThinkingLevel`** 在所有客户端上均可使用，其余每个 **`UniConfig`** 值要么按明确映射发送，要么在请求发出前被拒绝。

## 1. Introduction

- **异步流与基类统一收尾**：宿主绝不能因服务商阻塞事件循环，调用方也绝不能把截断的回答当成完整回答。在第二版流式协议（[#223](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/223)）前，各客户端自行收尾内容项（[#218](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/218)、[#221](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/221)）；2026-10-22 CI 中一条 GLM-5.3-Flash 流在末块（同时携带结束原因和用量）到达前中断（[run 39841678668](https://github.com/Prism-Shadow/model-message-stream-protocol/actions/runs/39841678668)），[#272](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/272) 据此规定缺失 `stop` 时抛出异常以便调用方重试。
- **Kimi K3.2 Flash** 可直接使用 `medium` 和 `xhigh`，但无法关闭思考。沿用 Kimi K3 的映射会丢失这两个等级，还会发送不支持的 `none`。 [#407](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/407) 在 §6.3 中按型号列出了映射规则。
- **全思考等级支持与精确参数匹配**：调用方只需设置一次 `ThinkingLevel`，切换模型只换名字（[#166](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/166) 限制 Gemini 级别，[#176](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/176) 按厂商映射 `max`，[#293](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/293) 修复 Claude Opus 5 在 `none` 下仍思考的问题，[#294](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/294) 在 Kimi K3 系列上用 `none` 关闭思考）。模糊匹配会把一代模型的参数发给另一代（[#289](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/289) 依据双语转换逻辑重写了配置页）。
- **`openai-chat`** 从 MMSP 0.6.0 起支持将 `thinking_level` 作为 `reasoning_effort` 发送（[MMSP-RFC-0014 §3.6](MMSP-RFC-0014-thinking-levels-per-model.zh.md#36-请求)，[#383](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/383)）。[#405](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/405) 更正了 §6.3 的旧说明，明确了何时发送和省略该字段。
- **设计初衷与早期编号**：落实项目负责人「支持全部思考等级」「模型请求参数不模糊匹配」「要求异步和流式，任何思考等级不能报错，请求参数尽量精确」的要求（在 [#265](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/265) 中编号为 MMSP-RFC-0003/0004/0006/0010，在 [#298](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/298) 中编号为 MMSP-RFC-0003/0005/0010/0011）。

| 日期 / PR | 变更内容与原因 |
| --- | --- |
| 2026-11-02 ([#308](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/308)) | **网页搜索与抓取（`webtool`）**：DeepSeek Search/Fetch 与 Jina Search/Reader 均以单个 JSON 作答（Jina 事件流每次重发整页，故读取 JSON）；搜索只取摘要（不用 `need content`，Jina 加 `no content`）。更新 §2（`webdata`）、§3.2、§6.1（`-search`、`-fetch`）与 §6.3。 |
| 2026-11-02 ([#313](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/313)) | **GPT-6.1 Terra 与 GPT-6 修复**：Terra 原生支持 `none` effort（不同于 GPT-6 Astra / GPT-6.1 Sol）；修复 `tool_choice` 列表缺失 `type`（OpenAI/OpenRouter 400 错误）；将超 30,000 patch 图片的 `detail: "high"` 从 GPT-5.6 扩展至 GPT-6；将 `enhance` 映射为 GPT-5.6+ 的 12 小时缓存（GPT-5.5 拒绝）。更新 §6.1、§6.3 与 §6.4。 |
| 2026-11-04 ([#316](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/316)) | **OpenAI 媒体客户端（`openai-image`、`openai-speech`、`openai-transcription`）**：支持 OpenAI、OpenRouter 与 TokenDance。图像与转写读取单个 JSON，语音流式产出音频字节（首包约 0.7 秒）。映射 `image_config` 至 1K/2K `size`、`tts_config` 至 `voice`，并按模态计入用量（图像记 token、Fish Audio 语音记 UTF-8 字节、转写记秒数）。更新 §3.2、§5、§6.3 与 §6.4。 |
| 2026-11-06 ([#318](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/318)) | **Gemini Omni 视频生成**：Gemini Omni 1.2 Flash 经 Interactions API 在单个流式增量中返回带音轨的 MP4（或按 URI 返回 URI，不含多轮视频编辑），保留 Google 默认设置（16:9、720p、10 秒）。Omni 仅接受 `low`/`high` 思考等级，且视频 token 计入 `max_output_tokens`。更新 §6.1（`gemini-omni`）、§6.2（不发 `max_tokens`）与 §6.3。 |
| 2026-11-11 ([#326](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/326)) | **兼容客户端插件化与 Mistral 推理**：将特定端点/厂商的兼容客户端处理移入插件（[MMSP-RFC-0009](MMSP-RFC-0009-protocol-conversion.zh.md#9-插件) §9），含 [#322](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/322)、[#323](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/323) 的 Mistral `reasoning_effort`（按需开启推理、无 `medium`、由模型列表判定是否支持推理）。更新 §6.1 与 §6.3。 |
| 2026-11-16 ([#330](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/330)) | **`video_config`、DeepSeek 语音合成/识别与 Gemini 4 Hydrogen**：新增 `video_config`（`aspect_ratio`、`resolution`、`duration`，`4K` 写作 `4k`），并将 `image_config.image_size` 统一改名为 `resolution`；新增流式原始 PCM 的 `deepseek-speech`（首包约 1 秒）与单 JSON 的 `deepseek-transcription`（仅收 16 位 PCM WAV 或 Ogg Opus）；新增 Gemini 4 Hydrogen 等级（接受 `xhigh`，拒绝 `minimal`/`max`）。更新 §3.2、§6.2、§6.3 与 §6.4。 |
| 2026-11-17 ([#336](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/336)) | **按次计费记为 1,000 token**：按次收费的请求每次记 `1,000` 个 token（「按次收费的都算1次为1000token吧,这样价格就正常一些」），使每千次 ¥5 的 DeepSeek Search/Fetch 定价为每百万 token ¥5（而非 ¥5,000），单次请求花费不变（§3.2）。 |
| 2026-11-17 ([#339](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/339)) | **工具调用 `arguments` 保留 JSON 文本**：测试发现 `9007199254740993` 在解析后变为 `9007199254740992`，故规定工具调用参数保留模型写出的文本（「UniMessage的工具参数还是保留字符串类型吧」）；`StreamItems` 与请求前校验均验证其能解析为 JSON 对象并保留原文本（§3.3、§4.3）。 |
| 2026-11-19 ([#349](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/349)) | **Gemini Nano Banana 2.1 思考等级**：`gemini-nano-banana-2.1` 仅接受 `minimal`、`medium` 与 `high`（拒绝 `low`、`xhigh` 与 `max`）；`google-official` 与 `google-genai` 将 `"gemini-nano-banana"` 模型映射至 `("minimal", "medium", "high")` 并按等距向上取整（`low` → `medium`）。更新 §6.1。 |
| 2026-11-20 ([#353](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/353)) | **只计计费的请求**：DeepSeek 只对产生结果的搜索与抓取计费（「只有返回 HTTP 200 且产生结果的请求才会计费（Search 的 `results` 必须非空，Fetch 必须返回网页正文）」），故不计费的请求记 `0`；自 [#337](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/337) 起每次得到答案的请求都记 `1,000`，什么也没搜到的搜索也计量 ¥0.005（§3.2）。 |
| 2026-11-20 ([#356](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/356)) | **最小安全子集思考默认值与 Gemini 4 Neon**：官方客户端中没有任何标记匹配的思考分支，发送厂商最新一代每个模型都接受的请求，使新一代模型沿用最新的约定，而不是沿用会被它拒绝的旧约定（Gemini 4 Neon 对 `minimal` 返回 400 "Thinking level THINKING_LEVEL_MINIMAL is not supported for this model"，2026-11-19 实测）；仍在提供、但接受其他请求的各代显式匹配，包括 Claude 4.5（`disabled`；自适应思考返回 400）与 Gemini 2.5（Interactions 上为 `low`/`high`；generateContent 上不发送级别），思考等级标记在小写化的 id 上匹配。Gemini 4 Neon 接受 `xhigh`，拒绝 `minimal`/`max`。更新 §6.1 与 §6.3。 |
| 2026-11-20 ([#356](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/356)、[#355](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/355)) | **`openai-speech` 上的 Gemini TTS 与空 `tts_config`**：OpenRouter 拒绝不带 `voice` 的 Gemini TTS 请求（`400 An explicit voice is required for this TTS provider.`，2026-11-19 实测），因此 `gemini` 插件（`gemini-.*tts`）在未设置 `tts_config` 时发送 Google 客户端的默认音色 `voice: "Kore"`；[#355](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/355) 让所有客户端都把空的 `tts_config` 视为未设置，此前 TypeScript 的 Google 客户端会抛出 "0 speakers"。更新 §6.1 与 §6.4。 |
| 2026-11-28 ([#365](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/365)) | **参考图与计入每一项计费数量**：图像与视频生成接受参考图（「另外这种生图模型或者生视频模型，我希望他能支持输入参考图的能力」），因此一条消息的图像项随其提示词一并发送，`openai-image` 在 OpenAI 协议上经 `POST /images/edits` 发送，在 OpenRouter 上以 `input_references` 发送，在 TokenDance 上以 `image` 发送。平台计费的每一项数量都计入用量（「MMSP 的义务目前也包括必须让下游知道模型的token量,以及快速获取费用,所以费用不能空.」）：按张计费时每张图像记 1,000 个输出 token（每张 ¥0.22 的 TokenDance `seedream-5.0-lite` 曾按 2048x2048 图像的 16,384 个 token 计价，更大的图像算出的费用因而高于账单）；`openai-speech` 上的 Gemini TTS 记 ⌈秒数 × 25⌉ 个音频 token，因其 `/audio/speech` 不报告用量（[MMSP-RFC-0012](MMSP-RFC-0012-thinking-priced-as-output.zh.md)）。更新 §3.2 与 §5。 |
| 2026-12-09（[#365](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/365)） | **按模态计量**：依负责人决定（「cached tokens、prompt tokens、thoughts tokens、responses tokens 都要用同一种数据结构表示，都要有模态结构在里面」），每个用量分桶都是 `ModalityCounts`（`text`、`image`、`video`、`audio`、`tool`）；`thoughts_tokens` 只含思考，回答的文本与媒体按模态计入 `response_tokens`，DeepSeek Search/Fetch 计费的请求作为调用次数计入 `response_tokens.tool`，不再每次记 1,000 个提示 token，按张计费的参考图每张记 1,000 个 `prompt_tokens.image`（[MMSP-RFC-0012](MMSP-RFC-0012-thinking-priced-as-output.zh.md#3-按模态计量) §3）。更新 §3.2、§4.2 与 §5。 |
| 2026-12-11 ([#378](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/378), [#377](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/377)) | **已知事件中的未知内容**：服务 DeepSeek 的某网关以 `response.reasoning_summary_text.*` 流式输出思考，而 api.deepseek.com 发送的是 `response.reasoning_text.*`；只读取前者的客户端在没有任何报错的情况下丢弃了思考，思考因此从未被回放，单轮缓存命中率从 80% 跌到 57%（[说明](https://github.com/Prism-Shadow/self-evolving-agent-daily/pull/6)）。已知事件中的未知条目、块、delta 类型与 delta 字段自此一律视为不认识的事件，客户端须逐一列明它不读取的内容。修订 §4.1。 |
| 2026-12-11 ([#381](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/381)) | **视频生成（`dashscope-video`）**：DashScope 的异步视频合成成为媒体端点：每条消息创建一个任务，各文本内容项拼接为提示词，每个图片和音频内容项作为参考发送；创建请求不得重试，因为重试会创建并计费第二个任务；每 15 秒查询一次任务，30 分钟后放弃；视频按每秒 `1,000` 计入 `response_tokens.video`，文本、图片和音频以外的内容项抛出 `UnsupportedContentError`（§3.2）。 |

## 2. Conventions and Terminology

本文中的关键词“必须”“不得”“应当”“不应”“可以”依次对应 BCP 14（[RFC 2119](https://www.rfc-editor.org/rfc/rfc2119)、[RFC 8174](https://www.rfc-editor.org/rfc/rfc8174)）中的 MUST、MUST NOT、SHOULD、SHOULD NOT 与 MAY，按其定义解释；本文只在这一含义上使用这五个词。

- **客户端流**：客户端的 `_streaming_response_internal` / `_streamingResponseInternal` 产出的事件。
- **公开流**：基类产出给调用方的事件。
- **片段**与**完整内容项**：定义见 [MMSP-RFC-0002](MMSP-RFC-0002-message-protocol.zh.md#2-conventions-and-terminology) §2。
- **增长字段**：某类内容项的片段不断延长的那一个字段（`text`、`thinking`、`arguments`、`data`、`embedding`、`webdata`）。
- **官方客户端**与**兼容客户端**：定义见 [MMSP-RFC-0005](MMSP-RFC-0005-client-routing.zh.md#2-conventions-and-terminology) §2。
- **代**：一个厂商接受同一种请求的那些模型（`"4-6"`、`"gpt-6"`）。

## 3. 调用

### 3.1 两个入口

调用模型必须只经由 `streaming_response` 与 `streaming_response_stateful`（TypeScript 中为 `streamingResponse` 与 `streamingResponseStateful`），二者均为产出 `UniEvent` 的异步生成器。没有同步调用或一次返回完整响应的调用；客户端向端点发出的另一种请求只有 `list_models`（[MMSP-RFC-0005](MMSP-RFC-0005-client-routing.zh.md#5-列出模型) §5）。

### 3.2 全部走流式

服务商提供流式端点时，客户端必须读取流式端点。非对话端点的请求、输出与最终 `stop` 事件（`finish_reason: "stop"`，用量为各次请求之和）规则如下。每个用量分桶都是 `ModalityCounts`（[MMSP-RFC-0012](MMSP-RFC-0012-thinking-priced-as-output.zh.md#3-按模态计量) §3）：`prompt_tokens.text` 指其中一个键，未提及的键为 `0`，记为 `0` 的分桶五个键都为 0。

| 端点类型 | 请求与流式方式 | 输出内容项与格式 | 用量计费（`stop` usage） |
| --- | --- | --- | --- |
| **Embedding**（`openai-embedding` 等） | 非流式 JSON；`openai-embedding` 按向量的 `index` 与输入配对。 | 每个向量作为一个 `embedding` 内容项流出。 | `prompt_tokens` = 端点报告的输入计数，上游报告了模态明细时按模态拆分，否则计入 `text`；该行只对输入计价（[MMSP-RFC-0012](MMSP-RFC-0012-thinking-priced-as-output.zh.md#4-按模态计价) §4）。 |
| **网页工具**（`-search`、`-fetch`） | 每条消息发一次 JSON 请求（各文本内容项拼接为查询或 URL）；Jina 重发整页的事件流不算流式端点，必须改为读取 JSON。搜索必须只请求摘要，不得请求网页正文。 | 每个答案一到达即作为一个 `webtool` 内容项流出（含无结果的搜索与正文为空的网页）。 | `prompt_tokens.text` = 端点报告的 token 之和；按次计费时，`response_tokens.tool` 对端点计费的每次请求记 `1`，不计费的请求记 `0`（DeepSeek 只对 `results` 非空的搜索与 `content` 非空的抓取计费），按次计价。 |
| **图像生成**（`openai-image`） | 每条消息发一次请求（各文本内容项拼接为提示词），以 JSON 发往 `POST /images/generations`；不得请求流式，也不得发送 `response_format`。消息中的图像项（`image/*` MIME 类型的 `inline_data`、`image_url`）必须作为参考图随其提示词一并发送：在 OpenAI 协议上以 JSON 的 `images` 改发 `POST /images/edits`，不再发往 `/images/generations`；OpenRouter 与 TokenDance 的图像模型不提供 `/images/edits`，参考图由按主机匹配的 `openrouter` 与 `tokendance` 插件在 `/images/generations` 上发送，分别为 `input_references`（OpenRouter，最多 16 张）与 URL 列表 `image`（TokenDance）（[MMSP-RFC-0009](MMSP-RFC-0009-protocol-conversion.zh.md#9-插件) §9）。 | 从 `b64_json` 读取，否则不带凭据从 `url` 下载（[MMSP-RFC-0006](MMSP-RFC-0006-upstream-credentials.zh.md#7-答案中的链接) §7）。MIME 依次取 `media_type`、`image/<output_format>` 或字节特征。 | `prompt_tokens` = `input_tokens` 或 `prompt_tokens`，`response_tokens` = `output_tokens` 或 `completion_tokens`，各自按其 `input_tokens_details` / `prompt_tokens_details` 或 `output_tokens_details` / `completion_tokens_details` 中的 `image_tokens` 拆分，余数计入 `text`；但未拆分的输出总数计入 `response_tokens.image`，因该端点只输出图像（[MMSP-RFC-0012](MMSP-RFC-0012-thinking-priced-as-output.zh.md#3-按模态计量) §3）。**按张计费**（TokenDance 上每个模型的 `tokendance` 插件、`bytedance-seed/seedream-*` 上的 `openrouter` 插件）：每生成一张图像 `response_tokens.image` 记 `1,000`，无论报告多少 token；端点不对输入计费时 `prompt_tokens` = `0`；端点对每张参考图按张计费时（`bytedance-seed/seedream-5-5` 上的 `openrouter` 插件），每发送一张参考图 `prompt_tokens.image` 记 `1,000`（[MMSP-RFC-0012](MMSP-RFC-0012-thinking-priced-as-output.zh.md#6-计入每一项计费数量) §6）。端点既不计费也不报告的分桶保持 `None`。 |
| **语音合成（TTS）**（`openai-speech`、`deepseek-speech`） | 每条消息发一次流式请求（各文本内容项拼接为输入）。`openai-speech` 不发 `response_format`；`deepseek-speech` 请求 `format: "pcm"` 且不发 `filter_markdown`。 | 每块到达时必须作为该消息唯一语音项的 `inline_data` 片段产出。无头 `audio/pcm` 按完整帧（[MMSP-RFC-0002](MMSP-RFC-0002-message-protocol.zh.md#34-内容项) §3.4）以 `audio/l16; rate=<rate>; channels=<channels>` 流出；其余格式保留 `content-type`。 | `prompt_tokens.text` = 输入 UTF-8 字节数（`openai-speech`）或计费字符数（`deepseek-speech`：汉字记 2，其他记 1）；`response_tokens` = `0`，唯 `openai-speech` 的 `gemini` 插件（`gemini-.*tts`）在 `response_tokens.audio` 中对每次请求记 ⌈音频秒数 × 25⌉，再按消息求和，即 Google 的每秒 25 个音频 token，秒数由 PCM 字节长度与其 MIME 类型的 `rate`、`channels` 算出（[MMSP-RFC-0012](MMSP-RFC-0012-thinking-priced-as-output.zh.md#6-计入每一项计费数量) §6）。 |
| **语音转写（ASR）**（`openai-transcription`、`deepseek-transcription`） | 每条消息发一次 JSON 请求（取唯一音频 `inline_data` 项）。`openai-transcription` 发送 multipart 表单（带扩展名的 `file` + `model`，不发 `prompt`）；`deepseek-transcription` 只传 `file`（WAV/Ogg Opus 原样发送，无头 `audio/l16` 或 `audio/pcm` 按 MIME 采样率与声道封装为 WAV）。 | 转写文字作为一个 `text` 内容项流出。 | `prompt_tokens.audio` = `usage.seconds` 或 `duration_ms` 换算的秒数（向上取整到整秒）；`response_tokens` = `0`。 |
| **视频生成**（`dashscope-video`） | 每条消息创建一个任务（各文本内容项拼接为提示词；每个图片和音频内容项作为 `reference_image` / `reference_audio`，URL 原样发送，字节转为 data URL；不发 `reference_task_type`）：创建请求带 `X-DashScope-Async: enable`，且不得重试，重试会创建并计费第二个任务；每 15 秒读一次 `GET /tasks/{task_id}`，直到任务离开 `PENDING`/`RUNNING`，30 分钟后放弃。 | 不带凭据从 `video_url` 下载视频（[MMSP-RFC-0006](MMSP-RFC-0006-upstream-credentials.zh.md#7-答案中的链接) §7），作为一个 `inline_data` 内容项流出，类型为 `video/mp4`（`output_format: "mov"` 时为 `video/quicktime`）；任务以其他状态结束时抛出 `ProviderStreamError`。 | `response_tokens.video` = `usage.output_video_duration` 每秒 `1,000`；`prompt_tokens` 全为 `0`。 |

- **媒体端点的输入校验**：语音消息含有非文本项、图像生成消息含有文本与图像以外的项时，抛出 `UnsupportedContentError`，视频生成消息含有文本、图片和音频以外的内容项时同样抛出；转写消息含有非音频项时抛出 `UnsupportedContentError`，含有第二个音频项或无头 PCM 的 MIME 未写明采样率时抛出 `InvalidMessageError`。
- **`google-official`** 向 Gemini Helium 发送视频时，必须在每个视频项上设置 `processing: "static"`。这样无状态请求就无需在后续轮次重放 `processing_call` 和 `processing_result` 步骤来保留视频上下文。

### 3.3 请求之前

在发送任何内容之前，`streaming_response` 依次执行：
- **补齐时间戳**：为每条缺少 `created_at` 的消息打上时间戳（[MMSP-RFC-0004](MMSP-RFC-0004-message-fidelity.zh.md#63-created_at) §6.3）。
- **转换旧类型**：转换旧的内容项类型（[MMSP-RFC-0009](MMSP-RFC-0009-protocol-conversion.zh.md#7-每种输入一种形状) §7）。
- **校验可发送内容与工具参数**：空消息、客户端消息转换无法发送的消息（如只有思考），或含有 `arguments` 不是对象 JSON 文本的工具调用的消息，必须在请求发出前抛出带 `message_index` 的 `InvalidMessageError`（[MMSP-RFC-0007](MMSP-RFC-0007-error-types.zh.md#31-请求之前) §3.1）。

## 4. 流的语法

### 4.1 客户端产出什么

- **只产出 delta**：服务商流中每来一个事件，客户端流必须产出一个 `UniEvent`——只产出 delta，从不产出完整内容项。`stop` 事件携带线上报告的用量与结束原因（可分多次携带）；`delta` 事件两者都不携带。
- **空事件、收尾事件与未知事件**：不含通用内容的线上事件产出空 delta；表示内容项结束的事件不为内容项收尾，只产出新增字段（如推理项的 `fidelity`）。不认识的事件必须跳过（设置 `MMSP_DEBUG` 时改为抛出 `UnknownEventError`）。
- **已知事件中的未知内容**：客户端认识的事件里出现它不认识的条目、内容块、delta 类型或 delta 字段（其他类型的 Responses 条目、Messages 的 `server_tool_use` 块或 `citations_delta`、客户端既不读取也未列出的 Chat Completions delta 字段），同样属于不认识的事件：必须跳过，设置 `MMSP_DEBUG` 时改为抛出 `UnknownEventError`。
- **逐一列明，绝不静默**：客户端必须映射上游发送的每个事件与字段，或将其列为忽略并写明理由；对它所服务的端点被观察到用来表示同一内容的每种拼写（`response.reasoning_text.*` 与 `response.reasoning_summary_text.*`、`reasoning_content` 与 `reasoning`），客户端都必须接受。
- **线上已完成的项**：从线上直接读取完整内容项的客户端（如 MiniMax 工具调用）将其作为单个片段流出，不得再同时流出其 delta。

### 4.2 基类做什么

- **经 `StreamItems` 收尾内容项**：基类把每个 delta 交给 `StreamItems`（`stream_items.py` / `streamItems.ts`），在下一个内容项开始或客户端流结束时以完整内容项收尾。
- **合并 `stop` 元数据**：将客户端各 `stop` 事件的用量和结束原因逐字段合并进唯一的公开 `stop`（后到的用量分桶整体替换先到的，全零的分桶保持不变，未报告的分桶为 `None`，基类不检查分桶的内容）。

### 4.3 内容项

- **连续且不交错**：每个内容项以连续片段流出，紧跟其唯一的完整内容项；内容项之间不得交错。
- **由片段构建完整项**：`StreamItems` 拼接增长字段，工具调用的 `arguments` 在检查能解析为 JSON 对象后保留拼接后的 JSON 文本本身（拼接为空时为 `{}`；[MMSP-RFC-0002](MMSP-RFC-0002-message-protocol.zh.md#34-内容项) §3.4），其余字段取自首个片段，并复制 `fidelity`（同一内容项最多一个片段携带 `fidelity`，完整内容项重复携带它）。

### 4.4 助手消息

按顺序排列的完整内容项加上 `stop` 事件的 `usage_metadata` 与 `finish_reason` 构成助手消息，由 `concat_uni_events_to_uni_message`、有状态历史与 tracer 复制到助手消息上。

## 5. 流怎样结束

- **正常或异常二选一**：一条流必须要么以 `stop` 事件结束，要么以异常结束，绝不兼有。
- **`IncompleteStreamError`**：`stop` 事件必须携带 `usage_metadata` 对象和有值的 `finish_reason`。若服务商流在缺失其一时结束，基类在原本 `stop` 的位置抛出 `IncompleteStreamError`（指明客户端与缺失字段，并附带已到达的用量或结束原因以便统计 token），使不完整的回合不会进入历史或 trace。
- **用量计数**：`usage_metadata` 含四个分桶，每个都是由 `text`、`image`、`video`、`audio` 与 `tool` 组成的 `ModalityCounts`：`cached_tokens`（缓存命中的输入）、`prompt_tokens`（其余输入）、`thoughts_tokens`（只含思考）与 `response_tokens`（各模态的回答，加上计入 `tool` 的计费调用）。只报告总数的分桶把总数计入 `text`；上游按模态拆分的分桶把各模态计入其键，余数计入 `text`（[MMSP-RFC-0012](MMSP-RFC-0012-thinking-priced-as-output.zh.md#3-按模态计量) §3）。端点计费的每一项数量都必须计入，端点不报告时按 §3.2 的规则推算，承载它的分桶不得为 `None`（[MMSP-RFC-0012](MMSP-RFC-0012-thinking-priced-as-output.zh.md#6-计入每一项计费数量) §6，其中列明例外）；不承载任何计费数量的分桶，在端点不报告时保持 `None`。
- **`EmptyResponseError`**：没有任何内容项或只有思考项的响应，在原本 `stop` 的位置抛出 `EmptyResponseError`（[MMSP-RFC-0004](MMSP-RFC-0004-message-fidelity.zh.md#5-别处产生的思考) §5）。
- **`StreamProtocolError`**：客户端产出违反语法的内容（完整内容项、带用量的 delta、同一内容项上两份不同的 fidelity、首个片段缺失名字或调用 id 的工具调用）时，在任何模式下都抛出 `StreamProtocolError`。这是客户端缺陷，不得修补（`IncompleteStreamError` 与 `EmptyResponseError` 不属于协议缺陷）。
- **`ProviderStreamError`、SDK 异常与中止**：已打开的流中 SDK 抛出的异常原样传出（[MMSP-RFC-0007](MMSP-RFC-0007-error-types.zh.md#4-经由服务端转发) §4）；Interactions API 的 `error` 事件，以及下载生成图像 `url` 遇到 HTTP 错误时，抛出 `ProviderStreamError`（以 HTTP 状态码作为 `code`）。中止按 [MMSP-RFC-0008](MMSP-RFC-0008-request-interruption.zh.md) 结束流。

## 6. 请求参数

### 6.1 明确匹配

- **官方客户端**：必须通过具名元组或直白条件中的明确版本/模态标记决定发送内容（先匹配者生效）：如版本标记 `"4-6"`、`"opus-5"`（排除 `"-5-5"` 和 `"-5-6"`）、`"gpt-5."`、`"gpt-6-luna"`、`"k2."`、`"minimax-m3"`（排除 `"minimax-m3."`）、`"glm-5.2"`、`"gemini-2.5"`、`"gemini-4-neon"`，以及档位/模态标记 `gemini-nano-banana`、`-image`、`tts`、`gemini-omni`、`embedding`、`-search`、`-fetch`。思考等级的标记必须在小写化的 id 上匹配，与模型族路由一致。`"claude"`、`"gpt"` 等仅含系列名的子串不得决定任何事。
- **最小安全子集**：没有任何标记匹配的思考等级分支，必须发送厂商最新一代每个思考模型都接受的请求，使新一代模型沿用最新的约定：Gemini 为 `low`/`medium`/`high`；GPT、Claude（自适应思考）与 MiniMax 上 `none` 为 `low`；GLM 为强制开启思考及 `low`/`high`/`max`。厂商仍在提供、但接受其他请求（关闭开关、`minimal`、`none`、更少的级别）的每一代都必须显式匹配；偏离默认的新一代模型只可新增一行或条件，绝不放宽匹配。
- **兼容客户端**：仅在发送内容因模型而异时按明确标记读取模型 id，且转换方法只读自身协议标记（`deepseek-webtool` 读 `-search`/`-fetch`；仅服务 Google 模型的 `google-genai` 同 `google-official`）。多厂商协议上的特定厂商规则写成按明确模式匹配的插件（[MMSP-RFC-0009](MMSP-RFC-0009-protocol-conversion.zh.md#9-插件) §9）：`openai-responses` 的 `gpt` 插件在 Luna 与 GPT-6.1 Terra 以外的 GPT-6 上把 `none` 转为 `low`；`openai-chat` 与 `openai-responses` 的 `gpt` 插件对 GPT-5.6 和 GPT-6 请求 `detail: "high"`；`openai-speech` 的 `gemini` 插件（`gemini-.*tts`）在 `tts_config` 未设置或为空时发送 `voice: "Kore"`。vLLM 适配器从表中选取聊天模板思考开关，未命中时退回 Qwen3 开关。
- **客户端路由**：模型 id 由哪个客户端处理见 [MMSP-RFC-0005](MMSP-RFC-0005-client-routing.zh.md)。

### 6.2 没有对应设置的值

- **不支持的值与忽略的键**：客户端无法为目标模型发送的 `UniConfig` 值，必须在请求发出前抛出指明客户端与参数的 `UnsupportedParameterError`；客户端用不上的键直接忽略。`thinking_level` 是唯一例外（§6.3）。
- **`video_config`**：仅发给 Gemini Omni；对其他模型 `google-official` 抛出异常，无视频模型的客户端忽略它。
- **Gemini Omni 上的 `max_tokens`**：不发送给 Gemini Omni，因为视频本身的 token 计入 Google 的 `max_output_tokens`（默认视频为 57,920），按文本设定的上限会在视频生成后才失败。
- **Claude Opus 5.6 和 Sonnet 5.6** 在 `anthropic-official` 上不支持强制调用工具或快速模式。将 `tool_choice` 设为 `"required"` 或工具名列表，或将 `fast_mode` 设为 `true` 时，客户端必须在发送请求前抛出 `UnsupportedParameterError`。

### 6.3 思考等级

客户端不得拒绝任何 `ThinkingLevel`：无论什么模型，都没有客户端为 `thinking_level` 抛出 `UnsupportedParameterError`。

下表列出各客户端必须按 [MMSP-RFC-0014](MMSP-RFC-0014-thinking-levels-per-model.zh.md) §3.1–3.4 提供的思考等级、默认等级和映射。这些模型在未设置 `thinking_level` 时使用默认等级，显式指定 `none` 时按 `low` 运行。

| 模型 | 客户端 | `levels` | `default` | `applies_as` |
| --- | --- | --- | --- | --- |
| Gemini Helium | `google-official` | `low`、`medium`、`high`、`xhigh` | `high` | `none` → `low`、`max` → `xhigh` |
| Gemini Helium | `google-genai` | `low`、`medium`、`high` | `high` | `none` → `low`、`xhigh`/`max` → `high` |
| Kimi K3.2 Flash | `moonshot-official` | `low`、`medium`、`high`、`xhigh`、`max` | `max` | `none` → `low` |
| Claude Opus 5.6 和 Sonnet 5.6 | `anthropic-official` | `low`、`medium`、`high`、`xhigh`、`max` | `medium` | `none` → `low` |

`openai-responses` 必须通过模型插件将 `google/gemini-helium` 的 `max` 映射为 `xhigh`。插件只匹配此完整模型 ID（忽略大小写）。请求的 `reasoning.effort` 与 `ThinkingInfo.applies_as` 必须采用同一映射。

下表按实际生效的等级描述请求。若模型无法关闭思考，`ant-messages` 和 `openai-responses` 必须先按厂商客户端的规则映射 `none`（见 [MMSP-RFC-0014](MMSP-RFC-0014-thinking-levels-per-model.zh.md) §3.7）。

| 客户端类别 | 目标模型 | `thinking_level` 映射规则 |
| --- | --- | --- |
| **官方客户端** | 支持思考的模型 | 按固定代际表静默映射，没有任何一行匹配的模型取最小安全子集（§6.1）：模型支持该级别时原样使用；不支持时映射到模型接受的级别（**Claude 4.6**：`xhigh` -> `high`；**Gemini**：`xhigh`/`max` -> `high`，但 **Gemini 4 Hydrogen**、**Gemini 4 Neon** 与 **Gemini Helium** 在 `google-official` 上原样保留 `xhigh` 并将 `max` -> `xhigh`，仅接受 `low`/`high` 的 **Gemini Omni** 将 `medium` -> `high`，**Gemini 2.5** 在 `google-official` 上仅接受 `low`/`high`，在 `google-genai` 上不接受任何级别，因而不发送）。对于 `none`：有原生关闭开关时使用开关（**Claude 4.5** 至 **Opus 5**、**Sonnet 5** 为 `disabled`；**GPT-5.1** 至 **GPT-5.6**、**GPT-6 Luna**、**GPT-6.1 Terra**、**Kimi K3** 与 **Kimi K3.1 Pro** 为 `none`），无关闭开关时使用列出的最低等级（如 **Claude Opus 5.5** 和 **Sonnet 5.5** 上的 `low`）。 |
| **所有客户端** | 不思考的模型 | 在 embedding 模型、网页工具及 `openai-image`、`openai-speech`、`openai-transcription`、`deepseek-speech`、`deepseek-transcription` 上直接忽略。 |
| **兼容客户端** | 视端点而定（端点可以拒绝） | **`ant-messages`**：`none` -> `disabled`。**`openai-responses`**：作为 effort 发送（Luna 与 GPT-6.1 Terra 以外的 GPT-6 上 `none` -> `low`）。**`mmsp`**：原样转发给服务端。 |
| **`openai-chat`** | Chat Completions | `thinking_level` 对应请求顶层的 `reasoning_effort` 字段。是否发送该字段由下方规则决定。 |

- 在 Mistral 以外的端点上，若未设置 `thinking_level`，**`openai-chat`** 必须省略 `reasoning_effort`。若模型 ID、基础 URL 和客户端与注册表中的一行匹配，而该行未列出所选等级，也必须省略此字段。其余情况下必须按原名发送所选等级，包括显式指定的 `none`。端点仍可能拒绝该值（见 [MMSP-RFC-0014 §3.6](MMSP-RFC-0014-thinking-levels-per-model.zh.md#36-请求)）。
- **Mistral** 端点的 `mistral` 插件仅对 Mistral 模型列表中标明支持推理的模型发送 `reasoning_effort`。它将 `medium` 映射为 `high`，原样发送 `low`、`high`、`xhigh` 和 `max`。选择 `none` 或未设置等级时省略此字段。
- **`openai-chat-vllm-adapter`** 通过 `chat_template_kwargs` 传递 vLLM 模型支持的聊天模板参数，省略顶层 `reasoning_effort`。

对于 `tencent/hy4.1-flash` 和 `hy4.1-flash`，`openai-responses` 插件必须按完整模型 ID 匹配，忽略大小写。显式指定 `none` 时，插件必须将 `reasoning.effort` 设为 `none`，指定其他等级时一律设为 `high`。省略等级时沿用模型默认的 `high`。列出的等级和 `ThinkingInfo.applies_as` 必须遵循同一映射。

### 6.4 有另一种形式的值

| 参数 | 客户端 / 适用范围 | 线上形式与规则 |
| --- | --- | --- |
| **`tool_choice`（工具名列表）** | `openai-chat`、`openai-official`、`openai-responses`、`ant-messages` | 映射为 `allowed_tools`，在 `openai-chat` 上带 `mode: "auto"`，在 `openai-official` 与 `openai-responses` 上带 `mode: "required"`；单元素列表在 `ant-messages` 上为 `{type: "tool", name}`。 |
| **未设置的 `max_tokens`** | Anthropic 客户端 | 默认设为 `64000`。 |
| **`prompt_caching: "enhance"`** | `openai-official`（GPT-5.6 及之后） | 映射为 `prompt_cache_options: {ttl: "12h"}`。 |
| **`tts_config`** | `openai-speech`、`deepseek-speech`、Google 客户端 | 取唯一一项的 `voice`，在 `openai-speech` 上发为 `voice`，在 `deepseek-speech` 上发为 `voice_id`，多于一项抛出 `UnsupportedParameterError`；Google 客户端接受一项或两项，两项时每项都须指明 `speaker`。未设置或为空时不发送，由端点使用默认音色；唯 Google 客户端与 `openai-speech` 的 `gemini` 插件发送 `"Kore"`。 |
| **`image_config`** | Google 客户端、`openai-image` | `resolution` 在两个 Google 客户端上映射为 Gemini 的 `image_size`。在 `openai-image` 上按下表映射为 `size`（仅 `aspect_ratio` 时取 `1K`；仅 `resolution` 时取 `1:1`；未设置时不发 `size`）。表中尺寸双边均为 16 的倍数、像素数 655,360–8,294,400、最长边 <= 3840、长宽比 <= 3:1。 |
| **`video_config`** | Gemini Omni（`google-official`、`google-genai`） | 映射为 `response_format` 中的 `video` 条目：`aspect_ratio` 与 `resolution` 原样发送（唯 `4K` 写作 `4k`），`duration`（秒）写作 `"<n>s"`。只发送给出的字段；未设置时不发 `response_format`（沿用 Google 默认值 16:9、720p、10 秒）。Google 不接受的值（如 `1:1` 或 2 秒）由 Google 自身错误拒绝。 |

| `aspect_ratio` | `1K` | `2K` |
| --- | --- | --- |
| `1:1` | `1024x1024` | `2048x2048` |
| `2:3` | `848x1264` | `1696x2528` |
| `3:2` | `1264x848` | `2528x1696` |
| `3:4` | `896x1200` | `1792x2400` |
| `4:3` | `1200x896` | `2400x1792` |
| `9:16` | `768x1376` | `1536x2752` |
| `16:9` | `1376x768` | `2752x1536` |
| `21:9` | `1584x672` | `3168x1344` |

### 6.5 配置页

[`site/src/docs/configuration.zh.md`](../../site/src/docs/configuration.zh.md) 写明每个客户端对每个键发送、忽略还是拒绝什么，思考等级的每一行在两个包的映射测试中均有对应用例。表中任何一行必须与修改它的代码在同一个 PR 中更新。

## 7. `mmsp` 客户端

`mmsp` 客户端实现了自己的 `streaming_response`：
- **请求直传**：打上 `created_at` 后把消息与配置原样发给服务端，不转换旧内容项类型，也不检查消息是否为空（§3.3 和 §6 的其余工作由服务端客户端完成）。
- **流与错误转发**：原样转发服务端的公开流（含 `stop`）。若服务端流在 `stop` 前断开，则本地抛出 `IncompleteStreamError`；服务端抛出的 `IncompleteStreamError` 则以带该 `error_type` 及各字段的 `UpstreamError` 形式到达（[MMSP-RFC-0007](MMSP-RFC-0007-error-types.zh.md#4-经由服务端转发) §4）。

## 8. Conformance

- **基础流与错误实现**：`src_py/mmsp/base_client.py`、`src_py/mmsp/stream_items.py`、`src_ts/src/baseClient.ts`、`src_ts/src/streamItems.ts`；`errors.py` / `errors.ts` 中的 `IncompleteStreamError` 及其在 `wire.py` / `wire.ts` 中的分支。
- **共享 e2e 语法检查**：`src_py/tests/stream_grammar.py` / `src_ts/tests/streamGrammar.ts`，在每条 e2e 流上验证每个完整内容项等于其各片段的拼接。
- **流与服务端单元测试**：`test_stream_protocol.py`、`test_stream_items.py`、`test_unknown_events.py`、`test_empty_response.py`、`test_message_order.py`（空消息与仅含思考的消息）及其 Jest 镜像测试；`test_mmsp_server.py` / `mmsp-server.test.ts`。
- **配置转换与测试**：`src_py/mmsp/<client>/client.py` 与 `src_ts/src/<client>/client.ts` 中的 `transform_uni_config_to_model_config` / `transformUniConfigToModelConfig`；固定各代模型映射的 `test_thinking_level_mapping.py` / `thinking-level-mapping.test.ts`；`test_request_body.py` / `request-body.test.ts`。
- **文档与评审门禁**：`site/src/docs/configuration.en.md` / `configuration.zh.md`、`UnsupportedParameterError` 的文档字符串，以及要求在编写非显然映射前先询问的 `.agents/skills/mmsp-dev/SKILL.md`。
