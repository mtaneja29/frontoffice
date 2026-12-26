import { useEffect, useState } from "react";
import { fetchJson } from "./client";

export type Loaded<T> = { status: "loading" } | { status: "failed" } | { status: "ready"; content: T };

/** Loads one published file, and loads again when the path changes. */
export function useJson<T>(path: string): Loaded<T> {
  const [latest, setLatest] = useState<{ path: string; loaded: Loaded<T> } | null>(null);

  useEffect(() => {
    // A slow answer for a page the reader has left must not replace the current one.
    let isCurrent = true;
    const save = (loaded: Loaded<T>) => {
      if (isCurrent) setLatest({ path, loaded });
    };
    fetchJson<T>(path).then(
      (content) => save({ status: "ready", content }),
      () => save({ status: "failed" }),
    );
    return () => {
      isCurrent = false;
    };
  }, [path]);

  // Until the new file arrives, the old one is not shown under the new address.
  return latest?.path === path ? latest.loaded : { status: "loading" };
}
