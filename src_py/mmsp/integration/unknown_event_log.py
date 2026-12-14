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

"""One log line per unknown event a client skipped, for the MMSP server and the playground (MMSP-RFC-0013 §3.3)."""

import re
import sys
import threading
import time
from collections.abc import Callable

from ..errors import UnknownEventError


# a repeat of one client, event type and model within this window is counted, not written
REPEAT_WINDOW_S = 60.0
# the most distinct (client, event type, model) keys remembered before the memory starts over
_MAX_KEYS = 1024
_UNSAFE = re.compile(r"[^A-Za-z0-9_.:/@+-]")


def _identifier(text: str, limit: int = 80) -> str:
    """An identifier as it may appear in a log line: no spaces, control characters or quotes, and short."""
    return _UNSAFE.sub("?", text)[:limit] or "?"


def _write_to_stderr(line: str) -> None:
    print(line, file=sys.stderr, flush=True)


class UnknownEventLog:
    """Writes a line naming the client, the event type and the model of each report, never the event's content.

    A gateway that sends the same unknown event on every chunk gets one line per window, which counts the repeats
    since the line before.
    """

    def __init__(
        self,
        write: Callable[[str], None] = _write_to_stderr,
        clock: Callable[[], float] = time.monotonic,
        window_s: float = REPEAT_WINDOW_S,
    ) -> None:
        self._write = write
        self._clock = clock
        self._window_s = window_s
        # key -> (when its last line was written, repeats counted since)
        self._seen: dict[tuple[str, str, str], tuple[float, int]] = {}
        self._lock = threading.Lock()

    def reporter(self, model: str | None = None) -> Callable[[UnknownEventError], None]:
        """The on_unknown_event callback of a client serving ``model``."""

        def report(error: UnknownEventError) -> None:
            self.record(error, model)

        return report

    def record(self, error: UnknownEventError, model: str | None = None) -> None:
        """Write the report's line, or count it as a repeat of a line written within the window."""
        client = _identifier(error.client)
        event_type = _identifier(error.event_type or "unknown")
        key = (client, event_type, model or "")
        now = self._clock()
        with self._lock:
            seen = self._seen.get(key)
            if seen is not None and now - seen[0] < self._window_s:
                self._seen[key] = (seen[0], seen[1] + 1)
                return
            if seen is None and len(self._seen) >= _MAX_KEYS:
                self._seen.clear()
            repeats = seen[1] if seen is not None else 0
            self._seen[key] = (now, 0)
        line = f"MMSP skipped an unknown event: client {client}, event {event_type}"
        if model:
            line += f", model {_identifier(model)}"
        if repeats:
            line += f" ({repeats} more since the last line)"
        self._write(line)
