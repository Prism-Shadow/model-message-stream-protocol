---
description: MMSP 的客户端构成、各客户端支持的模型，以及如何调用任意兼容端点。
---

客户端由 `client_type` 指定。**官方客户端**直接对接厂商原生 API，识别该厂商的模型，并从环境变量读取厂商的 key。**兼容客户端**则使用统一的接口协议，可调用任何提供该协议的端点。

使用模型时需传入精确的模型 id。如果模型 id 以已知的系列名开头，系统会自动识别其对应的官方客户端，此时可省略 `client_type`；否则会报错并要求显式指定。

## 官方客户端

| `client_type` | 模型 | 协议 | Key 与端点 |
| --- | --- | --- | --- |
| `openai-official` | `gpt-6.3-astra`、`gpt-6.2-astra`、`gpt-6.2-sol`、`gpt-6.1-sol`、`gpt-6.1-terra`、`gpt-6-astra`、`gpt-5.6-sol`、`gpt-5.5`；`text-embedding-3-large`、`text-embedding-3-small`；`gpt-image-2.6-sunburst`、`gpt-image-2.6-flare`、`gpt-image-2.5-sunburst`、`gpt-image-2.5-flare`；`gpt-transcribe` | OpenAI Responses；`text-embedding-*` 走 Embeddings；`gpt-image-*` 走 Images；`gpt-transcribe` 走 Audio Transcriptions | `OPENAI_API_KEY` `OPENAI_BASE_URL` |
| `anthropic-official` | `claude-opus-5-6`、`claude-sonnet-5-6`、`claude-opus-5-5`、`claude-sonnet-5-5`、`claude-haiku-5-5`、`claude-fable-5-1`、`claude-opus-5`、`claude-sonnet-5` | Anthropic Messages | `ANTHROPIC_API_KEY` `ANTHROPIC_BASE_URL` |
| `google-official` | `gemini-helium`、`gemini-4-neon`、`gemini-4-hydrogen`、`gemini-4-carbon`、`gemini-4-argon`、`gemini-3.8-flash`、`gemini-3.1-pro-preview`；`gemini-nano-banana-3`、`gemini-nano-banana-2.1`、`gemini-3.1-flash-image`、`gemini-3.8-flash-tts`、`gemini-omni-1.2-flash`；`gemini-embedding-2` | Gemini Interactions | `GEMINI_API_KEY` `GEMINI_BASE_URL` |
| `zai-official` | `glm-5.4`、`glm-5.3`、`glm-5.3-flash`、`glm-5.2` | Chat Completions | `ZAI_API_KEY` `ZAI_BASE_URL` |
| `moonshot-official` | `kimi-k3.2-flash`、`kimi-k3.1-pro`、`kimi-k3.1-pro-highspeed`、`kimi-k3`、`kimi-k2.6` | Chat Completions | `MOONSHOT_API_KEY` `MOONSHOT_BASE_URL` |
| `deepseek-official` | `deepseek-flash`、`deepseek-v4-pro`；`deepseek-search`、`deepseek-fetch`；`deepseek-tts`、`deepseek-asr` | Responses；`deepseek-search` 和 `deepseek-fetch` 走 Search 和 Fetch；`deepseek-tts` 和 `deepseek-asr` 走语音合成和语音识别 | `DEEPSEEK_API_KEY` `DEEPSEEK_BASE_URL` |
| `minimax-official` | `MiniMax-M4`、`MiniMax-M3.1-Flash`、`MiniMax-M3` | Responses | `MINIMAX_API_KEY` `MINIMAX_BASE_URL` |
| `jina-webtool` | `jina-search`、`jina-fetch` | Jina Search（`https://s.jina.ai`）、Reader（`https://r.jina.ai`） | `JINA_API_KEY` `JINA_BASE_URL` |

