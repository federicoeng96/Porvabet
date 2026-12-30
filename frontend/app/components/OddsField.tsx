"use client";

import { useState } from "react";
import { saveEplay24Odds } from "../lib/api";
import { decimal, formatDateTime, outcomeName, withComma } from "../lib/format";
import { type ChangeOdds, isOutOfBand, oddsEntry, parseOdds, type TypedOdds } from "../lib/odds";
import type { RiskBandOut, SelectionOut } from "../lib/types";

// Every keystroke updates the page; leaving the field (or Enter) saves the price.
// `band` is the risk level the selection is shown at: a price outside it is reported,
// never acted on.
export default function OddsField({
  selection,
  typed,
  onChange,
  band,
  onEnter,
}: {
  selection: SelectionOut;
  typed: TypedOdds;
  onChange: ChangeOdds;
  band?: RiskBandOut;
  onEnter?: (field: HTMLInputElement) => void; // moves away from the field, which saves it
}) {
  const { odds, savedOdds, savedAt } = oddsEntry(selection, typed);
  const [text, setText] = useState(odds !== null ? decimal(odds) : "");
  const [error, setError] = useState<string | null>(null);
  const invalid = text.trim() !== "" && parseOdds(text) === null;

  function handleChange(next: string) {
    setText(next);
    setError(null);
    onChange(selection, { odds: parseOdds(next) });
  }

  async function save() {
    if (invalid || odds === savedOdds) return;
    try {
      const saved = await saveEplay24Odds(selection.market_outcome_id, odds);
      onChange(selection, { savedOdds: saved.odds, savedAt: saved.entered_at });
    } catch (e) {
      setError((e as Error).message);
    }
  }

  function handleEnter(field: HTMLInputElement) {
    if (!onEnter) save();
    else if (!invalid) onEnter(field); // a typing mistake keeps the cursor here
  }

  let note = "";
  if (invalid) note = "scrivi una quota, per esempio 2,10";
  else if (error) note = `non salvata: ${error}`;
  else if (odds !== null && odds === savedOdds) note = `salvata ${formatDateTime(savedAt)}`;

  return (
    <div>
      <input
        className="odds-input"
        type="text"
        inputMode="decimal"
        aria-label={`Quota ePlay24 per ${withComma(selection.market_label)}, ${outcomeName(selection.outcome_label)}`}
        placeholder="quota"
        value={text}
        onChange={(e) => handleChange(e.target.value)}
        onBlur={save}
        onKeyDown={(e) => e.key === "Enter" && handleEnter(e.currentTarget)}
      />
      {band && odds !== null && isOutOfBand(odds, band) && (
        <span
          className="odds-source odds-error"
          title={`Questa quota non è del livello ${band.risk_level}. La selezione resta qui finché non premi AGGIORNA ANALISI.`}
        >
          fuori fascia
        </span>
      )}
      {note && <span className={invalid || error ? "odds-source odds-error" : "odds-source"}>{note}</span>}
    </div>
  );
}
