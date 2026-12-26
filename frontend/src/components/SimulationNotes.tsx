import { formatCount } from "../format";

/** The notes that hold for every simulated trade, as items of a list. */
export function SimulationNotes({ simulatedSeasons }: { simulatedSeasons: number }) {
  return (
    <>
      <li>
        Each version is {formatCount(simulatedSeasons)} simulated seasons, with the same luck in all of
        them. At least four in five fall inside the wins range. Differences are worked out before rounding.
      </li>
      <li>
        In each simulated season every team also turns out a little better or worse than expected, as injuries and
        form change. The size of that drift comes from past seasons, so the wins range covers it as well as luck in
        the games. The <a href="#/model">model report</a> shows how often the range has held.
      </li>
      <li>
        The 90% ratings range shows how the change moves when the value of each statistic is learned again 100 times
        from random samples of the same past games. It does not cover mistakes in projected minutes or changes in how
        a player performs, so it is too narrow.
      </li>
    </>
  );
}
