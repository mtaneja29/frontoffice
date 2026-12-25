import type { ReactNode } from "react";

const REPO_URL = "https://github.com/mtaneja29/frontoffice";

export function Layout({ children }: { children: ReactNode }) {
  return (
    <>
      <header className="site-header">
        <span className="wordmark">FrontOffice</span>
        <span className="site-section">Deadline audit</span>
        <a href={REPO_URL}>Code on GitHub</a>
      </header>
      <main>{children}</main>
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
