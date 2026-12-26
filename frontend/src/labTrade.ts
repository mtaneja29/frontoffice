import type { League, LeaguePlayer, LeagueTeam, TradeRequest, TradeSide } from "./api/types";
import { endSentence, formatList } from "./format";

export const MOST_PLAYERS_SENT = 5;

type Pair<Item> = [Item, Item];

export interface RuleCheck {
  label: string;
  /** What each side sends, in the order of the trade's sides. */
  sent: Pair<number>;
  decimals: number;
  isMet: boolean;
}

export function teamOf(league: League, side: TradeSide): LeagueTeam {
  const team = league.teams.find((one) => one.abbreviation === side.team);
  if (!team) throw new Error(`The league has no team called ${side.team}`);
  return team;
}

export function playersSent(league: League, side: TradeSide): LeaguePlayer[] {
  return league.players.filter((player) => side.sends.includes(player.id));
}

export function isComplete(trade: TradeRequest): boolean {
  return trade.sides.every((side) => side.sends.length > 0);
}

/** Two trades are the same when the same players move, in whatever order they were picked. */
export function isSameTrade(one: TradeRequest, other: TradeRequest): boolean {
  const inOneOrder = (trade: TradeRequest) =>
    trade.sides
      .map((side) => `${side.team} ${[...side.sends].sort((a, b) => a - b).join(" ")}`)
      .sort()
      .join(" for ");
  return inOneOrder(one) === inOneOrder(other);
}

export function tradeInWords(league: League, trade: TradeRequest): string {
  const [first, second] = trade.sides;
  const names = (side: TradeSide) => formatList(playersSent(league, side).map((player) => player.name));
  const partner = teamOf(league, second).name;
  return endSentence(`The ${teamOf(league, first).name} send ${names(first)} to the ${partner} for ${names(second)}`);
}

function sumOf(players: LeaguePlayer[], amount: (player: LeaguePlayer) => number): number {
  return players.reduce((sum, player) => sum + amount(player), 0);
}

function minutesSent(league: League, side: TradeSide): number {
  return sumOf(playersSent(league, side), (player) => player.expected_minutes);
}

/** How many more minutes a game the first side sends than it gets back. Below zero when it sends fewer. */
function minutesGap(league: League, trade: TradeRequest): number {
  const [first, second] = trade.sides;
  // The minutes have two decimals, so this can differ from the searches right at the limit.
  // Rounding removes the tiny error left by adding them up.
  return Math.round((minutesSent(league, first) - minutesSent(league, second)) * 100) / 100;
}

/** Finds the side that sends more playing time than the rule allows. Null when the minutes match. */
export function sideSendingMinutes(league: League, trade: TradeRequest): { team: LeagueTeam; minutes: number } | null {
  const gap = minutesGap(league, trade);
  if (Math.abs(gap) <= league.trade_rules.minutes_allowance) return null;
  const [first, second] = trade.sides;
  return { team: teamOf(league, gap > 0 ? first : second), minutes: Math.abs(gap) };
}

/** Checks the rules the audit's searches follow. prices_match in model/trade_search.py is the same rule. */
export function checkRules(league: League, trade: TradeRequest): RuleCheck[] {
  const { price_match_percent, price_allowance } = league.trade_rules;
  const [first, second] = trade.sides;

  const pricesMatch = (sent: number, got: number) =>
    got * 100 <= sent * price_match_percent + price_allowance * 100;
  const checkPrices = (label: string, price: (player: LeaguePlayer) => number): RuleCheck => {
    const byFirst = sumOf(playersSent(league, first), price);
    const bySecond = sumOf(playersSent(league, second), price);
    const isMet = pricesMatch(byFirst, bySecond) && pricesMatch(bySecond, byFirst);
    return { label, sent: [byFirst, bySecond], decimals: 0, isMet };
  };

  return [
    checkPrices("Minutes price", (player) => player.price),
    checkPrices("Stats price", (player) => player.second_price),
    {
      label: "Minutes",
      sent: [minutesSent(league, first), minutesSent(league, second)],
      // With one decimal, a gap of 3.03 would look like a 3.0 that keeps to the rule.
      decimals: 2,
      isMet: sideSendingMinutes(league, trade) === null,
    },
  ];
}
