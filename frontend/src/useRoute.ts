import { useSyncExternalStore } from "react";

export type Route = { page: "audit"; dealId: string | null } | { page: "model" } | { page: "unknown" };

function parseHash(hash: string): Route {
  const path = hash.replace(/^#\/?/, "");
  if (path === "") return { page: "audit", dealId: null };
  if (path === "model") return { page: "model" };
  const dealId = /^trade\/([^/]+)$/.exec(path)?.[1];
  return dealId ? { page: "audit", dealId } : { page: "unknown" };
}

function subscribe(onChange: () => void): () => void {
  window.addEventListener("hashchange", onChange);
  return () => window.removeEventListener("hashchange", onChange);
}

/** Reads the page from the address, and follows links and the Back button. */
export function useRoute(): Route {
  return parseHash(useSyncExternalStore(subscribe, () => window.location.hash));
}
