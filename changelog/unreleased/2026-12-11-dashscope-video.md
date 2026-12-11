# dashscope-video: DashScope's asynchronous video synthesis, and HappyWan, Wan3.0 and HappyHorse 1.1 on TokenDance

- **Date:** 2026-12-11
- **Type:** feature
- **Scope:** `dashscope_video`, `credentials`, `auto_client`, `registry`, `integration`, `tests`, `ci`, `llmsdk_docs`, `design`, `site`, `skills`
- **PR:** [#381](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/381)

[中文版](2026-12-11-dashscope-video.zh.md)

## What changed

- The new compatible client `dashscope-video`, in Python and TypeScript, speaks DashScope's asynchronous video synthesis: each message creates a task by `POST /services/aigc/video-generation/video-synthesis` with `X-DashScope-Async: enable`, `GET /tasks/{task_id}` reads it every 15 s until it leaves `PENDING` / `RUNNING`, and the video is downloaded from its `video_url` without credentials and streamed as one `inline_data` item, `video/mp4` (`video/quicktime` for `output_format: "mov"`). The create request is sent with no SDK retry. A task that ends `FAILED`, `CANCELED` or `UNKNOWN` raises `ProviderStreamError` with the task's `code` (else its status) and `message`, and so does a task still running after 30 minutes; an abort stops the wait at once.
- A message's text is the prompt, each image (`image_url.done`, or `inline_data.done` with an `image/*` MIME type) a `reference_image` and each audio `inline_data.done` a `reference_audio`, a URL as it is and bytes as a data URL; `reference_task_type` is not sent, so the model picks the task type. Any other item, a video among them, raises `UnsupportedContentError`.
- `video_config` maps onto the task's `parameters`: `resolution` `360p` as `480P`, `720p` as `720P`, `1080p` as `1080P` (`4K` raises `UnsupportedParameterError`), `aspect_ratio` as `ratio` (`2:3` and `3:2` raise), `duration` as it is. `fast_mode` raises; the client lists no models.
- Usage counts `1,000` `response_tokens.video` per second of `usage.output_video_duration`, with `prompt_tokens` all `0` and the other buckets null.
- The client type reads `DASHSCOPE_API_KEY` / `DASHSCOPE_BASE_URL`, by default `https://dashscope.aliyuncs.com/api/v1`. Its `tokendance` plugin creates the task by `POST /video-synthesis`, the path TokenDance's gateway serves under each model family's base URL.
- Six TokenDance rows joined the registry, and `happywan` joined `.github/ci/models.json` as a `slow` `support_video_generation` case under `dashscope-video`.
- The shared suites of both languages checked each usage bucket as a `ModalityCounts` (five keys, none negative) rather than as a number, and the Python concatenation case skipped video models, which without a `video_config` would make a video of the model's own length.
- The Model Index files `happywan`, `happyhorse-*` and `wan*` ids under the vendor Alibaba.

## Registry metadata

Prices at the `items` rate of `https://tokendance.space/portal/api/models/all`, read 2026-12-11, stored at the 1080P rate per million video response tokens (1,000 a second).

| Model | Base URL | Input | Output | 1080P / 720P / 480P per second | `response_tokens` per 1M |
| --- | --- | --- | --- | --- | --- |
| `happywan` | `https://tokendance.space/gateway/alibaba/happywan/v1` | Text, Image, Audio | Video | ¥0.828 / ¥0.414 / ¥0.207 | `{video: 828}` CNY |
| `happywan-prime` | `https://tokendance.space/gateway/alibaba/happywan/v1` | Text, Image, Audio | Video | ¥1.422 / ¥0.711 / ¥0.3555 | `{video: 1422}` CNY |
| `wan3.0-video` | `https://tokendance.space/gateway/alibaba/wan3/v1` | Text, Image, Audio | Video | ¥1.2 / ¥0.6 / ¥0.3 | `{video: 1200}` CNY |
| `wan3.0-video-prime` | `https://tokendance.space/gateway/alibaba/wan3/v1` | Text, Image, Audio | Video | ¥1.8 / ¥0.9 / ¥0.45 | `{video: 1800}` CNY |
| `happyhorse-1.1-t2v` | `https://tokendance.space/gateway/alibaba/happyhorse/v1` | Text | Video | ¥0.6 / ¥0.45 / ¥0.225 | `{video: 600}` CNY |
| `happyhorse-1.1-r2v` | `https://tokendance.space/gateway/alibaba/happyhorse/v1` | Text, Image | Video | ¥0.6 / ¥0.45 / ¥0.225 | `{video: 600}` CNY |

Every row's `prompt_tokens` is `{text: 0}`. An input video bills at the output rate on HappyWan (¥0.8532 a second at 1080P on `happywan-prime`), but the client sends none.
