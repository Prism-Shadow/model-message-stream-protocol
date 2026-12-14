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

/**
 * The level mapping of the vendor model behind a gateway or the MMSP relay (MMSP-RFC-0014 §3.7):
 * the official client the model id's family names, read as that client reads the id.
 *
 * It imports only the official clients' thinking modules and no SDK, so the gateway modules that
 * read it stay importable by the registry.
 */

import * as anthropicOfficial from "./anthropic_official/thinking";
import { routedClientType } from "./credentials";
import * as deepseekOfficial from "./deepseek_official/thinking";
import * as googleOfficial from "./google_official/thinking";
import * as minimaxOfficial from "./minimax_official/thinking";
import * as moonshotOfficial from "./moonshot_official/thinking";
import * as openaiOfficial from "./openai_official/thinking";
import { ClientThinking, appliedThinkingLevelOf } from "./thinkingLevels";
import { ThinkingLevel } from "./types";
import * as zaiOfficial from "./zai_official/thinking";

const OFFICIAL_THINKING: Readonly<Record<string, ClientThinking>> = {
  "openai-official": openaiOfficial,
  "anthropic-official": anthropicOfficial,
  "google-official": googleOfficial,
  "zai-official": zaiOfficial,
  "moonshot-official": moonshotOfficial,
  "deepseek-official": deepseekOfficial,
  "minimax-official": minimaxOfficial,
};

/**
 * The official client's mapping for the model a gateway serves under this id, with the id as that
 * client knows it: without an owner prefix ("anthropic/claude-opus-5.5"), and with a Claude
 * version's dots written as Anthropic's dashes ("claude-opus-5-5"). Null where the id's family is
 * not known or its client sends no thinking parameter.
 */
export function upstreamThinking(
  model: string,
): { thinking: ClientThinking; model: string } | null {
  let id = model.slice(model.lastIndexOf("/") + 1);
  if (id.toLowerCase().startsWith("claude-")) id = id.replace(/\./g, "-");
  const routed = routedClientType(id, null);
  const thinking = routed === null ? undefined : OFFICIAL_THINKING[routed];
  return thinking === undefined ? null : { thinking, model: id };
}

/**
 * The level a gateway sends for `none` on this model: the level its vendor runs `none` as, which is
 * `none` where the vendor can turn thinking off and the lowest level above it otherwise. Claude
 * Opus 5.5 always thinks, and OpenRouter answers its `none` with 400 "Reasoning is mandatory for
 * this endpoint and cannot be disabled" (verified live 2026-12-13), so a gateway runs it at `low`,
 * as anthropic-official does. A model of no known family keeps `none`.
 */
export function upstreamNoneLevel(model: string): ThinkingLevel {
  const upstream = upstreamThinking(model);
  if (upstream === null) return ThinkingLevel.NONE;

  const applied = appliedThinkingLevelOf(
    upstream.thinking,
    upstream.model,
    ThinkingLevel.NONE,
  );
  return applied ?? ThinkingLevel.NONE;
}

/**
 * The default the vendor documents for the model a gateway serves under this id, so that a gateway
 * row defaults as the same model does on its vendor's endpoint; undefined where the id's family is
 * not known or the vendor documents none (MMSP-RFC-0014 §3.3).
 */
export function upstreamDefaultThinkingLevel(
  model: string,
): ThinkingLevel | undefined {
  const upstream = upstreamThinking(model);
  return upstream?.thinking.defaultThinkingLevel(upstream.model);
}
