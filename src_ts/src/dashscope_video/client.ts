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

import OpenAI from "openai";
import { LLMClient } from "../baseClient";
import { CLIENT_CREDENTIALS } from "../credentials";
import {
  ApiKeyRequiredError,
  InvalidMessageError,
  ProviderStreamError,
  UnsupportedContentError,
  UnsupportedOperationError,
  UnsupportedParameterError,
} from "../errors";
import { enabledPlugins } from "../plugin";
import {
  emptyModalityCounts,
  UniConfig,
  UniEvent,
  UniMessage,
} from "../types";
import { openaiClientOptions, resolveCredentials } from "../utils";
import { PLUGINS } from "./plugins";

/** One item of a task's `input.media`. */
interface Media {
  type: "reference_image" | "reference_audio";
  url: string;
}

/**
 * A video-synthesis task as the create and task endpoints answer it, as far as the client reads it.
 *
 * Not read: `request_id` and `model` (the answer's own bookkeeping), `output.submit_time`,
 * `scheduled_time`, `end_time` and `orig_prompt` (the task's history), `output.last_frame_url` (never
 * asked for), and of the usage `duration` (input and output seconds together), `input_video_duration`
 * (the client sends no video, so it is 0), `video_count` (always 1), `fps`, `SR` and `ratio` (the
 * video's own format, which its bytes carry).
 */
interface VideoTask {
  output: {
    task_id: string;
    task_status: string;
    video_url?: string;
    output_format?: string;
    code?: string;
    message?: string;
  };
  usage?: {
    output_video_duration?: number;
  };
}

// DashScope's resolution tiers for VideoConfig's: 360p takes the lowest tier, 480P, so that a video
// is never sharper than asked for by less than a tier; no tier reaches 4K
const RESOLUTIONS: Record<string, string> = {
  "360p": "480P",
  "720p": "720P",
  "1080p": "1080P",
};

// VideoConfig's aspect ratios DashScope takes; it has no 2:3 or 3:2
const RATIOS = ["1:1", "3:4", "4:3", "9:16", "16:9", "21:9"];

/**
 * DashScope's asynchronous video synthesis: `POST /services/aigc/video-generation/video-synthesis`
 * creates a task, `GET /tasks/{task_id}` reports it until it ends, and the video is downloaded from
 * the link its answer gives.
 *
 * Each message is one task, its text the prompt and its images and audio the references. The OpenAI
 * SDK carries the requests, as TokenDance answers errors in OpenAI's format and DashScope's answers
 * are plain JSON.
 */
export class DashscopeVideoClient extends LLMClient {
  protected _model: string;
  private _client: OpenAI;
  // seconds between two reads of a task, as DashScope suggests, and before giving it up
  pollInterval = 15;
  pollTimeout = 1800;

  /**
   * Initialize the DashScope video synthesis client with model, API key, and base URL.
   */
  constructor(options: {
    model: string;
    apiKey?: string;
    baseUrl?: string | null;
    defaultHeaders?: Record<string, string>;
  }) {
    super();
    this._model = options.model;
    const { apiKey: key, baseUrl: url } = resolveCredentials(
      this.constructor.name,
      "dashscope-video",
      options,
    );
    // The wrapped OpenAI SDK falls back to OPENAI_API_KEY when handed undefined, which would send
    // an OpenAI credential to the DashScope host, so fail loudly instead.
    if (!key) {
      throw new ApiKeyRequiredError({
        client: this.constructor.name,
        clientType: "dashscope-video",
        baseUrl: null,
      });
    }
    this._client = new OpenAI({
      apiKey: key,
      baseURL: url || CLIENT_CREDENTIALS["dashscope-video"].defaultBaseUrl,
      ...openaiClientOptions("dashscope-video", {
        baseUrl: options.baseUrl,
        apiKey: key,
        defaultHeaders: options.defaultHeaders,
      }),
    });
    this._plugins = enabledPlugins(
      PLUGINS,
      options.model,
      this._client.baseURL,
      this._client,
    );
  }

