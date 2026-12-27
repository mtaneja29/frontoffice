import type { AuditList } from "../../api/types";
import { isConnected } from "../../api/simulator";
import type { Loaded } from "../../api/useJson";
import { TradeTable } from "../../components/TradeTable";
import playersPhoneImage from "../../images/players-phone.webp";
import playersImage from "../../images/players.webp";
import labPhoneImage from "../../images/trade-lab-phone.webp";
import labImage from "../../images/trade-lab.webp";

/** Below this width the pictures swap to versions drawn for a phone. */
const PHONE = "(max-width: 39.99rem)";

function DeadlineAudit({ list }: { list: Loaded<AuditList> }) {
  return (
    <div className="text-and-table">
      <div className="landing-text">
        <h2>What you can do here</h2>
        <h3>Deadline audit: ten real trades</h3>
        <p>
          See the estimates for both teams. Nine trades were made in the 30 days up to the 2024, 2025 and 2026 deadlines
          and were chosen by written rules. The tenth, Kyrie Irving to Dallas, is the one the audit was built on.
        </p>
        <a href="#/audits">Explore the trades</a>
      </div>
      {list.status === "loading" && <div className="trades-space" />}
      {list.status === "ready" && (
        <div className="table-scroll">
          <TradeTable audits={list.content.audits} />
          <p className="source">Estimated change in wins from each trade. Statistics: NBA.com.</p>
        </div>
      )}
    </div>
  );
}

function Players() {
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
        {/* The sizes let the browser keep the space before a picture arrives. */}
        <picture>
          <source media={PHONE} srcSet={playersPhoneImage} width={756} height={709} />
          <img
            src={playersImage}
            width={1028}
            height={751}
            loading="lazy"
            alt="A radar chart of two players over eight skills. Curry is far ahead on threes, James on defensive rebounds."
          />
        </picture>
        <figcaption>
          LeBron James (orange) and Stephen Curry (blue), 5 February 2026, among the 309 players with at least 500
          minutes. Statistics: NBA.com.
        </figcaption>
      </figure>
    </div>
  );
}

function TradeLab() {
  return (
    <div>
      <div className="landing-text">
        <h3>Trade lab: build your own</h3>
        <p>
          Swap up to five players each way between two teams. The site checks the deal against its own simple rules, with
          made-up prices, not real salaries.
          {!isConnected &&
            " You can build a trade and check it, but for now only one saved example has simulated results."}
        </p>
        <a href="#/lab">Open the Trade lab</a>
      </div>
      <figure>
        <picture>
          <source media={PHONE} srcSet={labPhoneImage} width={666} height={785} />
          <img
            src={labImage}
            width={1200}
            height={731}
            loading="lazy"
            alt="Chicago Bulls players with their ratings, minutes and made-up prices. Ayo Dosunmu is ticked to leave."
          />
        </picture>
        <figcaption>Rosters on the morning of 5 February 2026. Statistics: NBA.com.</figcaption>
      </figure>
    </div>
  );
}

export function WhatYouCanDo({ list }: { list: Loaded<AuditList> }) {
  return (
    <section className="landing-section">
      <DeadlineAudit list={list} />
      <div className="pictures">
        <Players />
        <TradeLab />
      </div>
    </section>
  );
}
