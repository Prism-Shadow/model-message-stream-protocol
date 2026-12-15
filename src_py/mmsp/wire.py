# Copyright 2025 Prism Shadow. and/or its affiliates
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""
The wire protocol an MMSP server and the mmsp client speak.

`POST /v1/stream` takes `{"model", "messages", "config"}` and answers with server-sent events: one
`data: <json>` line per event of the public stream, then `data: [DONE]`. A client's base URL ends with
`/v1` and the client appends `/stream` and `/models`. `GET /v1/models` lists the models of the
server's table in OpenAI's list shape (`{"object": "list", "data": [{"id": ...}, ...]}`); a model id
not in the table is a 404 `NotFoundError`. The server's counters are read by the playground's server
page in-process or by `GET /v1/metrics`. JSON has no bytes, so every bytes value travels as base64
text, and only the `data` of `inline_data.*` and `inline_thinking.*` items, the protocol's byte fields,
is decoded back. A usage a peer of MMSP 0.5 sends has numbers for buckets, and is read as text tokens.
While the model is silent, the server writes an SSE comment every KEEPALIVE_SECONDS, which a reader
skips; it keeps proxies and clients from timing out a long thought.
An error is `{"error": {"type", "message", ...}}`: the HTTP body when the server refuses a request,
or one event followed by `data: [DONE]` once the stream has begun. Every MMSP error travels with
its fields; the mmsp client raises every error the server reports as an `UpstreamError` carrying
the object.
"""

import base64
from typing import Any

from .errors import (
    ApiKeyRequiredError,
    ConcurrentCallError,
    EmptyResponseError,
    IncompleteStreamError,
    InvalidMessageError,
    ProviderStreamError,
    RoutingError,
    StreamProtocolError,
    ToolCallArgumentParseError,
    UnknownEventError,
    UnsupportedContentError,
    UnsupportedOperationError,
    UnsupportedParameterError,
    UpstreamError,
)
from .integration.legacy_usage import normalize_legacy_usage


DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 25752
API_PREFIX = "/v1"  # a base URL ends with it, as OpenAI's and vLLM's do
DEFAULT_BASE_URL = "http://127.0.0.1:25752/v1"
STREAM_ROUTE = "/stream"  # what a client appends to its base URL
MODELS_ROUTE = "/models"
STREAM_PATH = "/v1/stream"  # what the server serves (API_PREFIX + the route)
MODELS_PATH = "/v1/models"
METRICS_PATH = "/v1/metrics"
KEEPALIVE_SECONDS = 15


def server_base_url(host: str, port: int) -> str:
    """
    The base URL a client of a server listening on host and port uses.

    Args:
        host: The host the server listens on; an IPv6 address goes in brackets.
        port: The port it listens on.

    Returns:
        `http://host:port/v1`.
    """
    return f"http://{f'[{host}]' if ':' in host else host}:{port}{API_PREFIX}"


def encode_wire(value: Any) -> Any:
    """
    A JSON-ready copy of an event or a message: every bytes value, wherever it sits, as base64 text.

    Args:
        value: An event, a message, or any value inside one.

    Returns:
        The copy, with dicts and lists copied and every other value returned as it is.
    """
    if isinstance(value, bytes):
        return base64.b64encode(value).decode("ascii")
    if isinstance(value, dict):
        return {key: encode_wire(item) for key, item in value.items()}
    if isinstance(value, list):
        return [encode_wire(item) for item in value]
    return value


def decode_wire(record: dict[str, Any]) -> dict[str, Any]:
    """
    A copy of an event or a message parsed from JSON, with the data of its inline items as bytes again.

    A peer of MMSP 0.5, a server or a client, sends a usage whose buckets are numbers; each number is
    read as text tokens, as `normalize_legacy_usage` reads an old trace file, until MMSP 1.0
    (MMSP-RFC-0012 §8).

    Args:
        record: A UniEvent or a UniMessage as it arrived on the wire.

    Returns:
        The copy, in which no field but the inline data and the usage is touched: bytes an old history kept
        inside a fidelity stay text.
    """
    content_items = []
    for item in record.get("content_items") or []:
        if item["type"].startswith(("inline_data.", "inline_thinking.")) and isinstance(item.get("data"), str):
            item = {**item, "data": base64.b64decode(item["data"])}
        content_items.append(item)
    decoded = {**record, "content_items": content_items}
    if record.get("usage_metadata"):
        decoded["usage_metadata"] = normalize_legacy_usage(record["usage_metadata"])
    return decoded


def to_wire_error(exc: BaseException) -> dict[str, Any]:
    """
    The JSON an exception travels as: an MMSP error with its fields, any other error by its class name.

    Args:
        exc: What a client raised.

    Returns:
        The error object, without the `{"error": ...}` around it.
    """
    if isinstance(exc, UnsupportedParameterError):
        return {
            "type": "UnsupportedParameterError",
            "message": str(exc),
            "client": exc.client,
            "parameter": exc.parameter,
        }
    if isinstance(exc, UnsupportedOperationError):
        return {
            "type": "UnsupportedOperationError",
            "message": str(exc),
            "client": exc.client,
            "operation": exc.operation,
        }
    if isinstance(exc, EmptyResponseError):
        return {
            "type": "EmptyResponseError",
            "message": str(exc),
            "client": exc.client,
            "finish_reason": exc.finish_reason,
            "usage_metadata": exc.usage_metadata,
        }
    if isinstance(exc, IncompleteStreamError):
        return {
            "type": "IncompleteStreamError",
            "message": str(exc),
            "client": exc.client,
            "missing": list(exc.missing),
            "finish_reason": exc.finish_reason,
            "usage_metadata": exc.usage_metadata,
        }
    if isinstance(exc, StreamProtocolError):
        return {"type": "StreamProtocolError", "message": str(exc), "client": exc.client}
    if isinstance(exc, ToolCallArgumentParseError):
        return {
            "type": "ToolCallArgumentParseError",
            "message": str(exc),
            "client": exc.client,
            "tool_name": exc.tool_name,
            "tool_call_id": exc.tool_call_id,
            "raw_arguments_length": exc.raw_arguments_length,
            "raw_arguments_preview": exc.raw_arguments_preview,
        }
    if isinstance(exc, ApiKeyRequiredError):
        return {
            "type": "ApiKeyRequiredError",
            "message": str(exc),
            "client": exc.client,
            "client_type": exc.client_type,
            "api_key_env": exc.api_key_env,
            "base_url_env": exc.base_url_env,
            "base_url": exc.base_url,
        }
    if isinstance(exc, RoutingError):
        return {"type": "RoutingError", "message": str(exc), "model": exc.model, "client_type": exc.client_type}
    if isinstance(exc, InvalidMessageError):
        return {
            "type": "InvalidMessageError",
            "message": str(exc),
            "client": exc.client,
            "item_type": exc.item_type,
            "message_index": exc.message_index,
        }
    if isinstance(exc, UnsupportedContentError):
        return {
            "type": "UnsupportedContentError",
            "message": str(exc),
            "client": exc.client,
            "item_type": exc.item_type,
        }
    if isinstance(exc, UnknownEventError):
        return {"type": "UnknownEventError", "message": str(exc), "client": exc.client, "event": exc.event}
    if isinstance(exc, ProviderStreamError):
        return {"type": "ProviderStreamError", "message": str(exc), "client": exc.client, "code": exc.code}
    if isinstance(exc, ConcurrentCallError):
        return {"type": "ConcurrentCallError", "message": str(exc), "client": exc.client}
    if isinstance(exc, UpstreamError):
        # a server whose upstream is another MMSP server passes on what that server reported
        return {
            "type": "UpstreamError",
            "message": str(exc),
            "client": exc.client,
            "status": exc.status,
            "error_type": exc.error_type,
            "error": exc.error,
        }

    error: dict[str, Any] = {"type": type(exc).__name__, "message": str(exc) or type(exc).__name__}
    # the OpenAI and Anthropic SDKs keep the upstream's HTTP status here, the 401 or 429 a caller acts on
    status = getattr(exc, "status_code", None)
    if isinstance(status, int):
        error["status"] = status
    return error
