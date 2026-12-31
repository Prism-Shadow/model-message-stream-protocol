# 变更日志

[English](CHANGELOG.md)

在这里，我们记录模型的新增与移除时间、主要功能更新、缺陷修复，以及关键版本的发布时间。每个发布版本在此保留一行简述；逐条目的摘要位于 `changelog/<version>/README.md`，且每个条目都会链接到自己的详情文件。

- [2026-12-30] [版本 0.6.3](changelog/0.6.3/README.zh.md) 新增 Kimi K3.2 Flash、Claude Opus 和 Sonnet 5.6、Gemini Helium 以及 HY4.1 Flash，更新 TokenDance 的 GLM-5.4 价格，并明确 `openai-chat` 发送思考等级的条件。
- [2026-12-23] [版本 0.6.2](changelog/0.6.2/README.zh.md)：TypeScript 包改为在首次创建某类型的客户端时才加载该厂商客户端及其 SDK，导入时不再加载全部客户端，与 Python 包原有的做法一致，仅为注册表而导入由约 150 毫秒降至约 15 毫秒；注册表新增 Penguin Go 上的 `deepseek-v4.1-flash-1017`，扩充至 428 个条目，并更正 Penguin Go 的 `gemini-4-argon`、`gemini-3.8-flash-tts`、`deepseek-tts` 与 `gemini-omni-1.2-flash`（最后一项改为分模态计价）四行以及 OpenRouter 的 `z-ai/glm-5.2`、`moonshotai/kimi-k3` 与 `deepseek/deepseek-v4.1-flash` 三行的价格；文档更正用量与费用示例；状态探测的目标可以设置自己的 `thinking_level` 与 `max_tokens`；站点的「快速开始」按钮显示发布版本。
- [2026-12-15] [版本 0.6.1](changelog/0.6.1/README.zh.md)：在 1.0 之前，MMSP 0.6 的客户端与服务器把 Penguin Go 等 MMSP 0.5 对端经由线路发来的数字用量读作文本 token，状态探测把无法读取的回答记为该目标的 `down`，不再中止整次运行（MMSP-RFC-0012）；状态探测只监测 TokenDance 的四个通道：`deepseek-flash-latest`、`glm-5.3-flash`、`qwen3.8-flash` 与 `hy4-flash`；对话与图像行不再为厂商另收的搜索费计价，客户端仍计数这些调用，`compute_cost` / `computeCost` 按 0 计价，只有网页工具行保留按次单价（MMSP-RFC-0012）；OpenRouter 与 TokenDance 支持 DeepSeek-V4.1-Flash-1214，并新增 TokenDance 的别名 `deepseek-flash-latest`，注册表扩充至 427 个条目；模型索引为含多个价格的价格集合加上星号，思考单元格改用不写级别名称的标记，全站改用统一的提示框，每个通道的状态方格止于最新一次运行的日期。
- [2026-12-14] [版本 0.6.0](changelog/0.6.0/README.zh.md)：用量与价格按模态计：`UsageMetadata` 的每个分桶改为 `ModalityCounts`（`text`、`image`、`video`、`audio` 的 token 数与计费的 `tool` 调用次数），`ModelPricing` 改为三套 `ModalityPrices` 并提供 `compute_cost` / `computeCost`，`SupportedModel.pricing` 改为必填（破坏性变更；0.5.x 保存的轨迹文件在 1.0 之前按文本 token 读取）；`openai-image` 把消息中的图片作为参考图发送；每个模型通过 `thinking_info` / `thinkingInfo` 与注册表的 `thinking` 列出它能区分的思考等级，`openai-chat` 对没有注册表行的端点发送 `reasoning_effort`（破坏性变更）；`openai-official` 与 OpenRouter 支持 GPT-6.3 Astra 及其音频输入；新增的 `dashscope-video` 客户端支持 TokenDance 的 HappyWan、Wan3.0 与 HappyHorse 1.1；客户端逐一列明跳过的上游事件，并通过 `on_unknown_event` / `onUnknownEvent` 上报未知事件（MMSP-RFC-0013）；RFC 页面改用 artspec 组件；TypeScript lockfile 把 `ws`、`cross-spawn` 与 `minimatch` 升到已修复的版本；注册表扩充至 424 个条目。
- [2026-12-09] [版本 0.5.13](changelog/0.5.13/README.zh.md)：`minimax-official` 支持 MiniMax-M4（`MiniMax-M4`），与 MiniMax-M3.1-Flash 一样拒绝 `fast_mode` 与 `tool_choice: "none"`；`zai-official` 支持 GLM-5.4（`glm-5.4`）及其图像输入；`google-official` 以 `minimal`、`medium` 与 `high` 思考档位支持 Gemini Nano Banana 3（`gemini-nano-banana-3`）；新增它们在 OpenRouter、TokenDance 与 DashScope 上的条目、OpenRouter 与 DashScope 上的 Step 5（`stepfun/step-5`）以及 OpenRouter 上的 `qwen/qwen4-35b-a3b`，注册表扩充至 397 个条目；TokenDance 条目在其他协议有定价且实测可用时由 `openai-chat` 改用 `deepseek-official` 或 `ant-messages`；`ModelPricing` 去掉 `thoughts_tokens`，一轮的思考按输出价计费（MMSP-RFC-0012）；实测用例在每个官方端点运行厂商最新一代中最小的模型（MMSP-RFC-0002）。
- [2026-11-20] [版本 0.5.12](changelog/0.5.12/README.zh.md)：`google-official` 以 `xhigh` 思考档位支持 Gemini 4 Neon（`gemini-4-neon`），OpenRouter 亦支持；新增 OpenAI 的 `gpt-image-2.6-sunburst`、`gpt-image-2.6-flare`、`gpt-image-2.5-sunburst` 与 `gpt-transcribe`，OpenRouter 经由 `openai-speech` 的 Gemini TTS（未指定音色时使用 `Kore`），以及 TokenDance 的 `deepseek-asr`，注册表扩充至 384 条；官方客户端的思考默认值改为各厂商最新一代的最小安全子集，仍在提供的各旧代按小写的模型 id 显式匹配；`deepseek-webtool` 只对 DeepSeek 计费的请求，即搜到结果的搜索与取回网页的抓取，记 1,000 个提示 token；TypeScript 的 Google 客户端对空 `tts_config` 与 Python 一样使用 `Kore`；README 的 OpenRouter GLM-5.3 示例传入 `client_type="zai-official"`；MMSP-RFC-0003 与 MMSP-RFC-0005 纳入这些变更。
- [2026-11-19] [版本 0.5.11](changelog/0.5.11/README.zh.md)：`google-official` 与 `google-genai` 以 `minimal`、`medium` 与 `high` 思考档位支持 Gemini Nano Banana 2.1（`gemini-nano-banana-2.1`），OpenRouter 经由 `openai-image` 支持 `google/gemini-nano-banana-2.1`，注册表扩充至 370 条；`README.md` 精简为重点模型家族与核心协议客户端并新增中文版 `README.zh.md`，`MMSP-RFC-0014` 重编号为 `MMSP-RFC-0011`（`0001`–`0011`）。
- [2026-11-18] [版本 0.5.10](changelog/0.5.10/README.zh.md)：`openai-official` 与 OpenRouter 的 `openai-responses` 支持 GPT-6.2 Astra 与 GPT-6.2 Sol，`none` 以 `low` 运行，`enhance` 使用 12 小时缓存，超过 30,000 个 patch 的图片以 `detail: "high"` 发送；注册表扩充至 368 条，新增 OpenAI 与 OpenRouter 上的 `gpt-6.2-astra` 与 `gpt-6.2-sol`；playground 默认选中 `gpt-6.2-sol`。
- [2026-11-18] [版本 0.5.9](changelog/0.5.9/README.zh.md)：`tool_call.done` 的 `arguments` 改为模型写出的 JSON 文本，不再是解析后的对象，大整数与长小数的每一位都得以保留；Responses 与 Chat Completions 客户端原样回放它，Anthropic 与 Google 客户端只为线路要求的对象而解析；以对象记录的参数在 0.6.0 之前转换为 JSON 文本，`arguments` 不是对象 JSON 文本的工具调用在请求之前抛出 `InvalidMessageError`；`deepseek-webtool` 把 DeepSeek 计费的每次请求记为 1,000 个提示 token，注册表中 DeepSeek 与 TokenDance 上的 `deepseek-search` 与 `deepseek-fetch` 定价改为每百万提示 token ¥5（原为 ¥5,000）；实况 E2E 测试重试服务器过载返回的 529，旧版 anthropic 与 google-genai 版本线上的离线测试与实况测试并行运行；MMSP-RFC-0002、MMSP-RFC-0003 与 MMSP-RFC-0009 写入了这些变更，所有 RFC 的中英文版本都改用表格与加粗引导的要点重新编排，便于快速浏览。
- [2026-11-17] [版本 0.5.8](changelog/0.5.8/README.zh.md)：支持 Gemini 4 Hydrogen（`google-official` 上带 `xhigh` 思考等级，以及 OpenRouter）；`UniConfig.video_config` 设置 Gemini Omni 的宽高比、分辨率与时长；`image_config` 的 `image_size` 改名为 `resolution`，`ImageSize` 类型改名为 `ImageResolution`；`deepseek-speech` 与 `deepseek-transcription` 接入 DeepSeek 的语音合成与语音识别，`deepseek-official` 经由它们服务 `deepseek-tts` 与 `deepseek-asr`；`deepseek-speech` 与 `openai-speech` 以完整的 16 位帧流式返回原始 PCM，分块应答在结束前中断时抛出错误；playground 边流式接收边播放原始 PCM 语音，可用麦克风录制 16 kHz WAV，并通过 `POST /api/key` 显示 API key 栏留空时 key 的来源；注册表扩充至 364 条，新增 OpenRouter、TokenDance、DashScope 与 Qwen Token Plan 上的 Qwen4 Max，以及 OpenRouter 上的 Hy4 Flash、Ling 3.2 Flash 与 Seedream 5.5；MMSP-RFC-0002、MMSP-RFC-0003 与 MMSP-RFC-0005 写入了这些变更。

