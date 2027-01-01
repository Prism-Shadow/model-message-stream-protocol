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

import pytest

from mmsp import (
    ModalityCounts,
    ModelPricing,
    UsageMetadata,
    compute_cost,
    empty_modality_counts,
    list_supported_models,
    price_of,
    text_counts,
)


def _counts(**values: int) -> ModalityCounts:
    return {**empty_modality_counts(), **values}  # type: ignore[typeddict-item]


def _usage(**buckets: ModalityCounts | None) -> UsageMetadata:
    usage: UsageMetadata = {
        "cached_tokens": None,
        "prompt_tokens": None,
        "thoughts_tokens": None,
        "response_tokens": None,
    }
    usage.update(buckets)  # type: ignore[typeddict-item]
    return usage


# the price modality a catalog modality is billed in: an embedding is priced as text, and the pages
# a web tool answers with by the call
_PRICED_AS = {"Text": "text", "Image": "image", "Video": "video", "Audio": "audio", "Embed": "text", "Web": "tool"}

_PRICING: ModelPricing = {
    "currency": "USD",
    "prompt_tokens": {"text": 5, "image": 8},
    "response_tokens": {"text": 10, "image": 30, "tool": 0.01},
    "cached_tokens": {"text": 1.25},
}


def test_a_modality_a_set_does_not_list_costs_the_sets_text_price():
    assert price_of(_PRICING, "prompt_tokens", "image") == 8
    assert price_of(_PRICING, "prompt_tokens", "audio") == 5
    assert price_of(_PRICING, "response_tokens", "video") == 10


def test_a_cache_hit_falls_back_to_the_cached_text_price_then_to_the_prompt_set():
    assert price_of(_PRICING, "cached_tokens", "image") == 1.25
    assert price_of({**_PRICING, "cached_tokens": {"image": 2}}, "cached_tokens", "text") == 5
    assert price_of({**_PRICING, "cached_tokens": {"image": 2}}, "cached_tokens", "image") == 2
    uncached = {key: value for key, value in _PRICING.items() if key != "cached_tokens"}
    assert price_of(uncached, "cached_tokens", "image") == 8
    assert price_of(uncached, "cached_tokens", "audio") == 5


def test_a_call_is_priced_only_where_the_response_set_lists_tool():
    assert price_of(_PRICING, "response_tokens", "tool") == 0.01
    plain: ModelPricing = {"currency": "USD", "prompt_tokens": {"text": 3}, "response_tokens": {"text": 15}}
    assert price_of(plain, "response_tokens", "tool") is None


def test_a_modality_priced_nowhere_has_no_price():
    image_only: ModelPricing = {"currency": "USD", "prompt_tokens": {"text": 0}, "response_tokens": {"image": 20}}
    assert price_of(image_only, "response_tokens", "text") is None


def test_compute_cost_prices_every_bucket_by_modality_thinking_at_the_response_prices():
    # Nano Banana 2.1: $1.50 input, $7.50 text output and thinking, $30 image output
    pricing: ModelPricing = {
        "currency": "USD",
        "prompt_tokens": {"text": 1.5},
        "response_tokens": {"text": 7.5, "image": 30},
    }
    cost = compute_cost(
        _usage(
            prompt_tokens=_counts(text=1000, image=1000),
            thoughts_tokens=text_counts(2000),
            response_tokens=_counts(text=100, image=1120),
        ),
        pricing,
    )
    assert cost == pytest.approx((2000 * 1.5 + 2100 * 7.5 + 1120 * 30) / 1e6, abs=1e-12)


def test_a_cache_hit_costs_the_prompt_price_where_the_row_lists_no_cached_price():
    pricing: ModelPricing = {"currency": "USD", "prompt_tokens": {"text": 2}, "response_tokens": {"text": 8}}
    assert compute_cost(_usage(cached_tokens=text_counts(1_000_000)), pricing) == pytest.approx(2, abs=1e-12)
    priced = {**pricing, "cached_tokens": {"text": 0.2}}
    assert compute_cost(_usage(cached_tokens=text_counts(1_000_000)), priced) == pytest.approx(0.2, abs=1e-12)


