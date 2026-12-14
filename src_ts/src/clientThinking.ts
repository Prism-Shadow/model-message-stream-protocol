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
 * The thinking levels of any model id and client type (MMSP-RFC-0014 §3.4): the client is picked
 * as AutoLLMClient picks it, and its folder's thinking module says what each level sends.
 *
 * Like the thinking modules it reads, this imports no SDK, so the registry can fill its rows
 * through it.
 */

import * as antMessages from "./ant_messages/thinking";
import * as anthropicOfficial from "./anthropic_official/thinking";
import { routedClientType } from "./credentials";
import * as deepseekOfficial from "./deepseek_official/thinking";
import { RoutingError } from "./errors";
import * as googleGenai from "./google_genai/thinking";
import * as googleOfficial from "./google_official/thinking";
import * as minimaxOfficial from "./minimax_official/thinking";
import * as mmsp from "./mmsp/thinking";
import * as moonshotOfficial from "./moonshot_official/thinking";
import * as openaiChat from "./openai_chat/thinking";
import * as openaiChatVllmAdapter from "./openai_chat_vllm_adapter/thinking";
import * as openaiOfficial from "./openai_official/thinking";
import * as openaiResponses from "./openai_responses/thinking";
import {
  ClientThinking,
  ThinkingFields,
  appliedThinkingLevelOf,
  defaultThinkingLevelOf,
  thinkingCanDisableOf,
  thinkingFieldsOf,
  thinkingLevelsOf,
} from "./thinkingLevels";
import { ThinkingLevel } from "./types";
import * as zaiOfficial from "./zai_official/thinking";

/**
 * The level mapping of each client type that sends a thinking parameter; every other client type
 * sends none.
 */
const CLIENT_THINKING: Readonly<Record<string, ClientThinking>> = {
  "openai-official": openaiOfficial,
  "anthropic-official": anthropicOfficial,
  "google-official": googleOfficial,
  "zai-official": zaiOfficial,
  "moonshot-official": moonshotOfficial,
  "deepseek-official": deepseekOfficial,
  "minimax-official": minimaxOfficial,
  "openai-responses": openaiResponses,
  "openai-chat": openaiChat,
  "openai-chat-vllm-adapter": openaiChatVllmAdapter,
  "ant-messages": antMessages,
  "google-genai": googleGenai,
  mmsp,
};

/**
 * The level mapping of the client AutoLLMClient would build for this model id and client type,
 * reading no CLIENT_TYPE; null for a client that sends no thinking parameter.
 *
 * @throws RoutingError The client type is unknown, or none is given and the model id's family is
 *   not known.
 */
function clientThinking(
  model: string,
  clientType?: string | null,
): ClientThinking | null {
  const routed = routedClientType(model, clientType);
  if (routed === null) {
    throw new RoutingError({
      model,
      clientType: clientType || null,
      message: clientType
        ? `Unknown client type ${JSON.stringify(clientType)}.`
        : `No client for model ${JSON.stringify(model)}: its family is not known. Pass a client type.`,
    });
  }

  return CLIENT_THINKING[routed] ?? null;
}

/**
 * The thinking levels that send distinct thinking parameters to this model through this client
 * type, from lowest to highest; empty where the client sends no thinking parameter or the same one
 * for every level. Works for any model id, not only registry rows.
 *
 * @param model - The model id
 * @param clientType - The client type, or none to route by the model id's family
 * @throws RoutingError Where AutoLLMClient would throw it.
 */
export function thinkingLevelsFor(
  model: string,
  clientType?: string | null,
): ThinkingLevel[] {
  return thinkingLevelsOf(clientThinking(model, clientType), model);
}

/**
 * The listed level a request at this level runs as on this model and client type; undefined where
 * the model has no listed levels.
 *
 * @throws RoutingError Where AutoLLMClient would throw it.
 */
export function appliedThinkingLevelFor(
  model: string,
  clientType: string | null | undefined,
  level: ThinkingLevel,
): ThinkingLevel | undefined {
  return appliedThinkingLevelOf(
    clientThinking(model, clientType),
    model,
    level,
  );
}

/**
 * The default level of this model through this client type (MMSP-RFC-0014 §3.3): the listed level
 * of the one its vendor documents, else the median of its listed levels, the higher middle one for
 * an even count. Undefined where the model has no listed levels, and for openai-chat, whose request
 * without a level sends nothing.
 *
 * @throws RoutingError Where AutoLLMClient would throw it.
 */
export function defaultThinkingLevelFor(
  model: string,
  clientType?: string | null,
): ThinkingLevel | undefined {
  return defaultThinkingLevelOf(clientThinking(model, clientType), model);
}

/**
 * Whether thinking can be turned off on this model through this client type: true where `none` is
 * listed and turns it off; false where `none` is missing or only asks for the least thinking
 * (Gemini's "minimal", Claude Sonnet 5.5's "between_tools"); undefined where no level is listed.
 *
 * @throws RoutingError Where AutoLLMClient would throw it.
 */
export function thinkingCanDisableFor(
  model: string,
  clientType?: string | null,
): boolean | undefined {
  return thinkingCanDisableOf(clientThinking(model, clientType), model);
}

/**
 * The thinking fields of a registry or server row: what its client derives, or the levels and
 * default the row states (MMSP-RFC-0014 §3.5).
 *
 * @throws RoutingError Where AutoLLMClient would throw it.
 */
export function thinkingFieldsFor(
  model: string,
  clientType: string | null | undefined,
  stated?: Parameters<typeof thinkingFieldsOf>[2],
): ThinkingFields {
  return thinkingFieldsOf(clientThinking(model, clientType), model, stated);
}
