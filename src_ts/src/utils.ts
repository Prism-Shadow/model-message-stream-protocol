// Copyright 2025 Prism Shadow. and/or its affiliates
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

import { createHash } from "crypto";

import { CLIENT_CREDENTIALS, environmentCredential } from "./credentials";
import { ApiKeyRequiredError, InvalidMessageError } from "./errors";
import { ModalityCounts, sumModalityCounts, UsageMetadata } from "./types";

/**
 * One usage bucket from a vendor's total and the media tokens its details list (MMSP-RFC-0012
 * §3): each medium in its own key and the rest of the total, the text, in `text`. A total below
 * the media it should hold left them out, so it is the text alone.
 *
 * @param total - The bucket's total as the vendor reports it.
 * @param media - The image, video and audio tokens of the vendor's breakdown; a missing one is 0.
 * @returns The bucket split by modality, with no tool calls.
 */
export function splitModalityCounts(
  total: number,
  media: {
    image?: number | null;
    video?: number | null;
    audio?: number | null;
  },
): ModalityCounts {
  const image = media.image ?? 0;
  const video = media.video ?? 0;
  const audio = media.audio ?? 0;
  const mediaTokens = image + video + audio;
  return {
    text: total >= mediaTokens ? total - mediaTokens : total,
    image,
    video,
    audio,
    tool: 0,
  };
}

/**
 * Fix the usage metadata for OpenRouter.
 *
 * OpenRouter occasionally does not include the reasoning tokens to the completion tokens.
 *
 * @param usageMetadata - The usage metadata.
 * @param baseUrl - The API URL.
 * @returns The fixed usage metadata.
 */
export function fixOpenrouterUsageMetadata(
  usageMetadata: UsageMetadata,
  baseUrl: string,
): UsageMetadata {
  const fixedUsageMetadata = { ...usageMetadata };
  // the response's text is what remains of the completion tokens after the reasoning (and any
  // media), so it falls below zero when the reasoning was left out of them
  const response = fixedUsageMetadata.response_tokens;
  if (baseUrl.includes("openrouter.ai") && response && response.text < 0) {
    fixedUsageMetadata.response_tokens = {
      ...response,
      text:
        response.text + sumModalityCounts(fixedUsageMetadata.thoughts_tokens),
    };
  }

  return fixedUsageMetadata;
}

/**
 * The key and the endpoint a client is built with; every client resolves them here. A key passed
 * in is used, with the base URL passed in, else `<P>_BASE_URL`. Without one, environmentCredential
 * decides: the environment's key is read for the endpoint the environment names or for the
 * client's default endpoint, any other base URL is refused, and a client of an open server (`mmsp`,
 * `openai-chat-vllm-adapter`) calls it keyless.
 *
 * @param client - The client's class name, for the error
 * @param clientType - The client type whose row of CLIENT_CREDENTIALS the client reads
 * @param options - The key and the base URL passed to the client
 * @returns The key and the base URL to build the SDK client with; either may be undefined, and an
 *   undefined base URL is the client's default endpoint
 * @throws ApiKeyRequiredError for a base URL passed without a key that the environment's key may
 *   not go to
 */
export function resolveCredentials(
  client: string,
  clientType: string,
  options: { apiKey?: string; baseUrl?: string | null },
): { apiKey: string | undefined; baseUrl: string | undefined } {
  const baseUrl =
    options.baseUrl ||
    process.env[CLIENT_CREDENTIALS[clientType].baseUrlEnv] ||
    undefined;
  if (options.apiKey) {
    return { apiKey: options.apiKey, baseUrl };
  }
  const credential = environmentCredential(clientType, options.baseUrl);
  if (credential?.kind === "env") {
    return { apiKey: process.env[credential.apiKeyEnv] || undefined, baseUrl };
  }
  if (credential?.kind === "keyless") {
    return { apiKey: undefined, baseUrl };
  }
  throw new ApiKeyRequiredError({
    client,
    clientType,
    baseUrl: options.baseUrl as string,
  });
}

