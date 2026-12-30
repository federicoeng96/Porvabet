import { outcomeName, withComma } from "../lib/format";
import type { AlertOut, SelectionOut } from "../lib/types";
import Popover from "./Popover";

// The gap is between the model and the market. In the 10-season backtest a bigger
// gap meant the model was wrong more often, not the market: it is a warning, never
// an opportunity.
const LEVEL_LABEL: Record<AlertOut["level"], string> = {
  NONE: "",
  INTERESTING: "Modello e mercato non sono d'accordo",
  STRONG: "Modello e mercato molto distanti: di solito ha ragione il mercato",
};

export default function AlertPopover({ selection, label = "🚨" }: { selection: SelectionOut; label?: string }) {
  const { alert } = selection;
  if (!alert || alert.level === "NONE") return null;
  return (
    <Popover label={label} name="Modello e mercato a confronto" className="alert-btn">
      <div className="popover-title">{LEVEL_LABEL[alert.level]}</div>
      <div>
        <strong>{withComma(selection.market_label)}</strong> — {outcomeName(selection.outcome_label)}
      </div>
      <p>{withComma(alert.explanation)}</p>
      <p className="muted">La probabilità finale tiene già conto del mercato.</p>
    </Popover>
  );
}
