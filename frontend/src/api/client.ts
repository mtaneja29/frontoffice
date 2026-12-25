import type { Audit } from "./types";

export async function fetchAudit(): Promise<Audit> {
  const response = await fetch(`${import.meta.env.BASE_URL}data/audit.json`);
  if (!response.ok) {
    throw new Error(`The audit file returned status ${response.status}`);
  }
  return (await response.json()) as Audit;
}
