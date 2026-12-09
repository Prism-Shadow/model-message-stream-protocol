> Source: https://openrouter.ai/docs/guides/overview/multimodal/image-generation.md (fetched 2026-11-28)

> ## Documentation Index
> Fetch the complete documentation index at: https://openrouter.ai/docs/llms.txt
> Use this file to discover all available pages before exploring further.

# Image Generation

> Generate and edit images with OpenRouter's unified Image Generation API across GPT Image, Gemini, Seedream, Flux, and more

OpenRouter provides a dedicated Image API for generating images from text prompts (and optional reference images). The API covers model discovery, per-endpoint capabilities, and generation. You can browse available models and pricing on the [models page filtered by image output](https://openrouter.ai/models?output_modalities=image).

![A contemporary neighborhood storefront at blue hour, lit by a warm-white cursive neon sign reading OpenRouter, with plants and a bicycle by the entrance and light reflecting off wet pavement](https://model-assets.openrouter.ai/model-examples/openai/gpt-image-2/a5e8605c-e799-4bfa-811b-3afb065e0350/original-0.png)

Generated with openai/gpt-image-2 — 16:9, high quality

> [accordion] Prompt and parameters
>
> > Editorial architectural photograph of a contemporary neighborhood storefront at blue hour, glowing warmly against the dusk. Above the entrance, a warm-white neon sign in flowing hand-bent cursive reads exactly "OpenRouter", the only text in the scene. Large windows reveal a cozy, lived-in interior: wood shelves styled with books and ceramics, lush trailing plants, and soft pendant lighting. Potted plants and a bicycle rest by the entrance, and golden light spills across the wet pavement in gentle reflections. Straight-on composition, realistic materials, quiet street with no people.
>
> * **Model**: `openai/gpt-image-2`
> * **Parameters**: `quality: "high"`, `aspect_ratio: "16:9"`, `n: 1`
> * **Output**: `1536×864` PNG
> * **Generation time**: 94s
> * **Cost**: \$0.13
>
> [Try this prompt in the Image Playground →](https://openrouter.ai/openai/gpt-image-2?output_modalities=image)

## Model Discovery

### Via the Image Models API

The dedicated image models endpoint lists every available image model with its capabilities:

```bash lines theme={null}
curl "https://openrouter.ai/api/v1/images/models"
```

```typescript title="TypeScript" lines theme={null}
const response = await fetch('https://openrouter.ai/api/v1/images/models');
const models = await response.json();
```

```python title="Python" lines theme={null}
response = requests.get("https://openrouter.ai/api/v1/images/models")
models = response.json()
```

```go title="Go" lines theme={null}
res, err := http.Get("https://openrouter.ai/api/v1/images/models")
if err != nil {
	log.Fatal(err)
}
defer res.Body.Close()

body, err := io.ReadAll(res.Body)
if err != nil {
	log.Fatal(err)
}
fmt.Println(string(body))
```

Each entry in the `data` array includes:

```json lines theme={null}
{
  "data": [
    {
      "id": "bytedance-seed/seedream-4.5",
      "name": "Seedream 4.5",
      "description": "A text-to-image model.",
      "created": 1692901234,
      "architecture": {
        "input_modalities": ["text", "image"],
        "output_modalities": ["image"]
      },
      "supported_parameters": {
        "resolution": { "type": "enum", "values": ["1K", "2K", "4K"] },
        "seed": { "type": "boolean" }
      },
      "supports_streaming": false,
      "endpoints": "/api/v1/images/models/bytedance-seed/seedream-4.5/endpoints"
    }
  ]
}
```

| Field | Description |
| - | - |
| `id` | Model slug to use in generation requests |
| `architecture` | Input and output modalities the model accepts |
| `supported_parameters` | Union of capabilities across all endpoints. Each key is a request field name; the value is a [capability descriptor](#capability-descriptors) |
| `supports_streaming` | Whether any endpoint supports native SSE streaming (`stream: true`) |
| `endpoints` | URL to the full per-endpoint records for this model |

### Per-Endpoint Records

Each model may be served by multiple providers. To see the definitive capabilities, pricing, and passthrough options per endpoint:

```bash lines theme={null}
curl "https://openrouter.ai/api/v1/images/models/bytedance-seed/seedream-4.5/endpoints"
```

```typescript title="TypeScript" lines theme={null}
const response = await fetch('https://openrouter.ai/api/v1/images/models/bytedance-seed/seedream-4.5/endpoints');
const endpoints = await response.json();
```

```python title="Python" lines theme={null}
response = requests.get("https://openrouter.ai/api/v1/images/models/bytedance-seed/seedream-4.5/endpoints")
endpoints = response.json()
```

```go title="Go" lines theme={null}
res, err := http.Get("https://openrouter.ai/api/v1/images/models/bytedance-seed/seedream-4.5/endpoints")
if err != nil {
	log.Fatal(err)
}
defer res.Body.Close()

body, err := io.ReadAll(res.Body)
if err != nil {
	log.Fatal(err)
}
fmt.Println(string(body))
```

```json lines theme={null}
{
  "id": "bytedance-seed/seedream-4.5",
  "endpoints": [
    {
      "provider_name": "Bytedance",
      "provider_slug": "bytedance",
      "provider_tag": "bytedance",
      "supported_parameters": {
        "resolution": { "type": "enum", "values": ["1K", "2K", "4K"] },
        "seed": { "type": "boolean" }
      },
      "allowed_passthrough_parameters": [],
      "supports_streaming": false,
      "pricing": [
        { "billable": "output_image", "unit": "image", "cost_usd": 0.05 }
      ]
    }
  ]
}
```

| Field | Description |
| - | - |
| `provider_slug` | Use in `provider.options[slug]` to pass provider-specific parameters |
| `provider_tag` | Use to pin requests to a specific provider. `null` when provider-level routing is unavailable |
| `supported_parameters` | The definitive set of parameters *this* endpoint accepts (a subset of the model-level union) |
| `allowed_passthrough_parameters` | Provider-specific keys accepted under `provider.options[provider_slug]` |
| `supports_streaming` | Whether *this* endpoint supports native SSE streaming |
| `pricing` | Billable pricing lines for this endpoint. Each entry has `billable` (e.g. `output_image`, `input_image`, `input_reference`), `unit` (`image`, `megapixel`, or `token`), `cost_usd`, and an optional `variant` tier (e.g. `2k`, `4k` for resolution-tiered pricing) |

### Capability Descriptors

The `supported_parameters` map uses typed descriptors to describe what each request field accepts:

| Type | Shape | Meaning |
| - | - | - |
| `enum` | `{ type: "enum", values: ["1K", "2K", "4K"] }` | Discrete allowlist of accepted string values |
| `range` | `{ type: "range", min: 0, max: 100 }` | Any integer in `[min, max]` is valid |
| `boolean` | `{ type: "boolean" }` | Supported (present) or unsupported (absent) |

An absent key means the parameter is unsupported by that endpoint.

### Via the Models API

You can also discover image models through the general [Models API](https://openrouter.ai/docs/api/api-reference/models/list-all-models-and-their-properties.md):

```bash lines theme={null}
curl "https://openrouter.ai/api/v1/models?output_modalities=image"
```

```typescript title="TypeScript" lines theme={null}
const response = await fetch('https://openrouter.ai/api/v1/models?output_modalities=image');
const models = await response.json();
```

```python title="Python" lines theme={null}
response = requests.get("https://openrouter.ai/api/v1/models?output_modalities=image")
models = response.json()
```

```go title="Go" lines theme={null}
res, err := http.Get("https://openrouter.ai/api/v1/models?output_modalities=image")
if err != nil {
	log.Fatal(err)
}
defer res.Body.Close()

body, err := io.ReadAll(res.Body)
if err != nil {
	log.Fatal(err)
}
fmt.Println(string(body))
```

### On the Models Page

Visit the [Models page](https://openrouter.ai/models?output_modalities=image) and filter by output modalities to find models with image generation capabilities.

### Free Image Models

`GET /api/v1/images/models` lists a model's free variant as its own entry, with an ID ending in `:free` (for example, `recraft/recraft-v4.1-flash-v2:free`), alongside the paid entry when both exist. To list only the free image models:

```bash lines theme={null}
curl -s "https://openrouter.ai/api/v1/images/models" | jq '[.data[] | select(.id | endswith(":free")) | .id]'
```

```typescript title="TypeScript" lines theme={null}
const freeModels = models.data
  .filter((m: { id: string }) => m.id.endsWith(':free'))
  .map((m: { id: string }) => m.id);
```

```python title="Python" lines theme={null}
response = requests.get("https://openrouter.ai/api/v1/images/models")
free_models = [m["id"] for m in response.json()["data"] if m["id"].endswith(":free")]
```

```go title="Go" lines theme={null}
res, err := http.Get("https://openrouter.ai/api/v1/images/models")
if err != nil {
	log.Fatal(err)
}
defer res.Body.Close()

var models struct {
	Data []struct {
		ID string `json:"id"`
	} `json:"data"`
}
if err := json.NewDecoder(res.Body).Decode(&models); err != nil {
	log.Fatal(err)
}

free := []string{}
for _, m := range models.Data {
	if strings.HasSuffix(m.ID, ":free") {
		free = append(free, m.ID)
	}
}
out, _ := json.MarshalIndent(free, "", "  ")
fmt.Println(string(out))
```

Pass a `:free` ID as `model` to `POST /api/v1/images`, or to `GET /api/v1/images/models/{author}/{slug}:free/endpoints` to see the free endpoints and their parameters. See [Free Variants](https://openrouter.ai/docs/guides/routing/model-variants/free.md) for routing behavior and [Rate limits](https://openrouter.ai/docs/api_reference/limits.md#rate-limits) for free-tier per-minute and daily quotas.

## API Usage

> [!NOTE]
>
> **Models served only by the Images API require `POST /api/v1/images`**, not `POST /api/v1/chat/completions`. If a request to `/api/v1/chat/completions` fails because an image-only model does not support chat completions, call `POST /api/v1/images` with `model` and `prompt` instead (including the source image in `input_references` when the chosen edit model requires it). All models listed by `GET /api/v1/images/models` support this endpoint.

Send a `POST` request to `/api/v1/images` with the model and prompt:

```python title="Python (requests)" lines theme={null}
import os
import requests
import json

url = "https://openrouter.ai/api/v1/images"
headers = {
    "Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}",
    "Content-Type": "application/json"
}

payload = {
    "model": "bytedance-seed/seedream-4.5",
    "prompt": "a red panda astronaut floating in space, studio lighting",
    "response_format": "url"
}

response = requests.post(url, headers=headers, json=payload)
result = response.json()

for image in result["data"]:
    if image.get("url"):
        # Signed download URL (expires after 24 hours)
        print(f"Generated image: {image['url']}")
    elif image.get("b64_json"):
        # Inline base64 fallback (e.g. ZDR or storage unavailable)
        print(f"Generated image (base64): {image['b64_json'][:50]}...")

```

```typescript title="TypeScript (fetch)" lines theme={null}
const response = await fetch('https://openrouter.ai/api/v1/images', {
  method: 'POST',
  headers: {
    Authorization: `Bearer ${process.env.OPENROUTER_API_KEY}`,
    'Content-Type': 'application/json',
  },
  body: JSON.stringify({
    model: 'bytedance-seed/seedream-4.5',
    prompt: 'a red panda astronaut floating in space, studio lighting',
    response_format: 'url',
  }),
});

const result = await response.json();

for (const image of result.data) {
  if (image.url) {
    // Signed download URL (expires after 24 hours)
    console.log(`Generated image: ${image.url}`);
  } else if (image.b64_json) {
    // Inline base64 fallback (e.g. ZDR or storage unavailable)
    console.log(`Generated image (base64): ${image.b64_json.slice(0, 50)}...`);
  }
}
```

```bash title="cURL" lines theme={null}
curl -X POST "https://openrouter.ai/api/v1/images" \
  -H "Authorization: Bearer $OPENROUTER_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "bytedance-seed/seedream-4.5",
    "prompt": "a red panda astronaut floating in space, studio lighting",
    "response_format": "url"
  }'
```

```go title="Go" lines theme={null}
package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"log"
	"net/http"
	"os"
)

func main() {
	payload, _ := json.Marshal(map[string]string{
		"model":           "bytedance-seed/seedream-4.5",
		"prompt":          "a red panda astronaut floating in space, studio lighting",
		"response_format": "url",
	})

	req, err := http.NewRequest("POST", "https://openrouter.ai/api/v1/images", bytes.NewReader(payload))
	if err != nil {
		log.Fatal(err)
	}
	req.Header.Set("Authorization", "Bearer "+os.Getenv("OPENROUTER_API_KEY"))
	req.Header.Set("Content-Type", "application/json")

	res, err := http.DefaultClient.Do(req)
	if err != nil {
		log.Fatal(err)
	}
	defer res.Body.Close()

	if res.StatusCode < 200 || res.StatusCode >= 300 {
		body, _ := io.ReadAll(res.Body)
		log.Fatalf("Request failed (%d): %s", res.StatusCode, body)
	}

	var result struct {
		Data []struct {
			URL     string `json:"url"`
			B64JSON string `json:"b64_json"`
		} `json:"data"`
	}
	if err := json.NewDecoder(res.Body).Decode(&result); err != nil {
		log.Fatal(err)
	}

	for _, image := range result.Data {
		if image.URL != "" {
			// Signed download URL (expires after 24 hours)
			fmt.Printf("Generated image: %s\n", image.URL)
		} else if image.B64JSON != "" {
			// Inline base64 fallback (e.g. ZDR or storage unavailable)
			fmt.Printf("Generated image (base64): %.50s...\n", image.B64JSON)
		}
	}
}

```

```text title="Output" theme={null}
Generated image: https://storage.googleapis.com/openrouter-generated-media-us/v1/...
```

### Response Format

Set `response_format` to `url` to receive a signed download URL for each image instead of inline base64 bytes. URLs expire after 24 hours, with the expiry timestamp reported in `expires_at`. The `usage` field reports token counts and cost when available, and `media_type` is present whenever the format is identifiable (including `image/png`) and omitted only when it could not be determined:

```json lines theme={null}
{
  "created": 1748372400,
  "data": [
    {
      "url": "https://storage.googleapis.com/openrouter-generated-media-us/v1/...",
      "media_type": "image/png"
    }
  ],
  "expires_at": 1748458800,
  "usage": {
    "prompt_tokens": 0,
    "completion_tokens": 4175,
    "total_tokens": 4175,
    "cost": 0.04
  }
}
```

### Inline Base64

Omit `response_format` (or set it to `b64_json`) to receive base64-encoded image bytes inline instead of a signed URL. Streaming responses and zero-data-retention requests also return `b64_json`.

```json lines theme={null}
{
  "created": 1748372400,
  "data": [
    {
      "b64_json": "<base64-encoded-image>",
      "media_type": "image/png"
    }
  ],
  "usage": {
    "prompt_tokens": 0,
    "completion_tokens": 4175,
    "total_tokens": 4175,
    "cost": 0.04
  }
}
```

For non-PNG outputs (e.g., JPEG, WebP, or SVG from Recraft vector models), `media_type` reflects the actual format:

```json lines theme={null}
{
  "created": 1748372400,
  "data": [
    {
      "b64_json": "<base64-encoded-image>",
      "media_type": "image/svg+xml"
    }
  ],
  "usage": {
    "prompt_tokens": 0,
    "completion_tokens": 4175,
    "total_tokens": 4175,
    "cost": 0.04
  }
}
```

## Image Configuration Options

### Resolution and Aspect Ratio

Control output dimensions with `resolution`, `aspect_ratio`, or the convenience `size` shorthand:

```json lines theme={null}
{
  "model": "bytedance-seed/seedream-4.5",
  "prompt": "a landscape photo",
  "resolution": "2K",
  "aspect_ratio": "16:9"
}
```

* `resolution`: normalized tier (`512`, `768`, `1K`, `1.5K`, `2K`, `4K`). Concrete pixel dimensions are derived per-provider.
* `aspect_ratio`: normalized ratio. Pass `auto` to let the provider choose. Common values include `1:1`, `16:9`, `9:16`, `4:3`, `3:4`, `3:2`, `2:3`, `4:5`, `5:4`, and extended ratios like `1:2`, `2:1`, `1:4`, `4:1`, `1:8`, `8:1`, `9:21`, `21:9`. Providers clamp to their supported subset. Check the model's `supported_parameters` for accepted values.
* `size`: convenience shorthand. Pass a tier (`"2K"`) or explicit pixels (`"2048x2048"`). A tier size is equivalent to setting `resolution` and combines with `aspect_ratio`. Explicit pixel sizes are provider-dependent: providers that accept them treat the value as authoritative and reject a mismatched `resolution` or `aspect_ratio` alongside it with a 400. xAI and Sourceful V2/V2.5 reject explicit pixel sizes (use `resolution` and `aspect_ratio` there); Sourceful V2.6 supports them within its dimension limits and does not allow combining them with `resolution` or `aspect_ratio`.

Check the model's `supported_parameters` to see which values each endpoint accepts.

### Quality and Output Format

```json lines theme={null}
{
  "model": "openai/gpt-image-1",
  "prompt": "a product photo",
  "quality": "high",
  "output_format": "png",
  "background": "transparent"
}
```

* `quality` — `auto`, `low`, `medium`, or `high`. Providers without a quality knob ignore this.
* `output_format` — `png`, `jpeg`, `webp`, `svg` (vectorization models only), or `gif` (animation-capable models only, e.g. OpenAI gpt-image-2.6). If omitted, the provider's default applies.
* `frame_count` and `frame_duration_ms` — animation length (2-64 frames; each model accepts its own range and returns its own error for values outside it) and per-frame display time (20-2000 ms) when `output_format` is `gif`. Ignored by models that do not produce animations. OpenAI renders every frame onto one sprite sheet with a fixed pixel budget, so a bare `aspect_ratio` is shaped to the largest frame that fits (for example `1:1` at 9 frames is 928x928); an explicit `size` is forwarded as-is and can be rejected upstream when the sheet does not fit.
* `markup` — a transparent PNG overlay (same dimensions as the first reference image) that marks where an edit applies. Image-to-image only; honored by models with markup-guided editing (OpenAI gpt-image-2.6).
* `background` — `auto`, `transparent`, or `opaque`. `transparent` requires an alpha-capable format (png or webp).
* `output_compression` — 0-100 for webp/jpeg. Ignored for png.

### Multiple Images

Request up to 10 images per call with `n`:

```json lines theme={null}
{
  "model": "openai/gpt-image-1",
  "prompt": "a cute cat",
  "n": 4
}
```

Not all providers support `n > 1`. Check the model's `supported_parameters` for availability.

### Image-to-Image (Reference Images)

Pass one or more reference images via `input_references` to edit an existing image or guide a new generation. Each entry uses the `{ "type": "image_url", "image_url": { "url": "..." } }` shape, where `url` is an HTTP(S) URL or a base64 `data:image/...;base64,...` URL (up to 16 entries globally, narrowed per model):

```json lines theme={null}
{
  "model": "openai/gpt-image-1",
  "prompt": "make this scene look like a watercolor painting",
  "input_references": [
    {
      "type": "image_url",
      "image_url": {
        "url": "https://example.com/photo.jpg"
      }
    }
  ]
}
```

To list all models that accept `input_references` along with each model's allowed `min` and `max` reference count (`min: 1` indicates an edit model that requires at least one source image), filter `GET /api/v1/images/models` by `supported_parameters.input_references`:

```bash lines theme={null}
curl -s "https://openrouter.ai/api/v1/images/models" | jq '[.data[] | select(.supported_parameters.input_references != null) | {id, input_references: .supported_parameters.input_references}]'
```

> [!NOTE]
>
> **No `bbox` placement parameter on `input_references`:** Reference-image entries do not accept bounding-box (`bbox`) coordinates to control where an input image is placed. `ImageGenerationLayerBoundingBox` (`bounding_box`) is a response-only metadata field returned on decomposed output layers, not a request parameter. Describe placement in `prompt`, or pass a transparent PNG overlay via `markup` on models that support it.

To place text rather than images, Recraft V3 (`recraft/recraft-v3`) accepts `text_layout` under `provider.options.recraft`. Each entry pairs a `text` string with a `bbox` of four `[x, y]` corner points, given as fractions (`0` to `1`) of the image width and height:

```json lines theme={null}
{
  "model": "recraft/recraft-v3",
  "prompt": "a red panda holding a sign",
  "provider": {
    "options": {
      "recraft": {
        "text_layout": [
          {
            "text": "HELLO",
            "bbox": [[0.3, 0.45], [0.7, 0.45], [0.7, 0.55], [0.3, 0.55]]
          }
        ]
      }
    }
  }
}
```

### Provider Routing

When a model has multiple providers, use the `provider` object to choose which endpoints can serve the request:

```json lines theme={null}
{
  "model": "google/gemini-2.5-flash-image",
  "prompt": "a red panda astronaut floating in space",
  "provider": {
    "only": ["google-ai-studio"],
    "allow_fallbacks": false
  }
}
```

The Image API supports these routing fields:

* `only` — allow only the listed provider slugs.
* `order` — try providers in the listed order.
* `ignore` — exclude the listed provider slugs.
* `sort` — sort eligible endpoints by `price`, `throughput`, or `latency`.
* `allow_fallbacks` — when `false`, stop after the primary provider instead of trying another eligible provider.
* `zdr` — when `true`, route only to [Zero Data Retention](https://openrouter.ai/docs/guides/features/zdr.md) endpoints. If no endpoint qualifies, the request fails.
* `data_collection` — `allow` (default) or `deny`. When `deny`, route only to endpoints that don't train on your data. Those endpoints may still retain prompts; use `zdr` to exclude retention.

Use `provider_tag` from the [per-endpoint records](#per-endpoint-records) as the base provider slug. See [Provider Routing](https://openrouter.ai/docs/guides/routing/provider-selection.md) for the routing behavior shared across OpenRouter APIs.

### Provider-Specific Options

Pass provider-specific parameters through `provider.options`, keyed by the provider slug from the endpoints API:

```json lines theme={null}
{
  "model": "black-forest-labs/flux.2-pro",
  "prompt": "a dramatic portrait",
  "provider": {
    "options": {
      "black-forest-labs": {
        "steps": 40,
        "guidance": 3
      }
    }
  }
}
```

The `allowed_passthrough_parameters` field in each endpoint record lists which keys are accepted.

## Streaming Image Generation

Models that support native SSE streaming (`supports_streaming: true` in the discovery API) can return partial images as they're generated:

```json lines theme={null}
{
  "model": "openai/gpt-image-1",
  "prompt": "a detailed landscape",
  "stream": true
}
```

The response is an SSE stream with three event types:

**Partial image** — emitted as each partial render becomes available:

```
data: {"type":"image_generation.partial_image","partial_image_index":0,"b64_json":"<base64>"}
```

**Completed** — emitted when the final image is ready. The `media_type` field is present whenever the format is identifiable:

```
data: {"type":"image_generation.completed","b64_json":"<base64>","media_type":"image/png","created":1748372400,"usage":{"prompt_tokens":16,"completion_tokens":272,"total_tokens":288,"cost":0.011}}
```

For non-PNG outputs (e.g., SVG from Recraft vector models), `media_type` reflects the actual format:

```
data: {"type":"image_generation.completed","b64_json":"<base64>","media_type":"image/svg+xml","created":1748372400,"usage":{"prompt_tokens":16,"completion_tokens":272,"total_tokens":288,"cost":0.011}}
```

The `usage` object in the completed event includes `cost` (USD), matching the buffered response shape.

**Error** — emitted if generation fails mid-stream:

```
data: {"type":"error","error":{"message":"Generation failed","code":"server_error"}}
```

The stream terminates with `data: [DONE]`.

```python title="Python (requests)" expandable lines theme={null}
import os
import sys
import json
import requests

url = "https://openrouter.ai/api/v1/images"
headers = {
    "Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}",
    "Content-Type": "application/json"
}

response = requests.post(url, headers=headers, json={
    "model": "bytedance-seed/seedream-4.5",
    "prompt": "a detailed landscape painting",
    "stream": True
}, stream=True)

if not response.ok:
    raise SystemExit(f"Request failed ({response.status_code}): {response.text}")

raw_lines = []
event_count = 0
failed = False

# iter_lines buffers partial lines, so large base64 events arrive whole
for raw in response.iter_lines():
    if not raw:
        continue
    line = raw.decode("utf-8").strip()
    raw_lines.append(line)
    if not line.startswith("data:"):
        continue
    data = line[5:].strip()
    if data == "[DONE]":
        break

    event = json.loads(data)
    event_count += 1
    if event.get("type") == "error":
        print(f"Error: {json.dumps(event.get('error', event))}", file=sys.stderr)
        failed = True
        break
    b64 = event.get("b64_json")
    size = f" ({len(b64)} chars)" if b64 else ""
    print(f"Event: {event.get('type')}{size}")

if event_count == 0 and raw_lines:
    # The server answered with a non-streamed JSON body instead of SSE
    result = json.loads("\n".join(raw_lines))
    for image in result.get("data", []):
        print(f"Generated image ({len(image.get('b64_json') or '')} chars)")

print(f"Stream finished after {event_count} event(s)")

if failed:
    sys.exit(1)

```

```typescript title="TypeScript (fetch)" expandable lines theme={null}
const response = await fetch('https://openrouter.ai/api/v1/images', {
  method: 'POST',
  headers: {
    Authorization: `Bearer ${process.env.OPENROUTER_API_KEY}`,
    'Content-Type': 'application/json',
  },
  body: JSON.stringify({
    model: 'bytedance-seed/seedream-4.5',
    prompt: 'a detailed landscape painting',
    stream: true,
  }),
});

if (!response.ok) {
  throw new Error(`Request failed (${response.status}): ${await response.text()}`);
}

const reader = response.body!.getReader();
const decoder = new TextDecoder();
let buffer = '';
let raw = '';
let eventCount = 0;
let finished = false;

// Returns true when the stream should stop
function handleLine(line: string): boolean {
  const trimmed = line.trim();
  if (!trimmed.startsWith('data:')) return false;
  const data = trimmed.slice(5).trim();
  if (data === '[DONE]') return true;

  const event = JSON.parse(data);
  eventCount++;
  if (event.type === 'error') {
    console.error(`Error: ${JSON.stringify(event.error ?? event)}`);
    process.exitCode = 1;
    return true;
  }
  const size = event.b64_json ? ` (${event.b64_json.length} chars)` : '';
  console.log(`Event: ${event.type}${size}`);
  return false;
}

while (!finished) {
  const { done, value } = await reader.read();
  if (done) break;

  // SSE events can be split across network chunks, so buffer partial lines
  const chunk = decoder.decode(value, { stream: true });
  raw += chunk;
  buffer += chunk;
  const lines = buffer.split('\n');
  buffer = lines.pop() ?? '';

  for (const line of lines) {
    if (handleLine(line)) {
      finished = true;
      break;
    }
  }
}

// Process any final line that arrived without a trailing newline
if (!finished && buffer) handleLine(buffer);

if (eventCount === 0 && raw.trim()) {
  // The server answered with a non-streamed JSON body instead of SSE
  const result = JSON.parse(raw);
  for (const image of result.data ?? []) {
    console.log(`Generated image (${image.b64_json?.length ?? 0} chars)`);
  }
}

console.log(`Stream finished after ${eventCount} event(s)`);

```

```bash title="cURL" lines theme={null}
set -o pipefail

curl -sS -N -X POST "https://openrouter.ai/api/v1/images" \
  -H "Authorization: Bearer $OPENROUTER_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "bytedance-seed/seedream-4.5",
    "prompt": "a detailed landscape painting",
    "stream": true
  }' | while IFS= read -r line || [ -n "$line" ]; do
  case "$line" in
    data:*)
      data="${line#data:}"
      data="${data# }"
      [ "$data" = "[DONE]" ] && break
      # Summarize each SSE event instead of dumping base64
      printf '%s\n' "$data" | jq -r 'if .type == "error" then "Error: \(.error // . | tostring)" | halt_error(1) else "Event: \(.type)" + (if .b64_json then " (\(.b64_json | length) chars)" else "" end) end' || exit 1
      ;;
    ""|:*) ;;
    *)
      # The server answered with a non-streamed JSON body instead of SSE
      printf '%s\n' "$line" | jq -r 'if .error then "Error: \(.error | tostring)" | halt_error(1) else .data[]? | "Generated image (\(.b64_json | length) chars)" end' || exit 1
      ;;
  esac
done || exit 1 # Stop with a nonzero status when the stream or the response reported an error
echo "Stream finished"

```

```go title="Go" lines theme={null}
package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"log"
	"net/http"
	"os"
	"strings"
)

func main() {
	payload, _ := json.Marshal(map[string]any{
		"model":  "bytedance-seed/seedream-4.5",
		"prompt": "a detailed landscape painting",
		"stream": true,
	})

	req, err := http.NewRequest("POST", "https://openrouter.ai/api/v1/images", bytes.NewReader(payload))
	if err != nil {
		log.Fatal(err)
	}
	req.Header.Set("Authorization", "Bearer "+os.Getenv("OPENROUTER_API_KEY"))
	req.Header.Set("Content-Type", "application/json")

	res, err := http.DefaultClient.Do(req)
	if err != nil {
		log.Fatal(err)
	}
	defer res.Body.Close()

	if res.StatusCode < 200 || res.StatusCode >= 300 {
		body, _ := io.ReadAll(res.Body)
		log.Fatalf("Request failed (%d): %s", res.StatusCode, body)
	}

	// Models that do not stream return a single JSON body instead of SSE events
	if !strings.HasPrefix(res.Header.Get("Content-Type"), "text/event-stream") {
		var result struct {
			Data []struct {
				B64JSON string `json:"b64_json"`
			} `json:"data"`
		}
		if err := json.NewDecoder(res.Body).Decode(&result); err != nil {
			log.Fatal(err)
		}
		for _, image := range result.Data {
			fmt.Printf("Generated image (%d chars)\n", len(image.B64JSON))
		}
		return
	}

	// bufio.Reader handles arbitrarily long lines (base64 payloads can be megabytes)
	reader := bufio.NewReader(res.Body)
	eventCount := 0
	for {
		line, readErr := reader.ReadString('\n')
		trimmed := strings.TrimSpace(line)
		if strings.HasPrefix(trimmed, "data:") {
			data := strings.TrimSpace(strings.TrimPrefix(trimmed, "data:"))
			if data == "[DONE]" {
				break
			}

			var event struct {
				Type    string          `json:"type"`
				B64JSON string          `json:"b64_json"`
				Error   json.RawMessage `json:"error"`
			}
			if err := json.Unmarshal([]byte(data), &event); err != nil {
				log.Fatal(err)
			}
			eventCount++
			if event.Type == "error" {
				log.Fatalf("Error: %s", event.Error)
			}
			if event.B64JSON != "" {
				fmt.Printf("Event: %s (%d chars)\n", event.Type, len(event.B64JSON))
			} else {
				fmt.Printf("Event: %s\n", event.Type)
			}
		}

		if readErr == io.EOF {
			break
		} else if readErr != nil {
			log.Fatal(readErr)
		}
	}
	fmt.Printf("Stream finished after %d event(s)\n", eventCount)
}

```

```text title="Output" theme={null}
Generated image (1908076 chars)
Stream finished after 0 event(s)
```

## Billing and Cancellation

Image generation billing is **all-or-nothing**. A generation is either completed and billed in full, or it fails and is not billed — there is no partial or fractional image billing. This differs from chat completions, where a cancelled stream still bills for the tokens produced before cancellation.

* **Completed generations** are billed for the full image output based on the endpoint's pricing.
* **`response_format: "url"`**: a completed generation is billed once its output is stored, even if the client disconnects before the response arrives. The signed URL is only delivered in the response, so a client that never receives the response cannot retrieve the stored copy; storage is not a recovery mechanism for a lost response.
* **Failed or cancelled generations** are not billed. When a generation does not complete, the request returns a `502 Bad Gateway` rather than a partial result, and no charge is recorded.

If a client disconnects mid-generation, the upstream provider may still finish rendering the image and charge OpenRouter for it. Regardless, the client only ever observes one of two outcomes: a fully-billed result, or an error. Apart from the `response_format: "url"` case above, OpenRouter does not attempt to bill the user for work they did not receive.

For streaming requests, any partial preview images delivered before the stream ends do **not** create partial charges. Billing keys off completion of the final image, so a stream that terminates early (client disconnect or mid-stream error) is billed exactly as a failed generation: not at all.

### Handling 402 and 403 Billing Errors

Paid Image API requests are subject to your account credit balance, per-key credit limits, and the [in-flight spending budget](https://openrouter.ai/docs/api_reference/limits.md#in-flight-spending-budget), which holds an estimated cost while requests run and settle.

* **`402 Payment Required`** with `error.metadata.limit_source`:
  * `openrouter_in_flight_budget`: running and recently completed requests filled your in-flight spending budget. This is transient; wait for the `Retry-After` header and retry.
  * `openrouter_credits`: your account balance cannot cover the request (image authorization checks a minimum available balance before generation, so resizing will not clear a low-balance failure), or the single request's estimated cost exceeds your whole in-flight budget. Add credits to resolve a low-balance failure, or reduce image count/resolution when a single request exceeds the in-flight ceiling.
* **`403 Forbidden`** with `error.metadata.limit_source: "openrouter_key_limit"`: the API key's spending cap is exhausted, including when pending charges fill the cap. Raise the key limit or wait for its window to reset.

## Request Parameters

| Parameter | Type | Required | Description |
| - | - | - | - |
| `model` | string | Yes | Model slug (e.g. `bytedance-seed/seedream-4.5`) |
| `prompt` | string | Yes | Text description of the desired image |
| `n` | integer | No | Upper bound on images to generate (1-10); providers may return fewer, and single-image providers reject `n > 1` |
| `resolution` | string | No | Resolution tier (`512`, `768`, `1K`, `1.5K`, `2K`, `4K`) |
| `aspect_ratio` | string | No | Aspect ratio (`1:1`, `16:9`, `9:16`, `4:3`, `3:4`, `1:4`, `4:1`, etc.) |
| `size` | string | No | Convenience shorthand — a tier, or explicit pixels (`"2048x2048"`) where the provider accepts them (xAI and Sourceful V2/V2.5 reject pixel sizes with a 400; Sourceful V2.6 accepts them within its dimension limits) |
| `quality` | string | No | `auto`, `low`, `medium`, or `high` |
| `output_format` | string | No | `png`, `jpeg`, `webp`, `svg`, or `gif`. When omitted, the provider default applies. |
| `frame_count` | integer | No | Animation frames (2-64) for `gif` output; animation-capable models only, each with its own accepted range |
| `frame_duration_ms` | integer | No | Per-frame display time (20-2000 ms) for `gif` output |
| `markup` | object | No | Transparent PNG overlay (same shape as an `input_references` entry) guiding an edit; image-to-image only |
| `background` | string | No | `auto`, `transparent`, or `opaque` |
| `output_compression` | integer | No | Compression level (0-100) for webp/jpeg |
| `seed` | integer | No | Seed for deterministic generation (where supported) |
| `response_format` | string | No | `url` returns a signed [download URL](#response-format) that expires after 24 hours (recommended); `b64_json` (default when omitted) returns inline base64 bytes |
| `stream` | boolean | No | Stream partial images via SSE |
| `input_references` | array | No | Reference images for image-to-image generation |
| `user` | string | No | Stable identifier for your end-user; folded into a hashed upstream identity and never sent raw (see [User Tracking](https://openrouter.ai/docs/cookbook/administration/user-tracking.md)) |
| `session_id` | string | No | Unique identifier (max 256 characters) for grouping related requests in Broadcast and private logging; never sent to the provider. Overrides the `x-session-id` header if both are set. |
| `trace` | object | No | Observability and tracing metadata forwarded to configured Broadcast destinations. Named fields (`trace_id`, `trace_name`, `span_name`, `generation_name`, `parent_span_id`) are optional strings; custom keys may hold other JSON value types |
| `provider.only` | string\[] | No | Allow only these provider slugs |
| `provider.order` | string\[] | No | Try provider slugs in this order |
| `provider.ignore` | string\[] | No | Exclude these provider slugs |
| `provider.sort` | string or object | No | Sort eligible endpoints by price, throughput, or latency |
| `provider.allow_fallbacks` | boolean | No | Allow another eligible provider when the primary fails |
| `provider.options` | object | No | Provider-specific parameters keyed by provider slug |

Use the [Image Models API](#via-the-image-models-api) to check which model-specific parameters each model and endpoint supports. Request-level fields such as `user`, `session_id`, `trace`, and `provider` are accepted independently of a model's `supported_parameters` list.
