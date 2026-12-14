/**
 * An RFC page's header metadata and release changes for the MMSP site, computed by `artspec`.
 */
import {
  computeRfcMeta,
  extractRfcChanges,
  extractRfcHeaderFields,
  type RfcChangesSection,
  type RfcMeta,
  type RfcPrRecord,
} from "artspec";
import type { DocLink } from "./site";

export type { RfcChangesSection, RfcMeta, RfcPrRecord };

export function mmspRfcIdentity(doc: Pick<DocLink, "source">): { id: string; number: string } | null {
  const en = doc.source?.en ?? "";
  const m = /(?:^|\/)(MMSP-RFC-(\d{4})-[a-z0-9-]+)\.md$/i.exec(en);
  if (!m) return null;
  return { id: m[1]!, number: `MMSP-RFC-${m[2]!}` };
}

export function mmspRfcMeta(
  doc: Pick<DocLink, "source">,
  rawMarkdown: string,
  fallbackMarkdown: string | undefined,
  records: readonly RfcPrRecord[],
): RfcMeta {
  const identity = mmspRfcIdentity(doc);
  if (!identity) {
    const fields = extractRfcHeaderFields(rawMarkdown);
    return { ...(fields.length > 0 ? { fields } : {}), prs: [] };
  }
  return computeRfcMeta(identity.id, identity.number, rawMarkdown, records, fallbackMarkdown);
}

export function mmspRfcChanges(
  doc: Pick<DocLink, "source">,
  rawMarkdown: string,
  records: readonly RfcPrRecord[],
): RfcChangesSection | undefined {
  const identity = mmspRfcIdentity(doc);
  if (!identity) return undefined;
  return extractRfcChanges(rawMarkdown, identity.id, identity.number, records);
}

export function stripMmspRfcHeaderAndChanges(
  html: string,
  hasFields: boolean,
  hasChanges: boolean,
): string {
  let out = html;
  if (hasFields) {
    out = out.replace(/^\s*<ul\b[^>]*>[\s\S]*?<\/ul>\s*/i, "");
  }
  if (hasChanges) {
    out = out.replace(/<h2\b[^>]*>\s*(?:Changes|变更记录)\s*<\/h2>[\s\S]*$/i, "");
  }
  return out;
}
