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

import { expect, describe, test } from "@jest/globals";
import { AutoLLMClient, ThinkingLevel, UniConfig } from "../src";

// Not every Gemini model accepts every thinking level (verified live 2026-07-24;
// see llmsdk_docs/gemini4/docs/thinking.md): pro models reject "minimal"
// (gemini-3-pro also "medium") and image models accept only "minimal" and
// "high". Unsupported levels must clamp to the closest supported one, never error. "minimal" is
// never sent: it still thinks, so `none` runs as the lowest level above it (MMSP-RFC-0014 §3.1).
const GEMINI3_THINKING_LEVEL_CASES: Array<
  [string, ThinkingLevel, string | undefined]
> = [
  ["gemini-3.1-pro-preview", ThinkingLevel.NONE, "low"],
  ["gemini-3.1-pro-preview", ThinkingLevel.LOW, "low"],
  ["gemini-3.1-pro-preview", ThinkingLevel.MEDIUM, "medium"],
  ["gemini-3.1-pro-preview", ThinkingLevel.HIGH, "high"],
  ["gemini-3.1-pro-preview", ThinkingLevel.XHIGH, "high"],
  ["gemini-3.1-pro-preview", ThinkingLevel.MAX, "high"],
  ["gemini-3-pro-preview", ThinkingLevel.NONE, "low"],
  ["gemini-3-pro-preview", ThinkingLevel.MEDIUM, "high"],
  ["gemini-3.1-flash-image", ThinkingLevel.NONE, "high"],
  ["gemini-3.1-flash-image", ThinkingLevel.LOW, "high"],
  ["gemini-3.1-flash-image", ThinkingLevel.MEDIUM, "high"],
  ["gemini-nano-banana-2.1", ThinkingLevel.NONE, "medium"],
  ["gemini-nano-banana-2.1", ThinkingLevel.LOW, "medium"],
  ["gemini-nano-banana-2.1", ThinkingLevel.MEDIUM, "medium"],
  ["gemini-nano-banana-2.1", ThinkingLevel.HIGH, "high"],
  ["gemini-nano-banana-2.1", ThinkingLevel.XHIGH, "high"],
  ["gemini-nano-banana-2.1", ThinkingLevel.MAX, "high"],
  // "-image" wins over "gemini-3-pro" (LOW would stay LOW under the pro set).
  ["gemini-3-pro-image", ThinkingLevel.LOW, "high"],
  ["gemini-3-flash-preview", ThinkingLevel.NONE, "low"],
  ["gemini-3.5-flash", ThinkingLevel.MEDIUM, "medium"],
  // generation markers ignore case, as family routing does
  ["Gemini-3.6-Flash", ThinkingLevel.NONE, "low"],
  // A model no row matches, a future pro or flash generation, gets the low/medium/high every
  // model since 2.5 Pro takes.
  ["gemini-4-pro", ThinkingLevel.NONE, "low"],
  ["gemini-9-flash", ThinkingLevel.NONE, "low"],
  ["gemini-9-flash", ThinkingLevel.MEDIUM, "medium"],
];

// clientType pins routing so hypothetical model names reach the unified
// GoogleOfficialClient the same way an explicit override would in user code.
function createGemini3AutoClient(model: string): AutoLLMClient {
  return new AutoLLMClient({
    model,
    apiKey: "test-key",
    clientType: "google-official",
  });
}

// Gemini 2.5 takes only "low" and "high" on the Interactions API ("Allowed values are: low, high.",
// verified live 2026-11-19); generateContent takes no level on it at all ("Thinking level is not
// supported for this model."), so the generateContent client leaves the level out.
const GEMINI2_5_INTERACTIONS_CASES: Array<[string, ThinkingLevel, string]> = [
  ["gemini-2.5-flash", ThinkingLevel.NONE, "low"],
  ["gemini-2.5-flash", ThinkingLevel.MEDIUM, "high"],
  ["gemini-2.5-pro", ThinkingLevel.MEDIUM, "high"],
  ["gemini-2.5-flash-lite", ThinkingLevel.NONE, "low"],
];
const GEMINI2_5_GENERATE_CONTENT_CASES: Array<
  [string, ThinkingLevel, string | undefined]
> = [
  ["gemini-2.5-flash", ThinkingLevel.NONE, undefined],
  ["gemini-2.5-pro", ThinkingLevel.MEDIUM, undefined],
];

describe("gemini3 thinking level clamping", () => {
  test.each([...GEMINI3_THINKING_LEVEL_CASES, ...GEMINI2_5_INTERACTIONS_CASES])(
    "%s clamps %s to %s",
    (model, level, expected) => {
      const client = createGemini3AutoClient(model);
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      expect((client as any)._client._convertThinkingLevel(level)).toBe(
        expected,
      );
    },
  );

  test("thinking config carries the clamped level", () => {
    const client = createGemini3AutoClient("gemini-3.1-pro-preview");
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const config = (client as any)._client.transformUniConfigToModelConfig({
      thinking_level: ThinkingLevel.NONE,
    });
    expect(config.generation_config.thinking_level).toBe("low");
  });
});

