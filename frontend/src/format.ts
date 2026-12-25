export function formatDate(isoDate: string): string {
  // Noon avoids the date slipping a day in time zones behind UTC.
  return new Date(`${isoDate}T12:00:00`).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "long",
    year: "numeric",
  });
}

export function formatSeason(endYear: number): string {
  // The word joiner stops a line break after the hyphen.
  return `${endYear - 1}-\u2060${String(endYear).slice(2)}`;
}

export function formatPercent(share: number): string {
  if (share > 0 && share < 0.001) return "<0.1%";
  // Chances near 0 or 100% need the extra digit to say anything.
  return `${(share * 100).toFixed(share < 0.1 || share > 0.99 ? 1 : 0)}%`;
}

export function formatList(names: string[]): string {
  return new Intl.ListFormat("en-GB", { type: "conjunction" }).format(names);
}

/** Adds a full stop, unless a name such as "Porter Jr." already ends with one. */
export function endSentence(text: string): string {
  return text.endsWith(".") ? text : `${text}.`;
}

export function formatSigned(value: number, decimals = 1): string {
  const size = Math.abs(value).toFixed(decimals);
  if (Number(size) === 0) return size;
  return `${value > 0 ? "+" : "\u2212"}${size}`;
}
