// Copyright 2025 Prism Shadow. and/or its affiliates
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

import { describe, expect, test } from "@jest/globals";
import {
  computeCost,
  listSupportedModels,
  priceOf,
  type Modality,
  type ModelPricing,
} from "../src/registry";
import {
  emptyModalityCounts,
  textCounts,
  type ModalityCounts,
  type UsageMetadata,
  type UsageModality,
} from "../src/types";

const counts = (c: Partial<ModalityCounts>): ModalityCounts => ({
  ...emptyModalityCounts(),
  ...c,
});

const usage = (u: Partial<UsageMetadata>): UsageMetadata => ({
  cached_tokens: null,
  prompt_tokens: null,
  thoughts_tokens: null,
  response_tokens: null,
  ...u,
});

// the price modality a catalog modality is billed in: an embedding is priced as text, and the
// pages a web tool answers with by the call
const PRICED_AS: Record<Modality, UsageModality> = {
  Text: "text",
  Image: "image",
  Video: "video",
  Audio: "audio",
  Embed: "text",
  Web: "tool",
};

describe("priceOf", () => {
  const pricing: ModelPricing = {
    currency: "USD",
    prompt_tokens: { text: 5, image: 8 },
    response_tokens: { text: 10, image: 30, tool: 0.01 },
    cached_tokens: { text: 1.25 },
  };

  test("a modality a set does not list costs the set's text price", () => {
    expect(priceOf(pricing, "prompt_tokens", "image")).toBe(8);
    expect(priceOf(pricing, "prompt_tokens", "audio")).toBe(5);
    expect(priceOf(pricing, "response_tokens", "video")).toBe(10);
  });

  test("a cache hit falls back to the cached text price, then to the prompt set", () => {
    expect(priceOf(pricing, "cached_tokens", "image")).toBe(1.25);
    expect(
      priceOf(
        { ...pricing, cached_tokens: { image: 2 } },
        "cached_tokens",
        "text",
      ),
    ).toBe(5);
    expect(
      priceOf(
        { ...pricing, cached_tokens: { image: 2 } },
        "cached_tokens",
        "image",
      ),
    ).toBe(2);
    const { cached_tokens: _cached, ...uncached } = pricing;
    expect(priceOf(uncached, "cached_tokens", "image")).toBe(8);
    expect(priceOf(uncached, "cached_tokens", "audio")).toBe(5);
  });

  test("a call is priced only where the response set lists tool", () => {
    expect(priceOf(pricing, "response_tokens", "tool")).toBe(0.01);
    expect(
      priceOf(
        {
          currency: "USD",
          prompt_tokens: { text: 3 },
          response_tokens: { text: 15 },
        },
        "response_tokens",
        "tool",
      ),
    ).toBeUndefined();
  });

  test("a modality priced nowhere has no price", () => {
    const imageOnly: ModelPricing = {
      currency: "USD",
      prompt_tokens: { text: 0 },
      response_tokens: { image: 20 },
    };
    expect(priceOf(imageOnly, "response_tokens", "text")).toBeUndefined();
  });
});

describe("computeCost", () => {
  test("prices every bucket by modality, thinking at the response prices", () => {
    // Nano Banana 2.1: $1.50 input, $7.50 text output and thinking, $30 image output
    const pricing: ModelPricing = {
      currency: "USD",
      prompt_tokens: { text: 1.5 },
      response_tokens: { text: 7.5, image: 30 },
    };
    const cost = computeCost(
      usage({
        prompt_tokens: counts({ text: 1000, image: 1000 }),
        thoughts_tokens: textCounts(2000),
        response_tokens: counts({ text: 100, image: 1120 }),
      }),
      pricing,
    );
    expect(cost).toBeCloseTo((2000 * 1.5 + 2100 * 7.5 + 1120 * 30) / 1e6, 12);
  });

  test("a cache hit costs the prompt price where the row lists no cached price", () => {
    const pricing: ModelPricing = {
      currency: "USD",
      prompt_tokens: { text: 2 },
      response_tokens: { text: 8 },
    };
    expect(
      computeCost(usage({ cached_tokens: textCounts(1_000_000) }), pricing),
    ).toBeCloseTo(2, 12);
    expect(
      computeCost(usage({ cached_tokens: textCounts(1_000_000) }), {
        ...pricing,
        cached_tokens: { text: 0.2 },
      }),
    ).toBeCloseTo(0.2, 12);
  });

  test("bills each tool call at the per-call price, not per million", () => {
    const pricing: ModelPricing = {
      currency: "USD",
      prompt_tokens: { text: 3 },
      response_tokens: { text: 15, tool: 0.005 },
    };
    expect(
      computeCost(usage({ response_tokens: counts({ tool: 4 }) }), pricing),
    ).toBeCloseTo(0.02, 12);
  });

  test("a call on a row that lists no per-call price costs nothing", () => {
    const pricing: ModelPricing = {
      currency: "USD",
      prompt_tokens: { text: 3 },
      response_tokens: { text: 15 },
    };
    expect(
      computeCost(usage({ response_tokens: counts({ tool: 3 }) }), pricing),
    ).toBe(0);
  });

  test("null buckets count as zero", () => {
    const pricing: ModelPricing = {
      currency: "USD",
      prompt_tokens: { text: 3 },
      response_tokens: { text: 15 },
    };
    expect(computeCost(usage({}), pricing)).toBe(0);
    expect(
      computeCost(usage({ prompt_tokens: textCounts(1_000_000) }), pricing),
    ).toBeCloseTo(3, 12);
  });
});