// The 3.7 and 3.8 generations drop "minimal" (3.7 verified live 2026-08-13, see
// llmsdk_docs/gemini3_8/docs/thinking.md; 3.8 documented at
// ai.google.dev/gemini-api/docs/latest-model), and so do gemini-4-argon and gemini-4-carbon
// (Carbon's "minimal" answered 400 live on 2026-11-11); the 3.6-generation models routed to
// the same client still take it, though none is sent.
const GEMINI3_7_THINKING_LEVEL_CASES: Array<[string, ThinkingLevel, string]> = [
  ["gemini-4-argon", ThinkingLevel.NONE, "low"],
  ["gemini-4-argon", ThinkingLevel.MEDIUM, "medium"],
  ["gemini-4-argon", ThinkingLevel.MAX, "high"],
  ["gemini-4-carbon", ThinkingLevel.NONE, "low"],
  ["gemini-4-carbon", ThinkingLevel.MEDIUM, "medium"],
  ["gemini-4-carbon", ThinkingLevel.MAX, "high"],
  ["gemini-3.8-flash", ThinkingLevel.NONE, "low"],
  ["gemini-3.8-flash", ThinkingLevel.MAX, "high"],
  ["gemini-3.7-flash", ThinkingLevel.NONE, "low"],
  ["gemini-3.7-flash", ThinkingLevel.LOW, "low"],
  ["gemini-3.7-flash", ThinkingLevel.MEDIUM, "medium"],
  ["gemini-3.7-flash", ThinkingLevel.HIGH, "high"],
  ["gemini-3.7-flash", ThinkingLevel.XHIGH, "high"],
  // Gemini has no level above "high", so MAX clamps there too.
  ["gemini-3.7-flash", ThinkingLevel.MAX, "high"],
  ["gemini-3.6-flash", ThinkingLevel.NONE, "low"],
  ["gemini-3.5-flash-lite", ThinkingLevel.NONE, "low"],
  ["gemini-3.1-flash-lite", ThinkingLevel.NONE, "low"],
  ["gemini-4-neon", ThinkingLevel.NONE, "low"],
  ["gemini-4-neon", ThinkingLevel.MEDIUM, "medium"],
  ["gemini-4-hydrogen", ThinkingLevel.NONE, "low"],
];

describe("google_official thinking level clamping", () => {
  test.each(GEMINI3_7_THINKING_LEVEL_CASES)(
    "%s clamps %s to %s",
    (model, level, expected) => {
      // These are real model ids, so automatic routing reaches GoogleOfficialClient directly.
      const client = new AutoLLMClient({ model, apiKey: "test-key" });
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      expect((client as any)._client.constructor.name).toBe(
        "GoogleOfficialClient",
      );
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      expect((client as any)._client._convertThinkingLevel(level)).toBe(
        expected,
      );
    },
  );
});

// Hydrogen and Neon refuse "minimal". Helium accepts it, but it still thinks, so NONE runs
// at "low" on all three. Their highest Interactions level is "xhigh".
const GEMINI_XHIGH_THINKING_LEVEL_CASES: Array<
  [string, ThinkingLevel, string]
> = [
  ["gemini-4-hydrogen", ThinkingLevel.NONE, "low"],
  ["gemini-4-hydrogen", ThinkingLevel.LOW, "low"],
  ["gemini-4-hydrogen", ThinkingLevel.MEDIUM, "medium"],
  ["gemini-4-hydrogen", ThinkingLevel.HIGH, "high"],
  ["gemini-4-hydrogen", ThinkingLevel.XHIGH, "xhigh"],
  ["gemini-4-hydrogen", ThinkingLevel.MAX, "xhigh"],
  ["gemini-4-neon", ThinkingLevel.NONE, "low"],
  ["gemini-4-neon", ThinkingLevel.LOW, "low"],
  ["gemini-4-neon", ThinkingLevel.MEDIUM, "medium"],
  ["gemini-4-neon", ThinkingLevel.HIGH, "high"],
  ["gemini-4-neon", ThinkingLevel.XHIGH, "xhigh"],
  ["gemini-4-neon", ThinkingLevel.MAX, "xhigh"],
  ["gemini-helium", ThinkingLevel.NONE, "low"],
  ["gemini-helium", ThinkingLevel.XHIGH, "xhigh"],
  ["gemini-helium", ThinkingLevel.MAX, "xhigh"],
];

describe("gemini xhigh thinking level mapping", () => {
  test.each(GEMINI_XHIGH_THINKING_LEVEL_CASES)(
    "%s maps %s to %s",
    (model, level, expected) => {
      const client = new AutoLLMClient({ model, apiKey: "test-key" });
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      expect((client as any)._client.constructor.name).toBe(
        "GoogleOfficialClient",
      );
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      expect((client as any)._client._convertThinkingLevel(level)).toBe(
        expected,
      );
    },
  );
});

// Gemini Omni takes only "low" and "high" ("minimal" and "medium" are refused: "Allowed values are:
// high, low.", verified live 2026-11-06); every level lands on the closer one, a tie rounding up.
const GEMINI_OMNI_THINKING_LEVEL_CASES: Array<[string, ThinkingLevel, string]> =
  [
    ["gemini-omni-1.2-flash", ThinkingLevel.NONE, "low"],
    ["gemini-omni-1.2-flash", ThinkingLevel.LOW, "low"],
    ["gemini-omni-1.2-flash", ThinkingLevel.MEDIUM, "high"],
    ["gemini-omni-1.2-flash", ThinkingLevel.HIGH, "high"],
    ["gemini-omni-1.2-flash", ThinkingLevel.XHIGH, "high"],
    ["gemini-omni-1.2-flash", ThinkingLevel.MAX, "high"],
    ["gemini-omni-1.1-flash", ThinkingLevel.NONE, "low"],
  ];

describe("gemini omni thinking level clamping", () => {
  test.each(GEMINI_OMNI_THINKING_LEVEL_CASES)(
    "%s clamps %s to %s",
    (model, level, expected) => {
      const client = new AutoLLMClient({ model, apiKey: "test-key" });
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      expect((client as any)._client.constructor.name).toBe(
        "GoogleOfficialClient",
      );
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      expect((client as any)._client._convertThinkingLevel(level)).toBe(
        expected,
      );
    },
  );
});

// The generateContent client clamps like the Interactions client, onto the SDK's ThinkingLevel
// enum, whose values are the uppercase names.
function createGenerateContentAutoClient(model: string): AutoLLMClient {
  return new AutoLLMClient({
    model,
    apiKey: "test-key",
    clientType: "google-genai",
  });
}

