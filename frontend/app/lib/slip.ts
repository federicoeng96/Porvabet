import { type FamilyFilter, outcomeOf } from "./choices";
import {
  CHECK_ODDS_ABOVE,
  isOutOfBand,
  oddsEntry,
  type Price,
  sitePrice,
  type TypedOdds,
  typedPrices,
  typicalPrice,
  viewOf,
} from "./odds";
import { type ChangeTable, DEFAULT_SLIP_SIZE, type SlipPick, type TableState } from "./stored";
import type { BookmakerOut, MatchDetailOut, SelectionOut } from "./types";

export interface SlipItem {
  match: MatchDetailOut;
  selection: SelectionOut;
}

export interface Slip {
  items: SlipItem[];
  others: SlipItem[]; // the matches that can still be added
  gone: number; // picks that are no longer in the table
  picked: boolean; // true once the user has changed the automatic choice
  resize: (size: number) => void;
  pick: (matchId: number, outcomeId: number) => void; // takes the place of the match's other pick
  remove: (matchId: number) => void;
  replace: (items: SlipItem[]) => void;
  keep: () => void; // what is shown now stays, whatever changes in the table
  reset: () => void;
}

// Best first: checked against the market, no suspicious price, lowest estimated loss.
// Only the prices of the last analysis count: one typed in later never swaps matches,
// not even after a reload.
function byEstimatedLoss(a: SlipItem, b: SlipItem): number {
  const rank = ({ selection }: SlipItem) => {
    const returned = selection.probability * selection.bookmaker_odds;
    return [selection.market_probability !== null ? 0 : 1, returned > 1 + CHECK_ODDS_ABOVE ? 1 : 0, -returned];
  };
  const [x, y] = [rank(a), rank(b)];
  return x[0] - y[0] || x[1] - y[1] || x[2] - y[2];
}

const pickOf = ({ match, selection }: SlipItem): SlipPick => ({
  matchId: match.id,
  outcomeId: selection.market_outcome_id,
});

// `mains`: the main selection of each match of the table, in the same order. The automatic
// choice comes from there, so it follows risk level and filter. What the user has picked
// stays exactly as it is.
export function slipOf(matches: MatchDetailOut[], mains: SlipItem[], state: TableState, change: ChangeTable): Slip {
  const picks = state.slipPicks ?? [];
  const found = picks.flatMap(({ matchId, outcomeId }): SlipItem[] => {
    const match = matches.find((m) => m.id === matchId);
    const selection = match && outcomeOf(match, outcomeId);
    return selection ? [{ match, selection }] : [];
  });
  // When every picked match has been played the choice starts again from the automatic one.
  const picked = state.slipPicks !== null && (found.length > 0 || picks.length === 0);

  const ranked = [...mains].sort(byEstimatedLoss);
  const items = picked ? found : ranked.slice(0, state.slipSize);
  const shown = items.map(pickOf);
  const isShown = (item: SlipItem) => shown.some((pick) => pick.matchId === item.match.id);

  return {
    items,
    others: mains.filter((item) => !isShown(item)),
    gone: picked ? picks.length - found.length : 0,
    picked,
    resize(next) {
      if (!picked) {
        change({ slipSize: next, slipPicks: null });
        return;
      }
      // Matches the user took out come back only when there is nothing else.
      const wasRemoved = (item: SlipItem) => Number(state.slipRemoved.includes(item.match.id));
      const rest = ranked.filter((item) => !isShown(item)).sort((a, b) => wasRemoved(a) - wasRemoved(b));
      change({ slipSize: next, slipPicks: [...shown, ...rest.map(pickOf)].slice(0, next) });
    },
    pick(matchId, outcomeId) {
      const added = { matchId, outcomeId };
      const isIn = shown.some((pick) => pick.matchId === matchId);
      const next = isIn ? shown.map((pick) => (pick.matchId === matchId ? added : pick)) : [...shown, added];
      change({
        slipPicks: next,
        slipSize: next.length,
        slipRemoved: state.slipRemoved.filter((id) => id !== matchId),
      });
    },
    remove(matchId) {
      const next = shown.filter((pick) => pick.matchId !== matchId);
      change({ slipPicks: next, slipSize: next.length, slipRemoved: [...state.slipRemoved, matchId] });
    },
    replace(next) {
      change({ slipPicks: next.map(pickOf), slipRemoved: [] });
    },
    keep() {
      if (!picked) change({ slipPicks: shown });
    },
    reset() {
      change({ slipPicks: null, slipRemoved: [], slipSize: DEFAULT_SLIP_SIZE });
    },
  };
}

export interface SlipTotals {
  odds: number;
  probability: number;
  value: number; // the advantage of the whole slip
}

// One selection per match, so the outcomes are independent and everything multiplies.
function totalsOf(prices: Price[]): SlipTotals {
  const odds = prices.reduce((product, price) => product * price.odds, 1);
  const probability = prices.reduce((product, price) => product * price.probability, 1);
  return { odds, probability, value: probability * odds - 1 };
}

// The slip on one site, with the prices typed in for that site and nothing else.
export interface SiteSlip {
  site: BookmakerOut;
  prices: (Price | null)[]; // in the order of the items
  notThere: SlipItem[]; // selections the site doesn't have
  missing: SlipItem[]; // prices still to be typed in
  totals: SlipTotals | null; // null unless every price is there: never an estimate
  toCheck: boolean; // a price looks like a typing mistake
}

