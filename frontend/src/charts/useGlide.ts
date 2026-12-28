import { useEffect, useRef, useState } from "react";

const GLIDE_MS = 450;

/** Moves numbers to their new values over a moment, so the eye can follow a chart that changes. */
export function useGlide(target: number[]): number[] {
  const [shown, setShown] = useState(target);
  const onScreen = useRef(target);

  useEffect(() => {
    const from = onScreen.current;
    const show = (values: number[]) => {
      onScreen.current = values;
      setShown(values);
    };
    if (from.join() === target.join()) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return show(target);
    const startedAt = performance.now();
    let frame = requestAnimationFrame(function step(now) {
      const along = Math.min(Math.max((now - startedAt) / GLIDE_MS, 0), 1);
      const eased = 1 - (1 - along) ** 3;
      show(target.map((value, index) => (from[index] ?? value) + (value - (from[index] ?? value)) * eased));
      if (along < 1) frame = requestAnimationFrame(step);
    });
    return () => cancelAnimationFrame(frame);
    // A new array with the same numbers is not a change.
  }, [target.join()]);

  return shown;
}