// The generateContent client caps both top levels at HIGH.
const GEMINI_GENERATE_CONTENT_TOP_LEVEL_CASES: Array<
  [string, ThinkingLevel, string]
> = [
  ["gemini-4-neon", ThinkingLevel.XHIGH, "high"],
  ["gemini-4-neon", ThinkingLevel.MAX, "high"],
  ["gemini-helium", ThinkingLevel.MAX, "high"],
  ["gemini-4-hydrogen", ThinkingLevel.MAX, "high"],
];

describe("google_genai thinking level clamping", () => {
  test.each([
    ...GEMINI3_THINKING_LEVEL_CASES,
    ...GEMINI3_7_THINKING_LEVEL_CASES,
    ...GEMINI_OMNI_THINKING_LEVEL_CASES,
    ...GEMINI_GENERATE_CONTENT_TOP_LEVEL_CASES,
    ...GEMINI2_5_GENERATE_CONTENT_CASES,
  ])("%s clamps %s to %s", (model, level, expected) => {
    const client = createGenerateContentAutoClient(model);
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    expect((client as any)._client.constructor.name).toBe("GoogleGenaiClient");
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    expect((client as any)._client._convertThinkingLevel(level)).toBe(
      expected?.toUpperCase(),
    );
  });

  test("thinking config carries the clamped level", () => {
    const client = createGenerateContentAutoClient("gemini-3.1-pro-preview");
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const config = (client as any)._client.transformUniConfigToModelConfig({
      thinking_level: ThinkingLevel.NONE,
    });
    expect(config.thinkingConfig.thinkingLevel).toBe("LOW");
  });
});

// GLM-5.3 cannot disable thinking and accepts only low/high/max reasoning_effort
// (llmsdk_docs/glm5_3/docs/thinking.md), and a generation no row matches is sent the same;
// GLM-5.2 and every generation before it turn thinking off for NONE; GLM-5.2 is sent the effort it
// settles on (low and medium on high, xhigh on max), and the generations before it, which ignore
// the effort, are sent none (MMSP-RFC-0014 §3.2).
const GLM_THINKING_LEVEL_CASES: Array<
  [string, ThinkingLevel, string, string | undefined]
> = [
  ["glm-5.3", ThinkingLevel.NONE, "enabled", "low"],
  ["glm-5.3", ThinkingLevel.LOW, "enabled", "low"],
  ["glm-5.3", ThinkingLevel.MEDIUM, "enabled", "high"],
  ["glm-5.3", ThinkingLevel.HIGH, "enabled", "high"],
  ["glm-5.3", ThinkingLevel.XHIGH, "enabled", "max"],
  ["glm-5.3", ThinkingLevel.MAX, "enabled", "max"],
  ["glm-5.3-flash", ThinkingLevel.MAX, "enabled", "max"],
  ["glm-6", ThinkingLevel.NONE, "enabled", "low"],
  ["glm-6", ThinkingLevel.MEDIUM, "enabled", "high"],
  ["glm-6", ThinkingLevel.XHIGH, "enabled", "max"],
  ["glm-5.2", ThinkingLevel.NONE, "disabled", undefined],
  ["glm-5.2", ThinkingLevel.MEDIUM, "enabled", "high"],
  ["glm-5.2", ThinkingLevel.XHIGH, "enabled", "max"],
  ["glm-5.2", ThinkingLevel.MAX, "enabled", "max"],
  ["glm-5.1", ThinkingLevel.NONE, "disabled", undefined],
  ["glm-5.1", ThinkingLevel.HIGH, "enabled", undefined],
  ["glm-5", ThinkingLevel.NONE, "disabled", undefined],
  ["glm-5", ThinkingLevel.HIGH, "enabled", undefined],
  ["glm-5-turbo", ThinkingLevel.NONE, "disabled", undefined],
  ["glm-5v-turbo", ThinkingLevel.XHIGH, "enabled", undefined],
  // a gateway's variant suffix keeps the generation
  ["z-ai/glm-5:exacto", ThinkingLevel.NONE, "disabled", undefined],
  ["glm-4.7", ThinkingLevel.NONE, "disabled", undefined],
  ["glm-4.5v", ThinkingLevel.MEDIUM, "enabled", undefined],
  // GLM-4 ids without a dot are GLM-4 too
  ["glm-4-32b-0414-128k", ThinkingLevel.NONE, "disabled", undefined],
  ["glm-4-32b-0414-128k", ThinkingLevel.MEDIUM, "enabled", undefined],
  // Provider-hosted ids keep their own casing (SiliconFlow), so generation
  // detection must be case-insensitive.
  ["zai-org/GLM-5.2", ThinkingLevel.XHIGH, "enabled", "max"],
  ["Pro/zai-org/GLM-5.1", ThinkingLevel.HIGH, "enabled", undefined],
  ["Pro/zai-org/GLM-5", ThinkingLevel.NONE, "disabled", undefined],
  ["zai-org/GLM-5.3", ThinkingLevel.NONE, "enabled", "low"],
];

describe("glm thinking level mapping", () => {
  test.each(GLM_THINKING_LEVEL_CASES)(
    "%s maps %s to thinking=%s effort=%s",
    (model, level, thinkingType, effort) => {
      // a gateway's id does not begin with the family, so it names the client
      const client = new AutoLLMClient({
        model,
        apiKey: "test-key",
        clientType: "zai-official",
      });
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      expect((client as any)._client.constructor.name).toBe(
        "ZAIOfficialClient",
      );
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const config = (client as any)._client.transformUniConfigToModelConfig({
        thinking_level: level,
      });
      expect(config.thinking.type).toBe(thinkingType);
      expect(config.extra_body).toBeUndefined();
      expect(config.tool_stream).toBe(true);
      expect(config.reasoning_effort).toBe(effort);
    },
  );
});

