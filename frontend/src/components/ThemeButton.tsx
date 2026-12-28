import { useEffect, useState } from "react";

type Theme = "light" | "dark";

/** Sites under one GitHub Pages account share their storage, so the key names this one. index.html reads it too. */
const STORAGE_KEY = "frontoffice-theme";
const systemIsDark = window.matchMedia("(prefers-color-scheme: dark)");

/** Null until the visitor chooses, and when the browser blocks storage. */
function savedTheme(): Theme | null {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    return saved === "light" || saved === "dark" ? saved : null;
  } catch {
    return null;
  }
}

function saveTheme(theme: Theme): void {
  try {
    localStorage.setItem(STORAGE_KEY, theme);
  } catch {
    // Without storage the choice lasts until the page is reloaded.
  }
}

/** The colours in tokens.css follow this attribute. Phones colour the strip above the page to match the header. */
function applyTheme(theme: Theme): void {
  const page = document.documentElement;
  page.dataset.theme = theme;
  const headerColor = getComputedStyle(page).getPropertyValue("--bar");
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", headerColor);
}

function fadeToTheme(theme: Theme): void {
  const wantsNoMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  // Older browsers have no view transitions and switch at once.
  if (wantsNoMotion || !("startViewTransition" in document)) applyTheme(theme);
  else document.startViewTransition(() => applyTheme(theme));
}

/** A moon in light mode and a sun in dark mode. */
function ThemeIcon({ theme }: { theme: Theme }) {
  return (
    <svg viewBox="0 0 24 24" width={20} height={20} fill="none" stroke="currentColor" strokeWidth={2} aria-hidden="true">
      {theme === "light" ? (
        <path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5Z" />
      ) : (
        <>
          <circle cx={12} cy={12} r={4} />
          <path d="M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M5 19l2-2M17 7l2-2" />
        </>
      )}
    </svg>
  );
}

/** Switches between light and dark. Until it is used, the site follows the device's own setting. */
export function ThemeButton() {
  // index.html has already put a theme on the page.
  const [theme, setTheme] = useState<Theme>(document.documentElement.dataset.theme === "dark" ? "dark" : "light");
  const otherTheme = theme === "dark" ? "light" : "dark";

  useEffect(() => {
    // Also hears about a choice made in another tab.
    const update = () => {
      const current = savedTheme() ?? (systemIsDark.matches ? "dark" : "light");
      setTheme(current);
      applyTheme(current);
    };
    systemIsDark.addEventListener("change", update);
    window.addEventListener("storage", update);
    return () => {
      systemIsDark.removeEventListener("change", update);
      window.removeEventListener("storage", update);
    };
  }, []);

  const choose = () => {
    saveTheme(otherTheme);
    setTheme(otherTheme);
    fadeToTheme(otherTheme);
  };

  return (
    <button
      type="button"
      className="theme-button"
      aria-label="Dark mode"
      aria-pressed={theme === "dark"}
      title={`Switch to ${otherTheme} mode`}
      onClick={choose}
    >
      <ThemeIcon theme={theme} />
    </button>
  );
}
