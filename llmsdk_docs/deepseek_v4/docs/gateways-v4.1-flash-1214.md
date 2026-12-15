# DeepSeek-V4.1-Flash-1214 on gateways

Records retrieved 2026-12-14 for the gateway rows of `deepseek-v4.1-flash-1214` and TokenDance's alias `deepseek-flash-latest`. Prices are per token on OpenRouter (USD) and per million tokens on TokenDance (CNY).

## OpenRouter

Source: https://openrouter.ai/api/v1/models/deepseek/deepseek-v4.1-flash-1214/endpoints (retrieved 2026-12-14). DeepSeek is the only endpoint; its `overrides` double every rate in the weekday UTC windows 01:00-04:00 and 06:00-10:00.

```json
{
  "id": "deepseek/deepseek-v4.1-flash-1214",
  "name": "DeepSeek: DeepSeek V4.1 Flash 1214",
  "created": 1797250980,
  "description": "DeepSeek V4.1 Flash 1214 is DeepSeek’s December 14 update for coding agents and computer use. It can call tools in parallel, so an agent can gather results from independent tasks...",
  "architecture": {
    "tokenizer": "DeepSeek",
    "instruct_type": null,
    "modality": "text+image->text",
    "input_modalities": [
      "text",
      "image"
    ],
    "output_modalities": [
      "text"
    ]
  },
  "endpoints": [
    {
      "name": "DeepSeek | deepseek/deepseek-v4.1-flash-20261214",
      "model_id": "deepseek/deepseek-v4.1-flash-1214",
      "model_name": "DeepSeek: DeepSeek V4.1 Flash 1214",
      "context_length": 1048576,
      "pricing": {
        "prompt": "0.00000015",
        "completion": "0.0000006",
        "input_cache_read": "0.000000003",
        "discount": 0,
        "overrides": [
          {
            "utc_days": [
              "saturday",
              "sunday"
            ],
            "prompt": "0.00000015",
            "completion": "0.0000006",
            "input_cache_read": "0.000000003"
          },
          {
            "utc_start": 0,
            "utc_end": 100,
            "utc_days": [
              "monday",
              "tuesday",
              "wednesday",
              "thursday",
              "friday"
            ],
            "prompt": "0.00000015",
            "completion": "0.0000006",
            "input_cache_read": "0.000000003"
          },
          {
            "utc_start": 100,
            "utc_end": 400,
            "utc_days": [
              "monday",
              "tuesday",
              "wednesday",
              "thursday",
              "friday"
            ],
            "prompt": "0.0000003",
            "completion": "0.0000012",
            "input_cache_read": "0.000000006"
          },
          {
            "utc_start": 400,
            "utc_end": 600,
            "utc_days": [
              "monday",
              "tuesday",
              "wednesday",
              "thursday",
              "friday"
            ],
            "prompt": "0.00000015",
            "completion": "0.0000006",
            "input_cache_read": "0.000000003"
          },
          {
            "utc_start": 600,
            "utc_end": 1000,
            "utc_days": [
              "monday",
              "tuesday",
              "wednesday",
              "thursday",
              "friday"
            ],
            "prompt": "0.0000003",
            "completion": "0.0000012",
            "input_cache_read": "0.000000006"
          },
          {
            "utc_start": 1000,
            "utc_end": 0,
            "utc_days": [
              "monday",
              "tuesday",
              "wednesday",
              "thursday",
              "friday"
            ],
            "prompt": "0.00000015",
            "completion": "0.0000006",
            "input_cache_read": "0.000000003"
          }
        ]
      },
      "provider_name": "DeepSeek",
      "tag": "deepseek",
      "service_tier": null,
      "quantization": "unknown",
      "max_completion_tokens": 393216,
      "max_prompt_tokens": null,
      "supported_parameters": [
        "reasoning",
        "include_reasoning",
        "max_tokens",
        "temperature",
        "top_p",
        "stop",
        "frequency_penalty",
        "presence_penalty",
        "logprobs",
        "top_logprobs",
        "tools",
        "tool_choice",
        "response_format",
        "strict_tool_schemas",
        "structured_outputs",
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
      "supports_implicit_caching": true,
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
```

## TokenDance

Source: https://tokendance.space/portal/api/models/all, the `deepseek-v4.1-flash-1214` record (retrieved 2026-12-14; `stats` and the author icon left out). `pricing.items` is the rate billed outside the weekday windows of `time_pricing.options` (09:00-12:00 and 14:00-18:00, Beijing), which bill the doubled rates listed there.

