"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import SignalCard from "../components/SignalCard";
import { getPriceSignals } from "../lib/api";
import { listText, SIGNAL_GRADES } from "../lib/signals";
import { useTableState } from "../lib/stored";
import type { PriceSignalOut, PriceSignalsOut } from "../lib/types";

const keyOf = (signal: PriceSignalOut) => `${signal.market_outcome_id}:${signal.bookmaker_id}`;

export default function PriceErrorsPage() {
  const [data, setData] = useState<PriceSignalsOut | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [now, setNow] = useState(() => Date.now());
  const [gone, setGone] = useState<string[]>([]); // the ones just removed, by name
  const [copied, setCopied] = useState<"yes" | "no" | null>(null);
  const { state, change } = useTableState();

  useEffect(() => {
    getPriceSignals().then(setData, (e: Error) => setError(e.message));
    const clock = setInterval(() => setNow(Date.now()), 20_000);
    return () => clearInterval(clock);
  }, []);

  const signals = data?.signals.filter((signal) => Date.parse(signal.kickoff_utc) > now) ?? [];
  const picks = state.slipPicks ?? [];
  const isPicked = (signal: PriceSignalOut) => picks.some((pick) => pick.outcomeId === signal.market_outcome_id);

  function togglePick(signal: PriceSignalOut) {
    const others = picks.filter((pick) => pick.matchId !== signal.match_id); // one per match
    const next = isPicked(signal)
      ? others
      : [...others, { matchId: signal.match_id, outcomeId: signal.market_outcome_id }];
    change({
      slipPicks: next.length > 0 ? next : null,
      ...(next.length > 0 && { slipSize: next.length }),
      slipRemoved: state.slipRemoved.filter((id) => id !== signal.match_id),
    });
  }

  // Without a price the averages of the others change too, so the list is read again.
  async function handleCheck(signal: PriceSignalOut, readAt: string, stillThere: boolean) {
    setNow(Date.now());
    if (stillThere) {
      setData((prev) => prev && {
        ...prev,
        signals: prev.signals.map((s) => (keyOf(s) === keyOf(signal) ? { ...s, read_at: readAt } : s)),
      });
      return;
    }
    if (isPicked(signal)) togglePick(signal);
    setGone((prev) => [...prev, `${signal.home_team} – ${signal.away_team}, ${signal.bookmaker}`]);
    setData(await getPriceSignals().catch(() => data));
  }

  async function copy() {
    try {
      await navigator.clipboard.writeText(listText(signals, Date.now()));
      setCopied("yes");
    } catch {
      setCopied("no"); // the browser refuses: the text is shown, to be copied by hand
    }
  }

  return (
    <div className="container">
      <Link className="link-back" href="/">
        ← Torna alla tabella
      </Link>
      <h1 style={{ fontSize: 20 }}>Errori di quota</h1>
      <p className="muted">
        Ogni quota è confrontata con il prezzo equo: la media degli altri bookmaker, senza il loro margine. Il margine
        si può togliere in due modi, quindi il vantaggio è un intervallo. Servono almeno{" "}
        {data?.min_bookmakers ?? 3} bookmaker sulla stessa linea. Prima di fidarti ricontrolla la quota sul sito.
      </p>
      {error && <p className="odds-error">Errori di quota non disponibili: {error}</p>}
      {data && (
        <>
          <p>
            Confrontate {data.prices} quote delle prossime partite.
            {data.skipped > 0 && ` Altre ${data.skipped} hanno troppo pochi bookmaker sulla stessa linea.`}
          </p>
          <div className="import-actions">
            <button className="refresh-btn" onClick={copy} disabled={signals.length === 0}>
              Copia elenco
            </button>
            {copied === "yes" && <span role="status">Copiato: incollalo dove vuoi.</span>}
            <Link className="link-back" href="/registro#errori-di-quota">
              Come sono andate: registro
            </Link>
            {picks.length > 0 && (
              <Link className="link-back" href="/#schedina">
                Vai alla schedina ({picks.length})
              </Link>
            )}
          </div>
          {copied === "no" && (
            <textarea className="import-text" aria-label="Elenco da copiare" readOnly rows={6} value={listText(signals, now)} />
          )}
          {gone.length > 0 && (
            <p role="status">Tolta, non c&apos;è più: {gone.join("; ")}.</p>
          )}
          {SIGNAL_GRADES.map(({ grade, name, meaning }) => {
            const found = signals.filter((signal) => signal.grade === grade);
            return (
              <section key={grade} aria-label={name}>
                <h2 className="section-title">
                  {name}: {found.length}
                </h2>
                <p className="muted">{meaning}.</p>
                {found.map((signal) => (
                  <SignalCard
                    key={keyOf(signal)}
                    signal={signal}
                    now={now}
                    isPicked={isPicked(signal)}
                    onPick={() => togglePick(signal)}
                    onCheck={(readAt, stillThere) => handleCheck(signal, readAt, stillThere)}
                  />
                ))}
              </section>
            );
          })}
        </>
      )}
    </div>
  );
}
