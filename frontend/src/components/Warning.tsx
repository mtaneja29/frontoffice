import type { ModelReport } from "../api/types";
import { useJson } from "../api/useJson";
import { formatSeasons } from "../format";

/** Says how trade estimates did in the final test, next to every one of them. */
export function Warning() {
  const report = useJson<ModelReport>("model_report.json");
  const test = report.status === "ready" ? report.content.final_test : null;
  return (
    <p className="warning">
      <strong>Do not read this as a forecast.</strong>{" "}
      {test
        ? `We tested estimates like these on ${test.trade_check.team_trades} cases from ${formatSeasons(test.seasons)}, and they failed: only ${(test.trade_check.right_direction * 100).toFixed(0)}% got the direction right.`
        : "Estimates like these failed our final test."}{" "}
      The <a href="#/model">model report</a> has the details.
    </p>
  );
}
