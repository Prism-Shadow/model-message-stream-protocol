# TokenDance: 阿里云 HappyWan 视频生成

Source: https://tokendance.space/docs/protocol-happywan-video-synthesis.md (read 2026-12-11), verbatim.

<!-- model-detail-quickstart:start -->

HappyWan 采用异步调用。使用 TokenDance API Key 提交任务，从响应的 `output.task_id` 取出任务 ID，再查询生成结果。

### 提交任务

#### 文生视频

```bash title="cURL"
curl https://tokendance.space/gateway/alibaba/happywan/v1/video-synthesis \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "MODEL_ID",
    "input": {
      "prompt": "一只纸飞机从左向右穿过蓝天，镜头平稳跟随"
    },
    "parameters": {
      "resolution": "720P",
      "duration": 5,
      "ratio": "16:9"
    }
  }'
```

### 查询任务

```bash title="cURL"
curl https://tokendance.space/gateway/alibaba/happywan/v1/tasks/TASK_ID \
  -H "Authorization: Bearer YOUR_API_KEY"
```

用提交返回的 ID 替换 `TASK_ID`。任务成功时，`output.task_status` 为 `SUCCEEDED`，可下载 `output.video_url`。
查询有效期和视频链接有效期均为 24 小时。

查看[全模态参考、视频编辑与延长的完整示例](/docs/protocol-happywan-video-synthesis#参考生视频)。

<!-- model-detail-quickstart:end -->

标准版的调用标识为 `happywan`，优速版为 `happywan-prime`。将示例中的模型占位符换成所用标识，并将 `YOUR_API_KEY` 换成 TokenDance API Key。

### 图生视频

#### 首帧生视频

```bash title="cURL"
curl https://tokendance.space/gateway/alibaba/happywan/v1/video-synthesis \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "MODEL_ID",
    "input": {
      "prompt": "保持首帧构图，镜头缓慢推进",
      "media": [
        {
          "type": "first_frame",
          "url": "https://example.com/start.png"
        }
      ]
    },
    "parameters": {
      "resolution": "720P",
      "duration": 5
    }
  }'
```

#### 尾帧生视频

```bash title="cURL"
curl https://tokendance.space/gateway/alibaba/happywan/v1/video-synthesis \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "MODEL_ID",
    "input": {
      "prompt": "镜头沿河岸移动，最后停在尾帧画面",
      "media": [
        {
          "type": "last_frame",
          "url": "https://example.com/end.png"
        }
      ]
    },
    "parameters": {
      "resolution": "720P",
      "duration": 5
    }
  }'
```

#### 首尾帧生视频

```bash title="cURL"
curl https://tokendance.space/gateway/alibaba/happywan/v1/video-synthesis \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "MODEL_ID",
    "input": {
      "prompt": "镜头从清晨的街道平滑过渡到黄昏河岸",
      "media": [
        {
          "type": "first_frame",
          "url": "https://example.com/start.png"
        },
        {
          "type": "last_frame",
          "url": "https://example.com/end.png"
        }
      ]
    },
    "parameters": {
      "resolution": "720P",
      "duration": 5
    }
  }'
```

### 参考生视频

用 `reference_task_type: reference` 根据图片、视频、音频或其组合生成新视频。在提示词中用「图1」「视频1」「音频1」引用素材，每种素材类型分别按 `input.media` 中的顺序编号。
替换示例里的模型 ID、API Key 和素材 URL 后即可提交。

#### 仅参考图片

```bash title="cURL"
curl https://tokendance.space/gateway/alibaba/happywan/v1/video-synthesis \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "MODEL_ID",
    "input": {
      "prompt": "参考图1的角色外观，生成它在纸艺城市里散步的短片",
      "media": [
        { "type": "reference_image", "url": "https://example.com/character.png" }
      ]
    },
    "parameters": {
      "reference_task_type": "reference",
      "resolution": "720P",
      "duration": 5
    }
  }'
```

#### 仅参考视频

```bash title="cURL"
curl https://tokendance.space/gateway/alibaba/happywan/v1/video-synthesis \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "MODEL_ID",
    "input": {
      "prompt": "参考视频1的环绕运镜，生成一段展示玻璃花瓶的短片",
      "media": [
        { "type": "reference_video", "url": "https://example.com/camera.mp4" }
      ]
    },
    "parameters": {
      "reference_task_type": "reference",
      "resolution": "720P",
      "duration": 5
    }
  }'
```

#### 仅参考音频

```bash title="cURL"
curl https://tokendance.space/gateway/alibaba/happywan/v1/video-synthesis \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "MODEL_ID",
    "input": {
      "prompt": "按音频1的节奏呈现一场纸艺烟花秀，画面变化跟随节拍",
      "media": [
        { "type": "reference_audio", "url": "https://example.com/rhythm.mp3" }
      ]
    },
    "parameters": {
      "reference_task_type": "reference",
      "resolution": "720P",
      "duration": 5
    }
  }'
```

#### 参考图片、视频和音频

```bash title="cURL"
curl https://tokendance.space/gateway/alibaba/happywan/v1/video-synthesis \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "MODEL_ID",
    "input": {
      "prompt": "参考图1的角色、视频1的运镜和音频1的节奏生成短片",
      "media": [
        {
          "type": "reference_image",
          "url": "https://example.com/character.png"
        },
        {
          "type": "reference_video",
          "url": "https://example.com/camera.mp4"
        },
        {
          "type": "reference_audio",
          "url": "https://example.com/rhythm.mp3"
        }
      ]
    },
    "parameters": {
      "reference_task_type": "reference",
      "resolution": "720P",
      "duration": 5
    }
  }'
```

### 视频编辑

编辑至少需要一段 `reference_video`。设置 `reference_task_type: edit`、`ratio: adaptive` 和 `duration: -1`。

```bash title="cURL"
curl https://tokendance.space/gateway/alibaba/happywan/v1/video-synthesis \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "MODEL_ID",
    "input": {
      "prompt": "把视频1转换为黏土动画风格，保留构图和动作",
      "media": [
        {
          "type": "reference_video",
          "url": "https://example.com/source.mp4"
        }
      ]
    },
    "parameters": {
      "reference_task_type": "edit",
      "resolution": "720P",
      "ratio": "adaptive",
      "duration": -1
    }
  }'
```

### 视频延长

使用 `reference_video` 指定原视频，在提示词中写明延长方向，并设置 `reference_task_type: extend` 和 `ratio: adaptive`。
单向延长返回新增片段。双向延长返回包含原视频的完整片段。指定 `duration` 时，填写对应返回片段的时长。

```bash title="cURL"
curl https://tokendance.space/gateway/alibaba/happywan/v1/video-synthesis \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "MODEL_ID",
    "input": {
      "prompt": "将视频1向后延长，继续跟随主体的动作",
      "media": [
        {
          "type": "reference_video",
          "url": "https://example.com/source.mp4"
        }
      ]
    },
    "parameters": {
      "reference_task_type": "extend",
      "resolution": "720P",
      "ratio": "adaptive",
      "duration": 5
    }
  }'
```

### 素材与参数

以下为百炼的输入约束。首帧、尾帧各最多 1 张，可单独或组合使用。首尾帧素材与 `reference_*` 参考素材互斥。

| 素材 | 数量与时长 |
| --- | --- |
| `reference_image` | 最多 50 张 |
| `reference_video` | 最多 10 段，每段 2～45 秒，同类总时长不超过 45 秒 |
| `reference_audio` | 最多 10 段，每段 2～45 秒，同类总时长不超过 45 秒 |

使用 HTTP/HTTPS 素材链接时，请提供可直接访问的公网 URL。百炼还接受图片和音频的 Base64 data URI，以及经业务空间上传获得的 OSS 临时 URL。
素材编码、尺寸、文件大小和地址有效性以所选端点的上游校验为准。

| 参数 | 可选值与默认值 |
| --- | --- |
| `reference_task_type` | `auto`（默认）、`reference`、`edit`、`extend`。文生和图生使用 `auto` |
| `resolution` | `480P`、`720P`、`1080P`（默认） |
| `ratio` | `adaptive`（默认）、`21:9`、`16:9`、`4:3`、`1:1`、`3:4`、`9:16`。编辑和延长使用 `adaptive` |
| `duration` | 2～45 秒的整数，`-1`（默认）为智能时长。编辑使用 `-1`，实际输出时长可含小数 |
| `audio` | 默认 `true`。设为 `false` 时输出无音轨 |
| `return_last_frame` | 默认 `false`。设为 `true` 时，成功响应可包含百炼返回的 JPEG 尾帧 `output.last_frame_url` |
| `output_format` | `mp4`（默认）或 `mov` |
| `watermark` | 默认 `false` |

### 任务状态与结果

建议每隔约 15 秒查询一次。提交超时或结果不明时，先核对原请求记录。重复提交可能产生新任务和费用。

| `output.task_status` | 含义 |
| --- | --- |
| `PENDING` / `RUNNING` | 排队中或执行中，继续查询同一个任务 |
| `SUCCEEDED` | 已完成，尽快下载 `output.video_url` 并转存 |
| `FAILED` | 执行失败，查看 `output.code`、`output.message`，并保留 `request_id` 排查 |
| `CANCELED` | 任务已取消 |
| `UNKNOWN` | 百炼报告任务不存在或状态未知，查询过期也可能返回此状态 |

### 用量与计费

输入视频秒数和输出视频秒数分别计费，两项均按输出分辨率档位选价。没有输入视频时只计输出。
TokenDance 在提交时预扣。成功后按 `usage.input_video_duration` 和 `usage.output_video_duration` 分别结算，使用提交时的分辨率。
`usage.duration` 是百炼返回的输入与输出总时长。任务失败时释放预扣。

[百炼 HappyWan API 参考](https://help.aliyun.com/zh/model-studio/happywan-video-generation-api-reference) ·
[百炼 HappyWan 计费说明](https://help.aliyun.com/zh/model-studio/model-pricing#happywan-video-pricing)
