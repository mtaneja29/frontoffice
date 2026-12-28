export const REPO_URL = "https://github.com/mtaneja29/frontoffice";

export function SiteFooter() {
  return (
    <footer className="site-footer">
      <p>
        Statistics: <a href="https://www.nba.com">NBA.com</a>. Data:{" "}
        <a href="https://github.com/sportsdataverse/sportsdataverse-data">SportsDataverse</a> (sportsdataverse.org),{" "}
        <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>, modified. Ratings and simulations are this
        project's own estimates. The Trade lab runs on <a href="https://github.com/pyodide/pyodide">Pyodide</a> (
        <a href="https://www.mozilla.org/MPL/2.0/">MPL 2.0</a>).
      </p>
      <p>
        An independent, non-commercial project by Mrigaj Taneja. Not affiliated with or endorsed by the NBA or its
        teams. Not for betting use.
      </p>
    </footer>
  );
}
