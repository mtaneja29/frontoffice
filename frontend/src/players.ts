const POSITIONS: Record<string, string> = { G: "guard", F: "forward", C: "centre" };

/** Turns "G-F" into "guard-forward". */
export function positionInWords(position: string): string {
  return position
    .split("-")
    .map((letter) => POSITIONS[letter] ?? letter)
    .join("-");
}

/** Null leaves a place empty, and the page shows the league average there. */
export function playersAddress(playerId: number | null, comparedId: number | null): string {
  if (comparedId !== null) return `#/players/${playerId ?? "average"}/${comparedId}`;
  return playerId === null ? "#/players" : `#/players/${playerId}`;
}

export function formatShare(share: number): string {
  return `${(share * 100).toFixed(0)}%`;
}

/** Drops accents, capitals and punctuation, so "doncic" finds Dončić and "pj" finds P.J. */
export function plainText(text: string): string {
  return text
    .normalize("NFD")
    .replace(/[\p{Mark}.'’]/gu, "")
    .replace(/-/g, " ")
    .toLowerCase();
}

/** Finds every word of the search anywhere in the text. */
export function matchesSearch(text: string, search: string): boolean {
  const plain = plainText(text);
  return plainText(search)
    .split(/\s+/)
    .every((word) => plain.includes(word));
}