每行列出了客户端读取的环境变量：先是 key，然后是端点。端点默认为厂商官方地址。官方客户端始终读取这些变量，因此也能用于对接镜像了厂商 API 的网关。例如，OpenRouter 上的 `deepseek/deepseek-v4-pro` 可通过 `deepseek-official` 调用，SiliconFlow 上的 `Pro/moonshotai/Kimi-K2.6` 可通过 `moonshot-official` 调用，只需传入网关的 `base_url` 和 `api_key` 即可。

Kimi K3.2 Flash（`kimi-k3.2-flash`）需向 Moonshot 单独申请访问权限。该模型在 `moonshot-official` 上支持文本和图片输入，上下文窗口为 1,048,576 个 token。它始终开启思考，支持 `low`、`medium`、`high`、`xhigh` 和 `max`（默认），`none` 按 `low` 处理。

Claude Opus 5.6 和 Sonnet 5.6 在 `anthropic-official` 上始终开启思考，支持从 `low` 到 `max` 的五个档位，默认 `medium`，`none` 按 `low` 处理。强制调用工具（`tool_choice` 为 `"required"` 或工具名列表）或启用 `fast_mode` 会抛出 `UnsupportedParameterError`。

Gemini 4 Carbon（`gemini-4-carbon`）和 Gemini 4 Argon（`gemini-4-argon`）支持 `low`、`medium`（默认）和 `high` 思考档位，Carbon 每轮的思考更多。MMSP 将 `none` 映射为 `low`，将 `xhigh`/`max` 映射为 `high`。二者的 1,048,576-token 上下文窗口由输入、思考和输出共享，同步流式输出最多 65,536 tokens。更长输出需要 Google 的存储式后台执行，不在 MMSP 的无状态流式接口范围内。缓存仅支持隐式缓存。

Gemini Helium（`gemini-helium`）、Gemini 4 Neon（`gemini-4-neon`）和 Gemini 4 Hydrogen（`gemini-4-hydrogen`）在 `google-official` 上支持 `low`、`medium`、`high`（默认）和 `xhigh` 思考档位。MMSP 将 `none` 映射为 `low`，将 `max` 映射为 `xhigh`（在 `google-genai` 上，由于 SDK 的 `ThinkingLevel` 枚举最高只到 `HIGH`，`xhigh` 和 `max` 映射为 `high`）。Neon 和 Hydrogen 的上下文窗口和缓存与 Carbon 相同。

在 `google-official` 上，Helium 以 `processing: "static"` 处理用户视频，使后续轮次可以重放视频，无需保存 Google 的中间处理步骤。

