/**
 * Computed RFC header metadata, release changes, and Smartlog PR Stack Graph tree for the MMSP site,
 * powered by `artspec`.
 */
import {
  buildRfcTree as buildArtspecRfcTree,
  computeRfcMeta,
  extractRfcChanges,
  extractRfcHeaderFields,
  relatedRfcPrs,
  type RfcChangesSection,
  type RfcEditionPr,
  type RfcIndexRow,
  type RfcMeta,
  type RfcPrRecord,
  type RfcTreeNode,
} from "artspec";
import type { DocLink } from "./site";

export type { RfcChangesSection, RfcIndexRow, RfcMeta, RfcPrRecord, RfcTreeNode };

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

export function buildMmspRfcTree(
  landedDocs: readonly DocLink[],
  locale: "en" | "zh",
  hrefFor: (doc: DocLink) => string,
  rawFor: (doc: DocLink) => string,
  fallbackRawFor: (doc: DocLink) => string | undefined,
  records: readonly RfcPrRecord[],
): RfcTreeNode[] {
  const rowsById = new Map<string, RfcIndexRow>();

  for (const doc of landedDocs) {
    const identity = mmspRfcIdentity(doc);
    if (!identity) continue;
    const meta = mmspRfcMeta(doc, rawFor(doc), fallbackRawFor(doc), records);
    const shortTitle = doc.title[locale].replace(/^MMSP-RFC-\d+\s*/, "").trim() || doc.title[locale];
    const mainPr =
      meta.prs.find((pr) => pr.status === "merged") ??
      meta.prs.find((pr) => pr.status === "open" || pr.status === "draft") ??
      meta.prs[0];
    const openEditions: RfcEditionPr[] = [];
    for (const pr of records) {
      if (pr.status !== "open" && pr.status !== "draft") continue;
      const match = (pr.rfcs ?? []).find((r) => r.id === identity.id || r.number === identity.number);
      if (!match) continue;
      openEditions.push({
        number: pr.number,
        title: pr.title,
        url: pr.url,
        status: pr.status,
        ...(match.version ? { version: match.version } : {}),
      });
    }
    rowsById.set(identity.id, {
      id: identity.id,
      number: identity.number,
      title: shortTitle,
      href: hrefFor(doc),
      external: false,
      status: "merged",
      ...(mainPr ? { prNumber: mainPr.number, prHref: mainPr.url } : {}),
      ...(meta.version ? { version: meta.version } : {}),
      ...(meta.updatedAt ? { updatedAt: meta.updatedAt } : {}),
      prs: meta.prs,
      openEditions,
    });
  }

  for (const pr of records) {
    if (pr.status !== "open" && pr.status !== "draft") continue;
    for (const ref of pr.rfcs ?? []) {
      if (rowsById.has(ref.id)) continue;
      const prs = relatedRfcPrs(ref.id, ref.number, records);
      const fullTitle = locale === "zh" ? (ref.titleZh ?? ref.title) : ref.title;
      const shortTitle = fullTitle.replace(/^MMSP-RFC-\d+\s*/, "").trim() || fullTitle;
      rowsById.set(ref.id, {
        id: ref.id,
        number: ref.number,
        title: shortTitle,
        href: pr.url,
        external: true,
        status: pr.status,
        prNumber: pr.number,
        prHref: pr.url,
        ...(ref.version ? { version: ref.version } : {}),
        prs,
        openEditions: [],
      });
    }
  }

  const rows = [...rowsById.values()].sort(
    (a, b) => a.number.localeCompare(b.number) || a.id.localeCompare(b.id),
  );
  return buildArtspecRfcTree(rows, {
    defaultGroupLabel: locale === "zh" ? "MMSP 规范与 RFC" : "MMSP Specifications & RFCs",
  });
}