// GLM before 5.3 and the Kimi K2 generation turn thinking on and off with a thinking switch.
// openai-node posts the body as given, so the switch sits at the top level of the config; the
// Python client carries it in extra_body, which its SDK merges into the same top-level key.
// Claude's thinking block is the same switch, a keyword of the Anthropic SDK, so it sits at the
// top level in both packages: NONE disables it on the generations from 4.5 to 5 and Haiku 5.5,
// which take "disabled", Sonnet 5.5 runs it between tools, and Opus 5.5, the Fable models and
// any generation no row matches keep adaptive thinking at the lowest effort.
const THINKING_SWITCH_CASES: Array<[string, string, ThinkingLevel, string]> = [
  ["kimi-k2.6", "moonshot-official", ThinkingLevel.NONE, "disabled"],
  ["kimi-k2.6", "moonshot-official", ThinkingLevel.MEDIUM, "enabled"],
  ["glm-5.2", "zai-official", ThinkingLevel.NONE, "disabled"],
  ["glm-6", "zai-official", ThinkingLevel.NONE, "enabled"],
  ["claude-haiku-4-5", "anthropic-official", ThinkingLevel.NONE, "disabled"],
  ["claude-haiku-5-5", "anthropic-official", ThinkingLevel.NONE, "disabled"],
  [
    "claude-opus-4-5-20251101",
    "anthropic-official",
    ThinkingLevel.NONE,
    "disabled",
  ],
  ["claude-sonnet-4-6", "anthropic-official", ThinkingLevel.NONE, "disabled"],
  ["claude-opus-4-8", "anthropic-official", ThinkingLevel.NONE, "disabled"],
  ["claude-sonnet-5", "anthropic-official", ThinkingLevel.NONE, "disabled"],
  ["claude-opus-5", "anthropic-official", ThinkingLevel.NONE, "disabled"],
  ["claude-sonnet-5", "anthropic-official", ThinkingLevel.LOW, "adaptive"],
  ["claude-fable-5", "anthropic-official", ThinkingLevel.NONE, "adaptive"],
  // Sonnet 5.5 cannot turn thinking off: "between_tools" keeps the thinking between tool calls
  ["claude-sonnet-5-5", "anthropic-official", ThinkingLevel.NONE, "adaptive"],
  ["claude-opus-5-5", "anthropic-official", ThinkingLevel.NONE, "adaptive"],
  ["claude-opus-5-6", "anthropic-official", ThinkingLevel.NONE, "adaptive"],
  ["claude-sonnet-5-6", "anthropic-official", ThinkingLevel.NONE, "adaptive"],
  ["claude-sonnet-6", "anthropic-official", ThinkingLevel.NONE, "adaptive"],
  ["claude-sonnet-5", "ant-messages", ThinkingLevel.NONE, "disabled"],
  ["claude-sonnet-5", "ant-messages", ThinkingLevel.LOW, "adaptive"],
];

describe("thinking switch reaches the wire", () => {
  test.each(THINKING_SWITCH_CASES)(
    "%s (%s) maps %s to thinking=%s",
    (model, clientType, level, thinkingType) => {
      const client = new AutoLLMClient({
        model,
        apiKey: "test-key",
        clientType,
      });
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const config = (client as any)._client.transformUniConfigToModelConfig({
        thinking_level: level,
      });
      expect(config.thinking.type).toBe(thinkingType);
    },
  );
});

// What each remaining client puts on the wire for a level, per its vendor's effort
// vocabulary: OpenAI takes "none" only on GPT-5.1 to 5.6, GPT-6 Luna and GPT-6.1 Terra, and
// every other model, GPT-5 itself and a new generation included, runs NONE at low; Claude tops
// out at max (xhigh only from 4.7), DeepSeek and Kimi accept low/high/max, DeepSeek and the
// Kimi K3 series turn thinking off with none, MiniMax-M3 has no level above high, and
// MiniMax-M3.1-Flash, M2.x and a new generation cannot turn thinking off but take low through max.
const THINKING_EFFORT_CASES: Array<
  [string, string | undefined, ThinkingLevel, string | undefined]
