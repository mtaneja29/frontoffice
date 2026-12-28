import type { CalibrationGroup, FinalScore, ModelName, ModelScore, RangeCheck, TradeCheck } from "./api/types";
import { formatList } from "./format";

/** The model behind the audits. The others are there to compare it with. */
export const OUR_MODEL: ModelName = "ridge";

const NAMES_IN_TEXT: Record<ModelName, string> = {
  ridge: "our model",
  elo: "Elo",
  game_score: "Game Score",
  xgboost: "XGBoost",
  home_team_only: "always favouring the home team",
};

function namesOf(models: ModelScore[]): string {
  return formatList(models.map((model) => NAMES_IN_TEXT[model.name]));
}

function capitalise(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

function splitModels<Score extends ModelScore>(models: Score[]): { ours: Score; rivals: Score[] } {
  const ours = models.find((model) => model.name === OUR_MODEL);
  if (!ours) throw new Error(`The model report has no scores for ${OUR_MODEL}`);
  return { ours, rivals: models.filter((model) => model !== ours) };
}

/** Orders models from best to worst. */
export function byLogLoss<Score extends ModelScore>(models: Score[]): Score[] {
  return [...models].sort((a, b) => a.log_loss - b.log_loss);
}

/** Says whether our model won, whichever way it went. */
export function rankInWords(models: ModelScore[]): string {
  const { ours, rivals } = splitModels(models);
  const better = rivals.filter((model) => model.log_loss < ours.log_loss);
  const pickedMore = rivals.filter((model) => model.accuracy > ours.accuracy);
  const picks =
    pickedMore.length === 0
      ? "No other model picked more winners."
      : `${capitalise(namesOf(pickedMore))} picked more winners.`;
  if (better.length === 0) return `No other model had a lower log loss than ours. ${picks}`;
  return `Our model lost: ${namesOf(better)} had a lower log loss. ${picks}`;
}

/** Answers the question set before the final test: is our model better than Elo? */
export function againstEloInWords(models: FinalScore[]): string {
  const elo = models.find((model) => model.name === "elo");
  if (!elo) throw new Error("The final test has no scores for Elo");
  const { low, high } = elo.log_loss_above_chosen;
  if (low > 0) return "It did.";
  if (high < 0) return "It did not: Elo was better, and by more than luck would explain.";
  return "It is too close to call. The 90% range of the gap includes zero, so luck could explain it.";
}

/** Sorts the other models by whether their gap to ours is too wide to be luck. */
export function othersInWords(models: FinalScore[]): string {
  const others = splitModels(models).rivals.filter((model) => model.name !== "elo");
  const worse = others.filter((model) => model.log_loss_above_chosen.low > 0);
  const better = others.filter((model) => model.log_loss_above_chosen.high < 0);
  const unclear = others.filter((model) => !worse.includes(model) && !better.includes(model));
  const sentences: string[] = [];
  if (better.length > 0) sentences.push(`Our model was clearly worse than ${namesOf(better)}.`);
  if (worse.length > 0) sentences.push(`Our model was clearly better than ${namesOf(worse)}.`);
  if (unclear.length > 0) sentences.push(`It is too close to call against ${namesOf(unclear)} as well.`);
  return sentences.join(" ");
}

export function lowestInWords(models: ModelScore[]): string {
  const lowest = byLogLoss(models).slice(0, 1);
  return `${capitalise(namesOf(lowest))} had the lowest log loss of all.`;
}

function asPercent(share: number): string {
  return `${Math.round(share * 100)}%`;
}

/** Points out the group of games where the chances were furthest from what happened. */
export function largestMissInWords(groups: CalibrationGroup[]): string {
  const sizeOfMiss = (group: CalibrationGroup) => Math.abs(group.predicted - group.won);
  const worst = groups.reduce((a, b) => (sizeOfMiss(b) > sizeOfMiss(a) ? b : a));
  return `The largest miss: in ${worst.games} games the home team was given ${asPercent(worst.predicted)} on average, and won ${asPercent(worst.won)}.`;
}

/** Compares how often the range held with how often the model expected it to. */
export function rangeInWords(check: RangeCheck): string {
  const count = `${check.inside} of ${check.team_seasons} team seasons, or ${(check.share * 100).toFixed(1)}%, finished inside their range`;
  return `${count}. The model expected ${(check.expected_share * 100).toFixed(1)}%.`;
}

export function startInWords(check: RangeCheck): string {
  return check.days_from_deadline < 0
    ? `${-check.days_from_deadline} days before the trade deadline`
    : "The day after the trade deadline";
}

export function slopeInWords(check: TradeCheck): string {
  const cases = `Across ${check.team_trades} cases, `;
  const direction = `The direction was right in ${asPercent(check.right_direction)} of them.`;
  if (check.slope < 0) {
    const size = Math.abs(check.slope).toFixed(2);
    return `The estimates did not come true. ${cases}results moved ${size} points the opposite way for each point predicted. ${direction} A coin toss would get about 50%.`;
  }
  if (check.low <= 0) {
    return `${cases}the range includes zero, so these trades do not show that the estimates come true. ${direction}`;
  }
  if (check.high < 1) return "Results moved the way the estimates said, but by less.";
  if (check.low > 1) return "Results moved the way the estimates said, and by more.";
  return "Results moved the way the estimates said, and the range includes 1.";
}
