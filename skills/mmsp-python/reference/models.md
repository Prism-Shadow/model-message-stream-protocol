# Model Selection

Use exact model IDs, and pass the model's client type as `client_type`. If a model ID is not listed, ask the user to confirm the exact ID before using it. A model ID that begins with a known family (`gpt-`, `text-embedding-`, `claude-`, `gemini-`, `glm-`, `kimi-`, `deepseek-`, `minimax-`, `jina-`) names its official client on its own, so `client_type` may be omitted for it; any other ID, such as a gateway's `moonshotai/kimi-k3` or Bedrock's `global.anthropic.claude-fable-5`, raises without one. The supported model entries (base URL, client, modalities, context window, and USD/CNY prices by modality for input, output and cached, with `mmsp.compute_cost()` to price a turn) are also available at runtime via `mmsp.list_supported_models()`.

| Family | Provider | Model IDs | Client type | API Key | Base URL |
| --- | --- | --- | --- | --- | --- |
| Gemini Helium | Official | `gemini-helium` | `google-official` | `GEMINI_API_KEY` | `GEMINI_BASE_URL` |
| Gemini Helium | OpenRouter | `google/gemini-helium` | `openai-responses` | `OPENAI_API_KEY` | `OPENAI_BASE_URL` |
| Gemini 4 | Official | `gemini-4-neon`, `gemini-4-hydrogen`, `gemini-4-carbon`, `gemini-4-argon` | `google-official` | `GEMINI_API_KEY` | `GEMINI_BASE_URL` |
| Gemini 4 | Vertex AI | `gemini-4-hydrogen`, `gemini-4-argon` | `google-genai` | the service-account JSON as the key | `GEMINI_BASE_URL` |
| Gemini 4 | OpenRouter | `google/gemini-4-neon`, `google/gemini-4-hydrogen`, `google/gemini-4-carbon`, `google/gemini-4-argon` | `openai-responses` | `OPENAI_API_KEY` | `OPENAI_BASE_URL` |
| Gemini 3 | Official / Vertex AI | `gemini-3.1-pro-preview`, `gemini-3.1-flash-lite` | `google-official` (Vertex AI: `google-genai`) | `GEMINI_API_KEY` (Vertex AI: the service-account JSON as the key) | `GEMINI_BASE_URL` |
| Gemini 3.6 | Official / Vertex AI | `gemini-3.6-flash`, `gemini-3.5-flash-lite` | `google-official` (Vertex AI: `google-genai`) | `GEMINI_API_KEY` (Vertex AI: the service-account JSON as the key) | `GEMINI_BASE_URL` |
| Gemini 3.8 | Official / Vertex AI | `gemini-3.8-flash` | `google-official` (Vertex AI: `google-genai`) | `GEMINI_API_KEY` (Vertex AI: the service-account JSON as the key) | `GEMINI_BASE_URL` |
| Gemini Image | Official / Vertex AI | `gemini-nano-banana-3`, `gemini-nano-banana-2.1`, `gemini-3.1-flash-image`, `gemini-3.1-flash-lite-image`, `gemini-3-pro-image` | `google-official` (Vertex AI: `google-genai`) | `GEMINI_API_KEY` (Vertex AI: the service-account JSON as the key) | `GEMINI_BASE_URL` |
| Gemini Image | OpenRouter | `google/gemini-nano-banana-3`, `google/gemini-nano-banana-2.1` | `openai-image` | `OPENAI_API_KEY` | `OPENAI_BASE_URL` |
| Gemini 3.8 TTS | Official / Vertex AI | `gemini-3.8-flash-tts`, `gemini-3.8-flash-lite-tts` | `google-official` (Vertex AI: `google-genai`, `gemini-3.8-flash-tts`) | `GEMINI_API_KEY` (Vertex AI: the service-account JSON as the key) | `GEMINI_BASE_URL` |
| Gemini 3.8 TTS | OpenRouter | `google/gemini-3.8-flash-tts`, `google/gemini-3.8-flash-lite-tts` | `openai-speech` | `OPENAI_API_KEY` | `OPENAI_BASE_URL` |
| Gemini Omni | Official | `gemini-omni-1.2-flash` (video generation) | `google-official` | `GEMINI_API_KEY` | `GEMINI_BASE_URL` |
| Gemini Embedding | Official / Vertex AI | `gemini-embedding-2` | `google-official` (Vertex AI: `google-genai`) | `GEMINI_API_KEY` (Vertex AI: the service-account JSON as the key) | `GEMINI_BASE_URL` |
| Claude 4.6 | Official / ModelVerse | `claude-sonnet-4-6` | `anthropic-official` | `ANTHROPIC_API_KEY` | `ANTHROPIC_BASE_URL` |
| Claude 4.6 | Bedrock | `global.anthropic.claude-sonnet-4-6` | `anthropic-official` | `ANTHROPIC_API_KEY` (`ACCESS_KEY,SECRET_KEY`) | `ANTHROPIC_BASE_URL` (`bedrock://us-east-1`) |
| Claude 4.7 | Official / ModelVerse | `claude-opus-4-7` | `anthropic-official` | `ANTHROPIC_API_KEY` | `ANTHROPIC_BASE_URL` |
| Claude 4.7 | Bedrock | `global.anthropic.claude-opus-4-7` | `anthropic-official` | `ANTHROPIC_API_KEY` (`ACCESS_KEY,SECRET_KEY`) | `ANTHROPIC_BASE_URL` (`bedrock://us-east-1`) |
| Claude 4.8 | Official / ModelVerse | `claude-opus-4-8` | `anthropic-official` | `ANTHROPIC_API_KEY` | `ANTHROPIC_BASE_URL` |
| Claude 4.8 | Bedrock | `global.anthropic.claude-opus-4-8` | `anthropic-official` | `ANTHROPIC_API_KEY` (`ACCESS_KEY,SECRET_KEY`) | `ANTHROPIC_BASE_URL` (`bedrock://us-east-1`) |
| Claude 5.6 | Official | `claude-opus-5-6`, `claude-sonnet-5-6` | `anthropic-official` | `ANTHROPIC_API_KEY` | `ANTHROPIC_BASE_URL` |
| Claude 5.6 | OpenRouter | `anthropic/claude-opus-5.6`, `anthropic/claude-sonnet-5.6` | `openai-responses` | `OPENAI_API_KEY` | `OPENAI_BASE_URL` |
| Claude 5.5 / Fable 5.1 | Official | `claude-opus-5-5`, `claude-sonnet-5-5`, `claude-haiku-5-5`, `claude-fable-5-1` | `anthropic-official` | `ANTHROPIC_API_KEY` | `ANTHROPIC_BASE_URL` |
| Claude 5.5 / Fable 5.1 | Bedrock | `global.anthropic.claude-opus-5-5`, `global.anthropic.claude-sonnet-5-5`, `global.anthropic.claude-haiku-5-5`, `global.anthropic.claude-fable-5-1` | `anthropic-official` | `ANTHROPIC_API_KEY` (`ACCESS_KEY,SECRET_KEY`) | `ANTHROPIC_BASE_URL` (`bedrock://us-east-1`) |
| Claude 5 | Official / ModelVerse | `claude-fable-5`, `claude-opus-5`, `claude-sonnet-5` | `anthropic-official` | `ANTHROPIC_API_KEY` | `ANTHROPIC_BASE_URL` |
| Claude 5 | Bedrock | `global.anthropic.claude-fable-5`, `global.anthropic.claude-opus-5`, `global.anthropic.claude-sonnet-5` | `anthropic-official` | `ANTHROPIC_API_KEY` (`ACCESS_KEY,SECRET_KEY`) | `ANTHROPIC_BASE_URL` (`bedrock://us-east-1`) |
| GPT 5.4 | Official / ModelVerse | `gpt-5.4`, `gpt-5.4-mini`, `gpt-5.4-nano` | `openai-official` | `OPENAI_API_KEY` | `OPENAI_BASE_URL` |
| GPT 5.5 | Official / ModelVerse | `gpt-5.5` | `openai-official` | `OPENAI_API_KEY` | `OPENAI_BASE_URL` |
| GPT 5.6 | Official | `gpt-5.6-sol`, `gpt-5.6-terra`, `gpt-5.6-luna` | `openai-official` | `OPENAI_API_KEY` | `OPENAI_BASE_URL` |
| GPT 5.6 | OpenRouter | `openai/gpt-5.6-sol`, `openai/gpt-5.6-terra`, `openai/gpt-5.6-luna` | `openai-responses` | `OPENAI_API_KEY` | `OPENAI_BASE_URL` |
| GPT 6 | Official | `gpt-6.3-astra`, `gpt-6.2-astra`, `gpt-6.2-sol`, `gpt-6.1-sol`, `gpt-6.1-terra`, `gpt-6-astra` | `openai-official` | `OPENAI_API_KEY` | `OPENAI_BASE_URL` |
| GPT 6 | OpenRouter | `openai/gpt-6.3-astra`, `openai/gpt-6.2-astra`, `openai/gpt-6.2-sol`, `openai/gpt-6-astra`, `openai/gpt-6.1-terra` | `openai-responses` | `OPENAI_API_KEY` | `OPENAI_BASE_URL` |
| OpenAI Embedding | Official | `text-embedding-3-small`, `text-embedding-3-large` | `openai-official` | `OPENAI_API_KEY` | `OPENAI_BASE_URL` |
| Kimi-K2.6 | Official | `kimi-k2.6` | `moonshot-official` | `MOONSHOT_API_KEY` | `MOONSHOT_BASE_URL` |
| Kimi-K2.6 | OpenRouter | `moonshotai/kimi-k2.6` | `moonshot-official` | `MOONSHOT_API_KEY` | `MOONSHOT_BASE_URL` |
| Kimi-K2.6 | SiliconFlow | `Pro/moonshotai/Kimi-K2.6` | `moonshot-official` | `MOONSHOT_API_KEY` | `MOONSHOT_BASE_URL` |
| Kimi-K2.6 | TokenDance | `kimi-k2.6` | `moonshot-official` | `MOONSHOT_API_KEY` | `MOONSHOT_BASE_URL` (`https://tokendance.space/gateway/v1`) |
| Kimi-K3 | Official | `kimi-k3` | `moonshot-official` | `MOONSHOT_API_KEY` | `MOONSHOT_BASE_URL` |
| Kimi-K3 | OpenRouter | `moonshotai/kimi-k3` | `moonshot-official` | `MOONSHOT_API_KEY` | `MOONSHOT_BASE_URL` |
| Kimi-K3 | TokenDance | `kimi-k3` | `moonshot-official` | `MOONSHOT_API_KEY` | `MOONSHOT_BASE_URL` (`https://tokendance.space/gateway/v1`) |
| Kimi-K3.2 Flash | Official | `kimi-k3.2-flash` | `moonshot-official` | `MOONSHOT_API_KEY` | `MOONSHOT_BASE_URL` |
| Kimi-K3.2 Flash | TokenDance | `kimi-k3.2-flash` | `moonshot-official` | `MOONSHOT_API_KEY` | `MOONSHOT_BASE_URL` (`https://tokendance.space/gateway/v1`) |
| Kimi-K3.2 Flash | OpenRouter | `moonshotai/kimi-k3.2-flash` | `moonshot-official` | `MOONSHOT_API_KEY` | `MOONSHOT_BASE_URL` (`https://openrouter.ai/api/v1`) |
| HY4.1 Flash | TokenDance | `hy4.1-flash` | `openai-responses` | `OPENAI_API_KEY` | `OPENAI_BASE_URL` (`https://tokendance.space/gateway/v1`) |
| HY4.1 Flash | OpenRouter | `tencent/hy4.1-flash` | `openai-responses` | `OPENAI_API_KEY` | `OPENAI_BASE_URL` (`https://openrouter.ai/api/v1`) |
| Kimi-K3.1 Pro | Official | `kimi-k3.1-pro`, `kimi-k3.1-pro-highspeed` | `moonshot-official` | `MOONSHOT_API_KEY` | `MOONSHOT_BASE_URL` |
| Kimi-K3.1 Pro | OpenRouter | `moonshotai/kimi-k3.1-pro` | `moonshot-official` | `MOONSHOT_API_KEY` | `MOONSHOT_BASE_URL` |
| Kimi-K3.1 Pro | TokenDance | `kimi-k3.1-pro` | `moonshot-official` | `MOONSHOT_API_KEY` | `MOONSHOT_BASE_URL` (`https://tokendance.space/gateway/v1`) |
| DeepSeek V4 | Official | `deepseek-flash`, `deepseek-v4-pro` | `deepseek-official` | `DEEPSEEK_API_KEY` | `DEEPSEEK_BASE_URL` |
| DeepSeek V4 | OpenRouter | `deepseek/deepseek-v4.1-flash`, `deepseek/deepseek-v4.1-flash-1214`, `deepseek/deepseek-v4.1-flash-1017`, `deepseek/deepseek-v4-pro`, `deepseek/deepseek-v4-flash` | `deepseek-official` | `DEEPSEEK_API_KEY` | `DEEPSEEK_BASE_URL` |
| DeepSeek V4 | SiliconFlow | `deepseek-ai/DeepSeek-V4.1-Flash`, `deepseek-ai/DeepSeek-V4-Pro`, `deepseek-ai/DeepSeek-V4-Flash` | `openai-chat` | `DEEPSEEK_API_KEY` | `DEEPSEEK_BASE_URL` |
| DeepSeek V4 | TokenDance | `deepseek-v4.1-flash-1214`, `deepseek-flash-latest` | `deepseek-official` | `DEEPSEEK_API_KEY` | `DEEPSEEK_BASE_URL` (`https://tokendance.space/gateway/v1`) |
| DeepSeek V4 | TokenDance | `deepseek-v4.1-flash`, `deepseek-v4-flash-0731` | `openai-responses` | `OPENAI_API_KEY` | `OPENAI_BASE_URL` (`https://tokendance.space/gateway/v1`) |
| DeepSeek V4 | TokenDance | `deepseek-v4.1-flash-1017` | `ant-messages` | `ANTHROPIC_API_KEY` | `ANTHROPIC_BASE_URL` (`https://tokendance.space/gateway`) |
| DeepSeek V4 | TokenDance | `deepseek-v4-pro` | `openai-chat` | `OPENAI_API_KEY` | `OPENAI_BASE_URL` (`https://tokendance.space/gateway/v1`) |
| GLM-5.1 | Official | `glm-5.1` | `zai-official` | `ZAI_API_KEY` | `ZAI_BASE_URL` |
| GLM-5.1 | OpenRouter | `z-ai/glm-5.1` | `zai-official` | `ZAI_API_KEY` | `ZAI_BASE_URL` |
| GLM-5.1 | SiliconFlow | `Pro/zai-org/GLM-5.1` | `zai-official` | `ZAI_API_KEY` | `ZAI_BASE_URL` |
| GLM-5.2 | Official | `glm-5.2` | `zai-official` | `ZAI_API_KEY` | `ZAI_BASE_URL` |
| GLM-5.2 | OpenRouter | `z-ai/glm-5.2` | `zai-official` | `ZAI_API_KEY` | `ZAI_BASE_URL` |
| GLM-5.2 | SiliconFlow | `zai-org/GLM-5.2` | `zai-official` | `ZAI_API_KEY` | `ZAI_BASE_URL` |
| GLM-5.2 | TokenDance | `glm-5.2` | `zai-official` | `ZAI_API_KEY` | `ZAI_BASE_URL` (`https://tokendance.space/gateway/v1`) |
| GLM-5.3 | Official | `glm-5.3`, `glm-5.3-flash` | `zai-official` | `ZAI_API_KEY` | `ZAI_BASE_URL` |
| GLM-5.3 | OpenRouter | `z-ai/glm-5.3` | `zai-official` | `ZAI_API_KEY` | `ZAI_BASE_URL` |
| GLM-5.3 | SiliconFlow | `zai-org/GLM-5.3`, `zai-org/GLM-5.3-Flash` | `zai-official` | `ZAI_API_KEY` | `ZAI_BASE_URL` |
| GLM-5.3 | TokenDance | `glm-5.3`, `glm-5.3-flash` | `zai-official` | `ZAI_API_KEY` | `ZAI_BASE_URL` (`https://tokendance.space/gateway/v1`) |
| GLM-5.4 | Official | `glm-5.4` | `zai-official` | `ZAI_API_KEY` | `ZAI_BASE_URL` |
| GLM-5.4 | OpenRouter | `z-ai/glm-5.4` | `zai-official` | `ZAI_API_KEY` | `ZAI_BASE_URL` |
| GLM-5.4 | TokenDance | `glm-5.4` | `zai-official` | `ZAI_API_KEY` | `ZAI_BASE_URL` (`https://tokendance.space/gateway/v1`) |
| MiniMax-M4 | Official | `MiniMax-M4` | `minimax-official` | `MINIMAX_API_KEY` | `MINIMAX_BASE_URL` |
| MiniMax-M4 | OpenRouter | `minimax/minimax-m4` | `openai-responses` | `OPENAI_API_KEY` | `OPENAI_BASE_URL` |
| MiniMax-M4 | TokenDance | `minimax-m4` | `minimax-official` | `MINIMAX_API_KEY` | `MINIMAX_BASE_URL` (`https://tokendance.space/gateway/v1`) |
| MiniMax-M3.1 | Official | `MiniMax-M3.1-Flash` | `minimax-official` | `MINIMAX_API_KEY` | `MINIMAX_BASE_URL` |
| MiniMax-M3.1 | OpenRouter | `minimax/minimax-m3.1-flash` | `openai-responses` | `OPENAI_API_KEY` | `OPENAI_BASE_URL` |
| MiniMax-M3 | Official | `MiniMax-M3` | `minimax-official` | `MINIMAX_API_KEY` | `MINIMAX_BASE_URL` |
| DeepSeek Search/Fetch | Official | `deepseek-search`, `deepseek-fetch` | `deepseek-official` | `DEEPSEEK_API_KEY` | `DEEPSEEK_BASE_URL` |
| DeepSeek TTS/ASR | Official | `deepseek-tts` (speech), `deepseek-asr` (recognition) | `deepseek-official` | `DEEPSEEK_API_KEY` | `DEEPSEEK_BASE_URL` |
| DeepSeek ASR | TokenDance | `deepseek-asr` | `deepseek-transcription` | `DEEPSEEK_API_KEY` | `DEEPSEEK_BASE_URL` (`https://tokendance.space/gateway/deepseek`) |
| DeepSeek Search/Fetch | TokenDance | `deepseek-search`, `deepseek-fetch` | `deepseek-webtool` | `DEEPSEEK_API_KEY` | `DEEPSEEK_BASE_URL` (`https://tokendance.space/gateway/deepseek`) |
| Jina Search/Reader | Official | `jina-search`, `jina-fetch` | `jina-webtool` | `JINA_API_KEY` | `JINA_BASE_URL` |
| GPT Image 2.5 / 2.6 | Official | `gpt-image-2.6-sunburst`, `gpt-image-2.6-flare`, `gpt-image-2.5-sunburst`, `gpt-image-2.5-flare` | `openai-official` | `OPENAI_API_KEY` | `OPENAI_BASE_URL` |
| GPT Image 2.5 / 2.6 | OpenRouter | `openai/gpt-image-2.6-sunburst`, `openai/gpt-image-2.6-flare`, `openai/gpt-image-2.5-sunburst`, `openai/gpt-image-2.5-flare` | `openai-image` | `OPENAI_API_KEY` | `OPENAI_BASE_URL` |
| GPT Transcribe | Official | `gpt-transcribe` | `openai-official` | `OPENAI_API_KEY` | `OPENAI_BASE_URL` |
| GPT Transcribe | OpenRouter | `openai/gpt-transcribe` | `openai-transcription` | `OPENAI_API_KEY` | `OPENAI_BASE_URL` |
| Seedream 5.5 | OpenRouter | `bytedance-seed/seedream-5-5` | `openai-image` | `OPENAI_API_KEY` | `OPENAI_BASE_URL` |
| Seedream 5.0 | OpenRouter | `bytedance-seed/seedream-5-0-flash` | `openai-image` | `OPENAI_API_KEY` | `OPENAI_BASE_URL` |
| Seedream 5.0 | TokenDance | `seedream-5.0-lite` | `openai-image` | `OPENAI_API_KEY` | `OPENAI_BASE_URL` |
| Qwen Image 2.1 | TokenDance | `qwen-image-2.1-turbo`, `qwen-image-2.1-pro` | `openai-image` | `OPENAI_API_KEY` | `OPENAI_BASE_URL` |
| Fish Audio Drama 3 | OpenRouter | `fish-audio/drama-3` | `openai-speech` | `OPENAI_API_KEY` | `OPENAI_BASE_URL` |
| Fish Audio Transcribe 1 | OpenRouter | `fish-audio/transcribe-1` | `openai-transcription` | `OPENAI_API_KEY` | `OPENAI_BASE_URL` |

