import { reachesMinimum, type TypedOdds } from "../lib/odds";
import type { SelectionOut } from "../lib/types";

// Green once the ePlay24 price reaches the minimum, grey when it does not.
export default function MinOdds({ selection, typed }: { selection: SelectionOut; typed: TypedOdds }) {
  const reached = reachesMinimum(selection, typed);
  const state = reached === null ? "" : reached ? " min-odds-reached" : " min-odds-missed";
  return (
    <span className={`min-odds${state}`}>
      Gioca solo se paga almeno {selection.min_odds.toFixed(2)}
      {reached !== null && (reached ? " ✓ raggiunto" : " · non raggiunto")}
    </span>
  );
}
