import { priceOf, type TypedOdds } from "./odds";
import { type ChangeTable, DEFAULT_SLIP_SIZE, type TableState } from "./stored";
import type { MatchDetailOut, SelectionOut } from "./types";

export interface SlipItem {
  match: MatchDetailOut;
  riskLevel: number;
  selection: SelectionOut;
}

export interface Slip {
  items: SlipItem[];
  others: SlipItem[]; // the matches that can still be added
  hidden: number; // picked matches with nothing in the band of their risk level
  gone: number; // picked matches that are no longer in the table
  picked: boolean; // true once the user has changed the automatic choice
  resize: (size: number) => void;
  add: (matchId: number) => void;
  remove: (matchId: number) => void;
  keep: () => void; // the matches shown now stay, whatever changes in the table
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

// `available`: one selection per match of the table, in the same order.
export function slipOf(matches: MatchDetailOut[], available: SlipItem[], state: TableState, change: ChangeTable): Slip {
  const inTable = state.slipIds?.filter((id) => matches.some((match) => match.id === id)) ?? [];
  // When every picked match has been played the choice starts again from the automatic one.
  const ids = state.slipIds?.length && inTable.length === 0 ? null : state.slipIds && inTable;

  const ranked = [...available].sort(byEstimatedLoss);
  const items =
    ids === null
      ? ranked.slice(0, state.slipSize)
      : ids.flatMap((id) => available.find((item) => item.match.id === id) ?? []);
  const shown = items.map((item) => item.match.id);
  const isShown = (item: SlipItem) => shown.includes(item.match.id);

  return {
    items,
    others: available.filter((item) => !isShown(item)),
    hidden: (ids?.length ?? items.length) - items.length,
    gone: ids === null ? 0 : (state.slipIds?.length ?? 0) - ids.length,
    picked: ids !== null,
    resize(next) {
      if (ids === null) {
        change({ slipSize: next, slipIds: null });
        return;
      }
      // Matches the user took out come back only when there is nothing else.
      const wasRemoved = (item: SlipItem) => Number(state.slipRemoved.includes(item.match.id));
      const rest = ranked.filter((item) => !isShown(item)).sort((a, b) => wasRemoved(a) - wasRemoved(b));
      change({ slipSize: next, slipIds: [...shown, ...rest.map((item) => item.match.id)].slice(0, next) });
    },
    add(matchId) {
      change({ slipIds: [...shown, matchId], slipRemoved: state.slipRemoved.filter((id) => id !== matchId) });
    },
    remove(matchId) {
      change({ slipIds: shown.filter((id) => id !== matchId), slipRemoved: [...state.slipRemoved, matchId] });
    },
    keep() {
      if (ids === null) change({ slipIds: shown });
    },
    reset() {
      change({ slipIds: null, slipRemoved: [], slipSize: DEFAULT_SLIP_SIZE });
    },
  };
}

export interface SlipTotals {
  odds: number;
  probability: number;
  // Share of the stake the bookmaker keeps, against the market's own probabilities:
  // our 15% is not a proven advantage, so it must not make a loss disappear.
  // Negative = prices better than the market's; null = nothing to compare with.
  loss: number | null;
}

// One selection per match, so the outcomes are independent and everything multiplies.
export function slipTotals(items: SlipItem[], typed: TypedOdds): SlipTotals {
  let odds = 1;
  let probability = 1;
  let returned = 1;
  let comparable = true;
  for (const { selection } of items) {
    const price = priceOf(selection, typed);
    odds *= price.odds;
    probability *= selection.probability;
    returned *= (selection.market_probability ?? selection.probability) * price.odds;
    // A real price against a probability that comes from the model alone says nothing.
    if (selection.market_probability === null && price.source !== "stimata") comparable = false;
  }
  return { odds, probability, loss: comparable ? 1 - returned : null };
}
