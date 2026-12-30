import { decimal, percent, sourceName } from "../lib/format";
import { oddsEntry, priceOf, type TypedOdds } from "../lib/odds";
import type { SelectionOut } from "../lib/types";

// "Probabilità 80,7% · Quota giusta 1,24 · Quota tipica 1,21 (stimata)". The user's own
// price takes the place of the typical one: "ePlay24 1,21".
export default function PriceLine({ selection, typed }: { selection: SelectionOut; typed: TypedOdds }) {
  const { odds, source } = priceOf(selection, typed);
  // Analyzed with an ePlay24 price that has been deleted since: the typical one comes
  // back with the next analysis.
  const deleted = source === "ePlay24" && oddsEntry(selection, typed).odds === null;
  return (
    <span className="price-line">
      <span>Probabilità {percent(selection.probability)}</span> ·{" "}
      <span>Quota giusta {decimal(selection.fair_odds)}</span> ·{" "}
      <span>
        {source === "ePlay24"
          ? `ePlay24 ${decimal(odds)}${deleted ? " (tolta)" : ""}`
          : `Quota tipica ${decimal(odds)} (${sourceName(source)})`}
      </span>
    </span>
  );
}
