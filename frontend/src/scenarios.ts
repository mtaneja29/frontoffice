import type { ScenarioKind } from "./api/types";

export const SCENARIOS: Record<ScenarioKind, { label: string; color: string }> = {
  no_trade: { label: "No trade", color: "var(--blue)" },
  actual: { label: "Real trade", color: "var(--accent)" },
  alternative: { label: "Alternative", color: "var(--green)" },
  your_trade: { label: "This trade", color: "var(--accent)" },
};
