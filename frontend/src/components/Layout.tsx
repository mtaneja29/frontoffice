import { useEffect, useRef, type ReactNode } from "react";
import type { Route } from "../useRoute";

const REPO_URL = "https://github.com/mtaneja29/frontoffice";

interface Props {
  page: Route["page"];
  children: ReactNode;
}

export function Layout({ page, children }: Props) {
  const main = useRef<HTMLElement>(null);

  useEffect(() => {
    // The browser does neither of these by itself when only the part after # changes.
    const startAtTop = () => {
      window.scrollTo(0, 0);
      main.current?.focus({ preventScroll: true });
    };
    window.addEventListener("hashchange", startAtTop);
    return () => window.removeEventListener("hashchange", startAtTop);
  }, []);

  return (
    <>
      <header className="site-header">
        <span className="wordmark">FrontOffice</span>
        <nav aria-label="Pages">
          <a href="#/" aria-current={page === "audit" ? "page" : undefined}>
            Deadline audit
          </a>
          <a href="#/lab" aria-current={page === "lab" ? "page" : undefined}>
            Trade lab
          </a>
          <a href="#/players" aria-current={page === "players" ? "page" : undefined}>
            Players
          </a>
          <a href="#/model" aria-current={page === "model" ? "page" : undefined}>
            Model report
          </a>
        </nav>
        <a className="repo-link" href={REPO_URL}>
          Code on GitHub
        </a>
      </header>
      <main ref={main} tabIndex={-1}>
        {children}
      </main>
      <footer className="site-footer">
        <p>
          Statistics: <a href="https://www.nba.com">NBA.com</a>. Data:{" "}
          <a href="https://github.com/sportsdataverse/sportsdataverse-data">SportsDataverse</a> (sportsdataverse.org),{" "}
          <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>, modified. Ratings and simulations are
          this project's own estimates.
        </p>
        <p>
          Independent, non-commercial project. Not affiliated with or endorsed by the NBA or its teams. Not for betting
          use.
        </p>
      </footer>
    </>
  );
}
