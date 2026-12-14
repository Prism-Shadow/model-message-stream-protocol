import type { APIRoute } from "astro";
import { listSupportedModels } from "../../../src_ts/src/registry.ts";
import { providerOf } from "../shared/providers";
import { STATUS_DATA_URL } from "../shared/status";
import { REPO_URL } from "../shared/site";

// the catalog for agents: every registry entry with its provider, key variable, modalities, context
// window, its list prices by modality in the registry's three sets, as stored, and its thinking
// levels (MMSP-RFC-0014), one row per line so an agent can grep it, and one constructor call that
// fits every row; an absent value is left out, not written as null. The page's programs are not
// repeated per row: `call` with a row's fields is the code, and status.key says how a row's
// status is keyed.
export const GET: APIRoute = ({ site }) => {
  const rows = listSupportedModels("USD").map((entry) => {
    const provider = providerOf(entry.base_url);
    const { cached_tokens, prompt_tokens, response_tokens } = entry.pricing;
    return {
      model: entry.model,
      base_url: entry.base_url,
      client: entry.client,
      provider: provider.name,
      input_modalities: entry.input_modalities,
      output_modalities: entry.output_modalities,
      context_window: entry.context_window,
      pricing: { cached_tokens, prompt_tokens, response_tokens },
      thinking: entry.thinking,
      api_key_env: provider.keyEnv,
      api_key_format: provider.keyHint?.en,
    };
  });
  const head = {
    source: `${REPO_URL}/blob/main/src_ts/src/registry.ts`,
    page: new URL("/models/", site).href,
    call: {
      python: "AutoLLMClient(model=model, client_type=client, base_url=base_url, api_key=os.environ[api_key_env])",
      typescript: "new AutoLLMClient({ model, clientType: client, baseUrl: base_url, apiKey: process.env[api_key_env] })",
      docs: new URL("/docs/quickstart/", site).href,
    },
    pricing:
      "USD, the vendor's list price on its own endpoint and on a gateway the rate the gateway bills, in three sets keyed like usage_metadata's buckets: prompt_tokens (uncached input), response_tokens (output, pricing both thoughts_tokens and response_tokens) and the optional cached_tokens (a cache hit). Each set prices by modality: text, image, video and audio per 1M tokens, tool per billed call. P(set, m) = set[m] ?? set.text for a token modality, P(set, tool) = set.tool (no fallback), P(cached_tokens, m) = cached_tokens[m] ?? cached_tokens.text ?? P(prompt_tokens, m). cost = sum over m in text, image, video, audio of (cached_tokens.m * P(cached_tokens, m) + prompt_tokens.m * P(prompt_tokens, m) + (thoughts_tokens.m + response_tokens.m) * P(response_tokens, m)) / 1e6 + response_tokens.tool * P(response_tokens, tool), a null bucket or a missing price read as 0; mmsp's compute_cost / computeCost compute it",
    status: {
      page: new URL("/status/", site).href,
      files: ["latest.json", "history.json", "monthly.json"].map((name) => STATUS_DATA_URL + name),
      key: "client+base_url+model",
    },
  };
  // the head as indented JSON, closed after the rows; JSON.stringify leaves out the undefined values
  const text = `${JSON.stringify(head, null, 2).slice(0, -2)},\n  "models": [\n${rows.map((row) => `    ${JSON.stringify(row)}`).join(",\n")}\n  ]\n}\n`;
  return new Response(text, { headers: { "content-type": "application/json; charset=utf-8" } });
};