- [2026-11-13] [版本 0.5.7](changelog/0.5.7/README.zh.md)：支持 GPT-6.1 Terra、Gemini 4 Carbon 与 Gemini Omni（`google-official` 上的 `gemini-omni-1.2-flash` 视频生成），GPT-5.6 与 GPT-6 上 `PromptCaching.ENHANCE` 请求 12 小时的 `prompt_cache_options.ttl`，GPT-6 对超大图片发送 `detail: "high"`，Responses 客户端把列表形式的 `tool_choice` 发成带 `mode: "required"` 的 `allowed_tools`；`openai-image`、`openai-speech` 与 `openai-transcription` 新增通过 OpenAI 格式进行的图像生成、语音合成与语音转写，`deepseek-webtool` 与 `jina-webtool` 新增网页搜索与网页抓取（`deepseek-search`、`deepseek-fetch`、`jina-search`、`jina-fetch`）；`UniConfig.session_id` 作为 `prompt_cache_key` 发送，超过 64 个字符时取 SHA-256 摘要（MMSP-RFC-0014）；`openai-chat`、`openai-responses` 与 `ant-messages` 支持按主机或模型模式启用的 `ClientPlugin` 插件，其中 `openai-chat` 的 `mistral` 插件读取并回传 Mistral 的思考块、发送 `reasoning_effort`；模型注册表扩充至 347 条，新增 OpenCode Go、Fireworks AI、DashScope、Qwen Token Plan、Atlas Cloud、Penguin Go、ModelScope、vLLM 与 Jina 分组（含腾讯 `hy4` 与百度 `ernie-5.5-flash-preview`，同时移出退役模型），并通过 `GET /api/registry` 驱动 Playground 模型菜单；`google-official` 与 `google-genai` 显式指定 API 版本以兼容 `google-genai` 3.0，`google-official` 把无 `mime_type` 的 Gemini TTS 音频增量标为 `audio/l16`；两个包把追踪存为 `<id>.json` 与 `<id>.txt`、写入 UTC 时间戳，并用 `UnsupportedParameterError` 拒绝不安全的 trace id；RFC 重述为十项在原文上修改的规范（MMSP-RFC-0001 至 MMSP-RFC-0010）；`/models.json` 精简并由浏览器组装集成代码、模型索引每行附服务商模型页链接，状态探测对因长度截断的纯思考回答自动重试，并在卡片上以探测时间领衔。

