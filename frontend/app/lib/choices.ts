import { isOutOfBand } from "./odds";
import type { Family, MatchDetailOut, PriceFamily, RiskBandOut, SelectionOut } from "./types";

export type FamilyFilter = Family | "ALL";

export const FAMILIES: { family: Family; name: string }[] = [
  { family: "RESULT", name: "Risultato" },
  { family: "GOALS", name: "Gol" },
  { family: "CORNERS", name: "Corner" },
  { family: "CARDS", name: "Cartellini" },
  { family: "FOULS", name: "Falli" },
  { family: "SHOTS", name: "Tiri" },
];

// The rows of the comparison: the corners of one team are priced on their own.
export const PRICE_FAMILIES: { family: PriceFamily; name: string }[] = [
  { family: "RESULT", name: "Risultato" },
  { family: "GOALS", name: "Gol" },
  { family: "CORNERS", name: "Corner totali" },
  { family: "TEAM_CORNERS", name: "Corner di squadra" },
  { family: "CARDS", name: "Cartellini" },
  { family: "FOULS", name: "Falli" },
  { family: "SHOTS", name: "Tiri" },
  { family: "ALL", name: "Tutte insieme" },
];

// Where the count used here and the bookmaker's can differ (DATA_SOURCES.md, "Regole di
// conteggio").
export const COUNTING_RULES: Partial<Record<Family, string>> = {
  CORNERS: "Un corner assegnato e poi non battuto può essere contato in modo diverso.",
  CARDS:
    "Qui giallo e rosso valgono 1. Un doppio giallo conta 1 in Premier League e 2 in Serie A, perché la fonte li registra così. Per il bookmaker il rosso può valere 2 e i cartellini in panchina possono non contare.",
  FOULS: "Qui sono i falli fischiati; il fuorigioco non è un fallo. Fornitori diversi possono dare numeri diversi.",
  SHOTS:
    "La fonte non dice cosa conta come tiro. Di solito i tiri totali comprendono quelli ribattuti e un palo non è un tiro in porta, ma non per tutti i bookmaker.",
};

export interface Choice {
  band: RiskBandOut;
  main: SelectionOut | null; // null = no selection has odds in this band
  alternatives: SelectionOut[];
}

export function outcomeOf(match: MatchDetailOut, id: number): SelectionOut | undefined {
  return match.markets.flatMap((market) => market.outcomes).find((o) => o.market_outcome_id === id);
}

export function riskLevelOf(match: MatchDetailOut, selection: SelectionOut): number | undefined {
  return match.bands.find((band) => !isOutOfBand(selection.bookmaker_odds, band))?.risk_level;
}

export function choiceOf(match: MatchDetailOut, filter: FamilyFilter, riskLevel: number): Choice {
  const ids = match.choices[filter]?.[riskLevel - 1] ?? [];
  const [main = null, ...alternatives] = ids.flatMap((id) => outcomeOf(match, id) ?? []);
  return { band: match.bands[riskLevel - 1], main, alternatives };
}
