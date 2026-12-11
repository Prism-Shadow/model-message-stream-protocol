# dashscope-video：DashScope 异步视频生成，TokenDance 新增 HappyWan、Wan3.0 与 HappyHorse 1.1

- **Date:** 2026-12-11
- **Type:** feature
- **Scope:** `dashscope_video`, `credentials`, `auto_client`, `registry`, `integration`, `tests`, `ci`, `llmsdk_docs`, `design`, `site`, `skills`
- **PR:** [#381](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/381)

[English](2026-12-11-dashscope-video.md)

## 变更内容

- 新增兼容客户端 `dashscope-video`（Python 与 TypeScript），对接 DashScope 的异步视频生成：每条消息通过 `POST /services/aigc/video-generation/video-synthesis`（带 `X-DashScope-Async: enable`）创建一个任务，每 15 秒读一次 `GET /tasks/{task_id}`，直到任务离开 `PENDING` / `RUNNING`，再不带凭据从 `video_url` 下载视频，作为一个 `inline_data` 内容项流出，类型为 `video/mp4`（`output_format: "mov"` 时为 `video/quicktime`）。创建请求不经 SDK 重试。任务以 `FAILED`、`CANCELED` 或 `UNKNOWN` 结束时抛出 `ProviderStreamError`，带任务的 `code`（没有时为状态）和 `message`；任务运行超过 30 分钟同样抛出；中断立即停止等待。
- 消息的文本作为提示词，每张图片（`image_url.done`，或 MIME 类型为 `image/*` 的 `inline_data.done`）作为 `reference_image`，每个音频 `inline_data.done` 作为 `reference_audio`，URL 原样发送，字节转为 data URL；不发送 `reference_task_type`，由模型判定任务类型。其他内容项（包括视频）抛出 `UnsupportedContentError`。
- `video_config` 映射为任务的 `parameters`：`resolution` 的 `360p` 发送为 `480P`，`720p` 为 `720P`，`1080p` 为 `1080P`（`4K` 抛出 `UnsupportedParameterError`）；`aspect_ratio` 发送为 `ratio`（`2:3` 与 `3:2` 抛错）；`duration` 原样发送。`fast_mode` 抛错；该客户端不列出模型。
- 用量按 `usage.output_video_duration` 每秒计 `1,000` 个 `response_tokens.video`，`prompt_tokens` 全为 `0`，其余分桶为 null。
- 该客户端类型读取 `DASHSCOPE_API_KEY` / `DASHSCOPE_BASE_URL`，默认端点为 `https://dashscope.aliyuncs.com/api/v1`。它的 `tokendance` 插件改用 `POST /video-synthesis` 创建任务，这是 TokenDance 网关在每个模型系列的 base URL 下提供的路径。
- 注册表新增 TokenDance 的六行；`happywan` 作为 `slow` 的 `support_video_generation` 用例加入 `.github/ci/models.json` 的 `dashscope-video` 分组。
- 两种语言的共享测试把每个用量分桶作为 `ModalityCounts`（五个键，均不为负）而非数字检查；Python 的拼接用例跳过视频模型，否则不带 `video_config` 时会生成由模型决定时长的视频。
- 模型索引把 `happywan`、`happyhorse-*` 与 `wan*` 归入厂商 Alibaba。

## 注册表元数据

价格取自 `https://tokendance.space/portal/api/models/all` 的 `items` 费率（2026-12-11 读取），按 1080P 费率存为每百万视频输出 token 的价格（每秒 1,000 个）。

| 模型 | Base URL | 输入 | 输出 | 1080P / 720P / 480P 每秒 | 每 1M 的 `response_tokens` |
| --- | --- | --- | --- | --- | --- |
| `happywan` | `https://tokendance.space/gateway/alibaba/happywan/v1` | Text, Image, Audio | Video | ¥0.828 / ¥0.414 / ¥0.207 | `{video: 828}` CNY |
| `happywan-prime` | `https://tokendance.space/gateway/alibaba/happywan/v1` | Text, Image, Audio | Video | ¥1.422 / ¥0.711 / ¥0.3555 | `{video: 1422}` CNY |
| `wan3.0-video` | `https://tokendance.space/gateway/alibaba/wan3/v1` | Text, Image, Audio | Video | ¥1.2 / ¥0.6 / ¥0.3 | `{video: 1200}` CNY |
| `wan3.0-video-prime` | `https://tokendance.space/gateway/alibaba/wan3/v1` | Text, Image, Audio | Video | ¥1.8 / ¥0.9 / ¥0.45 | `{video: 1800}` CNY |
| `happyhorse-1.1-t2v` | `https://tokendance.space/gateway/alibaba/happyhorse/v1` | Text | Video | ¥0.6 / ¥0.45 / ¥0.225 | `{video: 600}` CNY |
| `happyhorse-1.1-r2v` | `https://tokendance.space/gateway/alibaba/happyhorse/v1` | Text, Image | Video | ¥0.6 / ¥0.45 / ¥0.225 | `{video: 600}` CNY |

每行的 `prompt_tokens` 均为 `{text: 0}`。HappyWan 的输入视频按输出费率计费（`happywan-prime` 在 1080P 下为每秒 ¥0.8532），但该客户端不发送视频。
