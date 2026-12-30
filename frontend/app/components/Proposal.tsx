import { outcomeName, REASONS, withComma } from "../lib/format";
import type { ChangeOdds, TypedOdds } from "../lib/odds";
import type { RiskBandOut, SelectionOut } from "../lib/types";
import AlertPopover from "./AlertPopover";
import { SelectionCost } from "./CostText";
import OddsField from "./OddsField";
import PriceLine from "./PriceLine";

// One of the selections proposed for a match, with its own ePlay24 price.
export default function Proposal({
  selection,
  isMain,
  isCheapest,
  isPicked,
  onPick,
  typed,
  onChange,
  band,
}: {
  selection: SelectionOut;
  isMain: boolean;
  isCheapest: boolean;
  isPicked: boolean; // it is the one in the slip
  onPick: () => void;
  typed: TypedOdds;
  onChange: ChangeOdds;
  band: RiskBandOut;
}) {
  return (
    <div className={isCheapest ? "proposal proposal-cheapest" : "proposal"}>
      <div className="proposal-text">
        {withComma(selection.market_label)} · <strong>{outcomeName(selection.outcome_label)}</strong>{" "}
        <AlertPopover selection={selection} />
        <PriceLine selection={selection} typed={typed} />
        {isMain && <span className="reason">Perché: {REASONS[selection.reason]}</span>}
      </div>
      <OddsField selection={selection} typed={typed} onChange={onChange} band={band} />
      <div className="proposal-cost">
        {isCheapest && <span className="badge">La meno cara</span>}
        <SelectionCost selection={selection} typed={typed} />
      </div>
      <button type="button" className="pick-btn" aria-pressed={isPicked} onClick={onPick}>
        {isPicked ? "✓ In schedina" : "In schedina"}
      </button>
    </div>
  );
}