/** The options openaiClientOptions hands the OpenAI SDK besides the key and the endpoint. */
export interface OpenaiEnvironmentOptions {
  organization?: null;
  project?: null;
  adminAPIKey?: null;
  webhookSecret?: null;
  defaultHeaders?: Record<string, string | null>;
}

// The names of the headers OPENAI_CUSTOM_HEADERS lists, one `Name: value` per line, as the OpenAI SDK
// parses the variable.
function openaiEnvironmentHeaderNames(): string[] {
  return (process.env.OPENAI_CUSTOM_HEADERS || "")
    .split("\n")
    .filter((line) => line.includes(":"))
    .map((line) => line.substring(0, line.indexOf(":")).trim());
}

/**
 * The options besides its key and its endpoint that a client hands the OpenAI SDK. The SDK fills
 * what it is not handed from OpenAI's environment: the organization (OPENAI_ORG_ID), the project
 * (OPENAI_PROJECT_ID), the admin key (OPENAI_ADMIN_KEY), the webhook secret (OPENAI_WEBHOOK_SECRET),
 * and every header OPENAI_CUSTOM_HEADERS lists. Like OPENAI_API_KEY, all of it goes only where the
 * environment's key goes: to the endpoint of an OpenAI client handed no base URL or OpenAI's own
 * default endpoint (environmentCredential says `env`). For any other endpoint (a gateway, a vLLM
 * server, another vendor's API) each is handed explicitly so that none is sent: null for the four
 * options and for each header the variable lists, except an Authorization header, which would
 * replace the client's own key and is handed that key instead. The headers passed to the client
 * win over both.
 *
 * @param clientType - The client type whose row of CLIENT_CREDENTIALS the client reads
 * @param options - The base URL passed to the client, the key it builds the SDK with, and the
 *   headers passed to it
 * @returns The options to spread into the OpenAI SDK's
 */
export function openaiClientOptions(
  clientType: string,
  options: {
    baseUrl?: string | null;
    apiKey?: string;
    defaultHeaders?: Record<string, string>;
  },
): OpenaiEnvironmentOptions {
  const credential = environmentCredential(clientType, options.baseUrl);
  if (
    CLIENT_CREDENTIALS[clientType].apiKeyEnv === "OPENAI_API_KEY" &&
    credential?.kind === "env"
  ) {
    return { defaultHeaders: options.defaultHeaders };
  }
  const environmentHeaders = Object.fromEntries(
    openaiEnvironmentHeaderNames().map((name) => [
      name,
      name.toLowerCase() === "authorization" && options.apiKey
        ? `Bearer ${options.apiKey}`
        : null,
    ]),
  );
  return {
    organization: null,
    project: null,
    adminAPIKey: null,
    webhookSecret: null,
    defaultHeaders: { ...environmentHeaders, ...options.defaultHeaders },
  };
}

/**
 * Whether MMSP_DEBUG asks the clients to fail loudly on output they do not recognize.
 *
 * Streaming clients skip an unrecognized event so that a gateway's own frames cannot
 * kill a long generation. The same silence hides a genuinely new provider event, so the
 * guards stay one environment variable away.
 *
 * @returns Whether debug mode is on.
 */
export function isDebugEnabled(): boolean {
  const flag = (process.env.MMSP_DEBUG || "").trim().toLowerCase();
  return !["", "0", "false", "no", "off"].includes(flag);
}

/**
 * The prompt cache key a session id goes out as (MMSP-RFC-0011).
 *
 * OpenAI's Responses API refuses a key of more than 64 characters, counted in code points,
 * and so do OpenAI's models behind OpenRouter. A longer id goes out as its SHA-256 hex
 * digest, which has 64 and keeps one session on one key.
 *
 * @param sessionId - The session id of the request, not empty.
 * @returns The session id when it has at most 64 characters, else its SHA-256 hex digest.
 */
export function promptCacheKey(sessionId: string): string {
  // code points, as Python's len counts them, not the UTF-16 units of length
  if (Array.from(sessionId).length <= 64) {
    return sessionId;
  }
  return createHash("sha256").update(sessionId, "utf8").digest("hex");
}

