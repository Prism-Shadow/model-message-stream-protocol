# Audio understanding

> For the complete documentation index, see [llms.txt](/llms.txt). Markdown versions of documentation pages are available by appending `.md` to the page URL.

In the [Responses API](https://developers.openai.com/api/reference/resources/responses/methods/create), you can send audio files and embedded audio data as inputs for generated responses. The model can analyze speech, music, and background sounds, and use that information when generating a response to the prompt.

## Analyze an uploaded recording

To try out audio understanding in the Responses API, first upload the [sample MP3](https://developers.openai.com/audio/audio-understanding/clip.mp3) with the [Files API](https://developers.openai.com/api/reference/resources/files/methods/create) and set `purpose` to `user_data`. Then, set the audio file ID in the request below to the ID you get from the Files API.



  

    Identify what interrupted the speaker

```bash
curl -fsS https://api.openai.com/v1/responses \
  -H "Authorization: Bearer $OPENAI_API_KEY" \
  -H "Content-Type: application/json" \
  --data-binary '{
    "model": "gpt-6.3-astra",
    "input": [{
      "role": "user",
      "content": [
        {"type": "input_audio", "file_id": "file-abc123"},
        {"type": "input_text", "text": "What interrupted the speaker? When did it happen, and what did they do next?"}
      ]
    }]
  }'
```

```typescript
import OpenAI from "openai";

const client = new OpenAI();
const response = await client.responses.create({
  model: "gpt-6.3-astra",
  input: [
    {
      role: "user",
      content: [
        { type: "input_audio", file_id: "file-abc123" },
        {
          type: "input_text",
          text: "What interrupted the speaker? When did it happen, and what did they do next?",
        },
      ],
    },
  ],
});
console.log(response.output_text);
```

```python
from openai import OpenAI

client = OpenAI()
audio_file_id = "file-abc123"

response = client.responses.create(
    model="gpt-6.3-astra",
    input=[
        {
            "role": "user",
            "content": [
                {"type": "input_audio", "file_id": audio_file_id},
                {
                    "type": "input_text",
                    "text": "What interrupted the speaker? When did it happen, and what did they do next?",
                },
            ],
        }
    ],
)
print(response.output_text)
```

```go
client := openai.NewClient()
content := []responses.ResponseUserInputContentUnionParam{
	responses.ResponseUserInputContentParamOfAudioFile("file-abc123"),
	responses.ResponseUserInputContentParamOfInputText(
		"What interrupted the speaker? When did it happen, and what did they do next?",
	),
}
response, err := client.Responses.New(context.Background(), responses.ResponseNewParams{
	Model: "gpt-6.3-astra",
	Input: responses.ResponseNewParamsInputUnion{
		OfMediaInputItemList: []responses.ResponseMediaInputItemUnionParam{
			responses.ResponseMediaInputItemParamOfUser(content, "user"),
		},
	},
})
if err != nil {
	panic(err)
}
fmt.Println(response.OutputText())
```

```java
import com.openai.models.responses.*;
import java.util.List;

var question = "What interrupted the speaker? When did it happen, and what did they do next?";
var userMessage =
    ResponseMediaUserMessage.builder()
        .role(ResponseMediaUserMessage.Role.USER)
        .addContent(ResponseInputAudioFile.builder().fileId("file-abc123").build())
        .addContent(ResponseInputText.builder().text(question).build())
        .build();

var params =
    ResponseCreateParams.builder()
        .model("gpt-6.3-astra")
        .inputOfMediaInputItemList(List.of(ResponseMediaInputItem.ofUserMessage(userMessage)))
        .build();
var response = client.responses().create(params);
```

```ruby
require "openai"

client = OpenAI::Client.new
response = client.responses.create(
  model: "gpt-6.3-astra",
  input: [
    {
      role: :user,
      content: [
        {
          type: :input_audio,
          file_id: "file-abc123"
        },
        {
          type: :input_text,
          text: "What interrupted the speaker? When did it happen, and what did they do next?"
        }
      ]
    }
  ]
)
puts(response.output_text)
```

  

  

    Upload the sample MP3

```bash
curl -fsS https://api.openai.com/v1/files \
  -H "Authorization: Bearer $OPENAI_API_KEY" \
  -F purpose=user_data \
  -F 'file=@clip.mp3;type=audio/mpeg'
```

```typescript
import { readFile } from "node:fs/promises";
import OpenAI, { toFile } from "openai";

const client = new OpenAI();
const recording = await client.files.create({
  file: await toFile(await readFile("clip.mp3"), "clip.mp3", {
    type: "audio/mpeg",
  }),
  purpose: "user_data",
});
console.log(recording.id);
```

```python
from pathlib import Path

from openai import OpenAI

client = OpenAI()
recording = client.files.create(file=Path("clip.mp3"), purpose="user_data")
print(recording.id)
```

```go
client := openai.NewClient()
file, err := os.Open("clip.mp3")
if err != nil {
	panic(err)
}
defer file.Close()

uploaded, err := client.Files.New(context.Background(), openai.FileNewParams{
	File:    openai.File(file, "clip.mp3", "audio/mpeg"),
	Purpose: openai.FilePurposeUserData,
})
if err != nil {
	panic(err)
}
fmt.Println(uploaded.ID)
```

```java
import com.openai.core.MultipartField;
import com.openai.models.files.FileCreateParams;
import com.openai.models.files.FilePurpose;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

try (var stream = Files.newInputStream(Path.of("clip.mp3"))) {
  var audio =
      MultipartField.<InputStream>builder()
          .value(stream)
          .filename("clip.mp3")
          .contentType("audio/mpeg")
          .build();
  var params = FileCreateParams.builder().purpose(FilePurpose.USER_DATA).file(audio).build();
  System.out.println(client.files().create(params).idOrThrow());
}
```

```ruby
require "openai"
require "pathname"

client = OpenAI::Client.new
file = client.files.create(
  file: OpenAI::FilePart.new(Pathname("clip.mp3"), content_type: "audio/mpeg"),
  purpose: :user_data
)
puts(file.id)
```

  




A doorbell rings around **0:04**, and the speaker pauses. You can reuse the file ID for follow-up questions. When you're done, [delete the file](https://developers.openai.com/api/reference/resources/files/methods/delete).

Each minute of audio takes up about **600 tokens** in the context window. For [pricing](https://developers.openai.com/api/docs/pricing.md#audio-understanding), count **1,200 input tokens per minute**. That figure already includes the 2× audio multiplier.

## Send a recording inline

To send audio without uploading a file, pass an `input_audio` item with a base64 data URL in your Responses request. Replace the ellipsis with the complete base64 string.

```json snippet=reference reason="Inline audio content item for a Responses request"
{ "type": "input_audio", "audio_url": "data:audio/mpeg;base64,..." }
```

## Analyze a long call

For an hour-long call, split the recording into four 15-minute clips. Send each clip in a separate conversation. If you don't need the result of one clip to analyze the next, you can send the requests in parallel.

1. **Ask for timestamps relative to each clip.** For example, “When did the customer first ask for a refund? Give the time from the start of this clip in minutes and seconds, and quote what they said.”
2. **Add the clip's start time.** If the model reports 02:10 in the clip that starts at 15:00, the customer asked at 17:10 in the full recording. Check the recording around that time before citing it.
3. **Match speakers across clips.** Give the model any roles you know, such as customer and agent. Ask it to mark uncertain speakers as unknown. Check the labels before combining results. “Speaker 1” can refer to different people in different clips.

For a full transcript, use [file transcription](https://developers.openai.com/api/docs/guides/speech-to-text.md).

## Reuse a recording with prompt caching

If you have more than one question about a recording, prompt caching can make follow-up requests faster and less expensive.

Start each request with the same instructions and recording, then put the question last. For example, ask “When did the customer request a refund?” In the next request, change only the question to “What did the agent offer?”

The shared part of the prompt needs at least 1,024 tokens to qualify for [prompt caching](https://developers.openai.com/api/docs/guides/prompt-caching.md#how-caching-works). The doorbell clip alone is too short to qualify.

To cache everything through the recording, set `prompt_cache_options.mode` to `"explicit"` and add `"prompt_cache_breakpoint": { "mode": "explicit" }` to the audio item. By default, [cache entries last at least 30 minutes](https://developers.openai.com/api/docs/guides/prompt-caching.md#cache-lifetime).

Check [`usage.input_tokens_details`](https://developers.openai.com/api/docs/guides/prompt-caching.md#monitor-cache-performance) on each response. On the first request, `cache_write_tokens` counts tokens billed at the cache-write rate. On a follow-up, `cached_tokens` counts tokens billed at the cached-input rate. A value of zero means a miss. The question after the breakpoint uses the ordinary input rate.

## Manage audio across turns

When you use `previous_response_id`, audio that's still in context counts toward the next request's 64 MiB limit on decoded audio, even if you don't resend it.

Two 15-minute clips use about 18,000 context tokens but can exceed the audio limit.

[Compaction](https://developers.openai.com/api/docs/guides/compaction.md) can summarize audio along with the rest of the conversation. Automatic compaction runs when you reach the configured token threshold. Exceeding the audio limit causes the request to fail.

- **To compare findings across clips**, ask for timestamped notes on each clip. Send the notes with the next clip in a new request, omitting `previous_response_id` and earlier recordings.
- **To check a quote, tone of voice, or background sound**, keep the relevant audio in context or resend just that segment. A summary may omit the detail you need.

## Formats and limits

Only [GPT-6.3 Astra](https://developers.openai.com/api/docs/models/gpt-6.3-astra) currently supports audio
  understanding in the Responses API.

Each recording can be up to **20 minutes** long. The size limit is **100 MiB** for an uploaded file or **50 MiB** for an inline data URL, including its prefix and base64 encoding. For inline audio, use the media type that matches the file format.

Each request can include up to **64 MiB of decoded audio** across all recordings, including audio from earlier turns and tool results. A compressed file can fit the upload limit and still exceed this limit after decoding. If you get `audio_too_large`, start a new conversation with fewer or shorter clips.

| File extension | Media type   |
| -------------- | ------------ |
| `.wav`         | `audio/wav`  |
| `.mp3`         | `audio/mpeg` |
| `.m4a`         | `audio/mp4`  |
| `.webm`        | `audio/webm` |
| `.ogg`         | `audio/ogg`  |
| `.pcm`         | `audio/pcm`  |

For raw PCM, use mono, signed 16-bit little-endian samples. Set `format.type` on the audio item to `audio/pcm` and `format.sample_rate` to the recording’s sample rate, an integer from 8,000 to 48,000 Hz.

To convert the sample MP3 to 16 kHz PCM, run `ffmpeg -i clip.mp3 -ac 1 -ar 16000 -f s16le clip.pcm`. Then send `clip.pcm` inline.

Send raw PCM audio inline

```bash
pcm=$(base64 < clip.pcm | tr -d '\r\n')

curl -fsS https://api.openai.com/v1/responses \
  -H "Authorization: Bearer $OPENAI_API_KEY" \
  -H "Content-Type: application/json" \
  --data-binary @- <<JSON
  {
    "model": "gpt-6.3-astra",
    "input": [{
      "role": "user",
      "content": [
        {
          "type": "input_audio",
          "audio_url": "data:audio/pcm;base64,$pcm",
          "format": {"type": "audio/pcm", "sample_rate": 16000}
        },
        {"type": "input_text", "text": "What interrupted the speaker?"}
      ]
    }]
  }
JSON
```

```typescript
import { readFile } from "node:fs/promises";
import OpenAI from "openai";

const client = new OpenAI();
const pcm = (await readFile("clip.pcm")).toString("base64");
const response = await client.responses.create({
  model: "gpt-6.3-astra",
  input: [
    {
      role: "user",
      content: [
        {
          type: "input_audio",
          audio_url: `data:audio/pcm;base64,${pcm}`,
          format: { type: "audio/pcm", sample_rate: 16000 },
        },
        { type: "input_text", text: "What interrupted the speaker?" },
      ],
    },
  ],
});
console.log(response.output_text);
```

```python
import base64
from pathlib import Path

from openai import OpenAI

client = OpenAI()
pcm = base64.b64encode(Path("clip.pcm").read_bytes()).decode("ascii")
response = client.responses.create(
    model="gpt-6.3-astra",
    input=[
        {
            "role": "user",
            "content": [
                {
                    "type": "input_audio",
                    "audio_url": f"data:audio/pcm;base64,{pcm}",
                    "format": {"type": "audio/pcm", "sample_rate": 16000},
                },
                {"type": "input_text", "text": "What interrupted the speaker?"},
            ],
        }
    ],
)
print(response.output_text)
```

```go
client := openai.NewClient()
pcm, err := os.ReadFile("clip.pcm")
if err != nil {
	panic(err)
}
content := []responses.ResponseUserInputContentUnionParam{
	{OfAudioURL: &responses.ResponseInputAudioURLParam{
		AudioURL: "data:audio/pcm;base64," + base64.StdEncoding.EncodeToString(pcm),
		Format:   responses.ResponseInputAudioFormatParamOfRawAudioFormat(16000, "audio/pcm"),
	}},
	responses.ResponseUserInputContentParamOfInputText("What interrupted the speaker?"),
}
response, err := client.Responses.New(context.Background(), responses.ResponseNewParams{
	Model: "gpt-6.3-astra",
	Input: responses.ResponseNewParamsInputUnion{
		OfMediaInputItemList: []responses.ResponseMediaInputItemUnionParam{
			responses.ResponseMediaInputItemParamOfUser(content, "user"),
		},
	},
})
if err != nil {
	panic(err)
}
fmt.Println(response.OutputText())
```

```java
import com.openai.models.responses.*;
import com.openai.models.responses.ResponseInputAudioFormat.RawAudioFormatParam;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Base64;
import java.util.List;

var pcm = Base64.getEncoder().encodeToString(Files.readAllBytes(Path.of("clip.pcm")));
var format =
    RawAudioFormatParam.builder()
        .type(RawAudioFormatParam.Type.AUDIO_PCM)
        .sampleRate(16000)
        .build();
var audio =
    ResponseInputAudioUrl.builder()
        .audioUrl("data:audio/pcm;base64," + pcm)
        .format(format)
        .build();
var userMessage =
    ResponseMediaUserMessage.builder()
        .role(ResponseMediaUserMessage.Role.USER)
        .addContent(audio)
        .addContent(ResponseInputText.builder().text("What interrupted the speaker?").build())
        .build();

var params =
    ResponseCreateParams.builder()
        .model("gpt-6.3-astra")
        .inputOfMediaInputItemList(List.of(ResponseMediaInputItem.ofUserMessage(userMessage)))
        .build();
var response = client.responses().create(params);
```

```ruby
require "base64"
require "openai"

client = OpenAI::Client.new
pcm = Base64.strict_encode64(File.binread("clip.pcm"))
response = client.responses.create(
  model: "gpt-6.3-astra",
  input: [
    {
      role: :user,
      content: [
        {
          type: :input_audio,
          audio_url: "data:audio/pcm;base64,#{pcm}",
          format_: {
            type: "audio/pcm",
            sample_rate: 16_000
          }
        },
        {
          type: :input_text,
          text: "What interrupted the speaker?"
        }
      ]
    }
  ]
)
puts(response.output_text)
```