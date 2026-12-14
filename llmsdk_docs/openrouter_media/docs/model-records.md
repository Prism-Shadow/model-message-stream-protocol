> Sources: the public model APIs and model pages of openrouter.ai, read 2026-11-04, 2026-11-19, 2026-11-28 (the `/api/v1/images/models/.../endpoints` records) and 2026-12-09 (`google/gemini-nano-banana-3`) without a key.

# OpenRouter model records

| Model | Request path | Price (model page) | Streaming |
| - | - | - | - |
| `google/gemini-nano-banana-3` | `/api/v1/images` | $1.50 per M input tokens, $7.50 per M text/thinking output tokens, $30.00 per M image output tokens ($0.0336 / 1K image) | `supports_streaming: false` |
| `google/gemini-nano-banana-2.1` | `/api/v1/images` | $1.50 per M input tokens, $7.50 per M text/thinking output tokens, $30.00 per M image output tokens ($0.033 / 1K image) | `supports_streaming: false` |
| `openai/gpt-image-2.6-sunburst` | `/api/v1/images` | $5.00 per M text input tokens, $8.00 per M image input tokens, $30.00 per M image output tokens | `supports_streaming: true` |
| `openai/gpt-image-2.6-flare` | `/api/v1/images` | $5.00 per M text input tokens, $8.00 per M image input tokens, $30.00 per M image output tokens | `supports_streaming: true` |
| `openai/gpt-image-2.5-sunburst` | `/api/v1/images` | $5.00 per M text input tokens, $8.00 per M image input tokens, $30.00 per M image output tokens | `supports_streaming: true` |
| `openai/gpt-image-2.5-flare` | `/api/v1/images` | $5.00 per M text input tokens, $8.00 per M image input tokens, $30.00 per M image output tokens | `supports_streaming: true` |
| `bytedance-seed/seedream-5-0-flash` | `/api/v1/images` | $0.018 per output image, input images free | `supports_streaming: false` |
| `google/gemini-3.8-flash-tts` | `/api/v1/audio/speech` | $0.50 per M text input tokens, $9.00 per M audio output tokens | raw audio bytes |
| `google/gemini-3.8-flash-lite-tts` | `/api/v1/audio/speech` | $0.50 per M text input tokens, $6.00 per M audio output tokens | raw audio bytes |
| `fish-audio/drama-3` | `/api/v1/audio/speech` | $2.00 per M UTF-8 bytes of input (80% off $10.00, launch promotion) | raw audio bytes |
| `openai/gpt-transcribe` | `/api/v1/audio/transcriptions` | $0.000075 per second ($0.0045 per minute) of input audio | JSON only |
| `fish-audio/transcribe-1` | `/api/v1/audio/transcriptions` | $0.0001 per second of input audio | JSON only |

`fish-audio/drama-3` and `fish-audio/transcribe-1` list `supported_voices: null` and no `supported_parameters`; the voice is a Fish Audio voice model id (see `fish-audio-drama-3.md`). `google/gemini-3.8-flash-tts` and `google/gemini-3.8-flash-lite-tts` require an explicit Gemini voice name (`"Kore"`, `"Puck"`, etc.) on `/api/v1/audio/speech`; omitting `voice` returns `400 {"error":{"message":"An explicit voice is required for this TTS provider.","code":400}}` (verified live 2026-11-19).

## `GET /api/v1/images/models/google/gemini-nano-banana-2.1/endpoints`

