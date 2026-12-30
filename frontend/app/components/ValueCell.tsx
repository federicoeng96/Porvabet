import { percent, sourceName } from "../lib/format";
import { priceOf, type TypedOdds } from "../lib/odds";
import type { SelectionOut } from "../lib/types";

export default function ValueCell({ selection, typed }: { selection: SelectionOut; typed: TypedOdds }) {
  const price = priceOf(selection, typed);
  if (!price.verified) {
    return (
      <span className="muted">
        {price.value !== null && <>value indicativo {percent(price.value)} · </>}non verificato
      </span>
    );
  }
  if (price.value === null) return <span className="muted">serve una quota vera</span>;
  return (
    <>
      <span className={price.odds >= selection.min_odds && !price.checkOdds ? "value-positive" : "value-negative"}>
        {percent(price.value)}
      </span>
      {price.checkOdds ? (
        <span className="odds-source odds-error">controlla la quota</span>
      ) : (
        price.source !== "ePlay24" && <span className="odds-source">con la {sourceName(price.source)}</span>
      )}
    </>
  );
}
