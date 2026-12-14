# Gemini Interactions API Documentation

This directory snapshots Google's official documentation for the Gemini **Interactions API**
(`POST /v1beta/interactions`, SDK `client.interactions.create`), the successor to
`generateContent` for Gemini text, thinking, tool calling, image understanding, image generation
(`gemini-nano-banana-3`, `gemini-nano-banana-2.1`, `gemini-3.1-flash-image`) and speech generation (`gemini-3.1-flash-tts-preview`). Pages were
fetched as raw markdown from https://ai.google.dev/ (`<page>.md.txt`) on 2026-09-16 (with updates on
2026-11-19 for `gemini-nano-banana-2.1` and on 2026-12-09 for `gemini-nano-banana-3` and
`image-generation.md`); Java/Go
samples and prompt-writing guides were removed, everything else is verbatim.

The snapshot describes the `steps` schema introduced by the May 2026 breaking change (the legacy
`outputs` schema was removed on 2026-06-08). Live captures that back the notes below are under
`api_captures/gemini_interactions/` (git-ignored).

## Documentation

- [api-reference.md](./docs/api-reference.md) - The v1beta API reference: request body
  (`input`, `system_instruction`, `tools`, `response_format`, `generation_config`, `store`,
  `service_tier`, ...), the `Interaction` resource, `Usage`, `Content` / `Step` / `Tool` data
  models, and the `InteractionSseEvent` / `StepDelta` stream types
- [interactions-overview.md](./docs/interactions-overview.md) - How the API works, stateful
  (`previous_interaction_id`) vs stateless (`store: false`) use, data retention, supported models,
  SDK versions, limitations (no Batch API, no explicit caching, no custom safety settings)
- [api-versions.md](./docs/api-versions.md) - `v1` vs `v1beta`; speech config and service tier
  are `v1beta`-only; SDKs default to `v1beta`
- [breaking-changes-may-2026.md](./docs/breaking-changes-may-2026.md) - `outputs` to `steps`,
  `response_format` replacing `response_mime_type` / `response_modalities` / `image_config`, the
  `Api-Revision` header, new stream event names, stateless history handling
- [migrate-to-interactions.md](./docs/migrate-to-interactions.md) - `generateContent` to
  Interactions side-by-side for multi-turn, multimodal input, structured output, tools and
  function calling
- [streaming.md](./docs/streaming.md) - SSE event flow (`interaction.created`,
  `interaction.status_update`, `step.start` / `step.delta` / `step.stop`,
  `interaction.completed`, `error`), delta types, streaming with function calling, thinking and
  image generation
- [thinking.md](./docs/thinking.md) - `thought` steps (`signature` + `summary`),
  `thinking_summaries`, per-model `thinking_level` support, `max_output_tokens` and `incomplete`,
  thought signatures in stateful and stateless mode
- [function-calling.md](./docs/function-calling.md) - Function declarations, stateless function
  calling, parallel calls, `tool_choice` modes, multimodal `function_result`, streaming tool calls
- [image-understanding.md](./docs/image-understanding.md) - Image input by `uri` or inline
  base64 `data`
- [file-input-methods.md](./docs/file-input-methods.md) - Inline data, File API and external
  URL inputs, with size limits
- [image-generation.md](./docs/image-generation.md) - Nano Banana models, `response_format`
  image entries (`aspect_ratio`, `image_size`), thinking with interim images, interleaved output
- [gemini-nano-banana-3.md](./docs/gemini-nano-banana-3.md) - Model card for Nano Banana 3
  (`gemini-nano-banana-3`): alpha transparency, layer decomposition, segmentation, `1K` to `8K`
  output, token limits (131,072 input / 65,536 output), thinking levels (`minimal`, `medium`,
  `high`), pricing ($1.50 input / $7.50 text & thoughts / $30.00 image output per 1M tokens); the
  card lists function calling and priority inference as unsupported, yet the API accepted both
  live (2026-12-09): a function declaration got a `function_call` step and `service_tier:
  "priority"` came back as `priority`
- [gemini-nano-banana-2.1.md](./docs/gemini-nano-banana-2.1.md) - Model card for Nano Banana 2.1
  (`gemini-nano-banana-2.1`): capabilities, token limits (131,072 input / 32,768 output), thinking
  levels (`minimal`, `medium`, `high`), pricing ($1.50 input / $7.50 text & thoughts / $30.00 image
  output per 1M tokens)
- [speech-generation.md](./docs/speech-generation.md) - Single- and multi-speaker TTS with
  `generation_config.speech_config` and per-turn `speech_metadata`, streaming audio, audio output
  formats, voices, limitations (snapshot 2026-11-02)
- [text-generation.md](./docs/text-generation.md) - Basic requests, `system_instruction`,
  multi-turn input
- [priority-inference.md](./docs/priority-inference.md) - `service_tier: "priority"`
- [tokens.md](./docs/tokens.md) - The `usage` fields of an interaction
- [embeddings.md](./docs/embeddings.md) - `models.embedContent`; embedding models are not served
  by the Interactions API
