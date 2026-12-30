---
description: The clients MMSP is made of, the models each one serves, and how to call any compatible endpoint.
---

A client is named by its `client_type`. An **official client** speaks its vendor's own API, knows the vendor's models, and reads the vendor's key from the environment. A **compatible client** speaks one wire protocol for any endpoint that serves it.

Use exact model ids. A model id that begins with a known family names its official client on its own, so `client_type` may be omitted for it; any other id raises and asks for one.

## Official clients

| `client_type` | Models | Speaks | Key and endpoint |
| --- | --- | --- | --- |
| `openai-official` | `gpt-6.3-astra`, `gpt-6.2-astra`, `gpt-6.2-sol`, `gpt-6.1-sol`, `gpt-6.1-terra`, `gpt-6-astra`, `gpt-5.6-sol`, `gpt-5.5`; `text-embedding-3-large`, `text-embedding-3-small`; `gpt-image-2.6-sunburst`, `gpt-image-2.6-flare`, `gpt-image-2.5-sunburst`, `gpt-image-2.5-flare`; `gpt-transcribe` | OpenAI Responses; Embeddings for `text-embedding-*`; Images for `gpt-image-*`; Audio Transcriptions for `gpt-transcribe` | `OPENAI_API_KEY` `OPENAI_BASE_URL` |
| `anthropic-official` | `claude-opus-5-6`, `claude-sonnet-5-6`, `claude-opus-5-5`, `claude-sonnet-5-5`, `claude-haiku-5-5`, `claude-fable-5-1`, `claude-opus-5`, `claude-sonnet-5` | Anthropic Messages | `ANTHROPIC_API_KEY` `ANTHROPIC_BASE_URL` |
| `google-official` | `gemini-helium`, `gemini-4-neon`, `gemini-4-hydrogen`, `gemini-4-carbon`, `gemini-4-argon`, `gemini-3.8-flash`, `gemini-3.1-pro-preview`; `gemini-nano-banana-3`, `gemini-nano-banana-2.1`, `gemini-3.1-flash-image`, `gemini-3.8-flash-tts`, `gemini-omni-1.2-flash`; `gemini-embedding-2` | Gemini Interactions | `GEMINI_API_KEY` `GEMINI_BASE_URL` |
| `zai-official` | `glm-5.4`, `glm-5.3`, `glm-5.3-flash`, `glm-5.2` | Chat Completions | `ZAI_API_KEY` `ZAI_BASE_URL` |
| `moonshot-official` | `kimi-k3.2-flash`, `kimi-k3.1-pro`, `kimi-k3.1-pro-highspeed`, `kimi-k3`, `kimi-k2.6` | Chat Completions | `MOONSHOT_API_KEY` `MOONSHOT_BASE_URL` |
| `deepseek-official` | `deepseek-flash`, `deepseek-v4-pro`; `deepseek-search`, `deepseek-fetch`; `deepseek-tts`, `deepseek-asr` | Responses; Search and Fetch for `deepseek-search` and `deepseek-fetch`; speech and recognition for `deepseek-tts` and `deepseek-asr` | `DEEPSEEK_API_KEY` `DEEPSEEK_BASE_URL` |
| `minimax-official` | `MiniMax-M4`, `MiniMax-M3.1-Flash`, `MiniMax-M3` | Responses | `MINIMAX_API_KEY` `MINIMAX_BASE_URL` |
| `jina-webtool` | `jina-search`, `jina-fetch` | Jina Search on `https://s.jina.ai`, Reader on `https://r.jina.ai` | `JINA_API_KEY` `JINA_BASE_URL` |

Each row names the environment variables the client reads: the key, then the endpoint, which defaults to the vendor's own. An official client reads them whatever endpoint it is given, so it also serves a gateway that mirrors the vendor's API: OpenRouter serves `deepseek/deepseek-v4-pro` through `deepseek-official`, and SiliconFlow serves `Pro/moonshotai/Kimi-K2.6` through `moonshot-official`, each with the gateway's `base_url` and `api_key`.

