import { outcomeName, REASONS, withComma } from "../lib/format";
import type { ChangeOdds, TypedOdds } from "../lib/odds";
import type { RiskBandOut, SelectionOut } from "../lib/types";
import AlertPopover from "./AlertPopover";
import { SelectionEdge } from "./EdgeText";
import OddsField from "./OddsField";
import PriceLine from "./PriceLine";

// One of the selections proposed for a match, with its own ePlay24 price.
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
  isBest: boolean; // among the ones with an ePlay24 price
  count: number; // proposals of the match
  isPicked: boolean; // it is the one in the slip
  onPick: () => void;
  typed: TypedOdds;
  onChange: ChangeOdds;
  band: RiskBandOut;
}) {
  return (
    <div className={isBest ? "proposal proposal-best" : "proposal"}>
      <div className="proposal-text">
        {withComma(selection.market_label)} · <strong>{outcomeName(selection.outcome_label)}</strong>{" "}
        <AlertPopover selection={selection} />
        <PriceLine selection={selection} typed={typed} />
        {isMain && <span className="reason">Perché: {REASONS[selection.reason]}</span>}
      </div>
      <OddsField selection={selection} typed={typed} onChange={onChange} band={band} />
      <div className="proposal-edge">
        {isBest && count > 1 && <span className="badge">La migliore delle {count}</span>}
        <SelectionEdge selection={selection} typed={typed} />
      </div>
      <button type="button" className="pick-btn" aria-pressed={isPicked} onClick={onPick}>
        {isPicked ? "✓ In schedina" : "In schedina"}
      </button>
    </div>
  );
}