```json
{
  "id": "google/gemini-nano-banana-2.1",
  "endpoints": [
    {
      "provider_name": "Google Vertex",
      "provider_slug": "google-vertex/global",
      "provider_tag": "google-vertex/global",
      "supported_parameters": {
        "resolution": {
          "type": "enum",
          "values": [
            "1K",
            "2K",
            "4K"
          ]
        },
        "aspect_ratio": {
          "type": "enum",
          "values": [
            "1:1",
            "1:4",
            "1:8",
            "2:3",
            "3:2",
            "3:4",
            "4:1",
            "4:3",
            "4:5",
            "5:4",
            "8:1",
            "9:16",
            "16:9",
            "21:9"
          ]
        },
        "n": {
          "type": "range",
          "min": 1,
          "max": 1
        },
        "input_references": {
          "type": "range",
          "min": 0,
          "max": 14
        }
      },
      "allowed_passthrough_parameters": [],
      "supports_streaming": false,
      "pricing": [
        {
          "billable": "output_image",
          "unit": "token",
          "cost_usd": 0.00003
        }
      ]
    },
    {
      "provider_name": "Google AI Studio",
      "provider_slug": "google-ai-studio",
      "provider_tag": "google-ai-studio",
      "supported_parameters": {
        "resolution": {
          "type": "enum",
          "values": [
            "1K",
            "2K",
            "4K"
          ]
        },
        "aspect_ratio": {
          "type": "enum",
          "values": [
            "1:1",
            "1:4",
            "1:8",
            "2:3",
            "3:2",
            "3:4",
            "4:1",
            "4:3",
            "4:5",
            "5:4",
            "8:1",
            "9:16",
            "16:9",
            "21:9"
          ]
        },
        "n": {
          "type": "range",
          "min": 1,
          "max": 1
        },
        "input_references": {
          "type": "range",
          "min": 0,
          "max": 14
        }
      },
      "allowed_passthrough_parameters": [
        "cachedContent"
      ],
      "supports_streaming": false,
      "pricing": [
        {
          "billable": "output_image",
          "unit": "token",
          "cost_usd": 0.00003
        }
      ]
    }
  ]
}
```

## `GET /api/v1/images/models/<id>/endpoints`: the other image models (2026-11-28)

| Model | Provider | `input_references` | `pricing` |
| - | - | - | - |
| `openai/gpt-image-2.6-sunburst` | OpenAI | 0 to 16 | `input_image` $0.000008 per token; `input_text` $0.000005 per token; `output_image` $0.00003 per token |
| `openai/gpt-image-2.6-flare` | OpenAI | 0 to 16 | `input_image` $0.000008 per token; `input_text` $0.000005 per token; `output_image` $0.00003 per token |
| `openai/gpt-image-2.5-sunburst` | OpenAI | 0 to 16 | `input_image` $0.000008 per token; `input_text` $0.000005 per token; `output_image` $0.00003 per token |
| `openai/gpt-image-2.5-flare` | OpenAI | 0 to 16 | `input_image` $0.000008 per token; `input_text` $0.000005 per token; `output_image` $0.00003 per token |
| `bytedance-seed/seedream-5-5` | Seed | 0 to 10 | `output_image` $0.02 per image; `output_image` $0.035 per image; `input_image` $0.008 per image |

## `GET /api/v1/models/google/gemini-nano-banana-2.1/endpoints`

