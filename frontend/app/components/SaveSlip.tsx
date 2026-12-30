"use client";

import Link from "next/link";
import { useState } from "react";
import { saveSlip } from "../lib/api";
import { euros } from "../lib/format";
import { oddsEntry, parseStake, type TypedOdds } from "../lib/odds";
import type { SlipItem } from "../lib/slip";

// Saves the slip in the register exactly as it is shown, with make-believe money.
export default function SaveSlip({
  items,
  typed,
  odds,
  stakeText,
  onStakeText,
}: {
  items: SlipItem[];
  typed: TypedOdds;
  odds: number;
  stakeText: string;
  onStakeText: (text: string) => void;
}) {
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null); // the last slip saved from this page
  const stake = parseStake(stakeText);
  const legs = items.map(({ selection }) => ({
    market_outcome_id: selection.market_outcome_id,
    eplay24_odds: oddsEntry(selection, typed).odds,
    probability: selection.probability,
  }));
  const current = JSON.stringify([stake, legs]);
  const alreadySaved = saved === current;

  async function save() {
    if (stake === null) return;
    setSaving(true);
    setError(null);
    try {
      await saveSlip(stake, legs);
      setSaved(current);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="slip-save">
      <div className="betslip-row">
        <label htmlFor="slip-stake">Importo finto (€)</label>
        <input
          id="slip-stake"
          className="odds-input"
          type="text"
          inputMode="decimal"
          value={stakeText}
          onChange={(e) => onStakeText(e.target.value)}
        />
      </div>
      {stake === null ? (
        <p className="odds-error">Scrivi un importo, per esempio 10.</p>
      ) : (
        <div className="betslip-row">
          <span>Se esce, guadagno</span>
          <span>{euros(stake * odds - stake)}</span>
        </div>
      )}
      <button className="refresh-btn" onClick={save} disabled={saving || stake === null || alreadySaved}>
        {saving ? "Salvataggio…" : alreadySaved ? "Salvata ✓" : "Salva come giocata simulata"}
      </button>
      {alreadySaved && (
        <p className="muted">
          La trovi nel{" "}
          <Link className="link-back" href="/registro">
            registro
          </Link>
          . Non cambierà più.
        </p>
      )}
      {error && <p className="odds-error">Non salvata: {error}</p>}
    </div>
  );
}
