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

import { OpenaiChatClient } from "../openai_chat";
import { ThinkingLevel, UniConfig } from "../types";
import * as vllmThinking from "./thinking";
import type { ChatTemplateKwargs } from "./thinking";

/** Models served through vLLM's OpenAI-compatible Chat Completions API. */
export class OpenaiChatVllmAdapterClient extends OpenaiChatClient {
  protected static readonly clientType: string = "openai-chat-vllm-adapter";
  protected static _thinking = vllmThinking;

  /**
   * Return the chat_template_kwargs this model's template reads for the level.
   *
   * A model outside the table falls back to Qwen3's enable_thinking, the most widespread
   * of the conventions and inert on a template that ignores the key.
   */
  private _thinkingChatTemplateKwargs(
    thinkingLevel: ThinkingLevel,
  ): ChatTemplateKwargs {
    return vllmThinking.thinkingChatTemplateKwargs(this._model, thinkingLevel);
  }

  /** Map MMSP's level onto the thinking switch this model's chat template reads. */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  override transformUniConfigToModelConfig(config: UniConfig): any {
    const vllmConfig = super.transformUniConfigToModelConfig(config);

    if (config.thinking_level !== undefined) {
      const chatTemplateKwargs = this._thinkingChatTemplateKwargs(
        config.thinking_level,
      );
      if (Object.keys(chatTemplateKwargs).length > 0) {
        vllmConfig.chat_template_kwargs = chatTemplateKwargs;
      }
    }

    return vllmConfig;
  }
}
