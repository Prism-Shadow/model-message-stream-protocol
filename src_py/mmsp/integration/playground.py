#!/usr/bin/env python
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
Playground for interacting with LLMs.

This module provides a web interface for chatting with language models,
with support for config editing, streaming responses, and message cards
showing token usage and stop reasons.
"""

import asyncio
import base64
import concurrent.futures
import json
import os
import re
import socket
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from flask import Flask, Response, jsonify, render_template_string, request
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.middleware.dispatcher import DispatcherMiddleware
from werkzeug.serving import BaseWSGIServer, make_server

from .. import AutoLLMClient
from ..abort_signal import AbortSignal
from ..credentials import (
    CLIENT_CREDENTIALS,
    COMPATIBLE_CLIENT_TYPES,
    MODEL_FAMILIES,
    OFFICIAL_CLIENT_TYPES,
    environment_credential,
    routed_client_type,
)
from ..registry import list_supported_models
from ..types import sum_modality_counts
from ..wire import DEFAULT_HOST, DEFAULT_PORT, decode_wire, server_base_url
from .playground_thinking import thinking_choices
from .server import (
    _COLUMNS,
    SERVER_TEMPLATE,
    ServerConfig,
    ServerMetrics,
    _parse_server_config,
    _tps,
    announce_server,
    create_server_app,
    parse_metrics_query,
    read_server_config,
    resolve_server_config,
)
from .tracer import Tracer
from .unknown_event_log import UnknownEventLog


# Global event loop and lock for thread-safe async operations
_event_loop: asyncio.AbstractEventLoop | None = None
_loop_lock = threading.Lock()
_session_clients: dict[str, AutoLLMClient] = {}
_session_client_options: dict[str, tuple[str, str | None, str | None, str | None, dict[str, str] | None]] = {}
_session_abort_signals: dict[str, AbortSignal] = {}
# a line in the playground's log for each event a client skips while MMSP_DEBUG is off; with it on the client raises
# and the chat shows the error (MMSP-RFC-0013 §3.3)
_unknown_events = UnknownEventLog()


@dataclass
class _RunningServer:
    """The MMSP server the playground started, until it is stopped."""

    http_server: BaseWSGIServer
    host: str
    port: int
    model_ids: list[str]
    open: bool
    config: dict[str, Any]  # the saved config it was started from, as typed (`_saved_config_view`)
    metrics: ServerMetrics


# one server per process, dying with it; the lock keeps two starts from both binding
_mmsp_server_lock = threading.Lock()
_mmsp_server: _RunningServer | None = None

# the server page's Test: one short prompt straight to a row's upstream, long enough to measure a rate
TEST_PROMPT = "Write the numbers from 1 to 120, separated by spaces, and nothing else."
TEST_MAX_TOKENS = 512
TEST_TIMEOUT_S = 60


def _get_event_loop() -> asyncio.AbstractEventLoop:
    """Get or create the global event loop for async operations."""
    global _event_loop
    if _event_loop is None or _event_loop.is_closed():
        with _loop_lock:
            # Double-check after acquiring lock
            if _event_loop is None or _event_loop.is_closed():
                _event_loop = asyncio.new_event_loop()

                # Start the loop in a background thread
                def run_loop():
                    asyncio.set_event_loop(_event_loop)
                    _event_loop.run_forever()

                loop_thread = threading.Thread(target=run_loop, daemon=True)
                loop_thread.start()

    return _event_loop


def _serialize_for_json(obj: Any) -> Any:
    """Recursively serialize objects for JSON, converting bytes to base64."""
    if isinstance(obj, bytes):
        return base64.b64encode(obj).decode("utf-8")
    elif isinstance(obj, dict):
        return {k: _serialize_for_json(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_serialize_for_json(item) for item in obj]
    return obj


def _normalize_optional_string(value: Any) -> str | None:
    """Return a trimmed string, or None for empty/non-string values."""
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def _get_client_options(
    config: dict[str, Any],
) -> tuple[str, str | None, str | None, str | None, dict[str, str] | None]:
    """Extract client construction options from playground config."""
    model = _normalize_optional_string(config.get("model")) or "gpt-5.6-luna"
    api_key = _normalize_optional_string(config.get("api_key"))
    base_url = _normalize_optional_string(config.get("base_url"))
    client_type = _normalize_optional_string(config.get("client_type"))
    default_headers = config.get("default_headers")
    return model, api_key, base_url, client_type, default_headers if isinstance(default_headers, dict) else None


def _get_request_config(config: dict[str, Any]) -> dict[str, Any]:
    """Remove client construction options before sending request config."""
    request_config = dict(config)
    request_config.pop("model", None)
    request_config.pop("api_key", None)
    request_config.pop("base_url", None)
    request_config.pop("client_type", None)
    request_config.pop("default_headers", None)
    return request_config


def _key_source(config: dict[str, Any]) -> dict[str, str]:
    """Where a client built from the page's options takes its key when the page sends none.

    The answer names the variable the client reads and shows only the key's last four characters,
    and none of a key shorter than twelve, so the page can tell which key a request goes with without
    the key leaving the server.

    Args:
        config: The page's client options; a key among them is ignored

    Returns:
        `source` is `env` with `variable` and `masked` for a key the environment holds, `unset` with
        `variable` for a variable the environment leaves empty, `keyless` for an open server called
        without a key, `required` for a base URL the environment's key may not go to, and `unknown`
        for options that name no client type
    """
    model, _, base_url, client_type, _ = _get_client_options(config)
    routed = routed_client_type(model, client_type)
    credential = environment_credential(routed, base_url) if routed else None
    if credential is None:
        return {"source": "unknown"}
    if credential.kind == "required":
        return {"source": "required"}
    if credential.kind == "keyless":
        return {"source": "keyless"}
    key = os.getenv(credential.api_key_env)
    if key:
        masked = "\u2022" * 4 + (key[-4:] if len(key) >= 12 else "")
        return {"source": "env", "variable": credential.api_key_env, "masked": masked}
    # an open server whose variable is empty is called without a key
    if CLIENT_CREDENTIALS[routed].open_server:
        return {"source": "keyless"}
    return {"source": "unset", "variable": credential.api_key_env}


def _playground_defaults() -> str:
    """The client types, their model families and default endpoints, as the page script reads them."""
    return json.dumps(
        {
            "official": list(OFFICIAL_CLIENT_TYPES),
            "compatible": list(COMPATIBLE_CLIENT_TYPES),
            "families": [list(family) for family in MODEL_FAMILIES],
            # the endpoint each client type reaches when it is given no base URL: the environment's, else
            # the client's default. The page fills the Base URL field with it and leaves it out of requests.
            "baseUrls": {
                name: os.getenv(credentials.base_url_env) or credentials.default_base_url
                for name, credentials in CLIENT_CREDENTIALS.items()
            },
        }
    )


def _server_config_path() -> Path:
    """Where the server page saves its table: MMSP_SERVER_CONFIG, else server.json in the tracer's cache directory."""
    named = os.getenv("MMSP_SERVER_CONFIG")
    # abspath folds `..` away, as path.resolve does in the TypeScript server, so both show the same path
    if named:
        return Path(os.path.abspath(named))
    # an empty MMSP_CACHE_DIR reads as unset, as it does in the TypeScript server
    return Path(os.path.abspath(os.getenv("MMSP_CACHE_DIR") or "cache")) / "server.json"


def _metrics_path(config_path: Path) -> Path:
    """The metrics history beside a config: its path without a trailing `.json`, plus `-metrics.json`."""
    path = str(config_path)
    return Path((path[:-5] if path.endswith(".json") else path) + "-metrics.json")


def _saved_config_view(config: dict[str, Any]) -> dict[str, Any]:
    """The four keys the page compares: rows and keys as written, host and port with the defaults filled."""
    return {
        "models": config["models"],
        "api_keys": config.get("api_keys", []),
        "host": config.get("host", DEFAULT_HOST),
        "port": config.get("port", DEFAULT_PORT),
    }


def _write_saved_config(path: Path, text: str) -> None:
    """Write the config's text through a temporary file, so that a reader never sees half of it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    # "\n" on every platform, so that both servers write the same bytes
    temporary.write_text(text, encoding="utf-8", newline="\n")
    os.replace(temporary, path)


def _check_listen(host: Any, port: Any) -> int:
    """
    Check a host and a port the page or the file names.

    Returns:
        The port as an int

    Raises:
        ValueError: When the host is not a non-empty string or the port not an integer between 0 and 65535.
    """
    if not isinstance(host, str) or not host.strip():
        raise ValueError("host must be a non-empty string.")
    # JavaScript cannot tell 25752.0 from 25752, so neither server does
    if isinstance(port, float) and port.is_integer():
        port = int(port)
    if isinstance(port, bool) or not isinstance(port, int) or not 0 <= port <= 65535:
        raise ValueError("port must be an integer between 0 and 65535.")
    return port


def _config_body(path: Path) -> dict[str, Any]:
    """Where the saved config is, whether it exists, what it holds and its text, or why it cannot be read."""
    try:
        # newline="" keeps the line endings as written, as the TypeScript server reads them
        with open(path, encoding="utf-8", newline="") as file:
            text = file.read()
    except FileNotFoundError:
        return {"path": str(path), "exists": False, "config": None, "text": None}
    except (ValueError, OSError) as exc:
        return {"path": str(path), "exists": True, "config": None, "text": None, "error": str(exc)}
    try:
        config = _parse_server_config(text, path)
    except ValueError as exc:
        return {"path": str(path), "exists": True, "config": None, "text": text, "error": str(exc)}
    return {"path": str(path), "exists": True, "config": _saved_config_view(config), "text": text}


def _load_saved_config(path: Path) -> tuple[dict[str, Any], ServerConfig, str, int]:
    """
    Read what a start serves from the saved config.

    Returns:
        The config as typed (`_saved_config_view`), its rows and keys resolved, and the host and port

    Raises:
        ValueError: When there is no file, it is not a config, its host or port is malformed, or a cell
        references a variable that is unset or empty.
    """
    try:
        config = read_server_config(path)
    except FileNotFoundError as exc:
        raise ValueError(f"No saved config at {path}; save the table first.") from exc
    except OSError as exc:
        raise ValueError(str(exc)) from exc
    view = _saved_config_view(config)
    port = _check_listen(view["host"], view["port"])
    # no source, so that the messages name models[i] as the page's table does
    resolved = resolve_server_config({"models": view["models"], "api_keys": view["api_keys"]})
    return view, resolved, view["host"], port


def _mmsp_server_status() -> dict[str, Any]:
    """The server page's status: `{"running": False}`, or where the server listens, what it serves and its config."""
    running = _mmsp_server
    if running is None:
        return {"running": False}
    return {
        "running": True,
        "host": running.host,
        "port": running.port,
        "base_url": server_base_url(running.host, running.port),
        "models": running.model_ids,
        "open": running.open,
        "config": running.config,
    }


def _shutdown(running: _RunningServer) -> None:
    """Close a server the playground started and its metrics, and say so; the caller holds the lock, state cleared."""
    # the handler threads are daemons, so an open stream does not hold this up
    running.http_server.shutdown()
    running.http_server.server_close()
    running.metrics.close()
    print(f"Stopped MMSP server at {server_base_url(running.host, running.port)}")


def _stop_mmsp_server() -> None:
    """Stop the MMSP server the playground started; nothing when none runs."""
    global _mmsp_server
    with _mmsp_server_lock:
        running, _mmsp_server = _mmsp_server, None
        if running is not None:
            _shutdown(running)


def _launch(
    server_app: Flask, host: str, port: int, view: dict[str, Any], config: ServerConfig
) -> Response | tuple[Response, int]:
    """Serve an app on host and port, record it as the running server and announce it; the caller holds the lock."""
    global _mmsp_server
    # werkzeug answers a failed bind by printing it and exiting the process, and takes a "unix://"
    # host for a socket file to replace, so the socket is bound here, as werkzeug binds it, and handed over
    listener = socket.socket(socket.AF_INET6 if ":" in host else socket.AF_INET)
    try:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((host, port))
        listener.listen()
    except OSError as exc:
        listener.close()
        # the app never serves, so its metrics' saver stops here
        server_app.config["MMSP_SERVER_METRICS"].close()
        return jsonify({"error": f"Cannot listen on {host}:{port}: {exc.strerror or exc}"}), 400
    with listener:
        http_server = make_server(host, port, server_app, threaded=True, fd=listener.fileno())
    threading.Thread(target=http_server.serve_forever, daemon=True, name="mmsp-server").start()
    _mmsp_server = _RunningServer(
        http_server=http_server,
        host=host,
        # the bound port, so that port 0 reports the one the system chose
        port=http_server.port,
        model_ids=server_app.config["MMSP_SERVER_MODEL_IDS"],
        open=not config["api_keys"],
        config=view,
        metrics=server_app.config["MMSP_SERVER_METRICS"],
    )
    announce_server(host, http_server.port, _mmsp_server.model_ids, _mmsp_server.open)
    return jsonify(_mmsp_server_status())


def _row_message(message: str) -> str:
    """A refusal of a one-row config as it reads about the row itself: without the `models[0]` it starts with."""
    return re.sub(r"^models\[0\](?:\.|: )", "", message)


async def _probe_upstream(client: AutoLLMClient, timeout_s: float) -> dict[str, Any]:
    """
    Stream the test prompt through a client and time it.

    Args:
        client: The row's upstream client
        timeout_s: How long the whole answer may take

    Returns:
        `{"ok": True, "first_token_ms", "total_ms", "tokens_out", "tps"}`, or `{"ok": False, "error"}`
    """
    signal = AbortSignal()
    started = time.monotonic()
    first: float | None = None
    usage: dict[str, Any] | None = None

    async def consume() -> float:
        nonlocal first, usage
        messages = [{"role": "user", "content_items": [{"type": "text.done", "text": TEST_PROMPT}]}]
        async for event in client.streaming_response(messages, {"max_tokens": TEST_MAX_TOKENS}, signal):
            # a stop event may come before any token (Anthropic reports usage at message_start), so the first
            # token is the first event that carries an item
            if first is None and event["content_items"]:
                first = time.monotonic()
            if event["event_type"] == "stop":
                usage = event.get("usage_metadata")
        return time.monotonic()

    task = asyncio.ensure_future(consume())
    # not wait_for: a client's own TimeoutError is the client's message, not the probe's
    done, _ = await asyncio.wait({task}, timeout=timeout_s)
    if not done:
        signal.abort("timed out")
        task.cancel()
        try:
            await task
        except (asyncio.CancelledError, Exception):  # the cancellation, or what the aborted stream raised
            pass
        return {"ok": False, "error": f"No answer within {timeout_s:g} s."}
    try:
        ended = task.result()
    except Exception as exc:
        return {"ok": False, "error": str(exc) or type(exc).__name__}
    total_ms = int((ended - started) * 1000 + 0.5)
    first_token_ms = None if first is None else int((first - started) * 1000 + 0.5)
    tokens_out = None
    if usage and (usage.get("thoughts_tokens") is not None or usage.get("response_tokens") is not None):
        tokens_out = sum_modality_counts(usage.get("thoughts_tokens")) + sum_modality_counts(
            usage.get("response_tokens")
        )
    tps = None
    if first_token_ms is not None and tokens_out is not None:
        tps = _tps(tokens_out, max(total_ms - first_token_ms, 1))
    return {"ok": True, "first_token_ms": first_token_ms, "total_ms": total_ms, "tokens_out": tokens_out, "tps": tps}


def _test_upstream(row: dict[str, Any], timeout_s: float = TEST_TIMEOUT_S) -> dict[str, Any]:
    """
    Send the test prompt to a row's upstream, its `$VAR` cells read from this process's environment.

    Args:
        row: The row as the page edits it: its known columns, as typed
        timeout_s: How long the whole answer may take

    Returns:
        The probe's result; a row that cannot be resolved or whose client cannot be built is `{"ok": False, "error"}`
    """
    try:
        resolved = resolve_server_config({"models": [row], "api_keys": []})["models"][0]
    except ValueError as exc:
        return {"ok": False, "error": _row_message(str(exc))}
    try:
        client = AutoLLMClient(
            model=resolved["model_id"],
            api_key=resolved["api_key"],
            base_url=resolved.get("base_url") or None,
            client_type=resolved.get("client_type") or None,
            on_unknown_event=_unknown_events.reporter(resolved["model_id"]),
        )
    except Exception as exc:  # an unknown client type, a model no client serves, a key the client refuses
        return {"ok": False, "error": str(exc) or type(exc).__name__}
    return asyncio.run_coroutine_threadsafe(_probe_upstream(client, timeout_s), _get_event_loop()).result()


def _create_server_page_app(config_path: Path) -> Flask:
    """
    Create the server page's app: the page and the API it calls.

    The page is served at `/`, and the API at `/api/config` (GET, PUT), `/api/status`, `/api/metrics`,
    `/api/start`, `/api/restart`, `/api/stop` and `/api/test`. The server keeps its metrics history beside
    the config (`_metrics_path`), so a restart continues it and the page reads it while no server runs.

    Args:
        config_path: The absolute path the page saves its table to, and every start reads

    Returns:
        Flask application instance, mounted at /server
    """
    metrics_path = _metrics_path(config_path)
    app = Flask(__name__)
    app.json.ensure_ascii = False
    app.json.sort_keys = False

    def refuse(message: str, status: int = 400) -> tuple[Response, int]:
        """The answer to a request the page sent and the playground refuses."""
        return jsonify({"error": message}), status

    @app.route("/")
    def index() -> Response:
        """Serve the server page."""
        # not through Jinja, unlike the chat page: the page is served as it is written
        return Response(
            SERVER_TEMPLATE.replace("__PLAYGROUND_DEFAULTS__", _playground_defaults()), mimetype="text/html"
        )

    @app.route("/api/config", methods=["GET"])
    def get_config() -> Response:
        """Report where the table is saved and what the file holds, as written."""
        return jsonify(_config_body(config_path))

    @app.route("/api/config", methods=["PUT"])
    def put_config() -> Response | tuple[Response, int]:
        """Save the page's table, keys, host and port to the config file, cells as typed."""
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return refuse("Request body must be a JSON object.")
        models = body.get("models")
        if not isinstance(models, list):
            return refuse("the config must be a JSON object with a models list.")
        api_keys = body.get("api_keys", [])
        if not isinstance(api_keys, list):
            return refuse("api_keys must be a list.")
        rows = []
        for i, row in enumerate(models):
            if not isinstance(row, dict):
                return refuse(f"models[{i}] must be an object.")
            for column in _COLUMNS:
                if column in row and not isinstance(row[column], str):
                    return refuse(f"models[{i}]: {column} must be a string.")
            # the five columns the CLI reads, in its order; anything else the page sends is not saved
            rows.append({column: row[column] for column in _COLUMNS if column in row})
        for i, key in enumerate(api_keys):
            if not isinstance(key, str):
                return refuse(f"api_keys[{i}] must be a string.")
        host = body.get("host", DEFAULT_HOST)
        try:
            port = _check_listen(host, body.get("port", DEFAULT_PORT))
        except ValueError as exc:
            return refuse(str(exc))

        config = {"models": rows, "api_keys": api_keys, "host": host, "port": port}
        text = json.dumps(config, ensure_ascii=False, indent=2) + "\n"
        try:
            _write_saved_config(config_path, text)
        except OSError as exc:
            return refuse(f"Cannot write {config_path}: {exc.strerror or exc}", 500)
        return jsonify({"path": str(config_path), "exists": True, "config": config, "text": text})

    @app.route("/api/status")
    def status() -> Response:
        """Report whether the server runs, and where and what it serves."""
        return jsonify(_mmsp_server_status())

    @app.route("/api/metrics")
    def metrics() -> Response | tuple[Response, int]:
        """
        What the server has served, read in-process, so the page needs no server key.

        Running: `"running": true` followed by the server's snapshot, and with `?window=N` or `?from=F&to=T`
        its window, as `GET /v1/metrics` reports them. Stopped: `{"running": false}`, followed by the
        history's `since`, its errors and the window asked for when the history file can be read.
        """
        args = request.args
        try:
            query = parse_metrics_query(args.get("window"), args.get("from"), args.get("to"), args.get("columns"))
        except ValueError as exc:
            return refuse(str(exc))
        running = _mmsp_server
        if running is not None:
            store = running.metrics
            body = {"running": True, **store.snapshot()}
        else:
            history = ServerMetrics.from_history(metrics_path)
            if history is None:
                return jsonify({"running": False})
            store = history
            body = {"running": False, "since": history.since, "errors": history.snapshot()["errors"]}
        if query is not None:
            body["window"] = (
                store.window(query.seconds, query.columns)
                if query.seconds is not None
                else store.between(query.start, query.end, query.columns)
            )
        return jsonify(body)

    @app.route("/api/start", methods=["POST"])
    def start() -> Response | tuple[Response, int]:
        """Start the server from the saved config; unsaved edits on the page stay unsaved, so the body is not read."""
        try:
            view, config, host, port = _load_saved_config(config_path)
        except ValueError as exc:
            return refuse(str(exc))

        with _mmsp_server_lock:
            if _mmsp_server is not None:
                return refuse("The server is running; stop it first.", 409)
            try:
                server_app = create_server_app(config["models"], config["api_keys"], metrics_path=metrics_path)
            except ValueError as exc:
                return refuse(str(exc))
            return _launch(server_app, host, port, view, config)

    @app.route("/api/restart", methods=["POST"])
    def restart() -> Response | tuple[Response, int]:
        """Replace the running server with one built from the saved config, or start one when none runs."""
        global _mmsp_server
        try:
            view, config, host, port = _load_saved_config(config_path)
        except ValueError as exc:
            return refuse(str(exc))

        with _mmsp_server_lock:
            # written first, so that the new server continues the history up to this moment; what the old
            # one counts until it stops is written at its close and overwritten at the new one's next save
            if _mmsp_server is not None:
                _mmsp_server.metrics.save()
            # built before the old server stops, so that a table the server refuses never stops a good one
            try:
                server_app = create_server_app(config["models"], config["api_keys"], metrics_path=metrics_path)
            except ValueError as exc:
                return refuse(str(exc))
            running, _mmsp_server = _mmsp_server, None
            if running is not None:
                _shutdown(running)
            return _launch(server_app, host, port, view, config)

    @app.route("/api/stop", methods=["POST"])
    def stop() -> Response:
        """Stop the server; stopping a stopped server is fine."""
        _stop_mmsp_server()
        return jsonify({"running": False})

    @app.route("/api/test", methods=["POST"])
    def test_row() -> Response | tuple[Response, int]:
        """
        Send one short prompt straight to a row's upstream, as the page edits it, and report whether it
        answered and how fast.
        """
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return refuse("Request body must be a JSON object.")
        row = body.get("model")
        if not isinstance(row, dict):
            return refuse("model must be an object.")
        for column in _COLUMNS:
            if column in row and not isinstance(row[column], str):
                return refuse(f"{column} must be a string.")
        for column in ("model_id", "api_key"):
            if not row.get(column):
                return refuse(f"{column} must be a non-empty string.")
        return jsonify(_test_upstream({column: row[column] for column in _COLUMNS if column in row}))

    return app


