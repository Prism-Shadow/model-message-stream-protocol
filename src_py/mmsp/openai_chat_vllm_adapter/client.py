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

from ..openai_chat import OpenaiChatClient
from ..types import ThinkingLevel, UniConfig
from . import thinking as vllm_thinking


class OpenaiChatVllmAdapterClient(OpenaiChatClient):
    """Models served through vLLM's OpenAI-compatible Chat Completions API."""

    _CLIENT_TYPE = "openai-chat-vllm-adapter"
    _thinking = vllm_thinking

    def _thinking_chat_template_kwargs(self, thinking_level: ThinkingLevel) -> dict[str, Any]:
        """Return the chat_template_kwargs this model's template reads for the level.

        A model outside the table falls back to Qwen3's enable_thinking, the most
        widespread of the conventions and inert on a template that ignores the key.
        """
        return vllm_thinking.thinking_chat_template_kwargs(self._model, thinking_level)

    def transform_uni_config_to_model_config(self, config: UniConfig) -> dict[str, Any]:
        """Map MMSP's level onto the thinking switch this model's chat template reads."""
        vllm_config = super().transform_uni_config_to_model_config(config)

        if config.get("thinking_level") is not None:
            chat_template_kwargs = self._thinking_chat_template_kwargs(config["thinking_level"])
            if chat_template_kwargs:
                vllm_config.setdefault("extra_body", {})["chat_template_kwargs"] = chat_template_kwargs

        return vllm_config