```json
{
  "id": "01M9T6MHHK88PAZBDYRDCBV04C",
  "slug": "deepseek-v4.1-flash-1214",
  "name": "DeepSeek: DeepSeek V4.1 Flash 1214",
  "context_length": 1000000,
  "description": "DeepSeek-V4.1-Flash-1214 是 DeepSeek V4.1 Flash 的最新版本，模型通过并行调用工具大幅缩短任务耗时，并重点强化了自动电脑操作能力，可在后台操作电脑完成长时间的复杂任务，支持 Claude Code、Codex 等主流框架。它从零搭建完整项目的能力也进一步提升。",
  "architecture": {
    "modality": "text,image→text",
    "input_modalities": [
      "text",
      "image"
    ],
    "output_modalities": [
      "text"
    ]
  },
  "author_id": "01KMDPW3BJZA1CDS3E1TRF9N9J",
  "created_at": 1797249451,
  "is_restricted": false,
  "sort_order": 10,
  "author": {
    "id": "01KMDPW3BJZA1CDS3E1TRF9N9J",
    "slug": "deepseek",
    "name": "DeepSeek"
  },
  "provider_display_names": [
    "DeepSeek"
  ],
  "supported_protocols": [
    "anthropic:messages",
    "openai:chat-completions",
    "openai:responses"
  ],
  "pricing": {
    "items": [
      {
        "id": "openai:chat-completions:input_tokens",
        "plans": [
          {
            "unit": "millionTokens",
            "rate": "1"
          }
        ]
      },
      {
        "id": "openai:chat-completions:completion_tokens",
        "plans": [
          {
            "unit": "millionTokens",
            "rate": "4"
          }
        ]
      },
      {
        "id": "openai:chat-completions:cached_tokens",
        "plans": [
          {
            "unit": "millionTokens",
            "rate": "0.02"
          }
        ]
      },
      {
        "id": "anthropic:messages:input_tokens",
        "plans": [
          {
            "unit": "millionTokens",
            "rate": "1"
          }
        ]
      },
      {
        "id": "anthropic:messages:output_tokens",
        "plans": [
          {
            "unit": "millionTokens",
            "rate": "4"
          }
        ]
      },
      {
        "id": "anthropic:messages:cache_creation_input_tokens",
        "plans": [
          {
            "unit": "millionTokens",
            "rate": "0"
          }
        ]
      },
      {
        "id": "anthropic:messages:cache_read_input_tokens",
        "plans": [
          {
            "unit": "millionTokens",
            "rate": "0.02"
          }
        ]
      },
      {
        "id": "openai:responses:uncached_input_tokens",
        "plans": [
          {
            "unit": "millionTokens",
            "rate": "1"
          }
        ]
      },
      {
        "id": "openai:responses:output_tokens",
        "plans": [
          {
            "unit": "millionTokens",
            "rate": "4"
          }
        ]
      },
      {
        "id": "openai:responses:cached_tokens",
        "plans": [
          {
            "unit": "millionTokens",
            "rate": "0.02"
          }
        ]
      }
    ],
    "time_pricing": {
      "base_items": [
        {
          "id": "openai:chat-completions:input_tokens",
          "plans": [
            {
              "unit": "millionTokens",
              "rate": "1"
            }
          ]
        },
        {
          "id": "openai:chat-completions:completion_tokens",
          "plans": [
            {
              "unit": "millionTokens",
              "rate": "4"
            }
          ]
        },
        {
          "id": "openai:chat-completions:cached_tokens",
          "plans": [
            {
              "unit": "millionTokens",
              "rate": "0.02"
            }
          ]
        },
        {
          "id": "anthropic:messages:input_tokens",
          "plans": [
            {
              "unit": "millionTokens",
              "rate": "1"
            }
          ]
        },
        {
          "id": "anthropic:messages:output_tokens",
          "plans": [
            {
              "unit": "millionTokens",
              "rate": "4"
            }
          ]
        },
        {
          "id": "anthropic:messages:cache_creation_input_tokens",
          "plans": [
            {
              "unit": "millionTokens",
              "rate": "0"
            }
          ]
        },
        {
          "id": "anthropic:messages:cache_read_input_tokens",
          "plans": [
            {
              "unit": "millionTokens",
              "rate": "0.02"
            }
          ]
        },
        {
          "id": "openai:responses:uncached_input_tokens",
          "plans": [
            {
              "unit": "millionTokens",
              "rate": "1"
            }
          ]
        },
        {
          "id": "openai:responses:output_tokens",
          "plans": [
            {
              "unit": "millionTokens",
              "rate": "4"
            }
          ]
        },
        {
          "id": "openai:responses:cached_tokens",
          "plans": [
            {
              "unit": "millionTokens",
              "rate": "0.02"
            }
          ]
        }
      ],
      "options": [
        {
          "periods": [
            {
              "weekdays": [
                1,
                2,
                3,
                4,
                5
              ],
              "start": "09:00:00",
              "end": "12:00:00"
            },
            {
              "weekdays": [
                1,
                2,
                3,
                4,
                5
              ],
              "start": "14:00:00",
              "end": "18:00:00"
            }
          ],
          "items": [
            {
              "id": "openai:chat-completions:input_tokens",
              "plans": [
                {
                  "unit": "millionTokens",
                  "rate": "2"
                }
              ]
            },
            {
              "id": "openai:chat-completions:completion_tokens",
              "plans": [
                {
                  "unit": "millionTokens",
                  "rate": "8"
                }
              ]
            },
            {
              "id": "openai:chat-completions:cached_tokens",
              "plans": [
                {
                  "unit": "millionTokens",
                  "rate": "0.04"
                }
              ]
            },
            {
              "id": "anthropic:messages:input_tokens",
              "plans": [
                {
                  "unit": "millionTokens",
                  "rate": "2"
                }
              ]
            },
            {
              "id": "anthropic:messages:output_tokens",
              "plans": [
                {
                  "unit": "millionTokens",
                  "rate": "8"
                }
              ]
            },
            {
              "id": "anthropic:messages:cache_creation_input_tokens",
              "plans": [
                {
                  "unit": "millionTokens",
                  "rate": "0"
                }
              ]
            },
            {
              "id": "anthropic:messages:cache_read_input_tokens",
              "plans": [
                {
                  "unit": "millionTokens",
                  "rate": "0.04"
                }
              ]
            },
            {
              "id": "openai:responses:uncached_input_tokens",
              "plans": [
                {
                  "unit": "millionTokens",
                  "rate": "2"
                }
              ]
            },
            {
              "id": "openai:responses:output_tokens",
              "plans": [
                {
                  "unit": "millionTokens",
                  "rate": "8"
                }
              ]
            },
            {
              "id": "openai:responses:cached_tokens",
              "plans": [
                {
                  "unit": "millionTokens",
                  "rate": "0.04"
                }
              ]
            }
          ]
        }
      ],
      "current_index": -1
    }
  }
}
```