describe("the registry's prices", () => {
  test("every row prices each modality it inputs and outputs, in either currency", () => {
    const keys = new Set(["text", "image", "video", "audio", "tool"]);
    for (const currency of ["USD", "CNY"] as const) {
      const unpriced = listSupportedModels(currency)
        .filter((entry) => {
          const pricing = entry.pricing;
          const sets = [
            pricing.prompt_tokens,
            pricing.response_tokens,
            ...(pricing.cached_tokens ? [pricing.cached_tokens] : []),
          ];
          return (
            pricing.currency !== currency ||
            sets.some(
              (set) =>
                Object.keys(set).length === 0 ||
                Object.entries(set).some(
                  ([key, value]) =>
                    !keys.has(key) || typeof value !== "number" || value < 0,
                ),
            ) ||
            entry.input_modalities.some(
              (m) =>
                priceOf(pricing, "prompt_tokens", PRICED_AS[m]) === undefined,
            ) ||
            entry.output_modalities.some(
              (m) =>
                priceOf(pricing, "response_tokens", PRICED_AS[m]) === undefined,
            )
          );
        })
        .map((entry) => [entry.model, entry.base_url]);
      expect(unpriced).toEqual([]);
    }
  });

  const google = "https://generativelanguage.googleapis.com";
  const pricingOf = (
    model: string,
    baseUrl: string,
    currency: "USD" | "CNY" = "USD",
  ) =>
    listSupportedModels(currency).find(
      (entry) => entry.model === model && entry.base_url === baseUrl,
    )?.pricing;

  test("a vendor's modality prices are stored by modality", () => {
    // Google lists Gemini Omni's text output and thinking at $9 beside its $12 video, and no cache price
    expect(pricingOf("gemini-omni-1.2-flash", google)).toEqual({
      currency: "USD",
      prompt_tokens: { text: 1.5 },
      response_tokens: { text: 9.0, video: 12.0 },
    });
    // OpenAI bills GPT Image's image input apart from its text input, and lists no text output
    expect(
      pricingOf("gpt-image-2.6-flare", "https://api.openai.com/v1"),
    ).toEqual({
      currency: "USD",
      prompt_tokens: { text: 5.0, image: 8.0 },
      response_tokens: { image: 30.0 },
      cached_tokens: { text: 1.25, image: 2.0 },
    });
  });

  const openrouter = "https://openrouter.ai/api/v1";
  const fireworks = "https://api.fireworks.ai/inference/v1";
  const opencodeGo = "https://opencode.ai/inference/go/openai/v1";
  const tokendance = "https://tokendance.space/gateway/v1";
  const atlascloud = "https://api.atlascloud.ai/v1";
  const siliconflow = "https://api.siliconflow.cn/v1";
  const dashscope = "https://dashscope.aliyuncs.com/compatible-mode/v1";
  test.each<[string, string, number, number, number]>([
    [openrouter, "moonshotai/kimi-k3.2-flash", 0.3, 1.2, 0.006],
    [openrouter, "prime-intellect/intellect-4", 0.1, 0.4, 0.01],
    [openrouter, "tencent/hy4.1-flash", 0.07, 0.281, 0.003],
    [opencodeGo, "deepseek-v4.1-flash-fast", 0.3, 1.2, 0.006],
    [opencodeGo, "hy4-flash", 0.07, 0.281, 0.003],
    [tokendance, "qwen3.8-omni-flash", 0.114286, 0.385714, 0.014286],
    [atlascloud, "openai/gpt-6.3-astra", 10.0, 40.0, 0.4],
    [atlascloud, "zai-org/glm-5.4", 1.4, 4.4, 0.26],
    [siliconflow, "tencent/Hy4.1-flash", 0.071429, 0.285714, 0.002857],
    [dashscope, "kimi/kimi-k3.2-flash", 0.285714, 1.142857, 0.005714],
    [fireworks, "accounts/fireworks/models/kimi-k3p2-flash", 0.3, 1.2, 0.006],
    [fireworks, "accounts/fireworks/models/hy4p1-flash", 0.07, 0.281, 0.003],
    [
      fireworks,
      "accounts/fireworks/models/deepseek-v4p1-flash-1214",
      0.15,
      0.6,
      0.003,
    ],
    [
      fireworks,
      "accounts/fireworks/models/deepseek-v4p1-flash-1017",
      0.3,
      1.2,
      0.006,
    ],
  ])(
    "%s uses list rates before discounts for %s",
    (baseUrl, model, prompt, response, cached) => {
      expect(pricingOf(model, baseUrl)).toEqual({
        currency: "USD",
        prompt_tokens: { text: prompt },
        response_tokens: { text: response },
        cached_tokens: { text: cached },
      });
    },
  );

  test("an embedding is priced on its input alone", () => {
    expect(pricingOf("gemini-embedding-2", google)).toEqual({
      currency: "USD",
      prompt_tokens: { text: 0.2 },
      response_tokens: { text: 0.0 },
    });
  });

  test("a model billed by the image prices the 1,000 image tokens its client counts for one", () => {
    const seedream = pricingOf(
      "seedream-5.0-lite",
      "https://tokendance.space/gateway/v1",
      "CNY",
    );
    expect(seedream?.prompt_tokens).toEqual({ text: 0 });
    expect(seedream?.response_tokens.image).toBeCloseTo(220.0, 4);
    expect(seedream?.response_tokens.text).toBeUndefined();
  });

  test("a web tool billed by the request prices the call", () => {
    const search = pricingOf(
      "deepseek-search",
      "https://api.deepseek.com",
      "CNY",
    );
    expect(search?.response_tokens.tool).toBeCloseTo(0.005, 8);
    const cost = computeCost(
      usage({ response_tokens: counts({ tool: 2 }) }),
      search as ModelPricing,
    );
    expect(cost).toBeCloseTo(0.01, 8);
  });

  test("the search calls a chat model's client counts cost nothing", () => {
    // Anthropic's web search, Google's grounding and Perplexity's search, billed on top of the
    // tokens, on the vendor's endpoint and through a gateway or the relay
    const searches = usage({ response_tokens: counts({ tool: 2 }) });
    const rows: [string, string, "USD" | "CNY"][] = [
      ["claude-opus-5-5", "https://api.anthropic.com", "USD"],
      ["gemini-4-neon", google, "USD"],
      ["gemini-nano-banana-2.1", google, "USD"],
      ["perplexity/sonar", openrouter, "USD"],
      ["minimax-m3.1-flash", "https://tokendance.space/gateway", "CNY"],
      ["gemini-4-argon", "https://go.penguin.ooo/api/v1", "USD"],
    ];
    for (const [model, baseUrl, currency] of rows) {
      const pricing = pricingOf(model, baseUrl, currency);
      expect(pricing).toBeDefined();
      expect(
        priceOf(pricing as ModelPricing, "response_tokens", "tool"),
      ).toBeUndefined();
      expect(computeCost(searches, pricing as ModelPricing)).toBe(0);
    }
  });

  test("only a web tool prices a call", () => {
    const priced = listSupportedModels()
      .filter((entry) => entry.pricing.response_tokens.tool !== undefined)
      .filter((entry) => !entry.output_modalities.includes("Web"))
      .map((entry) => [entry.model, entry.base_url]);
    expect(priced).toEqual([]);
  });
});
