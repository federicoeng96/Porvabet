import { useCallback, useEffect, useState } from "react";
import { getBookmakers, getComparison } from "./api";
import type { BookmakerOut, ComparisonOut, MarketViewOut, PriceFamily, RiskBandOut, SelectionOut } from "./types";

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
  views: Record<number, MarketViewOut>; // the market of the selections changed on this page
  comparison: ComparisonOut | null; // what the sites usually pay; null until it arrives
}

// `line`: a price just saved can change what the market says about its whole line.
export type ChangeOdds = (
  sel: SelectionOut,
  siteId: number,
  change: Partial<OddsEntry>,
  line?: Record<number, MarketViewOut>
) => void;

const keyOf = (sel: SelectionOut, siteId: number) => `${sel.market_outcome_id}:${siteId}`;

// `loaded`: what the page got from the backend. When it is loaded again it already has the
// market of every selection.
export function useTypedOdds(loaded: unknown): [TypedOdds, ChangeOdds] {
  const [typed, setTyped] = useState<TypedOdds>({ sites: [], entries: {}, views: {}, comparison: null });

  useEffect(() => {
    const ignore = () => undefined; // an unreachable backend is already reported by the page itself
    getBookmakers().then(
      (all) => setTyped((prev) => ({ ...prev, sites: all.filter((site) => site.active) })),
      ignore
    );
    getComparison().then((comparison) => setTyped((prev) => ({ ...prev, comparison })), ignore);
  }, []);

  useEffect(() => setTyped((prev) => ({ ...prev, views: {} })), [loaded]);

  const change = useCallback<ChangeOdds>((sel, siteId, part, line) => {
    setTyped((prev) => ({
      ...prev,
      entries: { ...prev.entries, [keyOf(sel, siteId)]: { ...oddsEntry(sel, siteId, prev), ...part } },
      views: { ...prev.views, ...line },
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

export function viewOf(sel: SelectionOut, typed: TypedOdds): MarketViewOut {
  return typed.views[sel.market_outcome_id] ?? sel.market;
}

// How good a price is: an advantage, nearly fair, no advantage, or an advantage that only
// our model sees (`edge_grade` in value.py).
export type Grade = "GREEN" | "YELLOW" | "GREY" | "MODEL";

const clean = (value: number) => Number(value.toFixed(9)); // removes only the noise of binary fractions

export const hasAdvantage = (value: number) => clean(value) > 0;

export function gradeOf(value: number, verified: boolean, yellowMaxLoss: number): Grade {
  if (hasAdvantage(value)) return verified ? "GREEN" : "MODEL";
  return clean(value) >= -yellowMaxLoss ? "YELLOW" : "GREY";
}

export interface Price {
  odds: number;
  source: string; // the name of the site, "Market Average" or "stimata"
  site: BookmakerOut | null; // null = nobody typed it in: it is the typical price
  probability: number; // the market's when there is one, or our own
  others: number; // how many other sites it comes from; 0 = the market average or our model
  value: number; // the advantage: probability x odds - 1
  grade: Grade;
  verified: boolean; // false = the probability is only our model's
  checkOdds: boolean;
}

// Judged on the other sites, then on the market average, then on our model alone: the same
// order as `OutcomeCheck.probability` in market_check.py.
function priceAt(
  sel: SelectionOut,
  odds: number,
  source: string,
  site: BookmakerOut | null,
  typed: TypedOdds
): Price {
  const check = viewOf(sel, typed).checks.find(({ bookmaker_id }) => bookmaker_id === (site?.id ?? null));
  const onMarket = check?.probability ?? sel.market_probability;
  const probability = onMarket ?? sel.probability;
  const verified = onMarket !== null;
  const value = probability * odds - 1;
  return {
    odds,
    source,
    site,
    probability,
    others: check?.others ?? 0,
    value,
    grade: gradeOf(value, verified, sel.yellow_max_loss),
    verified,
    checkOdds: value > CHECK_ODDS_ABOVE,
  };
}

// The price typed in for one site, if there is one.
export function sitePrice(sel: SelectionOut, site: BookmakerOut, typed: TypedOdds): Price | null {
  const { quote } = oddsEntry(sel, site.id, typed);
  return typeof quote === "number" ? priceAt(sel, quote, site.name, site, typed) : null;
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
  return usual === null
    ? priceAt(sel, sel.typical_odds, sel.typical_source, null, typed)
    : priceAt(sel, usual, "stimata", null, typed);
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

// Among the selections with a price, the one with the highest advantage. One that only our
// model sees comes after those judged on the market. A price to check doesn't count: it is
// probably a typing mistake.
export function bestOf(selections: SelectionOut[], typed: TypedOdds): SelectionOut | null {
  const priced = selections
    .map((sel) => ({ sel, price: priceOf(sel, typed) }))
    .filter(({ price }) => price.site && !price.checkOdds)
    .sort((a, b) => Number(b.price.verified) - Number(a.price.verified) || b.price.value - a.price.value);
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