- [2026-10-24] [版本 0.5.6](changelog/0.5.6/README.zh.md)：支持 Kimi K3.1 Pro，Kimi K3 系列上 `ThinkingLevel.NONE` 关闭思考、`PromptCaching.ENHANCE` 请求 1 小时缓存；`ThinkingLevel.NONE` 在 Claude Sonnet 4.6、Opus 4.8、Sonnet 5 与 Opus 5 上同样关闭思考；MMSP 抛出的每个错误都有类型（`RoutingError`、`InvalidMessageError`、`UnsupportedContentError`、`UnknownEventError`、`ProviderStreamError`、`ConcurrentCallError`），各自继承所替代的内置错误，MMSP 服务器连同字段一起转发；历史记录保存深拷贝，一次有状态调用未结束时再发起第二次会抛出 `ConcurrentCallError`，客户端无内容可发的消息抛出 `InvalidMessageError`；中断或关闭流会立即关闭对上游的请求；为 0 的 token 计数保持为 0；Chat Completions 客户端把网关的加密推理记录在共享的 fidelity 字段下；TokenDance 的 DeepSeek V4.1 Flash 改走 `openai-chat`；配置页写明每个客户端对每个 `UniConfig` 键发送什么，网站新增模型索引与模型状态页、位于 `/rfcs/` 的 RFC 页面和搜索。