Gemini Omni 1.2 Flash（`gemini-omni-1.2-flash`）生成视频：它以一个 `inline_data` 内容项返回带音轨的 MP4，默认采用 Google 的设置（16:9、720p、10 秒；仅[视频输出](/zh/docs/usage/#gemini-omni-视频示例)约 0.70 美元），`video_config` 可以设置 `aspect_ratio`（`16:9`、`9:16`）、`resolution`（`360p` 到 `4K`）和 `duration`（3 到 15 秒）。MMSP 只发送最新一条消息中的文本和图片，并且不发送 `max_tokens`，因为视频本身的 token 也计入 Google 的上限。它支持 `low` 和 `high` 两档思考：`none` 和 `low` 按 `low` 运行，其余按 `high`。`tools`、`tool_choice`、`image_config` 和 `fast_mode` 会抛出 `UnsupportedParameterError`。

MiniMax-M4（`MiniMax-M4`）和 MiniMax-M3.1-Flash（`MiniMax-M3.1-Flash`）始终思考，支持 `low` 到 `max` 档位（默认 `max`）。MMSP 将 `none` 映射为 `low`，`xhigh` 和 `max` 原样传递。它们没有 priority 档位，也会忽略 `tool_choice: "none"`，因此 `fast_mode` 和 `tool_choice: "none"` 会抛出 `UnsupportedParameterError`。

GPT-6.3 Astra（`gpt-6.3-astra`，以及 OpenRouter 上的 `openai/gpt-6.3-astra`）可以读取音频：用户消息中 MIME 类型为 `audio/*` 的 `inline_data` 项以 Responses API 的 `input_audio` 部件发送，`openai-official` 支持 WAV、MP3、M4A、WebM 与 Ogg，OpenRouter 只接受 WAV 与 MP3。其他 GPT 模型收到音频、助手消息中含音频或格式不受支持时，抛出 `UnsupportedContentError`。OpenAI 的用量不单列音频计数，因此除非服务端报告 `audio_tokens`，音频 token 按文本计。

GLM-5.4（`glm-5.4`）沿用 GLM-5.3 的思考约定（始终思考，档位为 `low`、`high` 和 `max`），并与 `glm-5.3-flash` 一样支持图像输入；`zai-official` 只向这两个 GLM 发送图像。

## 按模型 id 路由

若不指定 `client_type`，系统会根据模型 id 开头的系列名自动路由：

| id 前缀 | `client_type` |
| --- | --- |
| `gpt-`、`text-embedding-` | `openai-official` |
| `claude-` | `anthropic-official` |
| `gemini-` | `google-official` |
| `glm-` | `zai-official` |
| `kimi-` | `moonshot-official` |
| `deepseek-` | `deepseek-official` |
| `minimax-` | `minimax-official` |
| `jina-` | `jina-webtool` |

匹配不区分大小写，因此 `MiniMax-M3` 也能正确路由。网关的模型 id（如 `moonshotai/kimi-k3`）或 Amazon Bedrock 的 id（如 `global.anthropic.claude-fable-5`）不以已知系列开头，必须显式指定 `client_type`。环境变量 `CLIENT_TYPE` 可为代码中未指定的客户端设置默认值。

代码中的支持模型列表始终保持最新，包含每个模型的 base URL、客户端类型、模态、上下文窗口、价格和[思考级别](/zh/docs/configuration/#thinking_level)：

<div class="code-group">

```typescript
import { listSupportedModels } from "@prismshadow/mmsp";

const models = listSupportedModels("CNY"); // 默认 "USD"
```

```python
from mmsp import list_supported_models

models = list_supported_models(currency="CNY")  # 默认 "USD"
```

</div>

注册表中每一项的 [`thinking`](/zh/docs/configuration/#thinking_level) 描述该模型、端点和客户端组合支持的思考等级。`levels` 是向其模型发送不同内容的级别，从低到高，只有 `none` 能关闭思考时才包含 `none`；`default` 是厂商为不带 `thinking_level` 的请求写明的级别，否则为 `levels` 的中位数，网关的项取其模型的厂商写明的默认级别（只要该项列出了它），与同一模型在厂商端点上一致；`applies_as` 是其他每个级别实际运行的列出级别。每个列出级别的项都带有默认级别，因此宿主总是保存并显示一个明确的级别。`openai-chat` 的项只在其端点有文档写明接受 `reasoning_effort` 时列出级别，带有端点写明的默认级别，且不把其他级别按列出级别运行。不适用时省略 `thinking`，例如从不推理的模型。

## 兼容客户端

十四个兼容客户端可调用任何提供对应协议的端点。使用时需用 `client_type` 指定协议，并同时提供端点和 key：可以传入 `base_url` 和 `api_key` 参数，或在环境变量中设置 `OPENAI_BASE_URL` 和 `OPENAI_API_KEY`（`ant-messages` 对应 `ANTHROPIC_` 变量对，`google-genai` 对应 `GEMINI_` 变量对，`deepseek-webtool`、`deepseek-speech` 和 `deepseek-transcription` 对应 `DEEPSEEK_` 变量对，`dashscope-video` 对应 `DASHSCOPE_` 变量对，`openai-chat-vllm-adapter` 对应 `VLLM_` 变量对，`mmsp` 对应 `MMSP_` 变量对）。如果传入的 `base_url` 不是客户端的默认端点，又不提供 `api_key`，会报错：环境变量中的 key 不会自动用于代码指定的端点（[规则](/zh/docs/client/)）。`openai-chat-vllm-adapter` 和 `mmsp` 例外：它们的服务端可以不要 key，因此改为不带 key 调用；两者都不传时，分别发往 `http://127.0.0.1:8000/v1` 和 `http://127.0.0.1:25752/v1`。

| `client_type` | 协议 | 提供方 |
| --- | --- | --- |
| `openai-responses` | OpenAI Responses | OpenAI、OpenRouter、DeepSeek、Z.AI、MiniMax |
| `openai-chat` | OpenAI Chat Completions。`openai` 是其别名。 | 大多数网关、SiliconFlow、vLLM |
| `openai-chat-vllm-adapter` | vLLM 提供的 Chat Completions。将 `thinking_level` 映射到模板自有的开关。 | vLLM |
| `openai-embedding` | OpenAI Embeddings | 任何向量端点 |
| `openai-image` | OpenAI Images，`/images/generations`，消息带参考图时用 `/images/edits`：每条消息一张图 | OpenAI、OpenRouter、TokenDance |
| `openai-speech` | OpenAI Audio Speech，`/audio/speech`：音频边生成边流出 | OpenAI、OpenRouter |
| `openai-transcription` | OpenAI Audio Transcriptions，`/audio/transcriptions`：每条消息一个音频内容项 | OpenAI、OpenRouter |
| `ant-messages` | Anthropic Messages | Anthropic、OpenRouter、DeepSeek、Z.AI、MiniMax |
| `google-genai` | Google generateContent，即 Google GenAI SDK 所用的协议 | Vertex AI、Gemini API、代理此协议的网关 |
| `deepseek-webtool` | DeepSeek 的网页搜索与网页抓取，`/v1/tools/search` 和 `/v1/tools/fetch` | DeepSeek、TokenDance |
| `deepseek-speech` | DeepSeek 的语音合成，`/v1/tools/tts`：边生成边流出原始 PCM | DeepSeek |
| `deepseek-transcription` | DeepSeek 的语音识别，`/v1/tools/asr`：每条消息一个 WAV 或 Ogg Opus 内容项 | DeepSeek、TokenDance |
| `dashscope-video` | DashScope 的异步视频生成，先 `/services/aigc/video-generation/video-synthesis` 再 `/tasks/{task_id}`：每条消息一段视频 | DashScope、TokenDance |
| `mmsp` | MMSP 本身 | [MMSP 服务端](/zh/docs/server/) |

如果网关支持多种协议，优先选择 `openai-responses`。OpenRouter 为其所有托管模型提供此协议；SiliconFlow 仅提供 Chat Completions。

在 OpenRouter 上，`anthropic/claude-opus-5.6`、`anthropic/claude-sonnet-5.6`、`google/gemini-helium` 和 `openai/gpt-6.3-astra` 均使用 `openai-responses`。该客户端向 Helium 发送文本、图片和音频，视频输入请使用 `google-official`。

<div class="code-group">

```typescript
const client = new AutoLLMClient({
  model: "qwen/qwen3.8-27b",
  clientType: "openai-responses",
  baseUrl: "https://openrouter.ai/api/v1",
  apiKey: process.env.OPENROUTER_API_KEY,
});
```

```python
client = AutoLLMClient(
    model="qwen/qwen3.8-27b",
    client_type="openai-responses",
    base_url="https://openrouter.ai/api/v1",
    api_key=os.environ["OPENROUTER_API_KEY"],
)
```

</div>

常见网关的 base URL，以及示例读取 key 所用的环境变量：

<div class="gateway-endpoints">

| 网关 | Base URL | Key |
| --- | --- | --- |
| OpenRouter | `https://openrouter.ai/api/v1` | `OPENROUTER_API_KEY` |
| SiliconFlow | `https://api.siliconflow.cn/v1` | `SILICONFLOW_API_KEY` |
| TokenDance（词元跳动） | `https://tokendance.space/gateway/v1`，Anthropic Messages 使用 `https://tokendance.space/gateway`，`deepseek-webtool` 和 `deepseek-transcription` 使用 `https://tokendance.space/gateway/deepseek` | `TOKENDANCE_API_KEY` |
| Google Vertex AI | `https://aiplatform.googleapis.com` | `VERTEX_API_KEY`：服务账号 JSON |
| Amazon Bedrock | `bedrock://<region>`，例如 `bedrock://us-east-1` | `BEDROCK_API_KEY`：`ACCESS_KEY,SECRET_KEY` |
| ModelVerse | `https://api.modelverse.cn/v1`，Claude 模型使用 `https://api.modelverse.cn/` | `MODELVERSE_API_KEY` |
| OpenCode Go | `https://opencode.ai/inference/go/openai/v1`，Anthropic Messages 使用 `https://opencode.ai/inference/go/anthropic`，Gemini 使用 `https://opencode.ai/inference/go/google` | `OPENCODE_API_KEY` |
| Fireworks AI | `https://api.fireworks.ai/inference/v1` | `FIREWORKS_API_KEY` |
| DashScope（阿里云百炼） | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `DASHSCOPE_API_KEY` |
| Qwen Token Plan | `https://token-plan.cn-beijing.maas.aliyuncs.com/compatible-mode/v1` | `QWEN_TOKEN_PLAN_API_KEY`：Token Plan 的 key，只能用于这个端点 |
| Atlas Cloud | `https://api.atlascloud.ai/v1` | `ATLASCLOUD_API_KEY` |
| Penguin Go | `https://go.penguin.ooo/api/v1` | `PENGUIN_GO_API_KEY` |
| ModelScope（魔搭） | `https://api-inference.modelscope.cn/v1` | `MODELSCOPE_API_KEY`：账号的访问令牌 |
| vLLM | `http://127.0.0.1:8000/v1/` | `VLLM_API_KEY`，仅在服务端启动时设置了 key 才需要 |

</div>

Kimi K3.2 Flash 在两个网关都使用 `moonshot-official`。TokenDance 的模型 ID 为 `kimi-k3.2-flash`，上下文窗口为 1,000,000 个 token。OpenRouter 的模型 ID 为 `moonshotai/kimi-k3.2-flash`，上下文窗口为 1,048,576 个 token。在 TokenDance 上，`glm-5.4` 使用 `zai-official`，`minimax-m4` 使用 `minimax-official`。

HY4.1 Flash 在两个网关都使用 `openai-responses`。TokenDance 的模型 ID 为 `hy4.1-flash`，OpenRouter 的模型 ID 为 `tencent/hy4.1-flash`。将 `thinking_level` 设为 `none` 可关闭思考，其余档位均按默认的 `high` 处理。

TokenDance 用一个 key 提供多种协议。它的模型列表写明了每个模型支持的协议；选择支持其中一种协议的客户端，例如 `qwen3.5-flash` 用 `openai-chat`，`ling-3.1-flash` 用 `ant-messages`；TokenDance 支持厂商自有 API 时选用厂商的官方客户端：`kimi-k3` 用 `moonshot-official`，`glm-5.3` 用 `zai-official`。它为 DeepSeek 提供的 Responses 路径像 OpenAI 形态的服务端一样，把思维链放在 summary 通道上流式输出，因此 `deepseek-v4.1-flash` 用 `openai-responses`；`deepseek-v4.1-flash-1214` 及其别名 `deepseek-flash-latest` 的 Responses 路径则直接转发 DeepSeek 自己的 Responses API，思维链以 `reasoning_text` 输出，因此这两个 id 用 `deepseek-official`。只有当网关未给该模型的其他协议定价或其他协议不可用时，注册表才为它选择 `openai-chat`。若注册表条目未列出[思考等级](/zh/docs/configuration/#thinking_level)，MMSP 会省略 `reasoning_effort`。

OpenCode Go 也用一个 key 提供多种协议，每种协议各有自己的 base URL，它的文档写明了每个模型用哪种协议：`gpt-6-luna`、`gpt-5.6-luna`、`grok-4.7` 和 Muse Spark 系列用 `openai-responses`；`claude-haiku-5-5`、`minimax-m3` 和 Qwen 系列在 Anthropic 地址上用 `ant-messages`；`gemini-4-argon` 在 Google 地址上用 `google-genai`；其余模型用 `openai-chat`。Fireworks AI、DashScope、Qwen Token Plan 和 Atlas Cloud 上的所有模型都用 `openai-chat`，ModelScope 上的用 `openai-responses`。Penguin Go 是一个 MMSP 服务端，它的模型用 `mmsp`；vLLM 服务端的模型用 `openai-chat-vllm-adapter`。

## Vertex AI 上的 Gemini

指定 `google-genai`，并将服务账号的 JSON key 作为 API key 传入。Vertex AI 的 Interactions 端点不提供这些模型，所以使用 Interactions 的 `google-official` 会拒绝此类 key。无论是否传入 `base_url`，客户端都调用全球端点 `https://aiplatform.googleapis.com`。

<div class="code-group">

```typescript
const client = new AutoLLMClient({
  model: "gemini-3.8-flash",
  clientType: "google-genai",
  apiKey: fs.readFileSync("service-account.json", "utf8"),
});
```

```python
client = AutoLLMClient(
    model="gemini-3.8-flash",
    client_type="google-genai",
    api_key=open("service-account.json").read(),
)
```

</div>

思考签名仅在签发它的端点上有效。详见 [Fidelity](/zh/docs/fidelity/)。

## Amazon Bedrock 上的 Claude

指定 `anthropic-official`，将 `bedrock://<region>` 作为 base URL，并将 AWS 的 access key 与 secret key 用逗号连接后作为 API key 传入。模型 id 是 Bedrock 的推理配置文件，例如 `global.anthropic.claude-opus-5-5`；`global.` 配置文件按 Anthropic 的标价计费，地域配置文件（`us.`、`eu.`、`jp.`、`au.`）贵 10%。

<div class="code-group">

```typescript
const client = new AutoLLMClient({
  model: "global.anthropic.claude-opus-5-5",
  clientType: "anthropic-official",
  baseUrl: "bedrock://us-east-1",
  apiKey: process.env.BEDROCK_API_KEY, // "ACCESS_KEY,SECRET_KEY"
});
```

```python
client = AutoLLMClient(
    model="global.anthropic.claude-opus-5-5",
    client_type="anthropic-official",
    base_url="bedrock://us-east-1",
    api_key=os.environ["BEDROCK_API_KEY"],  # "ACCESS_KEY,SECRET_KEY"
)
```

</div>

## 接口协议

每个客户端在底层只使用一种协议，无论通过哪个 `client_type` 调用。

| `client_type` | 接口协议 |
| --- | --- |
| `google-official`、`google-genai` | `google-genai` |
| `anthropic-official`、`ant-messages` | `ant-messages` |
| `openai-official`、`deepseek-official`、`minimax-official`、`openai-responses` | `openai-responses` |
| `zai-official`、`moonshot-official`、`openai-chat`、`openai-chat-vllm-adapter` | `openai-chat` |
| `openai-embedding`，以及 `text-embedding-*` 下的 `openai-official` | `openai-embedding` |
| `openai-image`，以及 `gpt-image-*` 下的 `openai-official` | `openai-image` |
| `openai-speech` | `openai-speech` |
| `openai-transcription`，以及 `gpt-transcribe` 下的 `openai-official` | `openai-transcription` |
| `deepseek-webtool`，以及 `deepseek-search` 和 `deepseek-fetch` 下的 `deepseek-official` | `deepseek-webtool` |
| `deepseek-speech`，以及 `deepseek-tts` 下的 `deepseek-official` | `deepseek-speech` |
| `deepseek-transcription`，以及 `deepseek-asr` 下的 `deepseek-official` | `deepseek-transcription` |
| `dashscope-video` | `dashscope-video` |
| `jina-webtool` | `jina-webtool` |
| `mmsp` | `mmsp` |
