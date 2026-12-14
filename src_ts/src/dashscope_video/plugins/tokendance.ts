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
 * Where TokenDance's DashScope gateway takes a video-synthesis task.
 *
 * The gateway serves each model family under a base URL of its own
 * (`https://tokendance.space/gateway/alibaba/happywan/v1`) and creates a task by
 * `POST /video-synthesis` under it, answering DashScope's own path with 404 (verified live
 * 2026-12-11); the task path, the bodies and the answers are DashScope's.
 */
export class TokenDancePlugin extends ClientPlugin {
  static readonly hosts = ["tokendance.space"];

  async onRequest(
    _config: UniConfig,
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    request: Record<string, any>,
  ): Promise<void> {
    if (request.path === "/services/aigc/video-generation/video-synthesis") {
      request.path = "/video-synthesis";
    }
  }
}
