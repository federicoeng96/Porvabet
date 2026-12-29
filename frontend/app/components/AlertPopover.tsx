"use client";

import { outcomeName } from "../lib/format";
import type { AlertOut, SelectionOut } from "../lib/types";

// The gap is between the model and the market. In the 10-season backtest a bigger
// gap meant the model was wrong more often, not the market: it is a warning, never
// an opportunity.
const LEVEL_LABEL: Record<AlertOut["level"], string> = {
  NONE: "",
  INTERESTING: "Modello e mercato non sono d'accordo",
  STRONG: "Modello e mercato molto distanti: di solito ha ragione il mercato",
};

export default function AlertPopover({
  selection,
  onClose,
}: {
  selection: SelectionOut;
  onClose: () => void;
}) {
  const alert = selection.alert;
  if (!alert) return null;
  return (
    <div className="popover" onClick={(e) => e.stopPropagation()}>
      <div className="popover-title">{LEVEL_LABEL[alert.level]}</div>
      <div>
        <strong>{selection.market_label}</strong> — {outcomeName(selection.outcome_label)}
      </div>
      <p style={{ marginTop: 8 }}>{alert.explanation}</p>
      <p className="muted" style={{ fontStyle: "italic" }}>
        La probabilità finale tiene già conto del mercato.
      </p>
      <button className="refresh-btn" style={{ marginTop: 8 }} onClick={onClose}>
        Chiudi
      </button>
    </div>
  );
}