  /**
   * Transform universal configuration to the task's `parameters`.
   *
   * Without a video_config the task takes DashScope's defaults: 1080P, an adaptive ratio and a
   * duration the model decides.
   */
  transformUniConfigToModelConfig(config: UniConfig): Record<string, unknown> {
    if (config.fast_mode) {
      throw new UnsupportedParameterError({
        client: this.constructor.name,
        parameter: "fast_mode",
        message: "DashScope video synthesis does not support fast mode.",
      });
    }

    const parameters: Record<string, unknown> = {};
    const videoConfig = config.video_config;
    if (videoConfig?.resolution !== undefined) {
      const resolution = RESOLUTIONS[videoConfig.resolution];
      if (resolution === undefined) {
        throw new UnsupportedParameterError({
          client: this.constructor.name,
          parameter: "video_config",
          message: `DashScope video synthesis does not support the resolution ${videoConfig.resolution}; it takes 360p, 720p or 1080p.`,
        });
      }
      parameters.resolution = resolution;
    }
    if (videoConfig?.aspect_ratio !== undefined) {
      if (!RATIOS.includes(videoConfig.aspect_ratio)) {
        throw new UnsupportedParameterError({
          client: this.constructor.name,
          parameter: "video_config",
          message: `DashScope video synthesis does not support the aspect ratio ${videoConfig.aspect_ratio}; it takes ${RATIOS.join(", ")}.`,
        });
      }
      parameters.ratio = videoConfig.aspect_ratio;
    }
    if (videoConfig?.duration !== undefined) {
      parameters.duration = videoConfig.duration;
    }
    return parameters;
  }

  /**
   * Transform universal messages to the tasks to create, one per message.
   *
   * Each task is the message's text, the prompt, and its media: each image a `reference_image` and
   * each audio a `reference_audio`, an image URL as it is and inline bytes as a data URL. The task
   * type is left to the model (`auto`), which takes references with or without a prompt.
   */
  transformUniMessageToModelInput(messages: UniMessage[]): [string, Media[]][] {
    const tasks: [string, Media[]][] = [];
    for (const [messageIndex, msg] of messages.entries()) {
      let msgText = "";
      const media: Media[] = [];
      for (const item of msg.content_items) {
        if (item.type === "text.done") {
          msgText += item.text;
        } else if (item.type === "image_url.done") {
          media.push({ type: "reference_image", url: item.image_url });
        } else if (
          item.type === "inline_data.done" &&
          ["image/", "audio/"].some((prefix) =>
            item.mime_type.toLowerCase().startsWith(prefix),
          )
        ) {
          const data = item.data.toString("base64");
          media.push({
            type: item.mime_type.toLowerCase().startsWith("image/")
              ? "reference_image"
              : "reference_audio",
            url: `data:${item.mime_type};base64,${data}`,
          });
        } else {
          // a reference video goes by a public URL only, which no content item carries
          throw new UnsupportedContentError({
            client: this.constructor.name,
            itemType: item.type,
            message:
              "DashScope video synthesis only supports text, image and audio content items.",
          });
        }
      }
      if (!msgText && media.length === 0) {
        throw new InvalidMessageError({
          client: this.constructor.name,
          message: `message ${messageIndex} has nothing ${this.constructor.name} can send`,
          messageIndex,
        });
      }
      tasks.push([msgText, media]);
    }
    return tasks;
  }

  /**
   * Transform one answer about a task into a universal event: the video once it has succeeded,
   * nothing while it waits or runs.
   *
   * modelOutput pairs the answer with the video's bytes, null before it succeeded. The MIME type is
   * the answer's `output_format`: `mov` is QuickTime, and `mp4`, the default, MP4.
   */
  transformModelOutputToUniEvent(
    modelOutput: [VideoTask, Buffer | null],
  ): UniEvent {
    const [task, video] = modelOutput;
    if (video === null) {
      return {
        role: "assistant",
        event_type: "delta",
        content_items: [],
        usage_metadata: null,
        finish_reason: null,
      };
    }

    return {
      role: "assistant",
      event_type: "delta",
      content_items: [
        {
          type: "inline_data.delta",
          data: video,
          mime_type:
            task.output.output_format === "mov" ? "video/quicktime" : "video/mp4",
        },
      ],
      usage_metadata: null,
      finish_reason: null,
    };
  }

