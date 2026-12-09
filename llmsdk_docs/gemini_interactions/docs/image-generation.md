> Source: https://aistudio.google.com/docs/image-generation.md (snapshot 2026-12-09)
>
> Java/Go samples and the "Prompting guide and strategies" section removed.

> ## AI Agent Context
> - Full documentation index: https://aistudio.google.com/llms.txt
> - Gemini Docs MCP server (consistent live info): https://gemini-api-docs-mcp.dev
> - Coding agent skills & setup guide: https://aistudio.google.com/docs/coding-agents.md
> - Step-by-step agent setup instructions: https://aistudio.google.com/docs/agent-setup-prompt.md

# Nano Banana image generation  {% id="nano-banana-image-generation" %}

{% button href="https://aistudio.google.com" variant="ais" %}Try in Google AI Studio{% /button %}

**Nano Banana** is the name for Gemini's native image generation capabilities.
Gemini can generate and process images conversationally
with text, images, video, or a combination. This lets you create, edit, and
iterate on visuals with unprecedented control.

## Model selection  {% id="model-selection" %}

Nano Banana refers to the following models available in the Gemini API:

* **Nano Banana 3**: The [Gemini Nano Banana 3](/docs/models/gemini-nano-banana-3)
  model (`gemini-nano-banana-3`). The latest high-efficiency image generation
  and editing model. It adds native alpha transparency, layer decomposition,
  object segmentation, and promptable dense visual perception alongside
  configurable visual thinking and Google Search grounding across 1K, 2K, 4K,
  and 8K resolutions.

* **Nano Banana 2.1**: The [Gemini Nano Banana 2.1](/docs/models/gemini-nano-banana-2.1)
  model (`gemini-nano-banana-2.1`). An update to Nano Banana 2 for
  high-efficiency image generation and conversational editing. It remains
  available with Flash-level speed and cost efficiency, strong visual quality,
  text rendering, multi-turn consistency, and Google Search grounding across
  1K, 2K, and 4K resolutions.

* **Nano Banana 2 Lite**: The [Gemini 3.1 Flash Lite Image](/docs/models/gemini-3.1-flash-lite-image)
  model (`gemini-3.1-flash-lite-image`). The fastest and cheapest Gemini image
  model, engineered for velocity and scale where speed and cost are primary
  constraints. Not optimized for multiple reference inputs or multi-turn
  sequential editing.

* **Nano Banana 2**: The [Gemini 3.1 Flash Image](/docs/models/gemini-3.1-flash-image)
  model (`gemini-3.1-flash-image`). The previous-generation high-efficiency
  workhorse model, optimized for speed, 4K generation, and multiple reference
  image consistency. Use Nano Banana 3 for new projects.

* **Nano Banana Pro**: The [Gemini 3 Pro Image](/docs/models/gemini-3-pro-image) model
  (`gemini-3-pro-image`). The premium choice for complex visual tasks,
  utilizing advanced reasoning ("Thinking") to follow complex instructions,
  maintain brand consistency, and render high-fidelity text.

* **Nano Banana**: The [Gemini 2.5 Flash Image](/docs/models/gemini-2.5-flash-image) model
  (`gemini-2.5-flash-image`). The legacy model of the Nano Banana series. Recommended
  migration path is Nano Banana 2 Lite for higher quality, faster speeds,
  and lower pricing.