- [vertex-interactions-api.md](./docs/vertex-interactions-api.md) - The Interactions API
  reference on Gemini Enterprise Agent Platform (Vertex AI):
  `POST https://aiplatform.googleapis.com/v1beta1/projects/{project}/locations/global/interactions`

## Protocol notes verified against the live API (2026-09-16, `gemini-3.8-flash`)

- Stream order per step: `step.start` (type only; a `function_call` start already carries `id`,
  `name` and `arguments: {}`), then `step.delta`s, then `step.stop`. Deltas carry only the step
  `index`. A `thought` step streams zero or more `thought_summary` deltas and then one
  `thought_signature` delta as its last delta; `function_call` arguments arrive as
  `arguments_delta` with the field `arguments`; text as `text`; images as `image`
  (`mime_type`, base64 `data`); audio as `audio` (`sample_rate`, `channels`, and `mime_type`
  `audio/l16` until 2026-11-02). The stream ends with `interaction.completed` (status + `usage`,
  no `steps`) and `event: done` / `data: [DONE]`.
- Since 2026-11-02 (verified live with `gemini-3.8-flash-tts`, `gemini-3.8-flash-lite-tts` and
  `gemini-3.1-flash-tts-preview`, one and two speakers) a streamed `audio` delta carries
  `sample_rate: 24000` and `channels: 1` but no `mime_type`, in both SDKs; its bytes are the
  documented streaming default, headerless 16-bit PCM (`audio/l16`). Setting
  `response_format.mime_type: "audio/l16"` does not bring the field back on 3.8 and is rejected by
  3.1 (400 "Audio MIME type AUDIO_L16 is not supported"). Unary responses name the type:
  `audio/wav` (with a RIFF header) on 3.8, `audio/l16; rate=24000; channels=1` on 3.1.
  generateContent still streams `inlineData.mimeType` `audio/l16; rate=24000; channels=1`.
- Every text-model turn observed starts with a `thought` step, including
  `thinking_summaries: "none"` and omitted `generation_config`; summaries are off unless
  `thinking_summaries: "auto"`. `gemini-3.1-flash-image` sometimes streams a `model_output` text
  step before its first `thought` step (2 of 6 runs with a text-and-image `response_format`).
  Signatures appear only on `thought` steps, never on `model_output` or `function_call`.
- Parallel calls are separate consecutive `function_call` steps, each fully started, streamed and
  stopped before the next.
- With `store: false` the interaction `id` is `""` in stream events and absent from non-streaming
  responses.
- Stateless replay (probe results): the in-progress turn must start with its `thought` step
  carrying the `signature`; `function_result` requires `name`; `thought.summary`,
  `function_call.id` and `function_result.call_id` are optional, but parallel calls sharing one
  `id` are rejected; unknown step fields are rejected; a text content block with empty `text` is
  rejected ("Missing text in content of type text").
