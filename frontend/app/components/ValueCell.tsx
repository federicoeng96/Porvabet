import { percent } from "../lib/format";
import { priceOf, type TypedOdds } from "../lib/odds";
import type { SelectionOut } from "../lib/types";

export default function ValueCell({ selection, typed }: { selection: SelectionOut; typed: TypedOdds }) {
  const price = priceOf(selection, typed);
  if (selection.market_probability === null) return <span className="muted">non verificato</span>;
  if (price.value === null) return <span className="muted">n/d</span>;
  return (
    <>
      <span className={price.value >= 0 && !price.checkOdds ? "value-positive" : "value-negative"}>{percent(price.value)}</span>
      {price.checkOdds ? (
        <span className="odds-source odds-error">controlla la quota</span>
      ) : (
        !price.isEplay24 && <span className="odds-source">con la quota {selection.bookmaker_name}</span>
      )}
    </>
  );
}
