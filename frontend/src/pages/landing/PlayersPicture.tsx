import type { League } from "../../api/types";
import { LineKey } from "../../charts/Radar";
import { SkillsRadar } from "../../components/SkillsRadar";
import { formatDate } from "../../format";
import { playersAddress } from "../../players";
import { PictureLink } from "./PictureLink";

const LEBRON_JAMES = 2544;
const STEPHEN_CURRY = 201939;
const SHOWN = [
  { id: LEBRON_JAMES, style: "first" as const },
  { id: STEPHEN_CURRY, style: "second" as const },
];

/** Two well-known players on the radar of the Players page. */
export function PlayersPicture({ league }: { league: League }) {
  // Leaves out a player who is missing or has no percentiles.
  const profiles = SHOWN.flatMap(({ id, style }) => {
    const player = league.players.find((one) => one.id === id);
    return player?.percentiles ? [{ label: player.name, style, percentiles: player.percentiles }] : [];
  });
  const { players, minimum_minutes } = league.percentile_group;
  return (
    <>
      <div className="picture-frame">
        <ul className="picture-key">
          {profiles.map(({ label, style }) => (
            <li key={label}>
              <LineKey style={style} />
              {label}
            </li>
          ))}
        </ul>
        <SkillsRadar profiles={profiles} />
        <PictureLink href={playersAddress(LEBRON_JAMES, STEPHEN_CURRY)} />
      </div>
      <figcaption>
        Percentiles among the {players} players with at least {minimum_minutes} minutes: 100 is the edge.{" "}
        {formatDate(league.as_of_date)}. Statistics: NBA.com.
      </figcaption>
    </>
  );
}
