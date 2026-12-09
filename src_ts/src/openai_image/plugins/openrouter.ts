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
import type { UniConfig } from "../../types";

/**
 * What OpenRouter's images endpoint needs of an OpenAI Images request, and what it bills.
 *
 * OpenRouter has no `/images/edits` (404, verified live 2026-11-28): its images endpoint takes the
 * reference images as `input_references`, each a `{"type": "image_url", "image_url": {"url"}}`
 * holding an HTTP(S) or data URL. Seedream is billed by the generated image, whatever tokens the
 * answer reports ($0.018 for a 1024x1024 image of 4,096 tokens on Seedream 5.0 Flash), so its usage
 * counts 1,000 image tokens of the response per image and an all-zero prompt (MMSP-RFC-0012 §6).
 * The $0.008 that Seedream 5.5 bills per reference image beside it is not counted: the answer
 * reports no reference.
 */
export class OpenRouterPlugin extends ClientPlugin {
  static readonly hosts = ["openrouter.ai"];

  async onRequest(
    _config: UniConfig,
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    request: Record<string, any>,
  ): Promise<void> {
    if (request.path === "/images/edits") {
      request.path = "/images/generations";
      request.body.input_references = request.body.images.map(
        (image: { image_url: string }) => ({
          type: "image_url",
          image_url: { url: image.image_url },
        }),
      );
      delete request.body.images;
    }
  }

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  onWireEvent(wireEvent: any): void {
    if (this.model.toLowerCase().includes("bytedance-seed/seedream-")) {
      wireEvent.usage = {
        input_tokens: 0,
        output_tokens: 1000 * wireEvent.data.length,
        output_tokens_details: { image_tokens: 1000 * wireEvent.data.length },
      };
    }
  }
}
