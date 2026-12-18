# APIs

`AutoLLMClient` exposes five basic APIs. Prefer the stateful stream for agent loops. See [Basic Usage](../SKILL.md#basic-usage) for a full tool-use example.

## Initialization

Initialize `AutoLLMClient` in one of three common ways:

```python
# The official OpenAI client, named by the model id's family
client = AutoLLMClient(model="gpt-5.5")

# The same, spelled out, with the key and the endpoint given in code
client = AutoLLMClient(
    model="gpt-5.5",
    client_type="openai-official",
    api_key="your-openai-api-key",
    base_url="https://api.openai.com/v1",
)

# A compatible client, for any endpoint that serves OpenAI Chat Completions
client = AutoLLMClient(
    model="custom-model",
    client_type="openai-chat",
    base_url="http://127.0.0.1:8000/v1/",
    api_key="none",
)
```

`client_type` is one of the official clients (`openai-official`, `anthropic-official`, `google-official`, `zai-official`, `moonshot-official`, `deepseek-official`, `minimax-official`, `jina-webtool`) or one of the compatible clients (`openai-responses`, `openai-chat`, `openai-chat-vllm-adapter`, `openai-embedding`, `openai-image`, `openai-speech`, `openai-transcription`, `ant-messages`, `google-genai`, `deepseek-webtool`, `mmsp`). It may be omitted for a model id that begins with a known family (`gpt-`, `text-embedding-`, `claude-`, `gemini-`, `glm-`, `kimi-`, `deepseek-`, `minimax-`, `jina-`); any other id raises `RoutingError` and asks for one. See [Model selection](models.md).

A key goes only where it was given for. A key passed in is used, with the `base_url` passed in, else the client's `<P>_BASE_URL`, else its default endpoint. Without a key, a client reads its `<P>_API_KEY` only when it is given no `base_url` or its own default endpoint (`deepseek-official` with `https://api.deepseek.com` uses `DEEPSEEK_API_KEY`); any other `base_url` raises `ApiKeyRequiredError` at construction, so pass `api_key` with it, or drop it and set `<P>_API_KEY` (plus `<P>_BASE_URL` for another endpoint). The `mmsp` and `openai-chat-vllm-adapter` clients call a `base_url` given without a key keyless, as an open server, and their default endpoint too when `<P>_API_KEY` is unset. `mmsp.credentials.environment_credential(client_type, base_url)` says what a client will do.

`on_unknown_event` is called, without `MMSP_DEBUG`, with an unraised `UnknownEventError` for each event the client skips because it does not recognize it; Python also logs each one at `DEBUG` on the `mmsp` logger.

## Method signatures

```python
async def streaming_response(messages: list[UniMessage], config: UniConfig) -> AsyncIterator[UniEvent]:
    """Stream one stateless response from a full message list: delta events, then one stop event."""

async def streaming_response_stateful(message: UniMessage, config: UniConfig) -> AsyncIterator[UniEvent]:
    """Stream one stateful response and update client history before yielding the stop event."""

def get_history() -> list[UniMessage]:
    """Return a copy of stateful history."""

def set_history(history: list[UniMessage]) -> None:
    """Replace stateful history with a copy."""

def clear_history() -> None:
    """Clear stateful history."""
```

## Module-level helpers

```python
def list_supported_models(currency: Literal["USD", "CNY"] = "USD") -> list[SupportedModel]:
    """List supported models covering official endpoints plus OpenRouter and SiliconFlow.
    Each entry carries (model, base_url, client) - mapping onto the AutoLLMClient
    constructor (model, base_url, client_type) - plus input/output modalities
    (Text/Image/Video/Audio/Embed/Web), context_window, and pricing in the requested currency
    (list prices, converted at 7 CNY/USD): a ModelPricing of three ModalityPrices sets,
    prompt_tokens, response_tokens (it prices thoughts_tokens too) and optional cached_tokens,
    each {text?, image?, video?, audio?} per million tokens and {tool?} per billed call.
    Every modality an entry inputs or outputs is priced, directly or through text. An entry carries
    ``thinking`` (a ThinkingInfo) where the model tells levels apart."""

class ThinkingInfo(TypedDict):
    levels: list[ThinkingLevel]  # lowest to highest; "none" only if it turns thinking off
    default: ThinkingLevel  # the vendor's documented one, else the higher-middle median; always in levels
    applies_as: dict[ThinkingLevel, ThinkingLevel]  # each unlisted level, with the listed level it runs as

def thinking_info(model: str, client_type: str | None = None) -> ThinkingInfo | None:
    """The thinking levels of any model id through a client type:
    {"levels": ["none", "low", "high", "max"], "default": "high", "applies_as": {"medium": "high", "xhigh": "high"}}
    for deepseek-v4-flash; None where no level is listed, so nothing is sent. Without a client type the
    model id's family picks the client."""

def price_of(pricing: ModelPricing, price_set: PriceSet, modality: UsageModality) -> float | None:
    """One modality's price in one set: set[m], else the set's text price; a cache hit
    cached[m], else cached text, else the prompt price; `tool` never falls back. None where
    the row prices it nowhere."""

def compute_cost(usage: UsageMetadata, pricing: ModelPricing) -> float:
    """A turn's cost in pricing["currency"]: for text, image, video and audio,
    cached*P(cached) + prompt*P(prompt) + (thoughts + response)*P(response), over 1e6, plus
    response_tokens["tool"] * the per-call tool price. A None bucket or missing price is 0."""

def normalize_legacy_messages(messages: list[UniMessage]) -> list[UniMessage]:
    """Convert messages saved before 0.5.0 to the `.done` item types; messages already
    current are returned as they are. Removed in 0.6.0."""
```

## Errors

All MMSP errors subclass `MMSPError` (a `ValueError`; `ProviderStreamError` is also a
`RuntimeError`). Unsupported `UniConfig`
values (e.g. `temperature` or `tool_choice` on models that reject them) raise
`UnsupportedParameterError`, which carries `client` and `parameter` attributes.
MMSP does not raise `UnsupportedParameterError` for a `ThinkingLevel`.
Set `MMSP_DEBUG` to see omitted or remapped levels. If a custom `openai-chat` endpoint
rejects `reasoning_effort`, omit `thinking_level` to use the endpoint's default.

Errors raised while streaming (`ToolCallArgumentParseError`, `EmptyResponseError`,
`IncompleteStreamError`, `StreamProtocolError`) are listed in [Data models](data-models.md#errors).
The others, with their attributes:

- `UnsupportedContentError` (`client`, `item_type`): an item the model cannot take, such as an image on a text-only model.
- `InvalidMessageError` (`client`, `item_type`, `message_index`): a message that cannot be sent as it is, such as a tool result without `tool_call_id`, an unknown item, an invalid image, or a message with nothing to send.
- `RoutingError` (`model`, `client_type`): neither `client_type` nor the model id names a client.
- `ApiKeyRequiredError` (`client`, `client_type`, `api_key_env`, `base_url_env`, `base_url`): the client has no key it may use; `base_url` is `None` when no key was passed or set at all.
- `UnsupportedOperationError` (`client`, `operation`): a call the client cannot make at all, such as listing models on Amazon Bedrock or a web tool.
- `ConcurrentCallError` (`client`): `streaming_response_stateful` called while another stateful call on the same client is in flight.
- `ProviderStreamError` (`client`, `code`): the provider reported an error inside an open stream.
- `UnknownEventError` (`client`, `event`, `event_type`): a wire event the client does not recognize, raised only with `MMSP_DEBUG` set.
- `UpstreamError` (`client`, `status`, `error_type`, `error`): anything the `mmsp` client's server reported; `error_type` names the server-side class and `error` carries its fields.
