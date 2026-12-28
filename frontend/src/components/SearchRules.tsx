import type { SearchName, TeamAudit } from "../api/types";
import { formatSigned } from "../format";

const SEARCH_LABELS: Record<SearchName, string> = {
  integer_program: "Integer program",
  greedy: "Greedy, one swap at a time",
  random: "Random trades",
};
const SEARCH_ORDER: SearchName[] = ["integer_program", "greedy", "random"];

export function SearchRules({ teams }: { teams: TeamAudit[] }) {
  return (
    <section className="side-by-side">
      <div>
        <h2>How alternatives were searched for</h2>
        <p className="section-intro">
          Each team's alternative is the best trade found with any of the other 29 teams under these rules. Three
          searches look for it: an integer program, which picks players by solving a set of yes-or-no choices, and two
          simpler ones to compare it with. Now and then a simpler one wins, because the program works from a close
          estimate of each player's worth. Trades are ranked by team strength, not by playoff or title chances. The top
          three are then simulated, and the one with the most wins is shown.
        </p>
      </div>
      <div>
        <ul className="rules">
          <li>The partner must not get weaker, by the model's central estimate.</li>
          <li>One to three players move each way, in equal numbers.</li>
          <li>Each team keeps its highest-rated player among those who usually play 20 minutes or more.</li>
          <li>Players who have not played for 30 days are left out, because they are probably hurt.</li>
          <li>Both sides send the same playing time, to within 3 minutes a game.</li>
          <li>
            Prices must roughly match under two made-up price lists, one based on playing time and one on last season's
            box scores. These are not real salaries, and the rules are not the NBA's.
          </li>
        </ul>
        <p className="section-intro">
          Gains are small, and sometimes nothing is found, because in this model a trade mostly moves strength from one
          team to the other. A team that improves a lot usually needs a partner willing to get worse now, often in
          return for draft picks.
        </p>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">Best gain found, points a game</th>
                {teams.map((team) => (
                  <th key={team.abbreviation} scope="col" className="numeric">
                    {team.abbreviation}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {SEARCH_ORDER.map((name) => (
                <tr key={name}>
                  <th scope="row">{SEARCH_LABELS[name]}</th>
                  {teams.map((team) => (
                    <td key={team.abbreviation} className="numeric">
                      {formatSigned(team.search_gains[name], 2)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}
