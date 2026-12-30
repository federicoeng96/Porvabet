import { type FamilyFilter, outcomeOf } from "./choices";
import { bestOf, isOutOfBand, priceOf, type TypedOdds } from "./odds";
import { type ChangeTable, DEFAULT_SLIP_SIZE, type SlipPick, type TableState } from "./stored";
import type { MatchDetailOut, SelectionOut } from "./types";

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
    const { odds, checkOdds } = priceOf({ ...selection, eplay24_odds: null }, {});
    return [selection.market_probability !== null ? 0 : 1, checkOdds ? 1 : 0, -selection.probability * odds];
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
export function slipTotals(items: SlipItem[], typed: TypedOdds): SlipTotals {
  let odds = 1;
  let probability = 1;
  for (const { selection } of items) {
    odds *= priceOf(selection, typed).odds;
    probability *= selection.probability;
  }
  return { odds, probability, value: probability * odds - 1 };
}

export interface BestChoice {
  items: SlipItem[];
  greenOutOfBand: number; // selections with an advantage left out because of the risk level
}

// The slip with the highest advantage: at most `size` matches, one selection each, only with
// an ePlay24 price inside the risk level. First the green ones, then the yellow ones, never
// the others. Lines that proved unreliable stay out, as in every automatic choice.
export function bestItems(
  matches: MatchDetailOut[],
  family: FamilyFilter,
  riskOf: (matchId: number) => number,
  typed: TypedOdds,
  size: number
): BestChoice {
  let greenOutOfBand = 0;
  const candidates = matches.flatMap((match) => {
    const band = match.bands[riskOf(match.id) - 1];
    const priced = match.markets
      .filter((market) => market.reliable && (family === "ALL" || market.family === family))
      .flatMap((market) => market.outcomes)
      .map((sel) => ({ sel, price: priceOf(sel, typed) }))
      .filter(({ price }) => price.typed && !price.checkOdds);
    const inBand = priced.filter(({ price }) => !isOutOfBand(price.odds, band));
    greenOutOfBand += priced.filter((p) => p.price.grade === "GREEN" && !inBand.includes(p)).length;
    const selection = bestOf(inBand.map(({ sel }) => sel), typed);
    if (selection === null) return [];
    const { grade, value } = priceOf(selection, typed);
    return grade === "GREY" ? [] : [{ match, selection, value }];
  });
  return { items: candidates.sort((a, b) => b.value - a.value).slice(0, size), greenOutOfBand };
}

// The selection that lowers the advantage of the slip the most, and what the slip would be
// worth without it. Null when no ePlay24 price is under the fair one, or it is the only one.
export function loweringItem(items: SlipItem[], typed: TypedOdds): { item: SlipItem; without: number } | null {
  if (items.length < 2) return null;
  const [lowest] = items
    .map((item) => ({ item, price: priceOf(item.selection, typed) }))
    .filter(({ price }) => price.typed && price.grade !== "GREEN" && price.value < 0)
    .sort((a, b) => a.price.value - b.price.value);
  if (!lowest) return null;
  const rest = items.filter((item) => item !== lowest.item);
  return { item: lowest.item, without: slipTotals(rest, typed).value };
}

// One selection without a market average is enough for the slip to be not verified.
// Null = not known, only for some slips saved in the past.
export function allVerified(legs: { verified: boolean | null }[]): boolean | null {
  if (legs.some((leg) => leg.verified === false)) return false;
  return legs.some((leg) => leg.verified === null) ? null : true;
}
