import { useEffect, useRef, useSyncExternalStore } from "react";

export type Route =
  | { page: "landing" }
  | { page: "audit"; dealId: string | null }
  | { page: "lab" }
  | { page: "players"; playerId: number | null; comparedId: number | null }
  | { page: "model" }
  | { page: "unknown" };

export function parseHash(hash: string): Route {
  const path = hash.replace(/^#\/?/, "").replace(/\/$/, "");
  if (path === "") return { page: "landing" };
  if (path === "audits") return { page: "audit", dealId: null };
  if (path === "lab") return { page: "lab" };
  if (path === "model") return { page: "model" };
  const dealId = /^trade\/([^/]+)$/.exec(path)?.[1];
  if (dealId) return { page: "audit", dealId };
  const players = /^players(?:\/(\d+|average)(?:\/(\d+))?)?$/.exec(path);
  if (players) {
    const [, playerId, comparedId] = players;
    return {
      page: "players",
      playerId: playerId && playerId !== "average" ? Number(playerId) : null,
      comparedId: comparedId ? Number(comparedId) : null,
    };
  }
  return { page: "unknown" };
}

function subscribe(onChange: () => void): () => void {
  window.addEventListener("hashchange", onChange);
  return () => window.removeEventListener("hashchange", onChange);
}

/** The browser does neither of these by itself when only the part after # changes. */
function useStartAtTop(hash: string): void {
  // Comparing addresses leaves the first load alone, even when StrictMode runs the effect twice.
  const shownHash = useRef(hash);
  useEffect(() => {
    if (shownHash.current === hash) return;
    shownHash.current = hash;
    // Changing a player changes the address, but the visitor is still on the same chart.
    if (document.activeElement?.closest(".player-slots")) return;
    window.scrollTo(0, 0);
    document.querySelector("main")?.focus({ preventScroll: true });
  }, [hash]);
}

/** Reads the page from the address, and follows links and the Back button. */
export function useRoute(): Route {
  const hash = useSyncExternalStore(subscribe, () => window.location.hash);
  useStartAtTop(hash);
  return parseHash(hash);
}
