import { useCallback, useEffect, useState } from "react";
import { getBookmakers, getComparison } from "./api";
import type { BookmakerOut, ComparisonOut, PriceFamily, RiskBandOut, SelectionOut } from "./types";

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
  comparison: ComparisonOut | null; // what the sites usually pay; null until it arrives
}

export type ChangeOdds = (sel: SelectionOut, siteId: number, change: Partial<OddsEntry>) => void;

const keyOf = (sel: SelectionOut, siteId: number) => `${sel.market_outcome_id}:${siteId}`;

export function useTypedOdds(): [TypedOdds, ChangeOdds] {
  const [typed, setTyped] = useState<TypedOdds>({ sites: [], entries: {}, comparison: null });

  useEffect(() => {
    const ignore = () => undefined; // an unreachable backend is already reported by the page itself
    getBookmakers().then(
      (all) => setTyped((prev) => ({ ...prev, sites: all.filter((site) => site.active) })),
      ignore
    );
    getComparison().then((comparison) => setTyped((prev) => ({ ...prev, comparison })), ignore);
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
  source: string; // the name of the site, "Market Average" or "stimata"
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

// What a site usually pays for a kind of bet, on this selection. Null = too few prices.
// Same count as `typical_odds` in bookmaker_comparison.py.
export function usualOdds(sel: SelectionOut, siteId: number, family: PriceFamily, typed: TypedOdds): number | null {
  const prices = typed.comparison?.families.find((f) => f.family === family)?.sites;
  const power = prices?.find((s) => s.bookmaker_id === siteId)?.power ?? null;
  return power === null ? null : Math.max(1.01, Math.round(sel.fair_odds ** power * 100) / 100);
}

// The typical price of all the bookmakers, or of one of them when enough of its prices are
// known.
export function typicalPrice(sel: SelectionOut, typed: TypedOdds, site?: BookmakerOut): Price {
  const usual = site ? usualOdds(sel, site.id, sel.price_family, typed) : null;
  return usual === null ? priceAt(sel, sel.typical_odds, sel.typical_source, null) : priceAt(sel, usual, "stimata", null);
}

export interface StartingSite {
  usual: { site: BookmakerOut; odds: number }[]; // the one to start from first
  fromAll: boolean; // the prices of this kind of bet are too few: all of them were used
}

// Where to look first for a price: the site that usually pays most for this kind of bet, among
// the ones still without an answer. Null when a price is already there or little is known.
export function startingSite(sel: SelectionOut, typed: TypedOdds): StartingSite | null {
  if (typedPrices(sel, typed).length > 0) return null;
  const open = typed.sites.filter((site) => oddsEntry(sel, site.id, typed).quote === null);
  for (const family of [sel.price_family, "ALL"] as const) {
    const usual = open
      .flatMap((site) => {
        const odds = usualOdds(sel, site.id, family, typed);
        return odds === null ? [] : [{ site, odds }];
      })
      .sort((a, b) => b.odds - a.odds);
    const compared = typed.comparison?.families.find((f) => f.family === family)?.best.length;
    if (compared && usual.length > 0) return { usual, fromAll: family === "ALL" };
  }
  return null;
}

// The highest price typed in, or the typical one when there is none. A price to check counts
// only if there is no other, as in `best_price` of bet_register.py.
export function priceOf(sel: SelectionOut, typed: TypedOdds): Price {
  const [best] = typedPrices(sel, typed).sort(
    (a, b) => Number(a.checkOdds) - Number(b.checkOdds) || b.odds - a.odds
  );
  return best ?? typicalPrice(sel, typed);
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