```json
{
  "data": {
    "id": "google/gemini-nano-banana-2.1",
    "name": "Google: Nano Banana 2.1",
    "created": 1791300825,
    "description": "Nano Banana 2.1 (Gemini Nano Banana 2.1) is Google's image generation and editing model on the Flash tier, succeeding Nano Banana 2 and Nano Banana Pro. It improves product recontextualization,...",
    "architecture": {
      "tokenizer": "Gemini",
      "instruct_type": null,
      "modality": "text+image->text+image",
      "input_modalities": [
        "image",
        "text"
      ],
      "output_modalities": [
        "image",
        "text"
      ]
    },
    "endpoints": [
      {
        "name": "Google | google/gemini-nano-banana-2.1-20261006",
        "model_id": "google/gemini-nano-banana-2.1",
        "model_name": "Google: Nano Banana 2.1",
        "context_length": 65536,
        "pricing": {
          "prompt": "0.0000015",
          "completion": "0.0000075",
          "image_output": "0.00003",
          "web_search": "0.014",
          "discount": 0
        },
        "provider_name": "Google",
        "tag": "google-vertex/global",
        "service_tier": null,
        "quantization": "unknown",
        "max_completion_tokens": 58982,
        "max_prompt_tokens": null,
        "supported_parameters": [
          "reasoning",
          "include_reasoning",
          "max_tokens",
          "temperature",
          "top_p",
          "seed",
          "response_format",
          "structured_outputs",
          "tools",
          "tool_choice",
          "reasoning_effort"
        ],
        "supports_tool_choice": {
          "none": true,
          "auto": true,
          "required": true,
          "function": true
        },
        "status": 0,
        "uptime_last_30m": 100,
        "uptime_last_5m": null,
        "uptime_last_1d": 100,
        "supports_implicit_caching": false,
        "native_tools": {
          "openrouter:web_search": {
            "type": "google_search"
          }
        },
        "supports_voice_cloning": false,
        "supports_multiple_audio_references": false,
        "supports_image_reference": false,
        "supports_diarization": false,
        "latency_last_30m": null,
        "throughput_last_30m": null
      },
      {
        "name": "Google AI Studio | google/gemini-nano-banana-2.1-20261006",
        "model_id": "google/gemini-nano-banana-2.1",
        "model_name": "Google: Nano Banana 2.1",
        "context_length": 65536,
        "pricing": {
          "prompt": "0.0000015",
          "completion": "0.0000075",
          "image_output": "0.00003",
          "web_search": "0.014",
          "discount": 0
        },
        "provider_name": "Google AI Studio",
        "tag": "google-ai-studio",
        "service_tier": null,
        "quantization": "unknown",
        "max_completion_tokens": 58982,
        "max_prompt_tokens": null,
        "supported_parameters": [
          "reasoning",
          "include_reasoning",
          "max_tokens",
          "temperature",
          "top_p",
          "seed",
          "response_format",
          "structured_outputs",
          "tools",
          "tool_choice",
          "reasoning_effort"
        ],
        "supports_tool_choice": {
          "none": false,
          "auto": true,
          "required": false,
          "function": false
        },
        "status": 0,
        "uptime_last_30m": 100,
        "uptime_last_5m": 100,
        "uptime_last_1d": 100,
        "supports_implicit_caching": false,
        "native_tools": {
          "openrouter:web_search": {
            "type": "google_search"
          }
        },
        "supports_voice_cloning": false,
        "supports_multiple_audio_references": false,
        "supports_image_reference": false,
        "supports_diarization": false,
        "latency_last_30m": null,
        "throughput_last_30m": null
      }
    ]
  }
}
```

## `GET /api/v1/images/models/google/gemini-nano-banana-3/endpoints`

