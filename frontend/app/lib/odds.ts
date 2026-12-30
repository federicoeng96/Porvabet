import { useCallback, useState } from "react";
import type { RiskBandOut, SelectionOut } from "./types";

// Above this the price is usually a typo or out of date (same limit as
// MAX_PLAUSIBLE_VALUE in bet_register.py).
export const CHECK_ODDS_ABOVE = 0.15;

// The ePlay24 price of one selection: what is in the field now, and what the
// server has. null = no price.
export interface OddsEntry {
  odds: number | null;
  savedOdds: number | null;
  savedAt: string | null;
}

// Entries changed on this page, by market_outcome_id.
export type TypedOdds = Record<number, OddsEntry>;
export type ChangeOdds = (sel: SelectionOut, change: Partial<OddsEntry>) => void;

export function useTypedOdds(): [TypedOdds, ChangeOdds] {
  const [typed, setTyped] = useState<TypedOdds>({});
  const change = useCallback<ChangeOdds>((sel, part) => {
    setTyped((prev) => ({ ...prev, [sel.market_outcome_id]: { ...oddsEntry(sel, prev), ...part } }));
  }, []);
  return [typed, change];
}

// How good a price is on average: it gains, it is nearly fair, or it is expensive
// (`cost_grade` in value.py).
export type Grade = "GREEN" | "YELLOW" | "RED";

export function gradeOf(value: number, yellowMaxLoss: number): Grade {
  const clean = Number(value.toFixed(9)); // removes only the noise of binary fractions
  if (clean > 0) return "GREEN";
  return clean >= -yellowMaxLoss ? "YELLOW" : "RED";
}

export interface Price {
  odds: number;
  source: string; // as in SelectionOut.bookmaker_name
  value: number; // average gain (or loss, below zero) of 1 euro at these odds
  grade: Grade;
  verified: boolean; // false = no market average to check the probability against
  checkOdds: boolean;
}

export function oddsEntry(sel: SelectionOut, typed: TypedOdds): OddsEntry {
  return (
    typed[sel.market_outcome_id] ?? {
      odds: sel.eplay24_odds,
      savedOdds: sel.eplay24_odds,
      savedAt: sel.eplay24_entered_at,
    }
  );
}

export function priceOf(sel: SelectionOut, typed: TypedOdds): Price {
  const own = oddsEntry(sel, typed).odds;
  const odds = own ?? sel.bookmaker_odds;
  const source = own !== null ? "ePlay24" : sel.bookmaker_name;
  const value = sel.probability * odds - 1;
  return {
    odds,
    source,
    value,
    grade: gradeOf(value, sel.yellow_max_loss),
    verified: sel.market_probability !== null,
    checkOdds: value > CHECK_ODDS_ABOVE,
  };
}

// Among the selections with an ePlay24 price, the one that costs least. A price to check
// doesn't count: it is probably a typing mistake.
export function cheapestOf(selections: SelectionOut[], typed: TypedOdds): SelectionOut | null {
  const priced = selections
    .filter((sel) => oddsEntry(sel, typed).odds !== null)
    .map((sel) => ({ sel, price: priceOf(sel, typed) }))
    .filter(({ price }) => !price.checkOdds)
    .sort((a, b) => b.price.value - a.price.value);
  return priced[0]?.sel ?? null;
}

export function isOutOfBand(odds: number, band: RiskBandOut): boolean {
  return odds < band.min_odds || (band.max_odds !== null && odds >= band.max_odds);
}

// "2,10" and "2.10" are the same number.
function parseDecimal(text: string): number | null {
  const clean = text.trim().replace(",", ".");
  return /^\d+(\.\d*)?$/.test(clean) ? Number(clean) : null;
}

// Same limits as the API.
export function parseOdds(text: string): number | null {
  const odds = parseDecimal(text);
  return odds !== null && odds > 1 && odds <= 1000 ? odds : null;
}

export function parseStake(text: string): number | null {
  const stake = parseDecimal(text);
  return stake !== null && stake >= 0.01 && stake <= 100_000 ? Math.round(stake * 100) / 100 : null;
}
