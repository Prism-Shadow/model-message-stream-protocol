# Model SDK Documentation

This directory contains documentation and examples for all supported AI model SDKs.

## Available Models

To use a specific model, please refer to its dedicated README:

- **[Anthropic Messages protocol](./ant_messages/README.md)** - The Anthropic Messages-compatible protocol across Anthropic, OpenRouter, DeepSeek, Z.AI, and MiniMax (generic `ant_messages` client)
- **[Claude 5.1](./claude5_1/README.md)** - Anthropic's Claude Fable 5.1: always-on thinking, no forced tool choice, history-bound thinking blocks
- **[Claude 5.5](./claude5_5/README.md)** - Anthropic's Claude Opus 5.5, Sonnet 5.5 and Haiku 5.5: always-on thinking on Opus, `between_tools` on Sonnet, adaptive thinking and long context pricing on Haiku
- **[Claude 4.6](./claude4_6/README.md)** - Anthropic's Claude 4.6 API documentation and examples
- **[Claude 4.7](./claude4_7/README.md)** - Anthropic's Claude 4.7 API documentation and examples
- **[Claude 4.8](./claude4_8/README.md)** - Anthropic's Claude 4.8 API documentation and examples
- **[DeepSeek V4](./deepseek_v4/README.md)** - DeepSeek V4 API documentation and OpenAI-compatible usage guides, with the DeepSeek-V4.1-Flash-1214 update and its gateway records
- **[DeepSeek audio](./deepseek_audio/README.md)** - DeepSeek's text to speech and speech to text APIs (`deepseek-tts`, `deepseek-asr`; `deepseek-speech` and `deepseek-transcription` clients): streamed PCM or WAV, WAV and Ogg Opus uploads, billed by the character and by the second (`deepseek-asr` also served by TokenDance)
- **[DeepSeek web tools](./deepseek_webtool/README.md)** - DeepSeek's Search and Fetch APIs (`deepseek-search`, `deepseek-fetch`; `deepseek-webtool` client), billed per request, also served by TokenDance
- **[Gemini 3](./gemini3/README.md)** - Google's Gemini 3 API documentation and examples
- **[Gemini 3.6](./gemini3_6/README.md)** - Google's Gemini 3.6 generation (gemini-3.6-flash, gemini-3.5-flash-lite): sampling-parameter deprecation and thinking levels
- **[Gemini 3.7](./gemini3_7/README.md)** - Google's Gemini 3.7 generation (gemini-3.7-flash): same wire contract as 3.6, drops the `minimal` thinking level
- **[Gemini 3.8](./gemini3_8/README.md)** - Google's Gemini 3.8 generation (gemini-3.8-flash, gemini-3.8-flash-tts, gemini-3.8-flash-lite-tts): same wire contract, capabilities and price table as 3.7
- **[Gemini 4](./gemini4/README.md)** - Google's `gemini-4-neon`, `gemini-4-hydrogen`, `gemini-4-carbon` and `gemini-4-argon`: low/medium/high thinking, plus `xhigh` on Neon and Hydrogen, a unified 1M-token context window, implicit caching, long-decode limits, and the Gemini API's deprecation schedule, plus Hydrogen's Vertex AI model card and prices
- **[Gemini Omni Flash](./gemini_omni/README.md)** - Google's video generation and editing model (`gemini-omni-1.2-flash`, `gemini-omni-1.1-flash`) on the Interactions API: `response_format` video entries, image to video, URI delivery, per-second video pricing
- **[Gemini Interactions API](./gemini_interactions/README.md)** - Google's Interactions API (`/v1beta/interactions`, `steps` schema): thought steps and signatures, streaming step events, function calling, image and speech generation, usage, v1/v1beta and Vertex AI references
- **[GLM-5.1](./glm5_1/README.md)** - Z.AI's GLM-5.1 API documentation and examples
- **[GLM-5.2](./glm5_2/README.md)** - Z.AI's GLM-5.2 API documentation (reasoning_effort, thinking modes, tool streaming)
- **[GLM-5.3](./glm5_3/README.md)** - Z.AI's GLM-5.3 API documentation (forced thinking, reasoning_effort restricted to low/high/max)
- **[GLM-5.4](./glm5_4/README.md)** - Z.AI's GLM-5.4 API documentation (GLM-5.3's thinking contract, image and video input)
- **[GPT-5.5](./gpt5_5/README.md)** - OpenAI's GPT-5.5 API documentation and examples
- **[GPT-5.6](./gpt5_6/README.md)** - OpenAI's GPT-5.6 generation (sol/terra/luna): reasoning modes, fast mode, and Responses migration
- **[GPT-6](./gpt6/README.md)** - OpenAI's GPT-6 generation (gpt-6.3-astra, gpt-6.2-astra, gpt-6.2-sol, gpt-6-astra, gpt-6.1-sol, gpt-6.1-terra, gpt-6-luna): Responses API, Terra and Luna support `none`, cache-write billing
- **[HappyWan video generation](./happywan/README.md)** - Alibaba's HappyWan video generation models (`happywan`, `happywan-prime`) on DashScope's asynchronous `video-synthesis` protocol (create a task, poll it, download `video_url`), billed per second of input and output video by output resolution; plus TokenDance's gateway for both
- **[Jina web tools](./jina_webtool/README.md)** - Jina's Reader (r.jina.ai) and Search (s.jina.ai) APIs (`jina-fetch`, `jina-search`; `jina-webtool` client), billed in tokens
- **[Kimi K3](./kimi_k3/README.md)** - Moonshot's Kimi K3 API documentation (reasoning_effort, tool calling, vision, caching)
- **[Kimi K3.1 Pro](./kimi_k3_1/README.md)** - Moonshot's Kimi K3.1 Pro (`kimi-k3.1-pro`, `kimi-k3.1-pro-highspeed`): K3's request contract, new prices, `prompt_cache_options` TTLs and cache-write usage
- **[MiniMax M-series](./minimax_m3/README.md)** - Responses API-compatible documentation for MiniMax M4 and M3.1-Flash (always-on thinking, `effort` low to max, no priority tier) and M3, plus Subscription Key integration
- **[openai-chat-vllm-adapter model artifacts](./openai_chat_vllm_adapter/README.md)** - Upstream chat templates for the Qwen models served through vLLM, and the encoding module that stands in for one on DeepSeek V4; the source behind the adapter's per-model thinking switch
- **[OpenAI Images API](./openai_images/README.md)** - OpenAI's `POST /v1/images/generations` for the GPT Image 2.6 and 2.5 models (`gpt-image-2.6-sunburst`, `gpt-image-2.6-flare`, `gpt-image-2.5-sunburst`, `gpt-image-2.5-flare`) and `POST /v1/audio/transcriptions` for `gpt-transcribe`: sizes, streaming events, usage, errors; plus TokenDance's OpenAI-format gateway for `seedream-5.0-lite`
- **[OpenAI Responses protocol](./openai_responses/README.md)** - The OpenAI Responses-compatible protocol across OpenAI, OpenRouter, DeepSeek, Z.AI, and MiniMax (generic `openai_responses` client)
- **[OpenRouter media APIs](./openrouter_media/README.md)** - OpenRouter's image generation (`/api/v1/images`, also answered at `/images/generations`, and Chat Completions `modalities`), text-to-speech (`/api/v1/audio/speech`) and speech-to-text (`/api/v1/audio/transcriptions`), with `google/gemini-nano-banana-3`, `google/gemini-nano-banana-2.1`, `openai/gpt-image-2.6-sunburst`, `openai/gpt-image-2.6-flare`, `openai/gpt-image-2.5-sunburst`, `openai/gpt-image-2.5-flare`, `bytedance-seed/seedream-5-0-flash`, `google/gemini-3.8-flash-tts`, `google/gemini-3.8-flash-lite-tts`, `fish-audio/drama-3`, `openai/gpt-transcribe` and `fish-audio/transcribe-1`

Each model directory contains:
- `docs/` - Detailed documentation for the model's features and capabilities
- `examples/` - Code examples demonstrating usage, when available
- `quickstart*.md` - Quickstart usage guide
