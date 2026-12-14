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
The thinking-level mapping of openai-chat-vllm-adapter: the chat_template_kwargs each level sends to a
model served by vLLM (MMSP-RFC-0014). It imports no SDK, mirroring thinking.ts.
"""

from typing import Any

from ..types import ThinkingLevel


# vLLM passes chat_template_kwargs straight to the served model's chat template, so the
# switch that turns thinking on is whatever that template happens to read. Each profile
# below maps an MMSP level onto one family's kwargs; an empty mapping means the
# request carries no chat_template_kwargs at all.
#
# The OpenAI SDK's create() takes no chat_template_kwargs keyword, so the kwargs ride in
# its extra_body, which the SDK merges into the request body at top level, where vLLM
# reads them.
#
# The upstream artifacts these profiles are read off, and the clamping those artifacts
# force, are snapshotted in llmsdk_docs/openai_chat_vllm_adapter/. Update that snapshot
# whenever a model is added here.

# Qwen3 templates read a single enable_thinking boolean and no effort key at all.
_QWEN3_THINKING: dict[ThinkingLevel, dict[str, Any]] = {
    ThinkingLevel.NONE: {"enable_thinking": False},
    ThinkingLevel.LOW: {"enable_thinking": True},
    ThinkingLevel.MEDIUM: {"enable_thinking": True},
    ThinkingLevel.HIGH: {"enable_thinking": True},
    ThinkingLevel.XHIGH: {"enable_thinking": True},
    ThinkingLevel.MAX: {"enable_thinking": True},
}

# Qwen3.8-27B and Qwen3.8-Flash-Next ship the same chat template, byte for byte, so they
# share a profile. It keeps enable_thinking as the off switch and takes its adaptive modes
# as reasoning_effort, validated against low/medium/xhigh, so high and max clamp to xhigh.
# The template defaults the key to xhigh, so a model on this template that is not sent the
# key runs every level at full effort.
_QWEN3_8_THINKING: dict[ThinkingLevel, dict[str, Any]] = {
    ThinkingLevel.NONE: {"enable_thinking": False},
    ThinkingLevel.LOW: {"reasoning_effort": "low"},
    ThinkingLevel.MEDIUM: {"reasoning_effort": "medium"},
    ThinkingLevel.HIGH: {"reasoning_effort": "xhigh"},
    ThinkingLevel.XHIGH: {"reasoning_effort": "xhigh"},
    ThinkingLevel.MAX: {"reasoning_effort": "xhigh"},
}

# DeepSeek V4 publishes no chat template; vLLM reads a thinking flag paired with
# reasoning_effort, and thinking is off whenever the flag is absent, which is what NONE
# sends. DeepSeek-V4-Pro and DeepSeek-V4-Flash share an encoding module that asserts
# reasoning_effort in ['max', None, 'high'], so low is a failed request rather than a
# weaker answer and high is the lowest value they take. That module then branches on 'max'
# alone, which means LOW through XHIGH all render the same prompt on these two models.
_DEEPSEEK_V4_PRO_FLASH_THINKING: dict[ThinkingLevel, dict[str, Any]] = {
    ThinkingLevel.NONE: {},
    ThinkingLevel.LOW: {"thinking": True, "reasoning_effort": "high"},
    ThinkingLevel.MEDIUM: {"thinking": True, "reasoning_effort": "high"},
    ThinkingLevel.HIGH: {"thinking": True, "reasoning_effort": "high"},
    ThinkingLevel.XHIGH: {"thinking": True, "reasoning_effort": "high"},
    ThinkingLevel.MAX: {"thinking": True, "reasoning_effort": "max"},
}

# DeepSeek-V4-Flash-Vision-Exp ships a different copy of that encoding module, one that
# validates reasoning_effort against a low/high/max table, so it keeps the finer scale;
# medium and xhigh clamp to high.
_DEEPSEEK_V4_VISION_EXP_THINKING: dict[ThinkingLevel, dict[str, Any]] = {
    ThinkingLevel.NONE: {},
    ThinkingLevel.LOW: {"thinking": True, "reasoning_effort": "low"},
    ThinkingLevel.MEDIUM: {"thinking": True, "reasoning_effort": "high"},
    ThinkingLevel.HIGH: {"thinking": True, "reasoning_effort": "high"},
    ThinkingLevel.XHIGH: {"thinking": True, "reasoning_effort": "high"},
    ThinkingLevel.MAX: {"thinking": True, "reasoning_effort": "max"},
}

# Keys are matched as substrings of the lowercased model id, so a served id keeps whatever
# prefix the deployment gave it (Qwen/Qwen3.6-35B-A3B, deepseek-ai/DeepSeek-V4-Pro). The
# first match wins, so a key that contains another must come first: deepseek-v4-flash is a
# prefix of deepseek-v4-flash-vision-exp.
_MODEL_THINKING_PROFILES: tuple[tuple[str, dict[ThinkingLevel, dict[str, Any]]], ...] = (
    ("qwen3.8-flash-next", _QWEN3_8_THINKING),
    ("qwen3.8-27b", _QWEN3_8_THINKING),
    ("qwen3.6-35b-a3b", _QWEN3_THINKING),
    ("qwen3.5-0.8b", _QWEN3_THINKING),
    ("qwen3.5-9b", _QWEN3_THINKING),
    ("deepseek-v4-flash-vision-exp", _DEEPSEEK_V4_VISION_EXP_THINKING),
    ("deepseek-v4-pro", _DEEPSEEK_V4_PRO_FLASH_THINKING),
    ("deepseek-v4-flash", _DEEPSEEK_V4_PRO_FLASH_THINKING),
)

# What a request without chat_template_kwargs runs at, read off each template: Qwen3.5-0.8B thinks
# only when enable_thinking is true, Qwen3.5-9B and Qwen3.6-35B-A3B think, Qwen3.8 defaults
# reasoning_effort to xhigh, and DeepSeek V4 thinks only with the thinking flag
# (llmsdk_docs/openai_chat_vllm_adapter/). A model outside the table is not known.
_MODEL_DEFAULT_THINKING: tuple[tuple[str, ThinkingLevel], ...] = (
    ("qwen3.8-flash-next", ThinkingLevel.XHIGH),
    ("qwen3.8-27b", ThinkingLevel.XHIGH),
    ("qwen3.6-35b-a3b", ThinkingLevel.LOW),
    ("qwen3.5-0.8b", ThinkingLevel.NONE),
    ("qwen3.5-9b", ThinkingLevel.LOW),
    ("deepseek-v4-flash-vision-exp", ThinkingLevel.NONE),
    ("deepseek-v4-pro", ThinkingLevel.NONE),
    ("deepseek-v4-flash", ThinkingLevel.NONE),
)


def thinking_chat_template_kwargs(model: str, thinking_level: ThinkingLevel) -> dict[str, Any]:
    """Return the chat_template_kwargs this model's template reads for the level.

    A model outside the table falls back to Qwen3's enable_thinking, the most
    widespread of the conventions and inert on a template that ignores the key.
    """
    lowered = model.lower()
    for name, profile in _MODEL_THINKING_PROFILES:
        if name in lowered:
            return dict(profile[thinking_level])

    return dict(_QWEN3_THINKING[thinking_level])


def thinking_params(model: str, level: ThinkingLevel) -> dict[str, Any] | None:
    """The chat_template_kwargs a request at this level sends; none where the mapping is empty."""
    chat_template_kwargs = thinking_chat_template_kwargs(model, level)
    return {"chat_template_kwargs": chat_template_kwargs} if chat_template_kwargs else None


def default_thinking_level(model: str) -> ThinkingLevel | None:
    """The level a request without chat_template_kwargs runs at, for the models in the table."""
    lowered = model.lower()
    return next((level for name, level in _MODEL_DEFAULT_THINKING if name in lowered), None)
