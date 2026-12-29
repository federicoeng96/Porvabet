import { useCallback, useState } from "react";
import type { Priceable, RiskLevelOut, SelectionOut } from "./types";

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
export type ChangeOdds = (sel: Priceable, change: Partial<OddsEntry>) => void;

export function useTypedOdds(): [TypedOdds, ChangeOdds] {
  const [typed, setTyped] = useState<TypedOdds>({});
  const change = useCallback<ChangeOdds>((sel, part) => {
    setTyped((prev) => ({ ...prev, [sel.market_outcome_id]: { ...oddsEntry(sel, prev), ...part } }));
  }, []);
  return [typed, change];
}

export interface Price {
  odds: number;
  source: string; // as in SelectionOut.bookmaker_name
  value: number | null; // null without a real price or without a market reference
  checkOdds: boolean;
}

export function oddsEntry(sel: Priceable, typed: TypedOdds): OddsEntry {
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
  const real = source !== "stimata" && sel.market_probability !== null;
  const value = real ? sel.probability * odds - 1 : null;
  return { odds, source, value, checkOdds: value !== null && value > CHECK_ODDS_ABOVE };
}

export function isOutOfBand(odds: number, level: RiskLevelOut): boolean {
  return odds < level.min_odds || (level.max_odds !== null && odds >= level.max_odds);
}

// "2,10" and "2.10" are the same price. Same limits as the API.
export function parseOdds(text: string): number | null {
  const clean = text.trim().replace(",", ".");
  if (!/^\d+(\.\d*)?$/.test(clean)) return null;
  const odds = Number(clean);
  return odds > 1 && odds <= 1000 ? odds : null;
}
