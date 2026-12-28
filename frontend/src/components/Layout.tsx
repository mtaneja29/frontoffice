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
      <a className="home-tab" href="#/">
        <svg viewBox="0 0 24 24" width={20} height={20} fill="none" stroke="currentColor" strokeWidth={2} aria-hidden="true">
          <path d="M3 11.5 12 4l9 7.5M6 9.5V20h12V9.5" />
        </svg>
        Home
      </a>
      <main tabIndex={-1}>{children}</main>
      <SiteFooter />
    </>
  );
}
