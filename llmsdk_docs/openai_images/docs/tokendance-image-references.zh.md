> Sources (fetched 2026-11-28, all public and read without a key): https://tokendance.space/docs/protocol-openai-image-edits.md, https://tokendance.space/docs/protocol-openai-image-generations.md, https://tokendance.space/docs/protocol-dashscope-multimodal-generation.md, and the data behind the model pages https://tokendance.space/models/qwen-image-2.1-turbo and https://tokendance.space/models/qwen-image-2.1-pro (`GET https://tokendance.space/portal/api/models/<slug>` and `GET https://tokendance.space/portal/api/models/<slug>/endpoints/stats`), with their entries in the public catalog `GET https://tokendance.space/portal/api/models/all`. Prices are CNY, the currency of the TokenDance catalog.

# TokenDance: reference images and Qwen-Image 2.1

## OpenAI 图像编辑协议（`protocol-openai-image-edits.md`）

```bash title="cURL"
curl -sS https://tokendance.space/gateway/v1/images/edits \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -F "model=MODEL_ID" \
  -F "image[]=@input.png" \
  -F 'prompt=把图片背景替换为柔和的浅蓝色'
```

请求使用 `multipart/form-data`，添加多张参考图时重复传入 `image[]`。当前接口仅支持非流式响应；
编辑结果位于 `data[0].b64_json` 或 `data[0].url`。

## OpenAI 图像生成协议（`protocol-openai-image-generations.md`）

:::group

```bash title="cURL"
curl https://tokendance.space/gateway/v1/images/generations \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "MODEL_ID",
    "prompt": "A cute cat playing with a ball of yarn",
    "n": 1,
    "size": "1024x1024"
  }'
```

```python title="Python"
from openai import OpenAI

client = OpenAI(api_key="YOUR_API_KEY", base_url="https://tokendance.space/gateway/v1")

response = client.images.generate(
    model="MODEL_ID",
    prompt="A cute cat playing with a ball of yarn",
    n=1,
    size="1024x1024",
)
print(response.data[0].url)
```

```javascript title="Node.js"
import OpenAI from 'openai';

const client = new OpenAI({
  apiKey: 'YOUR_API_KEY',
  baseURL: 'https://tokendance.space/gateway/v1',
});

const response = await client.images.generate({
  model: 'MODEL_ID',
  prompt: 'A cute cat playing with a ball of yarn',
  n: 1,
  size: '1024x1024',
});
console.log(response.data[0].url);
```

:::

## DashScope 多模态生成协议（`protocol-dashscope-multimodal-generation.md`）

使用 `dashscope:multimodal-generation` 调用 Qwen/Wan 图像生成、编辑和短音频识别。
将 `YOUR_API_KEY` 替换为词元跳动 API Key，`model` 填写所选模型的 ID。

<!-- model-detail-quickstart:start -->

### 文生图

```bash title="cURL"
curl https://tokendance.space/gateway/alibaba/api/v1/services/aigc/multimodal-generation/generation \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "MODEL_ID",
    "input": {"messages": [{
      "role": "user",
      "content": [{"text": "白色背景上的红色陶瓷杯，简洁产品照片。"}]
    }]},
    "parameters": {"size": "1024*1024", "n": 1, "watermark": false}
  }'
```

输出图片地址位于 `output.choices[].message.content[].image`，请及时下载保存。

<!-- model-detail-quickstart:end -->

### 参考图编辑

将 `REFERENCE_IMAGE_URL` 替换为可访问的参考图地址。

```bash title="cURL"
curl https://tokendance.space/gateway/alibaba/api/v1/services/aigc/multimodal-generation/generation \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "MODEL_ID",
    "input": {"messages": [{
      "role": "user",
      "content": [
        {"image": "REFERENCE_IMAGE_URL"},
        {"text": "把参考图中的红色杯子改成蓝色，保持其他内容。"}
      ]
    }]},
    "parameters": {"size": "1024*1024", "n": 1, "watermark": false}
  }'
```

### 短音频识别

将 `ASR_MODEL_ID` 替换为所选 ASR 模型的 ID，`format` 必须与音频格式一致。