> = [
  ["gpt-6-astra", undefined, ThinkingLevel.NONE, "low"],
  ["gpt-6-astra", undefined, ThinkingLevel.LOW, "low"],
  ["gpt-6-astra", undefined, ThinkingLevel.MAX, "max"],
  ["gpt-6.1-sol", undefined, ThinkingLevel.NONE, "low"],
  ["gpt-6.1-sol", undefined, ThinkingLevel.MAX, "max"],
  ["gpt-6.2-astra", undefined, ThinkingLevel.NONE, "low"],
  ["gpt-6.2-sol", undefined, ThinkingLevel.NONE, "low"],
  ["gpt-6.2-sol", undefined, ThinkingLevel.MAX, "max"],
  ["openai/gpt-6.2-sol", "openai-responses", ThinkingLevel.NONE, "low"],
  ["gpt-6.3-astra", undefined, ThinkingLevel.NONE, "low"],
  ["gpt-6.3-astra", undefined, ThinkingLevel.MAX, "max"],
  ["openai/gpt-6.3-astra", "openai-responses", ThinkingLevel.NONE, "low"],
  ["gpt-7", undefined, ThinkingLevel.NONE, "low"],
  ["gpt-6.3", "openai-responses", ThinkingLevel.NONE, "low"],
  // GPT-5 itself takes "minimal" to "high", not "none"
  ["gpt-5-mini", undefined, ThinkingLevel.NONE, "low"],
  ["gpt-5.4", undefined, ThinkingLevel.NONE, "none"],
  // generation markers ignore case, as family routing and plugin matching do
  ["GPT-6-Astra", undefined, ThinkingLevel.NONE, "low"],
  ["openai/GPT-6-Astra", "openai-responses", ThinkingLevel.NONE, "low"],
  ["gpt-6-luna", undefined, ThinkingLevel.NONE, "none"],
  ["gpt-6-luna", "openai-responses", ThinkingLevel.NONE, "none"],
  ["gpt-6.1-terra", undefined, ThinkingLevel.NONE, "none"],
  ["gpt-6.1-terra", undefined, ThinkingLevel.MAX, "max"],
  ["gpt-6.1-terra", "openai-responses", ThinkingLevel.NONE, "none"],
  ["openai/gpt-6.1-terra", "openai-responses", ThinkingLevel.NONE, "none"],
  // a gateway serving GPT-6 forwards the effort to OpenAI, so the generic Responses
  // client degrades NONE the same way
  ["gpt-6-astra", "openai-responses", ThinkingLevel.NONE, "low"],
  ["gpt-6-astra", "openai-responses", ThinkingLevel.LOW, "low"],
  ["gpt-6-astra", "openai-responses", ThinkingLevel.MAX, "max"],
  ["gpt-5.6", undefined, ThinkingLevel.NONE, "none"],
  ["gpt-5.6", undefined, ThinkingLevel.XHIGH, "xhigh"],
  ["gpt-5.6", undefined, ThinkingLevel.MAX, "max"],
  ["gpt-5.6", "openai-responses", ThinkingLevel.MAX, "max"],
  // the Chat Completions client sends the level's own name as reasoning_effort to an endpoint
  // with no registry row
  ["gpt-5.6", "openai-chat", ThinkingLevel.NONE, "none"],
  ["gpt-5.6", "openai-chat", ThinkingLevel.MAX, "max"],
  // GPT-5.4 and GPT-5.5 stop at xhigh, and their Pro models take medium to xhigh only
  ["gpt-5.4", undefined, ThinkingLevel.MAX, "xhigh"],
  ["gpt-5.4-mini", undefined, ThinkingLevel.MAX, "xhigh"],
  ["gpt-5.5", undefined, ThinkingLevel.MAX, "xhigh"],
  ["gpt-5.5", undefined, ThinkingLevel.NONE, "none"],
  ["gpt-5.4-pro", undefined, ThinkingLevel.NONE, "medium"],
  ["gpt-5.4-pro", undefined, ThinkingLevel.LOW, "medium"],
  ["gpt-5.5-pro", undefined, ThinkingLevel.HIGH, "high"],
  ["gpt-5.5-pro", undefined, ThinkingLevel.MAX, "xhigh"],
  // a gateway sends none only where the vendor can turn thinking off
  ["openai/gpt-5.4-pro", "openai-responses", ThinkingLevel.NONE, "medium"],
  ["anthropic/claude-opus-5.5", "openai-responses", ThinkingLevel.NONE, "low"],
  [
    "anthropic/claude-sonnet-5.5",
    "openai-responses",
    ThinkingLevel.NONE,
    "low",
  ],
  ["anthropic/claude-opus-4.8", "openai-responses", ThinkingLevel.NONE, "none"],
  ["google/gemini-3.6-flash", "openai-responses", ThinkingLevel.NONE, "low"],
  ["x-ai/grok-4.7", "openai-responses", ThinkingLevel.NONE, "none"],
  ["claude-sonnet-5", undefined, ThinkingLevel.LOW, "low"],
  ["claude-sonnet-5", undefined, ThinkingLevel.MEDIUM, "medium"],
  ["claude-sonnet-5", undefined, ThinkingLevel.HIGH, "high"],
  ["claude-sonnet-5", undefined, ThinkingLevel.XHIGH, "xhigh"],
  ["claude-sonnet-5", undefined, ThinkingLevel.MAX, "max"],
  // Opus 5.5, Sonnet 5.5, Fable 5 and Fable 5.1 cannot turn thinking off, so NONE is the lowest
  // effort; Haiku 5.5 disables thinking, which carries no effort.
  ["claude-opus-5-5", undefined, ThinkingLevel.NONE, "low"],
  ["claude-opus-5-6", undefined, ThinkingLevel.NONE, "low"],
  ["claude-sonnet-5-6", undefined, ThinkingLevel.NONE, "low"],
  ["claude-opus-5-5", undefined, ThinkingLevel.MAX, "max"],
  ["claude-fable-5", undefined, ThinkingLevel.NONE, "low"],
  ["claude-fable-5-1", undefined, ThinkingLevel.NONE, "low"],
  ["claude-fable-5-1", undefined, ThinkingLevel.XHIGH, "xhigh"],
  ["claude-haiku-5-5", undefined, ThinkingLevel.NONE, undefined],
  ["claude-haiku-5-5", undefined, ThinkingLevel.MAX, "max"],
  ["claude-sonnet-5-5", undefined, ThinkingLevel.NONE, "low"],
  ["claude-sonnet-5-5", undefined, ThinkingLevel.XHIGH, "xhigh"],
  ["claude-sonnet-6", undefined, ThinkingLevel.NONE, "low"],
  ["claude-sonnet-6", undefined, ThinkingLevel.XHIGH, "xhigh"],
  // Claude 4.5 has no adaptive thinking, so NONE disables thinking and carries no effort
  ["claude-haiku-4-5", undefined, ThinkingLevel.NONE, undefined],
  // 4.6 has no xhigh but does take max.
  ["claude-sonnet-4-6", undefined, ThinkingLevel.XHIGH, "high"],
  ["claude-sonnet-4-6", undefined, ThinkingLevel.MAX, "max"],
  ["claude-sonnet-5", "ant-messages", ThinkingLevel.LOW, "low"],
  ["claude-sonnet-5", "ant-messages", ThinkingLevel.MEDIUM, "medium"],
  ["claude-sonnet-5", "ant-messages", ThinkingLevel.HIGH, "high"],
  ["claude-sonnet-5", "ant-messages", ThinkingLevel.XHIGH, "xhigh"],
  ["claude-sonnet-5", "ant-messages", ThinkingLevel.MAX, "max"],
  ["deepseek-v4", undefined, ThinkingLevel.NONE, "none"],
  ["deepseek-v4", undefined, ThinkingLevel.LOW, "low"],
  ["deepseek-flash", undefined, ThinkingLevel.NONE, "none"],
  ["deepseek-flash", undefined, ThinkingLevel.MAX, "max"],
  ["deepseek-v4", undefined, ThinkingLevel.MEDIUM, "high"],
  ["deepseek-v4", undefined, ThinkingLevel.HIGH, "high"],
  // DeepSeek maps xhigh onto high server-side, so the client sends high.
  ["deepseek-v4", undefined, ThinkingLevel.XHIGH, "high"],
  ["deepseek-v4", undefined, ThinkingLevel.MAX, "max"],
  ["kimi-k3", undefined, ThinkingLevel.NONE, "none"],
  ["kimi-k3", undefined, ThinkingLevel.LOW, "low"],
  ["kimi-k3", undefined, ThinkingLevel.MEDIUM, "high"],
  ["kimi-k3", undefined, ThinkingLevel.HIGH, "high"],
  ["kimi-k3", undefined, ThinkingLevel.XHIGH, "max"],
  ["kimi-k3", undefined, ThinkingLevel.MAX, "max"],
  ["kimi-k3.1-pro", undefined, ThinkingLevel.NONE, "none"],
  ["kimi-k3.1-pro", undefined, ThinkingLevel.LOW, "low"],
  ["kimi-k3.1-pro", undefined, ThinkingLevel.MEDIUM, "high"],
  ["kimi-k3.1-pro", undefined, ThinkingLevel.XHIGH, "max"],
  ["kimi-k3.1-pro-highspeed", undefined, ThinkingLevel.MAX, "max"],
  ["kimi-k3.2-flash", undefined, ThinkingLevel.NONE, "low"],
  ["kimi-k3.2-flash", undefined, ThinkingLevel.MEDIUM, "medium"],
  ["kimi-k3.2-flash", undefined, ThinkingLevel.XHIGH, "xhigh"],
  ["MiniMax-M3", undefined, ThinkingLevel.NONE, "none"],
  ["MiniMax-M3", undefined, ThinkingLevel.LOW, "low"],
  ["MiniMax-M3", undefined, ThinkingLevel.MEDIUM, "medium"],
  ["MiniMax-M3", undefined, ThinkingLevel.HIGH, "high"],
  ["MiniMax-M3", undefined, ThinkingLevel.XHIGH, "high"],
  ["MiniMax-M3", undefined, ThinkingLevel.MAX, "high"],
  ["MiniMax-M3.1-Flash", undefined, ThinkingLevel.NONE, "low"],
  ["MiniMax-M3.1-Flash", undefined, ThinkingLevel.LOW, "low"],
  ["MiniMax-M3.1-Flash", undefined, ThinkingLevel.MEDIUM, "medium"],
  ["MiniMax-M3.1-Flash", undefined, ThinkingLevel.HIGH, "high"],
  ["MiniMax-M3.1-Flash", undefined, ThinkingLevel.XHIGH, "xhigh"],
  ["MiniMax-M3.1-Flash", undefined, ThinkingLevel.MAX, "max"],
  ["MiniMax-M4", undefined, ThinkingLevel.NONE, "low"],
  ["MiniMax-M4", undefined, ThinkingLevel.XHIGH, "xhigh"],
  ["MiniMax-M4", undefined, ThinkingLevel.MAX, "max"],
  ["MiniMax-M2.7", undefined, ThinkingLevel.NONE, "low"],
  ["MiniMax-M2.7", undefined, ThinkingLevel.MAX, "max"],
];