```json
{
  "id": "google/gemini-nano-banana-3",
  "endpoints": [
    {
      "provider_name": "Google Vertex",
      "provider_slug": "google-vertex/global",
      "provider_tag": "google-vertex/global",
      "supported_parameters": {
        "resolution": {
          "type": "enum",
          "values": [
            "1K",
            "2K",
            "4K"
          ]
        },
        "aspect_ratio": {
          "type": "enum",
          "values": [
            "1:1",
            "1:4",
            "1:8",
            "2:3",
            "3:2",
            "3:4",
            "4:1",
            "4:3",
            "4:5",
            "5:4",
            "8:1",
            "9:16",
            "16:9",
            "21:9"
          ]
        },
        "n": {
          "type": "range",
          "min": 1,
          "max": 1
        },
        "input_references": {
          "type": "range",
          "min": 0,
          "max": 14
        }
      },
      "input_image_role": "edit",
      "allowed_passthrough_parameters": [],
      "supports_streaming": false,
      "pricing": [
        {
          "billable": "output_image",
          "unit": "token",
          "cost_usd": 3e-05
        }
      ],
      "input_modalities": [
        {
          "type": "image",
          "supported_inputs": {
            "references": {
              "type": "integer",
              "min": 0,
              "max": 14
            }
          }
        },
        {
          "type": "text"
        }
      ],
      "output_modalities": [
        {
          "type": "image",
          "supported_parameters": {
            "resolution": {
              "type": "enum",
              "values": [
                "1K",
                "2K",
                "4K"
              ]
            },
            "aspect_ratio": {
              "type": "enum",
              "values": [
                "1:1",
                "1:4",
                "1:8",
                "2:3",
                "3:2",
                "3:4",
                "4:1",
                "4:3",
                "4:5",
                "5:4",
                "8:1",
                "9:16",
                "16:9",
                "21:9"
              ]
            },
            "n": {
              "type": "integer",
              "min": 1,
              "max": 1
            }
          },
          "streaming": false
        }
      ]
    },
    {
      "provider_name": "Google AI Studio",
      "provider_slug": "google-ai-studio",
      "provider_tag": "google-ai-studio",
      "supported_parameters": {
        "resolution": {
          "type": "enum",
          "values": [
            "1K",
            "2K",
            "4K"
          ]
        },
        "aspect_ratio": {
          "type": "enum",
          "values": [
            "1:1",
            "1:4",
            "1:8",
            "2:3",
            "3:2",
            "3:4",
            "4:1",
            "4:3",
            "4:5",
            "5:4",
            "8:1",
            "9:16",
            "16:9",
            "21:9"
          ]
        },
        "n": {
          "type": "range",
          "min": 1,
          "max": 1
        },
        "input_references": {
          "type": "range",
          "min": 0,
          "max": 14
        }
      },
      "input_image_role": "edit",
      "allowed_passthrough_parameters": [
        "cachedContent"
      ],
      "supports_streaming": false,
      "pricing": [
        {
          "billable": "output_image",
          "unit": "token",
          "cost_usd": 3e-05
        }
      ],
      "input_modalities": [
        {
          "type": "image",
          "supported_inputs": {
            "references": {
              "type": "integer",
              "min": 0,
              "max": 14
            }
          }
        },
        {
          "type": "text"
        }
      ],
      "output_modalities": [
        {
          "type": "image",
          "supported_parameters": {
            "resolution": {
              "type": "enum",
              "values": [
                "1K",
                "2K",
                "4K"
              ]
            },
            "aspect_ratio": {
              "type": "enum",
              "values": [
                "1:1",
                "1:4",
                "1:8",
                "2:3",
                "3:2",
                "3:4",
                "4:1",
                "4:3",
                "4:5",
                "5:4",
                "8:1",
                "9:16",
                "16:9",
                "21:9"
              ]
            },
            "n": {
              "type": "integer",
              "min": 1,
              "max": 1
            }
          },
          "streaming": false
        }
      ]
    }
  ]
}
```

## `GET /api/v1/models/google/gemini-nano-banana-3/endpoints`

