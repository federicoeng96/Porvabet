import type { SelectionOut } from "./types";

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

export function percent(value: number): string {
  return `${(value * 100).toFixed(1)}%`;
}

// Bet365 stands in for ePlay24, which publishes no odds we may read.
export function oddsSource(sel: SelectionOut): string {
  return sel.bookmaker_name === "Bet365" ? "Bet365, al posto di ePlay24" : (sel.bookmaker_name ?? "n/d");
}

const OUTCOME_NAMES: Record<string, string> = {
  HOME: "1 (casa)",
  DRAW: "X (pareggio)",
  AWAY: "2 (ospite)",
  OVER: "Over",
  UNDER: "Under",
};

export function outcomeName(code: string): string {
  return OUTCOME_NAMES[code] ?? code;
}