/** Read the effort out of whichever config key the client used. */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
function wireEffort(config: any): string | undefined {
  if (config.reasoning) return config.reasoning.effort;
  if (config.output_config) return config.output_config.effort;
  return config.reasoning_effort;
}

describe("thinking level to vendor effort", () => {
  test.each(THINKING_EFFORT_CASES)(
    "%s (%s) maps %s to %s",
    async (model, clientType, level, expected) => {
      const client = new AutoLLMClient({
        model,
        apiKey: "test-key",
        clientType,
      });
      const config = { thinking_level: level };
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const routedClient = (client as any)._client;
      const request = {
        ...routedClient.transformUniConfigToModelConfig(config),
        input: [],
        messages: [],
      };
      // the client's plugins complete the request before it is sent (MMSP-RFC-0009 §9)
      for (const plugin of routedClient._plugins) {
        await plugin.onRequest(config, request);
      }
      expect(wireEffort(request)).toBe(expected);
    },
  );
});

// thinking_summary reaches the wire on its own, not only when a thinking_level rides with
// it. Each protocol spells the switch differently: Anthropic puts it on thinking.display,
// the Responses API on reasoning.summary, the Gemini Interactions API on
// generation_config.thinking_summaries, and generateContent on thinkingConfig.includeThoughts.
const THINKING_SUMMARY_CASES: Array<
  [string, string | undefined, UniConfig, string | boolean | undefined]
