import type { ReactNode } from "react";
import type { Route } from "../useRoute";
import { REPO_URL, SiteFooter } from "./SiteFooter";
import { ThemeButton } from "./ThemeButton";

interface Props {
  page: Route["page"];
  children: ReactNode;
}

export function Layout({ page, children }: Props) {
  return (
    <>
      <header className="site-header">
        <a className="wordmark" href="#/">
          FrontOffice
        </a>
        <nav aria-label="Pages">
          <a href="#/audits" aria-current={page === "audit" ? "page" : undefined}>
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
        <ThemeButton />
      </header>
      <main tabIndex={-1}>{children}</main>
      <SiteFooter />
    </>
  );
}