/** Pixel dimensions read from an image header. */
export interface ImageDimensions {
  width: number;
  height: number;
}

/**
 * Read the pixel dimensions from the header of a PNG, JPEG, GIF or WebP image.
 *
 * Only the header is inspected, so the bytes may be a prefix of the file; a
 * prefix that ends before the dimensions are reached reads as unrecognized.
 *
 * @param bytes - The image bytes, or a prefix of them.
 * @returns The dimensions, or null when the bytes are not a recognized image.
 */
export function imageDimensions(bytes: Buffer): ImageDimensions | null {
  // PNG: an 8-byte signature, then the IHDR chunk with width and height
  if (
    bytes.length >= 24 &&
    bytes.toString("latin1", 0, 8) === "\x89PNG\r\n\x1a\n" &&
    bytes.toString("latin1", 12, 16) === "IHDR"
  ) {
    return { width: bytes.readUInt32BE(16), height: bytes.readUInt32BE(20) };
  }

  // GIF: the logical screen size follows the 6-byte signature
  if (
    bytes.length >= 10 &&
    ["GIF87a", "GIF89a"].includes(bytes.toString("latin1", 0, 6))
  ) {
    return { width: bytes.readUInt16LE(6), height: bytes.readUInt16LE(8) };
  }

  // WebP: a RIFF container whose first chunk names the bitstream flavour
  if (
    bytes.length >= 30 &&
    bytes.toString("latin1", 0, 4) === "RIFF" &&
    bytes.toString("latin1", 8, 12) === "WEBP"
  ) {
    const chunk = bytes.toString("latin1", 12, 16);
    if (
      chunk === "VP8 " &&
      bytes[23] === 0x9d &&
      bytes[24] === 0x01 &&
      bytes[25] === 0x2a
    ) {
      // lossy: a 3-byte frame tag and the key frame start code precede the size,
      // whose top two bits are a scaling hint
      return {
        width: bytes.readUInt16LE(26) & 0x3fff,
        height: bytes.readUInt16LE(28) & 0x3fff,
      };
    }
    if (chunk === "VP8L" && bytes[20] === 0x2f) {
      // lossless: 14 bits of width minus one, then 14 bits of height minus one
      const bits = bytes.readUInt32LE(21);
      return {
        width: (bits & 0x3fff) + 1,
        height: ((bits >>> 14) & 0x3fff) + 1,
      };
    }
    if (chunk === "VP8X") {
      // extended: the canvas size minus one, 24 bits each, after the flags
      return {
        width: bytes.readUIntLE(24, 3) + 1,
        height: bytes.readUIntLE(27, 3) + 1,
      };
    }
    return null;
  }

  // JPEG: walk the marker segments to the first frame header (SOFn)
  if (bytes.length >= 4 && bytes[0] === 0xff && bytes[1] === 0xd8) {
    let offset = 2;
    while (offset + 3 < bytes.length) {
      if (bytes[offset] !== 0xff) {
        return null;
      }
      const marker = bytes[offset + 1];
      if (marker === 0xff) {
        // fill byte ahead of a marker
        offset += 1;
        continue;
      }
      if (
        marker === 0x01 ||
        marker === 0xd8 ||
        (marker >= 0xd0 && marker <= 0xd7)
      ) {
        // TEM, SOI and RSTn stand alone, without a length
        offset += 2;
        continue;
      }
      if (marker === 0xd9 || marker === 0xda) {
        // end of image, or scan data before any frame header
        return null;
      }
      const frameHeader =
        marker >= 0xc0 &&
        marker <= 0xcf &&
        marker !== 0xc4 &&
        marker !== 0xc8 &&
        marker !== 0xcc;
      if (frameHeader) {
        if (offset + 8 >= bytes.length) {
          return null;
        }
        // length, precision, then height before width
        return {
          width: bytes.readUInt16BE(offset + 7),
          height: bytes.readUInt16BE(offset + 5),
        };
      }
      offset += 2 + bytes.readUInt16BE(offset + 2);
    }
    return null;
  }

  return null;
}

