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

export function formatSigned(value: number, decimals = 1): string {
  const size = Math.abs(value).toFixed(decimals);
  if (Number(size) === 0) return size;
  return `${value > 0 ? "+" : "\u2212"}${size}`;
}
