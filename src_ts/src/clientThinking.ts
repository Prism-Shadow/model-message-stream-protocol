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
import { ClientThinking, ThinkingInfo, thinkingInfoOf } from "./thinkingLevels";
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
 * The thinking levels of any model id through a client type (MMSP-RFC-0014 §3.4): the levels that
 * send something different, `none` only where it turns thinking off, the default level, and the
 * level each other level runs as. Works for any model id, not only registry rows; undefined where
 * no level is listed, so that a request sends no thinking parameter.
 *
 * @param model - The model id
 * @param clientType - The client type, or none to route by the model id's family
 * @throws RoutingError Where AutoLLMClient would throw it.
 */
export function thinkingInfo(
  model: string,
  clientType?: string | null,
): ThinkingInfo | undefined {
  return thinkingInfoOf(clientThinking(model, clientType), model);
}

/**
 * The thinking levels of a registry row: what its client derives, or the levels and default the
 * row states (MMSP-RFC-0014 §3.5).
 *
 * @throws RoutingError Where AutoLLMClient would throw it.
 */
export function statedThinkingInfo(
  model: string,
  clientType: string | null | undefined,
  stated: NonNullable<Parameters<typeof thinkingInfoOf>[2]>,
): ThinkingInfo | undefined {
  return thinkingInfoOf(clientThinking(model, clientType), model, stated);
}