def test_compute_cost_bills_each_tool_call_at_the_per_call_price_not_per_million():
    pricing: ModelPricing = {
        "currency": "USD",
        "prompt_tokens": {"text": 3},
        "response_tokens": {"text": 15, "tool": 0.005},
    }
    assert compute_cost(_usage(response_tokens=_counts(tool=4)), pricing) == pytest.approx(0.02, abs=1e-12)


def test_a_call_on_a_row_that_lists_no_per_call_price_costs_nothing():
    pricing: ModelPricing = {"currency": "USD", "prompt_tokens": {"text": 3}, "response_tokens": {"text": 15}}
    assert compute_cost(_usage(response_tokens=_counts(tool=3)), pricing) == 0


def test_null_buckets_count_as_zero():
    pricing: ModelPricing = {"currency": "USD", "prompt_tokens": {"text": 3}, "response_tokens": {"text": 15}}
    assert compute_cost(_usage(), pricing) == 0
    assert compute_cost(_usage(prompt_tokens=text_counts(1_000_000)), pricing) == pytest.approx(3, abs=1e-12)


@pytest.mark.parametrize("currency", ["USD", "CNY"])
def test_every_row_prices_each_modality_it_inputs_and_outputs(currency):
    keys = {"text", "image", "video", "audio", "tool"}
    unpriced = []
    for entry in list_supported_models(currency=currency):
        pricing = entry["pricing"]
        sets = [pricing["prompt_tokens"], pricing["response_tokens"]]
        if "cached_tokens" in pricing:
            sets.append(pricing["cached_tokens"])
        if (
            pricing["currency"] != currency
            or any(
                not prices
                or any(
                    key not in keys or not isinstance(value, float | int) or value < 0 for key, value in prices.items()
                )
                for prices in sets
            )
            or any(price_of(pricing, "prompt_tokens", _PRICED_AS[m]) is None for m in entry["input_modalities"])
            or any(price_of(pricing, "response_tokens", _PRICED_AS[m]) is None for m in entry["output_modalities"])
        ):
            unpriced.append((entry["model"], entry["base_url"]))
    assert unpriced == []


def _pricing_of(model: str, base_url: str, currency: str = "USD") -> ModelPricing:
    return next(
        entry["pricing"]
        for entry in list_supported_models(currency=currency)
        if entry["model"] == model and entry["base_url"] == base_url
    )


_GOOGLE = "https://generativelanguage.googleapis.com"


def test_a_vendors_modality_prices_are_stored_by_modality():
    # Google lists Gemini Omni's text output and thinking at $9 beside its $12 video, and no cache price
    assert _pricing_of("gemini-omni-1.2-flash", _GOOGLE) == {
        "currency": "USD",
        "prompt_tokens": {"text": 1.5},
        "response_tokens": {"text": 9.0, "video": 12.0},
    }
    # OpenAI bills GPT Image's image input apart from its text input, and lists no text output
    assert _pricing_of("gpt-image-2.6-flare", "https://api.openai.com/v1") == {
        "currency": "USD",
        "prompt_tokens": {"text": 5.0, "image": 8.0},
        "response_tokens": {"image": 30.0},
        "cached_tokens": {"text": 1.25, "image": 2.0},
    }


_OPENROUTER = "https://openrouter.ai/api/v1"
_FIREWORKS = "https://api.fireworks.ai/inference/v1"
_OPENCODE_GO = "https://opencode.ai/inference/go/openai/v1"
_TOKENDANCE = "https://tokendance.space/gateway/v1"
_ATLASCLOUD = "https://api.atlascloud.ai/v1"
_SILICONFLOW = "https://api.siliconflow.cn/v1"
_DASHSCOPE = "https://dashscope.aliyuncs.com/compatible-mode/v1"


