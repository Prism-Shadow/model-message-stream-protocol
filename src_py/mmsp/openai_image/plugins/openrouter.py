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

from typing import Any

from ...plugin import ClientPlugin
from ...types import UniConfig


class OpenRouterPlugin(ClientPlugin):
    """
    What OpenRouter's images endpoint needs of an OpenAI Images request, and what it bills.

    OpenRouter has no `/images/edits` (404, verified live 2026-11-28): its images endpoint takes the
    reference images as `input_references`, each a `{"type": "image_url", "image_url": {"url"}}`
    holding an HTTP(S) or data URL. Seedream is billed by the image, whatever tokens the answer
    reports: each generated image ($0.018 for a 1024x1024 image of 4,096 tokens on Seedream 5.0
    Flash) and each reference image sent ($0.008 on Seedream 5.5, nothing on 5.0 Flash), so its usage
    counts 1,000 image tokens of the response per generated image and 1,000 image tokens of the
    prompt per reference, the prompt's text none (MMSP-RFC-0012 §6).
    """

    hosts = ("openrouter.ai",)

    async def on_request(self, config: UniConfig, request: dict[str, Any]) -> None:
        if request["path"] == "/images/edits":
            request["path"] = "/images/generations"
            request["body"]["input_references"] = [
                {"type": "image_url", "image_url": {"url": image["image_url"]}}
                for image in request["body"].pop("images")
            ]

    def on_wire_event(self, wire_event: Any) -> None:
        if "bytedance-seed/seedream-" in self.model.lower():
            references = 1000 * wire_event.get("reference_images", 0)
            images = 1000 * len(wire_event["data"])
            wire_event["usage"] = {
                "input_tokens": references,
                "input_tokens_details": {"image_tokens": references},
                "output_tokens": images,
                "output_tokens_details": {"image_tokens": images},
            }
