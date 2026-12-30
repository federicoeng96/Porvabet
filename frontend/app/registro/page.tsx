"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import EdgeText from "../components/EdgeText";
import { SummaryRow, withInterval } from "../components/RegisterSummary";
import SavedSlips from "../components/SavedSlips";
import SignalRegister from "../components/SignalRegister";
import { getRegister, getSavedSlips, getSignalRegister } from "../lib/api";
import { FAMILIES } from "../lib/choices";
import { decimal, formatDateTime, outcomeName, percent, withComma } from "../lib/format";
import type { FamilySummaryOut, RegisterOut, SavedSlipsOut, SignalRegisterOut } from "../lib/types";

function FamilyRow({ name, summary }: { name: string; summary: FamilySummaryOut }) {
  const { everything, with_advantage } = summary;
  return (
    <tr>
      <td>{name}</td>
      <td>{everything.count}</td>
      <td>{everything.settled}</td>
      <td>{everything.predicted !== null ? percent(everything.predicted) : "–"}</td>
      <td>{everything.observed !== null ? percent(everything.observed) : "–"}</td>
      <td>{with_advantage.settled}</td>
      <td>{withInterval(with_advantage.roi, with_advantage.roi_interval)}</td>
      <td>{withInterval(everything.clv, everything.clv_interval)}</td>
    </tr>
  );
}

export default function RegisterPage() {
  const [data, setData] = useState<RegisterOut | null>(null);
  const [slips, setSlips] = useState<SavedSlipsOut | null>(null);
  const [signals, setSignals] = useState<SignalRegisterOut | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const fail = (e: Error) => setError(e.message);
    getRegister().then(setData, fail);
    getSavedSlips().then(setSlips, fail);
    getSignalRegister().then(setSignals, fail);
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

      <h2 className="section-title" id="errori-di-quota">
        Errori di quota
      </h2>
      {signals && <SignalRegister data={signals} />}

      <h2 className="section-title">Giocate singole</h2>
      <p className="muted">
        Nessun soldo: ogni selezione con una quota conta come una sola giocata da 1 unità, sul bookmaker che pagava
        di più e con l&apos;ultima quota scritta prima dell&apos;inizio. Se i colori funzionano, alla lunga le verdi vanno meglio delle gialle e le
        gialle meglio delle grigie. Il colore viene dal confronto con gli altri bookmaker; dove manca, un vantaggio
        visto solo dal nostro modello è contato a parte. &quot;Previsto&quot; è invece la nostra probabilità. Le quote da controllare (oltre +15%) restano fuori da ogni totale. Esito
        e CLV arrivano da soli con i risultati. Le schedine non entrano in questi conti, e neanche le quote importate:
        contano solo quelle scritte da te.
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
                  <th>Previsto</th>
                  <th>Uscito</th>
                  <th>Profitto (unità)</th>
                  <th>ROI</th>
                  <th>CLV</th>
                </tr>
              </thead>
              <tbody>
                <SummaryRow label="Verdi: vantaggio" className="edge-green" summary={data.grades.GREEN} />
                <SummaryRow label="Gialle: quasi giuste" className="edge-yellow" summary={data.grades.YELLOW} />
                <SummaryRow label="Grigie: nessun vantaggio" className="edge-grey" summary={data.grades.GREY} />
                <SummaryRow label="Solo secondo il modello" className="edge-grey" summary={data.grades.MODEL} />
                <SummaryRow label="Tutte" summary={data.everything} />
              </tbody>
            </table>
          </div>
          <p className="muted">
            L&apos;intervallo al 95% compare da 30 giocate concluse in poi: prima, ROI e CLV dicono poco. Il CLV c&apos;è
            solo per 1X2 e over/under 2,5.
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
                  <th>Con vantaggio, concluse</th>
                  <th>ROI di quelle con vantaggio</th>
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
            Previsto e uscito devono somigliarsi: è la prima cosa da guardare. Con poche decine di casi decide la
            fortuna.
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
                    <th>Quota migliore</th>
                    <th>Inserita</th>
                    <th>Vantaggio</th>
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
                        {withComma(r.market_label)} · <strong>{outcomeName(r.outcome_label)}</strong>
                      </td>
                      <td>
                        {decimal(r.odds)}
                        <span className="odds-source">{r.bookmaker}</span>
                      </td>
                      <td>{formatDateTime(r.entered_at)}</td>
                      <td>
                        <EdgeText {...r} checkOdds={r.check_odds} />
                      </td>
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