- [2026-10-23] [版本 0.5.5](changelog/0.5.5/README.zh.md)：支持 MiniMax-M3.1-Flash，模型注册表新增 Google Vertex AI、Amazon Bedrock 与 TokenDance 条目并更新 OpenRouter 与 SiliconFlow 条目；网站新增实时模型目录（每个条目附接入代码）和由每日探测驱动的状态页；MMSP 坚持的规则以 RFC 形式写下（MMSP-RFC-0001 至 MMSP-RFC-0012）；Anthropic 客户端支持 `anthropic` SDK 2.x；vLLM 适配器改读 `VLLM_API_KEY` 与 `VLLM_BASE_URL`，不再读取 OpenAI 的变量，OpenAI 的其他环境变量只随 `OPENAI_API_KEY` 发往同一端点；流在没有用量或结束原因时结束会抛出 `IncompleteStreamError`；OpenRouter 的加密推理在回放中得以保留，Claude 回放省略无签名的思考，TypeScript 中 GLM 与 Kimi K2 的扩展参数能送达 API，Python 中 vLLM 适配器能发送 `chat_template_kwargs`，`tts_config` 被拒时抛出 `UnsupportedParameterError`。

- [2026-10-19] [版本 0.5.4](changelog/0.5.4/README.zh.md)：所有客户端只在未传入 base URL 或传入自己的默认端点时读取环境变量密钥，未带密钥的其他 base URL 以 `ApiKeyRequiredError` 拒绝，这条规则以 `@prismshadow/mmsp/credentials` 与 `mmsp.credentials` 导出；支持 GPT-6 Luna，并保留关闭思考设置；模型 CI 按受影响客户端选择，发布前须通过完整测试；README 补充 Gemini 4 Argon 对 Google Vertex AI 的支持。

- [2026-10-14] [版本 0.5.3](changelog/0.5.3/README.zh.md)：Python 与 TypeScript 支持 Gemini 4 Argon，补齐思考档位映射、模型注册信息与官方 API 文档。

- [2026-10-10] [版本 0.5.2](changelog/0.5.2/README.zh.md)：新增 MMSP 服务端，把模型表中的模型以 MMSP 流通过 HTTP 提供出来，`mmsp` 客户端调用它，Playground 的 server 页面可编辑模型表、启动服务端、绘制指标图表，并把每一行直接向上游测试；支持 Claude Haiku 5.5，Sonnet 5.5 的缓存读取降到 0.10 美元；Gemini 官方客户端改名为 `google-official`（别名 `gemini-official`）；Playground 中向另一个模型发送消息时开始新对话。

