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
    (Text/Image/Video/Audio/Embed/Web), context_window, per-million-token pricing in the
    requested currency (official list prices, converted at 7 CNY/USD), and thinking_levels,
    default_thinking_level and thinking_can_disable where the model tells levels apart (an
    openai-chat entry adds thinking_omitted_by_default: a request without a level sends nothing)."""

def thinking_levels_for(model: str, client_type: str | None = None) -> list[ThinkingLevel]:
    """The thinking levels that send something different to this model through this client type,
    lowest to highest (["none", "low", "high", "max"] for deepseek-v4-flash); empty where all six
    send the same. Any model id works. Without a client type the model id's family picks the client."""

def default_thinking_level_for(model: str, client_type: str | None = None) -> ThinkingLevel | None:
    """The default level: the one the vendor documents for a request without thinking_level, else
    the median of the listed levels; None for openai-chat."""

def thinking_can_disable_for(model: str, client_type: str | None = None) -> bool | None:
    """Whether none turns thinking off (False for Gemini's minimal); None without levels."""

def applied_thinking_level_for(model: str, client_type: str | None, level: ThinkingLevel) -> ThinkingLevel | None:
    """The listed level a level runs as (XHIGH runs as HIGH on deepseek-v4-flash)."""

def normalize_legacy_messages(messages: list[UniMessage]) -> list[UniMessage]:
    """Convert messages saved before 0.5.0 to the `.done` item types; messages already
    current are returned as they are. Removed in 0.6.0."""
```

## Errors

All MMSP errors subclass `MMSPError` (a `ValueError`; `ProviderStreamError` is also a
`RuntimeError`). Unsupported `UniConfig`
values (e.g. `temperature` or `tool_choice` on models that reject them) raise
`UnsupportedParameterError`, which carries `client` and `parameter` attributes. Thinking
levels never raise: every client maps each `ThinkingLevel` to the closest supported level,
and `thinking_levels_for` lists the levels a model tells apart; `MMSP_DEBUG` logs one line when a
level runs as another.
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
- `UnknownEventError` (`client`, `event`): a wire event the client does not recognize, raised only with `MMSP_DEBUG` set.
- `UpstreamError` (`client`, `status`, `error_type`, `error`): anything the `mmsp` client's server reported; `error_type` names the server-side class and `error` carries its fields.
