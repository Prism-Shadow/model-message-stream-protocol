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

import { ClientPlugin } from "../../plugin";
import { ThinkingLevel, type UniConfig } from "../../types";

/**
 * OpenRouter lists xhigh as Helium's highest supported effort (GET /api/v1/models, 2026-12-22).
 */
export class GeminiPlugin extends ClientPlugin {
  static readonly models = "^google/gemini-helium$";

  static thinkingParams(
    _model: string,
    level: ThinkingLevel,
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    params: Record<string, any>,
  ): void {
    if (level === ThinkingLevel.MAX) params.reasoning.effort = "xhigh";
  }

  async onRequest(
    config: UniConfig,
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    request: Record<string, any>,
  ): Promise<void> {
    if (config.thinking_level !== undefined) {
      GeminiPlugin.thinkingParams(this.model, config.thinking_level, request);
    }
  }
}