/**
 * The patch count above which the OpenAI vision API rejects an image instead
 * of resizing it (Images and vision guide, "Choose an image detail level":
 * https://developers.openai.com/api/docs/guides/images-vision).
 */
const OPENAI_PATCH_LIMIT = 30000;

/**
 * The longest side the OpenAI vision API keeps at `original` detail; a larger
 * image is scaled down to fit it before the patches are counted (the same
 * guide, model sizing table).
 */
const OPENAI_ORIGINAL_MAX_SIDE = 65535;

/**
 * The OpenAI generations whose default `auto` detail sizes an image as
 * `original`.
 */
const ORIGINAL_DETAIL_BY_DEFAULT = ["gpt-5.6", "gpt-6"];

/**
 * Base64 characters decoded first: 48 bytes, enough for any PNG, GIF or WebP
 * header. A JPEG's frame header may sit behind metadata segments, so its
 * window grows by the factor below until the header is found or the payload
 * runs out.
 */
const HEADER_PROBE_CHARS = 64;
const HEADER_WINDOW_GROWTH = 4;

/**
 * Locate the payload of a base64 data URL.
 *
 * @param dataUrl - The URL.
 * @returns The index of the payload's first character, or -1 when the URL is
 *   not a base64 data URL.
 */
function base64PayloadStart(dataUrl: string): number {
  if (!dataUrl.startsWith("data:")) {
    return -1;
  }
  const comma = dataUrl.indexOf(",");
  if (comma < 0) {
    return -1;
  }
  // the token is case-insensitive and may follow a space, as a browser reads it
  const params = dataUrl
    .slice(5, comma)
    .split(";")
    .map((param) => param.trim().toLowerCase());
  return params.includes("base64") ? comma + 1 : -1;
}

/**
 * Whether the OpenAI vision API would reject an image at `original` detail.
 *
 * The API covers an image with 32-pixel patches and rejects one that needs
 * more than 30,000 of them after its own resizing; at `original` detail the
 * only resizing is the 65,535-pixel cap on either side. Only a base64 data URL
 * can be measured here: an HTTP(S) URL answers false. The Responses clients
 * pass such a URL through for the API to fetch; the Chat client fetches it
 * into a data URL first, so it measures the fetched bytes.
 *
 * @param imageUrl - The image URL.
 * @returns Whether the API would reject the image.
 */
export function exceedsOpenaiPatchLimit(imageUrl: string): boolean {
  const start = base64PayloadStart(imageUrl);
  if (start < 0) {
    return false;
  }
  // Decode a growing prefix rather than the whole payload. Node's decoder
  // skips whitespace, accepts the URL-safe alphabet and yields the bytes that
  // are complete at a cut, so the window is sliced by character count alone.
  let size: ImageDimensions | null = null;
  for (let chars = HEADER_PROBE_CHARS; ; chars *= HEADER_WINDOW_GROWTH) {
    const bytes = Buffer.from(imageUrl.slice(start, start + chars), "base64");
    size = imageDimensions(bytes);
    if (
      size !== null ||
      bytes[0] !== 0xff ||
      bytes[1] !== 0xd8 ||
      start + chars >= imageUrl.length
    ) {
      break;
    }
  }
  if (size === null) {
    return false;
  }

  let { width, height } = size;
  const longest = Math.max(width, height);
  if (longest > OPENAI_ORIGINAL_MAX_SIDE) {
    width = Math.round((width * OPENAI_ORIGINAL_MAX_SIDE) / longest);
    height = Math.round((height * OPENAI_ORIGINAL_MAX_SIDE) / longest);
  }
  return Math.ceil(width / 32) * Math.ceil(height / 32) > OPENAI_PATCH_LIMIT;
}

