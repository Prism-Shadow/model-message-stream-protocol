declare module "virtual:mmsp-rfc-prs" {
  import type { RfcPrRecord } from "artspec";
  export const updatedAt: string;
  export const prs: RfcPrRecord[];
  const cache: { updatedAt: string; prs: RfcPrRecord[] };
  export default cache;
}
