import { decimal, percent, sourceName } from "../lib/format";
import { priceOf, type TypedOdds } from "../lib/odds";
import type { SelectionOut } from "../lib/types";

// "Probabilità 80,7% · Quota giusta 1,24 · Quota tipica 1,21 (stimata)". The best price
// typed in takes the place of the typical one: "Sisal 1,21".
export default function PriceLine({ selection, typed }: { selection: SelectionOut; typed: TypedOdds }) {
  const { odds, source, site } = priceOf(selection, typed);
  return (
    <span className="price-line">
      <span>Probabilità {percent(selection.probability)}</span> ·{" "}
      <span>Quota giusta {decimal(selection.fair_odds)}</span> ·{" "}
      <span>{site ? `${source} ${decimal(odds)}` : `Quota tipica ${decimal(odds)} (${sourceName(source)})`}</span>
    </span>
  );
}