Kimi K3.2 Flash (`kimi-k3.2-flash`) requires separate access from Moonshot. On `moonshot-official` it accepts text and images in a 1,048,576-token context window. Thinking is always on at `low`, `medium`, `high`, `xhigh` or `max` (default). MMSP maps `none` to `low`.

Claude Opus 5.6 and Sonnet 5.6 always think on `anthropic-official`. They support all five levels from `low` to `max` and default to `medium`. MMSP maps `none` to `low`. Forcing a tool call (`tool_choice` set to `"required"` or a list of names) or enabling `fast_mode` raises `UnsupportedParameterError`.

Gemini 4 Carbon (`gemini-4-carbon`) and Gemini 4 Argon (`gemini-4-argon`) support `low`, `medium` (default), and `high` thinking; Carbon spends more thinking per turn. MMSP maps `none` to `low` and `xhigh`/`max` to `high`. Their 1,048,576-token context window is shared by input, thinking, and output; synchronous streaming is limited to 65,536 output tokens. Longer outputs require Google's stored background execution, outside MMSP's stateless streaming interface. Caching is implicit only.

Gemini Helium (`gemini-helium`), Gemini 4 Neon (`gemini-4-neon`) and Gemini 4 Hydrogen (`gemini-4-hydrogen`) support `low`, `medium`, `high` (default) and `xhigh` thinking on `google-official`. MMSP maps `none` to `low` and `max` to `xhigh` (on `google-genai`, where the SDK's `ThinkingLevel` enum stops at `HIGH`, `xhigh` and `max` map to `high`). Neon and Hydrogen share Carbon's context window and caching.

For user videos, `google-official` sets `processing: "static"` on Helium so later turns can replay the video without storing intermediate processing steps.

Gemini Omni 1.2 Flash (`gemini-omni-1.2-flash`) generates video: it answers with one `inline_data` item holding an MP4 with its audio, at Google's defaults (16:9, 720p, 10 seconds; about $0.70 for [video output alone](/docs/usage/#gemini-omni-video-example)) unless `video_config` sets the `aspect_ratio` (`16:9`, `9:16`), the `resolution` (`360p` to `4K`) or the `duration` (3 to 15 seconds). MMSP sends only the newest message, its text and images, and leaves `max_tokens` unsent, since the video's own tokens count against Google's limit. It supports `low` and `high` thinking: `none` and `low` run at `low`, the rest at `high`. `tools`, `tool_choice`, `image_config` and `fast_mode` raise `UnsupportedParameterError`.

MiniMax-M4 (`MiniMax-M4`) and MiniMax-M3.1-Flash (`MiniMax-M3.1-Flash`) always think and support `low` through `max` (default `max`). MMSP maps `none` to `low` and passes `xhigh` and `max` through. They have no priority tier and ignore `tool_choice: "none"`, so `fast_mode` and `tool_choice: "none"` raise `UnsupportedParameterError`.

GPT-6.3 Astra (`gpt-6.3-astra`, and `openai/gpt-6.3-astra` on OpenRouter) reads audio: an `inline_data` item with an `audio/*` MIME type in a user message goes out as the Responses API's `input_audio` part, in WAV, MP3, M4A, WebM or Ogg on `openai-official` and in WAV or MP3 on OpenRouter, which takes no other format. Audio on another GPT model, in an assistant message or in another format raises `UnsupportedContentError`. OpenAI reports no audio count in the usage, so its tokens are counted as text unless the server reports `audio_tokens`.

GLM-5.4 (`glm-5.4`) keeps GLM-5.3's thinking contract (always on; `low`, `high` and `max`) and reads images, as `glm-5.3-flash` does; `zai-official` sends image items to these two GLMs only.

## Routing by model id

Without a `client_type`, the family the model id begins with names the client:

| The id begins with | `client_type` |
| --- | --- |
| `gpt-`, `text-embedding-` | `openai-official` |
| `claude-` | `anthropic-official` |
| `gemini-` | `google-official` |
| `glm-` | `zai-official` |
| `kimi-` | `moonshot-official` |
| `deepseek-` | `deepseek-official` |
| `minimax-` | `minimax-official` |
| `jina-` | `jina-webtool` |

The match ignores case, so `MiniMax-M3` routes. A gateway's id such as `moonshotai/kimi-k3`, or Amazon Bedrock's `global.anthropic.claude-fable-5`, begins with no family and needs its `client_type`. The environment variable `CLIENT_TYPE` names one for every client the code does not.

The list in code is always current, with the base URL, the client, the modalities, the context window, the price and the [thinking levels](/docs/configuration/#thinking_level) of every entry:

<div class="code-group">

```typescript
import { listSupportedModels } from "@prismshadow/mmsp";

const models = listSupportedModels("CNY"); // "USD" by default
```

```python
from mmsp import list_supported_models

models = list_supported_models(currency="CNY")  # "USD" by default
```

</div>

A registry entry's [`thinking`](/docs/configuration/#thinking_level) describes the levels available for that model, endpoint and client. It includes `levels`, the levels that send something different to its model, from lowest to highest, with `none` among them only where it turns thinking off; `default`, the one its vendor documents for a request without `thinking_level`, else the median of `levels`, a gateway entry taking the default its model's vendor documents where the entry lists it, as the same model has on the vendor's endpoint; and `applies_as`, the listed level each other level runs as. Every entry with levels has a default, so a host always stores and shows an explicit level. An `openai-chat` entry lists levels only where its endpoint is documented to take `reasoning_effort`, with the default the endpoint documents, and runs no other level as one of them. `thinking` is left out where no level applies, as on a model that never reasons.

## Compatible clients

Fourteen compatible clients call any endpoint that serves their protocol. Name one with `client_type`, and give it the endpoint and its key together: as `base_url` and `api_key`, or as `OPENAI_BASE_URL` and `OPENAI_API_KEY` in the environment (the `ANTHROPIC_` pair for `ant-messages`, the `GEMINI_` pair for `google-genai`, the `DEEPSEEK_` pair for `deepseek-webtool`, `deepseek-speech` and `deepseek-transcription`, the `DASHSCOPE_` pair for `dashscope-video`, the `VLLM_` pair for `openai-chat-vllm-adapter`, the `MMSP_` pair for `mmsp`). A `base_url` other than the client's default endpoint without an `api_key` raises: the environment's key is not sent to an endpoint named in code ([the rule](/docs/client/)). `openai-chat-vllm-adapter` and `mmsp` call it keyless instead, because their servers may take no key; without either, they reach `http://127.0.0.1:8000/v1` and `http://127.0.0.1:25752/v1`.

| `client_type` | Protocol | Served by |
| --- | --- | --- |
| `openai-responses` | OpenAI Responses | OpenAI, OpenRouter, DeepSeek, Z.AI, MiniMax |
| `openai-chat` | OpenAI Chat Completions. `openai` is an alias. | Most gateways, SiliconFlow, vLLM |
| `openai-chat-vllm-adapter` | Chat Completions as vLLM serves it. Maps `thinking_level` onto the template's own switches. | vLLM |
| `openai-embedding` | OpenAI Embeddings | Any embedding endpoint |
| `openai-image` | OpenAI Images, `/images/generations`, and `/images/edits` for a message with reference images: one image per message | OpenAI, OpenRouter, TokenDance |
| `openai-speech` | OpenAI Audio Speech, `/audio/speech`: the audio streams as it is made | OpenAI, OpenRouter |
| `openai-transcription` | OpenAI Audio Transcriptions, `/audio/transcriptions`: one audio item per message | OpenAI, OpenRouter |
| `ant-messages` | Anthropic Messages | Anthropic, OpenRouter, DeepSeek, Z.AI, MiniMax |
| `google-genai` | Google generateContent, as the Google GenAI SDK speaks it | Vertex AI, the Gemini API, gateways that proxy it |
| `deepseek-webtool` | DeepSeek's web search and page fetch, `/v1/tools/search` and `/v1/tools/fetch` | DeepSeek, TokenDance |
| `deepseek-speech` | DeepSeek's speech, `/v1/tools/tts`: raw PCM streams as it is made | DeepSeek |
| `deepseek-transcription` | DeepSeek's recognition, `/v1/tools/asr`: one WAV or Ogg Opus item per message | DeepSeek, TokenDance |
| `dashscope-video` | DashScope's asynchronous video synthesis, `/services/aigc/video-generation/video-synthesis` then `/tasks/{task_id}`: one video per message | DashScope, TokenDance |
| `mmsp` | MMSP itself | An [MMSP server](/docs/server/) |

Where a gateway serves more than one, prefer `openai-responses`. OpenRouter serves it for every model it hosts; SiliconFlow serves Chat Completions only.

On OpenRouter, use `openai-responses` for `anthropic/claude-opus-5.6`, `anthropic/claude-sonnet-5.6`, `google/gemini-helium` and `openai/gpt-6.3-astra`. This client sends text, images and audio to Helium. For video input, use `google-official`.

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

Common base URLs, and the variable the examples read each key from:

<div class="gateway-endpoints">

| Gateway | Base URL | Key |
| --- | --- | --- |
| OpenRouter | `https://openrouter.ai/api/v1` | `OPENROUTER_API_KEY` |
| SiliconFlow | `https://api.siliconflow.cn/v1` | `SILICONFLOW_API_KEY` |
| TokenDance | `https://tokendance.space/gateway/v1`, `https://tokendance.space/gateway` for Anthropic Messages, and `https://tokendance.space/gateway/deepseek` for `deepseek-webtool` and `deepseek-transcription` | `TOKENDANCE_API_KEY` |
| Google Vertex AI | `https://aiplatform.googleapis.com` | `VERTEX_API_KEY`: the service-account JSON |
| Amazon Bedrock | `bedrock://<region>`, such as `bedrock://us-east-1` | `BEDROCK_API_KEY`: `ACCESS_KEY,SECRET_KEY` |
| ModelVerse | `https://api.modelverse.cn/v1`, and `https://api.modelverse.cn/` for Claude | `MODELVERSE_API_KEY` |
| OpenCode Go | `https://opencode.ai/inference/go/openai/v1`, `https://opencode.ai/inference/go/anthropic` for Anthropic Messages, and `https://opencode.ai/inference/go/google` for Gemini | `OPENCODE_API_KEY` |
| Fireworks AI | `https://api.fireworks.ai/inference/v1` | `FIREWORKS_API_KEY` |
| DashScope | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `DASHSCOPE_API_KEY` |
| Qwen Token Plan | `https://token-plan.cn-beijing.maas.aliyuncs.com/compatible-mode/v1` | `QWEN_TOKEN_PLAN_API_KEY`: a Token Plan key, which works only at this endpoint |
| Atlas Cloud | `https://api.atlascloud.ai/v1` | `ATLASCLOUD_API_KEY` |
| Penguin Go | `https://go.penguin.ooo/api/v1` | `PENGUIN_GO_API_KEY` |
| ModelScope | `https://api-inference.modelscope.cn/v1` | `MODELSCOPE_API_KEY`: the account's access token |
| vLLM | `http://127.0.0.1:8000/v1/` | `VLLM_API_KEY`, only when the server is started with one |

</div>

Kimi K3.2 Flash uses `moonshot-official` on both gateways. Use `kimi-k3.2-flash` on TokenDance (1,000,000 tokens) or `moonshotai/kimi-k3.2-flash` on OpenRouter (1,048,576 tokens). On TokenDance, `glm-5.4` uses `zai-official` and `minimax-m4` uses `minimax-official`.

HY4.1 Flash uses `openai-responses` on both gateways. Use `hy4.1-flash` on TokenDance or `tencent/hy4.1-flash` on OpenRouter. Set `thinking_level` to `none` to turn thinking off. All other levels use `high`, the default.

TokenDance serves several protocols with one key. Its model list names the protocols of each model; pick a client that speaks one of them, such as `qwen3.5-flash` through `openai-chat` or `ling-3.1-flash` through `ant-messages`, and the vendor's official client where TokenDance speaks the vendor's API: `kimi-k3` through `moonshot-official`, `glm-5.3` through `zai-official`. Its Responses path for DeepSeek streams the chain of thought on the summary channel, as an OpenAI-shaped server does, so `deepseek-v4.1-flash` takes `openai-responses`; for `deepseek-v4.1-flash-1214` and its alias `deepseek-flash-latest` it relays DeepSeek's own Responses API, chain of thought as `reasoning_text`, so those ids take `deepseek-official`. The registry selects `openai-chat` for TokenDance when the gateway lists no prices for other protocols for that model or those protocols fail. If the entry lists no [thinking levels](/docs/configuration/#thinking_level), MMSP omits `reasoning_effort`.

OpenCode Go also serves several protocols with one key, each at its own base URL, and its docs name the protocol of each model: `openai-responses` for `gpt-6-luna`, `gpt-5.6-luna`, `grok-4.7` and the Muse Spark models; `ant-messages` at the Anthropic base for `claude-haiku-5-5`, `minimax-m3` and the Qwen models; `google-genai` at the Google base for `gemini-4-argon`; and `openai-chat` for the rest. On Fireworks AI, DashScope, Qwen Token Plan and Atlas Cloud every model takes `openai-chat`, and on ModelScope `openai-responses`. Penguin Go is an MMSP server, so its models take `mmsp`; a vLLM server's take `openai-chat-vllm-adapter`.

## Gemini on Vertex AI

Name `google-genai` and pass the service-account JSON key as the API key. Vertex AI's Interactions endpoint serves none of these models, so `google-official`, which speaks Interactions, refuses such a key. The client calls the global endpoint, `https://aiplatform.googleapis.com`, with or without that `base_url`.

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

Thought signatures replay only on the endpoint that issued them. See [Fidelity](/docs/fidelity/).

## Claude on Amazon Bedrock

Name `anthropic-official`, pass `bedrock://<region>` as the base URL and the AWS access key and secret key, joined by a comma, as the API key. The model id is a Bedrock inference profile such as `global.anthropic.claude-opus-5-5`; the `global.` profiles cost the Anthropic list price, the geo profiles (`us.`, `eu.`, `jp.`, `au.`) 10% more.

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

## Wire protocols

Every client speaks one protocol on the wire, whichever `client_type` reaches it.

| `client_type` | Wire protocol |
| --- | --- |
| `google-official`, `google-genai` | `google-genai` |
| `anthropic-official`, `ant-messages` | `ant-messages` |
| `openai-official`, `deepseek-official`, `minimax-official`, `openai-responses` | `openai-responses` |
| `zai-official`, `moonshot-official`, `openai-chat`, `openai-chat-vllm-adapter` | `openai-chat` |
| `openai-embedding`, and `openai-official` for `text-embedding-*` | `openai-embedding` |
| `openai-image`, and `openai-official` for `gpt-image-*` | `openai-image` |
| `openai-speech` | `openai-speech` |
| `openai-transcription`, and `openai-official` for `gpt-transcribe` | `openai-transcription` |
| `deepseek-webtool`, and `deepseek-official` for `deepseek-search` and `deepseek-fetch` | `deepseek-webtool` |
| `deepseek-speech`, and `deepseek-official` for `deepseek-tts` | `deepseek-speech` |
| `deepseek-transcription`, and `deepseek-official` for `deepseek-asr` | `deepseek-transcription` |
| `dashscope-video` | `dashscope-video` |
| `jina-webtool` | `jina-webtool` |
| `mmsp` | `mmsp` |
