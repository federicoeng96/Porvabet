import { outcomeName, reasonText, withComma } from "../lib/format";
import { type ChangeOdds, priceOf, type TypedOdds } from "../lib/odds";
import type { RiskBandOut, SelectionOut } from "../lib/types";
import AlertPopover from "./AlertPopover";
import { PriceEdge } from "./EdgeText";
import OddsFields from "./OddsFields";
import PriceLine from "./PriceLine";
import WhereToStart from "./WhereToStart";

// One of the selections proposed for a match, with its own prices.
export default function Proposal({
  selection,
  isMain,
  isBest,
  count,
  isPicked,
  onPick,
  typed,
  onChange,
  band,
}: {
  selection: SelectionOut;
  isMain: boolean;
  isBest: boolean; // among the ones with a price
  count: number; // proposals of the match
  isPicked: boolean; // it is the one in the slip
  onPick: () => void;
  typed: TypedOdds;
  onChange: ChangeOdds;
  band: RiskBandOut;
}) {
  const price = priceOf(selection, typed);
  return (
    <div className={isBest ? "proposal proposal-best" : "proposal"}>
      <div className="proposal-text">
        {withComma(selection.market_label)} · <strong>{outcomeName(selection.outcome_label)}</strong>{" "}
        <AlertPopover selection={selection} />
        <PriceLine selection={selection} price={price} typed={typed} />
        {isMain && <span className="reason">Perché: {reasonText(selection.reason, price.grade === "GREEN")}</span>}
        <WhereToStart selection={selection} typed={typed} />
      </div>
      <OddsFields selection={selection} typed={typed} onChange={onChange} band={band} />
      <div className="proposal-edge">
        {isBest && count > 1 && <span className="badge">La migliore delle {count}</span>}
        <PriceEdge price={price} />
      </div>
      <button type="button" className="pick-btn" aria-pressed={isPicked} onClick={onPick}>
        {isPicked ? "✓ In schedina" : "In schedina"}
      </button>
    </div>
  );
}
