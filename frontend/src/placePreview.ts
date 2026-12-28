interface Box {
  left: number;
  top: number;
  width: number;
  height: number;
}

type Size = Pick<Box, "width" | "height">;

/** Between the window and its link, and between the window and the edge of the screen. */
const GAP = 12;

/** Moves a window back onto the screen when part of it would hang over the edge. */
function keepOnScreen(start: number, length: number, screenLength: number): number {
  return Math.max(GAP, Math.min(start, screenLength - length - GAP));
}

/**
 * Finds a place for a preview that does not cover its link. Beside the link is best, because a list can then be read
 * down without the preview in the way. Null when the screen has no room.
 */
export function placePreview(
  link: Box,
  preview: Size,
  screen: Size,
  prefersBelow = false,
): { left: number; top: number } | null {
  const right = link.left + link.width + GAP;
  const left = link.left - GAP - preview.width;
  const below = link.top + link.height + GAP;
  const above = link.top - GAP - preview.height;

  const alongside = keepOnScreen(link.top + link.height / 2 - preview.height / 3, preview.height, screen.height);
  const inLine = keepOnScreen(link.left, preview.width, screen.width);
  const fitsDown = preview.height + 2 * GAP <= screen.height;
  const fitsAcross = preview.width + 2 * GAP <= screen.width;

  const underneath = fitsAcross && below + preview.height + GAP <= screen.height ? { left: inLine, top: below } : null;
  if (prefersBelow && underneath) return underneath;
  if (fitsDown && right + preview.width + GAP <= screen.width) return { left: right, top: alongside };
  if (fitsDown && left >= GAP) return { left, top: alongside };
  if (underneath) return underneath;
  if (fitsAcross && above >= GAP) return { left: inLine, top: above };
  return null;
}