  /**
   * The bytes of a task's video, downloaded from its `video_url`.
   *
   * The link points at object storage, not at the endpoint, so the download goes through a fetch of
   * its own and carries no credential, neither the key nor the default headers (MMSP-RFC-0006 §7).
   *
   * @throws ProviderStreamError The download answered with an HTTP error, whose status is the code.
   */
  private async _videoBytes(
    url: string,
    signal?: AbortSignal,
  ): Promise<Buffer> {
    const response = await fetch(url, { signal });
    if (!response.ok) {
      throw new ProviderStreamError({
        client: this.constructor.name,
        code: response.status,
        message: `The generated video could not be downloaded: ${response.status} ${response.statusText}`,
      });
    }
    return Buffer.from(await response.arrayBuffer());
  }

  /**
   * Generate a video for each message: create its task, read the task until it ends, and download
   * the video of a task that succeeded.
   *
   * @throws ProviderStreamError A task failed, was canceled or is unknown (the code is the task's
   *   `code`, else its status), or it still runs after pollTimeout seconds.
   */
  async *_streamingResponseInternal(options: {
    messages: UniMessage[];
    config: UniConfig;
    signal?: AbortSignal;
  }): AsyncGenerator<UniEvent> {
    const parameters = this.transformUniConfigToModelConfig(options.config);
    let videoTokens = 0;
    for (const [prompt, media] of this.transformUniMessageToModelInput(
      options.messages,
    )) {
      const input: Record<string, unknown> = {};
      if (prompt) input.prompt = prompt;
      if (media.length > 0) input.media = media;
      const request: { path: string; body: Record<string, unknown> } = {
        path: "/services/aigc/video-generation/video-synthesis",
        body: { model: this._model, input, parameters },
      };
      for (const plugin of this._plugins) {
        await plugin.onRequest(options.config, request, options.signal);
      }
      // a create request the SDK retried after a lost answer would create and bill a second task
      let task = await this._client.post<VideoTask>(request.path, {
        body: request.body,
        headers: { "X-DashScope-Async": "enable" },
        maxRetries: 0,
        signal: options.signal,
      });
      const deadline = Date.now() + this.pollTimeout * 1000;
      for (;;) {
        for (const plugin of this._plugins) plugin.onWireEvent(task);
        const status = task.output.task_status;
        if (status === "SUCCEEDED") {
          break;
        }
        if (status !== "PENDING" && status !== "RUNNING") {
          throw new ProviderStreamError({
            client: this.constructor.name,
            code: task.output.code ?? status,
            message: `The video task ${task.output.task_id} ended ${status}: ${task.output.message ?? "no message"}`,
          });
        }
        const event = this.transformModelOutputToUniEvent([task, null]);
        for (const plugin of this._plugins) plugin.onEvent(event);
        yield event;

        if (Date.now() >= deadline) {
          throw new ProviderStreamError({
            client: this.constructor.name,
            code: status,
            message: `The video task ${task.output.task_id} is still ${status} after ${this.pollTimeout} s.`,
          });
        }
        await new Promise<void>((resolve, reject) => {
          options.signal?.throwIfAborted();
          const onAbort = () => {
            clearTimeout(timer);
            reject(options.signal!.reason);
          };
          const timer = setTimeout(() => {
            options.signal?.removeEventListener("abort", onAbort);
            resolve();
          }, this.pollInterval * 1000);
          options.signal?.addEventListener("abort", onAbort, { once: true });
        });
        task = await this._client.get<VideoTask>(
          `/tasks/${task.output.task_id}`,
          { signal: options.signal },
        );
      }

      const video = await this._videoBytes(
        task.output.video_url!,
        options.signal,
      );
      const event = this.transformModelOutputToUniEvent([task, video]);
      for (const plugin of this._plugins) plugin.onEvent(event);
      yield event;
      // 1,000 video tokens a second of the video, which is what DashScope bills (MMSP-RFC-0012 §6)
      videoTokens += Math.round(
        (task.usage?.output_video_duration ?? 0) * 1000,
      );
    }

    yield {
      role: "assistant",
      event_type: "stop",
      content_items: [],
      usage_metadata: {
        cached_tokens: null,
        prompt_tokens: emptyModalityCounts(),
        thoughts_tokens: null,
        response_tokens: { ...emptyModalityCounts(), video: videoTokens },
      },
      finish_reason: "stop",
    };
  }

  /**
   * DashScope's video synthesis has no models endpoint.
   *
   * @throws UnsupportedOperationError Always.
   */
  async listModels(): Promise<string[]> {
    throw new UnsupportedOperationError({
      client: this.constructor.name,
      operation: "listModels",
      message: "DashScope's video synthesis has no models endpoint.",
    });
  }
}