/**
 * The container types the OpenAI Responses API reads audio in, by the MIME types that name them:
 * WAV, MP3, M4A, WebM and Ogg, whose container carries its own format
 * (developers.openai.com/api/docs/guides/audio-understanding and the `input_audio` part of the
 * Responses reference, read 2026-12-11). Raw PCM is left out: the API needs its sample rate, which
 * a MIME type need not carry.
 */
const OPENAI_AUDIO_TYPES: Record<string, string> = {
  "audio/wav": "audio/wav",
  "audio/wave": "audio/wav",
  "audio/x-wav": "audio/wav",
  "audio/mpeg": "audio/mpeg",
  "audio/mp3": "audio/mpeg",
  "audio/mp4": "audio/mp4",
  "audio/m4a": "audio/mp4",
  "audio/x-m4a": "audio/mp4",
  "audio/webm": "audio/webm",
  "audio/ogg": "audio/ogg",
};

/**
 * The OpenAI Responses API's audio input part for audio bytes: an `input_audio` part holding a
 * base64 data URL, which the API takes in a user message only.
 *
 * @param data - The audio file's bytes.
 * @param mimeType - The MIME type of the `inline_data` item.
 * @returns The part, or undefined for a type the API does not read.
 */
export function openaiAudioPart(
  data: Buffer,
  mimeType: string,
): { type: "input_audio"; audio_url: string } | undefined {
  const type = OPENAI_AUDIO_TYPES[mimeType.split(";")[0].trim().toLowerCase()];
  return type
    ? {
        type: "input_audio",
        audio_url: `data:${type};base64,${data.toString("base64")}`,
      }
    : undefined;
}

/**
 * The `detail` an OpenAI image part needs so that the API reads the image.
 *
 * GPT-5.6 and GPT-6 read the default `auto` detail as `original`, which keeps
 * the image's own dimensions and rejects one over 30,000 patches instead of
 * resizing it; `high` has the API fit it into 2,500 patches, so the image is
 * read instead of refused (verified live 2026-11-02 on every GPT-6 model, on
 * Responses, Chat Completions and through OpenRouter). Every other model keeps
 * a patch budget at every detail level, so no other model gets the field.
 *
 * @param model - The model id the request is sent with.
 * @param imageUrl - The image URL as it goes on the wire.
 * @returns `"high"` when the image needs it, otherwise undefined.
 */
export function openaiImageDetail(
  model: string,
  imageUrl: string,
): "high" | undefined {
  const lower = model.toLowerCase();
  const readsOriginal = ORIGINAL_DETAIL_BY_DEFAULT.some((generation) =>
    lower.includes(generation),
  );
  return readsOriginal && exceedsOpenaiPatchLimit(imageUrl)
    ? "high"
    : undefined;
}

/**
 * Split a two-speaker TTS script into turns, for the TTS models that take each turn's speaker
 * as metadata rather than as a label in the text.
 *
 * A line that starts with a configured speaker's name and a colon ("Joe: How's it going?")
 * begins that speaker's turn; any other line continues the turn before it.
 *
 * @param text - The script, one "Name: line" per turn
 * @param speakers - The speaker names the request configures
 * @param client - The client the script is sent through, named in the error
 * @returns [speaker, text] per turn, in order
 * @throws InvalidMessageError when the script does not begin with a speaker's label
 */
export function speakerTurns(
  text: string,
  speakers: string[],
  client: string,
): [string, string][] {
  const turns: [string, string[]][] = [];
  for (const line of text.split(/\r?\n/)) {
    const colon = line.indexOf(":");
    const name = colon === -1 ? "" : line.slice(0, colon).trim();
    if (colon !== -1 && speakers.includes(name)) {
      turns.push([name, [line.slice(colon + 1).trim()]]);
    } else if (turns.length > 0) {
      turns[turns.length - 1][1].push(line);
    } else if (line.trim()) {
      throw new InvalidMessageError({
        client,
        message: `A two-speaker script must start each turn with a speaker's name and a colon, one of ${JSON.stringify(speakers)}.`,
        itemType: "text",
      });
    }
  }
  return turns.map(([speaker, lines]) => [speaker, lines.join("\n").trim()]);
}
