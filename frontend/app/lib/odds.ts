import { useCallback, useEffect, useState } from "react";
import { getBookmakers } from "./api";
import type { BookmakerOut, RiskBandOut, SelectionOut } from "./types";

// Above this the price is usually a typo or out of date (same limit as
// MAX_PLAUSIBLE_VALUE in value.py).
export const CHECK_ODDS_ABOVE = 0.15;

// What the user writes for one selection on one site: a price, "NO" when the site doesn't
// have the selection, null when the field is empty.
export type Quote = number | "NO" | null;

export interface OddsEntry {
  quote: Quote; // in the field now
  saved: Quote; // what the server has
  savedAt: string | null;
}

export interface TypedOdds {
  sites: BookmakerOut[]; // the active ones, in the order of the settings
  entries: Record<string, OddsEntry>; // changed on this page, by selection and site
}

export type ChangeOdds = (sel: SelectionOut, siteId: number, change: Partial<OddsEntry>) => void;

const keyOf = (sel: SelectionOut, siteId: number) => `${sel.market_outcome_id}:${siteId}`;

export function useTypedOdds(): [TypedOdds, ChangeOdds] {
  const [typed, setTyped] = useState<TypedOdds>({ sites: [], entries: {} });

  useEffect(() => {
    getBookmakers().then(
      (all) => setTyped((prev) => ({ ...prev, sites: all.filter((site) => site.active) })),
      () => undefined // an unreachable backend is already reported by the page itself
    );
  }, []);

  const change = useCallback<ChangeOdds>((sel, siteId, part) => {
    setTyped((prev) => ({
      ...prev,
      entries: { ...prev.entries, [keyOf(sel, siteId)]: { ...oddsEntry(sel, siteId, prev), ...part } },
    }));
  }, []);
  return [typed, change];
}

export function oddsEntry(sel: SelectionOut, siteId: number, typed: TypedOdds): OddsEntry {
  const changed = typed.entries[keyOf(sel, siteId)];
  if (changed) return changed;
  const price = sel.prices.find((p) => p.bookmaker_id === siteId);
  const saved = price ? (price.odds ?? "NO") : null;
  return { quote: saved, saved, savedAt: price?.entered_at ?? null };
}

// How good a price is: an advantage, nearly fair, or no advantage (`edge_grade` in value.py).
export type Grade = "GREEN" | "YELLOW" | "GREY";

const clean = (value: number) => Number(value.toFixed(9)); // removes only the noise of binary fractions

export const hasAdvantage = (value: number) => clean(value) > 0;

export function gradeOf(value: number, yellowMaxLoss: number): Grade {
  if (hasAdvantage(value)) return "GREEN";
  return clean(value) >= -yellowMaxLoss ? "YELLOW" : "GREY";
}

export interface Price {
  odds: number;
  source: string; // the name of the site, or as in SelectionOut.typical_source
  site: BookmakerOut | null; // null = nobody typed it in: it is the typical price
  value: number; // the advantage: probability x odds - 1
  grade: Grade;
  verified: boolean; // false = no market average to check the probability against
  checkOdds: boolean;
}

function priceAt(sel: SelectionOut, odds: number, source: string, site: BookmakerOut | null): Price {
  const value = sel.probability * odds - 1;
  return {
    odds,
    source,
    site,
    value,
    grade: gradeOf(value, sel.yellow_max_loss),
    verified: sel.market_probability !== null,
    checkOdds: value > CHECK_ODDS_ABOVE,
  };
}

// The price typed in for one site, if there is one.
export function sitePrice(sel: SelectionOut, site: BookmakerOut, typed: TypedOdds): Price | null {
  const { quote } = oddsEntry(sel, site.id, typed);
  return typeof quote === "number" ? priceAt(sel, quote, site.name, site) : null;
}

export function typedPrices(sel: SelectionOut, typed: TypedOdds): Price[] {
  return typed.sites.flatMap((site) => sitePrice(sel, site, typed) ?? []);
}

export const typicalPrice = (sel: SelectionOut): Price => priceAt(sel, sel.typical_odds, sel.typical_source, null);

// The highest price typed in, or the typical one when there is none. A price to check counts
// only if there is no other, as in `best_price` of bet_register.py.
export function priceOf(sel: SelectionOut, typed: TypedOdds): Price {
  const [best] = typedPrices(sel, typed).sort(
    (a, b) => Number(a.checkOdds) - Number(b.checkOdds) || b.odds - a.odds
  );
  return best ?? typicalPrice(sel);
}

// Among the selections with a price, the one with the highest advantage. A price to check
// doesn't count: it is probably a typing mistake.
export function bestOf(selections: SelectionOut[], typed: TypedOdds): SelectionOut | null {
  const priced = selections
    .map((sel) => ({ sel, price: priceOf(sel, typed) }))
    .filter(({ price }) => price.site && !price.checkOdds)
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

// undefined = not a price, nor "no". Same limits as the API.
export function parseQuote(text: string): Quote | undefined {
  const clean = text.trim();
  if (clean === "") return null;
  if (/^no$/i.test(clean)) return "NO";
  const odds = parseDecimal(clean);
  return odds !== null && odds > 1 && odds <= 1000 ? odds : undefined;
}

export function parseStake(text: string): number | null {
  const stake = parseDecimal(text);
  return stake !== null && stake >= 0.01 && stake <= 100_000 ? Math.round(stake * 100) / 100 : null;
}