- [2026-10-01] [版本 0.5.1](changelog/0.5.1/README.zh.md)：`google-genai` 成为 Google generateContent 协议的兼容客户端，Vertex AI 需显式指定它，`gemini-official` 只讲 Gemini API 的 Interactions 端点并拒绝服务账号 key；OpenRouter 与 SiliconFlow 上的 Qwen3.6 35B A3B 换成 Qwen3.8 27B；站点、标志与图片改用纯蓝主题色，文档新增设计理念页面，发布 workflow 跳过已发布的版本。

- [2026-09-30] [版本 0.5.0](changelog/0.5.0/README.zh.md)：AgentHub 更名为 MMSP（Model Message Stream Protocol），PyPI 包名为 `mmsp`，npm 包名为 `@prismshadow/mmsp`；流式协议 v2 用 `.done` 项收尾每个内容项，用一个 `stop` 事件收尾每条流；客户端按类型命名，每个厂商一个官方客户端，每种协议一个兼容客户端；Gemini 迁移到 Interactions API，Vertex AI 迁移到 generateContent；新增支持 Claude Opus 5.5、Sonnet 5.5 与 Fable 5.1、GPT-6.1 Sol、DeepSeek Flash 与 Gemini 3.8 TTS；Playground 与 Tracer 重新设计，站点 mmsp.penguin.ooo 上线。

- [2026-09-14] [版本 0.4.15](changelog/0.4.15/README.zh.md)：Responses 客户端（`openai_responses`、`gpt6`、`deepseek_v4`、`minimax_m3`）保留交错到达的并行工具调用轮次中的每一个函数调用，先全部打开再逐个关闭的网关不再只剩最后一个调用，下一次请求也不再因孤立的 `function_call_output` 而失败。

- [2026-09-12] [版本 0.4.14](changelog/0.4.14/README.zh.md)：第一方 DeepSeek V4 与 GPT Responses 客户端把纯文本工具结果作为纯字符串发送，严格校验的 DeepSeek Responses 端点不再在一次工具调用之后以 `400 invalid_json` 拒绝后续每个请求。

- [2026-09-12] [版本 0.4.13](changelog/0.4.13/README.zh.md)：OpenAI Chat 客户端在回放「带工具调用、但模型没产出思考内容」的 assistant 轮时仍带上 reasoning 字段，因此经由会重签 tool_call id 的端点访问 DeepSeek 时，工具链不再跑到一半被拒。

- [2026-09-11] [版本 0.4.12](changelog/0.4.12/README.zh.md)：OpenAI Chat、Kimi K3 与 GLM 客户端把工具结果的图片放进 tool 消息之后的 user 消息发送，工具读到的图片能穿过校验 Chat Completions schema 的网关；这些客户端的每条工具结果都以纯字符串发出。

- [2026-09-09] [版本 0.4.11](changelog/0.4.11/README.zh.md)：注册表新增 GPT-6 Astra，共享的 GPT 客户端按其重命名为 `gpt6`，GPT-6 上的 `none` 思考等级收敛为 `low`；DeepSeek V4 Flash 各行改用 2026-09-10 起生效的价格，DeepSeek 图片改由纯文本拒绝名单把关而非 "vision" 子串，并预先登记 `deepseek-v4.1-flash`；通用 OpenAI Chat 与 Responses 客户端将纯文本工具结果作为纯字符串发送。

- [2026-09-04] [版本 0.4.10](changelog/0.4.10/README.zh.md)：注册表新增 Gemini 3.8 Flash 并将共享的 Gemini 客户端按其重命名，移除 Gemini 2 系列支持；注册表只记牌价、不再保留折扣字段；全部 thinking level 与 thinking summary 取值都保证送达；新增 vLLM 适配客户端，按所服务模型自身 chat template 读取的开关映射思考等级。

- [2026-09-02] [版本 0.4.9](changelog/0.4.9/README.zh.md)：GPT-5.6 对超过 30,000 patch 上限的图片改以高细节读取，不再拒收；提示词与工具返回里的图片都适用，GPT-5.6、OpenAI Responses、OpenAI Chat 三个 client 一并生效。

- [2026-08-26] [版本 0.4.8](changelog/0.4.8/README.zh.md)：注册表新增 `glm-5.3-flash`，提示词与工具返回里的图片都能读；其余 GLM 模型遇到图片条目会直接拒绝，而不是照发。

