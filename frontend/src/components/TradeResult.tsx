import { useEffect, useRef, useState, type Ref } from "react";
import type { League, TradeRequest, WhatIf, WhatIfTeam } from "../api/types";
import { formatDate, formatSeason } from "../format";
import { sideSendingMinutes, tradeInWords } from "../labTrade";
import { SMALLEST_SHOWN, changesInWords, unclearInWords, winsAxis, winsChange } from "../teamChanges";
import { Lineups } from "./Lineups";
import { SimulationNotes } from "./SimulationNotes";
import { TeamPanel } from "./TeamPanel";
import { TeamSpreads } from "./TeamSpreads";
import { Warning } from "./Warning";

/** The saved example is a real trade from that day, so it has an audit too. */
const EXAMPLE_AUDIT = "#/trade/2025042";
const TEAM_MINUTES = 240;
/** Rounded minutes seldom add up to exactly 240, and a gap this small changes nothing. */
const SHOWN_OPEN_MINUTES = 5;

export interface ShownResult {
  trade: TradeRequest;
  result: WhatIf;
  isExample: boolean;
}

interface Props {
  league: League;
  shown: ShownResult;
  /** True once the visitor has changed the trade this result is for. */
  isOutdated: boolean;
  headingRef: Ref<HTMLHeadingElement>;
}

export function findingInWords(league: League, { teams }: WhatIf): string {
  const changes = changesInWords(teams, "your_trade");
  const season = formatSeason(league.season);
  const unclear = unclearInWords(teams, "your_trade");
  return `With this trade, the model estimates ${changes} by the end of the ${season} season. ${unclear}`;
}

/** Counts the minutes a game that nobody left on the team can take. */
function openMinutes(team: WhatIfTeam): number {
  return TEAM_MINUTES - team.players.reduce((sum, player) => sum + (player.minutes.your_trade ?? 0), 0);
}

/** Says what makes this trade look better than it could be, whatever is ticked in the builder now. */
function TradeCautions({ league, shown }: { league: League; shown: ShownResult }) {
  const { trade, result } = shown;
  const [first, second] = trade.sides;
  const sender = sideSendingMinutes(league, trade);
  const sendersResult = result.teams.find((team) => team.abbreviation === sender?.team.abbreviation);
  const shortTeams = result.teams.filter((team) => openMinutes(team) > SHOWN_OPEN_MINUTES);
  const gains = sendersResult !== undefined && winsChange(sendersResult, "your_trade") >= SMALLEST_SHOWN;
  const receiver = sender && result.teams.find((team) => team !== sendersResult);
  const receiverLoses = receiver && winsChange(receiver, "your_trade") <= -SMALLEST_SHOWN;
  return (
    <>
      {sender && (
        <p>
          <strong>The {sender.team.name} send away more playing time than they get back:</strong>{" "}
          {sender.minutes.toFixed(1)} minutes a game.{" "}
          {gains
            ? "Part of their gain comes from the model handing those minutes to their better players, which a real team could not count on."
            : "The result may still flatter them, because the model hands those minutes to the players who stay, which a real team could not count on."}
        </p>
      )}
      {receiverLoses && (
        <p>
          The {receiver.name} have to fit in that extra playing time, and the model cuts everyone's minutes to do it,
          even the stars'. A real coach would not, so part of their loss may come from the model alone.
        </p>
      )}
      {shortTeams.map((team) => (
        <p key={team.abbreviation}>
          The {team.name} do not have enough players left to fill their minutes. The model gives{" "}
          {openMinutes(team).toFixed(0)} of the {TEAM_MINUTES} minutes a game to replacement-level players, who are not
          listed below.
        </p>
      ))}
      {first.sends.length !== second.sends.length && (
        <p>
          The teams send different numbers of players, {first.sends.length} and {second.sends.length}. Roster size
          limits are ignored here.
        </p>
      )}
    </>
  );
}

/** The charts of both teams. They wait for the visitor to reach them before the bars move. */
function ResultSpreads({ teams }: { teams: WhatIfTeam[] }) {
  const charts = useRef<HTMLDivElement>(null);
  const [isReached, setIsReached] = useState(false);
  useEffect(() => {
    if (!charts.current) return;
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry?.isIntersecting) setIsReached(true);
      },
      // Leaves out the lowest third of the screen, where only the team names would show.
      { rootMargin: "0px 0px -33% 0px" },
    );
    observer.observe(charts.current);
    return () => observer.disconnect();
  }, []);
  return (
    <div ref={charts} className={isReached ? undefined : "not-reached"}>
      <TeamSpreads teams={teams} kind="your_trade" />
    </div>
  );
}

/** Shows what one simulated trade does to both teams, and always says which trade that is. */
export function TradeResult({ league, shown, isOutdated, headingRef }: Props) {
  const { trade, result, isExample } = shown;
  const axis = winsAxis(result.teams);
  const tradeWords = tradeInWords(league, trade);
  return (
    <>
      <section className="stage stage-with-chart" aria-labelledby="result-title">
        <div className="stage-top">
          <div className="result-top">
            <h2 id="result-title" ref={headingRef} tabIndex={-1}>
              {isExample ? "Saved example: result" : "Result of your trade"}
            </h2>
            <p className="result-trade">{tradeWords}</p>
            <p className="source">Rosters as of {formatDate(result.trade_date)}. Statistics: NBA.com.</p>
            {isExample && (
              <p>
                These teams really made this trade later that day. The <a href={EXAMPLE_AUDIT}>deadline audit</a> of it
                adds how the season ended.
              </p>
            )}
            {isOutdated && (
              <p className="notice">
                You have changed the trade since. Everything below is still for the trade named here.
              </p>
            )}
          </div>
          <Warning />
        </div>
        {/* The key starts the charts again for each new result. */}
        <ResultSpreads key={`${isExample} ${tradeWords}`} teams={result.teams} />
      </section>

      <div className="result-finding">
        <p className="finding">{findingInWords(league, result)}</p>
        <div className="result-cautions">
          <TradeCautions league={league} shown={shown} />
        </div>
      </div>

      <div className="team-panels">
        {result.teams.map((team) => (
          <TeamPanel key={team.abbreviation} team={team} snapshotDate={result.trade_date} axis={axis} />
        ))}
      </div>

      <section className="reading-notes">
        <h2>What to keep in mind</h2>
        <ul>
          <li>
            Rosters are those on the morning of {formatDate(result.trade_date)}, before that day's trades. Draft picks,
            contracts and roster size limits are ignored.
          </li>
          <SimulationNotes simulatedSeasons={result.simulated_seasons} />
          <li>Playoff chances split equal records at random, because the real tie-breaks are not modelled.</li>
        </ul>
      </section>

      <Lineups teams={result.teams} snapshotDate={result.trade_date} />
    </>
  );
}
