import { outcomeName, withComma } from "../lib/format";
import { bestOf, priceOf, type TypedOdds } from "../lib/odds";
import type { Slip, SlipItem } from "../lib/slip";
import type { SelectionOut } from "../lib/types";
import { SelectionEdge } from "./EdgeText";

function selectionName(selection: SelectionOut): string {
  return `${withComma(selection.market_label)} · ${outcomeName(selection.outcome_label)}`;
}

// The selection with the lowest advantage and, when another proposal of the same match is
// better, a button to swap them.
export default function WeakestLeg({
  slip,
  typed,
  proposalsOf,
}: {
  slip: Slip;
  typed: TypedOdds;
  proposalsOf: (item: SlipItem) => SelectionOut[];
}) {
  const valueOf = (selection: SelectionOut) => priceOf(selection, typed).value;
  const [weakest] = [...slip.items].sort((a, b) => valueOf(a.selection) - valueOf(b.selection));
  if (!weakest) return null;
  const { match, selection } = weakest;
  const others = proposalsOf(weakest).filter((other) => other.market_outcome_id !== selection.market_outcome_id);
  const best = bestOf(others, typed);
  const better = best && valueOf(best) > valueOf(selection) ? best : null;
  if (slip.items.length === 1 && !better) return null;
  return (
    <div className="slip-weakest">
      La più debole:{" "}
      <strong>
        {match.home_team} – {match.away_team}
      </strong>
      , {selectionName(selection)}
      {!priceOf(selection, typed).typed && " (con la quota tipica)"}.
      {better && (
        <>
          <div>
            Nella stessa partita è migliore: <strong>{selectionName(better)}</strong>
            <SelectionEdge selection={better} typed={typed} />
          </div>
          <button type="button" className="pick-btn" onClick={() => slip.pick(match.id, better.market_outcome_id)}>
            Scambia
          </button>
        </>
      )}
    </div>
  );
}
