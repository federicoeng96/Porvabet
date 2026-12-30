import { bandText } from "../lib/format";
import type { ChangeTable, TableState } from "../lib/stored";
import type { MatchDetailOut } from "../lib/types";
import FamilyFilter from "./FamilyFilter";
import NumbersHelp from "./NumbersHelp";

// Risk level and kind of market: the same choice for the table and the quick entry page.
export default function TableControls({
  matches,
  state,
  change,
}: {
  matches: MatchDetailOut[];
  state: TableState;
  change: ChangeTable;
}) {
  const band = matches[0]?.bands[state.groupRisk - 1];
  return (
    <div className="controls" style={{ marginBottom: 16 }}>
      <label htmlFor="group-risk">
        RISCHIO GRUPPO: {state.groupRisk}
        {band && ` (${bandText(band)})`}
      </label>
      <input
        id="group-risk"
        className="risk-slider"
        type="range"
        min={1}
        max={10}
        value={state.groupRisk}
        onChange={(e) => change({ groupRisk: Number(e.target.value), perMatchRisk: {} })}
      />
      <FamilyFilter value={state.family} onChange={(family) => change({ family })} />
      <NumbersHelp />
    </div>
  );
}
