import { usePageTitle } from "../usePageTitle";

export function NotFound({ title, message }: { title: string; message: string }) {
  usePageTitle(title);
  return (
    <div className="page-title">
      <h1>{title}</h1>
      <p className="finding">
        {message} <a href="#/">Go to the newest audit</a>
      </p>
    </div>
  );
}
