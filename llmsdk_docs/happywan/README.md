# HappyWan video generation

Alibaba's HappyWan all-in-one video generation models (`happywan`, `happywan-prime`, `happywan-prime-us`) on DashScope's asynchronous `video-synthesis` protocol, and TokenDance's gateway for `happywan` and `happywan-prime`.

## Wire

- Create a task: `POST {base}/services/aigc/video-generation/video-synthesis` with `X-DashScope-Async: enable` on Alibaba (workspace hosts `https://{WorkspaceId}.{region}.maas.aliyuncs.com/api/v1` only, not `dashscope.aliyuncs.com`); `POST https://tokendance.space/gateway/alibaba/happywan/v1/video-synthesis` on TokenDance, where the Alibaba path answers 404.
- The answer carries `output.task_id`; poll `GET {base}/tasks/{task_id}` until `output.task_status` leaves `PENDING` / `RUNNING`: `SUCCEEDED` (with `output.video_url`, valid 24 hours), `FAILED` (with `output.code`, `output.message`), `CANCELED` or `UNKNOWN`.
- Body: `model`; `input.prompt` (up to 25,000 characters) and/or `input.media` (`first_frame`, `last_frame`, `reference_image` up to 50, `reference_video` and `reference_audio` up to 10 each and 45 s in total; images and audio as URL or data URI, video as URL only); `parameters`: `reference_task_type` (`auto` default, `reference`, `edit`, `extend`), `resolution` (`480P`, `720P`, `1080P` default), `ratio` (`adaptive` default, `21:9`, `16:9`, `4:3`, `1:1`, `3:4`, `9:16`), `duration` (2–45 whole seconds, `-1` default = model decides), `audio` (default `true`), `return_last_frame`, `output_format` (`mp4` default, `mov`), `watermark`.
- Usage on success: `duration`, `input_video_duration`, `output_video_duration` (seconds, float), `video_count`, `fps`, `SR`, `ratio`.

## Price

Billed per second of input video and of output video, both at the output resolution's rate; failed tasks are free. CNY per second:

| Model | Rate | 480P in / out | 720P in / out | 1080P in / out |
| --- | --- | --- | --- | --- |
| `happywan` | Alibaba Beijing list | 0.3 / 0.3 | 0.6 / 0.6 | 1.2 / 1.2 |
| `happywan` | TokenDance billed (`items`) | 0.207 / 0.207 | 0.414 / 0.414 | 0.828 / 0.828 |
| `happywan-prime` | Alibaba Beijing list | 0.27 / 0.45 | 0.54 / 0.9 | 1.08 / 1.8 |
| `happywan-prime` | TokenDance billed (`items`) | 0.2133 / 0.3555 | 0.4266 / 0.711 | 0.8532 / 1.422 |

## Files

- [docs/api-reference.zh.md](docs/api-reference.zh.md) — Alibaba's API reference
- [docs/pricing.zh.md](docs/pricing.zh.md) — Alibaba's price table, every region
- [docs/tokendance-protocol.zh.md](docs/tokendance-protocol.zh.md) — TokenDance's protocol page
- [docs/tokendance-catalog.md](docs/tokendance-catalog.md) — TokenDance's catalog and gateway model records