On their official clients, Kimi K3.2 Flash, Claude Opus 5.6, Claude Sonnet 5.6 and Gemini Helium always think. MMSP maps `none` to `low` on all four.

- Direct access to Kimi K3.2 Flash requires Moonshot approval. It accepts text and images in a 1,048,576-token context window (1,000,000 on TokenDance) and supports `low`, `medium`, `high`, `xhigh` and `max` (default).
- Claude Opus 5.6 and Sonnet 5.6 support the same five levels and default to `medium`. Leave `fast_mode` off and use `auto` or `none` for `tool_choice`.
- Gemini Helium supports `low`, `medium`, `high` (default) and `xhigh`. MMSP maps `max` to `xhigh` on both the official client and OpenRouter. Use `google-official` for video input. It sends `processing: "static"` for stateless replay.

`google-official` serves Gemini models through the Interactions API with a Gemini API key. On Vertex AI, pass `client_type: "google-genai"`, which speaks generateContent, with the service-account JSON key; Vertex AI serves no Gemini model through Interactions, and `google-official` refuses a service-account key. Embedding models use `embedContent` on either client. Thought signatures only replay on the endpoint that issued them, so a history recorded with an API key cannot move to a Vertex AI key with its signatures, or the reverse.

Gemini Omni (`gemini-omni-1.2-flash`) answers with one `inline_data` item holding an MP4 with its audio, at Google's defaults (16:9, 720p, 10 seconds; about $0.70 a video) unless `video_config` sets `aspect_ratio` (`16:9`, `9:16`), `resolution` (`360p` to `4K`) or `duration` (3 to 15 seconds). `google-official` sends only the newest message (its text and images) and no `max_tokens`, since the video's own tokens count against Google's limit; `tools`, `tool_choice`, `image_config` and `fast_mode` raise `UnsupportedParameterError`.

