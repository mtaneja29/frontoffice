import { useSyncExternalStore } from "react";

export type Route =
  | { page: "audit"; dealId: string | null }
  | { page: "lab" }
  | { page: "players"; playerId: number | null; comparedId: number | null }
  | { page: "model" }
  | { page: "unknown" };

function parseHash(hash: string): Route {
  const path = hash.replace(/^#\/?/, "").replace(/\/$/, "");
  if (path === "") return { page: "audit", dealId: null };
  if (path === "lab") return { page: "lab" };
  if (path === "model") return { page: "model" };
  const dealId = /^trade\/([^/]+)$/.exec(path)?.[1];
  if (dealId) return { page: "audit", dealId };
  const players = /^players(?:\/(\d+)(?:\/(\d+))?)?$/.exec(path);
  if (players) {
    const [, playerId, comparedId] = players;
    return {
      page: "players",
      playerId: playerId ? Number(playerId) : null,
      comparedId: comparedId ? Number(comparedId) : null,
    };
  }
  return { page: "unknown" };
}

function subscribe(onChange: () => void): () => void {
  window.addEventListener("hashchange", onChange);
  return () => window.removeEventListener("hashchange", onChange);
}

/** Reads the page from the address, and follows links and the Back button. */
export function useRoute(): Route {
  return parseHash(useSyncExternalStore(subscribe, () => window.location.hash));
}
