import type { ReactNode } from "react";
import type { Audit, AuditList, League, LeaguePlayer, ModelReport, SavedExample } from "../api/types";
import { useJson, type Loaded } from "../api/useJson";
import { LineKey, type RadarStyle } from "../charts/Radar";
import { formatDate, formatSigned } from "../format";
import { byTotalChange, byWinsChange, changesInWords } from "../teamChanges";
import type { Route } from "../useRoute";
import { OUR_MODEL } from "../verdicts";
import { MODEL_LABELS } from "./ModelScores";
import { SkillsRadar } from "./SkillsRadar";
import { TeamSpreads } from "./TeamSpreads";

const ROWS_SHOWN = 5;

interface PreviewProps<T> {
  title: string;
  file: Loaded<T>;
  children: (content: T) => ReactNode;
}

/** The title is there at once, and the rest follows when the file arrives. */
function Preview<T>({ title, file, children }: PreviewProps<T>) {
  return (
    <>
      <p className="preview-title">{title}</p>
      {file.status === "loading" && <p>Loading</p>}
      {file.status === "failed" && <p>The preview did not load. The page may still open.</p>}
      {file.status === "ready" && children(file.content)}
    </>
  );
}

function PreviewRows({ rows }: { rows: { name: string; value: string }[] }) {
  return (
    <table className="preview-rows">
      <tbody>
        {rows.map(({ name, value }) => (
          <tr key={name}>
            <th scope="row">{name}</th>
            <td className="numeric">{value}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function TradePreview({ dealId }: { dealId: string }) {
  const file = useJson<Audit>(`audits/${dealId}.json`);
  return (
    <Preview title={file.status === "ready" ? file.content.title : "Trade"} file={file}>
      {(audit) => (
        <>
          <p>The model estimates {changesInWords(audit.teams, "actual")}.</p>
          <TeamSpreads teams={byWinsChange(audit.teams, "actual")} kind="actual" />
          <p className="source">
            {audit.is_development && "Worked example, not a test. "}
            Average final wins. Estimates, not a forecast. {formatDate(audit.trade_date)}. Statistics: NBA.com.
          </p>
        </>
      )}
    </Preview>
  );
}

function AuditsPreview() {
  const file = useJson<AuditList>("audits.json");
  return (
    <Preview title="Deadline audit" file={file}>
      {({ audits }) => (
        <>
          <p>
            {audits.length} real trades, each simulated with and without the deal. These have the largest estimated
            change in wins:
          </p>
          <PreviewRows
            rows={byTotalChange(audits)
              .slice(0, ROWS_SHOWN)
              .map(({ title, teams }) => ({
                name: title,
                value: teams.map((team) => `${team.abbreviation} ${formatSigned(team.wins_change)}`).join("\n"),
              }))}
          />
          <p className="source">Estimates, not a forecast. Statistics: NBA.com.</p>
        </>
      )}
    </Preview>
  );
}

function LabPreview() {
  const file = useJson<SavedExample>("lab_example.json");
  return (
    <Preview title="Trade lab" file={file}>
      {({ result }) => (
        <>
          <p>Pick players from two teams and simulate the rest of the season. The saved example looks like this:</p>
          <TeamSpreads teams={result.teams} kind="your_trade" />
          <p className="source">
            Average final wins. Estimates, not a forecast. {formatDate(result.trade_date)}. Statistics: NBA.com.
          </p>
        </>
      )}
    </Preview>
  );
}

function ModelPreview() {
  const file = useJson<ModelReport>("model_report.json");
  return (
    <Preview title="Model report" file={file}>
      {({ final_test: test }) => (
        <>
          <p>How often the model was right on seasons kept back until the end. A coin toss gets 50%.</p>
          <PreviewRows
            rows={[
              ...test.models
                .filter((model) => model.name === OUR_MODEL || model.name === "elo")
                .map((model) => ({
                  name: `${MODEL_LABELS[model.name]}, picking the winner`,
                  value: `${(model.accuracy * 100).toFixed(0)}%`,
                })),
              {
                name: "Trade estimates, getting the direction right",
                value: `${(test.trade_check.right_direction * 100).toFixed(0)}%`,
              },
            ]}
          />
          <p className="source">Statistics: NBA.com.</p>
        </>
      )}
    </Preview>
  );
}

function RatedPlayer({ player, style }: { player: LeaguePlayer; style: RadarStyle }) {
  return (
    <li>
      <LineKey style={style} />
      <span>
        {player.name}{" "}
        <span className="position">
          {player.team} {player.position}
        </span>
      </span>
      <span className="number">{formatSigned(player.rating)}</span>
    </li>
  );
}

/** One player is drawn beside the league average, as on the page. */
function ChosenPlayers({ league, players }: { league: League; players: LeaguePlayer[] }) {
  const styled = players.map((player, place) => ({ player, style: place === 0 ? ("first" as const) : ("second" as const) }));
  const profiles = styled.flatMap(({ player, style }) =>
    player.percentiles ? [{ label: player.name, style, percentiles: player.percentiles }] : [],
  );
  const average = { label: "League average", style: "average" as const, percentiles: league.average_percentiles };
  const { minimum_minutes } = league.percentile_group;
  return (
    <>
      <ul className="preview-players">
        {styled.map(({ player, style }) => (
          <RatedPlayer key={player.id} player={player} style={style} />
        ))}
        {players.length === 1 && (
          <li>
            <LineKey style="average" />
            League average
          </li>
        )}
      </ul>
      {profiles.length > 0 ? (
        <SkillsRadar profiles={players.length === 1 ? [...profiles, average] : profiles} />
      ) : (
        <p>Not enough minutes this season to compare skills.</p>
      )}
      <p className="source">
        Rating in points per 48 minutes. Percentiles among players with at least {minimum_minutes} minutes.{" "}
        {formatDate(league.as_of_date)}. Statistics: NBA.com.
      </p>
    </>
  );
}

function PlayersPreview({ ids }: { ids: number[] }) {
  const file = useJson<League>("league.json");
  return (
    <Preview title="Players" file={file}>
      {(league) => {
        const chosen = ids.flatMap((id) => league.players.find((player) => player.id === id) ?? []);
        if (chosen.length > 0) return <ChosenPlayers league={league} players={chosen} />;
        return (
          <>
            <p>
              Ratings for {league.players.length} players, and any two compared on eight skills. The highest rated:
            </p>
            <PreviewRows
              rows={league.players
                .slice(0, ROWS_SHOWN)
                .map((player) => ({ name: player.name, value: formatSigned(player.rating) }))}
            />
            <p className="source">
              Points per 48 minutes, from box scores. {formatDate(league.as_of_date)}. Statistics: NBA.com.
            </p>
          </>
        );
      }}
    </Preview>
  );
}

/** The main points of one page, for the window that opens over a link to it. */
export function PreviewContent({ route }: { route: Route }) {
  switch (route.page) {
    case "audit":
      return route.dealId === null ? <AuditsPreview /> : <TradePreview dealId={route.dealId} />;
    case "lab":
      return <LabPreview />;
    case "model":
      return <ModelPreview />;
    case "players":
      return <PlayersPreview ids={[route.playerId, route.comparedId].filter((id) => id !== null)} />;
    default:
      return null;
  }
}
