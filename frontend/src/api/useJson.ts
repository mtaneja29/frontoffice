import { useEffect, useState } from "react";
import { fetchJson } from "./client";

export type Loaded<T> = { status: "loading" } | { status: "failed" } | { status: "ready"; content: T };

/** Published files do not change during a visit, so a page opened before comes back at once. */
const loadedFiles = new Map<string, unknown>();

/** Loads one published file, and loads again when the path changes. */
export function useJson<T>(path: string): Loaded<T> {
  const [latest, setLatest] = useState<{ path: string; loaded: Loaded<T> } | null>(null);

  useEffect(() => {
    // A slow answer for a page the reader has left must not replace the current one.
    let isCurrent = true;
    const save = (loaded: Loaded<T>) => {
      if (isCurrent) setLatest({ path, loaded });
    };
    if (loadedFiles.has(path)) {
      // It can arrive after the page was drawn and before this runs.
      save({ status: "ready", content: loadedFiles.get(path) as T });
      return;
    }
    fetchJson<T>(path).then(
      (content) => {
        loadedFiles.set(path, content);
        save({ status: "ready", content });
      },
      // Not remembered, so that opening the page again tries again.
      () => save({ status: "failed" }),
    );
    return () => {
      isCurrent = false;
    };
  }, [path]);

  if (loadedFiles.has(path)) return { status: "ready", content: loadedFiles.get(path) as T };
  // Until the new file arrives, the old one is not shown under the new address.
  return latest?.path === path ? latest.loaded : { status: "loading" };
}
