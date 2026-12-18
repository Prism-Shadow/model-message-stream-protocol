# APIs

`AutoLLMClient` exposes five basic APIs. Prefer the stateful stream for agent loops. See [Basic Usage](../SKILL.md#basic-usage) for a full tool-use example.

## Initialization

Initialize `AutoLLMClient` in one of three common ways:

```typescript
// The official OpenAI client, named by the model id's family
const clientByModel = new AutoLLMClient({ model: "gpt-5.5" });

// The same, spelled out, with the key and the endpoint given in code
const clientWithEndpoint = new AutoLLMClient({
  model: "gpt-5.5",
  clientType: "openai-official",
  apiKey: "your-openai-api-key",
  baseUrl: "https://api.openai.com/v1",
});

// A compatible client, for any endpoint that serves OpenAI Chat Completions
const clientWithType = new AutoLLMClient({
  model: "custom-model",
  clientType: "openai-chat",
  baseUrl: "http://127.0.0.1:8000/v1/",
  apiKey: "none",
});
```

`clientType` is one of the official clients (`openai-official`, `anthropic-official`, `google-official`, `zai-official`, `moonshot-official`, `deepseek-official`, `minimax-official`, `jina-webtool`) or one of the compatible clients (`openai-responses`, `openai-chat`, `openai-chat-vllm-adapter`, `openai-embedding`, `openai-image`, `openai-speech`, `openai-transcription`, `ant-messages`, `google-genai`, `deepseek-webtool`, `mmsp`). It may be omitted for a model id that begins with a known family (`gpt-`, `text-embedding-`, `claude-`, `gemini-`, `glm-`, `kimi-`, `deepseek-`, `minimax-`, `jina-`); any other id throws `RoutingError` and asks for one. See [Model selection](models.md).

A key goes only where it was given for. A key passed in is used, with the `baseUrl` passed in, else the client's `<P>_BASE_URL`, else its default endpoint. Without a key, a client reads its `<P>_API_KEY` only when it is given no `baseUrl` or its own default endpoint (`deepseek-official` with `https://api.deepseek.com` uses `DEEPSEEK_API_KEY`); any other `baseUrl` throws `ApiKeyRequiredError` at construction, so pass `apiKey` with it, or drop it and set `<P>_API_KEY` (plus `<P>_BASE_URL` for another endpoint). The `mmsp` and `openai-chat-vllm-adapter` clients call a `baseUrl` given without a key keyless, as an open server, and their default endpoint too when `<P>_API_KEY` is unset. `environmentCredential(clientType, baseUrl)` from `@prismshadow/mmsp/credentials`, which imports nothing and fits a browser bundle, says what a client will do.

`onUnknownEvent` is called, without `MMSP_DEBUG`, with an unthrown `UnknownEventError` for each event the client skips because it does not recognize it.

## Method signatures

```typescript
/** Stream one stateless response from a full message list: delta events, then one stop event. */
streamingResponse(options: { messages: UniMessage[]; config: UniConfig }): AsyncGenerator<UniEvent>;

/** Stream one stateful response and update client history before yielding the stop event. */
streamingResponseStateful(options: { message: UniMessage; config: UniConfig }): AsyncGenerator<UniEvent>;

/** Return a copy of stateful history. */
getHistory(): UniMessage[];

/** Replace stateful history with a copy. */
setHistory(history: UniMessage[]): void;

/** Clear stateful history. */
clearHistory(): void;
```

## Module-level helpers

```typescript
/**
 * List supported models covering official endpoints plus OpenRouter and
 * SiliconFlow. Each entry carries (model, base_url, client) - mapping onto the
 * AutoLLMClient constructor (model, baseUrl, clientType) - plus input/output
 * modalities (Text/Image/Video/Audio/Embed/Web), context_window, and
 * pricing in the requested currency (list prices, converted at 7 CNY/USD): a
 * ModelPricing of three ModalityPrices sets, prompt_tokens, response_tokens (it
 * prices thoughts_tokens too) and optional cached_tokens, each
 * {text?, image?, video?, audio?} per million tokens and {tool?} per billed
 * call. Every modality an entry inputs or outputs is priced, directly or
 * through text. An entry carries `thinking` (a ThinkingInfo) where
 * the model tells levels apart.
 */
function listSupportedModels(currency?: "USD" | "CNY"): SupportedModel[];

interface ThinkingInfo {
  /** The levels that send something different, lowest to highest; "none" only if it turns thinking off. */
  levels: ThinkingLevel[];
  /** The level to preselect: the vendor's documented one, else the higher-middle median; always in levels. */
  default: ThinkingLevel;
  /** Each unlisted level, with the listed level it runs as. */
  applies_as: Partial<Record<ThinkingLevel, ThinkingLevel>>;
}

/**
 * The thinking levels of any model id through a client type:
 * {levels: ["none", "low", "high", "max"], default: "high", applies_as: {medium: "high", xhigh: "high"}}
 * for deepseek-v4-flash; undefined where no level is listed, so nothing is sent.
 * Without a client type the model id's family picks the client.
 */
function thinkingInfo(model: string, clientType?: string | null): ThinkingInfo | undefined;

/**
 * One modality's price in one set: set[m], else the set's text price; a cache
 * hit cached[m], else cached text, else the prompt price; `tool` never falls
 * back. undefined where the row prices it nowhere.
 */
function priceOf(pricing: ModelPricing, set: PriceSet, modality: UsageModality): number | undefined;

/**
 * A turn's cost in pricing.currency: for text, image, video and audio,
 * cached*P(cached) + prompt*P(prompt) + (thoughts + response)*P(response), over
 * 1e6, plus response_tokens.tool * the per-call tool price. A null bucket or
 * missing price is 0.
 */
function computeCost(usage: UsageMetadata, pricing: ModelPricing): number;

/**
 * Convert messages saved before 0.5.0 to the `.done` item types; messages already
 * current are returned as they are. Removed in 0.6.0.
 */
function normalizeLegacyMessages(messages: UniMessage[]): UniMessage[];
```

## Errors

All MMSP errors subclass `MMSPError`, an `Error`. Unsupported `UniConfig` values (e.g.
`temperature` or `tool_choice` on models that reject them) throw
`UnsupportedParameterError`, which carries `client` and `parameter` fields.
MMSP does not raise `UnsupportedParameterError` for a `ThinkingLevel`.
Set `MMSP_DEBUG` to see omitted or remapped levels. If a custom `openai-chat` endpoint
rejects `reasoning_effort`, omit `thinking_level` to use the endpoint's default.

Errors thrown while streaming (`ToolCallArgumentParseError`, `EmptyResponseError`,
`IncompleteStreamError`, `StreamProtocolError`) are listed in [Data models](data-models.md#errors).
The others, with their fields:

- `UnsupportedContentError` (`client`, `itemType`): an item the model cannot take, such as an image on a text-only model.
- `InvalidMessageError` (`client`, `itemType`, `messageIndex`): a message that cannot be sent as it is, such as a tool result without `tool_call_id`, an unknown item, an invalid image, or a message with nothing to send.
- `RoutingError` (`model`, `clientType`): neither `clientType` nor the model id names a client.
- `ApiKeyRequiredError` (`client`, `clientType`, `apiKeyEnv`, `baseUrlEnv`, `baseUrl`): the client has no key it may use; `baseUrl` is `null` when no key was passed or set at all.
- `UnsupportedOperationError` (`client`, `operation`): a call the client cannot make at all, such as listing models on Amazon Bedrock or a web tool.
- `ConcurrentCallError` (`client`): `streamingResponseStateful` called while another stateful call on the same client is in flight.
- `ProviderStreamError` (`client`, `code`): the provider reported an error inside an open stream.
- `UnknownEventError` (`client`, `event`, `eventType`): a wire event the client does not recognize, thrown only with `MMSP_DEBUG` set.
- `UpstreamError` (`client`, `status`, `errorType`, `error`): anything the `mmsp` client's server reported; `errorType` names the server-side class and `error` carries its fields.
