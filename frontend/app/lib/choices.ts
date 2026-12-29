import type { Family, MatchDetailOut, RiskBandOut, SelectionOut } from "./types";

export type FamilyFilter = Family | "ALL";

export const FAMILIES: { family: Family; name: string }[] = [
  { family: "RESULT", name: "Risultato" },
  { family: "GOALS", name: "Gol" },
  { family: "CORNERS", name: "Corner" },
  { family: "CARDS", name: "Cartellini" },
  { family: "FOULS", name: "Falli" },
  { family: "SHOTS", name: "Tiri" },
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

export function choiceOf(match: MatchDetailOut, filter: FamilyFilter, riskLevel: number): Choice {
  const ids = match.choices[filter]?.[riskLevel - 1] ?? [];
  const outcomes = match.markets.flatMap((market) => market.outcomes);
  const [main = null, ...alternatives] = ids.flatMap((id) => outcomes.find((o) => o.market_outcome_id === id) ?? []);
  return { band: match.bands[riskLevel - 1], main, alternatives };
}