- Image-model turns must start with a thought block, and every non-thought image block must be
  preceded by one; the signatures run to hundreds of KB to over 1 MB of base64. A turn streamed
  with its text first is rejected when replayed as streamed; it is accepted with a leading
  `thought` step carrying the documented placeholder signature `skip_thought_signature_validator`
  (or a copy of the turn's own signature).
- `usage.total_tokens = total_input_tokens + total_output_tokens + total_thought_tokens`;
  `total_input_tokens` includes `total_cached_tokens`.
- Usage of media answers (verified 2026-11-28; Omni 2026-11-06): `output_tokens_by_modality`
  lists the image, audio or video tokens and never the text. `gemini-3.8-flash-tts` reports its
  audio there and in `total_output_tokens`, 25 a second (68 for 2.72 s of 24 kHz PCM), and
  `gemini-omni-1.2-flash` its video (5,793 for a 3 s 360p clip). `gemini-nano-banana-2.1` reports
  1,120 image tokens for a 1K image, and its `total_output_tokens` holds them plus 126 to 249 other
  output tokens (the text, if any), except with `thinking_summaries: "auto"`, where
  `total_output_tokens` (193, 220, 221) and `total_tokens` leave the image out. A reference image
  in `user_input` counts as 1,120 `image` input tokens and is edited as asked.
- `gemini-embedding-2` is rejected by the Interactions endpoint (404 model not found). On
  `embedContent` and `batchEmbedContents`, which the SDKs call, the API-key endpoint answers
  `usageMetadata.promptTokenCount` (9 for one text, 17 for two) and no `metadata` (verified
  2026-11-28); `google-genai` and `@google/genai` hand it on as `usage_metadata` /
  `usageMetadata` from 3.1.0 and drop it before.

## Protocol notes verified against the live API (2026-12-09, `gemini-nano-banana-3`)

Where Nano Banana 3 differs from its model card ([gemini-nano-banana-3.md](./docs/gemini-nano-banana-3.md)):

- The card lists priority inference as unsupported, but `service_tier: "priority"` is accepted and the interaction answers `service_tier: "priority"`.
- The card lists function calling as unsupported, but a request with a function declaration returns a `function_call` step and status `requires_action`.
- Thinking levels: `minimal`, `medium` and `high` are accepted; `low` and `xhigh` answer 400 ("Thinking level THINKING_LEVEL_LOW is not supported for this model."), as on Nano Banana 2.1.

MMSP changes nothing for either difference: it already sends `service_tier: "priority"` for `fast_mode` on this client, and its image cases send no tools.

## Vertex AI (verified 2026-09-17)

- The Interactions endpoint is
  `POST https://aiplatform.googleapis.com/v1beta1/projects/{project}/locations/{location}/interactions`,
  on `v1beta1` only (`v1` and `v1alpha` answer 404).
- It answers `400 Unsupported model interaction: <model>` for `gemini-3.8-flash`,
  `gemini-3.7-flash`, `gemini-3.6-flash`, `gemini-3.5-flash`, `gemini-3.5-flash-lite`,
  `gemini-3.1-flash-lite`, `gemini-3.1-pro-preview`, `gemini-3-pro-preview`, the image models
  (`gemini-3.1-flash-image`, `gemini-3-pro-image`, their `-preview` ids,
  `gemini-3.1-flash-lite-image`), the TTS models (`gemini-3.1-flash-tts-preview`,
  `gemini-2.5-flash-tts`, `gemini-2.5-pro-tts`), `gemini-2.5-pro`, `gemini-2.5-flash`,
  `gemini-2.5-flash-lite` and `gemini-embedding-2`. `gemini-3.8-flash` answers the same in every
  location tried (`global`, `us`, `eu`, `us-central1`, `europe-west4`), with every model spelling
  (`google/…`, `models/…`, `publishers/google/models/…`, the full resource name), with the
  client's body, a minimal string input and the Vertex documentation's body, streamed or not,
  whatever `store` is.
- Of the Gemini models only two are served: `gemini-3-flash-preview`, with `store` true or
  omitted (`store: false` → 400 "gemini-3-flash-preview on this path must set store to true."),
  in `global` (`us-central1` → 400 naming `global`, `us` and `eu` as the supported locations;
  `us` and `eu` → 404 for the model); and `gemini-omni-1.1-flash-preview`, non-streaming only
  (streaming → 400 "Omni does not support streaming.").
- `streamGenerateContent` serves `gemini-3.8-flash` (thinking, a tool call and its replayed
  turn), `gemini-3.1-flash-image` and `gemini-3.1-flash-tts-preview`. Every chunk carries a
  `usageMetadata` holding only `trafficType`; the token counts arrive with the finish reason.
- Its `candidatesTokensDetails` list every output modality and `candidatesTokenCount` sums them
  (verified 2026-11-28): `gemini-3.1-flash-image` reported `TEXT` 34 and `IMAGE` 1,120 (1K) beside
  `thoughtsTokenCount` 633, and `IMAGE` 747 for a 512 image edited from a reference image (1,120
  `IMAGE` prompt tokens); `gemini-3.8-flash-tts` reported `AUDIO` 76 for 3.04 s of 24 kHz PCM and
  no `thoughtsTokenCount`.
- `embedContent` takes one content per request: two `contents` → 400
  `Unknown name "contents"`, and both SDKs refuse a second content before sending. The response
  carries no `metadata`; its `usageMetadata.promptTokenCount` reaches the SDKs as
  `embeddings[0].statistics.tokenCount`.
- `models.list` (`GET v1beta1/publishers/google/models`) returns 27 ids, `gemini-1.5-pro-002`,
  the transcribe models and `spicy-mayo` among them, and leaves out
  `gemini-3.1-flash-tts-preview`, which `streamGenerateContent` serves.
- generateContent on Vertex AI rejects a content that mixes `functionResponse` parts with other
  parts ("Requests ending with a model turn are not supported"; found with the earlier
  generateContent client), so function responses go in a content of their own.
- Thought signatures are bound to the endpoint that issued them: a signature from the API-key
  Interactions endpoint replayed on Vertex AI generateContent → 400 "Invalid thought signature."
  (the same request on the API-key generateContent endpoint → 200), and a Vertex AI generateContent
  signature replayed through the API-key Interactions endpoint → 400 "Corrupted thought signature."
- On Vertex AI generateContent the first `functionCall` of the turn must carry the signature (a
  signature on the preceding thought part → 400 "missing a thought_signature");
  `skip_thought_signature_validator` on that call → 200.
- On the API-key Interactions endpoint, a turn that opens with an unsigned `thought` step followed
  by a signed one → 400 "Request contains an invalid argument."; giving the first thought step the
  same signature → 200, dropping it → 400 "Model turns with thought summaries must start with a
  thought block".
