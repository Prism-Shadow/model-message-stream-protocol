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

from mmsp import UnknownEventError
from mmsp.integration.unknown_event_log import UnknownEventLog


class _Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def _report(event_type: str | None, client: str = "OpenaiChatClient") -> UnknownEventError:
    return UnknownEventError(client, '{"note": "the user\'s secret text"}', event_type)


def test_a_report_is_one_line_naming_client_event_type_and_model_and_never_the_event():
    lines: list[str] = []
    log = UnknownEventLog(write=lines.append)

    log.reporter("glm-5.2")(_report("chat.completion.chunk/images"))

    assert lines == [
        "MMSP skipped an unknown event: client OpenaiChatClient, event chat.completion.chunk/images, model glm-5.2"
    ]


def test_a_repeat_within_the_window_is_counted_and_the_next_line_carries_the_count():
    lines: list[str] = []
    clock = _Clock()
    log = UnknownEventLog(write=lines.append, clock=clock, window_s=60)
    report = log.reporter("glm-5.2")

    for _ in range(5):
        report(_report("gateway.cost"))
    clock.now = 61
    report(_report("gateway.cost"))

    assert lines == [
        "MMSP skipped an unknown event: client OpenaiChatClient, event gateway.cost, model glm-5.2",
        "MMSP skipped an unknown event: client OpenaiChatClient, event gateway.cost, model glm-5.2"
        " (4 more since the last line)",
    ]


def test_another_event_type_or_model_gets_its_own_line():
    lines: list[str] = []
    log = UnknownEventLog(write=lines.append)

    log.reporter("glm-5.2")(_report("gateway.cost"))
    log.reporter("glm-5.2")(_report("gateway.ping"))
    log.reporter("kimi-k3")(_report("gateway.cost"))

    assert len(lines) == 3


def test_an_event_type_is_written_as_a_short_identifier_and_a_missing_one_as_unknown():
    lines: list[str] = []
    log = UnknownEventLog(write=lines.append)

    log.record(_report('x" y\nz' + "a" * 200))
    log.record(_report(None))

    assert lines[0] == "MMSP skipped an unknown event: client OpenaiChatClient, event x??y?z" + "a" * 74
    assert lines[1] == "MMSP skipped an unknown event: client OpenaiChatClient, event unknown"
