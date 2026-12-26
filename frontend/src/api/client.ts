/** Fetches one published file. `path` is relative to the site's data folder. */
export async function fetchJson<T>(path: string): Promise<T> {
  const response = await fetch(`${import.meta.env.BASE_URL}data/${path}`);
  if (!response.ok) {
    throw new Error(`${path} returned status ${response.status}`);
  }
  return (await response.json()) as T;
}