def create_chat_app() -> Flask:
    """
    Create a Flask web application for chatting with LLMs.

    Returns:
        Flask application instance
    """
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024
    app.json.ensure_ascii = False
    app.json.sort_keys = False

    @app.errorhandler(RequestEntityTooLarge)
    def request_entity_too_large(_error: RequestEntityTooLarge) -> tuple[Response, int]:
        """Return a JSON error when uploaded images make the request too large."""
        return jsonify({"error": "Request body is too large. Please upload fewer or smaller images."}), 413

    # HTML template for the chat UI
    CHAT_TEMPLATE = """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <title>MMSP Playground</title>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <link rel="icon" href="data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 32 32%22%3E%3Cstyle%3E.d{fill:%23111116}@media (prefers-color-scheme: dark){.d{fill:%232a2a33}}%3C/style%3E%3Cpath d=%22M15.5 0H25a7 7 0 0 1 7 7v9.5H15.5Z%22 class=%22d%22/%3E%3Cpath d=%22M0 15.5h16.5V32H7a7 7 0 0 1-7-7Z%22 class=%22d%22/%3E%3Cpath d=%22M0 16V7a7 7 0 0 1 7-7h9v16Z%22 fill=%22%23477dfb%22/%3E%3Cpath d=%22M16 16h16v9a7 7 0 0 1-7 7h-9Z%22 fill=%22%23477dfb%22/%3E%3Cg fill=%22%23fff%22 font-family=%22ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif%22 font-size=%2210.5%22 font-weight=%22700%22 text-anchor=%22middle%22 dominant-baseline=%22central%22%3E%3Ctext x=%228.5%22 y=%228.5%22%3EM%3C/text%3E%3Ctext x=%2223.5%22 y=%228.5%22%3EM%3C/text%3E%3Ctext x=%228.5%22 y=%2223.5%22%3ES%3C/text%3E%3Ctext x=%2223.5%22 y=%2223.5%22%3EP%3C/text%3E%3C/g%3E%3C/svg%3E">
        <link rel="preconnect" href="https://fonts.googleapis.com">
        <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
        <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500&display=swap">
        <script>
            // the stored theme applies before the first paint; without one the page follows the system
            try {
                const theme = localStorage.getItem('mmsp.playground.theme');
                if (theme === 'light' || theme === 'dark') {
                    document.documentElement.dataset.theme = theme;
                }
            } catch (error) {
                // storage refused: the system theme it is
            }
        </script>
        <style>
            :root {
                --bg: #f5f5f6;
                --panel: #fafafa;
                --surface: #ffffff;
                --raised: #f0f0f2;
                --hover: rgba(20, 22, 28, 0.05);
                --ring: rgba(20, 22, 28, 0.09);
                --ring-strong: rgba(20, 22, 28, 0.17);
                --text: #16181d;
                --muted: #5c616c;
                --subtle: #8a8f99;
                --accent: #2f6fed;
                --accent-soft: rgba(47, 111, 237, 0.14);
                --on-accent: #ffffff;
                --green: #16945b;
                --green-soft: rgba(22, 148, 91, 0.12);
                --amber: #b16a0a;
                --amber-soft: rgba(177, 106, 10, 0.12);
                --red: #d23b3b;
                --red-soft: rgba(210, 59, 59, 0.1);
                --shadow-card: 0 0 0 1px var(--ring), 0 1px 2px rgba(20, 22, 28, 0.04);
                --shadow-menu: 0 0 0 1px var(--ring), 0 12px 32px -10px rgba(20, 22, 28, 0.22);
                --shadow-composer: 0 0 0 1px var(--ring), 0 10px 30px -14px rgba(20, 22, 28, 0.25);
                --ease: cubic-bezier(0.23, 1, 0.32, 1);
                --font: 'Inter', ui-sans-serif, system-ui, -apple-system, 'Segoe UI', sans-serif;
                --mono: 'JetBrains Mono', ui-monospace, 'SF Mono', Menlo, monospace;
                color-scheme: light;
            }

            @media (prefers-color-scheme: dark) {
                :root:not([data-theme="light"]) {
                    --bg: #1b1c1f;
                    --panel: #18191c;
                    --surface: #222327;
                    --raised: #28292e;
                    --hover: rgba(255, 255, 255, 0.05);
                    --ring: rgba(255, 255, 255, 0.08);
                    --ring-strong: rgba(255, 255, 255, 0.15);
                    --text: #eceef1;
                    --muted: #a3a8b1;
                    --subtle: #6f747e;
                    --accent: #4d8ef7;
                    --accent-soft: rgba(77, 142, 247, 0.2);
                    --green: #43c283;
                    --green-soft: rgba(67, 194, 131, 0.14);
                    --amber: #e3a646;
                    --amber-soft: rgba(227, 166, 70, 0.14);
                    --red: #f06a6a;
                    --red-soft: rgba(240, 106, 106, 0.14);
                    --shadow-card: 0 0 0 1px var(--ring), 0 1px 2px rgba(0, 0, 0, 0.3);
                    --shadow-menu: 0 0 0 1px rgba(255, 255, 255, 0.1), 0 16px 36px -10px rgba(0, 0, 0, 0.65);
                    --shadow-composer: 0 0 0 1px rgba(255, 255, 255, 0.09), 0 14px 36px -14px rgba(0, 0, 0, 0.7);
                    color-scheme: dark;
                }
            }

            :root[data-theme="dark"] {
                --bg: #1b1c1f;
                --panel: #18191c;
                --surface: #222327;
                --raised: #28292e;
                --hover: rgba(255, 255, 255, 0.05);
                --ring: rgba(255, 255, 255, 0.08);
                --ring-strong: rgba(255, 255, 255, 0.15);
                --text: #eceef1;
                --muted: #a3a8b1;
                --subtle: #6f747e;
                --accent: #4d8ef7;
                --accent-soft: rgba(77, 142, 247, 0.2);
                --green: #43c283;
                --green-soft: rgba(67, 194, 131, 0.14);
                --amber: #e3a646;
                --amber-soft: rgba(227, 166, 70, 0.14);
                --red: #f06a6a;
                --red-soft: rgba(240, 106, 106, 0.14);
                --shadow-card: 0 0 0 1px var(--ring), 0 1px 2px rgba(0, 0, 0, 0.3);
                --shadow-menu: 0 0 0 1px rgba(255, 255, 255, 0.1), 0 16px 36px -10px rgba(0, 0, 0, 0.65);
                --shadow-composer: 0 0 0 1px rgba(255, 255, 255, 0.09), 0 14px 36px -14px rgba(0, 0, 0, 0.7);
                color-scheme: dark;
            }

            *, *::before, *::after {
                box-sizing: border-box;
            }

            html, body {
                height: 100%;
                margin: 0;
            }

            body {
                background: var(--bg);
                color: var(--text);
                font: 14px/1.55 var(--font);
                -webkit-font-smoothing: antialiased;
                text-rendering: optimizeLegibility;
            }

            button, input, textarea {
                font: inherit;
                color: inherit;
            }

            button {
                cursor: pointer;
                background: none;
                border: 0;
                padding: 0;
            }

            button:disabled {
                cursor: not-allowed;
            }

            a {
                color: inherit;
                text-decoration: none;
            }

            svg {
                flex: none;
            }

            .hidden {
                display: none !important;
            }

            .mono {
                font-family: var(--mono);
            }

            :focus-visible {
                outline: 2px solid var(--accent);
                outline-offset: 2px;
            }

            ::selection {
                background: var(--accent-soft);
            }

            /* layout */

            .app {
                display: flex;
                height: 100vh;
                height: 100dvh;
                overflow: hidden;
            }

            .sidebar {
                width: 320px;
                flex: none;
                display: flex;
                flex-direction: column;
                background: var(--panel);
                box-shadow: 1px 0 0 var(--ring);
                z-index: 20;
                transition: margin-left 0.3s var(--ease);
            }

            .app.sidebar-collapsed .sidebar {
                margin-left: -321px;
            }

            .sidebar-head {
                display: flex;
                align-items: center;
                justify-content: space-between;
                gap: 12px;
                height: 56px;
                padding: 0 16px 0 20px;
                flex: none;
            }

            .brand {
                display: flex;
                align-items: center;
                gap: 8px;
                min-width: 0;
            }


            .brand-mark {
                width: 22px;
                height: 22px;
                flex: none;
                align-self: center;
            }

            .mark-bg {
                fill: #111116;
            }

            @media (prefers-color-scheme: dark) {
                :root:not([data-theme="light"]) .mark-bg {
                    fill: #2a2a33;
                }
            }

            :root[data-theme="dark"] .mark-bg {
                fill: #2a2a33;
            }

            .brand-name {
                margin: 0;
                font-size: 15px;
                font-weight: 600;
                letter-spacing: -0.01em;
            }

            .brand-sub {
                color: var(--subtle);
                font-size: 13px;
            }

            .sidebar-scroll {
                flex: 1;
                overflow-y: auto;
                padding: 4px 20px 28px;
                scrollbar-gutter: stable;
            }

            .group + .group {
                margin-top: 28px;
            }

            .group-title {
                display: flex;
                align-items: center;
                gap: 10px;
                margin-bottom: 14px;
                color: var(--subtle);
                font-size: 12px;
                font-weight: 500;
            }

            .group-title::after {
                content: "";
                flex: 1;
                height: 1px;
                background: var(--ring);
            }

            .field + .field {
                margin-top: 14px;
            }

            .field-head {
                display: flex;
                align-items: center;
                justify-content: space-between;
                gap: 8px;
                margin-bottom: 6px;
                min-height: 18px;
            }

            .field-label {
                color: var(--muted);
                font-size: 12.5px;
                font-weight: 500;
            }

            .field-note {
                margin: 6px 0 0;
                color: var(--subtle);
                font-size: 12px;
                line-height: 1.45;
            }

            .field-error {
                margin: 6px 0 0;
                color: var(--red);
                font-size: 12px;
                line-height: 1.45;
                overflow-wrap: anywhere;
            }

            .link-btn {
                color: var(--accent);
                font-size: 12px;
                font-weight: 500;
                border-radius: 4px;
                transition: opacity 0.15s;
            }

            .link-btn:hover {
                opacity: 0.8;
            }

            .link-btn:disabled {
                opacity: 0.5;
            }

            .status-text {
                color: var(--subtle);
                font-size: 12px;
            }

            .control {
                display: block;
                width: 100%;
                min-height: 34px;
                padding: 7px 10px;
                background: var(--surface);
                border: 0;
                border-radius: 8px;
                box-shadow: 0 0 0 1px var(--ring);
                font-size: 13px;
                line-height: 20px;
                transition: box-shadow 0.15s var(--ease), background-color 0.15s;
            }

            .control::placeholder {
                color: var(--subtle);
            }

            .control:hover {
                box-shadow: 0 0 0 1px var(--ring-strong);
            }

            .control:focus, .control:focus-visible {
                outline: none;
                box-shadow: 0 0 0 1px var(--accent), 0 0 0 4px var(--accent-soft);
            }

            .control.invalid {
                box-shadow: 0 0 0 1px var(--red), 0 0 0 4px var(--red-soft);
            }

            /* an empty key field that sends no key where the request needs one */
            .control.key-missing::placeholder {
                color: var(--red);
            }

            textarea.control {
                resize: vertical;
                min-height: 64px;
            }

            .control.code {
                font-family: var(--mono);
                font-size: 12px;
                line-height: 18px;
            }

            .input-wrap {
                position: relative;
            }

            .input-wrap .control {
                padding-right: 40px;
            }

            .input-action {
                position: absolute;
                top: 3px;
                right: 3px;
                width: 28px;
                height: 28px;
                display: grid;
                place-items: center;
                border-radius: 6px;
                color: var(--subtle);
                transition: color 0.15s, background-color 0.15s;
            }

            .input-action:hover {
                color: var(--text);
                background: var(--hover);
            }

            .input-tag {
                position: absolute;
                top: 50%;
                right: 8px;
                transform: translateY(-50%);
                padding: 1px 6px;
                border-radius: 999px;
                background: var(--raised);
                color: var(--subtle);
                font-size: 11px;
                pointer-events: none;
            }

            /* comboboxes */

            [data-combobox] {
                position: relative;
            }

            .combo-button {
                display: flex;
                align-items: center;
                justify-content: space-between;
                gap: 8px;
                text-align: left;
            }

            .combo-button[aria-expanded="true"] {
                box-shadow: 0 0 0 1px var(--accent), 0 0 0 4px var(--accent-soft);
            }

            .combo-button:disabled {
                color: var(--subtle);
            }

            .combo-button [data-combobox-label] {
                overflow: hidden;
                text-overflow: ellipsis;
                white-space: nowrap;
            }

            .combo-button svg {
                color: var(--subtle);
                transition: transform 0.2s var(--ease);
            }

            .combo-button[aria-expanded="true"] svg {
                transform: rotate(180deg);
            }

            [data-combobox-menu] {
                position: absolute;
                z-index: 30;
                top: calc(100% + 6px);
                left: 0;
                right: 0;
                max-height: 320px;
                overflow-y: auto;
                padding: 4px;
                background: var(--surface);
                border-radius: 10px;
                box-shadow: var(--shadow-menu);
                transform-origin: top center;
                animation: menu-in 0.18s var(--ease);
            }

            @keyframes menu-in {
                from {
                    opacity: 0;
                    transform: translateY(-4px) scale(0.98);
                }
            }

            .menu-search {
                position: sticky;
                top: -4px;
                margin: -4px -4px 4px;
                padding: 8px 8px 6px;
                background: var(--surface);
                box-shadow: 0 1px 0 var(--ring);
                z-index: 1;
            }

            .menu-search input {
                width: 100%;
                height: 30px;
                padding: 0 8px;
                border: 0;
                border-radius: 6px;
                background: var(--raised);
                font-size: 13px;
            }

            .menu-search input:focus {
                outline: none;
                box-shadow: 0 0 0 1px var(--accent);
            }

            .menu-heading {
                padding: 8px 8px 4px;
                color: var(--subtle);
                font-size: 11.5px;
                font-weight: 500;
            }

            .menu-empty {
                padding: 10px 8px;
                color: var(--subtle);
                font-size: 12.5px;
            }

            .combo-option {
                position: relative;
                display: block;
                width: 100%;
                padding: 6px 28px 6px 8px;
                border-radius: 6px;
                text-align: left;
                font-size: 13px;
                line-height: 18px;
                transition: background-color 0.1s;
            }

            .combo-option span {
                display: block;
                overflow: hidden;
                text-overflow: ellipsis;
                white-space: nowrap;
            }

            .combo-option::after {
                content: attr(data-description);
                display: block;
                overflow: hidden;
                text-overflow: ellipsis;
                white-space: nowrap;
                color: var(--subtle);
                font-family: var(--mono);
                font-size: 11px;
                line-height: 16px;
            }

            .combo-option[data-description=""]::after {
                display: none;
            }

            .combo-option:hover, .combo-option:focus-visible {
                outline: none;
                background: var(--hover);
            }

            .combo-option[aria-selected="true"] {
                background: var(--accent-soft);
            }

            .combo-option[aria-selected="true"]::before {
                content: "";
                position: absolute;
                right: 9px;
                top: 50%;
                width: 10px;
                height: 6px;
                margin-top: -5px;
                border-left: 1.75px solid var(--accent);
                border-bottom: 1.75px solid var(--accent);
                transform: rotate(-45deg);
            }

            /* segmented controls */

            .segmented {
                position: relative;
                display: flex;
                padding: 3px;
                border-radius: 9px;
                background: var(--raised);
                box-shadow: inset 0 0 0 1px var(--ring);
            }

            .segmented button {
                position: relative;
                z-index: 1;
                flex: 1;
                min-width: 0;
                height: 26px;
                padding: 0 6px;
                border-radius: 6px;
                color: var(--muted);
                font-size: 12.5px;
                font-weight: 500;
                white-space: nowrap;
                transition: color 0.15s;
            }

            .segmented button:hover {
                color: var(--text);
            }

            .segmented button[aria-checked="true"] {
                color: var(--text);
            }

            .seg-thumb {
                position: absolute;
                top: 3px;
                bottom: 3px;
                left: 0;
                width: 0;
                border-radius: 6px;
                background: var(--surface);
                box-shadow: 0 0 0 1px var(--ring), 0 1px 2px rgba(0, 0, 0, 0.12);
                transition: transform 0.25s var(--ease), width 0.25s var(--ease);
            }

            .theme-toggle {
                width: 64px;
                flex: none;
            }

            .theme-toggle button {
                display: grid;
                place-items: center;
                padding: 0;
            }

            /* main column */

            .main {
                position: relative;
                flex: 1;
                min-width: 0;
                display: flex;
                flex-direction: column;
            }

            .topbar {
                display: flex;
                align-items: center;
                gap: 10px;
                height: 56px;
                padding: 0 14px;
                flex: none;
                box-shadow: 0 1px 0 var(--ring);
            }

            .topbar-model {
                display: flex;
                align-items: baseline;
                gap: 8px;
                min-width: 0;
            }

            .topbar-model #headerModel {
                overflow: hidden;
                text-overflow: ellipsis;
                white-space: nowrap;
                font-weight: 500;
            }

            .topbar-model #headerClientType {
                color: var(--subtle);
                font-size: 12px;
                white-space: nowrap;
            }

            .topbar-actions {
                display: flex;
                align-items: center;
                gap: 4px;
                margin-left: auto;
            }

            .icon-btn {
                display: inline-grid;
                place-items: center;
                width: 32px;
                height: 32px;
                border-radius: 8px;
                color: var(--muted);
                transition: color 0.15s, background-color 0.15s;
            }

            .icon-btn:hover {
                color: var(--text);
                background: var(--hover);
            }

            .ghost-btn {
                display: inline-flex;
                align-items: center;
                gap: 6px;
                height: 32px;
                padding: 0 10px;
                border-radius: 8px;
                color: var(--muted);
                font-size: 13px;
                font-weight: 500;
                white-space: nowrap;
                transition: color 0.15s, background-color 0.15s;
            }

            .ghost-btn:hover {
                color: var(--text);
                background: var(--hover);
            }

            .messages {
                flex: 1;
                overflow-y: auto;
                scrollbar-gutter: stable both-edges;
            }

            .thread {
                max-width: 760px;
                margin: 0 auto;
                padding: 32px 20px 24px;
            }

            .empty-state {
                display: flex;
                flex-direction: column;
                align-items: center;
                justify-content: center;
                gap: 6px;
                min-height: 100%;
                padding: 40px 20px;
                text-align: center;
            }

            .empty-state h2 {
                margin: 0;
                font-size: 20px;
                font-weight: 600;
                letter-spacing: -0.015em;
            }

            .empty-state p {
                margin: 0;
                color: var(--muted);
            }

            /* messages */

            .msg {
                margin-bottom: 28px;
                animation: msg-in 0.35s var(--ease);
            }

            @keyframes msg-in {
                from {
                    opacity: 0;
                    transform: translateY(6px);
                }
            }

            .msg-head {
                display: flex;
                align-items: center;
                gap: 8px;
                margin-bottom: 8px;
                color: var(--subtle);
                font-size: 12px;
            }

            .msg-model {
                color: var(--muted);
                font-weight: 500;
            }

            .msg-user {
                display: flex;
                flex-direction: column;
                align-items: flex-end;
            }

            .msg-user .msg-head {
                margin-bottom: 6px;
            }

            .bubble {
                max-width: min(85%, 600px);
                padding: 10px 14px;
                border-radius: 18px 18px 6px 18px;
                background: var(--raised);
                box-shadow: inset 0 0 0 1px var(--ring);
            }

            .bubble-images {
                display: flex;
                flex-wrap: wrap;
                justify-content: flex-end;
                gap: 6px;
                margin-bottom: 6px;
            }

            .bubble-images img {
                max-width: 220px;
                max-height: 220px;
                border-radius: 12px;
                object-fit: cover;
            }

            .bubble-images:last-child {
                margin-bottom: 0;
            }

            .bubble-audio {
                display: grid;
                justify-items: end;
                gap: 6px;
                margin-bottom: 6px;
            }

            .bubble-audio:last-child {
                margin-bottom: 0;
            }

            .bubble-audio audio {
                width: 260px;
                max-width: 100%;
                height: 36px;
            }

            .message-content {
                white-space: pre-wrap;
                overflow-wrap: anywhere;
            }

            .message-content:empty {
                display: none;
            }

            .msg-assistant .message-content {
                white-space: normal;
            }

            .msg-assistant .message-content:empty {
                display: block;
            }

            .text-content {
                white-space: pre-wrap;
                overflow-wrap: anywhere;
                line-height: 1.65;
            }

            .text-content + *, * + .text-content {
                margin-top: 10px;
            }

            .pending {
                display: inline-flex;
                align-items: center;
                gap: 8px;
                color: var(--muted);
                font-size: 13px;
            }

            .pending-grid {
                display: grid;
                grid-template-columns: repeat(3, 3px);
                gap: 2px;
            }

            .pending-grid i {
                width: 3px;
                height: 3px;
                border-radius: 1px;
                background: var(--subtle);
                animation: pixel 1.2s infinite ease-in-out;
            }

            .pending-grid i:nth-child(2), .pending-grid i:nth-child(4) { animation-delay: 0.15s; }
            .pending-grid i:nth-child(3), .pending-grid i:nth-child(5), .pending-grid i:nth-child(7) { animation-delay: 0.3s; }
            .pending-grid i:nth-child(6), .pending-grid i:nth-child(8) { animation-delay: 0.45s; }
            .pending-grid i:nth-child(9) { animation-delay: 0.6s; }

            @keyframes pixel {
                0%, 100% { opacity: 0.25; }
                50% { opacity: 1; background: var(--text); }
            }

            .shimmer {
                background: linear-gradient(90deg, var(--subtle) 0%, var(--subtle) 35%, var(--text) 50%, var(--subtle) 65%, var(--subtle) 100%);
                background-size: 250% 100%;
                -webkit-background-clip: text;
                background-clip: text;
                color: transparent;
                animation: shimmer 1.8s linear infinite;
            }

            @keyframes shimmer {
                from { background-position: 100% 0; }
                to { background-position: -150% 0; }
            }

            .elapsed {
                color: var(--subtle);
                font-family: var(--mono);
                font-size: 12px;
                font-variant-numeric: tabular-nums;
            }

            .thinking {
                margin: 2px 0 12px;
            }

            .thinking-head {
                display: inline-flex;
                align-items: center;
                gap: 7px;
                padding: 2px 0;
                color: var(--muted);
                font-size: 13px;
                transition: color 0.15s;
            }

            .thinking-head:hover {
                color: var(--text);
            }

            .thinking-head .chevron {
                transition: transform 0.25s var(--ease);
            }

            .thinking.open .thinking-head .chevron {
                transform: rotate(180deg);
            }

            .thinking-body {
                display: grid;
                grid-template-rows: 0fr;
                opacity: 0;
                transition: grid-template-rows 0.35s var(--ease), opacity 0.25s var(--ease);
            }

            .thinking.open .thinking-body {
                grid-template-rows: 1fr;
                opacity: 1;
            }

            .thinking-inner {
                overflow: hidden;
            }

            .thinking-text strong {
                color: var(--text);
                font-weight: 500;
            }

            .thinking-text {
                margin: 8px 0 2px 6px;
                padding: 2px 0 2px 16px;
                box-shadow: inset 1px 0 0 var(--ring-strong);
                color: var(--muted);
                font-size: 13px;
                line-height: 1.6;
                white-space: pre-wrap;
                overflow-wrap: anywhere;
            }

            .tool {
                margin: 4px 0 12px;
                border-radius: 12px;
                background: var(--surface);
                box-shadow: var(--shadow-card);
                overflow: hidden;
            }

            .tool-head {
                display: flex;
                align-items: center;
                gap: 8px;
                padding: 8px 12px;
                font-size: 13px;
            }

            .tool-icon {
                display: grid;
                place-items: center;
                width: 22px;
                height: 22px;
                border-radius: 6px;
                background: var(--amber-soft);
                color: var(--amber);
            }

            .tool-name {
                font-family: var(--mono);
                font-size: 12.5px;
                font-weight: 500;
            }

            .tool-state {
                margin-left: auto;
                color: var(--subtle);
                font-size: 12px;
            }

            .tool-args {
                margin: 0;
                padding: 10px 12px;
                max-height: 280px;
                overflow: auto;
                background: var(--raised);
                box-shadow: inset 0 1px 0 var(--ring);
                font-family: var(--mono);
                font-size: 12px;
                line-height: 1.6;
                white-space: pre-wrap;
                overflow-wrap: anywhere;
            }

            .tool-args:empty {
                display: none;
            }

            .media {
                margin: 4px 0 12px;
            }

            .media img {
                display: block;
                max-width: min(100%, 420px);
                border-radius: 12px;
                box-shadow: var(--shadow-card);
            }

            .media video {
                display: block;
                width: min(100%, 560px);
                border-radius: 12px;
                box-shadow: var(--shadow-card);
                background: #000;
            }

            .audio-box {
                display: inline-flex;
                align-items: center;
                gap: 10px;
                margin: 4px 0 12px;
                padding: 8px 12px;
                border-radius: 12px;
                background: var(--surface);
                box-shadow: var(--shadow-card);
                color: var(--muted);
                font-size: 13px;
            }

            .audio-box {
                max-width: 100%;
            }

            .audio-box audio {
                flex: 1 1 auto;
                min-width: 0;
                height: 36px;
                max-width: 320px;
            }

            .audio-stop {
                width: 26px;
                height: 26px;
                border-radius: 6px;
            }

            .inline-data {
                display: inline-block;
                margin: 4px 0 12px;
                padding: 6px 10px;
                border-radius: 8px;
                background: var(--raised);
                color: var(--muted);
                font-family: var(--mono);
                font-size: 12px;
            }

            .embedding-content {
                margin: 4px 0 12px;
                border-radius: 12px;
                background: var(--surface);
                box-shadow: var(--shadow-card);
                overflow: hidden;
            }

            .embedding-head, .web-tool-head {
                display: flex;
                justify-content: space-between;
                gap: 8px;
                padding: 8px 12px;
                color: var(--muted);
                font-size: 12.5px;
            }

            .embedding-content code {
                display: block;
                padding: 10px 12px;
                background: var(--raised);
                box-shadow: inset 0 1px 0 var(--ring);
                font-family: var(--mono);
                font-size: 12px;
                overflow-wrap: anywhere;
            }

            .web-tool {
                margin: 4px 0 12px;
                border-radius: 12px;
                background: var(--surface);
                box-shadow: var(--shadow-card);
                overflow: hidden;
            }

            .web-pages {
                display: grid;
                gap: 12px;
                margin: 0;
                padding: 10px 12px 12px;
                list-style: none;
                box-shadow: inset 0 1px 0 var(--ring);
            }

            .web-pages li {
                display: grid;
                gap: 2px;
                min-width: 0;
            }

            .web-title {
                color: var(--text);
                font-weight: 500;
                overflow-wrap: anywhere;
            }

            a.web-title:hover {
                text-decoration: underline;
            }

            .web-url {
                color: var(--subtle);
                font-family: var(--mono);
                font-size: 12px;
                overflow-wrap: anywhere;
            }

            .web-text {
                display: -webkit-box;
                overflow: hidden;
                -webkit-box-orient: vertical;
                -webkit-line-clamp: 4;
                color: var(--muted);
                font-size: 13px;
                line-height: 1.55;
                white-space: pre-wrap;
                overflow-wrap: anywhere;
            }

            .error-banner {
                margin: 4px 0 12px;
                padding: 8px 12px;
                border-radius: 10px;
                background: var(--red-soft);
                color: var(--red);
                font-size: 13px;
                white-space: pre-wrap;
                overflow-wrap: anywhere;
            }

            .interrupted {
                display: inline-flex;
                align-items: center;
                gap: 6px;
                margin-top: 8px;
                color: var(--amber);
                font-size: 12.5px;
                font-weight: 500;
            }

            .msg-foot {
                display: flex;
                flex-wrap: wrap;
                align-items: center;
                gap: 6px 14px;
                margin-top: 12px;
                color: var(--subtle);
                font-size: 12px;
            }

            .divider {
                display: flex;
                align-items: center;
                gap: 12px;
                margin: 4px 0 28px;
                color: var(--subtle);
                font-size: 12px;
                animation: msg-in 0.35s var(--ease);
            }

            .divider::before, .divider::after {
                content: "";
                flex: 1;
                height: 1px;
                background: var(--ring);
            }

            .divider span {
                max-width: 80%;
                overflow: hidden;
                text-overflow: ellipsis;
                white-space: nowrap;
            }

            .divider .mono {
                color: var(--muted);
            }

            .reason {
                display: inline-flex;
                align-items: center;
                gap: 6px;
                height: 22px;
                padding: 0 8px;
                border-radius: 999px;
                background: var(--raised);
                color: var(--muted);
                font-family: var(--mono);
                font-size: 11.5px;
            }

            .reason::before {
                content: "";
                width: 6px;
                height: 6px;
                border-radius: 50%;
                background: currentColor;
            }

            .reason-stop { background: var(--green-soft); color: var(--green); }
            .reason-tool_call { background: var(--amber-soft); color: var(--amber); }
            .reason-length, .reason-unknown { background: var(--red-soft); color: var(--red); }

            .usage {
                display: inline-flex;
                flex-wrap: wrap;
                gap: 4px 12px;
                font-family: var(--mono);
                font-size: 11.5px;
                font-variant-numeric: tabular-nums;
            }

            .usage b {
                color: var(--muted);
                font-weight: 500;
            }

            .copy-btn {
                width: 26px;
                height: 26px;
                margin-left: auto;
                border-radius: 6px;
            }

            /* composer */

            .composer-wrap {
                flex: none;
                padding: 0 20px 20px;
            }

            .composer {
                max-width: 760px;
                margin: 0 auto;
                padding: 10px 10px 8px 14px;
                border-radius: 20px;
                background: var(--surface);
                box-shadow: var(--shadow-composer);
                transition: box-shadow 0.2s var(--ease);
            }

            .composer:focus-within {
                box-shadow: 0 0 0 1px var(--ring-strong), 0 0 0 4px var(--accent-soft), 0 14px 36px -14px rgba(0, 0, 0, 0.3);
            }

            .composer.dragging {
                box-shadow: 0 0 0 1.5px var(--accent), 0 0 0 5px var(--accent-soft);
            }

            .previews {
                display: flex;
                flex-wrap: wrap;
                gap: 8px;
                padding: 2px 0 10px;
            }

            .preview {
                position: relative;
                animation: msg-in 0.25s var(--ease);
            }

            .preview img {
                display: block;
                width: 56px;
                height: 56px;
                object-fit: cover;
                border-radius: 10px;
                box-shadow: 0 0 0 1px var(--ring);
            }

            .preview button {
                position: absolute;
                top: -6px;
                right: -6px;
                display: grid;
                place-items: center;
                width: 20px;
                height: 20px;
                border-radius: 50%;
                background: var(--text);
                color: var(--bg);
                box-shadow: 0 0 0 2px var(--surface);
                opacity: 0;
                transition: opacity 0.15s;
            }

            .preview:hover button, .preview button:focus-visible {
                opacity: 1;
            }

            .preview-audio {
                display: flex;
                align-items: center;
                gap: 8px;
                max-width: 220px;
                height: 56px;
                padding: 0 12px;
                border-radius: 10px;
                background: var(--raised);
                box-shadow: 0 0 0 1px var(--ring);
                color: var(--muted);
                font-size: 13px;
            }

            .preview-audio svg {
                flex: none;
            }

            .preview-audio span {
                overflow: hidden;
                text-overflow: ellipsis;
                white-space: nowrap;
            }

            #messageInput {
                display: block;
                width: 100%;
                min-height: 24px;
                max-height: 200px;
                padding: 4px 0;
                border: 0;
                outline: none;
                resize: none;
                background: transparent;
                font-size: 14.5px;
                line-height: 22px;
            }

            #messageInput::placeholder {
                color: var(--subtle);
            }

            .composer-bar {
                display: flex;
                align-items: center;
                gap: 6px;
                margin-top: 6px;
            }

            .composer-hint {
                color: var(--subtle);
                font-size: 12px;
            }

            .mic-btn .mic-stop, .mic-btn.recording .mic-idle {
                display: none;
            }

            .mic-btn.recording .mic-stop {
                display: block;
            }

            .mic-btn.recording, .mic-btn.recording:hover {
                color: var(--red);
                background: var(--red-soft);
            }

            .mic-btn:disabled {
                opacity: 0.35;
                background: none;
                cursor: not-allowed;
            }

            .recording-time {
                color: var(--red);
                font-size: 12px;
                font-variant-numeric: tabular-nums;
            }

            .send-btn {
                display: grid;
                place-items: center;
                width: 32px;
                height: 32px;
                margin-left: auto;
                border-radius: 50%;
                background: var(--text);
                color: var(--bg);
                transition: transform 0.2s var(--ease), opacity 0.15s, background-color 0.15s;
            }

            .send-btn:hover:not(:disabled) {
                transform: scale(1.06);
            }

            .send-btn:active:not(:disabled) {
                transform: scale(0.94);
            }

            .send-btn:disabled {
                opacity: 0.25;
            }

            .scrim {
                display: none;
            }

            @media (max-width: 900px) {
                .sidebar {
                    position: fixed;
                    top: 0;
                    bottom: 0;
                    left: 0;
                    width: min(340px, 88vw);
                    margin-left: 0 !important;
                    transform: translateX(-102%);
                    transition: transform 0.32s var(--ease);
                    box-shadow: var(--shadow-menu);
                    z-index: 40;
                }

                .app.sidebar-open .sidebar {
                    transform: none;
                }

                .scrim {
                    display: block;
                    position: fixed;
                    inset: 0;
                    z-index: 35;
                    background: rgba(0, 0, 0, 0.35);
                    opacity: 0;
                    pointer-events: none;
                    transition: opacity 0.3s var(--ease);
                }

                .app.sidebar-open .scrim {
                    opacity: 1;
                    pointer-events: auto;
                }

                .ghost-btn .label-wide, .composer-hint {
                    display: none;
                }

                .thread {
                    padding: 24px 16px 16px;
                }

                .composer-wrap {
                    padding: 0 12px 12px;
                }
            }

            @media (prefers-reduced-motion: reduce) {
                *, *::before, *::after {
                    animation-duration: 0.01ms !important;
                    animation-iteration-count: 1 !important;
                    transition-duration: 0.01ms !important;
                }
            }
        </style>
    </head>
    <body>
        <div class="app" id="app">
            <aside class="sidebar" id="configPanel" aria-label="Settings">
                <div class="sidebar-head">
                    <div class="brand">
                        <svg class="brand-mark" viewBox="0 0 32 32" aria-hidden="true"><path d="M15.5 0H25a7 7 0 0 1 7 7v9.5H15.5Z" class="mark-bg"></path><path d="M0 15.5h16.5V32H7a7 7 0 0 1-7-7Z" class="mark-bg"></path><path d="M0 16V7a7 7 0 0 1 7-7h9v16Z" fill="#477dfb"></path><path d="M16 16h16v9a7 7 0 0 1-7 7h-9Z" fill="#477dfb"></path><g fill="#fff" font-family="ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif" font-size="10.5" font-weight="700" text-anchor="middle" dominant-baseline="central"><text x="8.5" y="8.5">M</text><text x="23.5" y="8.5">M</text><text x="8.5" y="23.5">S</text><text x="23.5" y="23.5">P</text></g></svg>
                        <h1 class="brand-name">MMSP</h1>
                        <span class="brand-sub">Playground</span>
                    </div>
                    <div class="segmented theme-toggle" id="themeToggle" role="radiogroup" aria-label="Theme">
                        <span class="seg-thumb" aria-hidden="true"></span>
                        <button type="button" role="radio" aria-checked="false" aria-label="Light theme" title="Light" data-theme-choice="light" onclick="setTheme('light')">
                            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="4"></circle><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"></path></svg>
                        </button>
                        <button type="button" role="radio" aria-checked="false" aria-label="Dark theme" title="Dark" data-theme-choice="dark" onclick="setTheme('dark')">
                            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8Z"></path></svg>
                        </button>
                    </div>
                </div>

                <div class="sidebar-scroll">
                    <section class="group">
                        <div class="group-title"><span>Connection</span></div>

                        <div class="field">
                            <div class="field-head">
                                <label class="field-label" for="modelComboboxButton">Model</label>
                                <span>
                                    <span id="listModelsStatus" class="status-text"></span>
                                    <button type="button" id="listModelsButton" class="link-btn" onclick="listModels()">List models</button>
                                </span>
                            </div>
                            <div id="modelCombobox" data-combobox>
                                <input id="modelSelect" type="hidden" value="gpt-6.2-sol" data-combobox-value>
                                <button id="modelComboboxButton" type="button" role="combobox" aria-controls="modelComboboxMenu" aria-expanded="false" class="control combo-button" onclick="toggleCombobox('modelCombobox')" onkeydown="handleComboboxKeydown(event, 'modelCombobox')" data-combobox-button>
                                    <span data-combobox-label>GPT 6.2 Sol</span>
                                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6"></path></svg>
                                </button>
                                <div id="modelComboboxMenu" class="hidden" role="listbox" aria-labelledby="modelComboboxButton" data-combobox-menu onkeydown="handleMenuKeydown(event, 'modelCombobox')">
                                    <div class="menu-search">
                                        <input id="modelFilterInput" type="text" autocomplete="off" spellcheck="false" placeholder="Filter models" aria-label="Filter models" oninput="filterModelOptions()">
                                    </div>
                                    <button type="button" role="option" aria-selected="true" class="combo-option" data-combobox-option data-value="gpt-6.2-sol" data-label="GPT 6.2 Sol" data-description="gpt-6.2-sol" onclick="selectComboboxOption('modelCombobox', this)"><span>GPT 6.2 Sol</span></button>
                                    <button type="button" role="option" aria-selected="false" class="combo-option" data-combobox-option data-value="text-embedding-3-large" data-label="Text Embedding 3 Large" data-description="text-embedding-3-large" onclick="selectComboboxOption('modelCombobox', this)"><span>Text Embedding 3 Large</span></button>
                                    <button type="button" role="option" aria-selected="false" class="combo-option" data-combobox-option data-value="gemini-3.8-flash" data-label="Gemini 3.8 Flash" data-description="gemini-3.8-flash" onclick="selectComboboxOption('modelCombobox', this)"><span>Gemini 3.8 Flash</span></button>
                                    <button type="button" role="option" aria-selected="false" class="combo-option" data-combobox-option data-value="gemini-nano-banana-2.1" data-label="Gemini Nano Banana 2.1" data-description="gemini-nano-banana-2.1" onclick="selectComboboxOption('modelCombobox', this)"><span>Gemini Nano Banana 2.1</span></button>
                                    <button type="button" role="option" aria-selected="false" class="combo-option" data-combobox-option data-value="gemini-3.8-flash-tts" data-label="Gemini 3.8 Flash TTS" data-description="gemini-3.8-flash-tts" onclick="selectComboboxOption('modelCombobox', this)"><span>Gemini 3.8 Flash TTS</span></button>
                                    <button type="button" role="option" aria-selected="false" class="combo-option" data-combobox-option data-value="gemini-embedding-2" data-label="Gemini Embedding 2" data-description="gemini-embedding-2" onclick="selectComboboxOption('modelCombobox', this)"><span>Gemini Embedding 2</span></button>
                                    <button type="button" role="option" aria-selected="false" class="combo-option" data-combobox-option data-value="claude-sonnet-5-5" data-label="Claude Sonnet 5.5" data-description="claude-sonnet-5-5" onclick="selectComboboxOption('modelCombobox', this)"><span>Claude Sonnet 5.5</span></button>
                                    <button type="button" role="option" aria-selected="false" class="combo-option" data-combobox-option data-value="claude-opus-5-5" data-label="Claude Opus 5.5" data-description="claude-opus-5-5" onclick="selectComboboxOption('modelCombobox', this)"><span>Claude Opus 5.5</span></button>
                                    <button type="button" role="option" aria-selected="false" class="combo-option" data-combobox-option data-value="claude-fable-5-1" data-label="Claude Fable 5.1" data-description="claude-fable-5-1" onclick="selectComboboxOption('modelCombobox', this)"><span>Claude Fable 5.1</span></button>
                                    <button type="button" role="option" aria-selected="false" class="combo-option" data-combobox-option data-value="glm-5.3-flash" data-label="GLM 5.3 Flash" data-description="glm-5.3-flash" onclick="selectComboboxOption('modelCombobox', this)"><span>GLM 5.3 Flash</span></button>
                                    <button type="button" role="option" aria-selected="false" class="combo-option" data-combobox-option data-value="kimi-k3.1-pro" data-label="Kimi K3.1 Pro" data-description="kimi-k3.1-pro" onclick="selectComboboxOption('modelCombobox', this)"><span>Kimi K3.1 Pro</span></button>
                                    <button type="button" role="option" aria-selected="false" class="combo-option" data-combobox-option data-value="MiniMax-M3" data-label="MiniMax M3" data-description="MiniMax-M3" onclick="selectComboboxOption('modelCombobox', this)"><span>MiniMax M3</span></button>
                                    <button type="button" role="option" aria-selected="false" class="combo-option" data-combobox-option data-value="deepseek-flash" data-label="DeepSeek Flash" data-description="deepseek-flash" onclick="selectComboboxOption('modelCombobox', this)"><span>DeepSeek Flash</span></button>
                                    <button type="button" role="option" aria-selected="false" class="combo-option" data-combobox-option data-value="__custom__" data-label="Custom model" data-description="Type any model id" onclick="selectComboboxOption('modelCombobox', this)"><span>Custom model</span></button>
                                    <div id="modelFilterEmpty" class="menu-empty hidden">No model matches</div>
                                </div>
                            </div>
                            <p id="listModelsError" class="field-error hidden"></p>
                            <div id="customModelWrapper" class="hidden" style="margin-top: 8px;">
                                <input id="customModelInput" type="text" autocomplete="off" spellcheck="false" placeholder="Model id" class="control code" oninput="updateHeader()">
                            </div>
                        </div>

                        <div class="field">
                            <div class="field-head">
                                <label class="field-label" for="clientTypeComboboxButton">Client type</label>
                            </div>
                            <div id="clientTypeCombobox" data-combobox>
                                <input id="clientTypeSelect" type="hidden" value="" data-combobox-value>
                                <button id="clientTypeComboboxButton" type="button" role="combobox" aria-controls="clientTypeComboboxMenu" aria-expanded="false" class="control combo-button" onclick="toggleCombobox('clientTypeCombobox')" onkeydown="handleComboboxKeydown(event, 'clientTypeCombobox')" data-combobox-button>
                                    <span class="mono" data-combobox-label>Auto</span>
                                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6"></path></svg>
                                </button>
                                <div id="clientTypeComboboxMenu" class="hidden" role="listbox" aria-labelledby="clientTypeComboboxButton" data-combobox-menu onkeydown="handleMenuKeydown(event, 'clientTypeCombobox')"></div>
                            </div>
                        </div>

                        <div class="field">
                            <div class="field-head">
                                <label class="field-label" for="apiKeyInput">API key</label>
                            </div>
                            <div class="input-wrap">
                                <input type="password" id="apiKeyInput" autocomplete="off" spellcheck="false" oninput="handleApiKeyInput()" placeholder="From the environment when empty" class="control">
                                <button type="button" id="apiKeyVisibilityToggle" aria-label="Show API key" title="Show API key" class="input-action" onclick="toggleApiKeyVisibility()">
                                    <svg id="apiKeyVisibilityShowIcon" class="hidden" xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7Z"></path><circle cx="12" cy="12" r="3"></circle></svg>
                                    <svg id="apiKeyVisibilityHideIcon" xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10.7 5.1A10.9 10.9 0 0 1 12 5c6.5 0 10 7 10 7a18.5 18.5 0 0 1-3.3 4.3"></path><path d="M6.6 6.6C3.8 8.4 2 12 2 12s3.5 7 10 7a10.9 10.9 0 0 0 5.4-1.4"></path><path d="M9.9 9.9A3 3 0 0 0 14.1 14.1"></path><path d="M3 3l18 18"></path></svg>
                                </button>
                            </div>
                        </div>

                        <div class="field">
                            <div class="field-head">
                                <label class="field-label" for="baseUrlInput">Base URL</label>
                            </div>
                            <div class="input-wrap">
                                <input type="url" id="baseUrlInput" spellcheck="false" oninput="handleBaseUrlInput()" placeholder="The provider's own endpoint" class="control" style="padding-right: 68px;">
                                <span id="baseUrlDefaultTag" class="input-tag hidden">default</span>
                            </div>
                        </div>

                        <div class="field">
                            <div class="field-head">
                                <label class="field-label" for="extraHeadersInput">Extra headers</label>
                            </div>
                            <textarea id="extraHeadersInput" rows="2" spellcheck="false" placeholder='{"X-Title": "MMSP"}' class="control code" oninput="getExtraHeaders()"></textarea>
                            <p class="field-note">A JSON object, for endpoints that ask for headers of their own.</p>
                        </div>
                    </section>

                    <section class="group">
                        <div class="group-title"><span>Generation</span></div>

                        <div class="field">
                            <div class="field-head">
                                <label class="field-label" for="thinkingLevelComboboxButton">Thinking level</label>
                            </div>
                            <div id="thinkingLevelCombobox" data-combobox>
                                <input id="thinkingLevelSelect" type="hidden" value="" data-combobox-value>
                                <button id="thinkingLevelComboboxButton" type="button" role="combobox" aria-controls="thinkingLevelComboboxMenu" aria-expanded="false" class="control combo-button" disabled onclick="toggleCombobox('thinkingLevelCombobox')" onkeydown="handleComboboxKeydown(event, 'thinkingLevelCombobox')" data-combobox-button>
                                    <span data-combobox-label>Not sent</span>
                                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6"></path></svg>
                                </button>
                                <div id="thinkingLevelComboboxMenu" class="hidden" role="listbox" aria-labelledby="thinkingLevelComboboxButton" data-combobox-menu onkeydown="handleMenuKeydown(event, 'thinkingLevelCombobox')">
                                </div>
                            </div>
                        </div>

                        <div class="field">
                            <div class="field-head">
                                <span class="field-label" id="thinkingSummaryLabel">Thinking summary</span>
                            </div>
                            <div id="thinkingSummaryCombobox" class="segmented" role="radiogroup" aria-labelledby="thinkingSummaryLabel" data-segmented>
                                <input id="thinkingSummaryCheckbox" type="hidden" value="" data-combobox-value>
                                <span class="seg-thumb" aria-hidden="true"></span>
                                <button type="button" role="radio" aria-checked="true" data-combobox-option data-value="" data-label="Default" onclick="selectComboboxOption('thinkingSummaryCombobox', this)">Default</button>
                                <button type="button" role="radio" aria-checked="false" data-combobox-option data-value="true" data-label="On" onclick="selectComboboxOption('thinkingSummaryCombobox', this)">On</button>
                                <button type="button" role="radio" aria-checked="false" data-combobox-option data-value="false" data-label="Off" onclick="selectComboboxOption('thinkingSummaryCombobox', this)">Off</button>
                            </div>
                        </div>

                        <div class="field">
                            <div class="field-head">
                                <span class="field-label" id="toolChoiceLabel">Tool choice</span>
                            </div>
                            <div id="toolChoiceCombobox" class="segmented" role="radiogroup" aria-labelledby="toolChoiceLabel" data-segmented>
                                <input id="toolChoiceSelect" type="hidden" value="" data-combobox-value>
                                <span class="seg-thumb" aria-hidden="true"></span>
                                <button type="button" role="radio" aria-checked="true" data-combobox-option data-value="" data-label="Default" onclick="selectComboboxOption('toolChoiceCombobox', this)">Default</button>
                                <button type="button" role="radio" aria-checked="false" data-combobox-option data-value="auto" data-label="Auto" onclick="selectComboboxOption('toolChoiceCombobox', this)">Auto</button>
                                <button type="button" role="radio" aria-checked="false" data-combobox-option data-value="required" data-label="Required" onclick="selectComboboxOption('toolChoiceCombobox', this)">Required</button>
                                <button type="button" role="radio" aria-checked="false" data-combobox-option data-value="none" data-label="None" onclick="selectComboboxOption('toolChoiceCombobox', this)">None</button>
                            </div>
                        </div>

                        <div class="field">
                            <div class="field-head">
                                <label class="field-label" for="systemPromptInput">System prompt</label>
                            </div>
                            <textarea id="systemPromptInput" rows="3" class="control" placeholder="You are a helpful assistant."></textarea>
                        </div>

                        <div class="field">
                            <div class="field-head">
                                <label class="field-label" for="toolsInput">Tools</label>
                            </div>
                            <textarea id="toolsInput" rows="4" spellcheck="false" placeholder='[{"name": "get_weather", "description": "...", "parameters": {...}}]' class="control code" oninput="validateTools()"></textarea>
                            <p id="toolsError" class="field-error hidden">Not valid JSON. The request goes out without tools.</p>
                        </div>

                        <div class="field">
                            <div class="field-head">
                                <label class="field-label" for="traceIdInput">Trace ID</label>
                            </div>
                            <input type="text" id="traceIdInput" spellcheck="false" placeholder="session_001" class="control">
                            <p class="field-note">Requests with a trace ID are recorded for the tracer.</p>
                        </div>
                    </section>
                </div>
            </aside>
            <div class="scrim" onclick="toggleConfig()"></div>

            <main class="main">
                <header class="topbar">
                    <button type="button" class="icon-btn" onclick="toggleConfig()" aria-label="Toggle settings" title="Settings">
                        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="3"></rect><path d="M9 4v16"></path></svg>
                    </button>
                    <div class="topbar-model">
                        <span id="headerModel">gpt-6.2-sol</span>
                        <span id="headerClientType" class="mono"></span>
                    </div>
                    <div class="topbar-actions">
                        <a href="https://github.com/Prism-Shadow/model-message-stream-protocol" target="_blank" rel="noopener noreferrer" class="ghost-btn" title="GitHub">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 2a10 10 0 0 0-3.16 19.49c.5.09.68-.22.68-.48v-1.7c-2.78.6-3.37-1.34-3.37-1.34-.45-1.16-1.11-1.47-1.11-1.47-.91-.62.07-.61.07-.61 1 .07 1.53 1.03 1.53 1.03.9 1.52 2.34 1.08 2.91.83.09-.65.35-1.08.63-1.33-2.22-.25-4.55-1.11-4.55-4.94 0-1.09.39-1.98 1.03-2.68-.1-.25-.45-1.27.1-2.64 0 0 .84-.27 2.75 1.02a9.6 9.6 0 0 1 5 0c1.91-1.29 2.75-1.02 2.75-1.02.55 1.37.2 2.39.1 2.64.64.7 1.03 1.59 1.03 2.68 0 3.84-2.34 4.68-4.57 4.93.36.31.68.92.68 1.85v2.74c0 .27.18.58.69.48A10 10 0 0 0 12 2Z"></path></svg>
                            <span class="label-wide">GitHub</span>
                        </a>
                        <a href="/tracer/" target="_blank" rel="noopener noreferrer" class="ghost-btn" title="Open Tracer">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 12h4l3-8 4 16 3-8h4"></path></svg>
                            <span class="label-wide">Open Tracer</span>
                        </a>
                        <a href="/server/" target="_blank" rel="noopener noreferrer" class="ghost-btn" title="Open Server">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="2" width="20" height="8" rx="2"></rect><rect x="2" y="14" width="20" height="8" rx="2"></rect><path d="M6 6h.01M6 18h.01"></path></svg>
                            <span class="label-wide">Open Server</span>
                        </a>
                        <button type="button" class="ghost-btn" onclick="clearChat()" title="New chat">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 20h9"></path><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"></path></svg>
                            <span class="label-wide">New chat</span>
                        </button>
                    </div>
                </header>

                <div class="messages" id="messagesContainer">
                    <div class="empty-state" id="emptyState">
                        <h2>Start a conversation</h2>
                        <p>Messages go to <span class="mono" id="emptyStateModel">gpt-6.2-sol</span>, and every stream item shows as it arrives.</p>
                    </div>
                    <div class="thread hidden" id="thread"></div>
                </div>

                <div class="composer-wrap">
                    <div class="composer" id="composer">
                        <div id="imagePreviewContainer" class="previews hidden"></div>
                        <textarea id="messageInput" rows="1" placeholder="Message gpt-6.2-sol" aria-label="Message"></textarea>
                        <div class="composer-bar">
                            <input type="file" id="imageInput" accept="image/*,audio/*" multiple class="hidden" onchange="handleImageSelect(event)">
                            <button type="button" class="icon-btn" onclick="document.getElementById('imageInput').click()" aria-label="Attach images or audio" title="Attach images or audio">
                                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m21.4 11.1-8.8 8.8a5.5 5.5 0 0 1-7.8-7.8l8.8-8.8a3.7 3.7 0 0 1 5.2 5.2l-8.8 8.8a1.8 1.8 0 0 1-2.6-2.6l8.1-8.1"></path></svg>
                            </button>
                            <button type="button" class="icon-btn mic-btn" id="micButton" onclick="toggleRecording()" aria-label="Record audio" title="Record audio">
                                <svg class="mic-idle" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z"></path><path d="M19 10v2a7 7 0 0 1-14 0v-2M12 19v3"></path></svg>
                                <svg class="mic-stop" width="12" height="12" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><rect x="4" y="4" width="16" height="16" rx="3"></rect></svg>
                            </button>
                            <span class="recording-time hidden" id="recordingTime"></span>
                            <span class="composer-hint" id="composerHint">Enter to send, Shift+Enter for a new line</span>
                            <button type="button" class="send-btn" id="sendButton" onclick="sendMessage()" aria-label="Send" title="Send" disabled>
                                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 19V5M5 12l7-7 7 7"></path></svg>
                            </button>
                            <button type="button" class="send-btn hidden" id="stopButton" onclick="stopGeneration()" aria-label="Stop" title="Stop" disabled>
                                <svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><rect x="4" y="4" width="16" height="16" rx="3"></rect></svg>
                            </button>
                        </div>
                    </div>
                </div>
            </main>
        </div>

        <script>
            let isStreaming = false;
            // a conversation's id, which the server also sends as its prompt cache session; randomUUID exists
            // only in a secure context, so a page served over plain HTTP builds the UUID from getRandomValues
            function newSessionId() {
                if (crypto.randomUUID) {
                    return crypto.randomUUID();
                }
                const bytes = crypto.getRandomValues(new Uint8Array(16));
                bytes[6] = (bytes[6] & 0x0f) | 0x40;
                bytes[8] = (bytes[8] & 0x3f) | 0x80;
                const hex = Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('');
                return [hex.slice(0, 8), hex.slice(8, 12), hex.slice(12, 16), hex.slice(16, 20), hex.slice(20)].join('-');
            }
            let sessionId = newSessionId();
            // the entry (model id, client type, base URL) the conversation on screen was started with; null before the first message
            let conversationEntry = null;
            let selectedImages = [];
            // audio files to send as the message's inline data, for a transcription model
            let selectedAudio = [];
            // the microphone's recording under way, and the clip it is turned into once it stops
            let recorder = null;
            let clipEncoding = null;
            // the latest look-up of the key an empty key field sends
            let keySourceTimer = null;
            let keySourceTicket = 0;
            let lastMessageTimestamp = null;
            let currentAbortController = null;

            const ICONS = {
                sparkle: '<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 2c.4 4.6 2.4 7.4 10 10-7.6 2.6-9.6 5.4-10 10-.4-4.6-2.4-7.4-10-10 7.6-2.6 9.6-5.4 10-10Z"></path></svg>',
                chevron: '<svg class="chevron" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6"></path></svg>',
                tool: '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14.7 6.3a4 4 0 0 0 5 5L22 14l-8 8-2.3-2.3a4 4 0 0 0-5-5L2 10l8-8Z"></path></svg>',
                copy: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="9" y="9" width="12" height="12" rx="2"></rect><path d="M5 15H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1"></path></svg>',
                check: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 6 9 17l-5-5"></path></svg>',
                audio: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M11 5 6 9H2v6h4l5 4V5Z"></path><path d="M15.5 8.5a5 5 0 0 1 0 7M19 5a10 10 0 0 1 0 14"></path></svg>',
                close: '<svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12"></path></svg>',
                stop: '<svg width="10" height="10" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><rect x="4" y="4" width="16" height="16" rx="3"></rect></svg>'
            };

            function escapeHtml(text) {
                const div = document.createElement('div');
                div.textContent = text;
                return div.innerHTML;
            }

            function formatTimestamp(ms) {
                if (!ms) return '';
                const d = new Date(ms);
                const pad = n => n.toString().padStart(2, '0');
                return `${d.getFullYear()}-${pad(d.getMonth()+1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
            }

            function formatClock(ms) {
                if (!ms) return '';
                const d = new Date(ms);
                const pad = n => n.toString().padStart(2, '0');
                return `${pad(d.getHours())}:${pad(d.getMinutes())}`;
            }

            function formatDuration(ms) {
                if (ms < 1000) return `${Math.round(ms)} ms`;
                if (ms < 60000) return `${(ms / 1000).toFixed(ms < 10000 ? 2 : 1)} s`;
                return `${Math.floor(ms / 60000)} min ${Math.round((ms % 60000) / 1000)} s`;
            }

            function formatCount(n) {
                return Number(n).toLocaleString('en-US');
            }

            // the tokens of a usage bucket; tool calls are not tokens
            function bucketTokens(counts) {
                return counts ? counts.text + counts.image + counts.video + counts.audio : 0;
            }

            // the token modalities of a usage bucket that holds media, as "text 130, image 1,120"
            function bucketModalities(counts) {
                if (!counts || (!counts.image && !counts.video && !counts.audio)) return '';
                return ['text', 'image', 'video', 'audio']
                    .filter(modality => counts[modality])
                    .map(modality => `${modality} ${formatCount(counts[modality])}`)
                    .join(', ');
            }

            const AUDIO_MIME_TYPES = ['audio/wav', 'audio/x-wav', 'audio/mpeg', 'audio/mp3', 'audio/ogg', 'audio/webm', 'audio/flac', 'audio/aac', 'audio/mp4'];

            function isAudioMimeType(mimeType) {
                const value = (mimeType || '').toLowerCase();
                return !value || value === 'application/octet-stream' || value.startsWith('audio/');
            }

            function base64ToBytes(base64) {
                const binary = atob(base64);
                const bytes = new Uint8Array(binary.length);
                for (let i = 0; i < binary.length; i++) {
                    bytes[i] = binary.charCodeAt(i);
                }
                return bytes;
            }

            function bytesToBase64(bytes) {
                let binary = '';
                const chunkSize = 0x8000;
                for (let i = 0; i < bytes.length; i += chunkSize) {
                    binary += String.fromCharCode(...bytes.subarray(i, i + chunkSize));
                }
                return btoa(binary);
            }

            function concatBase64Chunks(chunks) {
                const parts = chunks.map(base64ToBytes);
                const bytes = new Uint8Array(parts.reduce((total, part) => total + part.length, 0));
                let offset = 0;
                for (const part of parts) {
                    bytes.set(part, offset);
                    offset += part.length;
                }
                return bytes;
            }

            function pcmFormatFromMimeType(mimeType) {
                // Gemini TTS labels its raw PCM as "audio/l16; rate=24000; channels=1"
                const params = {};
                for (const parameter of (mimeType || '').split(';').slice(1)) {
                    const [key, value] = parameter.split('=');
                    params[key.trim()] = Number(value);
                }
                return { sampleRate: params.rate || 24000, channels: params.channels || 1 };
            }

            function pcmBytesToWavDataUrl(pcmBytes, sampleRate = 24000, channels = 1, bitsPerSample = 16) {
                const header = new ArrayBuffer(44);
                const view = new DataView(header);
                const byteRate = sampleRate * channels * bitsPerSample / 8;
                const blockAlign = channels * bitsPerSample / 8;

                const writeString = (offset, value) => {
                    for (let i = 0; i < value.length; i++) {
                        view.setUint8(offset + i, value.charCodeAt(i));
                    }
                };

                writeString(0, 'RIFF');
                view.setUint32(4, 36 + pcmBytes.length, true);
                writeString(8, 'WAVE');
                writeString(12, 'fmt ');
                view.setUint32(16, 16, true);
                view.setUint16(20, 1, true);
                view.setUint16(22, channels, true);
                view.setUint32(24, sampleRate, true);
                view.setUint32(28, byteRate, true);
                view.setUint16(32, blockAlign, true);
                view.setUint16(34, bitsPerSample, true);
                writeString(36, 'data');
                view.setUint32(40, pcmBytes.length, true);

                const wavBytes = new Uint8Array(44 + pcmBytes.length);
                wavBytes.set(new Uint8Array(header), 0);
                wavBytes.set(pcmBytes, 44);
                return `data:audio/wav;base64,${bytesToBase64(wavBytes)}`;
            }

            function renderAudioPlayer(mimeType, chunks) {
                const bytes = concatBase64Chunks(chunks);
                if (AUDIO_MIME_TYPES.includes(mimeType)) {
                    return `${ICONS.audio}<audio controls preload="metadata"><source src="data:${mimeType};base64,${bytesToBase64(bytes)}" type="${mimeType}"></audio>`;
                }

                const format = pcmFormatFromMimeType(mimeType);
                const wavDataUrl = pcmBytesToWavDataUrl(bytes, format.sampleRate, format.channels);
                return `${ICONS.audio}<audio controls preload="metadata"><source src="${wavDataUrl}" type="audio/wav"></audio>`;
            }

            function audioProgressLabel(audioStream) {
                if (AUDIO_MIME_TYPES.includes(audioStream.mimeType)) {
                    return `Receiving audio, ${Math.round(audioStream.bytes / 1024)} KB`;
                }

                // raw PCM carries no duration, so 16-bit samples turn the byte count into seconds
                const format = pcmFormatFromMimeType(audioStream.mimeType);
                const seconds = audioStream.bytes / (format.sampleRate * format.channels * 2);
                if (audioStream.live) {
                    return 'Playing audio, ' + seconds.toFixed(1) + ' s received';
                }
                return `Receiving audio, ${seconds.toFixed(1)} s`;
            }

            // Raw PCM plays as it streams: every fragment holds whole 16-bit frames (MMSP-RFC-0002
            // §3.4), so each one is decoded and scheduled right behind the one before it. Any other
            // format plays once the clip is whole.
            let liveAudioContext = null;
            let liveAudioStream = null;

            function isPcmMimeType(mimeType) {
                return mimeType.startsWith('audio/l16') || mimeType.startsWith('audio/pcm');
            }

            function playPcmChunk(audioStream, base64Data) {
                const AudioContextClass = window.AudioContext || window.webkitAudioContext;
                if (!AudioContextClass || audioStream.stopped) {
                    return;
                }
                if (!liveAudioContext) {
                    liveAudioContext = new AudioContextClass();
                }
                if (liveAudioContext.state === 'suspended') {
                    liveAudioContext.resume().catch(() => {});
                }
                // a newer answer's speech takes over from one still playing
                if (liveAudioStream && liveAudioStream !== audioStream) {
                    stopLiveAudio(liveAudioStream);
                }
                liveAudioStream = audioStream;

                const format = pcmFormatFromMimeType(audioStream.mimeType);
                const bytes = base64ToBytes(base64Data);
                const frames = Math.floor(bytes.length / (2 * format.channels));
                if (frames === 0) {
                    return;
                }
                const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
                const buffer = liveAudioContext.createBuffer(format.channels, frames, format.sampleRate);
                for (let channel = 0; channel < format.channels; channel++) {
                    const samples = buffer.getChannelData(channel);
                    for (let frame = 0; frame < frames; frame++) {
                        samples[frame] = view.getInt16((frame * format.channels + channel) * 2, true) / 32768;
                    }
                }

                const source = liveAudioContext.createBufferSource();
                source.buffer = buffer;
                source.connect(liveAudioContext.destination);
                // a short lead lets the first chunk start whole, and a pause in the stream never
                // schedules a chunk in the past
                const startAt = Math.max(liveAudioContext.currentTime + 0.05, audioStream.playhead);
                source.start(startAt);
                audioStream.playhead = startAt + buffer.duration;
                audioStream.sources.add(source);
                source.onended = () => {
                    audioStream.sources.delete(source);
                    if (audioStream.sources.size === 0 && audioStream.finalized) {
                        showAudioPlayer(audioStream);
                    }
                };
            }

            function stopLiveAudio(audioStream) {
                audioStream.stopped = true;
                for (const source of audioStream.sources) {
                    source.onended = null;
                    source.stop();
                }
                audioStream.sources.clear();
                if (liveAudioStream === audioStream) {
                    liveAudioStream = null;
                }
                if (audioStream.finalized) {
                    showAudioPlayer(audioStream);
                } else if (audioStream.container) {
                    const stop = audioStream.container.querySelector('.audio-stop');
                    if (stop) {
                        stop.remove();
                    }
                    audioStream.live = false;
                    audioStream.container.querySelector('span').textContent = audioProgressLabel(audioStream);
                }
            }

            function appendAudioChunk(contentDiv, item, audioStream) {
                if (!audioStream.container) {
                    audioStream.mimeType = (item.mime_type || '').toLowerCase();
                    audioStream.container = document.createElement('div');
                    audioStream.container.className = 'audio-box';
                    audioStream.container.innerHTML = `${ICONS.audio}<span class="shimmer"></span>`;
                    if (isPcmMimeType(audioStream.mimeType)) {
                        audioStream.live = true;
                        const stop = document.createElement('button');
                        stop.type = 'button';
                        stop.className = 'icon-btn audio-stop';
                        stop.setAttribute('aria-label', 'Stop the audio');
                        stop.title = 'Stop the audio';
                        stop.innerHTML = ICONS.stop;
                        stop.onclick = () => stopLiveAudio(audioStream);
                        audioStream.container.appendChild(stop);
                    }
                    contentDiv.appendChild(audioStream.container);
                }

                audioStream.chunks.push(item.data);
                audioStream.bytes += Math.floor(item.data.length * 3 / 4);
                audioStream.container.querySelector('span').textContent = audioProgressLabel(audioStream);
                if (audioStream.live) {
                    playPcmChunk(audioStream, item.data);
                }
            }

            function finalizeAudioStream(audioStream, autoplay = false) {
                if (audioStream.finalized || !audioStream.container) {
                    return;
                }

                audioStream.finalized = true;
                // speech still playing as it streamed keeps its stop button, and becomes a player to
                // replay it once it has played out
                if (audioStream.sources.size > 0) {
                    return;
                }
                showAudioPlayer(audioStream, autoplay && !audioStream.live && !audioStream.stopped);
            }

            function showAudioPlayer(audioStream, autoplay = false) {
                if (audioStream.shown) {
                    return;
                }
                audioStream.shown = true;
                audioStream.container.innerHTML = renderAudioPlayer(audioStream.mimeType, audioStream.chunks);
                if (autoplay) {
                    // a browser that blocks autoplay leaves the player sitting there ready to press
                    audioStream.container.querySelector('audio').play().catch(() => {});
                }
            }

            function renderInlineData(item) {
                const mimeType = (item.mime_type || '').toLowerCase();
                if (mimeType.startsWith('image/')) {
                    return `<figure class="media"><img src="data:${mimeType || 'image/png'};base64,${item.data}" alt="Generated image"></figure>`;
                }
                if (mimeType.startsWith('video/')) {
                    return `<figure class="media"><video controls preload="metadata" src="data:${mimeType};base64,${item.data}"></video></figure>`;
                }

                return `<div class="inline-data">Inline data: ${escapeHtml(item.mime_type || 'application/octet-stream')}</div>`;
            }

            function renderEmbedding(item) {
                const values = Array.isArray(item.embedding) ? item.embedding.slice(0, 5) : [];
                const size = Array.isArray(item.embedding) ? item.embedding.length : 0;
                const preview = escapeHtml(`[${values.join(', ')}${size > values.length ? ', …' : ''}]`);
                return `<div class="embedding-content"><div class="embedding-head"><span>Embedding</span><span class="mono">${formatCount(size)} dimensions</span></div><code>${preview}</code></div>`;
            }

            function renderWebtool(item) {
                const pages = Array.isArray(item.webdata) ? item.webdata : [];
                const count = pages.length === 1 ? '1 page' : `${formatCount(pages.length)} pages`;
                const list = pages.map((page) => {
                    const url = String(page.url || '');
                    const title = escapeHtml(page.title || url);
                    const link = url.startsWith('http://') || url.startsWith('https://')
                        ? `<a class="web-title" href="${escapeHtml(url).replace(/"/g, '&quot;')}" target="_blank" rel="noopener noreferrer">${title}</a>`
                        : `<span class="web-title">${title}</span>`;
                    const text = page.content ? `<div class="web-text">${escapeHtml(page.content)}</div>` : '';
                    return `<li>${link}<span class="web-url">${escapeHtml(url)}</span>${text}</li>`;
                }).join('');
                return `<div class="web-tool"><div class="web-tool-head"><span>Web</span><span class="mono">${count}</span></div>${list ? `<ol class="web-pages">${list}</ol>` : ''}</div>`;
            }

            // Every stream item gets the element its kind reads best in; the stream loop only feeds it text.
            function openStreamItem(contentDiv, kind, started = performance.now()) {
                const item = { kind, text: '', name: '', started, root: null, container: null };
                if (kind === 'thinking') {
                    item.root = document.createElement('div');
                    item.root.className = 'thinking open';
                    item.root.innerHTML = `<button type="button" class="thinking-head" onclick="toggleThinking(this)" aria-expanded="true">${ICONS.sparkle}<span class="thinking-label shimmer">Thinking</span>${ICONS.chevron}</button><div class="thinking-body"><div class="thinking-inner"><div class="thinking-text"></div></div></div>`;
                    item.container = item.root.querySelector('.thinking-text');
                } else if (kind === 'tool_call') {
                    item.root = document.createElement('div');
                    item.root.className = 'tool';
                    item.root.innerHTML = `<div class="tool-head"><span class="tool-icon">${ICONS.tool}</span><span class="tool-name"></span><span class="tool-state shimmer">Calling</span></div><pre class="tool-args"></pre>`;
                    item.container = item.root.querySelector('.tool-args');
                } else {
                    item.root = document.createElement('div');
                    item.root.className = 'text-content';
                    item.container = item.root;
                }
                contentDiv.appendChild(item.root);
                return item;
            }

            function finishStreamItem(item) {
                if (!item) {
                    return;
                }
                if (item.kind === 'thinking') {
                    // a thinking item that carries only a signature has nothing to show
                    if (!item.text.trim()) {
                        item.root.remove();
                        return;
                    }
                    const label = item.root.querySelector('.thinking-label');
                    label.classList.remove('shimmer');
                    label.textContent = `Thought for ${formatDuration(performance.now() - item.started)}`;
                    // the answer matters more once it starts; the thinking stays one click away
                    setThinkingOpen(item.root, false);
                } else if (item.kind === 'tool_call') {
                    const state = item.root.querySelector('.tool-state');
                    state.classList.remove('shimmer');
                    state.textContent = 'Tool call';
                }
            }

            function setThinkingOpen(root, open) {
                root.classList.toggle('open', open);
                root.querySelector('.thinking-head').setAttribute('aria-expanded', open ? 'true' : 'false');
            }

            function toggleThinking(button) {
                const root = button.closest('.thinking');
                setThinkingOpen(root, !root.classList.contains('open'));
            }

            // summaries title their paragraphs in **bold**, the only markdown worth reading here
            function renderThinking(text) {
                return escapeHtml(text.trim()).replace(/\\*\\*(.+?)\\*\\*/g, '<strong>$1</strong>');
            }

            function addImageFiles(files) {
                const maxFileSize = 10 * 1024 * 1024;
                const allowedTypes = ['image/jpeg', 'image/jpg', 'image/png', 'image/gif', 'image/webp'];

                Array.from(files).forEach(file => {
                    const isAudio = file.type.startsWith('audio/');
                    if (!isAudio && !allowedTypes.includes(file.type)) {
                        alert(`File "${file.name}" is neither an image (JPEG, PNG, GIF or WebP) nor audio.`);
                        return;
                    }

                    if (file.size > maxFileSize) {
                        alert(`File "${file.name}" is too large. Maximum file size is 10MB.`);
                        return;
                    }

                    const reader = new FileReader();
                    reader.onload = function(e) {
                        const base64Data = e.target.result;
                        if (typeof base64Data !== 'string') return;
                        if (isAudio) {
                            // the data URL's payload, which the server decodes into the item's bytes
                            selectedAudio.push({ name: file.name, mimeType: file.type, data: base64Data.slice(base64Data.indexOf(',') + 1) });
                        } else if (base64Data.startsWith('data:image/')) {
                            selectedImages.push(base64Data);
                        }
                        updateImagePreview();
                    };
                    reader.readAsDataURL(file);
                });
            }

            function handleImageSelect(event) {
                const files = event.target.files;
                if (!files || files.length === 0) return;
                addImageFiles(files);
                event.target.value = '';
            }

            function updateImagePreview() {
                const container = document.getElementById('imagePreviewContainer');
                updateSendState();
                if (selectedImages.length === 0 && selectedAudio.length === 0) {
                    container.classList.add('hidden');
                    container.innerHTML = '';
                    return;
                }

                container.classList.remove('hidden');
                container.innerHTML = selectedImages.map((img, idx) => `
                    <div class="preview">
                        <img src="${img}" alt="Attached image ${idx + 1}">
                        <button type="button" onclick="removeImage(${idx})" aria-label="Remove image ${idx + 1}">${ICONS.close}</button>
                    </div>
                `).join('') + selectedAudio.map((audio, idx) => `
                    <div class="preview preview-audio" title="${escapeHtml(audio.name).replace(/"/g, '&quot;')}">
                        ${ICONS.audio}<span>${escapeHtml(audio.name)}</span>
                        <button type="button" onclick="removeAudio(${idx})" aria-label="Remove audio ${idx + 1}">${ICONS.close}</button>
                    </div>
                `).join('');
            }

            function removeImage(idx) {
                selectedImages.splice(idx, 1);
                updateImagePreview();
            }

            function removeAudio(idx) {
                selectedAudio.splice(idx, 1);
                updateImagePreview();
            }

            // A recording is attached as a WAV clip of 16 kHz mono 16-bit PCM, whatever the browser's
            // recorder writes (WebM in Chrome, Ogg in Firefox, MP4 in Safari): every speech recognition
            // endpoint takes WAV, and DeepSeek's takes nothing else a recorder writes but Ogg Opus.
            const RECORDING_RATE = 16000;
            // within the 10 MB an attached file may take
            const RECORDING_LIMIT_MS = 5 * 60 * 1000;

            async function toggleRecording() {
                if (recorder) {
                    await stopRecording();
                    return;
                }
                const button = document.getElementById('micButton');
                // a second click while the browser asks for the microphone starts no second recording
                button.disabled = true;
                let stream;
                try {
                    stream = await navigator.mediaDevices.getUserMedia({ audio: true });
                } catch (error) {
                    alert(`The microphone is not available: ${error.message || error.name}`);
                    return;
                } finally {
                    button.disabled = false;
                }
                const mediaRecorder = new MediaRecorder(stream);
                const chunks = [];
                mediaRecorder.ondataavailable = (event) => {
                    if (event.data.size > 0) {
                        chunks.push(event.data);
                    }
                };
                mediaRecorder.start();
                recorder = { mediaRecorder, stream, chunks, started: performance.now(), timer: setInterval(updateRecordingState, 200) };
                updateRecordingState();
            }

            function stopRecording() {
                if (!recorder) {
                    return clipEncoding;
                }
                const { mediaRecorder, stream, chunks, started, timer } = recorder;
                recorder = null;
                clearInterval(timer);
                const name = `Recording ${formatRecordingTime(performance.now() - started)}.wav`;
                const stopped = mediaRecorder.state === 'inactive' ? Promise.resolve() : new Promise((resolve) => {
                    mediaRecorder.onstop = resolve;
                    mediaRecorder.stop();
                });
                stream.getTracks().forEach((track) => track.stop());
                clipEncoding = stopped
                    .then(() => new Blob(chunks, { type: mediaRecorder.mimeType }).arrayBuffer())
                    .then(encodeWav)
                    .then((data) => {
                        selectedAudio.push({ name, mimeType: 'audio/wav', data });
                    })
                    .catch((error) => alert(`The recording could not be read: ${error.message || error.name}`))
                    .finally(() => {
                        clipEncoding = null;
                        updateImagePreview();
                    });
                updateRecordingState();
                return clipEncoding;
            }

            function updateRecordingState() {
                const button = document.getElementById('micButton');
                const time = document.getElementById('recordingTime');
                const label = recorder ? 'Stop recording' : 'Record audio';
                button.classList.toggle('recording', Boolean(recorder));
                button.setAttribute('aria-label', label);
                button.title = label;
                time.classList.toggle('hidden', !recorder);
                if (recorder) {
                    const elapsed = performance.now() - recorder.started;
                    time.textContent = formatRecordingTime(elapsed);
                    if (elapsed >= RECORDING_LIMIT_MS) {
                        stopRecording();
                    }
                }
                updateSendState();
            }

            function formatRecordingTime(ms) {
                const seconds = Math.floor(ms / 1000);
                return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
            }

            // decoding at 16 kHz resamples the recording, and its channels are averaged into one
            async function encodeWav(encoded) {
                const OfflineContext = window.OfflineAudioContext || window.webkitOfflineAudioContext;
                const decoded = await new OfflineContext(1, 1, RECORDING_RATE).decodeAudioData(encoded);
                const frames = decoded.length;
                const view = new DataView(new ArrayBuffer(44 + frames * 2));
                [['RIFF', 0], ['WAVE', 8], ['fmt ', 12], ['data', 36]].forEach(([tag, offset]) => {
                    for (let i = 0; i < 4; i++) {
                        view.setUint8(offset + i, tag.charCodeAt(i));
                    }
                });
                view.setUint32(4, 36 + frames * 2, true);
                // the fmt chunk: 16 bytes long, PCM, one channel, the rate, bytes a second, bytes a frame, bits a sample
                view.setUint32(16, 16, true);
                view.setUint16(20, 1, true);
                view.setUint16(22, 1, true);
                view.setUint32(24, RECORDING_RATE, true);
                view.setUint32(28, RECORDING_RATE * 2, true);
                view.setUint16(32, 2, true);
                view.setUint16(34, 16, true);
                view.setUint32(40, frames * 2, true);
                const channels = Array.from({ length: decoded.numberOfChannels }, (_, channel) => decoded.getChannelData(channel));
                for (let frame = 0; frame < frames; frame++) {
                    let sample = 0;
                    channels.forEach((data) => {
                        sample += data[frame];
                    });
                    sample = Math.max(-1, Math.min(1, sample / channels.length));
                    view.setInt16(44 + frame * 2, Math.round(sample * 32767), true);
                }
                return bytesToBase64(new Uint8Array(view.buffer));
            }

            function isNarrowScreen() {
                return window.matchMedia('(max-width: 900px)').matches;
            }

            function toggleConfig() {
                const app = document.getElementById('app');
                if (isNarrowScreen()) {
                    app.classList.toggle('sidebar-open');
                } else {
                    app.classList.toggle('sidebar-collapsed');
                }
                requestAnimationFrame(updateAllSegmentThumbs);
            }

            function setTheme(theme) {
                document.documentElement.dataset.theme = theme;
                try {
                    localStorage.setItem('mmsp.playground.theme', theme);
                } catch (error) {
                    // a browser that refuses storage keeps the choice for this page only
                }
                updateThemeToggle();
            }

            function updateThemeToggle() {
                const stored = document.documentElement.dataset.theme;
                const theme = stored || (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
                document.querySelectorAll('#themeToggle [data-theme-choice]').forEach((button) => {
                    button.setAttribute('aria-checked', button.dataset.themeChoice === theme ? 'true' : 'false');
                });
                updateSegmentThumb(document.getElementById('themeToggle'));
            }

            // the thumb glides under the checked segment of a segmented control
            function updateSegmentThumb(root) {
                const thumb = root && root.querySelector('.seg-thumb');
                const checked = root && root.querySelector('[aria-checked="true"]');
                if (!thumb || !checked || !checked.offsetWidth) {
                    return;
                }
                thumb.style.width = checked.offsetWidth + 'px';
                thumb.style.transform = `translateX(${checked.offsetLeft}px)`;
            }

            function updateAllSegmentThumbs() {
                document.querySelectorAll('.segmented').forEach(updateSegmentThumb);
            }

            function closeCombobox(comboboxId) {
                const root = document.getElementById(comboboxId);
                if (!root) {
                    return;
                }
                const menu = root.querySelector('[data-combobox-menu]');
                const button = root.querySelector('[data-combobox-button]');
                if (!menu || !button) {
                    return;
                }
                menu.classList.add('hidden');
                button.setAttribute('aria-expanded', 'false');
            }

            function closeComboboxes(exceptId) {
                document.querySelectorAll('[data-combobox]').forEach((root) => {
                    if (root.id !== exceptId) {
                        closeCombobox(root.id);
                    }
                });
            }

            function visibleOptions(menu) {
                return Array.from(menu.querySelectorAll('[data-combobox-option]')).filter((option) => !option.classList.contains('hidden'));
            }

            function toggleCombobox(comboboxId) {
                const root = document.getElementById(comboboxId);
                const menu = root.querySelector('[data-combobox-menu]');
                const isOpen = !menu.classList.contains('hidden');
                closeComboboxes(comboboxId);
                if (isOpen) {
                    closeCombobox(comboboxId);
                    return;
                }
                menu.classList.remove('hidden');
                root.querySelector('[data-combobox-button]').setAttribute('aria-expanded', 'true');
                if (comboboxId === 'modelCombobox') {
                    loadRegistryModels();
                }

                const filter = menu.querySelector('.menu-search input');
                if (filter) {
                    filter.value = '';
                    filterModelOptions();
                    filter.focus();
                }
                const selected = menu.querySelector('[data-combobox-option][aria-selected="true"]');
                if (selected) {
                    selected.scrollIntoView({ block: 'nearest' });
                    if (!filter) {
                        selected.focus();
                    }
                }
            }

            function selectComboboxOption(comboboxId, option) {
                const root = document.getElementById(comboboxId);
                root.querySelector('[data-combobox-value]').value = option.dataset.value || '';
                const label = root.querySelector('[data-combobox-label]');
                if (label) {
                    label.textContent = option.dataset.label || 'Default';
                }

                root.querySelectorAll('[data-combobox-option]').forEach((item) => {
                    const isSelected = item === option;
                    item.setAttribute(item.getAttribute('role') === 'radio' ? 'aria-checked' : 'aria-selected', isSelected ? 'true' : 'false');
                });
                updateSegmentThumb(root.classList.contains('segmented') ? root : null);

                const wasOpen = root.querySelector('[data-combobox-button][aria-expanded="true"]');
                closeCombobox(comboboxId);
                if (wasOpen) {
                    wasOpen.focus();
                }
                if (comboboxId === 'modelCombobox') {
                    handleModelSelectChange();
                } else if (comboboxId === 'clientTypeCombobox' && !settingClientType) {
                    handleClientTypeChange();
                }

                updateHeader();
                saveConfig();
            }

            function handleComboboxKeydown(event, comboboxId) {
                if (event.key === 'Enter' || event.key === ' ' || event.key === 'ArrowDown') {
                    event.preventDefault();
                    toggleCombobox(comboboxId);
                } else if (event.key === 'Escape') {
                    closeCombobox(comboboxId);
                }
            }

            // arrows walk the open menu, Escape hands focus back to its button
            function handleMenuKeydown(event, comboboxId) {
                const root = document.getElementById(comboboxId);
                const menu = root.querySelector('[data-combobox-menu]');
                const options = visibleOptions(menu);
                const index = options.indexOf(document.activeElement);
                if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
                    event.preventDefault();
                    const step = event.key === 'ArrowDown' ? 1 : -1;
                    const next = index < 0 ? (step > 0 ? 0 : options.length - 1) : Math.min(Math.max(index + step, 0), options.length - 1);
                    if (options[next]) {
                        options[next].focus();
                    }
                } else if (event.key === 'Enter' && index < 0 && options.length) {
                    event.preventDefault();
                    selectComboboxOption(comboboxId, options[0]);
                } else if (event.key === 'Escape') {
                    event.preventDefault();
                    closeCombobox(comboboxId);
                    root.querySelector('[data-combobox-button]').focus();
                }
            }

            function filterModelOptions() {
                const input = document.getElementById('modelFilterInput');
                const query = input.value.trim().toLowerCase();
                let shown = 0;
                document.querySelectorAll('#modelComboboxMenu [data-combobox-option]').forEach((option) => {
                    const text = `${option.dataset.label} ${option.dataset.value} ${option.dataset.description}`.toLowerCase();
                    const match = !query || option.dataset.value === '__custom__' || text.includes(query);
                    option.classList.toggle('hidden', !match);
                    if (match && option.dataset.value !== '__custom__') {
                        shown += 1;
                    }
                });
                document.getElementById('modelFilterEmpty').classList.toggle('hidden', shown > 0);
            }

            document.addEventListener('click', (event) => {
                const target = event.target;
                if (!(target instanceof Element)) {
                    return;
                }
                if (!target.closest('[data-combobox]')) {
                    closeComboboxes();
                }
            });

            // the client types, their model families, and the endpoint each type reaches when no base
            // URL is given (the environment's or the vendor's own), as the server knows them
            const PLAYGROUND = __PLAYGROUND_DEFAULTS__;
            // the base URL the field was last filled with, which counts as no base URL at all
            let filledBaseUrl = '';
            // set while the page picks a client type itself, which is not the user changing it
            let settingClientType = false;

            const CLIENT_TYPE_DESCRIPTIONS = {
                'openai-official': 'OpenAI',
                'anthropic-official': 'Anthropic',
                'google-official': 'Google Gemini',
                'zai-official': 'Z.AI',
                'moonshot-official': 'Moonshot',
                'deepseek-official': 'DeepSeek',
                'minimax-official': 'MiniMax',
                'jina-webtool': 'Jina Reader and Search',
                'openai-responses': 'OpenAI Responses',
                'openai-chat': 'OpenAI Chat Completions',
                'openai-chat-vllm-adapter': 'Chat Completions on vLLM',
                'openai-embedding': 'OpenAI Embeddings',
                'openai-image': 'OpenAI Images',
                'openai-speech': 'OpenAI Speech',
                'openai-transcription': 'OpenAI Transcriptions',
                'ant-messages': 'Anthropic Messages',
                'google-genai': 'Google generateContent',
                'deepseek-webtool': 'DeepSeek Search and Fetch',
                'deepseek-speech': 'DeepSeek Text to Speech',
                'deepseek-transcription': 'DeepSeek Speech to Text',
                'dashscope-video': 'DashScope Video Synthesis',
                'mmsp': 'MMSP server'
            };

            function clientTypeOption(value, label, description) {
                const option = document.createElement('button');
                option.type = 'button';
                option.setAttribute('role', 'option');
                option.setAttribute('aria-selected', 'false');
                option.className = 'combo-option';
                option.setAttribute('data-combobox-option', '');
                option.dataset.value = value;
                option.dataset.label = label;
                option.dataset.description = description;
                const text = document.createElement('span');
                text.textContent = label;
                if (value) {
                    text.className = 'mono';
                }
                option.appendChild(text);
                option.onclick = () => selectComboboxOption('clientTypeCombobox', option);
                return option;
            }

            function populateClientTypes() {
                const menu = document.getElementById('clientTypeComboboxMenu');
                menu.appendChild(clientTypeOption('', 'Auto', 'The official client the model id names'));
                [['Official: the vendor’s own API', PLAYGROUND.official], ['Compatible: any endpoint serving the protocol', PLAYGROUND.compatible]].forEach(([title, types]) => {
                    const header = document.createElement('div');
                    header.className = 'menu-heading';
                    header.textContent = title;
                    menu.appendChild(header);
                    types.forEach((type) => menu.appendChild(clientTypeOption(type, type, CLIENT_TYPE_DESCRIPTIONS[type] || '')));
                });
                selectComboboxOption('clientTypeCombobox', menu.querySelector('[data-combobox-option]'));
            }

            function setClientType(value) {
                const option = document.querySelector('#clientTypeComboboxMenu [data-combobox-option][data-value="' + value + '"]')
                    || document.querySelector('#clientTypeComboboxMenu [data-combobox-option][data-value=""]');
                settingClientType = true;
                try {
                    selectComboboxOption('clientTypeCombobox', option);
                } finally {
                    settingClientType = false;
                }
            }

            function familyClientType(model) {
                const lowered = (model || '').toLowerCase();
                const family = PLAYGROUND.families.find(([prefix]) => lowered.startsWith(prefix));
                return family ? family[1] : '';
            }

            function endpointHost(url) {
                try { return new URL(url).host; } catch (error) { return url; }
            }

            // an entry is a model id, a client type and a base URL; entries alike in all three are one, whatever key each was listed with
            function entryKey(modelId, clientType, baseUrl) {
                const type = clientType || familyClientType(modelId);
                return JSON.stringify([modelId, type, baseUrl || PLAYGROUND.baseUrls[type] || '']);
            }

            function optionEntryKey(option) {
                return entryKey(option.dataset.value, option.dataset.clientType || '', option.dataset.baseUrl || '');
            }

            function selectedModelOption() {
                const modelSelect = document.getElementById('modelSelect');
                if (modelSelect.value === '__custom__') {
                    return null;
                }
                // the selected element, not the first with that id: two entries may share a model id
                return document.querySelector('#modelComboboxMenu [data-combobox-option][aria-selected="true"]');
            }

            function getSelectedClientType() {
                return document.getElementById('clientTypeSelect').value;
            }

            // the client the request will reach: the one chosen, else the one the model id names
            function effectiveClientType() {
                return getSelectedClientType() || familyClientType(getSelectedModel());
            }

            function updateBaseUrlTag() {
                const value = document.getElementById('baseUrlInput').value.trim();
                document.getElementById('baseUrlDefaultTag').classList.toggle('hidden', !value || value !== filledBaseUrl);
            }

            function fillBaseUrl(value) {
                document.getElementById('baseUrlInput').value = value;
                filledBaseUrl = value;
                updateBaseUrlTag();
            }

            // the top bar, the empty state and the composer name the model a message goes to
            function updateHeader() {
                const model = getSelectedModel() || 'a custom model';
                const clientType = effectiveClientType();
                document.getElementById('headerModel').textContent = model;
                document.getElementById('headerClientType').textContent = clientType || 'client type required';
                document.getElementById('emptyStateModel').textContent = model;
                document.getElementById('messageInput').placeholder = `Message ${model}`;
                const hint = document.getElementById('composerHint');
                hint.textContent = switchPending() ? `Enter starts a new conversation with ${model}` : 'Enter to send, Shift+Enter for a new line';
                // the key an empty key field sends follows the model, the client type and the base URL
                scheduleKeySource();
                // so do the thinking levels the model tells apart
                scheduleThinkingLevels();
            }

            function scheduleKeySource() {
                clearTimeout(keySourceTimer);
                keySourceTimer = setTimeout(updateKeySource, 150);
            }

            // The level menu lists only the levels the chosen model tells apart, with its default
            // preselected, so a message always carries an explicit level. A model that lists none gets
            // a disabled "Not sent" control, and its messages carry no level.
            // none is listed only where it turns thinking off
            const THINKING_LABELS = { none: 'None (off)', low: 'Low', medium: 'Medium', high: 'High', xhigh: 'XHigh', max: 'Max' };
            let thinkingTimer = null;
            let thinkingTicket = 0;
            let thinkingKey = null;
            let restoredThinkingLevel = '';

            function scheduleThinkingLevels() {
                clearTimeout(thinkingTimer);
                thinkingTimer = setTimeout(updateThinkingLevels, 150);
            }

            async function updateThinkingLevels() {
                const ticket = ++thinkingTicket;
                const config = {
                    model: getSelectedModel(),
                    client_type: effectiveClientType(),
                    base_url: document.getElementById('baseUrlInput').value.trim()
                };
                let choices = {};
                try {
                    const response = await fetch('/api/thinking', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ config })
                    });
                    if (response.ok) {
                        choices = await response.json();
                    }
                } catch (error) {
                    choices = {};
                }
                if (ticket !== thinkingTicket) {
                    return;
                }
                renderThinkingLevels(choices, JSON.stringify([config.model, config.client_type]));
            }

            function renderThinkingLevels(choices, key) {
                const root = document.getElementById('thinkingLevelCombobox');
                const menu = document.getElementById('thinkingLevelComboboxMenu');
                const value = document.getElementById('thinkingLevelSelect');
                const thinking = choices.thinking || { levels: [] };
                const levels = thinking.levels;
                // the same model keeps the level chosen for it, a page load the level it was left at, and
                // another model starts from its default
                const kept = restoredThinkingLevel || (key === thinkingKey ? value.value : '');
                restoredThinkingLevel = '';
                thinkingKey = key;

                menu.replaceChildren();
                let chosen = null;
                let preselected = null;
                levels.forEach((level) => {
                    const option = document.createElement('button');
                    option.type = 'button';
                    option.setAttribute('role', 'option');
                    option.setAttribute('aria-selected', 'false');
                    option.className = 'combo-option';
                    option.setAttribute('data-combobox-option', '');
                    option.dataset.value = level;
                    option.dataset.label = THINKING_LABELS[level] || level;
                    option.dataset.description = level === thinking.default ? level + ' · default' : level;
                    option.onclick = () => selectComboboxOption('thinkingLevelCombobox', option);
                    const label = document.createElement('span');
                    label.textContent = option.dataset.label;
                    option.appendChild(label);
                    menu.appendChild(option);
                    if (level === kept) {
                        chosen = option;
                    }
                    if (level === thinking.default) {
                        preselected = option;
                    }
                });

                document.getElementById('thinkingLevelComboboxButton').disabled = levels.length === 0;
                const option = chosen || preselected || menu.querySelector('[data-combobox-option]');
                if (!option) {
                    closeCombobox('thinkingLevelCombobox');
                    value.value = '';
                    root.querySelector('[data-combobox-label]').textContent = 'Not sent';
                    saveConfig();
                    return;
                }
                // chosen without closing or focusing anything: the page did this, not the reader
                value.value = option.dataset.value;
                root.querySelector('[data-combobox-label]').textContent = option.dataset.label;
                menu.querySelectorAll('[data-combobox-option]').forEach((item) => {
                    item.setAttribute('aria-selected', item === option ? 'true' : 'false');
                });
                saveConfig();
            }

            // An empty key field sends no key, and the client takes the environment's where the credential
            // rule lets it. The server names the variable and shows the key's last characters, so the field
            // tells which key a message goes with, or that there is none for it.
            async function updateKeySource() {
                const ticket = ++keySourceTicket;
                const config = { model: getSelectedModel(), client_type: getSelectedClientType(), base_url: requestBaseUrl() };
                let source = {};
                try {
                    const response = await fetch('/api/key', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ config })
                    });
                    source = await response.json();
                } catch (error) {
                    source = {};
                }
                if (ticket !== keySourceTicket) {
                    return;
                }
                const placeholders = {
                    env: `From ${source.variable} ${source.masked}`,
                    unset: `${source.variable} is not set`,
                    keyless: 'None needed',
                    required: 'Needed for this base URL'
                };
                const input = document.getElementById('apiKeyInput');
                input.placeholder = placeholders[source.source] || 'From the environment when empty';
                input.classList.toggle('key-missing', source.source === 'unset' || source.source === 'required');
            }

            function handleModelSelectChange() {
                const useCustom = document.getElementById('modelSelect').value === '__custom__';
                document.getElementById('customModelWrapper').classList.toggle('hidden', !useCustom);
                if (useCustom) {
                    document.getElementById('customModelInput').focus();
                    return;
                }

                // a model keeps its client type, base URL and API key: a built-in starts from the ones its id
                // names, a listed or registry model from the ones it came with
                const option = selectedModelOption();
                const clientType = (option && option.dataset.clientType) || familyClientType(option && option.dataset.value);
                setClientType(clientType);
                document.getElementById('apiKeyInput').value = (option && option.dataset.apiKey) || '';
                const defaultUrl = PLAYGROUND.baseUrls[effectiveClientType()] || '';
                fillBaseUrl((option && option.dataset.baseUrl) || defaultUrl);
                filledBaseUrl = defaultUrl;
                updateBaseUrlTag();
            }

            function handleClientTypeChange() {
                const option = selectedModelOption();
                if (option) {
                    option.dataset.clientType = getSelectedClientType();
                }
                // an untouched base URL follows the client type to its default
                const input = document.getElementById('baseUrlInput');
                if (input.value.trim() === filledBaseUrl) {
                    fillBaseUrl(PLAYGROUND.baseUrls[effectiveClientType()] || '');
                    if (option) {
                        delete option.dataset.baseUrl;
                    }
                } else {
                    filledBaseUrl = PLAYGROUND.baseUrls[effectiveClientType()] || '';
                    updateBaseUrlTag();
                }
                saveConfig();
            }

            function handleBaseUrlInput() {
                const option = selectedModelOption();
                if (option) {
                    option.dataset.baseUrl = document.getElementById('baseUrlInput').value.trim();
                }
                updateBaseUrlTag();
                updateHeader();
            }

            function handleApiKeyInput() {
                const option = selectedModelOption();
                if (option) {
                    const value = document.getElementById('apiKeyInput').value.trim();
                    if (value) {
                        option.dataset.apiKey = value;
                    } else {
                        delete option.dataset.apiKey;
                    }
                }
            }

            function getSelectedModel() {
                const modelSelect = document.getElementById('modelSelect');
                if (modelSelect.value === '__custom__') {
                    return document.getElementById('customModelInput').value.trim();
                }
                return modelSelect.value;
            }

            function toggleApiKeyVisibility() {
                const input = document.getElementById('apiKeyInput');
                const toggle = document.getElementById('apiKeyVisibilityToggle');
                const showIcon = document.getElementById('apiKeyVisibilityShowIcon');
                const hideIcon = document.getElementById('apiKeyVisibilityHideIcon');
                const shouldShow = input.type === 'password';

                input.type = shouldShow ? 'text' : 'password';
                toggle.setAttribute('aria-label', shouldShow ? 'Hide API key' : 'Show API key');
                toggle.setAttribute('title', shouldShow ? 'Hide API key' : 'Show API key');
                showIcon.classList.toggle('hidden', !shouldShow);
                hideIcon.classList.toggle('hidden', shouldShow);
            }

            // each entry the menu lacks goes in before Custom model; one it has takes the API key
            function addModelOptions(entries, apiKey) {
                const menu = document.getElementById('modelComboboxMenu');
                const options = Array.from(menu.querySelectorAll('[data-combobox-option]'));
                const known = new Map(options.filter((option) => option.dataset.value !== '__custom__').map((option) => [optionEntryKey(option), option]));
                const customOption = options.find((option) => option.dataset.value === '__custom__') || null;

                let added = 0;
                entries.forEach(({ model, client, base_url: baseUrl }) => {
                    const key = entryKey(model, client, baseUrl);
                    if (known.has(key)) {
                        if (apiKey) {
                            known.get(key).dataset.apiKey = apiKey;
                        }
                        return;
                    }

                    const option = document.createElement('button');
                    option.type = 'button';
                    option.setAttribute('role', 'option');
                    option.setAttribute('aria-selected', 'false');
                    option.className = 'combo-option';
                    option.setAttribute('data-combobox-option', '');
                    option.dataset.value = model;
                    option.dataset.label = model;
                    option.dataset.description = client ? client + (baseUrl ? ' · ' + endpointHost(baseUrl) : '') : 'listed';
                    if (client) {
                        option.dataset.clientType = client;
                    }
                    if (baseUrl) {
                        option.dataset.baseUrl = baseUrl;
                    }
                    if (apiKey) {
                        option.dataset.apiKey = apiKey;
                    }
                    option.onclick = () => selectComboboxOption('modelCombobox', option);

                    const label = document.createElement('span');
                    label.textContent = model;
                    option.appendChild(label);
                    menu.insertBefore(option, customOption);
                    known.set(key, option);
                    added += 1;
                });

                return added;
            }

            function addListedModels(modelIds) {
                // a listed model is served by the endpoint that listed it, so it takes the current
                // client type, base URL and API key
                const client = effectiveClientType();
                const baseUrl = document.getElementById('baseUrlInput').value.trim();
                return addModelOptions(modelIds.map((model) => ({ model, client, base_url: baseUrl })), document.getElementById('apiKeyInput').value.trim());
            }

            // the registry's models join the menu when it first opens, so the page loads without them;
            // a failed load is tried again at the next opening
            let registryRequest = null;
            function loadRegistryModels() {
                registryRequest = registryRequest || fetch('/api/registry')
                    .then((response) => response.json())
                    .then((data) => {
                        addModelOptions(data.models);
                        filterModelOptions();
                    })
                    .catch(() => {
                        registryRequest = null;
                    });
            }

            async function listModels() {
                const button = document.getElementById('listModelsButton');
                const status = document.getElementById('listModelsStatus');
                const error = document.getElementById('listModelsError');

                button.disabled = true;
                status.textContent = 'Listing…';
                error.classList.add('hidden');
                try {
                    const response = await fetch('/api/models', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ config: getConfig() })
                    });
                    const data = await response.json();
                    if (!response.ok) {
                        throw new Error(data.error || 'Request failed');
                    }

                    const added = addListedModels(data.models);
                    status.textContent = data.models.length + ' models, ' + added + ' added';
                } catch (err) {
                    status.textContent = 'Failed';
                    error.textContent = err.message || String(err);
                    error.classList.remove('hidden');
                } finally {
                    button.disabled = false;
                }
            }

            function getExtraHeaders() {
                const input = document.getElementById('extraHeadersInput');
                const raw = input.value.trim();
                input.classList.remove('invalid');
                if (!raw) {
                    return null;
                }
                try {
                    const parsed = JSON.parse(raw);
                    if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) {
                        return parsed;
                    }
                } catch (error) {
                    // the invalid marker below covers both a parse failure and a non-object
                }
                input.classList.add('invalid');
                return null;
            }

            // the tools as typed, or null when the field is empty or not JSON, which marks it
            function validateTools() {
                const input = document.getElementById('toolsInput');
                const raw = input.value.trim();
                let tools = null;
                let valid = true;
                if (raw) {
                    try {
                        tools = JSON.parse(raw);
                    } catch (error) {
                        valid = false;
                    }
                }
                input.classList.toggle('invalid', !valid);
                document.getElementById('toolsError').classList.toggle('hidden', valid);
                return tools;
            }

            // the endpoint filled in for the client type is where it goes anyway, so it stays out of
            // the request: a base URL sent without a key refuses the environment's OpenAI and
            // Anthropic keys
            function requestBaseUrl() {
                const baseUrl = document.getElementById('baseUrlInput').value.trim();
                return baseUrl !== filledBaseUrl ? baseUrl : '';
            }

            function getConfig() {
                const config = {
                    model: getSelectedModel()
                };

                const apiKey = document.getElementById('apiKeyInput').value.trim();
                if (apiKey) {
                    config.api_key = apiKey;
                }

                const clientType = getSelectedClientType();
                if (clientType) {
                    config.client_type = clientType;
                }

                const baseUrl = requestBaseUrl();
                if (baseUrl) {
                    config.base_url = baseUrl;
                }

                const extraHeaders = getExtraHeaders();
                if (extraHeaders) {
                    config.default_headers = extraHeaders;
                }

                const thinkingLevel = document.getElementById('thinkingLevelSelect').value;
                if (thinkingLevel) {
                    config.thinking_level = thinkingLevel;
                }

                const thinkingSummary = document.getElementById('thinkingSummaryCheckbox').value;
                if (thinkingSummary) {
                    config.thinking_summary = JSON.parse(thinkingSummary);
                }

                const toolChoice = document.getElementById('toolChoiceSelect').value;
                if (toolChoice && toolChoice !== 'auto') {
                    config.tool_choice = toolChoice;
                }

                const systemPrompt = document.getElementById('systemPromptInput').value.trim();
                if (systemPrompt) {
                    config.system_prompt = systemPrompt;
                }

                const tools = validateTools();
                if (tools) {
                    config.tools = tools;
                }

                const traceId = document.getElementById('traceIdInput').value.trim();
                if (traceId) {
                    config.trace_id = traceId;
                }

                return config;
            }

            const CONFIG_STORAGE_KEY = 'mmsp.playground.config';
            // saved as typed rather than as parsed values, so an unfinished JSON edit survives too
            const CONFIG_TEXT_INPUTS = [
                'apiKeyInput', 'baseUrlInput', 'extraHeadersInput', 'systemPromptInput', 'toolsInput', 'traceIdInput'
            ];
            const CONFIG_COMBOBOXES = [
                ['thinkingLevelCombobox', 'thinkingLevelSelect'],
                ['thinkingSummaryCombobox', 'thinkingSummaryCheckbox'],
                ['toolChoiceCombobox', 'toolChoiceSelect']
            ];
            let restoringConfig = false;

            function comboboxOption(comboboxId, value) {
                return document.querySelector('#' + comboboxId + ' [data-combobox-option][data-value="' + value + '"]');
            }

            function saveConfig() {
                if (restoringConfig) {
                    return;
                }

                const saved = { model: getSelectedModel(), client_type: getSelectedClientType() };
                CONFIG_TEXT_INPUTS.forEach((id) => {
                    saved[id] = document.getElementById(id).value;
                });
                CONFIG_COMBOBOXES.forEach(([, valueId]) => {
                    saved[valueId] = document.getElementById(valueId).value;
                });
                try {
                    localStorage.setItem(CONFIG_STORAGE_KEY, JSON.stringify(saved));
                } catch (error) {
                    // a browser that refuses storage still runs the playground, just without the memory
                }
            }

            function restoreConfig() {
                let saved = null;
                try {
                    saved = JSON.parse(localStorage.getItem(CONFIG_STORAGE_KEY) || 'null');
                } catch (error) {
                    saved = null;
                }
                if (!saved) {
                    return;
                }

                restoringConfig = true;
                try {
                    restoredThinkingLevel = saved.thinkingLevelSelect || '';
                    CONFIG_COMBOBOXES.forEach(([comboboxId, valueId]) => {
                        const option = comboboxOption(comboboxId, saved[valueId] || '');
                        if (option) {
                            selectComboboxOption(comboboxId, option);
                        }
                    });

                    // a model the menu does not list — one that was listed, came from the registry, or was typed in — comes back as a custom entry
                    const modelOption = saved.model ? comboboxOption('modelCombobox', saved.model) : null;
                    if (modelOption) {
                        selectComboboxOption('modelCombobox', modelOption);
                    } else if (saved.model) {
                        document.getElementById('customModelInput').value = saved.model;
                        selectComboboxOption('modelCombobox', comboboxOption('modelCombobox', '__custom__'));
                        // the custom option focuses its id field on selection, which a page load should not do
                        document.getElementById('customModelInput').blur();
                    }
                    if (typeof saved.client_type === 'string') {
                        setClientType(saved.client_type);
                        handleClientTypeChange();
                    }
                    // a base URL typed over the filled default is kept on the model it was typed for
                    CONFIG_TEXT_INPUTS.forEach((id) => {
                        if (typeof saved[id] === 'string') {
                            document.getElementById(id).value = saved[id];
                        }
                    });
                    if (document.getElementById('baseUrlInput').value.trim() !== filledBaseUrl) {
                        handleBaseUrlInput();
                    }
                    updateBaseUrlTag();
                    handleApiKeyInput();
                    validateTools();
                    getExtraHeaders();
                    updateHeader();
                } finally {
                    restoringConfig = false;
                }
            }

            // follows the stream only while the reader is at the bottom, so scrolling up to read stays put
            function isNearBottom() {
                const container = document.getElementById('messagesContainer');
                return container.scrollHeight - container.scrollTop - container.clientHeight < 80;
            }

            function scrollToBottom(force = false) {
                const container = document.getElementById('messagesContainer');
                if (force || stickToBottom) {
                    container.scrollTop = container.scrollHeight;
                }
            }

            let stickToBottom = true;
            document.getElementById('messagesContainer').addEventListener('scroll', () => {
                stickToBottom = isNearBottom();
            });

            function showThread() {
                document.getElementById('emptyState').classList.add('hidden');
                document.getElementById('thread').classList.remove('hidden');
            }

            function addMessageCard(role, content, metadata = null, images = [], timestamp = null, audio = []) {
                const thread = document.getElementById('thread');
                showThread();

                const card = document.createElement('div');
                const isUser = role === 'user';
                card.className = `msg ${isUser ? 'msg-user' : 'msg-assistant'}`;

                let html = '';
                if (isUser) {
                    html += `<div class="msg-head"><span class="msg-timestamp" title="${timestamp ? formatTimestamp(timestamp) : ''}">${formatClock(timestamp)}</span></div>`;
                    html += '<div class="bubble">';
                    if (images && images.length > 0) {
                        html += '<div class="bubble-images">';
                        images.forEach((img, idx) => {
                            html += `<img src="${img}" alt="Image ${idx + 1}">`;
                        });
                        html += '</div>';
                    }
                    if (audio && audio.length > 0) {
                        html += '<div class="bubble-audio">';
                        audio.forEach(clip => {
                            html += `<audio controls preload="metadata" aria-label="${escapeHtml(clip.name).replace(/"/g, '&quot;')}"><source src="data:${clip.mimeType};base64,${clip.data}" type="${clip.mimeType}"></audio>`;
                        });
                        html += '</div>';
                    }
                    html += `<div class="message-content">${escapeHtml(content || '')}</div></div>`;
                } else {
                    html += `<div class="msg-head"><span class="msg-model">${escapeHtml(getSelectedModel())}</span><span class="msg-timestamp">${timestamp ? formatClock(timestamp) : ''}</span></div>`;
                    html += `<div class="message-content">${escapeHtml(content || '')}</div>`;
                }

                if (metadata) {
                    html += renderMetadata(metadata);
                }

                card.innerHTML = html;
                thread.appendChild(card);
                scrollToBottom(true);

                return card;
            }

            function renderMetadata(metadata, tookMs = null, copyable = false) {
                let metadataHtml = '<div class="msg-foot">';
                if (metadata.finish_reason) {
                    metadataHtml += `<span class="reason reason-${escapeHtml(metadata.finish_reason)}" title="Finish reason">${escapeHtml(metadata.finish_reason)}</span>`;
                }
                const parts = [];
                const add = (label, tokens, modalities) => {
                    if (tokens) parts.push(`<span${modalities ? ` title="${escapeHtml(modalities)}"` : ''}>${label} <b>${formatCount(tokens)}</b></span>`);
                };
                add('Cached', metadata.cached_tokens, metadata.cached_modalities);
                add('Prompt', metadata.prompt_tokens, metadata.prompt_modalities);
                add('Thoughts', metadata.thoughts_tokens, metadata.thoughts_modalities);
                add('Response', metadata.response_tokens, metadata.response_modalities);
                if (metadata.tool_calls) parts.push(`<span>Tool calls <b>${formatCount(metadata.tool_calls)}</b></span>`);
                if (metadata.total_tokens) parts.push(`<span>Total <b>${formatCount(metadata.total_tokens)}</b></span>`);
                if (parts.length) {
                    metadataHtml += `<span class="usage" title="Token usage">${parts.join('')}</span>`;
                }
                if (tookMs !== null) {
                    metadataHtml += `<span class="usage"><span>Took <b>${formatDuration(tookMs)}</b></span></span>`;
                }
                if (copyable) {
                    metadataHtml += `<button type="button" class="icon-btn copy-btn" onclick="copyMessage(this)" aria-label="Copy the text" title="Copy the text">${ICONS.copy}</button>`;
                }
                metadataHtml += '</div>';
                return metadataHtml;
            }

            async function copyMessage(button) {
                const card = button.closest('.msg');
                const text = Array.from(card.querySelectorAll('.text-content')).map((node) => node.textContent).join('\\n\\n');
                try {
                    await navigator.clipboard.writeText(text);
                    button.innerHTML = ICONS.check;
                    setTimeout(() => {
                        button.innerHTML = ICONS.copy;
                    }, 1400);
                } catch (error) {
                    console.error('Copy failed:', error);
                }
            }

            // shown until the first delta arrives, with the time the model has taken so far
            function showPending(contentDiv) {
                const pending = document.createElement('div');
                pending.className = 'pending';
                pending.innerHTML = `<span class="pending-grid" aria-hidden="true">${'<i></i>'.repeat(9)}</span><span class="shimmer">Waiting for the model</span><span class="elapsed">0.0 s</span>`;
                contentDiv.appendChild(pending);
                const started = performance.now();
                const elapsed = pending.querySelector('.elapsed');
                const timer = setInterval(() => {
                    elapsed.textContent = `${((performance.now() - started) / 1000).toFixed(1)} s`;
                }, 100);
                return {
                    clear() {
                        clearInterval(timer);
                        pending.remove();
                    }
                };
            }

            function setStreamingControls(streaming) {
                const sendButton = document.getElementById('sendButton');
                const stopButton = document.getElementById('stopButton');
                sendButton.classList.toggle('hidden', streaming);
                stopButton.disabled = !streaming;
                stopButton.classList.toggle('hidden', !streaming);
                updateSendState();
            }

            function updateSendState() {
                const input = document.getElementById('messageInput');
                document.getElementById('sendButton').disabled = isStreaming || (!input.value.trim() && selectedImages.length === 0 && selectedAudio.length === 0 && !recorder && !clipEncoding);
            }

            function stopGeneration() {
                if (!isStreaming) return;

                fetch('/api/abort', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({
                        session_id: sessionId
                    }),
                    keepalive: true
                }).catch(error => {
                    console.error('Error interrupting chat:', error);
                });

                if (currentAbortController) {
                    currentAbortController.abort();
                }
            }

            function markInterrupted(contentDiv) {
                const interruptedDiv = document.createElement('div');
                interruptedDiv.className = 'interrupted';
                interruptedDiv.textContent = 'Interrupted';
                contentDiv.appendChild(interruptedDiv);
            }

            function showError(contentDiv, message) {
                const errorDiv = document.createElement('div');
                errorDiv.className = 'error-banner';
                errorDiv.textContent = message;
                contentDiv.appendChild(errorDiv);
            }

            async function sendMessage() {
                // a recording under way stops, and its clip goes with the message
                if (!isStreaming && (recorder || clipEncoding)) {
                    await stopRecording();
                }
                const input = document.getElementById('messageInput');
                const message = input.value.trim();

                if ((!message && selectedImages.length === 0 && selectedAudio.length === 0) || isStreaming) return;

                // set first, so that a second Enter while the old conversation is cleared is ignored
                isStreaming = true;
                if (switchPending()) {
                    await startNewConversation();
                }
                if (conversationEntry === null) {
                    conversationEntry = currentEntryKey();
                }
                currentAbortController = new AbortController();
                setStreamingControls(true);
                input.value = '';
                resizeMessageInput();

                const currentImages = [...selectedImages];
                const currentAudio = [...selectedAudio];
                selectedImages = [];
                selectedAudio = [];
                updateImagePreview();

                const userSendTime = Date.now();
                addMessageCard('user', message, null, currentImages, userSendTime, currentAudio);

                const assistantCard = addMessageCard('assistant', '');
                const contentDiv = assistantCard.querySelector('.message-content');
                const pending = showPending(contentDiv);
                // items never interleave in a stream, so every delta belongs to the one item still open
                let openItem = null;
                // a spoken response streams as many small chunks that only play as one clip
                let audioStream = null;
                // where the next item's time starts: the request, then the end of the item before it
                let itemMark = performance.now();

                try {
                    const config = getConfig();
                    const content_items = [];

                    if (message) {
                        content_items.push({ type: 'text.done', text: message });
                    }

                    currentImages.forEach(img => {
                        content_items.push({ type: 'image_url.done', image_url: img });
                    });

                    currentAudio.forEach(clip => {
                        content_items.push({ type: 'inline_data.done', data: clip.data, mime_type: clip.mimeType });
                    });

                    const response = await fetch('/api/chat', {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json',
                        },
                        body: JSON.stringify({
                            message: {
                                role: 'user',
                                content_items: content_items
                            },
                            config: config,
                            session_id: sessionId
                        }),
                        signal: currentAbortController.signal
                    });

                    if (!response.ok || !response.body) {
                        let errorMessage = `Request failed with status ${response.status}`;
                        try {
                            const errorPayload = await response.clone().json();
                            if (errorPayload && errorPayload.error) {
                                errorMessage = errorPayload.error;
                            }
                        } catch (e) {
                            const errorText = await response.text();
                            if (errorText) {
                                errorMessage = errorText;
                            }
                        }
                        throw new Error(errorMessage);
                    }

                    const reader = response.body.getReader();
                    const decoder = new TextDecoder();
                    let metadata = null;
                    let lastCreatedAt = null;
                    let buffer = '';

                    while (true) {
                        const { done, value } = await reader.read();
                        if (done) break;

                        const chunk = decoder.decode(value);
                        buffer += chunk;
                        if (!buffer.endsWith('\\n\\n')) continue;

                        const lines = buffer.split('\\n');
                        buffer = '';
                        for (const line of lines) {
                            if (line.startsWith('data: ')) {
                                const data = line.slice(6);
                                if (data === '[DONE]') continue;

                                try {
                                    const event = JSON.parse(data);

                                    if (event.error) {
                                        pending.clear();
                                        showError(contentDiv, `Error: ${event.error}`);
                                        continue;
                                    }

                                    if (event.event_type === 'stop') {
                                        const usage = event.usage_metadata;
                                        metadata = {
                                            cached_tokens: bucketTokens(usage.cached_tokens),
                                            prompt_tokens: bucketTokens(usage.prompt_tokens),
                                            thoughts_tokens: bucketTokens(usage.thoughts_tokens),
                                            response_tokens: bucketTokens(usage.response_tokens),
                                            cached_modalities: bucketModalities(usage.cached_tokens),
                                            prompt_modalities: bucketModalities(usage.prompt_tokens),
                                            thoughts_modalities: bucketModalities(usage.thoughts_tokens),
                                            response_modalities: bucketModalities(usage.response_tokens),
                                            tool_calls: usage.response_tokens ? usage.response_tokens.tool : 0,
                                            total_tokens:
                                                bucketTokens(usage.cached_tokens) +
                                                bucketTokens(usage.prompt_tokens) +
                                                bucketTokens(usage.thoughts_tokens) +
                                                bucketTokens(usage.response_tokens),
                                            finish_reason: event.finish_reason
                                        };
                                        lastCreatedAt = event.created_at;
                                        continue;
                                    }

                                    if (event.content_items.length) {
                                        pending.clear();
                                    }

                                    // a delta event carries a fragment of the open item or its done item, whose complete
                                    // content replaces the fragments shown so far; an image, an embedding or a web tool's pages show once
                                    // done, and thinking inline data not at all
                                    for (const item of event.content_items) {
                                        if (item.type === 'text.delta' || item.type === 'text.done') {
                                            openItem = openItem || openStreamItem(contentDiv, 'text', itemMark);
                                            openItem.text = item.type === 'text.done' ? item.text : openItem.text + item.text;
                                            openItem.container.textContent = openItem.text;
                                        } else if (item.type === 'thinking.delta' || item.type === 'thinking.done') {
                                            openItem = openItem || openStreamItem(contentDiv, 'thinking', itemMark);
                                            openItem.text = item.type === 'thinking.done' ? item.thinking : openItem.text + item.thinking;
                                            openItem.container.innerHTML = renderThinking(openItem.text);
                                        } else if (item.type === 'tool_call.delta' || item.type === 'tool_call.done') {
                                            openItem = openItem || openStreamItem(contentDiv, 'tool_call', itemMark);
                                            // only the first delta names the call; the arguments show as the model wrote them, since a parse would change their numbers
                                            openItem.name = item.name || openItem.name;
                                            openItem.text = item.type === 'tool_call.done' ? item.arguments : openItem.text + item.arguments;
                                            openItem.root.querySelector('.tool-name').textContent = openItem.name;
                                            openItem.container.textContent = openItem.text;
                                        } else if (item.type === 'inline_data.delta' && isAudioMimeType(item.mime_type)) {
                                            audioStream = audioStream || { mimeType: '', chunks: [], bytes: 0, container: null, finalized: false, live: false, stopped: false, shown: false, sources: new Set(), playhead: 0 };
                                            appendAudioChunk(contentDiv, item, audioStream);
                                        } else if (item.type === 'inline_data.done' && isAudioMimeType(item.mime_type)) {
                                            audioStream.chunks = [item.data];
                                            finalizeAudioStream(audioStream, true);
                                            audioStream = null;
                                        } else if (item.type === 'inline_data.done') {
                                            contentDiv.insertAdjacentHTML('beforeend', renderInlineData(item));
                                        } else if (item.type === 'embedding.done') {
                                            contentDiv.insertAdjacentHTML('beforeend', renderEmbedding(item));
                                        } else if (item.type === 'webtool.done') {
                                            contentDiv.insertAdjacentHTML('beforeend', renderWebtool(item));
                                        }

                                        if (item.type.endsWith('.done')) {
                                            finishStreamItem(openItem);
                                            openItem = null;
                                            itemMark = performance.now();
                                        }
                                    }

                                    scrollToBottom();
                                } catch (e) {
                                    console.error('Error parsing event:', e);
                                }
                            }
                        }
                    }

                    if (lastCreatedAt) {
                        const timestampEl = assistantCard.querySelector('.msg-timestamp');
                        if (timestampEl) {
                            timestampEl.textContent = formatClock(lastCreatedAt);
                            timestampEl.title = formatTimestamp(lastCreatedAt);
                        }
                    }

                    const endTime = Date.now();
                    const responseTimeMs = endTime - userSendTime;
                    lastMessageTimestamp = endTime;

                    if (metadata) {
                        const metadataHtml = renderMetadata(metadata, responseTimeMs, Boolean(contentDiv.querySelector('.text-content')));
                        // appended rather than re-parsed into the card, which would restart a playing clip
                        assistantCard.insertAdjacentHTML('beforeend', metadataHtml);
                    }

                } catch (error) {
                    if (error.name === 'AbortError') {
                        if (audioStream) {
                            // stopping the answer stops its speech too
                            stopLiveAudio(audioStream);
                            finalizeAudioStream(audioStream);
                        }
                        markInterrupted(contentDiv);
                    } else {
                        showError(contentDiv, `Error: ${error.message}`);
                        console.error('Error:', error);
                    }
                    lastMessageTimestamp = Date.now();
                } finally {
                    pending.clear();
                    finishStreamItem(openItem);
                    isStreaming = false;
                    currentAbortController = null;
                    setStreamingControls(false);
                    scrollToBottom();
                    input.focus();
                }
            }

            function resetThread() {
                sessionId = newSessionId();
                lastMessageTimestamp = null;
                conversationEntry = null;
                document.getElementById('thread').innerHTML = '';
                document.getElementById('thread').classList.add('hidden');
                document.getElementById('emptyState').classList.remove('hidden');
                updateHeader();
            }

            function clearChat() {
                const hasMessages = document.getElementById('thread').children.length > 0;
                if (isStreaming) {
                    stopGeneration();
                }
                if (hasMessages && !confirm('Start a new chat? This conversation will be cleared.')) {
                    return;
                }
                fetch('/api/clear', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({
                        session_id: sessionId
                    })
                }).then(() => {
                    resetThread();
                    document.getElementById('messageInput').focus();
                }).catch(error => {
                    console.error('Error clearing chat:', error);
                });
            }

            function currentEntryKey() {
                return entryKey(getSelectedModel(), getSelectedClientType(), document.getElementById('baseUrlInput').value.trim());
            }

            function threadHasMessages() {
                return document.querySelector('#thread .msg') !== null;
            }

            // a message sent to another entry than the one the conversation on screen began with starts a new conversation
            function switchPending() {
                return conversationEntry !== null && threadHasMessages() && currentEntryKey() !== conversationEntry;
            }

            function addDivider(model) {
                showThread();
                document.getElementById('thread').insertAdjacentHTML('beforeend', `<div class="divider" role="separator" aria-label="New conversation"><span>New conversation with <span class="mono">${escapeHtml(model)}</span> · the messages above are not sent</span></div>`);
                scrollToBottom(true);
            }

            // the earlier messages stay on screen above the divider; the backend forgets them with the old session
            async function startNewConversation() {
                if (liveAudioStream) {
                    stopLiveAudio(liveAudioStream);
                }
                const previous = sessionId;
                sessionId = newSessionId();
                try {
                    await fetch('/api/clear', {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json',
                        },
                        body: JSON.stringify({
                            session_id: previous
                        })
                    });
                } catch (error) {
                    // the new session starts anyway; the old client lingers until the process ends
                    console.error('Error clearing chat:', error);
                }
                addDivider(getSelectedModel() || 'a custom model');
                conversationEntry = currentEntryKey();
                updateHeader();
            }

            document.getElementById('messageInput').addEventListener('keydown', function(e) {
                if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
                    e.preventDefault();
                    sendMessage();
                }
            });

            const textarea = document.getElementById('messageInput');
            function resizeMessageInput() {
                const maxHeight = 200;
                textarea.style.height = 'auto';
                const nextHeight = Math.min(textarea.scrollHeight, maxHeight);
                textarea.style.height = nextHeight + 'px';
                textarea.style.overflowY = textarea.scrollHeight > maxHeight ? 'auto' : 'hidden';
                updateSendState();
            }
            textarea.addEventListener('input', resizeMessageInput);

            // images and audio pasted or dropped onto the composer attach like picked ones
            textarea.addEventListener('paste', (event) => {
                const files = Array.from(event.clipboardData ? event.clipboardData.files : []);
                if (files.length) {
                    event.preventDefault();
                    addImageFiles(files);
                }
            });
            const composer = document.getElementById('composer');
            composer.addEventListener('dragover', (event) => {
                event.preventDefault();
                composer.classList.add('dragging');
            });
            composer.addEventListener('dragleave', () => composer.classList.remove('dragging'));
            composer.addEventListener('drop', (event) => {
                event.preventDefault();
                composer.classList.remove('dragging');
                if (event.dataTransfer && event.dataTransfer.files.length) {
                    addImageFiles(event.dataTransfer.files);
                }
            });

            document.getElementById('configPanel').addEventListener('input', saveConfig);
            // setting up the page selects its defaults, which is not a change to save over the stored one
            restoringConfig = true;
            populateClientTypes();
            handleModelSelectChange();
            restoringConfig = false;
            restoreConfig();
            updateHeader();
            resizeMessageInput();

            // the browser gives a page the microphone only in a secure context: HTTPS, localhost or 127.0.0.1
            if (!navigator.mediaDevices || !window.MediaRecorder) {
                const mic = document.getElementById('micButton');
                mic.disabled = true;
                mic.title = 'The microphone needs HTTPS or localhost';
                mic.setAttribute('aria-label', mic.title);
            }

            updateThemeToggle();
            window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', updateThemeToggle);
            window.addEventListener('resize', updateAllSegmentThumbs);
            // the thumbs measure their segments, which the web font changes once it loads
            document.fonts.ready.then(updateAllSegmentThumbs);
            updateAllSegmentThumbs();
            if (!isNarrowScreen()) {
                textarea.focus();
            }
        </script>
    </body>
    </html>
    """

    @app.route("/")
    def index() -> str:
        """Serve the chat UI."""
        return render_template_string(CHAT_TEMPLATE.replace("__PLAYGROUND_DEFAULTS__", _playground_defaults()))

    @app.route("/api/chat", methods=["POST"])
    def chat() -> Response:
        """
        Handle chat requests with streaming responses.

        A session keeps its history across a change of client options; `/api/clear` ends it.
        """
        data = request.json or {}
        message = data.get("message")
        config = data.get("config", {})
        session_id = data.get("session_id", "default")

        if not message:
            return jsonify({"error": "No message provided"}), 400
        # an attached audio file arrives as base64, since JSON has no bytes
        message = decode_wire(message)

        def generate():
            """Generate streaming response using the persistent event loop."""
            signal = AbortSignal()
            previous_signal = _session_abort_signals.get(session_id)
            if previous_signal is not None:
                previous_signal.abort("replaced")
            _session_abort_signals[session_id] = signal
            async_gen = next_event = None
            loop = _get_event_loop()
            try:
                # Get or create client for this session
                client_options = _get_client_options(config)
                previous = _session_clients.get(session_id)
                if previous is None or _session_client_options.get(session_id) != client_options:
                    model, api_key, base_url, client_type, default_headers = client_options
                    client = AutoLLMClient(
                        model=model,
                        api_key=api_key,
                        base_url=base_url,
                        client_type=client_type,
                        default_headers=default_headers,
                        on_unknown_event=_unknown_events.reporter(model),
                    )
                    # the session is the conversation: a key or headers edit rebuilds the client and keeps the
                    # history; only /api/clear ends it
                    if previous is not None:
                        client.set_history(previous.get_history())
                    _session_clients[session_id] = client
                    _session_client_options[session_id] = client_options

                client = _session_clients[session_id]
                request_config = _get_request_config(config)
                # the page's conversation id names the prompt cache session; the fallback id names none
                if data.get("session_id") and not request_config.get("session_id"):
                    request_config["session_id"] = data["session_id"]

                # Create async function to collect events
                async def stream_events():
                    async for event in client.streaming_response_stateful(
                        message=message,
                        config=request_config,
                        signal=signal,
                    ):
                        # Serialize event to handle bytes objects
                        serialized_event = _serialize_for_json(event)
                        yield f"data: {json.dumps(serialized_event, ensure_ascii=False)}\n\n"

                async_gen = stream_events()
                while True:
                    try:
                        next_event = asyncio.run_coroutine_threadsafe(async_gen.__anext__(), loop)
                        event = next_event.result()
                        yield event
                    except StopAsyncIteration:
                        break

                yield "data: [DONE]\n\n"
            except (asyncio.CancelledError, concurrent.futures.CancelledError):
                yield "data: [DONE]\n\n"
            except GeneratorExit:
                signal.abort("client disconnected")
                # the abort cancels a pending read; wait for it, or aclose() would find the stream still running
                if next_event is not None:
                    try:
                        next_event.result(timeout=1)
                    except Exception:
                        pass
                if async_gen is not None:
                    try:
                        asyncio.run_coroutine_threadsafe(async_gen.aclose(), loop).result(timeout=1)
                    except Exception:
                        pass
                raise
            except Exception as e:
                # a failed response has no stop event, so the page gets the error as an event of its own,
                # named by its class when it carries no message, since the page shows no empty error
                error_event = {"error": str(e) or type(e).__name__}
                yield f"data: {json.dumps(error_event, ensure_ascii=False)}\n\n"
                yield "data: [DONE]\n\n"
            finally:
                signal.abort("request ended")
                if _session_abort_signals.get(session_id) is signal:
                    del _session_abort_signals[session_id]

        return Response(generate(), mimetype="text/event-stream")

    @app.route("/api/abort", methods=["POST"])
    def abort() -> Response:
        """Interrupt the active streaming response for a session."""
        data = request.json or {}
        session_id = data.get("session_id", "default")
        signal = _session_abort_signals.get(session_id)
        if signal is None:
            return jsonify({"status": "idle"})

        signal.abort("interrupted")
        return jsonify({"status": "aborted"})

    @app.route("/api/clear", methods=["POST"])
    def clear() -> Response:
        """Clear chat history for a session."""
        data = request.json or {}
        session_id = data.get("session_id", "default")

        signal = _session_abort_signals.pop(session_id, None)
        if signal is not None:
            signal.abort("cleared")

        # Clear the client history if it exists
        if session_id in _session_clients:
            _session_clients[session_id].clear_history()
            del _session_clients[session_id]
            _session_client_options.pop(session_id, None)

        return jsonify({"status": "success"})

    @app.route("/api/models", methods=["POST"])
    def list_models() -> Response | tuple[Response, int]:
        """List the model ids the configured endpoint serves."""
        data = request.json or {}
        model, api_key, base_url, client_type, default_headers = _get_client_options(data.get("config") or {})

        try:
            client = AutoLLMClient(
                model=model,
                api_key=api_key,
                base_url=base_url,
                client_type=client_type,
                default_headers=default_headers,
            )
            loop = _get_event_loop()
            models = asyncio.run_coroutine_threadsafe(client.list_models(), loop).result()
        except Exception as exc:  # a rejected key, an unreachable base URL, or a client that cannot list
            return jsonify({"error": str(exc)}), 400

        return jsonify({"models": models})

    @app.route("/api/key", methods=["POST"])
    def key_source() -> Response:
        """Say where the key comes from when the page's key field is empty."""
        data = request.json or {}
        return jsonify(_key_source(data.get("config") or {}))

    @app.route("/api/thinking", methods=["POST"])
    def thinking() -> Response:
        """List the thinking levels of the chosen model, client type and base URL, for the level menu."""
        config = (request.json or {}).get("config") or {}
        return jsonify(
            thinking_choices(
                _normalize_optional_string(config.get("model")),
                _normalize_optional_string(config.get("client_type")),
                _normalize_optional_string(config.get("base_url")),
            )
        )

    @app.route("/api/registry")
    def registry() -> Response:
        """List the registry's models with the client type and base URL of each, for the model menu."""
        return jsonify(
            {
                "models": [
                    {"model": entry["model"], "client": entry["client"], "base_url": entry["base_url"]}
                    for entry in list_supported_models()
                ]
            }
        )

    tracer_app = Tracer().create_web_app(base_path="/tracer")
    app.wsgi_app = DispatcherMiddleware(
        app.wsgi_app,
        {"/tracer": tracer_app.wsgi_app, "/server": _create_server_page_app(_server_config_path()).wsgi_app},
    )

    return app


def start_playground_server(host: str = "127.0.0.1", port: int = 25751, debug: bool = False) -> None:
    """
    Start the playground web server.

    Args:
        host: Host address to bind to
        port: Port number to listen on
        debug: Enable debug mode
    """
    # the playground exists to show what a model and its endpoint actually send, so unknown
    # stream output fails loudly here unless the caller says otherwise
    os.environ.setdefault("MMSP_DEBUG", "1")
    app = create_chat_app()
    print(f"Starting LLM Playground at http://{host}:{port}")
    print(f"Tracer at http://{host}:{port}/tracer/")
    print(f"MMSP server page at http://{host}:{port}/server/")
    try:
        app.run(host=host, port=port, debug=debug)
    finally:
        # the server it started writes its metrics history as it stops
        _stop_mmsp_server()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Start the LLM Playground web server")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Host address to bind to")
    parser.add_argument("--port", type=int, default=25751, help="Port number to listen on")
    parser.add_argument("--debug", action="store_true", help="Enable debug mode")

    args = parser.parse_args()

    start_playground_server(host=args.host, port=args.port, debug=args.debug)
