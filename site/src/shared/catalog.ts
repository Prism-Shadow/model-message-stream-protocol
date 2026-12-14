// The model catalog, as the site is built: every entry of the SDK's registry (src_ts/src/registry.ts)
// with the provider that serves it, the vendor that made it, the key it needs and its status key.
// The integration kit of an entry is the README's quickstart written for it (kit.ts): the
// constructor call the registry test makes, then one request whose answer the program prints, so
// the page cannot offer code the SDK does not run. The page's dialog assembles a kit in the browser
// from the row; the build writes into the row what kitEntry() derives, the entry's kind, and into the
// page's provider table what kitProvider() takes of each provider.
import { listSupportedModels, priceOf, type ModalityPrices, type ModelPricing, type SupportedModel } from "../../../src_ts/src/registry.ts";
import { providerOf, vendorOf, type Provider, type Vendor } from "./providers";
import { PRICE_ORDER, type Kind, type KitEntry, type KitPricing, type KitProvider } from "./kit";

export { STATUS_DATA_URL } from "./status";
export { PROVIDERS, providerOf, vendorOf, type Provider, type Vendor } from "./providers";
export { formatContext, formatPrice, literal } from "./kit";

export function statusKey(entry: Pick<SupportedModel, "model" | "base_url" | "client">): string {
  return `${entry.client}+${entry.base_url}+${entry.model}`;
}

// what the page carries of a provider for its kits; a plain token is written as your-key
export function kitProvider(provider: Provider): KitProvider {
  const { id, name, keyEnv, keyHint } = provider;
  return { id, name, keyEnv, keyValue: provider.keyValue ?? "your-key", ...(keyHint ? { keyHint } : {}) };
}

/**
 * What kit.ts needs of an entry. An entry that takes audio and no text transcribes it; any other
 * entry's kind follows its first output that is not text: an entry that answers text is a text one
 * even when it also draws images.
 */
export function kitEntry(entry: SupportedModel): KitEntry {
  const { model, base_url, client, input_modalities, output_modalities, context_window, pricing } = entry;
  const out = output_modalities;
  const kind: Kind =
    input_modalities.includes("Audio") && !input_modalities.includes("Text")
      ? "transcribe"
      : out.includes("Text")
        ? "text"
        : out.includes("Embed")
          ? "embed"
          : out.includes("Web")
            ? "web"
            : out.includes("Image")
              ? "image"
              : out.includes("Video")
                ? "video"
                : "audio";
  return {
    model,
    base_url,
    client,
    kind,
    input_modalities,
    output_modalities,
    context_window,
    pricing: kitPricing(pricing),
  };
}

/**
 * A row's three price sets as the page shows them: the prompt and response sets as stored, and the
 * cached set as a cache hit costs (MMSP's priceOf), over every modality the cached or prompt set
 * names, so a row without cache prices shows its prompt prices under Cached.
 */
export function kitPricing(pricing: ModelPricing): KitPricing {
  const cached: ModalityPrices = {};
  for (const m of PRICE_ORDER) {
    if (m === "tool" || (pricing.cached_tokens?.[m] === undefined && pricing.prompt_tokens[m] === undefined)) continue;
    cached[m] = priceOf(pricing, "cached_tokens", m);
  }
  return { cached_tokens: cached, prompt_tokens: pricing.prompt_tokens, response_tokens: pricing.response_tokens };
}

export interface CatalogRow extends SupportedModel {
  key: string;
  provider: Provider;
  vendor: Vendor | null;
  // the registry's prices in CNY, converted by the registry itself
  pricing_cny: SupportedModel["pricing"];
}

export function catalogRows(): CatalogRow[] {
  const cny = listSupportedModels("CNY");
  return listSupportedModels("USD").map((entry, index) => ({
    ...entry,
    key: statusKey(entry),
    provider: providerOf(entry.base_url),
    vendor: vendorOf(entry.model),
    pricing_cny: cny[index].pricing,
  }));
}
