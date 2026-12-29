"use client";

import { useState } from "react";
import { saveEplay24Odds } from "../lib/api";
import { formatDateTime } from "../lib/format";
import { type ChangeOdds, oddsEntry, parseOdds, type TypedOdds } from "../lib/odds";
import type { SelectionOut } from "../lib/types";

// Every keystroke updates the page; leaving the field (or Enter) saves the price.
export default function OddsField({
  selection,
  typed,
  onChange,
}: {
  selection: SelectionOut;
  typed: TypedOdds;
  onChange: ChangeOdds;
}) {
  const { odds, savedOdds, savedAt } = oddsEntry(selection, typed);
  const [text, setText] = useState(odds !== null ? odds.toFixed(2) : "");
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

  let note = "";
  if (invalid) note = "scrivi una quota, per esempio 2.10";
  else if (error) note = `non salvata: ${error}`;
  else if (odds !== null && odds === savedOdds) note = `salvata ${formatDateTime(savedAt)}`;

  return (
    <div>
      <input
        className="odds-input"
        type="text"
        inputMode="decimal"
        aria-label={`Quota ePlay24 per ${selection.market_label} ${selection.outcome_label}`}
        placeholder="quota"
        value={text}
        onChange={(e) => handleChange(e.target.value)}
        onBlur={save}
        onKeyDown={(e) => e.key === "Enter" && save()}
      />
      {note && <span className={invalid || error ? "odds-source odds-error" : "odds-source"}>{note}</span>}
    </div>
  );
}