> = [
  ["claude-sonnet-5", undefined, { thinking_summary: true }, "summarized"],
  [
    "claude-sonnet-5-5",
    undefined,
    { thinking_summary: true, thinking_level: ThinkingLevel.NONE },
    "summarized",
  ],
  ["claude-sonnet-5-5", undefined, { thinking_summary: true }, "summarized"],
  [
    "claude-opus-5-5",
    undefined,
    { thinking_summary: true, thinking_level: ThinkingLevel.NONE },
    "summarized",
  ],
  [
    "claude-fable-5",
    undefined,
    { thinking_summary: true, thinking_level: ThinkingLevel.NONE },
    "summarized",
  ],
  [
    "claude-sonnet-6",
    undefined,
    { thinking_summary: true, thinking_level: ThinkingLevel.NONE },
    "summarized",
  ],
  ["claude-sonnet-5", undefined, { thinking_summary: false }, "omitted"],
  // NONE disables thinking where the model takes "disabled", and a disabled block takes no
  // display, so that one combination leaves no thinking to summarize, as on the Messages API
  // below.
  [
    "claude-sonnet-5",
    undefined,
    { thinking_summary: true, thinking_level: ThinkingLevel.NONE },
    undefined,
  ],
  [
    "claude-haiku-5-5",
    undefined,
    { thinking_summary: true, thinking_level: ThinkingLevel.NONE },
    undefined,
  ],
  [
    "claude-sonnet-4-6",
    undefined,
    { thinking_summary: true, thinking_level: ThinkingLevel.NONE },
    undefined,
  ],
  [
    "claude-sonnet-5",
    undefined,
    { thinking_summary: true, thinking_level: ThinkingLevel.MAX },
    "summarized",
  ],
  ["claude-sonnet-5", "ant-messages", { thinking_summary: true }, "summarized"],
  ["claude-sonnet-5", "ant-messages", { thinking_summary: false }, "omitted"],
  // The Messages API disables thinking for NONE and rejects display on a disabled block,
  // so that one combination leaves no thinking to summarize.
  [
    "claude-sonnet-5",
    "ant-messages",
    { thinking_summary: true, thinking_level: ThinkingLevel.NONE },
    undefined,
  ],
  ["deepseek-v4", undefined, { thinking_summary: true }, "concise"],
  [
    "deepseek-v4",
    undefined,
    { thinking_summary: true, thinking_level: ThinkingLevel.NONE },
    "concise",
  ],
  ["gpt-5.6", undefined, { thinking_summary: true }, "concise"],
  // OpenRouter reads an effort-less reasoning object as "reasoning disabled", so the
  // generic Responses client alone keeps the summary tied to a level.
  ["gpt-5.6", "openai-responses", { thinking_summary: true }, undefined],
  ["gemini-3.8-flash", undefined, { thinking_summary: true }, "auto"],
  ["gemini-3.8-flash", undefined, { thinking_summary: false }, "none"],
  ["gemini-3.8-flash", "google-genai", { thinking_summary: true }, true],
  ["gemini-3.8-flash", "google-genai", { thinking_summary: false }, false],
];

/** Read the thinking-summary switch out of whichever field the client used. */
function wireThinkingSummary(
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  config: any,
): string | boolean | undefined {
  if (config.thinkingConfig) return config.thinkingConfig.includeThoughts;
  if (config.generation_config) {
    return config.generation_config.thinking_summaries;
  }
  if (config.reasoning) return config.reasoning.summary;
  return config.thinking?.display;
}

describe("thinking summary reaches the wire", () => {
  test.each(THINKING_SUMMARY_CASES)(
    "%s (%s) with %p sends %s",
    (model, clientType, uniConfig, expected) => {
      const client = new AutoLLMClient({
        model,
        apiKey: "test-key",
        clientType,
      });
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const config = (client as any)._client.transformUniConfigToModelConfig(
        uniConfig,
      );
      expect(wireThinkingSummary(config)).toBe(expected);
    },
  );
});

