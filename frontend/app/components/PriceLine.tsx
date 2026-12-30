import { decimal, percent, sourceName } from "../lib/format";
import { type Price, type TypedOdds, viewOf } from "../lib/odds";
import type { SelectionOut } from "../lib/types";

// "Probabilità 80,7% · Quota giusta 1,24 · Quota tipica 1,21 (stimata)". A price typed in
// takes the place of the typical one: "Sisal 1,21". When other sites judge it, a second line
// has their numbers, the ones the advantage is computed with.
export default function PriceLine({
  selection,
  price,
  typed,
}: {
  selection: SelectionOut;
  price: Price;
  typed: TypedOdds;
}) {
  const { odds, source, site, others, probability } = price;
  const market = viewOf(selection, typed);
  return (
    <>
      <span className="price-line">
        <span>Probabilità {percent(selection.probability)}</span> ·{" "}
        <span>Quota giusta {decimal(selection.fair_odds)}</span> ·{" "}
        <span>{site ? `${source} ${decimal(odds)}` : `Quota tipica ${decimal(odds)} (${sourceName(source)})`}</span>
      </span>
      {site && others > 0 && (
        <span className="price-line">
          Per altri {others} bookmaker: <span>probabilità {percent(probability)}</span> ·{" "}
          <span>quota giusta {decimal(1 / probability)}</span>
        </span>
      )}
      {market.model_is_far && market.probability !== null && (
        <span className="price-line model-far">
          Il modello è lontano dal mercato: {percent(selection.model_probability ?? selection.probability)} contro{" "}
          {percent(market.probability)}
        </span>
      )}
    </>
  );
}
