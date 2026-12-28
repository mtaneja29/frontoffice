import { PageStatus } from "../components/PageStatus";

export function NotFound({ title, message }: { title: string; message: string }) {
  return (
    <PageStatus title={title}>
      {message} <a href="#/audits">Go to the deadline audit</a>
    </PageStatus>
  );
}