The `deepseek-flash-latest` record from the same listing (retrieved 2026-12-14; `stats` and the author icon left out). Its description reads "当前版本：DeepSeek-V4.1-Flash-1214。该模型始终会重定向到 DeepSeek  Flash 系列中的最新模型。" ("Current version: DeepSeek-V4.1-Flash-1214. This model always redirects to the newest model in the DeepSeek Flash series.").

```json
{
  "id": "01M6DPS16CCVX2VCP5WSGY40VZ",
  "slug": "deepseek-flash-latest",
  "name": "DeepSeek: DeepSeek Flash Latest",
  "context_length": 1000000,
  "description": "当前版本：DeepSeek-V4.1-Flash-1214。该模型始终会重定向到 DeepSeek  Flash 系列中的最新模型。",
  "architecture": {
    "modality": "text,image→text",
    "input_modalities": [
      "text",
      "image"
    ],
    "output_modalities": [
      "text"
    ]
  },
  "author_id": "01KMDPW3BJZA1CDS3E1TRF9N9J",
  "created_at": 1793608942,
  "is_restricted": false,
  "sort_order": 0,
  "author": {
    "id": "01KMDPW3BJZA1CDS3E1TRF9N9J",
    "slug": "deepseek",
    "name": "DeepSeek"
  },
  "provider_display_names": [
    "DeepSeek"
  ],
  "supported_protocols": [
    "anthropic:messages",
    "openai:chat-completions",
    "openai:responses"
  ],
  "pricing": {
    "items": [
      {
        "id": "openai:chat-completions:input_tokens",
        "plans": [
          {
            "unit": "millionTokens",
            "rate": "1"
          }
        ]
      },
      {
        "id": "openai:chat-completions:completion_tokens",
        "plans": [
          {
            "unit": "millionTokens",
            "rate": "4"
          }
        ]
      },
      {
        "id": "openai:chat-completions:cached_tokens",
        "plans": [
          {
            "unit": "millionTokens",
            "rate": "0.02"
          }
        ]
      },
      {
        "id": "openai:responses:uncached_input_tokens",
        "plans": [
          {
            "unit": "millionTokens",
            "rate": "1"
          }
        ]
      },
      {
        "id": "openai:responses:output_tokens",
        "plans": [
          {
            "unit": "millionTokens",
            "rate": "4"
          }
        ]
      },
      {
        "id": "openai:responses:cached_tokens",
        "plans": [
          {
            "unit": "millionTokens",
            "rate": "0.02"
          }
        ]
      },
      {
        "id": "anthropic:messages:input_tokens",
        "plans": [
          {
            "unit": "millionTokens",
            "rate": "1"
          }
        ]
      },
      {
        "id": "anthropic:messages:output_tokens",
        "plans": [
          {
            "unit": "millionTokens",
            "rate": "4"
          }
        ]
      },
      {
        "id": "anthropic:messages:cache_creation_input_tokens",
        "plans": [
          {
            "unit": "millionTokens",
            "rate": "0"
          }
        ]
      },
      {
        "id": "anthropic:messages:cache_read_input_tokens",
        "plans": [
          {
            "unit": "millionTokens",
            "rate": "0.02"
          }
        ]
      }
    ],
    "time_pricing": {
      "base_items": [
        {
          "id": "openai:chat-completions:input_tokens",
          "plans": [
            {
              "unit": "millionTokens",
              "rate": "1"
            }
          ]
        },
        {
          "id": "openai:chat-completions:completion_tokens",
          "plans": [
            {
              "unit": "millionTokens",
              "rate": "4"
            }
          ]
        },
        {
          "id": "openai:chat-completions:cached_tokens",
          "plans": [
            {
              "unit": "millionTokens",
              "rate": "0.02"
            }
          ]
        },
        {
          "id": "openai:responses:uncached_input_tokens",
          "plans": [
            {
              "unit": "millionTokens",
              "rate": "1"
            }
          ]
        },
        {
          "id": "openai:responses:output_tokens",
          "plans": [
            {
              "unit": "millionTokens",
              "rate": "4"
            }
          ]
        },
        {
          "id": "openai:responses:cached_tokens",
          "plans": [
            {
              "unit": "millionTokens",
              "rate": "0.02"
            }
          ]
        },
        {
          "id": "anthropic:messages:input_tokens",
          "plans": [
            {
              "unit": "millionTokens",
              "rate": "1"
            }
          ]
        },
        {
          "id": "anthropic:messages:output_tokens",
          "plans": [
            {
              "unit": "millionTokens",
              "rate": "4"
            }
          ]
        },
        {
          "id": "anthropic:messages:cache_creation_input_tokens",
          "plans": [
            {
              "unit": "millionTokens",
              "rate": "0"
            }
          ]
        },
        {
          "id": "anthropic:messages:cache_read_input_tokens",
          "plans": [
            {
              "unit": "millionTokens",
              "rate": "0.02"
            }
          ]
        }
      ],
      "options": [
        {
          "periods": [
            {
              "weekdays": [
                1,
                2,
                3,
                4,
                5
              ],
              "start": "09:00:00",
              "end": "12:00:00"
            },
            {
              "weekdays": [
                1,
                2,
                3,
                4,
                5
              ],
              "start": "14:00:00",
              "end": "18:00:00"
            }
          ],
          "items": [
            {
              "id": "openai:chat-completions:input_tokens",
              "plans": [
                {
                  "unit": "millionTokens",
                  "rate": "2"
                }
              ]
            },
            {
              "id": "openai:chat-completions:completion_tokens",
              "plans": [
                {
                  "unit": "millionTokens",
                  "rate": "8"
                }
              ]
            },
            {
              "id": "openai:chat-completions:cached_tokens",
              "plans": [
                {
                  "unit": "millionTokens",
                  "rate": "0.04"
                }
              ]
            },
            {
              "id": "openai:responses:uncached_input_tokens",
              "plans": [
                {
                  "unit": "millionTokens",
                  "rate": "2"
                }
              ]
            },
            {
              "id": "openai:responses:output_tokens",
              "plans": [
                {
                  "unit": "millionTokens",
                  "rate": "8"
                }
              ]
            },
            {
              "id": "openai:responses:cached_tokens",
              "plans": [
                {
                  "unit": "millionTokens",
                  "rate": "0.04"
                }
              ]
            },
            {
              "id": "anthropic:messages:input_tokens",
              "plans": [
                {
                  "unit": "millionTokens",
                  "rate": "2"
                }
              ]
            },
            {
              "id": "anthropic:messages:output_tokens",
              "plans": [
                {
                  "unit": "millionTokens",
                  "rate": "8"
                }
              ]
            },
            {
              "id": "anthropic:messages:cache_creation_input_tokens",
              "plans": [
                {
                  "unit": "millionTokens",
                  "rate": "0"
                }
              ]
            },
            {
              "id": "anthropic:messages:cache_read_input_tokens",
              "plans": [
                {
                  "unit": "millionTokens",
                  "rate": "0.04"
                }
              ]
            }
          ]
        }
      ],
      "current_index": -1
    }
  }
}
```
