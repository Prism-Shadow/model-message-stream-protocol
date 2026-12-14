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
 * The thinking levels the playground offers for the model, client type and base URL its page has
 * chosen (MMSP-RFC-0014): a registry row's `thinking` where one matches, else what the client
 * derives, so a model id typed in gets it too.
 */

import { thinkingInfo } from "../clientThinking";
import { CLIENT_CREDENTIALS, routedClientType } from "../credentials";
import { listSupportedModels } from "../registry";
import type { ThinkingInfo } from "../thinkingLevels";

/**
 * What the level menu shows: the row's `thinking`, left out where no level is listed, so that the
 * client sends nothing for any level.
 */
export interface ThinkingChoices {
  thinking?: ThinkingInfo;
}

function trimmedUrl(url: string): string {
  return url.trim().replace(/\/+$/, "");
}

/**
 * The thinking choices of a model through a client type and base URL.
 *
 * @param model - The model id
 * @param clientType - The client type the request goes through
 * @param baseUrl - The base URL typed in, else the client's default endpoint
 */
export function thinkingChoices(
  model: string | undefined,
  clientType: string | undefined,
  baseUrl: string | undefined,
): ThinkingChoices {
  if (!model || !clientType) return {};
  const routed = routedClientType(model, clientType);
  if (routed === null) return {};

  const credentials = CLIENT_CREDENTIALS[routed];
  const endpoint = trimmedUrl(
    baseUrl ||
      process.env[credentials.baseUrlEnv] ||
      credentials.defaultBaseUrl,
  );
  const row = listSupportedModels().find(
    (entry) =>
      entry.model === model &&
      entry.client === clientType &&
      trimmedUrl(entry.base_url) === endpoint,
  );
  const thinking =
    row !== undefined ? row.thinking : thinkingInfo(model, clientType);
  return thinking === undefined ? {} : { thinking };
}
