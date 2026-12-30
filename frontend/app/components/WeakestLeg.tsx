import { selectionName } from "../lib/format";
import { priceOf, sitePrice, type TypedOdds } from "../lib/odds";
import type { Play, Slip, SlipItem } from "../lib/slip";
import type { SelectionOut } from "../lib/types";
import { PriceEdge } from "./EdgeText";

// The selection with the lowest advantage and, when another proposal of the same match is
// better on the same site, a button to swap them.
export default function WeakestLeg({
  slip,
  play,
  typed,
  proposalsOf,
}: {
  slip: Slip;
  play: Play;
  typed: TypedOdds;
  proposalsOf: (item: SlipItem) => SelectionOut[];
}) {
  const [weakest] = slip.items
    .map((item, i) => ({ item, price: play.prices[i] }))
    .sort((a, b) => a.price.value - b.price.value);
  if (!weakest) return null;
  const { match, selection } = weakest.item;
  const [better] = proposalsOf(weakest.item)
    .flatMap((other) => {
      const price = play.site ? sitePrice(other, play.site, typed) : priceOf(other, typed);
      const isBetter = price?.site && price.verified && !price.checkOdds && price.value > weakest.price.value;
      return isBetter && other.market_outcome_id !== selection.market_outcome_id ? [{ other, price }] : [];
    })
    .sort((a, b) => b.price.value - a.price.value);
  if (slip.items.length === 1 && !better) return null;
  return (
    <div className="slip-weakest">
      La più debole:{" "}
      <strong>
        {match.home_team} – {match.away_team}
      </strong>
      , {selectionName(selection)}
      {!weakest.price.site && " (con la quota tipica)"}.
      {better && (
        <>
          <div>
            Nella stessa partita è migliore: <strong>{selectionName(better.other)}</strong> ({better.price.source}){" "}
            <PriceEdge price={better.price} />
          </div>
          <button type="button" className="pick-btn" onClick={() => slip.pick(match.id, better.other.market_outcome_id)}>
            Scambia
          </button>
        </>
      )}
    </div>
  );
}
