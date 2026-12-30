import type { RiskBandOut, SelectionOut } from "./types";

export function formatDateTime(iso: string | null): string {
  if (iso === null) return "mai";
  return new Date(iso).toLocaleString("it-IT", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

// "12,50 €" also with "12.5".
export function euros(value: number): string {
  return value.toLocaleString("it-IT", { style: "currency", currency: "EUR" });
}

export function percent(value: number): string {
  return `${(value * 100).toFixed(1).replace("-0.0", "0.0")}%`;
}

// "Market Average" is the name in the data files.
export function sourceName(bookmaker: string): string {
  return bookmaker === "Market Average" ? "media di mercato" : bookmaker;
}

export function bandText(band: RiskBandOut): string {
  const from = `quota da ${band.min_odds.toFixed(2)}`;
  return band.max_odds === null ? `${from} in su` : `${from} a ${band.max_odds.toFixed(2)}`;
}

export const REASONS: Record<SelectionOut["reason"], string> = {
  VALUE: "value",
  UNUSUAL: "esito insolito, convenienza da verificare",
  ORDINARY: "esito nella norma, convenienza da verificare",
};

export const EMPTY_BAND = "nessuna selezione in questa fascia";

const OUTCOME_NAMES: Record<string, string> = {
  HOME: "1 (casa)",
  DRAW: "X (pareggio)",
  AWAY: "2 (ospite)",
  OVER: "Over",
  UNDER: "Under",
  HOME_DRAW: "1X",
  DRAW_AWAY: "X2",
  HOME_AWAY: "12",
  YES: "Goal (sì)",
  NO: "No goal",
};

export function outcomeName(code: string): string {
  return OUTCOME_NAMES[code] ?? code;
}
