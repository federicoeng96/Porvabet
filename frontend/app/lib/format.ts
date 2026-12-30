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

export function formatDayTime(iso: string): string {
  return new Date(iso).toLocaleString("it-IT", {
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

// "12,50 €" also with "12.5".
export function euros(value: number): string {
  return value.toLocaleString("it-IT", { style: "currency", currency: "EUR" });
}

export function decimal(value: number, digits = 2): string {
  return value.toFixed(digits).replace(".", ",");
}

export function percent(value: number): string {
  return `${decimal(value * 100, 1).replace("-0,0", "0,0")}%`;
}

// The average gain or loss on 100 euros: "+4,20 €", "-1,35 €".
export function perHundred(value: number): string {
  const text = decimal(value * 100).replace("-0,00", "0,00");
  return `${value > 0 ? "+" : ""}${text} €`;
}

// Names and sentences that come from the server: "Over/Under 2.5 gol", "71.2%".
export function withComma(text: string): string {
  return text.replace(/(\d)\.(\d)/g, "$1,$2");
}

// "Market Average" is the name in the data files.
export function sourceName(bookmaker: string): string {
  return bookmaker === "Market Average" ? "media bookmaker" : bookmaker;
}

export function bandText(band: RiskBandOut): string {
  const from = `quota da ${decimal(band.min_odds)}`;
  return band.max_odds === null ? `${from} in su` : `${from} a ${decimal(band.max_odds)}`;
}

export const REASONS: Record<SelectionOut["reason"], string> = {
  VALUE: "una quota vera paga più della quota giusta",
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