```bash title="cURL"
curl https://tokendance.space/gateway/alibaba/api/v1/services/aigc/multimodal-generation/generation \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "ASR_MODEL_ID",
    "input": {"messages": [{
      "role": "user",
      "content": [{"type": "input_audio", "input_audio": {
        "data": "https://au-tokendance.tos-cn-shanghai.volces.com/example/audio.wav"
      }}]
    }]},
    "parameters": {"format": "wav"}
  }'
```

识别文本位于 `output.text`。支持流式输出的模型可加 `X-DashScope-SSE: enable` 请求头，并使用 `curl -N`。

完整参数和各模型的流式要求见 [Qwen 图像官方文档](https://www.alibabacloud.com/help/en/model-studio/qwen-image-generation-and-editing-api-reference)、
[Wan 2.7 官方文档](https://help.aliyun.com/zh/model-studio/wan-image-generation-and-editing-api-reference)、
[Wan 2.6 官方文档](https://help.aliyun.com/zh/model-studio/wan-image-generation-api-reference)和
[ASR 官方文档](https://help.aliyun.com/zh/model-studio/fun-asr-flash-recorded-speech-recognition-http-api)。

## 模型页数据（`/portal/api/models/qwen-image-2.1-turbo`）

```json
{
  "id": "01M51D2WCAPM6YBTAK1A5J70QA",
  "slug": "qwen-image-2.1-turbo",
  "name": "Qwen: Qwen-Image-2.1-Turbo",
  "context_length": 0,
  "description": "Qwen-Image-2.1-Turbo 是目前 Qwen-Image 系列中综合表现与性价比最优的开源图像生成模型，具备四大核心优势： 模型轻量，性能强劲，性价比卓越。 原生透明，生成与编辑一体化。 灵活编辑：支持多参考图、局部控制、高保真还原与全面编辑能力。 真实质感，优雅排版，精美人像。",
  "architecture": {
    "modality": "text,image→image",
    "input_modalities": [
      "text",
      "image"
    ],
    "output_modalities": [
      "image"
    ]
  },
  "author_id": "01KMANP1B8WWXMNVWQHV5ZSM7C",
  "created_at": 1792122384,
  "is_restricted": false,
  "sort_order": 4,
  "author": {
    "id": "01KMANP1B8WWXMNVWQHV5ZSM7C",
    "slug": "qwen",
    "name": "千问 Qwen",
    "icon": "https://tos.watcha.cn/tokendance/author-icons/20261028/originals/82e37492111cab61-01KMANP1B8WWXMNVWQHV5ZSM7C.png"
  },
  "provider_display_names": [
    "阿里云"
  ],
  "supported_protocols": [
    "dashscope:multimodal-generation",
    "openai:image-generations"
  ],
  "pricing": {
    "items": [
      {
        "id": "dashscope:multimodal-generation:output_images",
        "plans": [
          {
            "unit": "images",
            "rate": "0.1"
          }
        ]
      },
      {
        "id": "openai:image-generations:images",
        "plans": [
          {
            "unit": "images",
            "rate": "0.1"
          }
        ]
      }
    ]
  }
}
```

## 端点数据（`/portal/api/models/qwen-image-2.1-turbo/endpoints/stats`）

```json
{
  "model_id": "01M51D2WCAPM6YBTAK1A5J70QA",
  "endpoints": [
    {
      "id": "01M51D5JW9FCRTHAD1V2FPV6HG",
      "display_name": "阿里云",
      "slug": "alibaba",
      "supported_protocols": [
        "dashscope:multimodal-generation",
        "openai:image-generations"
      ],
      "pricing": {
        "items": [
          {
            "id": "dashscope:multimodal-generation:output_images",
            "plans": [
              {
                "unit": "images",
                "rate": "0.1"
              }
            ]
          },
          {
            "id": "openai:image-generations:images",
            "plans": [
              {
                "unit": "images",
                "rate": "0.1"
              }
            ]
          }
        ]
      },
      "stats": {
        "availability": 0,
        "latency_avg_ms": 0,
        "e2e_latency_avg_ms": 0,
        "throughput_avg": 0,
        "requests_total": 0,
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_hit_rate": 0
      }
    }
  ]
}
```

## 模型页数据（`/portal/api/models/qwen-image-2.1-pro`）

```json
{
  "id": "01M51CFEGV93W6Q1G5048K9VEC",
  "slug": "qwen-image-2.1-pro",
  "name": "Qwen: Qwen-Image-2.1-Pro",
  "context_length": 0,
  "description": "Qwen-Image-2.1-Pro 是通义千问（Qwen）系列中一个统一的文本到图像生成与图像编辑模型。其视觉生成组件仅包含 70 亿参数（32 层单流 DiT），在生成质量、推理效率和多功能性之间取得了良好平衡。本次发布包含四项关键改进： 紧凑高效：采用轻量级架构，结合混合粒度注意力机制和前缀 KV 缓存复用，在低计算开销下实现高质量图像生成。 原生透明支持，统一生成与编辑：可从文本生成普通或透明（RGBA）图像，编辑透明图层，并从照片中提取主体——全部由单一模型完成。 多功能编辑：支持最多 10 张参考图像，可通过圆形、手绘标注或独立蒙版指定局部编辑区域，并保留人物与产品的身份特征。 逼真纹理与精细美学：改进字体排印、人像光照和细节表现，生成更具视觉吸引力的结果。",
  "architecture": {
    "modality": "text,image→image",
    "input_modalities": [
      "text",
      "image"
    ],
    "output_modalities": [
      "image"
    ]
  },
  "author_id": "01KMANP1B8WWXMNVWQHV5ZSM7C",
  "created_at": 1792121747,
  "is_restricted": false,
  "sort_order": 4,
  "author": {
    "id": "01KMANP1B8WWXMNVWQHV5ZSM7C",
    "slug": "qwen",
    "name": "千问 Qwen",
    "icon": "https://tos.watcha.cn/tokendance/author-icons/20261028/originals/82e37492111cab61-01KMANP1B8WWXMNVWQHV5ZSM7C.png"
  },
  "provider_display_names": [
    "阿里云"
  ],
  "supported_protocols": [
    "dashscope:multimodal-generation",
    "openai:image-generations"
  ],
  "pricing": {
    "items": [
      {
        "id": "dashscope:multimodal-generation:output_images",
        "plans": [
          {
            "unit": "images",
            "rate": "0.25"
          }
        ]
      },
      {
        "id": "openai:image-generations:images",
        "plans": [
          {
            "unit": "images",
            "rate": "0.25"
          }
        ]
      }
    ]
  }
}
```

## 端点数据（`/portal/api/models/qwen-image-2.1-pro/endpoints/stats`）

```json
{
  "model_id": "01M51CFEGV93W6Q1G5048K9VEC",
  "endpoints": [
    {
      "id": "01M51CPFJYHNVVFQ9KAFYHKKPN",
      "display_name": "阿里云",
      "slug": "alibaba",
      "supported_protocols": [
        "dashscope:multimodal-generation",
        "openai:image-generations"
      ],
      "pricing": {
        "items": [
          {
            "id": "dashscope:multimodal-generation:output_images",
            "plans": [
              {
                "unit": "images",
                "rate": "0.25"
              }
            ]
          },
          {
            "id": "openai:image-generations:images",
            "plans": [
              {
                "unit": "images",
                "rate": "0.25"
              }
            ]
          }
        ]
      },
      "stats": {
        "availability": 0,
        "latency_avg_ms": 0,
        "e2e_latency_avg_ms": 0,
        "throughput_avg": 0,
        "requests_total": 0,
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_hit_rate": 0
      }
    }
  ]
}
```

## 目录中的图像生成模型（`/portal/api/models/all`，`openai:image-generations` 协议）

| slug | supported_protocols | `openai:image-generations:images` |
| - | - | - |
| `seedream-5.0-flash` | `ark:image-generations`, `openai:image-generations` | ¥0.12 / images |
| `qwen-image-2.1-turbo` | `dashscope:multimodal-generation`, `openai:image-generations` | ¥0.1 / images |
| `qwen-image-2.1-pro` | `dashscope:multimodal-generation`, `openai:image-generations` | ¥0.25 / images |
| `seedream-5.0-lite` | `ark:image-generations`, `openai:image-generations` | ¥0.22 / images |
