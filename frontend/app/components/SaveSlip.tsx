"use client";

import Link from "next/link";
import { useState } from "react";
import { saveSlip } from "../lib/api";
import { parseStake } from "../lib/odds";
import type { Play, SlipItem } from "../lib/slip";

// Saves the slip in the register exactly as it is shown, with make-believe money.
export default function SaveSlip({
  items,
  play,
  stakeText,
}: {
  items: SlipItem[];
  play: Play;
  stakeText: string;
}) {
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null); // the last slip saved from this page
  const stake = parseStake(stakeText);
  const siteId = play.site?.id ?? null;
  const legs = items.map(({ selection }, i) => ({
    market_outcome_id: selection.market_outcome_id,
    odds: play.prices[i].odds,
    typed: play.prices[i].site !== null,
    probability: play.prices[i].probability,
  }));
  const current = JSON.stringify([stake, siteId, legs]);
  const alreadySaved = saved === current;

  async function save() {
    if (stake === null) return;
    setSaving(true);
    setError(null);
    try {
      await saveSlip(stake, siteId, legs);
      setSaved(current);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="slip-save">
      <button className="refresh-btn" onClick={save} disabled={saving || stake === null || alreadySaved}>
        {saving ? "Salvataggio…" : alreadySaved ? "Salvata ✓" : play.site ? `Salva come giocata simulata su ${play.site.name}` : "Salva come giocata simulata"}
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
