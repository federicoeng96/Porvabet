import { useState } from "react";
import { checkPrice } from "../lib/api";
import { countOf, decimal, formatDayTime, selectionName, signedPercent } from "../lib/format";
import {
  advantageText,
  ageText,
  fairText,
  gradeName,
  isOld,
  minutesSince,
  modelText,
  OLD_AFTER_MINUTES,
} from "../lib/signals";
import type { PriceSignalOut } from "../lib/types";

// One price out of line, and what to do about it. "Confermata" and "Non c'è più" are what the
// user found going back to the site.
export default function SignalCard({
  signal,
  now,
  isPicked,
  onPick,
  onCheck,
}: {
  signal: PriceSignalOut;
  now: number;
  isPicked: boolean;
  onPick: () => void;
  onCheck: (readAt: string, stillThere: boolean) => void;
}) {
  const [busy, setBusy] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { others, advantage } = signal;
  const incomplete = others.filter((other) => !other.complete).map((other) => other.bookmaker);
  const fromAnotherTime = others.filter(
    (other) => Math.abs(minutesSince(other.read_at, now) - minutesSince(signal.read_at, now)) > OLD_AFTER_MINUTES
  );
  const old = isOld(signal.read_at, now);

  async function check(stillThere: boolean) {
    setBusy(true);
    setError(null);
    try {
      const { read_at } = await checkPrice(signal.market_outcome_id, signal.bookmaker_id, stillThere);
      setConfirmed(stillThere);
      onCheck(read_at, stillThere);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <article className="detail-card signal">
      <div>
        <span className="badge">{gradeName(signal.grade)}</span>{" "}
        {signal.out_of_group && signal.grade !== "OUT_OF_GROUP" && <span className="badge">Fuori dal gruppo</span>}{" "}
        <strong>
          {signal.home_team} – {signal.away_team}
        </strong>{" "}
        <span className="muted">{formatDayTime(signal.kickoff_utc)}</span>
      </div>
      <div className="signal-price">
        {selectionName(signal)}:{" "}
        <strong>
          {signal.bookmaker} {decimal(signal.odds)}
        </strong>
      </div>
      {advantage ? (
        <div>
          Vantaggio{" "}
          <strong className={advantage[0] > 0 ? "edge-green" : advantage[1] > 0 ? "edge-yellow" : "edge-grey"}>
            {advantageText(signal)}
          </strong>{" "}
          · prezzo equo {fairText(signal)}
        </div>
      ) : (
        <div>
          Vantaggio non calcolabile: per il prezzo equo servono almeno due altri bookmaker con tutti gli esiti
          {incomplete.length > 0 && `, e a ${incomplete.join(" e ")} ne manca uno`}.
        </div>
      )}
      <div>
        Rispetto alla media degli altri: {signedPercent(signal.above_average)} ·{" "}
        {others.map((other) => `${other.bookmaker} ${decimal(other.odds)}`).join(" · ")}
      </div>
      <div>{modelText(signal)}</div>
      <div className={old ? "edge-yellow" : "muted"}>
        Quota {ageText(signal.read_at, now)}
        {old && <strong> · da ricontrollare</strong>}
      </div>
      {fromAnotherTime.length > 0 && (
        <div className="edge-yellow">
          Il confronto può ingannare: {fromAnotherTime.map((other) => other.bookmaker).join(", ")}{" "}
          {fromAnotherTime.length === 1 ? "è una quota letta" : "sono quote lette"} a più di{" "}
          {countOf(OLD_AFTER_MINUTES, "minuto", "minuti")} di distanza.
        </div>
      )}
      <div className="signal-actions">
        <button
          type="button"
          className="pick-btn"
          aria-pressed={isPicked}
          disabled={signal.our_probability === null}
          onClick={onPick}
        >
          {isPicked ? "✓ In schedina" : "In schedina"}
        </button>
        <button type="button" className="pick-btn" aria-pressed={confirmed} disabled={busy} onClick={() => check(true)}>
          {confirmed ? "✓ Confermata" : "Confermata"}
        </button>
        <button type="button" className="pick-btn" disabled={busy} onClick={() => check(false)}>
          Non c&apos;è più
        </button>
        {signal.our_probability === null && (
          <span className="muted">In schedina non può andare: manca una nostra probabilità.</span>
        )}
      </div>
      {!signal.in_register && !confirmed && (
        <div className="muted">Quota scritta a mano: entra nel registro quando premi Confermata.</div>
      )}
      {error && <p className="odds-error">Non salvato: {error}</p>}
    </article>
  );
}
