export type ScenarioKind = "no_trade" | "actual" | "alternative";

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
  scenarios: Scenario[];
  /** Null when no trade followed the rules and helped. */
  alternative: Alternative | null;
  /** The best gain each search found, in points per game. */
  search_gains: Record<SearchName, number>;
  players: PlayerRow[];
}

export type ModelName = "ridge" | "elo" | "game_score" | "xgboost" | "home_team_only";

export interface ModelScore {
  name: ModelName;
  log_loss: number;
  accuracy: number;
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

export interface Audit {
  title: string;
  notes: string[];
  deal_id: string;
  season: number;
  trade_date: string;
  simulated_seasons: number;
  includes_draft_picks: boolean;
  teams: TeamAudit[];
  backtest: {
    validation_season: number;
    validation_games: number;
    models: ModelScore[];
    trade_check: { training: TradeCheck; later: TradeCheck; all: TradeCheck };
  };
}
