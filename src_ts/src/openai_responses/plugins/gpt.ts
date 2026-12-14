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

import { UnsupportedContentError } from "../../errors";
import { ClientPlugin } from "../../plugin";
import { ThinkingLevel, type UniConfig } from "../../types";
import { openaiImageDetail } from "../../utils";

/**
 * The models this plugin runs on that take the "none" reasoning effort, the
 * same list openai-official keeps: GPT-5.6, GPT-6 Luna and GPT-6.1 Terra accept
 * it, on OpenRouter too (verified live 2026-10-14 and 2026-11-02). A gateway
 * serving GPT-6 Astra, GPT-6.1 Sol, GPT-6.2 Astra or GPT-6.2 Sol forwards the
 * effort to OpenAI, which rejects "none" and "minimal" with a 400 (verified
 * live 2026-09-09 against api.openai.com; OpenRouter answers GPT-6.2's "none"
 * with 400 "Reasoning is mandatory for this endpoint", verified live
 * 2026-11-18). OpenRouter lists GPT-6.3 Astra's reasoning as mandatory, with
 * efforts "low" to "max" (GET /api/v1/models, read 2026-12-11).
 */
const NONE_EFFORT_MODELS = ["gpt-5.", "gpt-6-luna", "gpt-6.1-terra"];
/**
 * The models this plugin runs on that read audio, the same list openai-official
 * keeps: only GPT-6.3 Astra (developers.openai.com/api/docs/guides/
 * audio-understanding, read 2026-12-11).
 */
const AUDIO_INPUT_MODELS = ["gpt-6.3-astra"];

/**
 * What GPT-5.6 and GPT-6 need of a Responses endpoint that forwards to OpenAI.
 *
 * The rest of GPT-6 has no off switch, so `none` runs at the lowest effort it accepts. And both
 * generations read an image at its own size by default and refuse one over 30,000 patches, so an
 * image part of a message or of a tool result asks for `detail: "high"`, which has the API fit the
 * image into its patch budget instead. Audio goes only to the model that reads it.
 */
export class GptPlugin extends ClientPlugin {
  static readonly models = "gpt-5\\.6|gpt-6";

  static thinkingParams(
    model: string,
    level: ThinkingLevel,
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    params: Record<string, any>,
  ): void {
    // `models` matches regardless of case, so this does too
    const lowered = model.toLowerCase();
    if (
      level === ThinkingLevel.NONE &&
      !NONE_EFFORT_MODELS.some((version) => lowered.includes(version))
    ) {
      params.reasoning.effort = "low";
    }
  }

  async onRequest(
    config: UniConfig,
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    request: Record<string, any>,
  ): Promise<void> {
    if (config.thinking_level !== undefined) {
      GptPlugin.thinkingParams(this.model, config.thinking_level, request);
    }

    for (const entry of request.input) {
      const parts = entry?.type === "message" ? entry.content : entry?.output;
      if (!Array.isArray(parts)) continue;

      for (const part of parts) {
        if (
          part?.type === "input_audio" &&
          !AUDIO_INPUT_MODELS.some((version) =>
            this.model.toLowerCase().includes(version),
          )
        ) {
          throw new UnsupportedContentError({
            client: "OpenaiResponsesClient",
            itemType: "inline_data",
            message: `${this.model} does not support audio inputs.`,
          });
        }
        if (part?.type !== "input_image") continue;

        const detail = openaiImageDetail(this.model, part.image_url);
        if (detail) part.detail = detail;
      }
    }
  }
}
