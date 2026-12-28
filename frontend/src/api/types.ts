export type ScenarioKind = "no_trade" | "actual" | "alternative" | "your_trade";

export interface WinTotal {
  wins: number;
  share: number;
}

export interface Scenario {
  kind: ScenarioKind;
  mean_wins: number;
  low_wins: number;
  high_wins: number;
  win_totals: WinTotal[];
  playoff_chance: number;
  title_chance: number;
  /** All changes are measured from the no-trade version. */
  wins_change: number;
  wins_change_error: number;
  points_change: number;
  points_change_low: number;
  points_change_high: number;
}

export interface Alternative {
  partner: string;
  sends: string[];
  gets: string[];
  partner_points_change: number;
}

export type SearchName = "integer_program" | "greedy" | "random";

export interface PlayerRow {
  name: string;
  position: string;
  /** Points per 48 minutes above an average minute in the league. */
  rating: number;
  /** Null when the player is not on the team in that version. */
  minutes: Partial<Record<ScenarioKind, number | null>>;
}

export interface TeamAudit {
  abbreviation: string;
  name: string;
  wins_before: number;
  games_left: number;
  real_wins: number;
  /** The team's other trades on the trade date or later in the regular season. */
  later_trades: number;
  scenarios: Scenario[];
  /** Null when no trade followed the rules and helped. */
  alternative: Alternative | null;
  /** The best gain each search found, in points per game. */
  search_gains: Record<SearchName, number>;
  players: PlayerRow[];
}

export interface Audit {
  title: string;
  notes: string[];
  /** True for the trade used to build the audit, whose season also helped set up the model. */
  is_development: boolean;
  deal_id: string;
  season: number;
  trade_date: string;
  simulated_seasons: number;
  includes_draft_picks: boolean;
  teams: TeamAudit[];
}

export interface AuditSummary {
  deal_id: string;
  title: string;
  season: number;
  trade_date: string;
  is_development: boolean;
  /** The change is the real trade against no trade. */
  teams: { abbreviation: string; name: string; wins_change: number }[];
}

export interface AuditList {
  rules: string[];
  considered: number;
  /** Newest first, with the development trade last. */
  audits: AuditSummary[];
}

export type ModelName = "ridge" | "elo" | "game_score" | "xgboost" | "home_team_only";

export interface ModelScore {
  name: ModelName;
  log_loss: number;
  brier: number;
  accuracy: number;
}

export interface ValidationScore extends ModelScore {
  next_season_log_loss: number;
}

export interface FinalScore extends ModelScore {
  /** Log loss minus the ridge model's, with a 90% range. Above zero is worse than ridge. */
  log_loss_above_chosen: { mean: number; low: number; high: number };
  by_season: Record<string, { games: number; log_loss: number; accuracy: number }>;
}

/** Games grouped by the home team's predicted chance, and how often the home team won. */
export interface CalibrationGroup {
  games: number;
  predicted: number;
  won: number;
}

/** How often a team's real wins landed inside the range the model gave. */
export interface RangeCheck {
  /** When the seasons were simulated from: -30 is a month before the trade deadline, 1 the day after it. */
  days_from_deadline: number;
  team_seasons: number;
  inside: number;
  share: number;
  expected_share: number;
  seasons: number[];
}

/** How many real points came with each point the model predicted, over many trades. */
export interface TradeCheck {
  seasons: number[];
  team_trades: number;
  team_seasons: number;
  /** Share of cases where the result moved the way the model said. */
  right_direction: number;
  slope: number;
  low: number;
  high: number;
}

export type StatName =
  | "two_made"
  | "three_made"
  | "free_throw_made"
  | "field_goal_missed"
  | "free_throw_missed"
  | "oreb"
  | "dreb"
  | "ast"
  | "stl"
  | "blk"
  | "tov"
  | "pf";

export interface StatWeight {
  stat: StatName;
  points: number;
  low: number;
  high: number;
}

export interface FinalTest {
  seasons: number[];
  games: number;
  models: FinalScore[];
  calibration_table: CalibrationGroup[];
  range_check: RangeCheck[];
  trade_check: TradeCheck;
}

export interface ModelReport {
  train: { seasons: number[]; games: number };
  validation: {
    season: number;
    games: number;
    models: ValidationScore[];
    calibration_table: CalibrationGroup[];
  };
  calibration_season: number;
  calibration_games: number;
  home_advantage: number;
  weights: StatWeight[];
  trade_check: { training: TradeCheck; later: TradeCheck; all: TradeCheck };
  development_range_check: RangeCheck[];
  final_test: FinalTest;
}

export type RadarMetric =
  | "points"
  | "true_shooting"
  | "threes"
  | "assists"
  | "offensive_rebounds"
  | "defensive_rebounds"
  | "steals"
  | "blocks";

export interface LeagueTeam {
  abbreviation: string;
  name: string;
  conference: "East" | "West";
  wins: number;
  losses: number;
}

export interface LeaguePlayer {
  id: number;
  name: string;
  /** The team's abbreviation. */
  team: string;
  position: string;
  /** Points per 48 minutes above an average minute in the league, with a 90% range. */
  rating: number;
  rating_low: number;
  rating_high: number;
  /** Minutes over his last ten games, times the share of games he plays. */
  expected_minutes: number;
  /** The share of his teams' games he has played in, from 0 to 1. */
  availability: number;
  /** Made-up prices, by recent minutes and by last season's Game Score. */
  price: number;
  second_price: number;
  /** Whole percentiles from 0 to 100. Null when he has not played enough to be compared. */
  percentiles: Record<RadarMetric, number> | null;
}

/** Every player who had appeared by one morning, with what the Trade lab and Players page need. */
export interface League {
  as_of_date: string;
  season: number;
  percentile_group: { minimum_minutes: number; players: number };
  /** Where the league's average minute, with a rating of 0, would rank in that group. */
  average_percentiles: Record<RadarMetric, number>;
  /** The rules the audit's searches follow. The Trade lab only reports on them. */
  trade_rules: { price_match_percent: number; price_allowance: number; minutes_allowance: number };
  teams: LeagueTeam[];
  /** Highest rating first. */
  players: LeaguePlayer[];
}

export interface TradeSide {
  /** The team's abbreviation. */
  team: string;
  /** Ids of the players it sends to the other side. */
  sends: number[];
}

/** What the simulator is sent. */
export interface TradeRequest {
  sides: [TradeSide, TradeSide];
}

export type WhatIfTeam = Pick<
  TeamAudit,
  "abbreviation" | "name" | "wins_before" | "games_left" | "scenarios" | "players"
>;

/** What the simulator answers, with the versions "no_trade" and "your_trade". */
export interface WhatIf {
  trade_date: string;
  simulated_seasons: number;
  /** In the order of the request's sides. */
  teams: [WhatIfTeam, WhatIfTeam];
}

/** A finished simulation saved with the site, shown first and when the simulator cannot run. */
export interface SavedExample {
  request: TradeRequest;
  result: WhatIf;
}