```json
{
  "data": {
    "id": "google/gemini-nano-banana-3",
    "name": "Google: Nano Banana 3",
    "created": 1796749366,
    "description": "Nano Banana 3 (Gemini Nano Banana 3) is Google's image generation and editing model, succeeding Nano Banana 2.1. It accepts text and image inputs and returns images with optional text....",
    "architecture": {
      "tokenizer": "Gemini",
      "instruct_type": null,
      "modality": "text+image->text+image",
      "input_modalities": [
        "image",
        "text"
      ],
      "output_modalities": [
        "image",
        "text"
      ]
    },
    "endpoints": [
      {
        "name": "Google | google/gemini-nano-banana-3-20261208",
        "model_id": "google/gemini-nano-banana-3",
        "model_name": "Google: Nano Banana 3",
        "context_length": 131072,
        "pricing": {
          "prompt": "0.0000015",
          "completion": "0.0000075",
          "image_output": "0.00003",
          "web_search": "0.014",
          "discount": 0
        },
        "provider_name": "Google",
        "tag": "google-vertex/global",
        "service_tier": null,
        "quantization": "unknown",
        "max_completion_tokens": 65536,
        "max_prompt_tokens": null,
        "supported_parameters": [
          "reasoning",
          "include_reasoning",
          "max_tokens",
          "top_p",
          "seed",
          "response_format",
          "structured_outputs",
          "tools",
          "tool_choice",
          "reasoning_effort"
        ],
        "supports_tool_choice": {
          "none": true,
          "auto": true,
          "required": true,
          "function": true
        },
        "status": 0,
        "uptime_last_30m": 100,
        "uptime_last_5m": 100,
        "uptime_last_1d": 100,
        "supports_implicit_caching": false,
        "native_tools": {
          "openrouter:web_search": {
            "type": "google_search"
          }
        },
        "supports_voice_cloning": false,
        "supports_multiple_audio_references": false,
        "supports_image_reference": false,
        "supports_diarization": false,
        "latency_last_30m": null,
        "throughput_last_30m": null
      },
      {
        "name": "Google AI Studio | google/gemini-nano-banana-3-20261208",
        "model_id": "google/gemini-nano-banana-3",
        "model_name": "Google: Nano Banana 3",
        "context_length": 131072,
        "pricing": {
          "prompt": "0.0000015",
          "completion": "0.0000075",
          "image_output": "0.00003",
          "web_search": "0.014",
          "discount": 0
        },
        "provider_name": "Google AI Studio",
        "tag": "google-ai-studio",
        "service_tier": null,
        "quantization": "unknown",
        "max_completion_tokens": 65536,
        "max_prompt_tokens": null,
        "supported_parameters": [
          "reasoning",
          "include_reasoning",
          "max_tokens",
          "temperature",
          "top_p",
          "seed",
          "response_format",
          "structured_outputs",
          "tools",
          "tool_choice",
          "reasoning_effort"
        ],
        "supports_tool_choice": {
          "none": false,
          "auto": true,
          "required": false,
          "function": false
        },
        "status": 0,
        "uptime_last_30m": 100,
        "uptime_last_5m": 100,
        "uptime_last_1d": 100,
        "supports_implicit_caching": false,
        "native_tools": {
          "openrouter:web_search": {
            "type": "google_search"
          }
        },
        "supports_voice_cloning": false,
        "supports_multiple_audio_references": false,
        "supports_image_reference": false,
        "supports_diarization": false,
        "latency_last_30m": null,
        "throughput_last_30m": null
      }
    ]
  }
}
```

## `GET /api/v1/images/models/bytedance-seed/seedream-5-0-flash/endpoints`

```json
{
  "id": "bytedance-seed/seedream-5-0-flash",
  "endpoints": [
    {
      "provider_name": "Seed",
      "provider_slug": "seed",
      "provider_tag": "seed",
      "supported_parameters": {
        "resolution": {
          "type": "enum",
          "values": [
            "1K",
            "1.5K",
            "2K"
          ]
        },
        "aspect_ratio": {
          "type": "enum",
          "values": [
            "1:1",
            "1:2",
            "2:1",
            "2:3",
            "3:2",
            "3:4",
            "4:3",
            "4:5",
            "5:4",
            "9:16",
            "16:9",
            "9:19.5",
            "19.5:9",
            "9:20",
            "20:9",
            "9:21",
            "21:9",
            "auto"
          ]
        },
        "output_format": {
          "type": "enum",
          "values": [
            "png",
            "jpeg"
          ]
        },
        "background": {
          "type": "enum",
          "values": [
            "auto",
            "transparent",
            "opaque"
          ]
        },
        "n": {
          "type": "range",
          "min": 1,
          "max": 1
        },
        "input_references": {
          "type": "range",
          "min": 0,
          "max": 14
        },
        "seed": {
          "type": "boolean"
        }
      },
      "allowed_passthrough_parameters": [],
      "supports_streaming": false,
      "pricing": [
        {
          "billable": "output_image",
          "unit": "image",
          "cost_usd": 0.018
        },
        {
          "billable": "input_image",
          "unit": "image",
          "cost_usd": 0
        }
      ]
    }
  ]
}
```

## `GET /api/v1/models/bytedance-seed/seedream-5-0-flash/endpoints`