All generated images include a [SynthID watermark](https://deepmind.google/technologies/synthid/).

## Image generation (text-to-image)  {% id="image-generation-text-to-image" %}

{% tabs %}
  {% tab label="Python" %}
  ```python
  from google import genai
  from PIL import Image
  import base64
  
  client = genai.Client()
  
  interaction = client.interactions.create(
      model="gemini-nano-banana-3",
      input="Create a picture of a nano banana dish in a fancy restaurant with a Gemini theme",
  )
  
  with open("generated_image.png", "wb") as f:
      f.write(base64.b64decode(interaction.output_image.data))
  ```

  {% /tab %}

  {% tab label="JavaScript" %}
  ```javascript
  import { GoogleGenAI } from "@google/genai";
  import * as fs from "node:fs";
  
  async function main() {
  
    const ai = new GoogleGenAI({});
  
    const prompt =
      "Create a picture of a nano banana dish in a fancy restaurant with a Gemini theme";
  
    const interaction = await ai.interactions.create({
      model: "gemini-nano-banana-3",
      input: prompt,
    });
    const generatedImage = interaction.output_image;
    if (generatedImage) {
      if (generatedImage && generatedImage.data) {
      const buffer = Buffer.from(generatedImage.data, "base64");
      fs.writeFileSync("gemini-native-image.png", buffer);
    }
      console.log("Image saved as gemini-native-image.png");
    }
  }
  
  await main();
  ```

  {% /tab %}



  {% tab label="REST" %}
  ```bash
  curl -s -X POST \
    "https://generativelanguage.googleapis.com/v1beta/interactions" \
    -H "x-goog-api-key: $GEMINI_API_KEY" \
    -H "Content-Type: application/json" \
    -H "Api-Revision: 2026-05-20" \
    -d '{
      "model": "gemini-nano-banana-3",
      "input": [
        {"type": "text", "text": "Create a picture of a nano banana dish in a fancy restaurant with a Gemini theme"}
      ]
    }'
  ```

  {% /tab %}

  {% tab label="CLI" %}
  ```bash
  gemini-api image "Create a picture of a nano banana dish in a fancy restaurant with a Gemini theme" \
    --out generated_image.png
  ```

  {% /tab %}

{% /tabs %}

You can retrieve generated image data by using the `interaction.output_image`
property, which returns the last generated image block.

{% callout type="note" %}
  Note: For complex, interleaved text-and-image outputs (such as stories
  containing illustrations), convenience properties will not capture all parts.
  You must manually iterate over the steps instead-see
  [Interleaved text and images](/docs/image-generation#interleaved-output) for an example.

{% /callout %}

## Image editing (text-and-image-to-image)  {% id="gemini-image-editing" %}

**Reminder**: Make sure you have the necessary rights to any images you upload.
Don't generate content that infringe on others' rights, including videos or
images that deceive, harass, or harm. Your use of this generative AI service is
subject to our [Prohibited Use Policy](https://policies.google.com/terms/generative-ai/use-policy).

Provide an image and use text prompts to add, remove, or modify elements,
change the style, or adjust the color grading.

The following example demonstrates uploading `base64` encoded images.
For multiple images, larger payloads, and supported MIME types, check the [Image
understanding](/docs/image-understanding) page.

{% tabs %}
  {% tab label="Python" %}
  ```python
  from google import genai
  from PIL import Image
  import base64
  
  client = genai.Client()
  
  with open("/path/to/cat_image.png", "rb") as f:
      image_bytes = f.read()
  
  interaction = client.interactions.create(
      model="gemini-nano-banana-3",
      input=[
          {
            "type": "text",
            "text": "Create a picture of a nano banana dish in a fancy restaurant with a Gemini theme"
          },
          {
              "type": "image",
              "data": base64.b64encode(image_bytes).decode('utf-8'),
              "mime_type": "image/png"
          }
      ],
  )
  
  with open("generated_image.png", "wb") as f:
      f.write(base64.b64decode(interaction.output_image.data))
  ```

  {% /tab %}

  {% tab label="JavaScript" %}
  ```javascript
  import { GoogleGenAI } from "@google/genai";
  import * as fs from "node:fs";
  
  async function main() {
  
    const ai = new GoogleGenAI({});
  
    const imagePath = "path/to/cat_image.png";
    const imageData = fs.readFileSync(imagePath);
    const base64Image = imageData.toString("base64");
  
    const interaction = await ai.interactions.create({
      model: "gemini-nano-banana-3",
      input: [
        { type: "text", text: "Create a picture of my cat eating a nano-banana in a" +
                "fancy restaurant under the Gemini constellation" },
        {
          type: "image",
          mime_type: "image/png",
          data: base64Image
        },
      ],
    });
    const generatedImage = interaction.output_image;
    if (generatedImage) {
      if (generatedImage && generatedImage.data) {
      const buffer = Buffer.from(generatedImage.data, "base64");
      fs.writeFileSync("gemini-native-image.png", buffer);
    }
      console.log("Image saved as gemini-native-image.png");
    }
  }
  
  await main();
  ```

  {% /tab %}



  {% tab label="REST" %}
  ```bash
  curl -s -X POST \
    "https://generativelanguage.googleapis.com/v1beta/interactions" \
      -H "x-goog-api-key: $GEMINI_API_KEY" \
      -H 'Content-Type: application/json' \
      -H "Api-Revision: 2026-05-20" \
      -d "{
        \"model\": \"gemini-nano-banana-3\",
        \"input\": [
          {\"type\": \"text\", \"text\": \"Create a picture of my cat eating a nano-banana in a fancy restaurant under the Gemini constellation\"},
          {
            \"type\": \"image\",
            \"mime_type\": \"image/jpeg\",
            \"data\": \"[BASE64_IMAGE_DATA]\"
          }
        ]
      }"
  ```

  {% /tab %}

  {% tab label="CLI" %}
  ```bash
  gemini-api image "Create a picture of my cat eating a nano-banana in a fancy restaurant under the Gemini constellation" \
    -i /path/to/cat_image.png \
    --out generated_image.png
  ```

  {% /tab %}

{% /tabs %}

### Multi-turn image editing  {% id="multi-turn-image-editing" %}

Keep generating and editing images conversationally. Multi-turn
conversation is the recommended way to iterate on images. The following
example shows a prompt to generate an infographic about photosynthesis.

{% tabs %}
  {% tab label="Python" %}
  ```python
  from google import genai
  import base64
  
  client = genai.Client()
  
  interaction = client.interactions.create(
      model="gemini-nano-banana-3",
      input="Create a vibrant infographic that explains photosynthesis as if it were a recipe for a plant's favorite food. Show the \"ingredients\" (sunlight, water, CO2) and the \"finished dish\" (sugar/energy). The style should be like a page from a colorful kids' cookbook, suitable for a 4th grader.",
      tools=[{"type": "google_search"}],
  )
  
  with open("photosynthesis.png", "wb") as f:
      f.write(base64.b64decode(interaction.output_image.data))
  ```

  {% /tab %}

  {% tab label="JavaScript" %}
  ```javascript
  import { GoogleGenAI } from "@google/genai";
  import * as fs from "node:fs";
  
  const ai = new GoogleGenAI({});
  
  async function main() {
    const interaction = await ai.interactions.create({
      model: "gemini-nano-banana-3",
      input: "Create a vibrant infographic that explains photosynthesis as if it were a recipe for a plant's favorite food. Show the \"ingredients\" (sunlight, water, CO2) and the \"finished dish\" (sugar/energy). The style should be like a page from a colorful kids' cookbook, suitable for a 4th grader.",
      tools: [{"type": "google_search"}],
    });
  
    const generatedImage = interaction.output_image;
    if (generatedImage) {
      if (generatedImage && generatedImage.data) {
      const buffer = Buffer.from(generatedImage.data, "base64");
      fs.writeFileSync("photosynthesis.png", buffer);
    }
      console.log("Image saved as photosynthesis.png");
    }
  }
  
  await main();
  ```

  {% /tab %}



  {% tab label="REST" %}
  ```bash
  curl -s -X POST \
    "https://generativelanguage.googleapis.com/v1beta/interactions" \
    -H "x-goog-api-key: $GEMINI_API_KEY" \
    -H "Content-Type: application/json" \
    -H "Api-Revision: 2026-05-20" \
    -d '{
      "model": "gemini-nano-banana-3",
      "input": [
        {"type": "text", "text": "Create a vibrant infographic that explains photosynthesis as if it were a recipe for a plants favorite food. Show the \"ingredients\" (sunlight, water, CO2) and the \"finished dish\" (sugar/energy). The style should be like a page from a colorful kids cookbook, suitable for a 4th grader."}
      ],
      "tools": [{"type": "google_search"}]
    }'
  ```

  {% /tab %}

  {% tab label="CLI" %}
  ```bash
  ID=$(gemini-api image "Create a vibrant infographic that explains photosynthesis as if it were a recipe for a plant's favorite food. Show the \"ingredients\" (sunlight, water, CO2) and the \"finished dish\" (sugar/energy). The style should be like a page from a colorful kids' cookbook, suitable for a 4th grader." \
    --body '{"tools":[{"type":"google_search"}]}' \
    --out photosynthesis.png \
    --jq '.response_id')
  ```

  {% /tab %}

{% /tabs %}

![AI-generated infographic about photosynthesis](https://www.gstatic.com/cloud-cms/bb7eae3c8034fd8aded280176d387543.png)You can then use the `previous_interaction_id` to change the language on the
graphic to Spanish.

{% tabs %}
  {% tab label="Python" %}
  ```python
  interaction_2 = client.interactions.create(
      model="gemini-nano-banana-3",
      input="Update this infographic to be in Spanish. Do not change any other elements of the image.",
      previous_interaction_id=interaction.id,
      response_format={
          "type": "image",
          "mime_type": "image/jpeg",
          "aspect_ratio": "16:9",
          "image_size": "2K"
      },
  )
  
  generated_image = interaction_2.output_image
  if generated_image:
      with open("photosynthesis_spanish.png", "wb") as f:
          f.write(base64.b64decode(generated_image.data))
  ```

  {% /tab %}

  {% tab label="JavaScript" %}
  ```javascript
  const interaction2 = await ai.interactions.create({
    model: "gemini-nano-banana-3",
    input: "Update this infographic to be in Spanish. Do not change any other elements of the image.",
    previous_interaction_id: interaction.id,
    response_format: {
      type: "image",
      mime_type: "image/jpeg",
      aspect_ratio: "16:9",
      image_size: "2K"
    },
  });
  
  const generatedImage = interaction2.output_image;
  if (generatedImage) {
    if (generatedImage && generatedImage.data) {
      const buffer = Buffer.from(generatedImage.data, "base64");
      fs.writeFileSync("photosynthesis_spanish.png", buffer);
    }
  }
  ```

  {% /tab %}



  {% tab label="REST" %}
  ```bash
  curl -s -X POST \
    "https://generativelanguage.googleapis.com/v1beta/interactions" \
    -H "x-goog-api-key: $GEMINI_API_KEY" \
    -H 'Content-Type: application/json' \
    -H "Api-Revision: 2026-05-20" \
    -d '{
      "model": "gemini-nano-banana-3",
      "input": "Update this infographic to be in Spanish. Do not change any other elements of the image.",
      "previous_interaction_id": "[PREVIOUS_INTERACTION_ID]",
      "response_format": {
        "type": "image",
        "mime_type": "image/jpeg",
        "aspect_ratio": "16:9",
        "image_size": "2K"
      }
    }'
  ```

  {% /tab %}

  {% tab label="CLI" %}
  ```bash
  gemini-api image "Update this infographic to be in Spanish. Do not change any other elements of the image." \
    --previous-interaction-id "$ID" \
    --output-mime-type image/jpeg \
    --aspect-ratio 16:9 \
    --image-size 2K \
    --out photosynthesis_spanish.jpg
  ```

  {% /tab %}

{% /tabs %}

![AI-generated infographic of photosynthesis in Spanish](https://www.gstatic.com/cloud-cms/b435b5da9f72aebf268a1d821a46bd3a.png)## Features of Nano Banana  {% id="gemini-3-capabilities" %}

Nano Banana models provide native image generation and editing. Gemini Nano
Banana 3, Gemini Nano Banana 2.1, and Gemini 3.1 Flash Image are optimized for
speed and high-volume use cases, and Gemini 3 Pro Image is optimized for
professional asset production.
Designed for multi-turn creation and modification tasks, they combine visual
reasoning with fine-grained control over output format and composition.

- **Native alpha transparency**: Generate true RGBA PNG assets and edit existing transparent PNGs while preserving the alpha channel on Gemini Nano Banana 3. See [Native alpha transparency](/docs/image-generation#native-alpha-transparency).

- **Layer decomposition**: Split an image into 3 to 6 full-canvas raster PNG layers in one request on Gemini Nano Banana 3, separating the inpainted background from transparent foreground elements. See [Layer decomposition](/docs/image-generation#layer-decomposition).

- **Object segmentation**: Isolate one or more objects onto transparent RGBA PNGs on Gemini Nano Banana 3, with optional visual markup for crowded scenes. See [Object segmentation](/docs/image-generation#object-segmentation).

- **Promptable dense visual perception**: Generate pixel-aligned RGB maps for segmentation, monocular metric depth, and 3D surface normals on Gemini Nano Banana 3, steered with natural language. See [Promptable dense visual perception](/docs/image-generation#promptable-dense-visual-perception).

- **Direct upsampling**: Upscale 1 to 14 images (or images from a prior turn) to 2K, 4K, or 8K on Gemini Nano Banana 3 while preserving composition and aspect ratio. See [Direct upsampling](/docs/image-generation#direct-upsampling).

- **Layered SVG generation**: Generate a self-contained, editable layered SVG (`image/svg+xml`) alongside a flattened PNG preview on Gemini Nano Banana 3. See [Layered SVG generation](/docs/image-generation#svg-layering).

- **Hard mask-based editing**: Constrain edits to white pixels of a binary PNG mask while keeping unmasked pixels preserved on Gemini Nano Banana 3. See [Hard mask-based editing](/docs/image-generation#hard-mask-editing).

- **High-resolution output**: Built-in generation capabilities for 1K, 2K, and 4K visuals across Nano Banana models.

  - **Gemini Nano Banana 3** adds 8K resolution output.
  - **Gemini 3.1 Flash Image** adds the smaller 512px (0.5K) resolution (not supported on Gemini Nano Banana 3 or Gemini Nano Banana 2.1).

- **Advanced text rendering**: Generate legible, stylized text for infographics, menus, diagrams, and marketing assets.

- **Grounding with Google Search**: Use Google Search as a tool to verify facts and generate imagery based on real-time data (for example, current weather maps, stock charts, or recent events).

  - **Gemini Nano Banana 3, Gemini Nano Banana 2.1, and Gemini 3.1 Flash Image** add Google Image Search grounding alongside Web Search.

- **Thinking mode**: Use a reasoning process ("Thinking") for complex prompts. The model generates interim "thought images" (visible in the backend and not charged) to refine the composition before producing the final output.

- **Up to 14 reference images**: Mix up to 14 reference images to produce the final image.

- **New aspect ratios**: Gemini Nano Banana 3, Gemini Nano Banana 2.1, and Gemini 3.1 Flash Image add 1:4, 4:1, 1:8, and 8:1 [aspect ratios](/docs/image-generation#aspect-ratios-and-image-size).


### Native alpha transparency  {% id="native-alpha-transparency" %}

Available only on Gemini Nano Banana 3 (`gemini-nano-banana-3`) using the
`v1beta` API version (`http_options={"api_version": "v1beta"}` in Python or
`{ httpOptions: { apiVersion: "v1beta" } }` in JavaScript), use
`response_format.background` (with `"type": "image"`) to generate true RGBA PNG
images with an alpha channel, enforce an opaque background, or let the model
choose based on your prompt and input image.

The following table shows how `response_format.background` interacts with
`response_format.mime_type`:

| `response_format.background` | Behavior | Default MIME type (when `mime_type` is unset) | Allowed `response_format.mime_type` |
| :--- | :--- | :--- | :--- |
| `"auto"` (default) | Chooses a transparent or opaque background based on the prompt and input alpha channel | `image/png` (transparent) or `image/jpeg` (opaque) | `"image/png"`, `"image/jpeg"`, or unset |
| `"transparent"` | Forces a transparent RGBA PNG background | `image/png` | `"image/png"` or unset (`"image/jpeg"` returns `400 INVALID_ARGUMENT`) |
| `"opaque"` | Forces an opaque background, even when editing an RGBA input | `image/jpeg` | `"image/png"`, `"image/jpeg"`, or unset |

#### Generate a transparent RGBA asset  {% id="generate-transparent-asset" %}

Pass `"type": "image"` and `"background": "transparent"` in `response_format`.
Setting `mime_type` to `"image/png"` is optional. When `background` is
`"transparent"` and you omit `mime_type`, the API defaults to `image/png`.

{% tabs %}
  {% tab label="Python" %}
  ```python
  from google import genai
  import base64
  
  client = genai.Client(http_options={"api_version": "v1beta"})
  
  interaction = client.interactions.create(
      model="gemini-nano-banana-3",
      input="A brass steampunk compass game icon with crisp silhouette edges, zero white outline, zero outer glow, and zero drop shadow.",
      response_format={
          "type": "image",
          "background": "transparent",
          "mime_type": "image/png",
          "aspect_ratio": "1:1",
          "image_size": "2K",
      },
  )
  
  with open("compass_icon.png", "wb") as f:
      f.write(base64.b64decode(interaction.output_image.data))
  ```

  {% /tab %}

  {% tab label="JavaScript" %}
  ```javascript
  import { GoogleGenAI } from "@google/genai";
  import * as fs from "node:fs";
  
  async function main() {
    const ai = new GoogleGenAI({ httpOptions: { apiVersion: "v1beta" } });
  
    const interaction = await ai.interactions.create({
      model: "gemini-nano-banana-3",
      input: "A brass steampunk compass game icon with crisp silhouette edges, zero white outline, zero outer glow, and zero drop shadow.",
      response_format: {
        type: "image",
        background: "transparent",
        mime_type: "image/png",
        aspect_ratio: "1:1",
        image_size: "2K",
      },
    });
  
    if (interaction.output_image && interaction.output_image.data) {
      const buffer = Buffer.from(interaction.output_image.data, "base64");
      fs.writeFileSync("compass_icon.png", buffer);
    }
  }
  
  await main();
  ```

  {% /tab %}

  {% tab label="REST" %}
  ```bash
  curl -sS --max-time 300 -X POST \
    "https://generativelanguage.googleapis.com/v1beta/interactions" \
    -H "x-goog-api-key: $GEMINI_API_KEY" \
    -H "Content-Type: application/json" \
    -H "Api-Revision: 2026-05-20" \
    -d '{
      "model": "gemini-nano-banana-3",
      "input": [{
        "type": "text",
        "text": "A brass steampunk compass game icon with crisp silhouette edges, zero white outline, zero outer glow, and zero drop shadow."
      }],
      "response_format": {
        "type": "image",
        "background": "transparent",
        "mime_type": "image/png",
        "aspect_ratio": "1:1",
        "image_size": "2K"
      }
    }' -o compass_resp.json
  
  jq -r '[.steps[] | select(.type == "model_output") | .content[] | select(.type == "image")][0].data' \
    compass_resp.json | base64 -d > compass_icon.png
  ```

  {% /tab %}

{% /tabs %}

#### Edit an existing transparent PNG  {% id="edit-transparent-png" %}

When you pass an RGBA PNG in `input`, Gemini Nano Banana 3 preserves the alpha
channel across material, color, lighting, and style edits. To keep a transparent
output, set `"background": "transparent"`. To place the asset onto a new scene
background, set `"background": "opaque"`.

To iterate on an asset from an earlier interaction without re-uploading the
image, pass the previous interaction ID in `previous_interaction_id`.

{% tabs %}
  {% tab label="Python" %}
  ```python
  from google import genai
  import base64
  
  client = genai.Client(http_options={"api_version": "v1beta"})
  
  with open("compass_icon.png", "rb") as f:
      image_b64 = base64.b64encode(f.read()).decode("utf-8")
  
  interaction = client.interactions.create(
      model="gemini-nano-banana-3",
      input=[
          {"type": "image", "mime_type": "image/png", "data": image_b64},
          {
              "type": "text",
              "text": "Turn the brass into weathered verdigris copper. Keep the original silhouette and transparency intact.",
          },
      ],
      response_format={
          "type": "image",
          "background": "transparent",
          "mime_type": "image/png",
          "image_size": "2K",
      },
  )
  
  with open("compass_verdigris.png", "wb") as f:
      f.write(base64.b64decode(interaction.output_image.data))
  
  # For stateful follow-up edits, pass previous_interaction_id instead of re-uploading bytes:
  # followup = client.interactions.create(
  #     model="gemini-nano-banana-3",
  #     previous_interaction_id=interaction.id,
  #     input="Add subtle gold rivets around the bezel while keeping the transparent background.",
  #     response_format={"type": "image", "background": "transparent", "mime_type": "image/png", "image_size": "2K"},
  # )
  ```

  {% /tab %}

  {% tab label="JavaScript" %}
  ```javascript
  import { GoogleGenAI } from "@google/genai";
  import * as fs from "node:fs";
  
  async function main() {
    const ai = new GoogleGenAI({ httpOptions: { apiVersion: "v1beta" } });
    const imageB64 = fs.readFileSync("compass_icon.png", { encoding: "base64" });
  
    const interaction = await ai.interactions.create({
      model: "gemini-nano-banana-3",
      input: [
        { type: "image", mime_type: "image/png", data: imageB64 },
        {
          type: "text",
          text: "Turn the brass into weathered verdigris copper. Keep the original silhouette and transparency intact.",
        },
      ],
      response_format: {
        type: "image",
        background: "transparent",
        mime_type: "image/png",
        image_size: "2K",
      },
    });
  
    if (interaction.output_image && interaction.output_image.data) {
      const buffer = Buffer.from(interaction.output_image.data, "base64");
      fs.writeFileSync("compass_verdigris.png", buffer);
    }
  
    // For stateful follow-up edits, pass previous_interaction_id instead of re-uploading bytes:
    // const followup = await ai.interactions.create({
    //   model: "gemini-nano-banana-3",
    //   previous_interaction_id: interaction.id,
    //   input: "Add subtle gold rivets around the bezel while keeping the transparent background.",
    //   response_format: { type: "image", background: "transparent", mime_type: "image/png", image_size: "2K" },
    // });
  }
  
  await main();
  ```

  {% /tab %}

  {% tab label="REST" %}
  ```bash
  base64 < compass_icon.png | tr -d '\n' > compass.b64
  
  jq -n --rawfile img compass.b64 '{
    model: "gemini-nano-banana-3",
    input: [
      {type: "image", mime_type: "image/png", data: $img},
      {type: "text", text: "Turn the brass into weathered verdigris copper. Keep the original silhouette and transparency intact."}
    ],
    response_format: {
      type: "image",
      background: "transparent",
      mime_type: "image/png",
      image_size: "2K"
    }
  }' > edit_transparent_req.json
  
  curl -sS --max-time 300 -X POST \
    "https://generativelanguage.googleapis.com/v1beta/interactions" \
    -H "x-goog-api-key: $GEMINI_API_KEY" \
    -H "Content-Type: application/json" \
    -H "Api-Revision: 2026-05-20" \
    -d @edit_transparent_req.json \
    -o edit_transparent_resp.json
  
  jq -r '[.steps[] | select(.type == "model_output") | .content[] | select(.type == "image")][0].data' \
    edit_transparent_resp.json | base64 -d > compass_verdigris.png
  ```

  {% /tab %}

{% /tabs %}

![Generated transparent RGBA steampunk compass icon on a checkerboard background on the left, edited into weathered verdigris copper with the silhouette and alpha channel preserved on the right](https://www.gstatic.com/cloud-cms/904b8b223cfa08cd127ebe4f23b1f97f.png)#### Prompting tips for alpha transparency  {% id="transparency-prompting-tips" %}

Conflicting background cues in your prompt can reduce edge quality even when you
set `"background": "transparent"`:

* **Avoid mentioning `"checkerboard"`:** The model can paint gray-and-white
  squares into the RGB pixels.
* **Avoid `"white background"`, `"black background"`, or `"solid background"`:**
  Mixed instructions can leave light or dark fringes along the silhouette, even
  for light-colored subjects. Instead, describe only the subject and omit
  background descriptions (or write `"isolated on a transparent background"`
  with `"background": "transparent"` set in config).
* **Describe partial alpha for glass, smoke, and soft shadows:** Specify both
  the material and its alpha behavior (for example, `"a crystal goblet,
  semi-transparent in the alpha channel"`). Alpha stores coverage rather than
  refraction, so composite semi-transparent assets onto backgrounds with
  matching lighting.
* **Threshold empty pixels at `alpha < 16`:** Empty areas can contain trace
  pixels with alpha values between `1` and `5`. When computing tight bounding
  boxes or slicing sprite sheets, treat `alpha < 16` as empty.
* **Inspect minimum and maximum alpha values:** An opaque PNG can still use RGBA
  mode with `255` in every alpha pixel. Inspect the minimum and maximum alpha
  range rather than checking PNG color mode alone.

### Layer decomposition  {% id="layer-decomposition" %}

Available only on Gemini Nano Banana 3 (`gemini-nano-banana-3`) on `v1beta`,
layer decomposition splits an input image into 3 to 6 full-canvas raster PNG
layers in a single request:

* **Layer 0 (first returned image):** The inpainted background with foreground
  subjects removed and filled in.
* **Layers 1 to N:** Each foreground subject, prop, or graphic element isolated
  onto a full-canvas transparent RGBA PNG at its original canvas position and
  scale.

Stack Layer 0 at the bottom and Layers 1 to N above it to rebuild the scene,
animate parallax layers, or edit individual elements without affecting the rest
of the image.

{% callout type="caution" %}
  For layer decomposition, omit `response_format.background` or set it to
  `"auto"`. Setting `"background": "transparent"` forces transparency on every
  returned image, including the base background layer. Set
  `response_format.mime_type` to `"image/png"` so that Layer 0 also returns as PNG
  instead of JPEG. Complex multi-layer splits can take several minutes, so set a
  client timeout of 300 seconds or higher.

{% /callout %}

#### Decompose a poster or graphic layout  {% id="decompose-poster-layers" %}

Pass the source image in `input`, match its `aspect_ratio` in `response_format`,
name each layer explicitly, and use `"high"` thinking for tight spatial
registration. The response returns multiple `"type": "image"` blocks inside
`model_output` steps, so iterate through `steps` to save `layer_0.png` through
`layer_3.png` in z-order.

{% tabs %}
  {% tab label="Python" %}
  ```python
  from google import genai
  import base64
  
  client = genai.Client(http_options={"api_version": "v1beta"})
  
  with open("poster.png", "rb") as f:
      image_b64 = base64.b64encode(f.read()).decode("utf-8")
  
  interaction = client.interactions.create(
      model="gemini-nano-banana-3",
      input=[
          {"type": "image", "mime_type": "image/png", "data": image_b64},
          {
              "type": "text",
              "text": (
                  "Decompose this image into 4 separate full-canvas registered layers, "
                  "keeping every element at its EXACT original pixel coordinates and scale "
                  "(do not re-center, enlarge, or crop any layer): "
                  "(1) the clean, fully inpainted background with all foreground subjects and text removed, "
                  "(2) the vermilion torii gate isolated at its exact original position and size on a transparent background, "
                  "(3) the calico cat and stone lantern isolated at their exact original position and size on a transparent background, and "
                  "(4) the 'KYOTO' title lettering isolated at its exact original position and size on a transparent background."
              ),
          },
      ],
      generation_config={"thinking_level": "high"},
      response_format={
          "type": "image",
          "aspect_ratio": "3:4",
          "mime_type": "image/png",
          "image_size": "2K",
      },
  )
  
  layer_index = 0
  for step in interaction.steps:
      if step.type == "model_output":
          for content_block in step.content:
              if content_block.type == "image":
                  with open(f"layer_{layer_index}.png", "wb") as f:
                      f.write(base64.b64decode(content_block.data))
                  layer_index += 1
  ```

  {% /tab %}

  {% tab label="JavaScript" %}
  ```javascript
  import { GoogleGenAI } from "@google/genai";
  import * as fs from "node:fs";
  
  async function main() {
    const ai = new GoogleGenAI({ httpOptions: { apiVersion: "v1beta" } });
    const imageB64 = fs.readFileSync("poster.png", { encoding: "base64" });
  
    const interaction = await ai.interactions.create({
      model: "gemini-nano-banana-3",
      input: [
        { type: "image", mime_type: "image/png", data: imageB64 },
        {
          type: "text",
          text:
            "Decompose this image into 4 separate full-canvas registered layers, " +
            "keeping every element at its EXACT original pixel coordinates and scale " +
            "(do not re-center, enlarge, or crop any layer): " +
            "(1) the clean, fully inpainted background with all foreground subjects and text removed, " +
            "(2) the vermilion torii gate isolated at its exact original position and size on a transparent background, " +
            "(3) the calico cat and stone lantern isolated at their exact original position and size on a transparent background, and " +
            "(4) the 'KYOTO' title lettering isolated at its exact original position and size on a transparent background.",
        },
      ],
      generation_config: { thinking_level: "high" },
      response_format: {
        type: "image",
        aspect_ratio: "3:4",
        mime_type: "image/png",
        image_size: "2K",
      },
    });
  
    let layerIndex = 0;
    for (const step of interaction.steps) {
      if (step.type === "model_output") {
        for (const contentBlock of step.content || []) {
          if (contentBlock.type === "image" && contentBlock.data) {
            const buffer = Buffer.from(contentBlock.data, "base64");
            fs.writeFileSync(`layer_${layerIndex}.png`, buffer);
            layerIndex++;
          }
        }
      }
    }
  }
  
  await main();
  ```

  {% /tab %}

  {% tab label="REST" %}
  ```bash
  base64 < poster.png | tr -d '\n' > poster.b64
  
  jq -n --rawfile img poster.b64 '{
    model: "gemini-nano-banana-3",
    input: [
      {type: "image", mime_type: "image/png", data: $img},
      {type: "text", text: "Decompose this image into 4 separate full-canvas registered layers, keeping every element at its EXACT original pixel coordinates and scale (do not re-center, enlarge, or crop any layer): (1) the clean, fully inpainted background with all foreground subjects and text removed, (2) the vermilion torii gate isolated at its exact original position and size on a transparent background, (3) the calico cat and stone lantern isolated at their exact original position and size on a transparent background, and (4) the '\''KYOTO'\'' title lettering isolated at its exact original position and size on a transparent background."}
    ],
    generation_config: {
      thinking_level: "high"
    },
    response_format: {
      type: "image",
      aspect_ratio: "3:4",
      mime_type: "image/png",
      image_size: "2K"
    }
  }' > decompose_req.json
  
  curl -sS --max-time 300 -X POST \
    "https://generativelanguage.googleapis.com/v1beta/interactions" \
    -H "x-goog-api-key: $GEMINI_API_KEY" \
    -H "Content-Type: application/json" \
    -H "Api-Revision: 2026-05-20" \
    -d @decompose_req.json \
    -o decompose_resp.json
  
  # Save each layer in z-order (layer_0.png = opaque background)
  i=0
  jq -r '.steps[] | select(.type == "model_output") | .content[] | select(.type == "image") | .data' \
    decompose_resp.json | while read -r b64; do
    printf '%s' "$b64" | base64 -d > "layer_${i}.png"
    i=$((i + 1))
  done
  ```

  {% /tab %}

{% /tabs %}

![Kyoto travel poster decomposed into 4 full-canvas PNG layers: Layer 0 inpainted opaque RGB background, Layer 1 transparent RGBA torii gate midground, Layer 2 transparent RGBA sitting cat foreground, and Layer 3 transparent RGBA title lettering and frame](https://www.gstatic.com/cloud-cms/80f33f80eeab4e7f540b0c0d1b141a59.png)#### Decompose a product or studio scene  {% id="decompose-scene-layers" %}

For product photography or e-commerce scenes, split the hero product and props
onto separate transparent RGBA layers so you can swap backdrops or animate
parallax effects without re-rendering the product. Use `"medium"` thinking at
`"2K"` for faster turnaround on simpler 3-layer studio scenes.

{% tabs %}
  {% tab label="Python" %}
  ```python
  from google import genai
  import base64
  
  client = genai.Client(http_options={"api_version": "v1beta"})
  
  with open("product_scene.png", "rb") as f:
      image_b64 = base64.b64encode(f.read()).decode("utf-8")
  
  interaction = client.interactions.create(
      model="gemini-nano-banana-3",
      input=[
          {"type": "image", "mime_type": "image/png", "data": image_b64},
          {
              "type": "text",
              "text": (
                  "Decompose this studio photo into 3 separate full-canvas registered layers, "
                  "keeping every element at its exact original pixel coordinates and scale "
                  "(do not re-center, enlarge, or crop any layer): "
                  "(1) the clean, fully inpainted studio tabletop and backdrop with the mug and eucalyptus removed, "
                  "(2) the ceramic coffee mug with its soft contact shadow isolated on a transparent background, and "
                  "(3) the foreground eucalyptus sprig prop isolated on a transparent background."
              ),
          },
      ],
      generation_config={"thinking_level": "medium"},
      response_format={
          "type": "image",
          "aspect_ratio": "1:1",
          "mime_type": "image/png",
          "image_size": "2K",
      },
  )
  
  layer_index = 0
  for step in interaction.steps:
      if step.type == "model_output":
          for content_block in step.content:
              if content_block.type == "image":
                  with open(f"layer_{layer_index}.png", "wb") as f:
                      f.write(base64.b64decode(content_block.data))
                  layer_index += 1
  ```

  {% /tab %}

  {% tab label="JavaScript" %}
  ```javascript
  import { GoogleGenAI } from "@google/genai";
  import * as fs from "node:fs";
  
  async function main() {
    const ai = new GoogleGenAI({ httpOptions: { apiVersion: "v1beta" } });
    const imageB64 = fs.readFileSync("product_scene.png", { encoding: "base64" });
  
    const interaction = await ai.interactions.create({
      model: "gemini-nano-banana-3",
      input: [
        { type: "image", mime_type: "image/png", data: imageB64 },
        {
          type: "text",
          text:
            "Decompose this studio photo into 3 separate full-canvas registered layers, " +
            "keeping every element at its exact original pixel coordinates and scale " +
            "(do not re-center, enlarge, or crop any layer): " +
            "(1) the clean, fully inpainted studio tabletop and backdrop with the mug and eucalyptus removed, " +
            "(2) the ceramic coffee mug with its soft contact shadow isolated on a transparent background, and " +
            "(3) the foreground eucalyptus sprig prop isolated on a transparent background.",
        },
      ],
      generation_config: { thinking_level: "medium" },
      response_format: {
        type: "image",
        aspect_ratio: "1:1",
        mime_type: "image/png",
        image_size: "2K",
      },
    });
  
    let layerIndex = 0;
    for (const step of interaction.steps) {
      if (step.type === "model_output") {
        for (const contentBlock of step.content || []) {
          if (contentBlock.type === "image" && contentBlock.data) {
            const buffer = Buffer.from(contentBlock.data, "base64");
            fs.writeFileSync(`layer_${layerIndex}.png`, buffer);
            layerIndex++;
          }
        }
      }
    }
  }
  
  await main();
  ```

  {% /tab %}

  {% tab label="REST" %}
  ```bash
  base64 < product_scene.png | tr -d '\n' > product_scene.b64
  
  jq -n --rawfile img product_scene.b64 '{
    model: "gemini-nano-banana-3",
    input: [
      {type: "image", mime_type: "image/png", data: $img},
      {type: "text", text: "Decompose this studio photo into 3 separate full-canvas registered layers, keeping every element at its exact original pixel coordinates and scale (do not re-center, enlarge, or crop any layer): (1) the clean, fully inpainted studio tabletop and backdrop with the mug and eucalyptus removed, (2) the ceramic coffee mug with its soft contact shadow isolated on a transparent background, and (3) the foreground eucalyptus sprig prop isolated on a transparent background."}
    ],
    generation_config: {
      thinking_level: "medium"
    },
    response_format: {
      type: "image",
      aspect_ratio: "1:1",
      mime_type: "image/png",
      image_size: "2K"
    }
  }' > decompose_scene_req.json
  
  curl -sS --max-time 300 -X POST \
    "https://generativelanguage.googleapis.com/v1beta/interactions" \
    -H "x-goog-api-key: $GEMINI_API_KEY" \
    -H "Content-Type: application/json" \
    -H "Api-Revision: 2026-05-20" \
    -d @decompose_scene_req.json \
    -o decompose_scene_resp.json
  
  # Save each layer in z-order (layer_0.png = opaque studio backdrop)
  i=0
  jq -r '.steps[] | select(.type == "model_output") | .content[] | select(.type == "image") | .data' \
    decompose_scene_resp.json | while read -r b64; do
    printf '%s' "$b64" | base64 -d > "layer_${i}.png"
    i=$((i + 1))
  done
  ```

  {% /tab %}

{% /tabs %}

#### Re-composite and swap a single layer  {% id="recomposite-layers" %}

After decomposing a scene into layers, edit only `layer_0.png` (the background)
while keeping foreground product and prop layers untouched, and then
alpha-composite the layers back in z-order.

{% tabs %}
  {% tab label="Python" %}
  ```python
  import base64
  from google import genai
  from PIL import Image
  
  client = genai.Client(http_options={"api_version": "v1beta"})
  
  with open("layer_0.png", "rb") as f:
      bg_b64 = base64.b64encode(f.read()).decode("utf-8")
  
  # Edit only the background layer while keeping the camera angle and horizon line
  interaction = client.interactions.create(
      model="gemini-nano-banana-3",
      input=[
          {"type": "image", "mime_type": "image/png", "data": bg_b64},
          {
              "type": "text",
              "text": (
                  "Replace the studio tabletop and backdrop with a warm sunlit travertine "
                  "marble counter and soft morning window light. Keep the camera angle "
                  "and tabletop horizon line identical."
              ),
          },
      ],
      response_format={
          "type": "image",
          "background": "opaque",
          "mime_type": "image/png",
          "aspect_ratio": "1:1",
          "image_size": "2K",
      },
  )
  
  with open("layer_0_marble.png", "wb") as f:
      f.write(base64.b64decode(interaction.output_image.data))
  
  # Re-composite the untouched foreground RGBA layers over the new background in z-order
  canvas = Image.open("layer_0_marble.png").convert("RGBA")
  for layer_path in ["layer_1.png", "layer_2.png"]:
      layer = Image.open(layer_path).convert("RGBA")
      if layer.size != canvas.size:
          layer = layer.resize(canvas.size, Image.Resampling.LANCZOS)
      canvas = Image.alpha_composite(canvas, layer)
  
  canvas.save("recomposited_scene.png")
  ```

  {% /tab %}

  {% tab label="JavaScript" %}
  ```javascript
  import { GoogleGenAI } from "@google/genai";
  import * as fs from "node:fs";
  import sharp from "sharp";
  
  async function main() {
    const ai = new GoogleGenAI({ httpOptions: { apiVersion: "v1beta" } });
    const bgB64 = fs.readFileSync("layer_0.png", { encoding: "base64" });
  
    // Edit only the background layer while keeping the camera angle and horizon line
    const interaction = await ai.interactions.create({
      model: "gemini-nano-banana-3",
      input: [
        { type: "image", mime_type: "image/png", data: bgB64 },
        {
          type: "text",
          text: "Replace the studio tabletop and backdrop with a warm sunlit travertine marble counter and soft morning window light. Keep the camera angle and tabletop horizon line identical.",
        },
      ],
      response_format: {
        type: "image",
        background: "opaque",
        mime_type: "image/png",
        aspect_ratio: "1:1",
        image_size: "2K",
      },
    });
  
    if (interaction.output_image && interaction.output_image.data) {
      const bgBuffer = Buffer.from(interaction.output_image.data, "base64");
      fs.writeFileSync("layer_0_marble.png", bgBuffer);
  
      // Re-composite the untouched foreground RGBA layers over the new background in z-order
      const base = sharp(bgBuffer);
      const { width, height } = await base.metadata();
      const overlays = await Promise.all(
        ["layer_1.png", "layer_2.png"].map(async (layerPath) => ({
          input: await sharp(layerPath).resize(width, height).toBuffer(),
        }))
      );
  
      await base.composite(overlays).png().toFile("recomposited_scene.png");
    }
  }
  
  await main();
  ```

  {% /tab %}

  {% tab label="REST" %}
  ```bash
  base64 < layer_0.png | tr -d '\n' > layer_0.b64
  
  jq -n --rawfile img layer_0.b64 '{
    model: "gemini-nano-banana-3",
    input: [
      {type: "image", mime_type: "image/png", data: $img},
      {type: "text", text: "Replace the studio tabletop and backdrop with a warm sunlit travertine marble counter and soft morning window light. Keep the camera angle and tabletop horizon line identical."}
    ],
    response_format: {
      type: "image",
      background: "opaque",
      mime_type: "image/png",
      aspect_ratio: "1:1",
      image_size: "2K"
    }
  }' > edit_bg_req.json
  
  curl -sS --max-time 300 -X POST \
    "https://generativelanguage.googleapis.com/v1beta/interactions" \
    -H "x-goog-api-key: $GEMINI_API_KEY" \
    -H "Content-Type: application/json" \
    -H "Api-Revision: 2026-05-20" \
    -d @edit_bg_req.json \
    -o edit_bg_resp.json
  
  jq -r '[.steps[] | select(.type == "model_output") | .content[] | select(.type == "image")][0].data' \
    edit_bg_resp.json | base64 -d > layer_0_marble.png
  
  # Composite untouched foreground RGBA layers over the edited background (requires ImageMagick)
  magick layer_0_marble.png layer_1.png -composite layer_2.png -composite recomposited_scene.png
  ```

  {% /tab %}

{% /tabs %}

#### Layer compositing tips  {% id="layer-compositing-tips" %}

* **Match the source `aspect_ratio` to prevent drift:** Pass the input image's
  exact `aspect_ratio`, use `"high"` thinking for dense layouts, and explicitly
  instruct the model not to re-center, enlarge, or crop foreground layers.
* **Name foreground groups explicitly:** Listing the elements to separate (for
  example, background, main character, midground prop, and title lettering)
  produces cleaner boundaries than asking the model to `"split into layers"`.
* **Preserve untouched background pixels:** The model regenerates Layer 0 across
  the whole frame, so untouched pixels outside removed objects can shift. If
  untouched areas must stay byte-exact, keep the original image and blend
  Layer 0 only inside a dilated mask of the foreground layers.
* **Render editable text separately:** Layer decomposition outputs raster PNG
  images, not editable vector graphics. For editable typography, ask the model
  to omit text from foreground layers and render HTML or vector text between
  layers.
* **Tune latency with `thinking_level`:** Prototype with `"minimal"` or `"medium"`
  at `"2K"`, and then increase `thinking_level` to `"high"` when dense layouts
  or complex occlusions require deeper spatial planning.

### Object segmentation  {% id="object-segmentation" %}

Available only on Gemini Nano Banana 3 (`gemini-nano-banana-3`) on `v1beta`,
object segmentation extracts one or more subjects from a scene onto clean
transparent RGBA PNGs while preserving fine edges such as hair, fur, foliage,
and glass.

#### Extract a single object  {% id="segment-single-object" %}

Pair a specific target description with `"background": "transparent"` to output
a transparent RGBA PNG cutout. Specify whether you want canvas-aligned placement
(for re-compositing onto the original image) or a centered standalone cutout
(for product catalogs, stickers, or UI icons).

{% tabs %}
  {% tab label="Python" %}
  ```python
  from google import genai
  import base64
  
  client = genai.Client(http_options={"api_version": "v1beta"})
  
  with open("scene.jpg", "rb") as f:
      image_b64 = base64.b64encode(f.read()).decode("utf-8")
  
  interaction = client.interactions.create(
      model="gemini-nano-banana-3",
      input=[
          {"type": "image", "mime_type": "image/jpeg", "data": image_b64},
          {
              "type": "text",
              "text": (
                  "Segment and extract only the red espresso machine onto a transparent background. "
                  "Keep the object at its original canvas position, scale, lighting, and edge detail. "
                  "Remove all other objects, shadows on the counter, and background."
              ),
          },
      ],
      response_format={
          "type": "image",
          "background": "transparent",
          "mime_type": "image/png",
          "image_size": "2K",
      },
  )
  
  with open("espresso_machine.png", "wb") as f:
      f.write(base64.b64decode(interaction.output_image.data))
  ```

  {% /tab %}

  {% tab label="JavaScript" %}
  ```javascript
  import { GoogleGenAI } from "@google/genai";
  import * as fs from "node:fs";
  
  async function main() {
    const ai = new GoogleGenAI({ httpOptions: { apiVersion: "v1beta" } });
    const imageB64 = fs.readFileSync("scene.jpg", { encoding: "base64" });
  
    const interaction = await ai.interactions.create({
      model: "gemini-nano-banana-3",
      input: [
        { type: "image", mime_type: "image/jpeg", data: imageB64 },
        {
          type: "text",
          text: "Segment and extract only the red espresso machine onto a transparent background. Keep the object at its original canvas position, scale, lighting, and edge detail. Remove all other objects, shadows on the counter, and background.",
        },
      ],
      response_format: {
        type: "image",
        background: "transparent",
        mime_type: "image/png",
        image_size: "2K",
      },
    });
  
    if (interaction.output_image && interaction.output_image.data) {
      const buffer = Buffer.from(interaction.output_image.data, "base64");
      fs.writeFileSync("espresso_machine.png", buffer);
    }
  }
  
  await main();
  ```

  {% /tab %}

  {% tab label="REST" %}
  ```bash
  base64 < scene.jpg | tr -d '\n' > scene.b64
  
  jq -n --rawfile img scene.b64 '{
    model: "gemini-nano-banana-3",
    input: [
      {type: "image", mime_type: "image/jpeg", data: $img},
      {type: "text", text: "Segment and extract only the red espresso machine onto a transparent background. Keep the object at its original canvas position, scale, lighting, and edge detail. Remove all other objects, shadows on the counter, and background."}
    ],
    response_format: {
      type: "image",
      background: "transparent",
      mime_type: "image/png",
      image_size: "2K"
    }
  }' > segment_single_req.json
  
  curl -sS --max-time 300 -X POST \
    "https://generativelanguage.googleapis.com/v1beta/interactions" \
    -H "x-goog-api-key: $GEMINI_API_KEY" \
    -H "Content-Type: application/json" \
    -H "Api-Revision: 2026-05-20" \
    -d @segment_single_req.json \
    -o segment_single_resp.json
  
  jq -r '[.steps[] | select(.type == "model_output") | .content[] | select(.type == "image")][0].data' \
    segment_single_resp.json | base64 -d > espresso_machine.png
  ```

  {% /tab %}

{% /tabs %}

![Kitchen counter photo on the left and the extracted red espresso machine isolated onto a transparent checkerboard RGBA PNG at its original canvas position on the right](https://www.gstatic.com/cloud-cms/5f904590ec338c0a7b97d4628a474557.png)For a standalone catalog or icon cutout instead of in-place compositing, replace
the placement instruction with `"Center the isolated object on the canvas with
even transparent margins and preserve all fine details."`

#### Extract multiple objects in one call  {% id="segment-multiple-objects" %}

Request one transparent cutout per target object in a single call. Setting
`"background": "transparent"` applies to every image returned in that response.

{% tabs %}
  {% tab label="Python" %}
  ```python
  from google import genai
  import base64
  
  client = genai.Client(http_options={"api_version": "v1beta"})
  
  with open("living_room.jpg", "rb") as f:
      image_b64 = base64.b64encode(f.read()).decode("utf-8")
  
  interaction = client.interactions.create(
      model="gemini-nano-banana-3",
      input=[
          {"type": "image", "mime_type": "image/jpeg", "data": image_b64},
          {
              "type": "text",
              "text": (
                  "Extract 3 separate full-canvas transparent cutouts from this image, returning "
                  "one image per object in order: (1) the mustard velvet armchair, (2) the ceramic "
                  "floor lamp on the right, and (3) the potted monstera plant. Keep each object at "
                  "its original position and scale on a transparent background."
              ),
          },
      ],
      generation_config={"thinking_level": "high"},
      response_format={
          "type": "image",
          "background": "transparent",
          "mime_type": "image/png",
          "image_size": "2K",
      },
  )
  
  object_index = 0
  for step in interaction.steps:
      if step.type == "model_output":
          for content_block in step.content:
              if content_block.type == "image":
                  with open(f"object_{object_index}.png", "wb") as f:
                      f.write(base64.b64decode(content_block.data))
                  object_index += 1
  ```

  {% /tab %}

  {% tab label="JavaScript" %}
  ```javascript
  import { GoogleGenAI } from "@google/genai";
  import * as fs from "node:fs";
  
  async function main() {
    const ai = new GoogleGenAI({ httpOptions: { apiVersion: "v1beta" } });
    const imageB64 = fs.readFileSync("living_room.jpg", { encoding: "base64" });
  
    const interaction = await ai.interactions.create({
      model: "gemini-nano-banana-3",
      input: [
        { type: "image", mime_type: "image/jpeg", data: imageB64 },
        {
          type: "text",
          text: "Extract 3 separate full-canvas transparent cutouts from this image, returning one image per object in order: (1) the mustard velvet armchair, (2) the ceramic floor lamp on the right, and (3) the potted monstera plant. Keep each object at its original position and scale on a transparent background.",
        },
      ],
      generation_config: { thinking_level: "high" },
      response_format: {
        type: "image",
        background: "transparent",
        mime_type: "image/png",
        image_size: "2K",
      },
    });
  
    let objectIndex = 0;
    for (const step of interaction.steps) {
      if (step.type === "model_output") {
        for (const contentBlock of step.content || []) {
          if (contentBlock.type === "image" && contentBlock.data) {
            const buffer = Buffer.from(contentBlock.data, "base64");
            fs.writeFileSync(`object_${objectIndex}.png`, buffer);
            objectIndex++;
          }
        }
      }
    }
  }
  
  await main();
  ```

  {% /tab %}

  {% tab label="REST" %}
  ```bash
  base64 < living_room.jpg | tr -d '\n' > room.b64
  
  jq -n --rawfile img room.b64 '{
    model: "gemini-nano-banana-3",
    input: [
      {type: "image", mime_type: "image/jpeg", data: $img},
      {type: "text", text: "Extract 3 separate full-canvas transparent cutouts from this image, returning one image per object in order: (1) the mustard velvet armchair, (2) the ceramic floor lamp on the right, and (3) the potted monstera plant. Keep each object at its original position and scale on a transparent background."}
    ],
    generation_config: {
      thinking_level: "high"
    },
    response_format: {
      type: "image",
      background: "transparent",
      mime_type: "image/png",
      image_size: "2K"
    }
  }' > segment_multi_req.json
  
  curl -sS --max-time 300 -X POST \
    "https://generativelanguage.googleapis.com/v1beta/interactions" \
    -H "x-goog-api-key: $GEMINI_API_KEY" \
    -H "Content-Type: application/json" \
    -H "Api-Revision: 2026-05-20" \
    -d @segment_multi_req.json \
    -o segment_multi_resp.json
  
  i=0
  jq -r '.steps[] | select(.type == "model_output") | .content[] | select(.type == "image") | .data' \
    segment_multi_resp.json | while read -r b64; do
    printf '%s' "$b64" | base64 -d > "object_${i}.png"
    i=$((i + 1))
  done
  ```

  {% /tab %}

{% /tabs %}

![Living room scene on the left and 3 full-canvas transparent RGBA cutouts returned in a single API call on the right: mustard velvet armchair, ceramic floor lamp, and potted monstera plant](https://www.gstatic.com/cloud-cms/3e02f68c1251cb7a32708fa8c00549ec.png)#### Disambiguate crowded scenes with visual markup  {% id="segment-visual-markup" %}

When a scene contains similar objects (such as shelves of bottles or a row of
chairs), text descriptions alone can select the wrong item. To isolate a
specific object:

1. Draw a bold red box, circle, or arrow around the target on a copy of the
   image.
2. Send both the clean original (Image 1) and the annotated copy (Image 2).
3. Ask the model to extract the marked object from Image 1 without the markup.

{% tabs %}
  {% tab label="Python" %}
  ```python
  from google import genai
  import base64
  
  client = genai.Client(http_options={"api_version": "v1beta"})
  
  with open("shelf_clean.png", "rb") as f:
      clean_b64 = base64.b64encode(f.read()).decode("utf-8")
  with open("shelf_marked.png", "rb") as f:
      marked_b64 = base64.b64encode(f.read()).decode("utf-8")
  
  interaction = client.interactions.create(
      model="gemini-nano-banana-3",
      input=[
          {"type": "image", "mime_type": "image/png", "data": clean_b64},
          {"type": "image", "mime_type": "image/png", "data": marked_b64},
          {
              "type": "text",
              "text": (
                  "Image 1 is the clean original photo. Image 2 has a red box around one specific "
                  "bottle. Extract ONLY the bottle indicated by the red box from Image 1 onto a "
                  "transparent background, keeping its original canvas position, scale, and glass "
                  "highlights. Do not include the red box or any neighboring objects."
              ),
          },
      ],
      response_format={
          "type": "image",
          "background": "transparent",
          "mime_type": "image/png",
          "image_size": "2K",
      },
  )
  
  with open("selected_bottle.png", "wb") as f:
      f.write(base64.b64decode(interaction.output_image.data))
  ```

  {% /tab %}

  {% tab label="JavaScript" %}
  ```javascript
  import { GoogleGenAI } from "@google/genai";
  import * as fs from "node:fs";
  
  async function main() {
    const ai = new GoogleGenAI({ httpOptions: { apiVersion: "v1beta" } });
    const cleanB64 = fs.readFileSync("shelf_clean.png", { encoding: "base64" });
    const markedB64 = fs.readFileSync("shelf_marked.png", { encoding: "base64" });
  
    const interaction = await ai.interactions.create({
      model: "gemini-nano-banana-3",
      input: [
        { type: "image", mime_type: "image/png", data: cleanB64 },
        { type: "image", mime_type: "image/png", data: markedB64 },
        {
          type: "text",
          text: "Image 1 is the clean original photo. Image 2 has a red box around one specific bottle. Extract ONLY the bottle indicated by the red box from Image 1 onto a transparent background, keeping its original canvas position, scale, and glass highlights. Do not include the red box or any neighboring objects.",
        },
      ],
      response_format: {
        type: "image",
        background: "transparent",
        mime_type: "image/png",
        image_size: "2K",
      },
    });
  
    if (interaction.output_image && interaction.output_image.data) {
      const buffer = Buffer.from(interaction.output_image.data, "base64");
      fs.writeFileSync("selected_bottle.png", buffer);
    }
  }
  
  await main();
  ```

  {% /tab %}

  {% tab label="REST" %}
  ```bash
  base64 < shelf_clean.png | tr -d '\n' > shelf_clean.b64
  base64 < shelf_marked.png | tr -d '\n' > shelf_marked.b64
  
  jq -n \
    --rawfile clean shelf_clean.b64 \
    --rawfile marked shelf_marked.b64 '{
    model: "gemini-nano-banana-3",
    input: [
      {type: "image", mime_type: "image/png", data: $clean},
      {type: "image", mime_type: "image/png", data: $marked},
      {type: "text", text: "Image 1 is the clean original photo. Image 2 has a red box around one specific bottle. Extract ONLY the bottle indicated by the red box from Image 1 onto a transparent background, keeping its original canvas position, scale, and glass highlights. Do not include the red box or any neighboring objects."}
    ],
    response_format: {
      type: "image",
      background: "transparent",
      mime_type: "image/png",
      image_size: "2K"
    }
  }' > segment_markup_req.json
  
  curl -sS --max-time 300 -X POST \
    "https://generativelanguage.googleapis.com/v1beta/interactions" \
    -H "x-goog-api-key: $GEMINI_API_KEY" \
    -H "Content-Type: application/json" \
    -H "Api-Revision: 2026-05-20" \
    -d @segment_markup_req.json \
    -o segment_markup_resp.json
  
  jq -r '[.steps[] | select(.type == "model_output") | .content[] | select(.type == "image")][0].data' \
    segment_markup_resp.json | base64 -d > selected_bottle.png
  ```

  {% /tab %}

{% /tabs %}

![Clean shelf photo with five bottles plus a copy annotated with a red box around the center clear glass bottle, producing a transparent RGBA cutout of only the selected bottle without any red markup](https://www.gstatic.com/cloud-cms/3a26a3b88d5d8ea3c2b0beb7fe5026c0.png)Passing the clean original as Image 1 prevents red pixels from bleeding onto the
extracted object's edges.

### Promptable dense visual perception  {% id="promptable-dense-visual-perception" %}

Available only on Gemini Nano Banana 3 (`gemini-nano-banana-3`) on `v1beta`,
promptable dense visual perception generates pixel-aligned RGB maps for dense
instance segmentation, monocular metric depth, and camera-space 3D surface
normals from one input image. Request lossless PNG output
(`"mime_type": "image/png"`) to avoid JPEG compression artifacts. Each output
decodes deterministically into binary masks, physical distances in meters, or
unit 3D normal vectors. Unlike fixed vision models, natural-language prompts
steer how the model interprets ambiguous 3D geometry.

#### Instance segmentation  {% id="instance-segmentation" %}

Segment hundreds of densely packed, repeating objects with sharp flat-color
boundaries in one call. Use `"high"` thinking for crowded scenes.

{% tabs %}
  {% tab label="Python" %}
  ```python
  import base64
  from google import genai
  
  client = genai.Client(http_options={"api_version": "v1beta"})
  
  with open("corn_kernels.png", "rb") as f:
      image_b64 = base64.b64encode(f.read()).decode("utf-8")
  
  interaction = client.interactions.create(
      model="gemini-nano-banana-3",
      input=[
          {"type": "image", "mime_type": "image/png", "data": image_b64},
          {
              "type": "text",
              "text": (
                  "Segment each corn kernel in a distinct solid color, the other "
                  "pixels will be solid black. No gradients, no borders, just solid colors."
              ),
          },
      ],
      generation_config={"thinking_level": "high"},
      response_format={
          "type": "image",
          "mime_type": "image/png",
          "image_size": "2K",
      },
  )
  
  with open("corn_masks.png", "wb") as f:
      f.write(base64.b64decode(interaction.output_image.data))
  ```

  {% /tab %}

  {% tab label="JavaScript" %}
  ```javascript
  import { GoogleGenAI } from "@google/genai";
  import * as fs from "node:fs";
  
  async function main() {
    const ai = new GoogleGenAI({ httpOptions: { apiVersion: "v1beta" } });
    const imageB64 = fs.readFileSync("corn_kernels.png", { encoding: "base64" });
  
    const interaction = await ai.interactions.create({
      model: "gemini-nano-banana-3",
      input: [
        { type: "image", mime_type: "image/png", data: imageB64 },
        {
          type: "text",
          text: "Segment each corn kernel in a distinct solid color, the other pixels will be solid black. No gradients, no borders, just solid colors.",
        },
      ],
      generation_config: { thinking_level: "high" },
      response_format: {
        type: "image",
        mime_type: "image/png",
        image_size: "2K",
      },
    });
  
    if (interaction.output_image && interaction.output_image.data) {
      const buffer = Buffer.from(interaction.output_image.data, "base64");
      fs.writeFileSync("corn_masks.png", buffer);
    }
  }
  
  await main();
  ```

  {% /tab %}

  {% tab label="REST" %}
  ```bash
  base64 < corn_kernels.png | tr -d '\n' > corn_kernels.b64
  
  jq -n --rawfile img corn_kernels.b64 '{
    model: "gemini-nano-banana-3",
    input: [
      {type: "image", mime_type: "image/png", data: $img},
      {type: "text", text: "Segment each corn kernel in a distinct solid color, the other pixels will be solid black. No gradients, no borders, just solid colors."}
    ],
    generation_config: {
      thinking_level: "high"
    },
    response_format: {
      type: "image",
      mime_type: "image/png",
      image_size: "2K"
    }
  }' > seg_scale_req.json
  
  curl -sS --max-time 300 -X POST \
    "https://generativelanguage.googleapis.com/v1beta/interactions" \
    -H "x-goog-api-key: $GEMINI_API_KEY" \
    -H "Content-Type: application/json" \
    -H "Api-Revision: 2026-05-20" \
    -d @seg_scale_req.json \
    -o seg_scale_resp.json
  
  jq -r '[.steps[] | select(.type == "model_output") | .content[] | select(.type == "image")][0].data' \
    seg_scale_resp.json | base64 -d > corn_masks.png
  ```

  {% /tab %}

{% /tabs %}

![Overhead photo of yellow sweet corn cobs on the left and hundreds of individual corn kernels segmented into distinct flat solid colors on a black background on the right](https://www.gstatic.com/cloud-cms/bdf33d3080045c44237fc6077191c8b2.png)#### Monocular metric depth estimation  {% id="monocular-metric-depth" %}

Encode physical distance in meters along a continuous rainbow gradient from
black (0 m) to white (infinity).

{% tabs %}
  {% tab label="Python" %}
  ```python
  import base64
  from google import genai
  
  client = genai.Client(http_options={"api_version": "v1beta"})
  
  with open("window_glass.png", "rb") as f:
      image_b64 = base64.b64encode(f.read()).decode("utf-8")
  
  prompt = (
      "Produce a metric depth map of this image using a continuous rainbow "
      "gradient: black at 0m, dark red at 0.38m, red at 0.80m, orange at 1.28m, "
      "yellow at 1.83m, yellow-green at 2.47m, green at 3.23m, aquamarine at "
      "4.14m, cyan at 5.28m, sky blue at 6.73m, blue at 8.71m, violet at 11.6m, "
      "magenta at 16.5m, pink at 27.4m, pale pink at 50m, and white at infinity. "
      "Blend depth smoothly without original colors, textures, or shadows. "
      "For transparent surfaces like glass, ignore them and predict the depth "
      "of the scene behind them."
  )
  
  interaction = client.interactions.create(
      model="gemini-nano-banana-3",
      input=[
          {"type": "image", "mime_type": "image/png", "data": image_b64},
          {"type": "text", "text": prompt},
      ],
      generation_config={"thinking_level": "high"},
      response_format={
          "type": "image",
          "mime_type": "image/png",
          "image_size": "2K",
      },
  )
  
  with open("depth_through_glass.png", "wb") as f:
      f.write(base64.b64decode(interaction.output_image.data))
  ```

  {% /tab %}

  {% tab label="JavaScript" %}
  ```javascript
  import { GoogleGenAI } from "@google/genai";
  import * as fs from "node:fs";
  
  async function main() {
    const ai = new GoogleGenAI({ httpOptions: { apiVersion: "v1beta" } });
    const imageB64 = fs.readFileSync("window_glass.png", { encoding: "base64" });
  
    const prompt =
      "Produce a metric depth map of this image using a continuous rainbow gradient: black at 0m, dark red at 0.38m, red at 0.80m, orange at 1.28m, yellow at 1.83m, yellow-green at 2.47m, green at 3.23m, aquamarine at 4.14m, cyan at 5.28m, sky blue at 6.73m, blue at 8.71m, violet at 11.6m, magenta at 16.5m, pink at 27.4m, pale pink at 50m, and white at infinity. Blend depth smoothly without original colors, textures, or shadows. For transparent surfaces like glass, ignore them and predict the depth of the scene behind them.";
  
    const interaction = await ai.interactions.create({
      model: "gemini-nano-banana-3",
      input: [
        { type: "image", mime_type: "image/png", data: imageB64 },
        { type: "text", text: prompt },
      ],
      generation_config: { thinking_level: "high" },
      response_format: {
        type: "image",
        mime_type: "image/png",
        image_size: "2K",
      },
    });
  
    if (interaction.output_image && interaction.output_image.data) {
      const buffer = Buffer.from(interaction.output_image.data, "base64");
      fs.writeFileSync("depth_through_glass.png", buffer);
    }
  }
  
  await main();
  ```

  {% /tab %}

  {% tab label="REST" %}
  ```bash
  base64 < window_glass.png | tr -d '\n' > window_glass.b64
  
  jq -n --rawfile img window_glass.b64 '{
    model: "gemini-nano-banana-3",
    input: [
      {type: "image", mime_type: "image/png", data: $img},
      {type: "text", text: "Produce a metric depth map of this image using a continuous rainbow gradient: black at 0m, dark red at 0.38m, red at 0.80m, orange at 1.28m, yellow at 1.83m, yellow-green at 2.47m, green at 3.23m, aquamarine at 4.14m, cyan at 5.28m, sky blue at 6.73m, blue at 8.71m, violet at 11.6m, magenta at 16.5m, pink at 27.4m, pale pink at 50m, and white at infinity. Blend depth smoothly without original colors, textures, or shadows. For transparent surfaces like glass, ignore them and predict the depth of the scene behind them."}
    ],
    generation_config: {
      thinking_level: "high"
    },
    response_format: {
      type: "image",
      mime_type: "image/png",
      image_size: "2K"
    }
  }' > depth_req.json
  
  curl -sS --max-time 300 -X POST \
    "https://generativelanguage.googleapis.com/v1beta/interactions" \
    -H "x-goog-api-key: $GEMINI_API_KEY" \
    -H "Content-Type: application/json" \
    -H "Api-Revision: 2026-05-20" \
    -d @depth_req.json \
    -o depth_resp.json
  
  jq -r '[.steps[] | select(.type == "model_output") | .content[] | select(.type == "image")][0].data' \
    depth_resp.json | base64 -d > depth_through_glass.png
  ```

  {% /tab %}

{% /tabs %}

![Hotel room sliding glass window input on the left, through-glass metric depth showing the outdoor deck and river in the center, and first-surface metric depth stopping at the glass plane on the right](https://www.gstatic.com/cloud-cms/be397233dcb21ae5c73856e73cf17a67.png)To measure depth on the glass surface itself instead of the scene behind it
(shown on the right), replace the final sentence with `"For transparent surfaces
like glass, treat the glass as opaque and predict the depth of the glass surface
itself, ignoring what is behind it."`

#### Camera-space 3D surface normals  {% id="surface-normals" %}

Predict pixel-aligned 3D surface normals mapped into RGB channels.

{% tabs %}
  {% tab label="Python" %}
  ```python
  import base64
  from google import genai
  
  client = genai.Client(http_options={"api_version": "v1beta"})
  
  with open("damaged_photo.png", "rb") as f:
      image_b64 = base64.b64encode(f.read()).decode("utf-8")
  
  prompt = (
      "Generate a camera-space 3D surface normal map aligned 1:1 with every "
      "pixel of this image (+x right, +y up, +z toward viewer; "
      "R = (1 - nx)/2 * 255, G = (1 + ny)/2 * 255, B = (1 + nz)/2 * 255): "
      "camera-facing (+Z) is light blue (128, 128, 255), left-facing (-X) is "
      "pinkish red (255, 128, 128), right-facing (+X) is teal (0, 128, 128), "
      "upward-facing (+Y) is light green (128, 255, 128), downward-facing (-Y) "
      "is purple (128, 0, 128), tilted up+camera is pale cyan (128, 218, 218), "
      "tilted left+camera is orchid pink (218, 128, 218), and tilted "
      "right+camera is medium blue (37, 128, 218), blending smoothly across "
      "curves while stripping away all lighting, shadows, and textures. "
      "Ignore the paper cracks and creases, and predict the 3D surface normals "
      "of the person depicted in the photograph."
  )
  
  interaction = client.interactions.create(
      model="gemini-nano-banana-3",
      input=[
          {"type": "image", "mime_type": "image/png", "data": image_b64},
          {"type": "text", "text": prompt},
      ],
      generation_config={"thinking_level": "high"},
      response_format={
          "type": "image",
          "mime_type": "image/png",
          "image_size": "2K",
      },
  )
  
  with open("normals_portrait.png", "wb") as f:
      f.write(base64.b64decode(interaction.output_image.data))
  ```

  {% /tab %}

  {% tab label="JavaScript" %}
  ```javascript
  import { GoogleGenAI } from "@google/genai";
  import * as fs from "node:fs";
  
  async function main() {
    const ai = new GoogleGenAI({ httpOptions: { apiVersion: "v1beta" } });
    const imageB64 = fs.readFileSync("damaged_photo.png", { encoding: "base64" });
  
    const prompt =
      "Generate a camera-space 3D surface normal map aligned 1:1 with every pixel of this image (+x right, +y up, +z toward viewer; R = (1 - nx)/2 * 255, G = (1 + ny)/2 * 255, B = (1 + nz)/2 * 255): camera-facing (+Z) is light blue (128, 128, 255), left-facing (-X) is pinkish red (255, 128, 128), right-facing (+X) is teal (0, 128, 128), upward-facing (+Y) is light green (128, 255, 128), downward-facing (-Y) is purple (128, 0, 128), tilted up+camera is pale cyan (128, 218, 218), tilted left+camera is orchid pink (218, 128, 218), and tilted right+camera is medium blue (37, 128, 218), blending smoothly across curves while stripping away all lighting, shadows, and textures. Ignore the paper cracks and creases, and predict the 3D surface normals of the person depicted in the photograph.";
  
    const interaction = await ai.interactions.create({
      model: "gemini-nano-banana-3",
      input: [
        { type: "image", mime_type: "image/png", data: imageB64 },
        { type: "text", text: prompt },
      ],
      generation_config: { thinking_level: "high" },
      response_format: {
        type: "image",
        mime_type: "image/png",
        image_size: "2K",
      },
    });
  
    if (interaction.output_image && interaction.output_image.data) {
      const buffer = Buffer.from(interaction.output_image.data, "base64");
      fs.writeFileSync("normals_portrait.png", buffer);
    }
  }
  
  await main();
  ```

  {% /tab %}

  {% tab label="REST" %}
  ```bash
  base64 < damaged_photo.png | tr -d '\n' > damaged_photo.b64
  
  jq -n --rawfile img damaged_photo.b64 '{
    model: "gemini-nano-banana-3",
    input: [
      {type: "image", mime_type: "image/png", data: $img},
      {type: "text", text: "Generate a camera-space 3D surface normal map aligned 1:1 with every pixel of this image (+x right, +y up, +z toward viewer; R = (1 - nx)/2 * 255, G = (1 + ny)/2 * 255, B = (1 + nz)/2 * 255): camera-facing (+Z) is light blue (128, 128, 255), left-facing (-X) is pinkish red (255, 128, 128), right-facing (+X) is teal (0, 128, 128), upward-facing (+Y) is light green (128, 255, 128), downward-facing (-Y) is purple (128, 0, 128), tilted up+camera is pale cyan (128, 218, 218), tilted left+camera is orchid pink (218, 128, 218), and tilted right+camera is medium blue (37, 128, 218), blending smoothly across curves while stripping away all lighting, shadows, and textures. Ignore the paper cracks and creases, and predict the 3D surface normals of the person depicted in the photograph."}
    ],
    generation_config: {
      thinking_level: "high"
    },
    response_format: {
      type: "image",
      mime_type: "image/png",
      image_size: "2K"
    }
  }' > normals_req.json
  
  curl -sS --max-time 300 -X POST \
    "https://generativelanguage.googleapis.com/v1beta/interactions" \
    -H "x-goog-api-key: $GEMINI_API_KEY" \
    -H "Content-Type: application/json" \
    -H "Api-Revision: 2026-05-20" \
    -d @normals_req.json \
    -o normals_resp.json
  
  jq -r '[.steps[] | select(.type == "model_output") | .content[] | select(.type == "image")][0].data' \
    normals_resp.json | base64 -d > normals_portrait.png
  ```

  {% /tab %}

{% /tabs %}

![Crumpled cracked vintage portrait photo on the left, smooth 3D surface normals of the depicted person in the center, and flat light-blue normals of only the creased paper sheet on the right](https://www.gstatic.com/cloud-cms/4d16745b741e160f6c48be0eee6fc8c1.png)To predict only the physical cracked paper surface instead of the depicted
portrait (shown on the right), replace the final sentence with `"Predict only
the surface normals of the crumpled blank paper sheet (flat light blue with only
physical cracks and creases), completely erasing all printed portrait, face,
hair, and clothing details."`

#### Post-processing and further reading  {% id="visual-perception-resources" %}

* **RGB decoding code:** Use the
  [Gemini API Cookbook](https://github.com/google-gemini/cookbook) for Python
  code that decodes RGB maps into binary masks, metric depth values, and unit 3D
  surface normal vectors.
* **Full prompt templates and benchmarks:** Read
  [Promptable visual perception with Nano Banana 3](https://aistudio.google.com/learn/visual-perception-with-nano-banana-3)
  for additional prompt templates, benchmark results, and steerable examples.

### Direct upsampling  {% id="direct-upsampling" %}

Available only on Gemini Nano Banana 3 (`gemini-nano-banana-3`) on `v1beta`,
upscale 1 to 14 existing images while preserving their composition by setting
`generation_config.image_config.task` to `"upscale"`. Choose the target
resolution with `response_format.image_size` (`"2K"`, `"4K"`, or `"8K"`). When
you omit `image_size`, the API defaults to `"2K"`.

Pass image-only inputs in `input`, or pass `previous_interaction_id` to upscale
images generated in the previous turn. The API returns one upscaled image per
input image in input order.

{% tabs %}
  {% tab label="Python" %}
  ```python
  import base64
  from google import genai
  
  client = genai.Client(http_options={"api_version": "v1beta"})
  
  with open("input_1k.jpg", "rb") as f:
      image_b64 = base64.b64encode(f.read()).decode("utf-8")
  
  interaction = client.interactions.create(
      model="gemini-nano-banana-3",
      input=[
          {"type": "image", "mime_type": "image/jpeg", "data": image_b64},
      ],
      generation_config={
          "image_config": {
              "task": "upscale",
          },
      },
      response_format={
          "type": "image",
          "image_size": "4K",
          "mime_type": "image/png",
      },
  )
  
  with open("upscaled_4k.png", "wb") as f:
      f.write(base64.b64decode(interaction.output_image.data))
  ```

  {% /tab %}

  {% tab label="JavaScript" %}
  ```javascript
  import { GoogleGenAI } from "@google/genai";
  import * as fs from "node:fs";
  
  async function main() {
    const ai = new GoogleGenAI({ httpOptions: { apiVersion: "v1beta" } });
    const imageB64 = fs.readFileSync("input_1k.jpg", { encoding: "base64" });
  
    const interaction = await ai.interactions.create({
      model: "gemini-nano-banana-3",
      input: [
        { type: "image", mime_type: "image/jpeg", data: imageB64 },
      ],
      generation_config: {
        image_config: {
          task: "upscale",
        },
      },
      response_format: {
        type: "image",
        image_size: "4K",
        mime_type: "image/png",
      },
    });
  
    if (interaction.output_image && interaction.output_image.data) {
      const buffer = Buffer.from(interaction.output_image.data, "base64");
      fs.writeFileSync("upscaled_4k.png", buffer);
    }
  }
  
  await main();
  ```

  {% /tab %}

  {% tab label="REST" %}
  ```bash
  base64 < input_1k.jpg | tr -d '\n' > input_1k.b64
  
  jq -n --rawfile img input_1k.b64 '{
    model: "gemini-nano-banana-3",
    input: [
      {type: "image", mime_type: "image/jpeg", data: $img}
    ],
    generation_config: {
      image_config: {
        task: "upscale"
      }
    },
    response_format: {
      type: "image",
      image_size: "4K",
      mime_type: "image/png"
    }
  }' > upscale_req.json
  
  curl -sS --max-time 300 -X POST \
    "https://generativelanguage.googleapis.com/v1beta/interactions" \
    -H "x-goog-api-key: $GEMINI_API_KEY" \
    -H "Content-Type: application/json" \
    -H "Api-Revision: 2026-05-20" \
    -d @upscale_req.json \
    -o upscale_resp.json
  
  jq -r '[.steps[] | select(.type == "model_output") | .content[] | select(.type == "image")][0].data' \
    upscale_resp.json | base64 -d > upscaled_4k.png
  ```

  {% /tab %}

{% /tabs %}

#### Direct upsampling rules and billing  {% id="direct-upsampling-rules" %}

* **Image-only input (1 to 14 images, no text prompt):** Pass 1 to 14 images in
  `input` with no text prompt, or pass `previous_interaction_id` to upscale
  images from the previous turn. Including user text returns a
  `400 INVALID_ARGUMENT` error. The upsampler writes its own detail-enrichment
  prompt or reuses the previous turn's generation prompt in multi-turn
  sessions.
* **Omit `aspect_ratio`:** Direct upsampling preserves each input image's aspect
  ratio. Setting `aspect_ratio` in `response_format` or `image_config` returns a
  `400 INVALID_ARGUMENT` error.
* **Input dimension limits:** Each side must be 16 px to 16,384 px, total pixels
  must be at most `8192x8192` (~67.1 MP), and the aspect ratio must be between
  `1:8` and `8:1`.
* **`8K` minimum input size:** `8K` direct upsampling requires at least a
  `2K`-tier input (more than 2,048 patches of 32x32 px or a long side of at
  least 4,096 px). A standard square `2K` input is `2048x2048` (about 4 MP).
  Smaller inputs (such as `1K`) return a `400 INVALID_ARGUMENT` error because
  there is no `1K` to `8K` upsampler. To reach `8K` from a smaller image,
  upscale to `2K` first and then upscale the `2K` output to `8K`.
* **`2K` and `4K` sub-1K passthrough and scaling:** `2K` and `4K` accept inputs
  smaller than `1K` down to 16 px without pre-enlargement. Requesting `"4K"`
  applies 4x scaling for inputs up to 2,048 patches of 32x32 px (for example,
  `512x512` outputs `2048x2048`) and 2x scaling for inputs above 2,048 patches
  (for example, `2048x2048` outputs `4096x4096`).
* **Token billing:** Each upsampled input image consumes `1,120` input image
  tokens. Output billing uses the actual decoded output resolution tier, capped
  at the requested tier (`1K`: `1,120` tokens, `2K`: `1,680` tokens, `4K`:
  `3,780` tokens, and `8K`: `11,340` tokens). For example, upscaling a
  `512x512` image with `"4K"` produces a `2048x2048` image and bills at the
  `2K` output tier (`1,680` tokens), not `4K`.
* **Tools, thinking, and timeouts:** Tools (such as Google Search grounding) are
  not supported during direct upsampling, and `thinking_level` has no effect.
  Configure a client timeout of 300 seconds or higher for `4K` and `8K`
  upsampling.

### Layered SVG generation  {% id="svg-layering" %}

Available only on Gemini Nano Banana 3 (`gemini-nano-banana-3`) on `v1beta`,
set `generation_config.image_config.task` to `"svg_layering"` to generate a
self-contained layered SVG (`image/svg+xml`) with editable `<text>` elements and
`<g>` groups alongside a flattened PNG preview in `steps[]`.

{% tabs %}
  {% tab label="Python" %}
  ```python
  import base64
  from google import genai
  
  client = genai.Client(http_options={"api_version": "v1beta", "timeout": 300_000})
  
  interaction = client.interactions.create(
      model="gemini-nano-banana-3",
      input=(
          "A minimalist mid-century modern poster for a jazz festival in Paris, "
          "bold geometric saxophone silhouette, warm terracotta, navy, and cream palette, "
          "clean title 'PARIS JAZZ 2026'."
      ),
      response_modalities=["text", "image"],
      generation_config={
          "image_config": {"task": "svg_layering"},
          "thinking_level": "medium",
      },
      response_format={
          "type": "image",
          "aspect_ratio": "3:4",
          "image_size": "2K",
      },
  )
  
  for step in interaction.steps or []:
      if step.type != "model_output":
          continue
      for item in step.content or []:
          if item.type == "image" and item.data:
              out = (
                  "layered_poster.svg"
                  if "svg" in str(item.mime_type or "")
                  else "layered_poster_preview.png"
              )
              with open(out, "wb") as f:
                  f.write(base64.b64decode(item.data))
  ```

  {% /tab %}

  {% tab label="JavaScript" %}
  ```javascript
  import { GoogleGenAI } from "@google/genai";
  import * as fs from "node:fs";
  
  async function main() {
    const ai = new GoogleGenAI({ httpOptions: { apiVersion: "v1beta", timeout: 300_000 } });
  
    const interaction = await ai.interactions.create({
      model: "gemini-nano-banana-3",
      input:
        "A minimalist mid-century modern poster for a jazz festival in Paris, " +
        "bold geometric saxophone silhouette, warm terracotta, navy, and cream palette, " +
        "clean title 'PARIS JAZZ 2026'.",
      response_modalities: ["text", "image"],
      generation_config: {
        image_config: { task: "svg_layering" },
        thinking_level: "medium",
      },
      response_format: {
        type: "image",
        aspect_ratio: "3:4",
        image_size: "2K",
      },
    });
  
    for (const step of interaction.steps ?? []) {
      if (step.type !== "model_output") {
        continue;
      }
      for (const item of step.content ?? []) {
        if (item.type !== "image" || !item.data) {
          continue;
        }
        const out = String(item.mime_type ?? "").includes("svg")
          ? "layered_poster.svg"
          : "layered_poster_preview.png";
        fs.writeFileSync(out, Buffer.from(item.data, "base64"));
      }
    }
  }
  
  await main();
  ```

  {% /tab %}

  {% tab label="REST" %}
  ```bash
  curl -sS --max-time 300 -X POST \
    "https://generativelanguage.googleapis.com/v1beta/interactions" \
    -H "x-goog-api-key: $GEMINI_API_KEY" \
    -H "Content-Type: application/json" \
    -H "Api-Revision: 2026-05-20" \
    -d '{
      "model": "gemini-nano-banana-3",
      "input": "A minimalist mid-century modern poster for a jazz festival in Paris, bold geometric saxophone silhouette, warm terracotta, navy, and cream palette, clean title '\''PARIS JAZZ 2026'\''.",
      "response_modalities": ["text", "image"],
      "generation_config": {
        "image_config": {"task": "svg_layering"},
        "thinking_level": "medium"
      },
      "response_format": {
        "type": "image",
        "aspect_ratio": "3:4",
        "image_size": "2K"
      }
    }' -o svg_resp.json
  
  jq -r '[.steps[] | select(.type == "model_output") | .content[] | select(.type == "image" and ((.mime_type // "") | contains("svg")))][0].data' \
    svg_resp.json | base64 -d > layered_poster.svg
  
  jq -r '[.steps[] | select(.type == "model_output") | .content[] | select(.type == "image" and ((.mime_type // "") | contains("svg") | not))][0].data' \
    svg_resp.json | base64 -d > layered_poster_preview.png
  ```

  {% /tab %}

{% /tabs %}

![Layered SVG poster generated with task svg_layering showing a mid-century modern geometric saxophone in terracotta, navy, and cream with editable PARIS JAZZ 2026 vector typography](https://www.gstatic.com/cloud-cms/864a5b92ba8d9bfcde718c708473e423.png)**Layered SVG rules and billing:**

* **Single-turn only:** Multi-turn chaining (`previous_interaction_id`) is not
  supported when `image_config.task` is `"svg_layering"`.
* **Tools and timeouts:** Tools (such as Google Search, Image Search, and code
  execution) are not supported during SVG layering. Configure a client timeout
  of 300 seconds or higher.
* **Token billing:** Layered SVG outputs share the standard text and image
  output token rates on `gemini-nano-banana-3` rather than a separate pricing
  tier.

### Hard mask-based editing  {% id="hard-mask-editing" %}

Available only on Gemini Nano Banana 3 (`gemini-nano-banana-3`) on `v1beta`,
hard mask-based editing restricts edits to the white region of a binary PNG mask
while keeping unmasked black pixels preserved. Tag one input image with
`annotations: [{"type": "image_metadata", "reference_type": "base_image"}]` and
a matching-size binary PNG with `reference_type: "mask"`.

{% tabs %}
  {% tab label="Python" %}
  ```python
  import base64
  from google import genai
  
  client = genai.Client(http_options={"api_version": "v1beta", "timeout": 300_000})
  
  with open("base_photo.png", "rb") as f:
      base_b64 = base64.b64encode(f.read()).decode("utf-8")
  with open("binary_mask.png", "rb") as f:
      mask_b64 = base64.b64encode(f.read()).decode("utf-8")
  
  interaction = client.interactions.create(
      model="gemini-nano-banana-3",
      input=[
          {
              "type": "image",
              "mime_type": "image/png",
              "data": base_b64,
              "annotations": [
                  {"type": "image_metadata", "reference_type": "base_image"}
              ],
          },
          {
              "type": "image",
              "mime_type": "image/png",
              "data": mask_b64,
              "annotations": [
                  {"type": "image_metadata", "reference_type": "mask"}
              ],
          },
          {
              "type": "text",
              "text": (
                  "Replace the cracked blue mug inside the masked area with a matte "
                  "terracotta ceramic mug with a carved leaf pattern, matching the "
                  "soft workshop lighting."
              ),
          },
      ],
      response_modalities=["text", "image"],
      response_format={"type": "image", "mime_type": "image/png", "image_size": "2K"},
      generation_config={"thinking_level": "medium"},
  )
  
  if interaction.output_image and interaction.output_image.data:
      with open("edited_mug.png", "wb") as f:
          f.write(base64.b64decode(interaction.output_image.data))
  ```

  {% /tab %}

  {% tab label="JavaScript" %}
  ```javascript
  import { GoogleGenAI } from "@google/genai";
  import * as fs from "node:fs";
  
  async function main() {
    const ai = new GoogleGenAI({ httpOptions: { apiVersion: "v1beta", timeout: 300_000 } });
    const baseB64 = fs.readFileSync("base_photo.png", { encoding: "base64" });
    const maskB64 = fs.readFileSync("binary_mask.png", { encoding: "base64" });
  
    const interaction = await ai.interactions.create({
      model: "gemini-nano-banana-3",
      input: [
        {
          type: "image",
          mime_type: "image/png",
          data: baseB64,
          annotations: [{ type: "image_metadata", reference_type: "base_image" }],
        },
        {
          type: "image",
          mime_type: "image/png",
          data: maskB64,
          annotations: [{ type: "image_metadata", reference_type: "mask" }],
        },
        {
          type: "text",
          text: "Replace the cracked blue mug inside the masked area with a matte terracotta ceramic mug with a carved leaf pattern, matching the soft workshop lighting.",
        },
      ],
      response_modalities: ["text", "image"],
      generation_config: { thinking_level: "medium" },
      response_format: { type: "image", mime_type: "image/png", image_size: "2K" },
    });
  
    if (interaction.output_image && interaction.output_image.data) {
      fs.writeFileSync(
        "edited_mug.png",
        Buffer.from(interaction.output_image.data, "base64")
      );
    }
  }
  
  await main();
  ```

  {% /tab %}

  {% tab label="REST" %}
  ```bash
  base64 < base_photo.png | tr -d '\n' > base.b64
  base64 < binary_mask.png | tr -d '\n' > mask.b64
  
  jq -n --rawfile base base.b64 --rawfile mask mask.b64 '{
    model: "gemini-nano-banana-3",
    input: [
      {
        type: "image",
        mime_type: "image/png",
        data: $base,
        annotations: [{type: "image_metadata", reference_type: "base_image"}]
      },
      {
        type: "image",
        mime_type: "image/png",
        data: $mask,
        annotations: [{type: "image_metadata", reference_type: "mask"}]
      },
      {
        type: "text",
        text: "Replace the cracked blue mug inside the masked area with a matte terracotta ceramic mug with a carved leaf pattern, matching the soft workshop lighting."
      }
    ],
    response_modalities: ["text", "image"],
    generation_config: {thinking_level: "medium"},
    response_format: {type: "image", mime_type: "image/png", image_size: "2K"}
  }' > hard_mask_req.json
  
  curl -sS --max-time 300 -X POST \
    "https://generativelanguage.googleapis.com/v1beta/interactions" \
    -H "x-goog-api-key: $GEMINI_API_KEY" \
    -H "Content-Type: application/json" \
    -H "Api-Revision: 2026-05-20" \
    -d @hard_mask_req.json \
    -o hard_mask_resp.json
  
  jq -r '[.steps[] | select(.type == "model_output") | .content[] | select(.type == "image")][0].data' \
    hard_mask_resp.json | base64 -d > edited_mug.png
  ```

  {% /tab %}

{% /tabs %}

![Hard mask-based editing example showing the original cracked blue mug on the left, the binary white-on-black PNG mask in the center, and the edited matte terracotta ceramic mug on the right with unmasked pixels preserved](https://www.gstatic.com/cloud-cms/72c9611eef878942b98e8dd901462bd0.png)**Hard mask requirements:**

* **Lossless PNG mask with exact dimensions:** The `mask` image must be
  `image/png` (`image/jpeg` returns a `400 INVALID_ARGUMENT` error) and match
  the EXIF-oriented pixel width and height of `base_image`. Apply EXIF
  transposition before generating the mask if your base image is a camera JPEG.
* **Mask polarity:** White pixels (`> 127`) are editable; black pixels
  (`<= 127`) remain preserved. At least one white pixel is required.
* **Base image resolution limits:** `base_image` must fall between `512x512`
  and the `2K` patch budget, with at most an `8:1` aspect ratio.

### Use up to 14 reference images  {% id="use-14-images" %}

Nano Banana models allow you to mix up to 14 reference images. These 14 images
can include the following:

| Gemini Nano Banana 3, Gemini Nano Banana 2.1, and Gemini 3.1 Flash Image | Gemini 3 Pro Image |
| :--- | :--- |
| Up to 10 images of objects with high-fidelity to include in the final image | Up to 6 images of objects with high-fidelity to include in the final image |
| Up to 4 images of characters to maintain character consistency | Up to 5 images of characters to maintain character consistency |
| Not applicable | Up to 3 images to be used as style references |

{% tabs %}
  {% tab label="Python" %}
  ```python
  from google import genai
  from google.genai import types
  from PIL import Image
  import base64
  
  prompt = "An office group photo of these people, they are making funny faces."
  
  client = genai.Client()
  
  interaction = client.interactions.create(
      model="gemini-nano-banana-3",
      input=[
          {
              "type": "text",
              "text": prompt,
          },
          {
              "type": "image",
              "data": base64.b64encode(image_bytes).decode('utf-8'),
              "mime_type": "image/png"
          },
          {
              "type": "image",
              "data": base64.b64encode(image_bytes).decode('utf-8'),
              "mime_type": "image/png"
          },
          {
              "type": "image",
              "data": base64.b64encode(image_bytes).decode('utf-8'),
              "mime_type": "image/png"
          },
          {
              "type": "image",
              "data": base64.b64encode(image_bytes).decode('utf-8'),
              "mime_type": "image/png"
          },
          {
              "type": "image",
              "data": base64.b64encode(image_bytes).decode('utf-8'),
              "mime_type": "image/png"
          },
      ],
      response_format={
          "type": "image",
          "aspect_ratio": "5:4",
          "image_size": "2K"
      },
  )
  
  with open("office.png", "wb") as f:
      f.write(base64.b64decode(interaction.output_image.data))
  ```

  {% /tab %}

  {% tab label="JavaScript" %}
  ```javascript
  import { GoogleGenAI } from "@google/genai";
  import * as fs from "node:fs";
  
  async function main() {
  const ai = new GoogleGenAI({});
  
  const interaction = await ai.interactions.create({
    model: "gemini-nano-banana-3",
    input: [
      {
        type: "text",
        text: "An office group photo of these people, they are making funny faces.",
      },
      { type: "image", mime_type: "image/jpeg", data: base64ImageFile1 },
      { type: "image", mime_type: "image/jpeg", data: base64ImageFile2 },
      { type: "image", mime_type: "image/jpeg", data: base64ImageFile3 },
      { type: "image", mime_type: "image/jpeg", data: base64ImageFile4 },
      { type: "image", mime_type: "image/jpeg", data: base64ImageFile5 },
    ],
    response_format: {
      type: "image",
      aspect_ratio: "5:4",
      image_size: "2K",
    },
  });
  
  if (interaction.output_image && interaction.output_image.data) {
    const buffer = Buffer.from(interaction.output_image.data, 'base64');
    fs.writeFileSync('office.png', buffer);
  }
  }
  
  await main();
  ```

  {% /tab %}



  {% tab label="REST" %}
  ```bash
  curl -s -X POST \
  "https://generativelanguage.googleapis.com/v1beta/interactions" \
    -H "x-goog-api-key: $GEMINI_API_KEY" \
    -H 'Content-Type: application/json' \
    -H "Api-Revision: 2026-05-20" \
    -d "{
      \"model\": \"gemini-nano-banana-3\",
      \"input\": [
        {\"type\": \"text\", \"text\": \"An office group photo of these people, they are making funny faces.\"},
        {\"type\": \"image\", \"mime_type\": \"image/png\", \"data\": \"[BASE64_DATA_IMG_1]\"},
        {\"type\": \"image\", \"mime_type\": \"image/png\", \"data\": \"[BASE64_DATA_IMG_2]\"},
        {\"type\": \"image\", \"mime_type\": \"image/png\", \"data\": \"[BASE64_DATA_IMG_3]\"},
        {\"type\": \"image\", \"mime_type\": \"image/png\", \"data\": \"[BASE64_DATA_IMG_4]\"},
        {\"type\": \"image\", \"mime_type\": \"image/png\", \"data\": \"[BASE64_DATA_IMG_5]\"}
      ],
      \"response_format\": {
        \"type\": \"image\",
        \"aspect_ratio\": \"5:4\",
        \"image_size\": \"2K\"
      }
    }"
  ```

  {% /tab %}

  {% tab label="CLI" %}
  ```bash
  # The CLI caps inline -i inputs at ~14 MB combined raw data per request (20 MB body with base64). Use gemini-api files upload --wait for larger files.
  gemini-api image "An office group photo of these people, they are making funny faces." \
    -i person1.png -i person2.png -i person3.png -i person4.png -i person5.png \
    --aspect-ratio 5:4 \
    --image-size 2K \
    --out office.png
  ```

  {% /tab %}

{% /tabs %}

![AI-generated office group photo](https://www.gstatic.com/cloud-cms/e4b16a85c6cedde829bc7532c456fe5a.jpeg)### Grounding with Google Search  {% id="use-with-grounding" %}

Use the [Google Search tool](/docs/google-search) to generate images
based on real-time information, such as weather forecasts, stock charts, or
recent events.

Note that when using Grounding with Google Search with image generation,
image-based search results are not passed to the generation model and are
excluded from the response (see [Grounding with Google Image Search](/docs/image-generation#image-search)).

{% callout type="note" %}
  Grounding with Google Search is not supported by the
  `gemini-3.1-flash-lite-image` model.

{% /callout %}

{% tabs %}
  {% tab label="Python" %}
  ```python
  from google import genai
  from google.genai import types
  import base64
  prompt = "Visualize the current weather forecast for the next 5 days in San Francisco as a clean, modern weather chart. Add a visual on what I should wear each day"
  
  client = genai.Client()
  
  interaction = client.interactions.create(
      model="gemini-nano-banana-3",
      input=prompt,
      tools=[{"type": "google_search"}],
      response_format={
          "type": "image",
          "mime_type": "image/jpeg",
          "aspect_ratio": "16:9"
      },
  )
  
  with open("weather.png", "wb") as f:
      f.write(base64.b64decode(interaction.output_image.data))
  ```

  {% /tab %}

  {% tab label="JavaScript" %}
  ```javascript
  import { GoogleGenAI } from "@google/genai";
  import * as fs from "node:fs";
  
  async function main() {
    const ai = new GoogleGenAI({});
  
    const interaction = await ai.interactions.create({
      model: "gemini-nano-banana-3",
      input: "Visualize the current weather forecast for the next 5 days in San Francisco as a clean, modern weather chart. Add a visual on what I should wear each day",
      tools: [{"type": "google_search"}],
      response_format: {
        type: "image",
        mime_type: "image/jpeg",
        aspect_ratio: "16:9",
        image_size: "2K"
      },
    });
  
    if (interaction.output_image && interaction.output_image.data) {
      const buffer = Buffer.from(interaction.output_image.data, 'base64');
      fs.writeFileSync('weather.png', buffer);
    }
  }
  
  await main();
  ```

  {% /tab %}



  {% tab label="REST" %}
  ```bash
  curl -s -X POST \
    "https://generativelanguage.googleapis.com/v1beta/interactions" \
    -H "x-goog-api-key: $GEMINI_API_KEY" \
    -H "Content-Type: application/json" \
    -H "Api-Revision: 2026-05-20" \
    -d '{
      "model": "gemini-nano-banana-3",
      "input": [
        {"type": "text", "text": "Visualize the current weather forecast for the next 5 days in San Francisco as a clean, modern weather chart. Add a visual on what I should wear each day"}
      ],
      "tools": [{"type": "google_search"}],
      "response_format": {
        "type": "image",
        "mime_type": "image/jpeg",
        "aspect_ratio": "16:9"
      }
    }'
  ```

  {% /tab %}

  {% tab label="CLI" %}
  ```bash
  # --out saves only the image; pass --raw-response -o json instead to inspect grounding metadata (search_suggestions / url_citation).
  gemini-api image "Visualize the current weather forecast for the next 5 days in San Francisco as a clean, modern weather chart. Add a visual on what I should wear each day" \
    --body '{"tools":[{"type":"google_search"}]}' \
    --output-mime-type image/jpeg \
    --aspect-ratio 16:9 \
    --out weather.jpg
  ```

  {% /tab %}

{% /tabs %}

![AI-generated five day weather chart for San Francisco](https://www.gstatic.com/cloud-cms/3444f386f283ac68b9d97cfe37c2f588.png)The response includes `google_search_call` and `google_search_result` steps,
along with inline `url_citation` annotations on the text step:

- **`google_search_result`**: Contains `search_suggestions`, an HTML snippet
  for rendering search suggestions in your UI.

- **`url_citation` annotations**: Inline citations on the text step linking
  parts of the response to their web sources.


### Grounding with Google Search for images (Nano Banana 3, Nano Banana 2.1, and 3.1 Flash)  {% id="image-search" %}

{% callout type="note" %}
  This feature is available for the Gemini Nano Banana 3, Gemini Nano Banana 2.1, and Gemini 3.1 Flash Image models.

{% /callout %}

Grounding with Google Image Search allows models to use web images retrieved via
Google Image Search as visual context for image generation. Image Search is a
new search type within the existing Grounding with Google Search tool,
functioning alongside standard [Web Search](/docs/image-generation#use-with-grounding).

To enable Image Search, configure the `google_search` tool in your API request
and specify `image_search` within the `search_types` array. Image Search can be
used independently or together with Web Search.

{% tabs %}
  {% tab label="Python" %}
  ```python
  from google import genai
  
  client = genai.Client()
  
  interaction = client.interactions.create(
      model="gemini-nano-banana-3",
      input="A detailed painting of a Timareta butterfly resting on a flower",
      tools=[{
        "type": "google_search",
        "search_types": ["web_search", "image_search"]
      }]
  )
  ```

  {% /tab %}

  {% tab label="JavaScript" %}
  ```javascript
  import { GoogleGenAI } from "@google/genai";
  
  async function main() {
    const ai = new GoogleGenAI({});
  
    const interaction = await ai.interactions.create({
      model: "gemini-nano-banana-3",
      input: "A detailed painting of a Timareta butterfly resting on a flower",
      tools: [{
        "type": "google_search",
        "search_types": ["web_search", "image_search"]
      }]
    });
  }
  
  await main();
  ```

  {% /tab %}



  {% tab label="REST" %}
  ```bash
  curl -s -X POST \
    "https://generativelanguage.googleapis.com/v1beta/interactions" \
    -H "x-goog-api-key: $GEMINI_API_KEY" \
    -H "Content-Type: application/json" \
    -H "Api-Revision: 2026-05-20" \
    -d '{
      "model": "gemini-nano-banana-3",
      "input": "A detailed painting of a Timareta butterfly resting on a flower",
      "tools": [{"type": "google_search", "search_types": ["web_search", "image_search"]}]
    }'
  ```

  {% /tab %}

{% /tabs %}

**Display requirements**

When you use Image Search within Grounding with Google Search, you must display
the `search_suggestions` from the `google_search_result` step. Full usage
requirements are detailed in the
[Terms of Service](/docs/terms#grounding-with-google-search).

**Response**

For grounded responses using image search, the API returns inline citations
and attribution metadata as part of the response steps:

* **`url_citation` annotations**: Inline citations on the text content block
  within `model_output`, linking the generated content to its source.

* **`google_search_result`**: Contains `search_suggestions`, an HTML
  snippet for rendering search suggestions in your UI.


### Video-to-image generation (Nano Banana 3, Nano Banana 2.1, 3.1 Flash, and 3.1 Flash Lite)  {% id="video-to-image" %}

{% callout type="note" %}
  This feature is available for the Gemini Nano Banana 3, Gemini Nano Banana 2.1, Gemini 3.1 Flash Image, and Gemini 3.1 Flash Lite Image models.

{% /callout %}

Video-to-image generation allows you to generate new images using a video's
context as a multimodal reference. This is useful for creating high-quality
video thumbnails, cinematic
posters, summary infographics, or new artwork inspired by a video scene.

During generation, the model analyzes the video frames in context to extract
visual themes and key events, then uses them alongside your text prompt to
synthesize the output image.

You can pass public [YouTube URLs](/docs/video-understanding#youtube)
directly in your API request or upload local video files using the
[Files API](/docs/files).

{% tabs %}
  {% tab label="Python" %}
  ```python
  from google import genai
  from google.genai import types
  import base64
  
  client = genai.Client()
  
  interaction = client.interactions.create(
      model="gemini-nano-banana-3",
      input=[
          {
              "type": "video",
              "uri": "https://www.youtube.com/watch?v=UTdfxFyOQTI",
              "mime_type": "video/mp4"
          },
          {"type": "text", "text": "Generate a poster image that captures the key themes of this video."}
      ],
      response_format={"type": "image", "aspect_ratio": "16:9"}
  )
  
  for step in interaction.steps:
      if step.type == "model_output":
          for content_block in step.content:
              if content_block.type == "text":
                  print(content_block.text)
              elif content_block.type == "image":
                  with open("video_poster.png", "wb") as f:
                      f.write(base64.b64decode(content_block.data))
                  print("Image saved as video_poster.png")
  ```

  {% /tab %}

  {% tab label="JavaScript" %}
  ```javascript
  import { GoogleGenAI } from "@google/genai";
  import * as fs from "node:fs";
  
  async function main() {
    const ai = new GoogleGenAI({});
  
    const interaction = await ai.interactions.create({
      model: "gemini-nano-banana-3",
      input: [
        {
          type: "video",
          uri: "https://www.youtube.com/watch?v=UTdfxFyOQTI",
          mime_type: "video/mp4"
        },
        { type: "text", text: "Generate a poster image that captures the key themes of this video." }
      ],
      response_format: {
        type: "image",
        aspect_ratio: "16:9"
      }
    });
  
    for (const step of interaction.steps) {
      if (step.type === "model_output") {
        for (const contentBlock of step.content || []) {
          if (contentBlock.type === "text") {
            console.log(contentBlock.text);
          } else if (contentBlock.type === "image") {
            if (contentBlock.data) {
            const buffer = Buffer.from(contentBlock.data, "base64");
            fs.writeFileSync("video_poster.png", buffer);
          }
            console.log("Image saved as video_poster.png");
          }
        }
      }
    }
  }
  
  await main();
  ```

  {% /tab %}



  {% tab label="REST" %}
  ```bash
  curl -s -X POST \
    "https://generativelanguage.googleapis.com/v1beta/interactions" \
    -H "x-goog-api-key: $GEMINI_API_KEY" \
    -H 'Content-Type: application/json' \
    -H "Api-Revision: 2026-05-20" \
    -d '{
      "model": "gemini-nano-banana-3",
      "input": [
        {
          "type": "video",
          "uri": "https://www.youtube.com/watch?v=UTdfxFyOQTI",
          "mime_type": "video/mp4"
        },
        {
          "type": "text",
          "text": "Generate a poster image that captures the key themes of this video."
        }
      ],
      "response_format": {
        "type": "image",
        "aspect_ratio": "16:9"
      }
    }'
  ```

  {% /tab %}

  {% tab label="CLI" %}
  ```bash
  gemini-api image "Generate a poster image that captures the key themes of this video." \
    -i "https://www.youtube.com/watch?v=UTdfxFyOQTI" \
    --aspect-ratio 16:9 \
    --out video_poster.png
  ```

  {% /tab %}

{% /tabs %}

![AI-generated infographic from a youtube video](https://www.gstatic.com/cloud-cms/f0d79a97f2742cf79b96cc961e8625bb.jpg)### Generate images up to 8K resolution  {% id="generate-4k-images" %}

Nano Banana image models generate 1K images by default and support 2K and 4K
output. Gemini Nano Banana 3 (`gemini-nano-banana-3`) also supports 8K output,
and Gemini 3.1 Flash Image supports 512px (0.5K) output (not supported on
Gemini Nano Banana 3 or Gemini Nano Banana 2.1). To choose a resolution, set
`image_size` in `response_format`.

Use an uppercase `K` (`1K`, `2K`, `4K`, or `8K`). Lowercase values (such as
`1k`) are rejected. Requests using `"8K"` require the `v1beta` API version
(`http_options={"api_version": "v1beta"}` in Python or
`{ httpOptions: { apiVersion: "v1beta" } }` in JavaScript). Because `8K`
outputs return larger payloads and require additional upsampling time,
configure a client timeout of 300 seconds or higher.

{% tabs %}
  {% tab label="Python" %}
  ```python
  from google import genai
  from google.genai import types
  import base64
  
  prompt = "Da Vinci style anatomical sketch of a dissected Monarch butterfly. Detailed drawings of the head, wings, and legs on textured parchment with notes in English."
  
  client = genai.Client()
  
  interaction = client.interactions.create(
      model="gemini-nano-banana-3",
      input=prompt,
      response_format={
          "type": "image",
          "mime_type": "image/jpeg",
          "aspect_ratio": "1:1",
          "image_size": "1K"
      },
  )
  
  print(interaction.output_text)
  
  with open("butterfly.png", "wb") as f:
      f.write(base64.b64decode(interaction.output_image.data))
  ```

  {% /tab %}

  {% tab label="JavaScript" %}
  ```javascript
  import { GoogleGenAI } from "@google/genai";
  import * as fs from "node:fs";
  
  async function main() {
    const ai = new GoogleGenAI({});
  
    const interaction = await ai.interactions.create({
      model: "gemini-nano-banana-3",
      input: "Da Vinci style anatomical sketch of a dissected Monarch butterfly. Detailed drawings of the head, wings, and legs on textured parchment with notes in English.",
      response_format: {
        type: "image",
        mime_type: "image/jpeg",
        aspect_ratio: "1:1",
        image_size: "1K",
      },
    });
  
    console.log(interaction.output_text);
  
    if (interaction.output_image && interaction.output_image.data) {
      const buffer = Buffer.from(interaction.output_image.data, 'base64');
      fs.writeFileSync('butterfly.png', buffer);
    }
  }
  
  await main();
  ```

  {% /tab %}



  {% tab label="REST" %}
  ```bash
  curl -s -X POST \
    "https://generativelanguage.googleapis.com/v1beta/interactions" \
    -H "x-goog-api-key: $GEMINI_API_KEY" \
    -H "Content-Type: application/json" \
    -H "Api-Revision: 2026-05-20" \
    -d '{
      "model": "gemini-nano-banana-3",
      "input": "Da Vinci style anatomical sketch of a dissected Monarch butterfly. Detailed drawings of the head, wings, and legs on textured parchment with notes in English.",
      "response_format": {
        "type": "image",
        "mime_type": "image/jpeg",
        "aspect_ratio": "1:1",
        "image_size": "1K"
      }
    }'
  ```

  {% /tab %}

  {% tab label="CLI" %}
  ```bash
  gemini-api image "Da Vinci style anatomical sketch of a dissected Monarch butterfly. Detailed drawings of the head, wings, and legs on textured parchment with notes in English." \
    --output-mime-type image/jpeg \
    --aspect-ratio 1:1 \
    --image-size 1K \
    --out butterfly.jpg
  ```

  {% /tab %}

{% /tabs %}

The following is an example image generated from this prompt:

![AI-generated Da Vinci style anatomical sketch of a dissected Monarch
butterfly.](https://www.gstatic.com/cloud-cms/c111455910e372aa2c46d7cb7b0c5d85.png)### Thinking Process  {% id="thinking-process" %}

Gemini 3 image models are thinking models that use a reasoning
process ("Thinking") for complex prompts. This feature is enabled by default and
cannot be disabled in the API. To learn more about the thinking process, see
the [Gemini Thinking](/docs/thinking) guide.

The model generates up to two interim images to test composition and logic. The
last image within Thinking is also the final rendered image.

You can check the thoughts that lead to the final image being produced.

{% tabs %}
  {% tab label="Python" %}
  ```python
  for step in interaction.steps:
      if step.type == "thought":
          for content_block in step.summary:
              if content_block.type == "text":
                  print(content_block.text)
              elif content_block.type == "image":
                  image = Image.open(io.BytesIO(base64.b64decode(content_block.data)))
                  image.show()
  ```

  {% /tab %}

  {% tab label="JavaScript" %}
  ```javascript
  for (const step of interaction.steps) {
    if (step.type === "thought") {
      for (const contentBlock of step.summary) {
        if (contentBlock.type === "text") {
          console.log(contentBlock.text);
        } else if (contentBlock.type === "image") {
          if (contentBlock.data) {
            const buffer = Buffer.from(contentBlock.data, "base64");
            fs.writeFileSync("thought_image.png", buffer);
          }
        }
      }
    }
  }
  ```

  {% /tab %}



{% /tabs %}

#### Interleaved text and images  {% id="interleaved-output" %}

While standard image generation models only output images, some advanced Gemini
3 models (such as `gemini-3-pro-image`) can generate interleaved
content-like stories or instructional guides containing both text blocks and
illustrations inside the same response.

Because the output is complex and interleaved, convenience properties like
`.output_image` or `.output_text` will not capture the full sequence. To access
and save interleaved content, you must manually iterate over `steps`:

{% tabs %}
  {% tab label="Python" %}
  ```python
  interaction = client.interactions.create(
      model="gemini-3-pro-image",
      input="Write the story of the lifecycle of a monarch butterfly, interleave illustrations",
  )
  
  image_counter = 1
  for step in interaction.steps:
      if step.type == "model_output":
          for content_block in step.content:
              if content_block.type == "text":
                  print(content_block.text)
              elif content_block.type == "image":
                  filename = f"butterfly_lifecycle_{image_counter}.png"
                  with open(filename, "wb") as f:
                      f.write(base64.b64decode(content_block.data))
                  print(f"\n[Saved illustration: {filename}]\n")
                  image_counter += 1
  ```

  {% /tab %}

  {% tab label="JavaScript" %}
  ```javascript
  const interaction = await ai.interactions.create({
      model: "gemini-3-pro-image",
      input: "Write the story of the lifecycle of a monarch butterfly, interleave illustrations",
  });
  
  let imageCounter = 1;
  for (const step of interaction.steps) {
    if (step.type === "model_output") {
      for (const contentBlock of step.content || []) {
        if (contentBlock.type === "text") {
          console.log(contentBlock.text);
        } else if (contentBlock.type === "image") {
          const buffer = Buffer.from(contentBlock.data, "base64");
          const filename = `butterfly_lifecycle_${imageCounter}.png`;
          fs.writeFileSync(filename, buffer);
          console.log(`\n[Saved illustration: ${filename}]\n`);
          imageCounter++;
        }
      }
    }
  }
  ```

  {% /tab %}



{% /tabs %}

#### Controlling thinking levels  {% id="thinking-levels" %}

With Gemini Nano Banana 3, Gemini Nano Banana 2.1, Gemini 3.1 Flash Image, and
Gemini 3.1 Flash Lite Image, you can control the amount of thinking the model
uses to balance quality and latency:

| Model | Supported thinking levels | Default |
| :--- | :--- | :--- |
| **Gemini Nano Banana 3** | `minimal`, `medium`, `high` | `medium` |
| **Gemini Nano Banana 2.1** | `minimal`, `medium`, `high` | `medium` |
| **Gemini 3.1 Flash Image** | `minimal`, `high` | `minimal` |
| **Gemini 3.1 Flash Lite Image** | `minimal`, `high` | `minimal` |

Lower levels (`minimal` and `medium`) reduce latency. Higher levels (`high`) help
with dense layouts, multi-object segmentation, and complex layer splits.

{% tabs %}
  {% tab label="Python" %}
  ```python
  from google import genai
  from PIL import Image
  import base64
  import io
  
  client = genai.Client()
  
  interaction = client.interactions.create(
      model="gemini-nano-banana-3",
      input="A futuristic city built inside a giant glass bottle floating in space",
      generation_config={"thinking_level": "high"},
  )
  
  print(interaction.output_text)
  
  image = Image.open(io.BytesIO(base64.b64decode(interaction.output_image.data)))
  
  image.show()
  ```

  {% /tab %}

  {% tab label="JavaScript" %}
  ```javascript
  import { GoogleGenAI } from "@google/genai";
  import * as fs from "node:fs";
  
  async function main() {
    const ai = new GoogleGenAI({});
  
    const interaction = await ai.interactions.create({
      model: "gemini-nano-banana-3",
      input: "A futuristic city built inside a giant glass bottle floating in space",
      generation_config: { thinking_level: "high" },
    });
  
    console.log(interaction.output_text);
  
    if (interaction.output_image && interaction.output_image.data) {
      const buffer = Buffer.from(interaction.output_image.data, 'base64');
      fs.writeFileSync('image.png', buffer);
    }
  }
  await main();
  ```

  {% /tab %}



  {% tab label="REST" %}
  ```bash
  curl -s -X POST \
    "https://generativelanguage.googleapis.com/v1beta/interactions" \
    -H "x-goog-api-key: $GEMINI_API_KEY" \
    -H "Content-Type: application/json" \
    -H "Api-Revision: 2026-05-20" \
    -d '{
      "model": "gemini-nano-banana-3",
      "input": "A futuristic city built inside a giant glass bottle floating in space",
      "generation_config": {
        "thinking_level": "high"
      }
    }'
  ```

  {% /tab %}

  {% tab label="CLI" %}
  ```bash
  gemini-api image "A futuristic city built inside a giant glass bottle floating in space" \
    --body '{"generation_config":{"thinking_level":"high"}}' \
    --out bottle_city.png
  ```

  {% /tab %}

{% /tabs %}

Note that thinking tokens are billed by default for thinking models, as the
[thinking process](/docs/image-generation#thinking-process) always happens by default whether you view
the process or not.

{% callout type="note" %}
  Nano Banana image generation models don't support
  `generation_config.max_output_tokens`, so omit it from image generation
  requests. This parameter doesn't cap image tokens or billed output, and setting
  it can cause incomplete or failed requests. Use
  `generation_config.thinking_level` and `response_format.image_size` to control
  reasoning depth, latency, and output tokens.

{% /callout %}

## Other image generation modes  {% id="other-modes" %}

Although Nano Banana image generation models are recommended for most use cases,
you can also explore dedicated image generation models:

* **Imagen**: Google's legacy text-to-image models (shut down).

* **[Veo](/docs/video)**: Google's video generation model.


## Generate images in batch  {% id="batch-api" %}

All of the image generation capabilities described on this page can also be
run as batch jobs using the [Batch API](/docs/batch-api).

## Limitations  {% id="limitations" %}

* For best performance, use the following languages: EN, ar-EG, de-DE, es-MX,
  fr-FR, hi-IN, id-ID, it-IT, ja-JP, ko-KR, pt-BR, ru-RU, ua-UA, vi-VN, zh-CN.

* Image generation doesn't support audio inputs. Only Gemini Nano Banana 3, Gemini Nano Banana 2.1, Gemini 3.1 Flash Image, and Gemini 3.1 Flash Lite Image support video inputs.

* The model won't always follow the exact number of image outputs that the
  user explicitly asks for.

* `gemini-2.5-flash-image` works best with up to 3 images as input, while
  `gemini-3-pro-image` supports 5 images with high fidelity, and up to
  14 images in total. `gemini-nano-banana-3`, `gemini-nano-banana-2.1`, and
  `gemini-3.1-flash-image` support character resemblance of up to 4
  characters and the fidelity of up to 10 objects in a single workflow.

* When generating text for an image, Gemini works best if you first generate
  the text and then ask for an image with the text.

* Grounding with Google Search on `gemini-nano-banana-3`, `gemini-nano-banana-2.1`, and `gemini-3.1-flash-image` doesn't support using real-world images of people from web search.

* On `gemini-nano-banana-3`, transparent background outputs require PNG format. Combining `response_format.background: "transparent"` with `response_format.mime_type: "image/jpeg"` returns a `400 INVALID_ARGUMENT` error.

* On `gemini-nano-banana-3`, `generation_config.temperature` and `generation_config.top_p` are deprecated in the Interactions API and apply only to the text model rather than image diffusion sampling. To tune quality and latency, use `generation_config.thinking_level`.

* Nano Banana image generation models don't support `generation_config.max_output_tokens`, so omit it from image generation requests. This parameter doesn't cap image tokens or billed output, and setting it can cause incomplete or failed requests. On supported models, adjust [`thinking_level`](/docs/image-generation#thinking-levels) and [`image_size`](/docs/image-generation#aspect-ratios-and-image-size) to control latency and output tokens.

* Complex multi-layer decompositions, as well as `4K` and `8K` outputs at the `high` thinking level, can take several minutes. Configure a client timeout of 300 seconds or higher.

* All generated images include a [SynthID watermark](https://deepmind.google/technologies/synthid/).


## Optional configurations  {% id="optional-configurations" %}

You can optionally configure the output format, aspect ratio, and image size
using the `response_format` parameter.

### Output format  {% id="output-format" %}

The model defaults to returning both text and image responses. You can configure
the response to return only the generated images (omitting the conversational
text) by specifying an image format in the `response_format` parameter.

To request multiple modalities (for example, both text and the generated image),
pass an array of format entries to `response_format` instead.

When you omit `response_format.mime_type`, any input image is opaque, and your
prompt does not request transparency, `gemini-nano-banana-3` defaults to
`image/jpeg`. Set `response_format.mime_type` to `"image/png"` when you need
lossless PNG output.

{% tabs %}
  {% tab label="Python" %}
  ```python
  interaction = client.interactions.create(
      model="gemini-nano-banana-3",
      input="Write a short poem about a starry night and generate an image of it.",
      response_format=[
          {"type": "text"},
          {"type": "image"},
      ],
  )
  ```

  {% /tab %}

  {% tab label="JavaScript" %}
  ```javascript
  const interaction = await ai.interactions.create({
    model: "gemini-nano-banana-3",
    input: "Write a short poem about a starry night and generate an image of it.",
    response_format: [
      { type: "text" },
      { type: "image" },
    ],
  });
  ```

  {% /tab %}



  {% tab label="REST" %}
  ```bash
  curl -s -X POST \
    "https://generativelanguage.googleapis.com/v1beta/interactions" \
    -H "x-goog-api-key: $GEMINI_API_KEY" \
    -H 'Content-Type: application/json' \
    -H "Api-Revision: 2026-05-20" \
    -d '{
      "model": "gemini-nano-banana-3",
      "input": "Write a short poem about a starry night and generate an image of it.",
      "response_format": [
        { "type": "text" },
        { "type": "image" }
      ]
    }'
  ```

  {% /tab %}

  {% tab label="CLI" %}
  ```bash
  gemini-api image "Write a short poem about a starry night and generate an image of it." \
    --body '{"response_format":[{"type":"text"},{"type":"image"}]}' \
    --raw-response -o json
  ```

  {% /tab %}

{% /tabs %}

### Aspect ratios and image size  {% id="aspect-ratios-and-image-size" %}

By default, the model matches the output image size to that of your input image,
or otherwise generates 1:1 squares. You can control the aspect ratio and the
size of the output image using the `aspect_ratio` and `image_size` fields under
`response_format` when `type` is set to `"image"`.

{% tabs %}
  {% tab label="Python" %}
  ```python
  interaction = client.interactions.create(
      model="gemini-nano-banana-3",
      input=prompt,
      response_format={
          "type": "image",
          "aspect_ratio": "16:9",
          "image_size": "2K",
      },
  )
  ```

  {% /tab %}

  {% tab label="JavaScript" %}
  ```javascript
  const interaction = await ai.interactions.create({
      model: "gemini-nano-banana-3",
      input: prompt,
      response_format: {
        type: "image",
        aspect_ratio: "16:9",
        image_size: "2K",
      },
    });
  ```

  {% /tab %}



  {% tab label="REST" %}
  ```bash
  curl -s -X POST \
    "https://generativelanguage.googleapis.com/v1beta/interactions" \
    -H "x-goog-api-key: $GEMINI_API_KEY" \
    -H 'Content-Type: application/json' \
    -H "Api-Revision: 2026-05-20" \
    -d '{
      "model": "gemini-nano-banana-3",
      "input": "Create a picture of a nano banana dish in a fancy restaurant with a Gemini theme",
      "response_format": {
        "type": "image",
        "aspect_ratio": "16:9",
        "image_size": "2K"
      }
    }'
  ```

  {% /tab %}

  {% tab label="CLI" %}
  ```bash
  gemini-api image "Create a picture of a nano banana dish in a fancy restaurant with a Gemini theme" \
    --aspect-ratio 16:9 \
    --image-size 2K \
    --out generated_image.png
  ```

  {% /tab %}

{% /tabs %}

The different ratios available and the size of the image generated are listed in
the following tables:

{% tabs %}
  {% tab label="Nano Banana 3" %}
  {% table %}
  * Aspect ratio {% align="left" %}
  * 1K resolution {% align="left" %}
  * 1K tokens {% align="left" %}
  * 2K resolution {% align="left" %}
  * 2K tokens {% align="left" %}
  * 4K resolution {% align="left" %}
  * 4K tokens {% align="left" %}
  * 8K resolution {% align="left" %}
  * 8K tokens {% align="left" %}

  ---

  * **1:1** {% align="left" %}
  * 1024x1024 {% align="left" %}
  * 1120 {% align="left" %}
  * 2048x2048 {% align="left" %}
  * 1680 {% align="left" %}
  * 4096x4096 {% align="left" %}
  * 3780 {% align="left" %}
  * 8192x8192 {% align="left" %}
  * 11340 {% align="left" %}

  ---

  * **1:4** {% align="left" %}
  * 512x2048 {% align="left" %}
  * 1120 {% align="left" %}
  * 1024x4096 {% align="left" %}
  * 1680 {% align="left" %}
  * 2048x8192 {% align="left" %}
  * 3780 {% align="left" %}
  * 4096x16384 {% align="left" %}
  * 11340 {% align="left" %}

  ---

  * **1:8** {% align="left" %}
  * 352x2816 {% align="left" %}
  * 1120 {% align="left" %}
  * 704x5632 {% align="left" %}
  * 1680 {% align="left" %}
  * 1408x11264 {% align="left" %}
  * 3780 {% align="left" %}
  * 2816x22528 {% align="left" %}
  * 11340 {% align="left" %}

  ---

  * **2:3** {% align="left" %}
  * 832x1248 {% align="left" %}
  * 1120 {% align="left" %}
  * 1664x2496 {% align="left" %}
  * 1680 {% align="left" %}
  * 3328x4992 {% align="left" %}
  * 3780 {% align="left" %}
  * 6656x9984 {% align="left" %}
  * 11340 {% align="left" %}

  ---

  * **3:2** {% align="left" %}
  * 1248x832 {% align="left" %}
  * 1120 {% align="left" %}
  * 2496x1664 {% align="left" %}
  * 1680 {% align="left" %}
  * 4992x3328 {% align="left" %}
  * 3780 {% align="left" %}
  * 9984x6656 {% align="left" %}
  * 11340 {% align="left" %}

  ---

  * **3:4** {% align="left" %}
  * 864x1152 {% align="left" %}
  * 1120 {% align="left" %}
  * 1752x2336 {% align="left" %}
  * 1680 {% align="left" %}
  * 3504x4672 {% align="left" %}
  * 3780 {% align="left" %}
  * 7008x9344 {% align="left" %}
  * 11340 {% align="left" %}

  ---

  * **4:1** {% align="left" %}
  * 2048x512 {% align="left" %}
  * 1120 {% align="left" %}
  * 4096x1024 {% align="left" %}
  * 1680 {% align="left" %}
  * 8192x2048 {% align="left" %}
  * 3780 {% align="left" %}
  * 16384x4096 {% align="left" %}
  * 11340 {% align="left" %}

  ---

  * **4:3** {% align="left" %}
  * 1152x864 {% align="left" %}
  * 1120 {% align="left" %}
  * 2336x1752 {% align="left" %}
  * 1680 {% align="left" %}
  * 4672x3504 {% align="left" %}
  * 3780 {% align="left" %}
  * 9344x7008 {% align="left" %}
  * 11340 {% align="left" %}

  ---

  * **4:5** {% align="left" %}
  * 895x1120 {% align="left" %}
  * 1120 {% align="left" %}
  * 1817x2272 {% align="left" %}
  * 1680 {% align="left" %}
  * 3634x4544 {% align="left" %}
  * 3780 {% align="left" %}
  * 7268x9088 {% align="left" %}
  * 11340 {% align="left" %}

  ---

  * **5:4** {% align="left" %}
  * 1120x895 {% align="left" %}
  * 1120 {% align="left" %}
  * 2272x1817 {% align="left" %}
  * 1680 {% align="left" %}
  * 4544x3634 {% align="left" %}
  * 3780 {% align="left" %}
  * 9088x7268 {% align="left" %}
  * 11340 {% align="left" %}

  ---

  * **8:1** {% align="left" %}
  * 2816x352 {% align="left" %}
  * 1120 {% align="left" %}
  * 5632x704 {% align="left" %}
  * 1680 {% align="left" %}
  * 11264x1408 {% align="left" %}
  * 3780 {% align="left" %}
  * 22528x2816 {% align="left" %}
  * 11340 {% align="left" %}

  ---

  * **9:16** {% align="left" %}
  * 756x1344 {% align="left" %}
  * 1120 {% align="left" %}
  * 1530x2720 {% align="left" %}
  * 1680 {% align="left" %}
  * 3060x5440 {% align="left" %}
  * 3780 {% align="left" %}
  * 6120x10880 {% align="left" %}
  * 11340 {% align="left" %}

  ---

  * **16:9** {% align="left" %}
  * 1344x756 {% align="left" %}
  * 1120 {% align="left" %}
  * 2720x1530 {% align="left" %}
  * 1680 {% align="left" %}
  * 5440x3060 {% align="left" %}
  * 3780 {% align="left" %}
  * 10880x6120 {% align="left" %}
  * 11340 {% align="left" %}

  ---

  * **21:9** {% align="left" %}
  * 1493x640 {% align="left" %}
  * 1120 {% align="left" %}
  * 3061x1312 {% align="left" %}
  * 1680 {% align="left" %}
  * 6122x2624 {% align="left" %}
  * 3780 {% align="left" %}
  * 12244x5248 {% align="left" %}
  * 11340 {% align="left" %}
  {% /table %}

  {% /tab %}

  {% tab label="Nano Banana 2.1" %}
  {% table %}
  * Aspect ratio {% align="left" %}
  * 1K resolution {% align="left" %}
  * 1K tokens {% align="left" %}
  * 2K resolution {% align="left" %}
  * 2K tokens {% align="left" %}
  * 4K resolution {% align="left" %}
  * 4K tokens {% align="left" %}

  ---

  * **1:1** {% align="left" %}
  * 1024x1024 {% align="left" %}
  * 1120 {% align="left" %}
  * 2048x2048 {% align="left" %}
  * 1680 {% align="left" %}
  * 4096x4096 {% align="left" %}
  * 2520 {% align="left" %}

  ---

  * **1:4** {% align="left" %}
  * 512x2048 {% align="left" %}
  * 1120 {% align="left" %}
  * 1024x4096 {% align="left" %}
  * 1680 {% align="left" %}
  * 2048x8192 {% align="left" %}
  * 2520 {% align="left" %}

  ---

  * **1:8** {% align="left" %}
  * 384x3072 {% align="left" %}
  * 1120 {% align="left" %}
  * 768x6144 {% align="left" %}
  * 1680 {% align="left" %}
  * 1536x12288 {% align="left" %}
  * 2520 {% align="left" %}

  ---

  * **2:3** {% align="left" %}
  * 848x1264 {% align="left" %}
  * 1120 {% align="left" %}
  * 1696x2528 {% align="left" %}
  * 1680 {% align="left" %}
  * 3392x5056 {% align="left" %}
  * 2520 {% align="left" %}

  ---

  * **3:2** {% align="left" %}
  * 1264x848 {% align="left" %}
  * 1120 {% align="left" %}
  * 2528x1696 {% align="left" %}
  * 1680 {% align="left" %}
  * 5056x3392 {% align="left" %}
  * 2520 {% align="left" %}

  ---

  * **3:4** {% align="left" %}
  * 896x1200 {% align="left" %}
  * 1120 {% align="left" %}
  * 1792x2400 {% align="left" %}
  * 1680 {% align="left" %}
  * 3584x4800 {% align="left" %}
  * 2520 {% align="left" %}

  ---

  * **4:1** {% align="left" %}
  * 2048x512 {% align="left" %}
  * 1120 {% align="left" %}
  * 4096x1024 {% align="left" %}
  * 1680 {% align="left" %}
  * 8192x2048 {% align="left" %}
  * 2520 {% align="left" %}

  ---

  * **4:3** {% align="left" %}
  * 1200x896 {% align="left" %}
  * 1120 {% align="left" %}
  * 2400x1792 {% align="left" %}
  * 1680 {% align="left" %}
  * 4800x3584 {% align="left" %}
  * 2520 {% align="left" %}

  ---

  * **4:5** {% align="left" %}
  * 928x1152 {% align="left" %}
  * 1120 {% align="left" %}
  * 1856x2304 {% align="left" %}
  * 1680 {% align="left" %}
  * 3712x4608 {% align="left" %}
  * 2520 {% align="left" %}

  ---

  * **5:4** {% align="left" %}
  * 1152x928 {% align="left" %}
  * 1120 {% align="left" %}
  * 2304x1856 {% align="left" %}
  * 1680 {% align="left" %}
  * 4608x3712 {% align="left" %}
  * 2520 {% align="left" %}

  ---

  * **8:1** {% align="left" %}
  * 3072x384 {% align="left" %}
  * 1120 {% align="left" %}
  * 6144x768 {% align="left" %}
  * 1680 {% align="left" %}
  * 12288x1536 {% align="left" %}
  * 2520 {% align="left" %}

  ---

  * **9:16** {% align="left" %}
  * 768x1376 {% align="left" %}
  * 1120 {% align="left" %}
  * 1536x2752 {% align="left" %}
  * 1680 {% align="left" %}
  * 3072x5504 {% align="left" %}
  * 2520 {% align="left" %}

  ---

  * **16:9** {% align="left" %}
  * 1376x768 {% align="left" %}
  * 1120 {% align="left" %}
  * 2752x1536 {% align="left" %}
  * 1680 {% align="left" %}
  * 5504x3072 {% align="left" %}
  * 2520 {% align="left" %}

  ---

  * **21:9** {% align="left" %}
  * 1584x672 {% align="left" %}
  * 1120 {% align="left" %}
  * 3168x1344 {% align="left" %}
  * 1680 {% align="left" %}
  * 6336x2688 {% align="left" %}
  * 2520 {% align="left" %}
  {% /table %}

  {% /tab %}

  {% tab label="3.1 Flash Image" %}
  {% table %}
  * Aspect ratio {% align="left" %}
  * 512px resolution {% align="left" %}
  * 0.5K tokens {% align="left" %}
  * 1K resolution {% align="left" %}
  * 1K tokens {% align="left" %}
  * 2K resolution {% align="left" %}
  * 2K tokens {% align="left" %}
  * 4K resolution {% align="left" %}
  * 4K tokens {% align="left" %}

  ---

  * **1:1** {% align="left" %}
  * 512x512 {% align="left" %}
  * 747 {% align="left" %}
  * 1024x1024 {% align="left" %}
  * 1120 {% align="left" %}
  * 2048x2048 {% align="left" %}
  * 1680 {% align="left" %}
  * 4096x4096 {% align="left" %}
  * 2520 {% align="left" %}

  ---

  * **1:4** {% align="left" %}
  * 256x1024 {% align="left" %}
  * 747 {% align="left" %}
  * 512x2048 {% align="left" %}
  * 1120 {% align="left" %}
  * 1024x4096 {% align="left" %}
  * 1680 {% align="left" %}
  * 2048x8192 {% align="left" %}
  * 2520 {% align="left" %}

  ---

  * **1:8** {% align="left" %}
  * 192x1536 {% align="left" %}
  * 747 {% align="left" %}
  * 384x3072 {% align="left" %}
  * 1120 {% align="left" %}
  * 768x6144 {% align="left" %}
  * 1680 {% align="left" %}
  * 1536x12288 {% align="left" %}
  * 2520 {% align="left" %}

  ---

  * **2:3** {% align="left" %}
  * 424x632 {% align="left" %}
  * 747 {% align="left" %}
  * 848x1264 {% align="left" %}
  * 1120 {% align="left" %}
  * 1696x2528 {% align="left" %}
  * 1680 {% align="left" %}
  * 3392x5056 {% align="left" %}
  * 2520 {% align="left" %}

  ---

  * **3:2** {% align="left" %}
  * 632x424 {% align="left" %}
  * 747 {% align="left" %}
  * 1264x848 {% align="left" %}
  * 1120 {% align="left" %}
  * 2528x1696 {% align="left" %}
  * 1680 {% align="left" %}
  * 5056x3392 {% align="left" %}
  * 2520 {% align="left" %}

  ---

  * **3:4** {% align="left" %}
  * 448x600 {% align="left" %}
  * 747 {% align="left" %}
  * 896x1200 {% align="left" %}
  * 1120 {% align="left" %}
  * 1792x2400 {% align="left" %}
  * 1680 {% align="left" %}
  * 3584x4800 {% align="left" %}
  * 2520 {% align="left" %}

  ---

  * **4:1** {% align="left" %}
  * 1024x256 {% align="left" %}
  * 747 {% align="left" %}
  * 2048x512 {% align="left" %}
  * 1120 {% align="left" %}
  * 4096x1024 {% align="left" %}
  * 1680 {% align="left" %}
  * 8192x2048 {% align="left" %}
  * 2520 {% align="left" %}

  ---

  * **4:3** {% align="left" %}
  * 600x448 {% align="left" %}
  * 747 {% align="left" %}
  * 1200x896 {% align="left" %}
  * 1120 {% align="left" %}
  * 2400x1792 {% align="left" %}
  * 1680 {% align="left" %}
  * 4800x3584 {% align="left" %}
  * 2520 {% align="left" %}

  ---

  * **4:5** {% align="left" %}
  * 464x576 {% align="left" %}
  * 747 {% align="left" %}
  * 928x1152 {% align="left" %}
  * 1120 {% align="left" %}
  * 1856x2304 {% align="left" %}
  * 1680 {% align="left" %}
  * 3712x4608 {% align="left" %}
  * 2520 {% align="left" %}

  ---

  * **5:4** {% align="left" %}
  * 576x464 {% align="left" %}
  * 747 {% align="left" %}
  * 1152x928 {% align="left" %}
  * 1120 {% align="left" %}
  * 2304x1856 {% align="left" %}
  * 1680 {% align="left" %}
  * 4608x3712 {% align="left" %}
  * 2520 {% align="left" %}

  ---

  * **8:1** {% align="left" %}
  * 1536x192 {% align="left" %}
  * 747 {% align="left" %}
  * 3072x384 {% align="left" %}
  * 1120 {% align="left" %}
  * 6144x768 {% align="left" %}
  * 1680 {% align="left" %}
  * 12288x1536 {% align="left" %}
  * 2520 {% align="left" %}

  ---

  * **9:16** {% align="left" %}
  * 384x688 {% align="left" %}
  * 747 {% align="left" %}
  * 768x1376 {% align="left" %}
  * 1120 {% align="left" %}
  * 1536x2752 {% align="left" %}
  * 1680 {% align="left" %}
  * 3072x5504 {% align="left" %}
  * 2520 {% align="left" %}

  ---

  * **16:9** {% align="left" %}
  * 688x384 {% align="left" %}
  * 747 {% align="left" %}
  * 1376x768 {% align="left" %}
  * 1120 {% align="left" %}
  * 2752x1536 {% align="left" %}
  * 1680 {% align="left" %}
  * 5504x3072 {% align="left" %}
  * 2520 {% align="left" %}

  ---

  * **21:9** {% align="left" %}
  * 792x168 {% align="left" %}
  * 747 {% align="left" %}
  * 1584x672 {% align="left" %}
  * 1120 {% align="left" %}
  * 3168x1344 {% align="left" %}
  * 1680 {% align="left" %}
  * 6336x2688 {% align="left" %}
  * 2520 {% align="left" %}
  {% /table %}

  {% /tab %}

  {% tab label="3 Pro Image" %}
  {% table %}
  * Aspect ratio {% align="left" %}
  * 1K resolution {% align="left" %}
  * 1K tokens {% align="left" %}
  * 2K resolution {% align="left" %}
  * 2K tokens {% align="left" %}
  * 4K resolution {% align="left" %}
  * 4K tokens {% align="left" %}

  ---

  * **1:1** {% align="left" %}
  * 1024x1024 {% align="left" %}
  * 1120 {% align="left" %}
  * 2048x2048 {% align="left" %}
  * 1120 {% align="left" %}
  * 4096x4096 {% align="left" %}
  * 2000 {% align="left" %}

  ---

  * **2:3** {% align="left" %}
  * 848x1264 {% align="left" %}
  * 1120 {% align="left" %}
  * 1696x2528 {% align="left" %}
  * 1120 {% align="left" %}
  * 3392x5056 {% align="left" %}
  * 2000 {% align="left" %}

  ---

  * **3:2** {% align="left" %}
  * 1264x848 {% align="left" %}
  * 1120 {% align="left" %}
  * 2528x1696 {% align="left" %}
  * 1120 {% align="left" %}
  * 5056x3392 {% align="left" %}
  * 2000 {% align="left" %}

  ---

  * **3:4** {% align="left" %}
  * 896x1200 {% align="left" %}
  * 1120 {% align="left" %}
  * 1792x2400 {% align="left" %}
  * 1120 {% align="left" %}
  * 3584x4800 {% align="left" %}
  * 2000 {% align="left" %}

  ---

  * **4:3** {% align="left" %}
  * 1200x896 {% align="left" %}
  * 1120 {% align="left" %}
  * 2400x1792 {% align="left" %}
  * 1120 {% align="left" %}
  * 4800x3584 {% align="left" %}
  * 2000 {% align="left" %}

  ---

  * **4:5** {% align="left" %}
  * 928x1152 {% align="left" %}
  * 1120 {% align="left" %}
  * 1856x2304 {% align="left" %}
  * 1120 {% align="left" %}
  * 3712x4608 {% align="left" %}
  * 2000 {% align="left" %}

  ---

  * **5:4** {% align="left" %}
  * 1152x928 {% align="left" %}
  * 1120 {% align="left" %}
  * 2304x1856 {% align="left" %}
  * 1120 {% align="left" %}
  * 4608x3712 {% align="left" %}
  * 2000 {% align="left" %}

  ---

  * **9:16** {% align="left" %}
  * 768x1376 {% align="left" %}
  * 1120 {% align="left" %}
  * 1536x2752 {% align="left" %}
  * 1120 {% align="left" %}
  * 3072x5504 {% align="left" %}
  * 2000 {% align="left" %}

  ---

  * **16:9** {% align="left" %}
  * 1376x768 {% align="left" %}
  * 1120 {% align="left" %}
  * 2752x1536 {% align="left" %}
  * 1120 {% align="left" %}
  * 5504x3072 {% align="left" %}
  * 2000 {% align="left" %}

  ---

  * **21:9** {% align="left" %}
  * 1584x672 {% align="left" %}
  * 1120 {% align="left" %}
  * 3168x1344 {% align="left" %}
  * 1120 {% align="left" %}
  * 6336x2688 {% align="left" %}
  * 2000 {% align="left" %}
  {% /table %}

  {% /tab %}

  {% tab label="Gemini 2.5 Flash Image" %}
  {% table %}
  * Aspect ratio
  * Resolution
  * Tokens

  ---

  * 1:1
  * 1024x1024
  * 1290

  ---

  * 2:3
  * 832x1248
  * 1290

  ---

  * 3:2
  * 1248x832
  * 1290

  ---

  * 3:4
  * 864x1184
  * 1290

  ---

  * 4:3
  * 1184x864
  * 1290

  ---

  * 4:5
  * 896x1152
  * 1290

  ---

  * 5:4
  * 1152x896
  * 1290

  ---

  * 9:16
  * 768x1344
  * 1290

  ---

  * 16:9
  * 1344x768
  * 1290

  ---

  * 21:9
  * 1536x672
  * 1290
  {% /table %}

  {% /tab %}

{% /tabs %}

`gemini-nano-banana-3` defines resolution tiers by pixel area rather than
standard UHD dimensions, so `16:9` at `8K` outputs `10880x6120` (~66.6 MP,
area-equivalent to `8192x8192`).

## When to use Imagen  {% id="choose-a-model" %}

{% callout type="warning" %}
  Imagen models are shut down. Use Nano Banana models for all image generation tasks.

{% /callout %}

Imagen is shut down and no longer available through the Gemini API. Use Nano Banana for image generation and editing.

## What's next  {% id="what-is-next" %}

* Check out the [Veo guide](/docs/video) to learn how to generate
  videos with the Gemini API.

* To learn more about Gemini models, see [Gemini models](/docs/models).


