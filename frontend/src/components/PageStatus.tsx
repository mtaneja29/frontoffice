import type { ReactNode } from "react";
import { usePageTitle } from "../usePageTitle";

/** Stands in for a page that is loading, did not load or does not exist. */
export function PageStatus({ title, children }: { title: string; children: ReactNode }) {
  usePageTitle(title);
  return (
    <div className="stage">
      <h1>{title}</h1>
      <p className="finding">{children}</p>
    </div>
  );
}
