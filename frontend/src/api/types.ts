export type ScenarioKind = "no_trade" | "actual";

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
}

export interface PlayerRow {
  name: string;
  position: string;
  rating: number;
  /** Null when the player is not on the team in that version. */
  minutes_no_trade: number | null;
  minutes_actual: number | null;
}

export interface TeamAudit {
  abbreviation: string;
  name: string;
  wins_before: number;
  games_left: number;
  real_wins: number;
  scenarios: Scenario[];
  change: { mean_wins: number; standard_error: number };
  strength: Record<ScenarioKind, number>;
  players: PlayerRow[];
}

export interface BacktestScores {
  log_loss: number;
  brier: number;
  accuracy: number;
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
    simple_ratings: BacktestScores;
    home_team_only: BacktestScores;
  };
}
