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
 * What TokenDance's OpenAI Images gateway needs of a request, and what it bills.
 *
 * Its image models take no `/images/edits` ("不支持协议 'openai:image-edits'") and ignore `images`
 * on `/images/generations`; they read the reference images from `image`, a list of HTTP(S) or data
 * URLs (verified live 2026-11-28 on Qwen-Image 2.1). Every model of its `openai:image-generations`
 * protocol bills per generated image and nothing for the input, while the answer reports the
 * image's size or its tokens, so its usage counts 1,000 image tokens of the response per image and
 * an all-zero prompt (MMSP-RFC-0012 §6).
 */
export class TokenDancePlugin extends ClientPlugin {
  static readonly hosts = ["tokendance.space"];

  async onRequest(
    _config: UniConfig,
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    request: Record<string, any>,
  ): Promise<void> {
    if (request.path === "/images/edits") {
      request.path = "/images/generations";
      request.body.image = request.body.images.map(
        (image: { image_url: string }) => image.image_url,
      );
      delete request.body.images;
    }
  }

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  onWireEvent(wireEvent: any): void {
    wireEvent.usage = {
      input_tokens: 0,
      output_tokens: 1000 * wireEvent.data.length,
      output_tokens_details: { image_tokens: 1000 * wireEvent.data.length },
    };
  }
}