@pytest.mark.parametrize(
    ("base_url", "model", "prompt", "response", "cached"),
    [
        (_OPENROUTER, "moonshotai/kimi-k3.2-flash", 0.3, 1.2, 0.006),
        (_OPENROUTER, "prime-intellect/intellect-4", 0.1, 0.4, 0.01),
        (_OPENROUTER, "tencent/hy4.1-flash", 0.07, 0.281, 0.003),
        (_OPENCODE_GO, "deepseek-v4.1-flash-fast", 0.3, 1.2, 0.006),
        (_OPENCODE_GO, "hy4-flash", 0.07, 0.281, 0.003),
        (_TOKENDANCE, "qwen3.8-omni-flash", 0.114286, 0.385714, 0.014286),
        (_ATLASCLOUD, "openai/gpt-6.3-astra", 10.0, 40.0, 0.4),
        (_ATLASCLOUD, "zai-org/glm-5.4", 1.4, 4.4, 0.26),
        (_SILICONFLOW, "tencent/Hy4.1-flash", 0.071429, 0.285714, 0.002857),
        (_DASHSCOPE, "kimi/kimi-k3.2-flash", 0.285714, 1.142857, 0.005714),
        (_FIREWORKS, "accounts/fireworks/models/kimi-k3p2-flash", 0.3, 1.2, 0.006),
        (_FIREWORKS, "accounts/fireworks/models/hy4p1-flash", 0.07, 0.281, 0.003),
        (_FIREWORKS, "accounts/fireworks/models/deepseek-v4p1-flash-1214", 0.15, 0.6, 0.003),
        (_FIREWORKS, "accounts/fireworks/models/deepseek-v4p1-flash-1017", 0.3, 1.2, 0.006),
    ],
)
def test_gateway_uses_list_rates_before_discounts(base_url, model, prompt, response, cached):
    assert _pricing_of(model, base_url) == {
        "currency": "USD",
        "prompt_tokens": {"text": prompt},
        "response_tokens": {"text": response},
        "cached_tokens": {"text": cached},
    }


def test_an_embedding_is_priced_on_its_input_alone():
    assert _pricing_of("gemini-embedding-2", _GOOGLE) == {
        "currency": "USD",
        "prompt_tokens": {"text": 0.2},
        "response_tokens": {"text": 0.0},
    }


def test_a_model_billed_by_the_image_prices_the_1000_image_tokens_its_client_counts_for_one():
    seedream = _pricing_of("seedream-5.0-lite", "https://tokendance.space/gateway/v1", "CNY")
    assert seedream["prompt_tokens"] == {"text": 0.0}
    assert seedream["response_tokens"]["image"] == pytest.approx(220.0, abs=1e-4)
    assert "text" not in seedream["response_tokens"]


def test_a_web_tool_billed_by_the_request_prices_the_call():
    search = _pricing_of("deepseek-search", "https://api.deepseek.com", "CNY")
    assert search["response_tokens"]["tool"] == pytest.approx(0.005, abs=1e-8)
    assert compute_cost(_usage(response_tokens=_counts(tool=2)), search) == pytest.approx(0.01, abs=1e-8)


# Anthropic's web search, Google's grounding and Perplexity's search, billed on top of the tokens, on
# the vendor's endpoint and through a gateway or the relay
@pytest.mark.parametrize(
    ("model", "base_url", "currency"),
    [
        ("claude-opus-5-5", "https://api.anthropic.com", "USD"),
        ("gemini-4-neon", _GOOGLE, "USD"),
        ("gemini-nano-banana-2.1", _GOOGLE, "USD"),
        ("perplexity/sonar", _OPENROUTER, "USD"),
        ("minimax-m3.1-flash", "https://tokendance.space/gateway", "CNY"),
        ("gemini-4-argon", "https://go.penguin.ooo/api/v1", "USD"),
    ],
)
def test_the_search_calls_a_chat_models_client_counts_cost_nothing(model, base_url, currency):
    pricing = _pricing_of(model, base_url, currency)
    assert price_of(pricing, "response_tokens", "tool") is None
    assert compute_cost(_usage(response_tokens=_counts(tool=2)), pricing) == 0


def test_only_a_web_tool_prices_a_call():
    priced = [
        (entry["model"], entry["base_url"])
        for entry in list_supported_models()
        if "tool" in entry["pricing"]["response_tokens"] and "Web" not in entry["output_modalities"]
    ]
    assert priced == []
