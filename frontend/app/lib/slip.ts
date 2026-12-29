import { useState } from "react";
import { priceOf, type TypedOdds } from "./odds";
import type { MatchDetailOut, SelectionOut } from "./types";

export const DEFAULT_SLIP_SIZE = 3;

export interface SlipItem {
  match: MatchDetailOut;
  riskLevel: number;
  selection: SelectionOut;
}

export interface Slip {
  items: SlipItem[];
  others: SlipItem[]; // the matches that can still be added
  hidden: number; // picked matches with nothing in the band of their risk level
  picked: boolean; // true once the user has changed the automatic choice
  resize: (size: number) => void;
  add: (matchId: number) => void;
  remove: (matchId: number) => void;
  keep: () => void; // the matches shown now stay, whatever changes in the table
  reset: () => void;
}

// Best first: checked against the market, no suspicious price, lowest estimated loss.
// Prices typed in after loading are left out, so typing never swaps matches.
function byEstimatedLoss(a: SlipItem, b: SlipItem): number {
  const rank = ({ selection }: SlipItem) => {
    const { odds, checkOdds } = priceOf(selection, {});
    return [selection.market_probability !== null ? 0 : 1, checkOdds ? 1 : 0, -selection.probability * odds];
  };
  const [x, y] = [rank(a), rank(b)];
  return x[0] - y[0] || x[1] - y[1] || x[2] - y[2];
}

// `available`: one selection per match, in the order of the table.
export function useSlip(available: SlipItem[]): Slip {
  const [size, setSize] = useState(DEFAULT_SLIP_SIZE);
  const [ids, setIds] = useState<number[] | null>(null); // null = automatic choice
  const [removed, setRemoved] = useState<number[]>([]);

  const ranked = [...available].sort(byEstimatedLoss);
  const items =
    ids === null
      ? ranked.slice(0, size)
      : ids.flatMap((id) => available.find((item) => item.match.id === id) ?? []);
  const shown = items.map((item) => item.match.id);
  const isShown = (item: SlipItem) => shown.includes(item.match.id);

  return {
    items,
    others: available.filter((item) => !isShown(item)),
    hidden: (ids?.length ?? items.length) - items.length,
    picked: ids !== null,
    resize(next) {
      setSize(next);
      if (ids === null) return;
      // Matches the user took out come back only when there is nothing else.
      const wasRemoved = (item: SlipItem) => Number(removed.includes(item.match.id));
      const rest = ranked.filter((item) => !isShown(item)).sort((a, b) => wasRemoved(a) - wasRemoved(b));
      setIds([...shown, ...rest.map((item) => item.match.id)].slice(0, next));
    },
    add(matchId) {
      setIds([...shown, matchId]);
      setRemoved(removed.filter((id) => id !== matchId));
    },
    remove(matchId) {
      setIds(shown.filter((id) => id !== matchId));
      setRemoved([...removed, matchId]);
    },
    keep() {
      if (ids === null) setIds(shown);
    },
    reset() {
      setIds(null);
      setRemoved([]);
      setSize(DEFAULT_SLIP_SIZE);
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
