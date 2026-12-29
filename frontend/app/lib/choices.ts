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
