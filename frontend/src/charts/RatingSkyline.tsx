import type { CSSProperties } from "react";
import type { LeaguePlayer } from "../api/types";
import { formatSigned } from "../format";
import { percentAlong, ticksBetween } from "./scale";

const STEP = 0.5;
/** Ratings have one decimal, so the step for 4.0 to 4.4 is drawn from 3.95 to 4.45. */
const HALF_DECIMAL = 0.05;
const GAP = 0.05;
/** A step for a single player would be too thin to see beside the tallest one. */
const LOWEST_HEIGHT = 0.022;

type FlagStyle = "first" | "second" | "average";

interface Flag {
  style: FlagStyle;
  name: string;
  rating: number;
  /** How far along the axis the rating is, from 0 to 100. */
  along: number;
  /** Near the right edge there is no room for a name on the right of the line. */
  isNameOnLeft: boolean;
}

interface Props {
  players: LeaguePlayer[];
  player: LeaguePlayer | null;
  compared: LeaguePlayer | null;
}

function stepOf(rating: number): number {
  return Math.floor(rating / STEP) * STEP;
}

function countBySteps(players: LeaguePlayer[]): Map<number, number> {
  const counts = new Map<number, number>();
  for (const { rating } of players) counts.set(stepOf(rating), (counts.get(stepOf(rating)) ?? 0) + 1);
  return counts;
}

/** Puts the flags in rows from the top down, in the order that keeps every line clear of the other names. */
function inRows(flags: Flag[]): Flag[] {
  const byRating = [...flags].sort((a, b) => a.rating - b.rating);
  return [
    ...byRating.filter((flag) => flag.rating < 0),
    ...byRating.filter((flag) => flag.style === "average"),
    ...byRating.filter((flag) => flag.isNameOnLeft).reverse(),
    ...byRating.filter((flag) => flag.style !== "average" && flag.rating >= 0 && !flag.isNameOnLeft),
  ];
}

function describe(players: LeaguePlayer[], counts: Map<number, number>, flags: Flag[]): string {
  const ratings = players.map((player) => player.rating);
  const [commonest, count] = [...counts].reduce((most, one) => (one[1] > most[1] ? one : most));
  const chosen = flags.filter((flag) => flag.style !== "average");
  return [
    `How many of the ${players.length} players have each rating, in half-point steps.`,
    `Ratings run from ${formatSigned(Math.min(...ratings))} to ${formatSigned(Math.max(...ratings))}.`,
    `The fullest step, ${formatSigned(commonest)} to ${formatSigned(commonest + STEP - 0.1)}, has ${count} players.`,
    "The league average is 0.",
    ...chosen.map(({ name, rating }) => `${name}: ${formatSigned(rating)}.`),
  ].join(" ");
}

/** Every player's rating as a step on the stage, with a flag on the steps of the players chosen. */
export function RatingSkyline({ players, player, compared }: Props) {
  const ratings = players.map((one) => one.rating);
  const min = Math.floor(Math.min(...ratings)) - 0.5;
  const max = Math.ceil(Math.max(...ratings));
  const counts = countBySteps(players);
  const mostPlayers = Math.max(...counts.values());
  const heightOf = (step: number) => Math.max((counts.get(step) ?? 0) / mostPlayers, LOWEST_HEIGHT);

  const chosen = [
    { style: "first" as const, player },
    { style: "second" as const, player: compared },
  ].flatMap(({ style, player: one }) =>
    one ? [{ style, name: one.name, rating: one.rating, along: percentAlong(one.rating, min, max) }] : [],
  );
  const isNearEdge = chosen.some((flag) => flag.along > 65);
  const average: Flag = {
    style: "average",
    name: "League average",
    rating: 0,
    along: percentAlong(0, min, max),
    isNameOnLeft: false,
  };
  // When one name has to go on the left, a close neighbour's does too, or they would cross.
  const flags = [average, ...chosen.map((flag) => ({ ...flag, isNameOnLeft: isNearEdge && flag.along > 50 }))];
  const rows = inRows(flags);
  // Only the steps below average are tall enough to run into a name.
  const rowsAbove = chosen.filter((flag) => flag.rating < 0).length;
  const isTie = player !== null && compared !== null && player.rating === compared.rating;

  return (
    <div
      className="skyline"
      role="img"
      aria-label={describe(players, counts, flags)}
      style={{ "--rows-above": rowsAbove } as CSSProperties}
    >
      <div className="skyline-plot">
        {/* Stretched to fit, so one unit across is one rating point and the full height is the tallest step. */}
        <svg viewBox={`${min} 0 ${max - min} 1`} preserveAspectRatio="none">
          {[...counts.keys()].map((step) => {
            const height = heightOf(step);
            // Two players on one step share it, with the lower rating on the left.
            const here = chosen.filter(({ rating }) => stepOf(rating) === step).sort((a, b) => a.rating - b.rating);
            const colors = here.length > 0 ? here.map(({ style }) => style) : ["nobody"];
            const width = (STEP - GAP) / colors.length;
            return colors.map((color, place) => (
              <rect
                key={`${step} ${place}`}
                className={`skyline-${color}`}
                x={step - HALF_DECIMAL + GAP / 2 + place * width}
                y={1 - height}
                width={width}
                height={height}
              />
            ));
          })}
        </svg>
        {flags.map((flag) => (
          <div
            key={flag.style}
            className={`skyline-flag ${flag.style}-flag ${flag.isNameOnLeft ? "name-on-left" : ""}`}
            style={
              {
                "--row": rows.indexOf(flag),
                left: `${flag.along}%`,
                bottom: flag.style === "average" ? 0 : `${heightOf(stepOf(flag.rating)) * 100}%`,
                // Two equal ratings stand side by side.
                marginLeft: isTie && flag.style === "second" ? 3 : 0,
              } as CSSProperties
            }
          >
            <p>
              <strong>{flag.name}</strong>{" "}
              <span className="number">{flag.style === "average" ? 0 : formatSigned(flag.rating)}</span>
            </p>
          </div>
        ))}
      </div>
      <div className="skyline-axis">
        {ticksBetween(min, max, 2).map((tick) => (
          <span key={tick} style={{ left: `${percentAlong(tick, min, max)}%` }}>
            {formatSigned(tick, 0)}
          </span>
        ))}
      </div>
    </div>
  );
}