```json
{
  "data": {
    "id": "bytedance-seed/seedream-5-0-flash",
    "name": "ByteDance Seed: Seedream 5.0 Flash",
    "created": 1790889880,
    "description": "Seedream 5.0 Flash is an image generation and editing model from ByteDance Seed. It is the fast, cost-efficient tier of the Seedream 5.0 family, suited for high-volume production and interactive...",
    "architecture": {
      "tokenizer": "Media",
      "instruct_type": null,
      "modality": "text+image->image",
      "input_modalities": [
        "text",
        "image"
      ],
      "output_modalities": [
        "image"
      ]
    },
    "endpoints": [
      {
        "name": "Seed | bytedance-seed/seedream-5-0-flash-20261001",
        "model_id": "bytedance-seed/seedream-5-0-flash",
        "model_name": "ByteDance Seed: Seedream 5.0 Flash",
        "context_length": 0,
        "pricing": {
          "prompt": "0",
          "completion": "0",
          "image": "0",
          "image_token": "0.00000431137724550898",
          "image_output": "0.00000431137724550898",
          "discount": 0
        },
        "provider_name": "Seed",
        "tag": "seed",
        "service_tier": null,
        "quantization": "unknown",
        "max_completion_tokens": 0,
        "max_prompt_tokens": null,
        "supported_parameters": [
          "frequency_penalty",
          "max_tokens",
          "temperature",
          "top_p"
        ],
        "supports_tool_choice": {
          "none": true,
          "auto": true,
          "required": true,
          "function": true
        },
        "status": 0,
        "uptime_last_30m": 100,
        "uptime_last_5m": 100,
        "uptime_last_1d": 100,
        "supports_implicit_caching": false,
        "native_tools": {},
        "supports_voice_cloning": false,
        "supports_multiple_audio_references": false,
        "supports_image_reference": false,
        "supports_diarization": false,
        "latency_last_30m": null,
        "throughput_last_30m": null
      }
    ]
  }
}
```

## `GET /api/v1/models?output_modalities=speech` (the `fish-audio/drama-3` entry)

