import type { AuditList, League, SavedExample } from "../../api/types";
import type { Loaded } from "../../api/useJson";
import { TradeTable } from "../../components/TradeTable";
import { PlayersPicture } from "./PlayersPicture";
import { RosterPicture } from "./RosterPicture";

function DeadlineAudit({ list }: { list: Loaded<AuditList> }) {
  return (
    <div className="text-over-table">
      <div className="landing-text">
        <h3>Deadline audit: ten real trades</h3>
        <p>
          See the estimates for both teams. Nine trades were made in the 30 days up to the 2024, 2025 and 2026 deadlines
          and were chosen by written rules. The tenth, Kyrie Irving to Dallas, is the one the audit was built on.
        </p>
      </div>
      {list.status !== "ready" && (
        <p className="trades-space">{list.status === "failed" && "The list of trades did not load."}</p>
      )}
      {list.status === "ready" && (
        <div className="table-scroll">
          <TradeTable audits={list.content.audits} />
          <p className="source">Estimated change in wins from each trade. Statistics: NBA.com.</p>
        </div>
      )}
    </div>
  );
}

/** Holds the place of a picture until its files arrive, so that nothing moves. */
function PictureSpace({ hasFailed }: { hasFailed: boolean }) {
  return <p className="picture-frame">{hasFailed && "This picture did not load."}</p>;
}

function Players({ league }: { league: Loaded<League> }) {
  return (
    <div>
      <div className="landing-text">
        <h3>Players: compare any two</h3>
        <p>
          Look up a player’s rating, with the range the model puts around it, and compare him with another on eight
          skills, from scoring to rebounds.
        </p>
        <a href="#/players">Open Players</a>
      </div>
      <figure>
        {league.status === "ready" ? (
          <PlayersPicture league={league.content} />
        ) : (
          <PictureSpace hasFailed={league.status === "failed"} />
        )}
      </figure>
    </div>
  );
}

function TradeLab({ league, example }: { league: Loaded<League>; example: Loaded<SavedExample> }) {
  return (
    <div>
      <div className="landing-text">
        <h3>Trade lab: build your own</h3>
        <p>
          Swap up to five players each way between two teams and simulate the rest of the season with and without the
          trade. The site also checks the deal against its own simple rules, with made-up prices, not real salaries.
        </p>
        <a href="#/lab">Open the Trade lab</a>
      </div>
      <figure>
        {league.status === "ready" && example.status === "ready" ? (
          <RosterPicture league={league.content} sending={example.content.request.sides[0]} />
        ) : (
          <PictureSpace hasFailed={league.status === "failed" || example.status === "failed"} />
        )}
      </figure>
    </div>
  );
}

interface Props {
  list: Loaded<AuditList>;
  league: Loaded<League>;
  example: Loaded<SavedExample>;
}

export function WhatYouCanDo({ list, league, example }: Props) {
  return (
    <section className="landing-section">
      <h2>What you can do here</h2>
      <DeadlineAudit list={list} />
      <div className="pictures">
        <Players league={league} />
        <TradeLab league={league} example={example} />
      </div>
    </section>
  );
}