describe("vLLM thinking switch", () => {
  // vLLM hands chat_template_kwargs to the served model's own chat template, so the switch
  // differs per model. The shapes come from the artifacts snapshotted in
  // llmsdk_docs/openai_chat_vllm_adapter/: Qwen3 reads a single enable_thinking boolean;
  // the two Qwen3.8 models share one template that takes reasoning_effort (low/medium/xhigh
  // only); and DeepSeek V4 reads a thinking flag paired with reasoning_effort, which its
  // Pro and Flash encoder narrows to high/max while Flash-Vision-Exp also accepts low.
  // Absent kwargs are how DeepSeek reads as off. Levels the model does not offer clamp to
  // the closest one it does; a model outside the table falls back to Qwen3's boolean.
  // undefined as the expectation means no kwargs are sent at all.
  test.each([
    ["Qwen/Qwen3.6-35B-A3B", ThinkingLevel.NONE, { enable_thinking: false }],
    ["Qwen/Qwen3.6-35B-A3B", ThinkingLevel.LOW, { enable_thinking: true }],
    ["Qwen/Qwen3.6-35B-A3B", ThinkingLevel.MAX, { enable_thinking: true }],
    ["Qwen/Qwen3.8-Flash-Next", ThinkingLevel.NONE, { enable_thinking: false }],
    ["Qwen/Qwen3.8-Flash-Next", ThinkingLevel.LOW, { reasoning_effort: "low" }],
    ["Qwen/Qwen3.5-0.8B", ThinkingLevel.NONE, { enable_thinking: false }],
    ["Qwen/Qwen3.5-9B", ThinkingLevel.MEDIUM, { enable_thinking: true }],
    ["Qwen/Qwen3.8-27B", ThinkingLevel.NONE, { enable_thinking: false }],
    ["Qwen/Qwen3.8-27B", ThinkingLevel.LOW, { reasoning_effort: "low" }],
    ["Qwen/Qwen3.8-27B", ThinkingLevel.MEDIUM, { reasoning_effort: "medium" }],
    ["Qwen/Qwen3.8-27B", ThinkingLevel.HIGH, { reasoning_effort: "xhigh" }],
    ["Qwen/Qwen3.8-27B", ThinkingLevel.XHIGH, { reasoning_effort: "xhigh" }],
    ["Qwen/Qwen3.8-27B", ThinkingLevel.MAX, { reasoning_effort: "xhigh" }],
    ["deepseek-ai/DeepSeek-V4-Pro", ThinkingLevel.NONE, undefined],
    [
      "deepseek-ai/DeepSeek-V4-Pro",
      ThinkingLevel.LOW,
      { thinking: true, reasoning_effort: "high" },
    ],
    [
      "deepseek-ai/DeepSeek-V4-Pro",
      ThinkingLevel.MEDIUM,
      { thinking: true, reasoning_effort: "high" },
    ],
    [
      "deepseek-ai/DeepSeek-V4-Pro",
      ThinkingLevel.HIGH,
      { thinking: true, reasoning_effort: "high" },
    ],
    [
      "deepseek-ai/DeepSeek-V4-Pro",
      ThinkingLevel.XHIGH,
      { thinking: true, reasoning_effort: "high" },
    ],
    [
      "deepseek-ai/DeepSeek-V4-Pro",
      ThinkingLevel.MAX,
      { thinking: true, reasoning_effort: "max" },
    ],
    [
      "deepseek-ai/DeepSeek-V4-Flash",
      ThinkingLevel.LOW,
      { thinking: true, reasoning_effort: "high" },
    ],
    ["deepseek-ai/DeepSeek-V4-Flash-Vision-Exp", ThinkingLevel.NONE, undefined],
    [
      "deepseek-ai/DeepSeek-V4-Flash-Vision-Exp",
      ThinkingLevel.LOW,
      { thinking: true, reasoning_effort: "low" },
    ],
    [
      "deepseek-ai/DeepSeek-V4-Flash-Vision-Exp",
      ThinkingLevel.HIGH,
      { thinking: true, reasoning_effort: "high" },
    ],
    ["meta-llama/Llama-4-70B", ThinkingLevel.NONE, { enable_thinking: false }],
    ["meta-llama/Llama-4-70B", ThinkingLevel.HIGH, { enable_thinking: true }],
  ])(
    "maps %s at %s onto its own chat template kwargs",
    (model, level, expected) => {
      const client = new AutoLLMClient({
        model: model as string,
        apiKey: "test-key",
        baseUrl: "http://localhost:8000/v1",
        clientType: "openai-chat-vllm-adapter",
      });
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const config = (client as any)._client.transformUniConfigToModelConfig({
        thinking_level: level,
      });
      expect(config.chat_template_kwargs).toEqual(expected);
    },
  );

  test("does not add the vLLM extension when no level is selected", () => {
    const client = new AutoLLMClient({
      model: "Qwen/Qwen3.6-35B-A3B",
      apiKey: "test-key",
      clientType: "openai-chat-vllm-adapter",
    });
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const config = (client as any)._client.transformUniConfigToModelConfig({});
    expect(config.chat_template_kwargs).toBeUndefined();
  });

  test("keeps generic OpenAI Chat requests unchanged", () => {
    const client = new AutoLLMClient({
      model: "Qwen/Qwen3.6-35B-A3B",
      apiKey: "test-key",
      clientType: "openai-chat",
    });
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const config = (client as any)._client.transformUniConfigToModelConfig({
      thinking_level: ThinkingLevel.NONE,
    });
    expect(config.chat_template_kwargs).toBeUndefined();
  });
});

// Mistral's endpoint validates `reasoning_effort` per model and refuses the whole request over a
// value a model does not take, so the `mistral` plugin of openai-chat sends the parameter only to
// a model whose entry in the model list says `capabilities.reasoning`, and `medium`, absent from
// that scale, goes out as `high` (ported from #323).
function mistralClient(
  reasoning: boolean | undefined,
  baseUrl: string = "https://api.mistral.ai/v1",
): { client: AutoLLMClient; reads: () => number } {
  const client = new AutoLLMClient({
    model: "glm-5.3",
    apiKey: "test-key",
    baseUrl,
    clientType: "openai-chat",
  });
  const entry: Record<string, unknown> = { id: "glm-5.3" };
  if (reasoning !== undefined) entry.capabilities = { reasoning };
  let reads = 0;
  const models = {
    list: () => ({
      async *[Symbol.asyncIterator]() {
        reads += 1;
        yield { id: "mistral-small-latest" };
        yield entry;
      },
    }),
  };
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  for (const plugin of (client as any)._client._plugins) {
    plugin.sdk = { models };
  }
  return { client, reads: () => reads };
}

async function mistralEffort(
  client: AutoLLMClient,
  level: ThinkingLevel,
): Promise<unknown> {
  const config = { thinking_level: level };
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const routedClient = (client as any)._client;
  const request = {
    ...routedClient.transformUniConfigToModelConfig(config),
    messages: [],
  };
  for (const plugin of routedClient._plugins) {
    await plugin.onRequest(config, request);
  }
  return request.reasoning_effort;
}

describe("openai-chat on Mistral's endpoint", () => {
  test.each([
    [ThinkingLevel.LOW, "low"],
    [ThinkingLevel.MEDIUM, "high"],
    [ThinkingLevel.HIGH, "high"],
    [ThinkingLevel.XHIGH, "xhigh"],
    [ThinkingLevel.MAX, "max"],
    [ThinkingLevel.NONE, undefined],
  ])("sends %s as the reasoning_effort %s", async (level, expected) => {
    const { client, reads } = mistralClient(true);
    expect(await mistralEffort(client, level)).toBe(expected);
    await mistralEffort(client, level);
    // the model list is read once per client, and not at all for a level that sends nothing
    expect(reads()).toBe(expected ? 1 : 0);
  });

  test.each([[false], [undefined]])(
    "sends no reasoning_effort where the model list says reasoning is %s",
    async (reasoning) => {
      const { client } = mistralClient(reasoning);
      expect(await mistralEffort(client, ThinkingLevel.MEDIUM)).toBeUndefined();
    },
  );

  test("another endpoint gets the level's own reasoning_effort, with no model list read", async () => {
    const { client, reads } = mistralClient(
      true,
      "https://api.test.invalid/v1",
    );
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    expect((client as any)._client._plugins).toEqual([]);
    expect(await mistralEffort(client, ThinkingLevel.MEDIUM)).toBe("medium");
    expect(reads()).toBe(0);
  });
});