// The sites that can take the whole slip first, starting from the one that pays most. One
// with a price to check comes after the others, as for the single prices.
export function slipBySite(items: SlipItem[], typed: TypedOdds): SiteSlip[] {
  return typed.sites
    .map((site) => {
      const prices = items.map(({ selection }) => sitePrice(selection, site, typed));
      const own = prices.filter((price) => price !== null);
      const isThere = ({ selection }: SlipItem) => oddsEntry(selection, site.id, typed).quote !== "NO";
      return {
        site,
        prices,
        notThere: items.filter((item) => !isThere(item)),
        missing: items.filter((item, i) => prices[i] === null && isThere(item)),
        totals: own.length === items.length ? totalsOf(own) : null,
        toCheck: own.some((price) => price.checkOdds),
      };
    })
    .sort(
      (a, b) =>
        Number(b.totals !== null) - Number(a.totals !== null) ||
        (a.totals && b.totals ? Number(a.toCheck) - Number(b.toCheck) || b.totals.odds - a.totals.odds : 0)
    );
}

// The prices the slip is counted with.
export interface Play {
  site: BookmakerOut | null; // null = only typical prices
  complete: boolean; // false = typical prices stand in for the missing ones
  prices: Price[]; // in the order of the items
  totals: SlipTotals;
}

// On the site that pays most among the ones with every price. Until there is one the count is
// provisional: the site with the most prices, and the typical ones where they are missing.
export function playOf(items: SlipItem[], typed: TypedOdds): Play {
  const sites = slipBySite(items, typed);
  const [best] = sites;
  const complete = items.length > 0 && Boolean(best?.totals);
  const [started] = sites
    .filter(({ notThere, missing }) => notThere.length === 0 && missing.length < items.length)
    .sort((a, b) => a.missing.length - b.missing.length);
  const chosen = complete ? best : started;
  const prices = items.map(({ selection }, i) => chosen?.prices[i] ?? typicalPrice(selection, typed, chosen?.site));
  return { site: chosen?.site ?? null, complete, prices, totals: totalsOf(prices) };
}

export interface BestChoice {
  items: SlipItem[];
  greenOutOfBand: number; // selections with an advantage left out because of the risk level
  greenFar: number; // or because the model is far from the market
}

// The slip with the highest advantage: at most `size` matches, one selection each, all with a
// price of the same site inside the risk level. First the green ones, then the yellow ones,
// never the others. Only prices judged on the market, and only where the model is not far
// from it. Lines that proved unreliable stay out, as in every automatic choice.
// Among the sites, the one that fills more matches, then the one with the highest advantage.
export function bestItems(
  matches: MatchDetailOut[],
  family: FamilyFilter,
  riskOf: (matchId: number) => number,
  typed: TypedOdds,
  size: number
): BestChoice {
  const candidates = matches.flatMap((match) =>
    match.markets
      .filter((market) => market.reliable && (family === "ALL" || market.family === family))
      .flatMap((market) => market.outcomes)
      .map((selection) => ({ match, selection, band: match.bands[riskOf(match.id) - 1] }))
  );

  const [best] = typed.sites
    .map((site) => {
      const good = candidates
        .flatMap(({ match, selection, band }) => {
          const price = sitePrice(selection, site, typed);
          const good = price?.verified && !price.checkOdds && price.grade !== "GREY";
          const usable = good && !viewOf(selection, typed).model_is_far && !isOutOfBand(price.odds, band);
          return usable ? [{ match, selection, value: price.value }] : [];
        })
        .sort((a, b) => b.value - a.value);
      const onePerMatch = good.filter((item, i) => good.findIndex(({ match }) => match === item.match) === i);
      const items = onePerMatch.slice(0, size);
      return { items, returned: items.reduce((product, { value }) => product * (1 + value), 1) };
    })
    .sort((a, b) => b.items.length - a.items.length || b.returned - a.returned);

  const near = candidates.filter(({ selection }) => !viewOf(selection, typed).model_is_far);
  const greenOutOfBand = near.filter(({ selection, band }) => {
    const green = typedPrices(selection, typed).filter((price) => price.grade === "GREEN" && !price.checkOdds);
    return green.length > 0 && green.every((price) => isOutOfBand(price.odds, band));
  }).length;
  const greenFar = candidates.filter(
    ({ selection }) =>
      viewOf(selection, typed).model_is_far &&
      typedPrices(selection, typed).some((price) => price.grade === "GREEN" && !price.checkOdds)
  ).length;
  return { items: best?.items ?? [], greenOutOfBand, greenFar };
}

// The selection that lowers the advantage of the slip the most, and what the slip would be
// worth without it. Null when no price is under the fair one, or it is the only selection.
export function loweringItem(items: SlipItem[], typed: TypedOdds): { item: SlipItem; without: number } | null {
  if (items.length < 2) return null;
  const { prices } = playOf(items, typed);
  const [lowest] = items
    .map((item, i) => ({ item, price: prices[i] }))
    .filter(({ price }) => price.site && price.grade !== "GREEN" && price.value < 0)
    .sort((a, b) => a.price.value - b.price.value);
  if (!lowest) return null;
  const rest = items.filter((item) => item !== lowest.item);
  return { item: lowest.item, without: playOf(rest, typed).totals.value };
}

// One selection judged by our model alone is enough for the slip to be not verified.
// Null = not known, only for some slips saved in the past.
export function allVerified(legs: { verified: boolean | null }[]): boolean | null {
  if (legs.some((leg) => leg.verified === false)) return false;
  return legs.some((leg) => leg.verified === null) ? null : true;
}