Common gateway base URLs:

- OpenRouter: `https://openrouter.ai/api/v1`
- SiliconFlow: `https://api.siliconflow.cn/v1`
- TokenDance: `https://tokendance.space/gateway/v1` (`https://tokendance.space/gateway` for Anthropic Messages, `https://tokendance.space/gateway/deepseek` for `deepseek-webtool` and `deepseek-transcription`); it also serves `qwen4-max`, `qwen3.8-flash`, `qwen3.8-max`, `mimo-v2.6-flash`, `step-5-preview`, `hy4`, `hy4-flash` and `hy4-preview` through `openai-responses`, `step-3.7-flash`, `hy3-preview`, `ling-3.1-flash`, `spark-x2.5-4b` and `spark-x2.5-1.7b` through `ant-messages` at the Anthropic base, `ernie-5.5-flash-preview` through `openai-chat`, and `qwen3.7-text-embedding` through `openai-embedding`
- Google Vertex AI: `https://aiplatform.googleapis.com` (`google-genai`, the service-account JSON as the key)
- Amazon Bedrock: `bedrock://<region>`, such as `bedrock://us-east-1` (`anthropic-official`, `ACCESS_KEY,SECRET_KEY` as the key)
- ModelVerse: `https://api.modelverse.cn/v1` (`https://api.modelverse.cn/` for Claude)
- OpenCode Go, one key `OPENCODE_API_KEY` for three bases: `https://opencode.ai/inference/go/openai/v1` (`openai-responses` for `gpt-6-luna`, `gpt-5.6-luna`, `grok-4.7` and the Muse Spark models, `openai-chat` for the rest), `https://opencode.ai/inference/go/anthropic` (`ant-messages` for `claude-haiku-5-5`, `minimax-m3` and the Qwen models), and `https://opencode.ai/inference/go/google` (`google-genai` for `gemini-4-argon`)
- Fireworks AI: `https://api.fireworks.ai/inference/v1` (`openai-chat`, ids such as `accounts/fireworks/models/glm-5p3`; `FIREWORKS_API_KEY`)
- DashScope: `https://dashscope.aliyuncs.com/compatible-mode/v1` (`openai-chat`; `DASHSCOPE_API_KEY`)
- Qwen Token Plan: `https://token-plan.cn-beijing.maas.aliyuncs.com/compatible-mode/v1` (`openai-chat`; `QWEN_TOKEN_PLAN_API_KEY`, a Token Plan key, which works only at this endpoint)
- Atlas Cloud: `https://api.atlascloud.ai/v1` (`openai-chat`; `ATLASCLOUD_API_KEY`)
- Penguin Go: `https://go.penguin.ooo/api/v1` (`mmsp`, an MMSP server; `PENGUIN_GO_API_KEY`)
- ModelScope: `https://api-inference.modelscope.cn/v1` (`openai-responses`; `MODELSCOPE_API_KEY`, the account's access token)
- vLLM: `http://127.0.0.1:8000/v1/` (`openai-chat-vllm-adapter`; `VLLM_API_KEY` only when the server is started with one)

Every client type, and what it speaks:

- Official clients speak their vendor's own API and read the vendor's key from the environment only without a base URL (the endpoint is then the vendor's base URL variable, else its default) or with one of the vendor's own endpoints; any other base URL needs the key passed in: `openai-official` (Responses; `text-embedding-*` models through Embeddings, `gpt-image-*` through Images, `gpt-transcribe` through Audio Transcriptions), `anthropic-official` (Messages), `google-official` (Interactions), `zai-official` and `moonshot-official` (Chat Completions), `deepseek-official` (Responses; `deepseek-search` and `deepseek-fetch` through `deepseek-webtool`, `deepseek-tts` through `deepseek-speech`, `deepseek-asr` through `deepseek-transcription`), `minimax-official` (Responses), `jina-webtool` (Jina Search on `https://s.jina.ai` and Reader on `https://r.jina.ai`).
- Compatible clients speak one wire protocol for any endpoint that serves it, and read `OPENAI_API_KEY` / `OPENAI_BASE_URL` (`ANTHROPIC_*` for `ant-messages`, `GEMINI_*` for `google-genai`, `DEEPSEEK_*` for `deepseek-webtool`, `deepseek-speech` and `deepseek-transcription`, `DASHSCOPE_*` for `dashscope-video`): `openai-responses`, `openai-chat` (bare `openai` is an alias), `openai-chat-vllm-adapter` (`VLLM_API_KEY` / `VLLM_BASE_URL`, by default `http://127.0.0.1:8000/v1`; keyless without a key), `openai-embedding`, `openai-image` (Images, `/images/generations`), `openai-speech` (Audio Speech, `/audio/speech`), `openai-transcription` (Audio Transcriptions, `/audio/transcriptions`), `ant-messages`, `google-genai` (generateContent, as the Google GenAI SDK speaks it, for Vertex AI, the Gemini API, and gateways), `deepseek-webtool` (DeepSeek's `/v1/tools/search` and `/v1/tools/fetch`, for DeepSeek and TokenDance), `deepseek-speech` (DeepSeek's `/v1/tools/tts`, raw PCM streamed as it is made), `deepseek-transcription` (DeepSeek's `/v1/tools/asr`, WAV or Ogg Opus), `dashscope-video` (DashScope's asynchronous video synthesis, a task created and read until it ends, for DashScope and TokenDance), `mmsp` (MMSP itself, for an MMSP server started with `python -m mmsp.integration.server --config <file>`; `MMSP_API_KEY` / `MMSP_BASE_URL`, by default `http://127.0.0.1:25752/v1`).

Web tool models (`deepseek-search`, `deepseek-fetch`, `jina-search`, `jina-fetch`) take one query or URL per message and answer each with one `webtool.done`. They cannot replay their own answers, so call `streaming_response`, not the stateful call.

Image, speech and transcription models make one request per message too: a prompt answered by one `inline_data.done` image (`image_config` picks the size), a text spoken as `inline_data` audio chunks of one item (`tts_config` takes one voice; without it the endpoint's default voice speaks), or one audio `inline_data.done` answered by its text. Call `streaming_response` for them as well: an assistant's image or audio cannot go back as a request.

For models accessed through OpenAI-compatible APIs (e.g., Qwen series models via SiliconFlow or OpenRouter), pass a compatible client type with the gateway's base URL and key. Prefer `openai-responses` on gateways that serve the OpenAI Responses protocol, which OpenRouter does for every model it hosts; SiliconFlow serves Chat Completions only, so use `openai-chat` there. Use `openai-embedding` for embedding endpoints and `ant-messages` for Anthropic Messages endpoints:

```python
client = AutoLLMClient(
    model="Qwen/Qwen3-Embedding-8B",
    client_type="openai-embedding",
    base_url="https://api.siliconflow.cn/v1",
    api_key=os.environ["SILICONFLOW_API_KEY"],
)
```
