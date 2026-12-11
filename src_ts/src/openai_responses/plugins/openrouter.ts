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
import type { UniConfig } from "../../types";

/**
 * OpenRouter's Responses API names the audio formats it takes for an audio part's
 * `input_audio.format`: WAV and MP3 (openrouter.ai/docs/guides/overview/multimodal/audio, read
 * 2026-12-11).
 */
const AUDIO_FORMATS: Record<string, string> = {
  "audio/wav": "wav",
  "audio/mpeg": "mp3",
};

/**
 * What OpenRouter's Responses API needs of an audio part.
 *
 * It takes audio as `{"type": "input_audio", "input_audio": {"data": <base64>, "format": "wav" |
 * "mp3"}}`; its request validator answers OpenAI's `audio_url` part, and any other format, with 400
 * "Invalid Responses API request" before routing (verified 2026-12-11 with openai/gpt-6.3-astra).
 */
export class OpenRouterPlugin extends ClientPlugin {
  static readonly hosts = ["openrouter.ai"];

  async onRequest(
    _config: UniConfig,
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    request: Record<string, any>,
  ): Promise<void> {
    for (const entry of request.input) {
      if (entry?.type !== "message" || !Array.isArray(entry.content)) continue;

      for (const [index, part] of entry.content.entries()) {
        if (part?.type !== "input_audio" || typeof part.audio_url !== "string")
          continue;

        // the part holds data:<type>;base64,<data>, as the transform writes it
        const comma = part.audio_url.indexOf(",");
        const type = part.audio_url.slice(5, comma).split(";")[0];
        const format = AUDIO_FORMATS[type];
        if (!format) {
          throw new UnsupportedContentError({
            client: "OpenaiResponsesClient",
            itemType: "inline_data",
            message: `OpenRouter does not support ${type} audio; send WAV or MP3.`,
          });
        }
        entry.content[index] = {
          type: "input_audio",
          input_audio: { data: part.audio_url.slice(comma + 1), format },
        };
      }
    }
  }
}
