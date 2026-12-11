# TokenDance catalog records

`GET https://tokendance.space/portal/api/models/all` (read 2026-12-11), the two HappyWan records with their volatile `stats` removed. `pricing.items` is what TokenDance bills, `pricing.reference` Alibaba's list price; both in CNY per second of video, by output resolution.

```json
[
 {
  "id": "01M98MYHVX6ESXR9WTSBZ9AG41",
  "slug": "happywan",
  "name": "Alibaba: HappyWan",
  "context_length": 0,
  "description": "【指定服务商调用限时优惠至北京时间 2026 年 12 月 13 日 23:59】HappyWan 是新一代 all-in-one 视频生成模型，支持最多70个输入的全模态参考，全球首次实现45秒视频一次性直出，支持时段与画面级精准编辑。画质真实细腻、风格多元，覆盖全球数十种语言和方言，服务全球视频创作。",
  "architecture": {
   "modality": "text,image,video,audio→video",
   "input_modalities": [
    "text",
    "image",
    "video",
    "audio"
   ],
   "output_modalities": [
    "video"
   ]
  },
  "author_id": "01KQ7FJCHAD308R3VE252H3HCK",
  "created_at": 1796660479,
  "is_restricted": false,
  "sort_order": 9,
  "author": {
   "id": "01KQ7FJCHAD308R3VE252H3HCK",
   "slug": "alibaba",
   "name": "Alibaba",
   "icon": "https://tos.watcha.cn/tokendance/author-icons/20261028/originals/a79cc4c0c10ae94f-01KQ7FJCHAD308R3VE252H3HCK.ico"
  },
  "provider_display_names": [
   "AgentUniverse",
   "HappyToken",
   "特工宇宙"
  ],
  "supported_protocols": [
   "happywan:video-synthesis"
  ],
  "pricing": {
   "items": [
    {
     "id": "happywan:video-synthesis:input_video_seconds",
     "mode": "sku",
     "plans": null,
     "skus": [
      {
       "specs": {
        "resolution": "480P"
       },
       "rate": "0.207",
       "unit": "seconds",
       "description": "480P"
      },
      {
       "specs": {
        "resolution": "720P"
       },
       "rate": "0.414",
       "unit": "seconds",
       "description": "720P"
      },
      {
       "specs": {
        "resolution": "1080P"
       },
       "rate": "0.828",
       "unit": "seconds",
       "description": "1080P"
      }
     ]
    },
    {
     "id": "happywan:video-synthesis:output_video_seconds",
     "mode": "sku",
     "plans": null,
     "skus": [
      {
       "specs": {
        "resolution": "480P"
       },
       "rate": "0.207",
       "unit": "seconds",
       "description": "480P"
      },
      {
       "specs": {
        "resolution": "720P"
       },
       "rate": "0.414",
       "unit": "seconds",
       "description": "720P"
      },
      {
       "specs": {
        "resolution": "1080P"
       },
       "rate": "0.828",
       "unit": "seconds",
       "description": "1080P"
      }
     ]
    }
   ],
   "reference": [
    {
     "id": "happywan:video-synthesis:input_video_seconds",
     "mode": "sku",
     "plans": null,
     "skus": [
      {
       "specs": {
        "resolution": "480P"
       },
       "rate": "0.3",
       "unit": "seconds",
       "description": "480P"
      },
      {
       "specs": {
        "resolution": "720P"
       },
       "rate": "0.6",
       "unit": "seconds",
       "description": "720P"
      },
      {
       "specs": {
        "resolution": "1080P"
       },
       "rate": "1.2",
       "unit": "seconds",
       "description": "1080P"
      }
     ]
    },
    {
     "id": "happywan:video-synthesis:output_video_seconds",
     "mode": "sku",
     "plans": null,
     "skus": [
      {
       "specs": {
        "resolution": "480P"
       },
       "rate": "0.3",
       "unit": "seconds",
       "description": "480P"
      },
      {
       "specs": {
        "resolution": "720P"
       },
       "rate": "0.6",
       "unit": "seconds",
       "description": "720P"
      },
      {
       "specs": {
        "resolution": "1080P"
       },
       "rate": "1.2",
       "unit": "seconds",
       "description": "1080P"
      }
     ]
    }
   ]
  }
 },
 {
  "id": "01M9ABD9W0MJ3NDDSMJ8RG959Q",
  "slug": "happywan-prime",
  "name": "Alibaba: HappyWan-Prime",
  "context_length": 0,
  "description": "【指定服务商调用限时优惠至北京时间 2026 年 12 月 13 日 23:59】HappyWan-Prime 是 HappyWan 的高速版视频生成模型，能力与标准版对齐，最多支持70个全模态参考输入，可一次性生成最长45秒的视频，在提供真实细腻视听体验的同时，显著提升端到端生成速度。",
  "architecture": {
   "modality": "text,image,audio,video→video",
   "input_modalities": [
    "text",
    "image",
    "audio",
    "video"
   ],
   "output_modalities": [
    "video"
   ]
  },
  "author_id": "01KQ7FJCHAD308R3VE252H3HCK",
  "created_at": 1796717586,
  "is_restricted": false,
  "sort_order": 7,
  "author": {
   "id": "01KQ7FJCHAD308R3VE252H3HCK",
   "slug": "alibaba",
   "name": "Alibaba",
   "icon": "https://tos.watcha.cn/tokendance/author-icons/20261028/originals/a79cc4c0c10ae94f-01KQ7FJCHAD308R3VE252H3HCK.ico"
  },
  "provider_display_names": [
   "HappyToken",
   "特工宇宙"
  ],
  "supported_protocols": [
   "happywan:video-synthesis"
  ],
  "pricing": {
   "items": [
    {
     "id": "happywan:video-synthesis:input_video_seconds",
     "mode": "sku",
     "plans": null,
     "skus": [
      {
       "specs": {
        "resolution": "480P"
       },
       "rate": "0.2133",
       "unit": "seconds",
       "description": "480P"
      },
      {
       "specs": {
        "resolution": "720P"
       },
       "rate": "0.4266",
       "unit": "seconds",
       "description": "720P"
      },
      {
       "specs": {
        "resolution": "1080P"
       },
       "rate": "0.8532",
       "unit": "seconds",
       "description": "1080P"
      }
     ]
    },
    {
     "id": "happywan:video-synthesis:output_video_seconds",
     "mode": "sku",
     "plans": null,
     "skus": [
      {
       "specs": {
        "resolution": "480P"
       },
       "rate": "0.3555",
       "unit": "seconds",
       "description": "480P"
      },
      {
       "specs": {
        "resolution": "720P"
       },
       "rate": "0.711",
       "unit": "seconds",
       "description": "720P"
      },
      {
       "specs": {
        "resolution": "1080P"
       },
       "rate": "1.422",
       "unit": "seconds",
       "description": "1080P"
      }
     ]
    }
   ],
   "reference": [
    {
     "id": "happywan:video-synthesis:input_video_seconds",
     "mode": "sku",
     "plans": null,
     "skus": [
      {
       "specs": {
        "resolution": "480P"
       },
       "rate": "0.27",
       "unit": "seconds",
       "description": "480P"
      },
      {
       "specs": {
        "resolution": "720P"
       },
       "rate": "0.54",
       "unit": "seconds",
       "description": "720P"
      },
      {
       "specs": {
        "resolution": "1080P"
       },
       "rate": "1.08",
       "unit": "seconds",
       "description": "1080P"
      }
     ]
    },
    {
     "id": "happywan:video-synthesis:output_video_seconds",
     "mode": "sku",
     "plans": null,
     "skus": [
      {
       "specs": {
        "resolution": "480P"
       },
       "rate": "0.45",
       "unit": "seconds",
       "description": "480P"
      },
      {
       "specs": {
        "resolution": "720P"
       },
       "rate": "0.9",
       "unit": "seconds",
       "description": "720P"
      },
      {
       "specs": {
        "resolution": "1080P"
       },
       "rate": "1.8",
       "unit": "seconds",
       "description": "1080P"
      }
     ]
    }
   ]
  }
 }
]
```

`GET https://tokendance.space/gateway/v1/models` (read 2026-12-11), the same two models:

```json
[
 {
  "id": "happywan",
  "name": "Alibaba: HappyWan",
  "created": 1796660479,
  "description": "【指定服务商调用限时优惠至北京时间 2026 年 12 月 13 日 23:59】HappyWan 是新一代 all-in-one 视频生成模型，支持最多70个输入的全模态参考，全球首次实现45秒视频一次性直出，支持时段与画面级精准编辑。画质真实细腻、风格多元，覆盖全球数十种语言和方言，服务全球视频创作。",
  "context_length": 0,
  "supported_protocols": [
   "happywan:video-synthesis"
  ]
 },
 {
  "id": "happywan-prime",
  "name": "Alibaba: HappyWan-Prime",
  "created": 1796717586,
  "description": "【指定服务商调用限时优惠至北京时间 2026 年 12 月 13 日 23:59】HappyWan-Prime 是 HappyWan 的高速版视频生成模型，能力与标准版对齐，最多支持70个全模态参考输入，可一次性生成最长45秒的视频，在提供真实细腻视听体验的同时，显著提升端到端生成速度。",
  "context_length": 0,
  "supported_protocols": [
   "happywan:video-synthesis"
  ]
 }
]
```