- [2026-08-25] [版本 0.4.7](changelog/0.4.7/README.zh.md)：Gemini client 把 function response 拆分为独立的 content，修复消息里工具结果与文本混排时（被中断轮次的 carry-over 随下一条 prompt 重发、或工具输出折叠进摘要请求）Vertex AI 报 400 `Requests ending with a model turn are not supported.` 的问题。

- [2026-08-21] [版本 0.4.6](changelog/0.4.6/README.zh.md)：注册表新增 `deepseek-v4-flash-vision-exp`，提示词与工具返回里的图片都能读；DeepSeek client 改用 OpenAI Responses 协议；全部 Responses client 按模型产出的顺序回放内容条目；内部的 `unused` 事件不会流到调用方；Playground 把语音回复合成一条音频播放，并在刷新后保留配置。

- [2026-08-20] [版本 0.4.5](changelog/0.4.5/README.zh.md)：流式 client 默认静默跳过自己不认识的输出，`AGENTHUB_DEBUG` 开启时才抛出；`AutoLLMClient` 可以列出 endpoint 提供的模型 id；全部 client 支持传入默认 header 以对接要求特定 header 的 endpoint；注册表新增 GLM-5.3 与 `claude-opus-5`；OpenRouter 条目改用 `openai-responses` client。

- [2026-08-19] [版本 0.4.4](changelog/0.4.4/README.zh.md)：思考档位在 `XHIGH` 之上新增 `MAX` 一档，各 client 按自家服务方的 effort 取值映射整条档位（DeepSeek 依其当前的 low/high/max 取值重排）。

- [2026-08-18] [版本 0.4.3](changelog/0.4.3/README.zh.md)：所有流式 client 跳过网关在长生成期间注入的心跳事件，覆盖 OpenAI Responses、OpenAI Chat Completions、Anthropic Messages 与 Gemini 四种协议。

- [2026-08-18] [版本 0.4.2](changelog/0.4.2/README.zh.md)：通用 OpenAI Responses 与 Anthropic Messages 协议 client，覆盖 OpenAI、OpenRouter、DeepSeek、Z.AI 与 MiniMax（通用 chat client 重命名为 `openai-chat`），支持 GPT-5.6，新增 `UniConfig.fast_mode`，并统一 Claude 与 Kimi 系列 client、对全家族拒绝 `temperature`。

- [2026-07-22] [版本 0.4.1](changelog/0.4.1/README.zh.md)：支持 Kimi K3、Gemini 3.6 代（gemini-3.6-flash、gemini-3.5-flash-lite）与 GLM-5.2，新增包含美元/人民币定价、上下文窗口与模态信息的受支持模型注册表，以及 `UnsupportedParameterError` 参数错误类。

- [2026-07-20] [版本 0.4.0](changelog/0.4.0/README.zh.md)：以 `fidelity` 内容项载荷取代 `signature`/`phase`（破坏性变更），OpenAI 兼容客户端原样回放上游的 reasoning 字段，支持 Claude 5，并强化了工具调用的流式处理。

- [2026-06-01] [版本 0.3.3](changelog/0.3.3/README.zh.md)：OpenAI 兼容的 embedding 输入格式。

- [2026-05-30] [版本 0.3.2](changelog/0.3.2/README.zh.md)：Claude 4.8、通用的 OpenAI Chat Completions 兼容客户端、中止支持、智能体技能，以及一次大范围的模型更新。

- [2026-04-28] [版本 0.3.1](changelog/0.3.1/README.zh.md)：Gemini TTS 与图像生成、GPT-5.5、UModelVerse 供应商，以及 Claude 的自动缓存。

- [2026-03-11] [版本 0.3.0](changelog/0.3.0/README.zh.md)：具备自适应思考能力的 Claude 4.6、带阶段标签的 GPT-5.4、Amazon Bedrock 上的 Claude，以及 GLM-5。

- [2026-01-22] [版本 0.2.0](changelog/0.2.0/README.zh.md)：Gemini 3、Claude 4.5、GLM-4.7、GPT-5.2 与 Qwen3 模型，以及面向 Claude 的提示缓存。