```json
{
  "id": "fish-audio/drama-3",
  "canonical_slug": "fish-audio/drama-3-20261013",
  "hugging_face_id": null,
  "name": "Fish Audio: Drama 3",
  "created": 1791910176,
  "description": "Drama 3 is a text-to-speech model from Fish Audio built for directed voice performances. You write the direction in plain language in square brackets before a line, such as `[nervous,...",
  "context_length": 0,
  "architecture": {
    "modality": "text->speech",
    "input_modalities": [
      "text"
    ],
    "output_modalities": [
      "speech"
    ],
    "tokenizer": "Other",
    "instruct_type": null
  },
  "pricing": {
    "prompt": "0.000002",
    "completion": "0"
  },
  "top_provider": {
    "context_length": 0,
    "max_completion_tokens": 0,
    "is_moderated": false
  },
  "per_request_limits": null,
  "supported_parameters": [],
  "default_parameters": {},
  "supported_voices": null,
  "knowledge_cutoff": null,
  "expiration_date": null,
  "links": {
    "details": "/api/v1/models/fish-audio/drama-3-20261013/endpoints"
  },
  "endpoints": [
    "/api/v1/audio/speech"
  ],
  "benchmarks": {
    "design_arena": [
      {
        "arena": "models",
        "category": "audiorealism",
        "elo": 958,
        "win_rate": 34.2,
        "rank": 4
      }
    ]
  }
}
```

## `GET /api/v1/models/fish-audio/drama-3/endpoints`

```json
{
  "data": {
    "id": "fish-audio/drama-3",
    "name": "Fish Audio: Drama 3",
    "created": 1791910176,
    "description": "Drama 3 is a text-to-speech model from Fish Audio built for directed voice performances. You write the direction in plain language in square brackets before a line, such as `[nervous,...",
    "architecture": {
      "tokenizer": "Other",
      "instruct_type": null,
      "modality": "text->speech",
      "input_modalities": [
        "text"
      ],
      "output_modalities": [
        "speech"
      ]
    },
    "endpoints": [
      {
        "name": "Fish Audio | fish-audio/drama-3-20261013",
        "model_id": "fish-audio/drama-3",
        "model_name": "Fish Audio: Drama 3",
        "context_length": 0,
        "pricing": {
          "prompt": "0.000002",
          "completion": "0",
          "discount": 0.8
        },
        "provider_name": "Fish Audio",
        "tag": "fish-audio",
        "service_tier": null,
        "quantization": "unknown",
        "max_completion_tokens": 0,
        "max_prompt_tokens": null,
        "supported_parameters": [],
        "supports_tool_choice": {
          "none": true,
          "auto": true,
          "required": true,
          "function": true
        },
        "status": 0,
        "uptime_last_30m": 100,
        "uptime_last_5m": 100,
        "uptime_last_1d": 99.79050279329608,
        "supports_implicit_caching": false,
        "native_tools": {},
        "supports_voice_cloning": true,
        "supports_multiple_audio_references": false,
        "supports_image_reference": false,
        "supports_diarization": false,
        "latency_last_30m": null,
        "throughput_last_30m": null
      }
    ]
  }
}
```

## `GET /api/v1/models?output_modalities=transcription` (the `fish-audio/transcribe-1` entry)

```json
{
  "id": "fish-audio/transcribe-1",
  "canonical_slug": "fish-audio/transcribe-1-20260729",
  "hugging_face_id": null,
  "name": "Fish Audio: Transcribe 1",
  "created": 1785353735,
  "description": "Transcribe 1 is a speech-to-text model from Fish Audio. It is suited for audio transcription with automatic language detection and can return timestamped word-level segments when alignment details are requested.",
  "context_length": 0,
  "architecture": {
    "modality": "audio->transcription",
    "input_modalities": [
      "audio"
    ],
    "output_modalities": [
      "transcription"
    ],
    "tokenizer": "Other",
    "instruct_type": null
  },
  "pricing": {
    "prompt": "0.0001",
    "completion": "0"
  },
  "top_provider": {
    "context_length": 0,
    "max_completion_tokens": 0,
    "is_moderated": false
  },
  "per_request_limits": null,
  "supported_parameters": [],
  "default_parameters": {},
  "supported_voices": null,
  "knowledge_cutoff": null,
  "expiration_date": null,
  "links": {
    "details": "/api/v1/models/fish-audio/transcribe-1-20260729/endpoints"
  },
  "endpoints": [
    "/api/v1/audio/transcriptions"
  ]
}
```

## `GET /api/v1/models/fish-audio/transcribe-1/endpoints`

```json
{
  "data": {
    "id": "fish-audio/transcribe-1",
    "name": "Fish Audio: Transcribe 1",
    "created": 1785353735,
    "description": "Transcribe 1 is a speech-to-text model from Fish Audio. It is suited for audio transcription with automatic language detection and can return timestamped word-level segments when alignment details are requested.",
    "architecture": {
      "tokenizer": "Other",
      "instruct_type": null,
      "modality": "audio->transcription",
      "input_modalities": [
        "audio"
      ],
      "output_modalities": [
        "transcription"
      ]
    },
    "endpoints": [
      {
        "name": "Fish Audio | fish-audio/transcribe-1-20260729",
        "model_id": "fish-audio/transcribe-1",
        "model_name": "Fish Audio: Transcribe 1",
        "context_length": 0,
        "pricing": {
          "prompt": "0.0001",
          "completion": "0",
          "discount": 0
        },
        "provider_name": "Fish Audio",
        "tag": "fish-audio",
        "service_tier": null,
        "quantization": "unknown",
        "max_completion_tokens": 0,
        "max_prompt_tokens": null,
        "supported_parameters": [],
        "supports_tool_choice": {
          "none": true,
          "auto": true,
          "required": true,
          "function": true
        },
        "status": 0,
        "uptime_last_30m": null,
        "uptime_last_5m": null,
        "uptime_last_1d": 100,
        "supports_implicit_caching": false,
        "native_tools": {},
        "supports_voice_cloning": false,
        "supports_multiple_audio_references": false,
        "supports_image_reference": false,
        "supports_diarization": false,
        "latency_last_30m": null,
        "throughput_last_30m": null
      }
    ]
  }
}
```
