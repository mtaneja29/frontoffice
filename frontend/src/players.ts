const POSITIONS: Record<string, string> = { G: "guard", F: "forward", C: "centre" };

/** Turns "G-F" into "guard-forward". */
export function positionInWords(position: string): string {
  return position
    .split("-")
    .map((letter) => POSITIONS[letter] ?? letter)
    .join("-");
}

export function playersAddress(playerId: number, comparedId?: number): string {
  return comparedId === undefined ? `#/players/${playerId}` : `#/players/${playerId}/${comparedId}`;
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
