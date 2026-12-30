"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import SavedSlips from "../components/SavedSlips";
import { getRegister, getSavedSlips } from "../lib/api";
import { FAMILIES } from "../lib/choices";
import { formatDateTime, outcomeName, percent } from "../lib/format";
import type { FamilySummaryOut, RegisterOut, RegisterRowOut, RegisterSummaryOut, SavedSlipsOut } from "../lib/types";

function withInterval(value: number | null, interval: [number, number] | null): string {
  if (value === null) return "–";
  return interval ? `${percent(value)} (da ${percent(interval[0])} a ${percent(interval[1])})` : percent(value);
}

function SummaryRow({ label, summary }: { label: string; summary: RegisterSummaryOut }) {
  return (
    <tr>
      <td>{label}</td>
      <td>{summary.count}</td>
      <td>{summary.settled}</td>
      <td>{summary.profit.toFixed(2)}</td>
      <td>{withInterval(summary.roi, summary.roi_interval)}</td>
      <td>{withInterval(summary.clv, summary.clv_interval)}</td>
    </tr>
  );
}

function FamilyRow({ name, summary }: { name: string; summary: FamilySummaryOut }) {
  const { everything, favourable } = summary;
  return (
    <tr>
      <td>{name}</td>
      <td>{everything.count}</td>
      <td>{everything.settled}</td>
      <td>{everything.predicted !== null ? percent(everything.predicted) : "–"}</td>
      <td>{everything.observed !== null ? percent(everything.observed) : "–"}</td>
      <td>{favourable.settled}</td>
      <td>{withInterval(favourable.roi, favourable.roi_interval)}</td>
      <td>{withInterval(everything.clv, everything.clv_interval)}</td>
    </tr>
  );
}

function rowKind(row: RegisterRowOut): string {
  if (row.check_odds) return "controlla la quota";
  if (!row.verified) return "non verificato";
  return row.is_bet ? "giocata" : "non giocata";
}

export default function RegisterPage() {
  const [data, setData] = useState<RegisterOut | null>(null);
  const [slips, setSlips] = useState<SavedSlipsOut | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const fail = (e: Error) => setError(e.message);
    getRegister().then(setData, fail);
    getSavedSlips().then(setSlips, fail);
  }, []);

  return (
    <div className="container">
      <Link className="link-back" href="/">
        ← Torna alla tabella
      </Link>
      <h1 style={{ fontSize: 20 }}>Registro delle giocate simulate</h1>
      {error && <p className="odds-error">Registro non disponibile: {error}</p>}

      <h2 className="section-title">Schedine</h2>
      {slips && <SavedSlips data={slips} />}

      <h2 className="section-title">Giocate singole</h2>
      <p className="muted">
        Nessun soldo: ogni quota ePlay24 che inserisci finisce qui. Conta come giocata da 1 unità quando il
        value è sopra zero, con l&apos;ultima quota inserita prima dell&apos;inizio. Le quote da controllare
        (value oltre il 15%) restano fuori dai totali. Esito e CLV arrivano da soli con i risultati.
        Dove manca una media di mercato (corner, cartellini, falli, tiri) il value è solo indicativo e
        non conta come giocata. Le schedine non entrano in questi conti.
      </p>
      {data && (
        <>
          <div className="table-scroll">
            <table style={{ marginBottom: 20 }}>
              <thead>
                <tr>
                  <th></th>
                  <th>Quote</th>
                  <th>Concluse</th>
                  <th>Profitto (unità)</th>
                  <th>ROI</th>
                  <th>CLV</th>
                </tr>
              </thead>
              <tbody>
                <SummaryRow label="Giocate (value sopra zero)" summary={data.bets} />
                <SummaryRow label="Tutte le quote inserite, per confronto" summary={data.everything} />
              </tbody>
            </table>
          </div>
          <p className="muted">
            L&apos;intervallo al 95% compare da 30 giocate concluse in poi: prima, ROI e CLV dicono poco.
          </p>
          <h2 className="section-title">Dove funziona il modello</h2>
          <div className="table-scroll">
            <table style={{ marginBottom: 12 }}>
              <thead>
                <tr>
                  <th>Famiglia</th>
                  <th>Quote</th>
                  <th>Concluse</th>
                  <th>Previsto</th>
                  <th>Uscito</th>
                  <th>Concluse con value sopra zero</th>
                  <th>ROI di queste</th>
                  <th>CLV</th>
                </tr>
              </thead>
              <tbody>
                {FAMILIES.map(({ family, name }) => {
                  const summary = data.families.find((f) => f.family === family);
                  return summary && <FamilyRow key={family} name={name} summary={summary} />;
                })}
              </tbody>
            </table>
          </div>
          <p className="muted">
            Previsto e uscito devono somigliarsi: è la prima cosa da guardare, su tutte le quote inserite. Il
            ROI dice se il value sopra zero, anche solo indicativo, rende davvero. Con poche decine di casi
            decide la fortuna.
          </p>

          {data.rows.length === 0 ? (
            <p>Ancora nessuna quota: inseriscile nella tabella delle partite.</p>
          ) : (
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>Partita</th>
                    <th>Selezione</th>
                    <th>Quota ePlay24</th>
                    <th>Inserita</th>
                    <th>Value</th>
                    <th></th>
                    <th>Esito</th>
                    <th>CLV</th>
                  </tr>
                </thead>
                <tbody>
                  {data.rows.map((r) => (
                    <tr key={`${r.match_id}:${r.market_label}:${r.outcome_label}`}>
                      <td>
                        {r.home_team} – {r.away_team}
                        <span className="odds-source">{formatDateTime(r.kickoff_utc)}</span>
                      </td>
                      <td>
                        {r.market_label} · <strong>{outcomeName(r.outcome_label)}</strong>
                      </td>
                      <td>{r.odds.toFixed(2)}</td>
                      <td>{formatDateTime(r.entered_at)}</td>
                      <td>
                        {percent(r.value)}
                        {!r.verified && <span className="odds-source">indicativo</span>}
                      </td>
                      <td className={r.check_odds ? "odds-error" : "muted"}>{rowKind(r)}</td>
                      <td>{r.won === null ? "in attesa" : r.won ? "vinta" : "persa"}</td>
                      <td>{r.clv !== null ? percent(r.clv) : "–"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </div>
  );
}
